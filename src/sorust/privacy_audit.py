"""Privacy visibility auditor for PHP/Plesk adopter repositories."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Iterable
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

DEFAULT_ADOPTER_REPOS: tuple[str, ...] = (
    "twinerd/www-twinerd-com",
    "lockerless/lockerless-com",
    "tellmesh/tellmesh-com",
    "personauth/personauth-com",
    "cotermin/cotermin-com",
    "heyasa/app-heyasa-com",
    "heyasa/www-heyasa-com",
    "heyasa/www-paxlet-com",
    "cotutorial/api",
    "semcod/www",
    "oqlos/www",
    "digitaltwin-run/www",
    "wronai/www",
    "fin-officer/www",
)

_REPO_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
_PRIVACY_SECTION_RE = re.compile(
    r"<!--\s*docs:section\s+privacy\s*-->(.*?)(?:<!--\s*docs:section\b|\Z)",
    re.DOTALL,
)
_FOR_BLOCK_RE = re.compile(r"for\s+repo\s+in\s+(.*?);\s*do", re.DOTALL)

__all__ = [
    "DEFAULT_ADOPTER_REPOS",
    "PrivacyAuditError",
    "audit_repositories",
    "evaluate_repo_visibility",
    "main",
    "parse_adopter_repos_from_matrix",
]


class PrivacyAuditError(RuntimeError):
    """Raised when the adoption matrix or repository list is invalid."""


def parse_adopter_repos_from_matrix(matrix_path: str | Path) -> list[str]:
    """Extract repository slugs from the `privacy` section of the adoption matrix."""
    path = Path(matrix_path)
    try:
        content = path.read_text(encoding="utf-8")
    except OSError as error:
        raise PrivacyAuditError(f"cannot read adoption matrix {path}: {error}") from error

    section_match = _PRIVACY_SECTION_RE.search(content)
    if section_match is None:
        raise PrivacyAuditError(f"missing docs:section privacy in {path}")
    for_match = _FOR_BLOCK_RE.search(section_match.group(1))
    if for_match is None:
        raise PrivacyAuditError(f"missing `for repo in ...; do` audit block in {path}")

    raw_block = for_match.group(1).replace("\\\n", " ").replace("\\", " ")
    repos: list[str] = []
    seen: set[str] = set()
    for token in raw_block.split():
        candidate = token.strip()
        if not candidate or candidate in seen:
            continue
        if not _REPO_RE.fullmatch(candidate):
            raise PrivacyAuditError(f"invalid repository entry in matrix: {candidate!r}")
        seen.add(candidate)
        repos.append(candidate)
    if not repos:
        raise PrivacyAuditError(f"no repositories parsed from {path}")
    return repos


def evaluate_repo_visibility(
    repo: str,
    payload: str | dict[str, Any] | None,
    *,
    error: str | None = None,
) -> dict[str, Any]:
    """Evaluate strict privacy compliance (`visibility == PRIVATE` and `isPrivate is True`)."""
    if error:
        return {
            "repo": repo,
            "ok": False,
            "alert_code": "ACCESS_ERROR",
            "visibility": None,
            "is_private": None,
            "detail": error,
        }

    data: Any
    if isinstance(payload, str):
        try:
            data = json.loads(payload)
        except ValueError as err:
            return {
                "repo": repo,
                "ok": False,
                "alert_code": "INVALID_RESPONSE",
                "visibility": None,
                "is_private": None,
                "detail": f"malformed JSON: {err}",
            }
    elif isinstance(payload, dict):
        data = payload
    else:
        return {
            "repo": repo,
            "ok": False,
            "alert_code": "INVALID_RESPONSE",
            "visibility": None,
            "is_private": None,
            "detail": "response must be a JSON object",
        }

    if not isinstance(data, dict):
        return {
            "repo": repo,
            "ok": False,
            "alert_code": "INVALID_RESPONSE",
            "visibility": None,
            "is_private": None,
            "detail": "response JSON must be an object",
        }

    visibility = data.get("visibility")
    is_private = data.get("isPrivate")
    if visibility == "PRIVATE" and type(is_private) is bool and is_private is True:
        return {
            "repo": repo,
            "ok": True,
            "alert_code": None,
            "visibility": visibility,
            "is_private": True,
            "detail": "private",
        }

    if visibility == "PUBLIC" or is_private is False:
        alert_code = "PUBLIC_EXPOSURE"
    else:
        alert_code = "NON_PRIVATE_VISIBILITY"
    return {
        "repo": repo,
        "ok": False,
        "alert_code": alert_code,
        "visibility": visibility,
        "is_private": is_private,
        "detail": f"visibility={visibility!r}, isPrivate={is_private!r}",
    }


def _fetch_gh_visibility(repo: str, gh_bin: str = "gh") -> tuple[str | None, str | None]:
    try:
        proc = subprocess.run(
            [gh_bin, "repo", "view", repo, "--json", "visibility,isPrivate"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as error:
        return None, str(error)
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"gh exited {proc.returncode}"
        return None, detail
    return proc.stdout, None


def audit_repositories(
    repos: Iterable[str],
    *,
    fetcher: Callable[[str], tuple[str | dict[str, Any] | None, str | None]] | None = None,
    gh_bin: str = "gh",
) -> dict[str, Any]:
    """Audit repository visibility across all supplied `owner/repo` entries."""
    repo_list = list(repos)
    if not repo_list:
        raise PrivacyAuditError("repository list must not be empty")
    for repo in repo_list:
        if not _REPO_RE.fullmatch(repo):
            raise PrivacyAuditError(f"invalid repository slug: {repo!r}")

    probe = fetcher or (lambda r: _fetch_gh_visibility(r, gh_bin=gh_bin))
    results: list[dict[str, Any]] = []
    alerts: list[dict[str, Any]] = []
    for repo in repo_list:
        payload, err = probe(repo)
        entry = evaluate_repo_visibility(repo, payload, error=err)
        results.append(entry)
        if not entry["ok"]:
            alerts.append(entry)

    total = len(results)
    failed = len(alerts)
    return {
        "schema": "sorust.privacy-audit-report/v1",
        "ok": failed == 0,
        "total": total,
        "passed": total - failed,
        "failed": failed,
        "alerts": alerts,
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit privacy of Sorust PHP/Plesk adopter repositories")
    parser.add_argument("--matrix", type=Path, help="Path to sorust-php-plesk-adoption-matrix.md")
    parser.add_argument("--repo", action="append", default=[], help="Explicit owner/repo slug (repeatable)")
    parser.add_argument("--gh-bin", default="gh", help="GitHub CLI binary path")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)

    try:
        if args.repo:
            repos = list(dict.fromkeys(args.repo))
        elif args.matrix is not None:
            repos = parse_adopter_repos_from_matrix(args.matrix)
        else:
            repos = list(DEFAULT_ADOPTER_REPOS)
        report = audit_repositories(repos, gh_bin=args.gh_bin)
    except PrivacyAuditError as error:
        if args.json:
            print(json.dumps({"schema": "sorust.privacy-audit-report/v1", "ok": False, "error": str(error)}))
        else:
            print(f"FAIL: {error}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        for alert in report["alerts"]:
            print(f"ALERT: {alert['repo']} [{alert['alert_code']}] {alert['detail']}", file=sys.stderr)
    else:
        for item in report["results"]:
            if item["ok"]:
                print(f"OK: {item['repo']} PRIVATE (isPrivate=true)")
            else:
                print(f"ALERT: {item['repo']} [{item['alert_code']}] {item['detail']}", file=sys.stderr)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
