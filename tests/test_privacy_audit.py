"""Unit and CLI mock tests for Sorust PHP/Plesk repository privacy audit."""

from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import subprocess
import sys

from sorust.privacy_audit import (
    DEFAULT_ADOPTER_REPOS,
    audit_repositories,
    evaluate_repo_visibility,
    parse_adopter_repos_from_matrix,
)

_REPO_ROOT = Path(__file__).resolve().parents[1]


def test_parse_adopter_repos_from_adoption_matrix_returns_exact_14_repos() -> None:
    matrix = _REPO_ROOT / "docs" / "information" / "sorust-php-plesk-adoption-matrix.md"
    repos = parse_adopter_repos_from_matrix(matrix)
    assert len(repos) == 14
    assert tuple(repos) == DEFAULT_ADOPTER_REPOS


def test_audit_passes_when_all_repos_private_and_is_private_true() -> None:
    report = audit_repositories(
        ["org/a", "org/b"],
        fetcher=lambda _repo: ('{"visibility":"PRIVATE","isPrivate":true}', None),
    )
    assert report["ok"] is True
    assert report["total"] == 2
    assert report["passed"] == 2
    assert report["failed"] == 0
    assert report["alerts"] == []


def test_audit_alerts_and_fails_on_public_or_internal_or_non_bool_private() -> None:
    payloads = {
        "org/pub": ('{"visibility":"PUBLIC","isPrivate":true}', None),
        "org/priv-false": ('{"visibility":"PRIVATE","isPrivate":false}', None),
        "org/internal": ('{"visibility":"INTERNAL","isPrivate":true}', None),
        "org/str-bool": ('{"visibility":"PRIVATE","isPrivate":"true"}', None),
    }
    report = audit_repositories(payloads.keys(), fetcher=lambda repo: payloads[repo])
    assert report["ok"] is False
    assert report["failed"] == 4
    by_repo = {item["repo"]: item for item in report["alerts"]}
    assert by_repo["org/pub"]["alert_code"] == "PUBLIC_EXPOSURE"
    assert by_repo["org/priv-false"]["alert_code"] == "PUBLIC_EXPOSURE"
    assert by_repo["org/internal"]["alert_code"] == "NON_PRIVATE_VISIBILITY"
    assert by_repo["org/str-bool"]["alert_code"] == "NON_PRIVATE_VISIBILITY"


def test_audit_alerts_and_fails_on_access_error_and_invalid_json() -> None:
    err_entry = evaluate_repo_visibility("org/missing", None, error="HTTP 404 Not Found")
    assert err_entry["ok"] is False
    assert err_entry["alert_code"] == "ACCESS_ERROR"

    bad_json = evaluate_repo_visibility("org/bad", "{not-json")
    assert bad_json["ok"] is False
    assert bad_json["alert_code"] == "INVALID_RESPONSE"


def _write_mock_gh(path: Path, exposed_repo: str | None = None, error_repo: str | None = None) -> Path:
    script = path / "mock-gh"
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        "repo = sys.argv[3]\n"
        f"if repo == {error_repo!r}:\n"
        "    sys.stderr.write('repo inaccessible\\n')\n"
        "    sys.exit(1)\n"
        f"if repo == {exposed_repo!r}:\n"
        "    print(json.dumps({'visibility': 'PUBLIC', 'isPrivate': False}))\n"
        "    sys.exit(0)\n"
        "print(json.dumps({'visibility': 'PRIVATE', 'isPrivate': True}))\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return script


def test_cli_with_mock_gh_passes_and_fails_on_exposure_or_access_error(tmp_path: Path) -> None:
    env = {**os.environ, "PYTHONPATH": str(_REPO_ROOT / "src")}
    matrix = _REPO_ROOT / "docs" / "information" / "sorust-php-plesk-adoption-matrix.md"

    ok_gh = _write_mock_gh(tmp_path)
    ok_proc = subprocess.run(
        [sys.executable, "-m", "sorust.privacy_audit", "--matrix", str(matrix), "--gh-bin", str(ok_gh), "--json"],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert ok_proc.returncode == 0, ok_proc.stderr
    ok_report = json.loads(ok_proc.stdout)
    assert ok_report["ok"] is True
    assert ok_report["total"] == 14

    bad_dir = tmp_path / "exposed"
    bad_dir.mkdir()
    exposed_gh = _write_mock_gh(bad_dir, exposed_repo="cotutorial/api")
    exposed_proc = subprocess.run(
        [sys.executable, "-m", "sorust.privacy_audit", "--matrix", str(matrix), "--gh-bin", str(exposed_gh), "--json"],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert exposed_proc.returncode == 1
    assert "ALERT: cotutorial/api [PUBLIC_EXPOSURE]" in exposed_proc.stderr
    exposed_report = json.loads(exposed_proc.stdout)
    assert exposed_report["alerts"][0]["repo"] == "cotutorial/api"

    err_dir = tmp_path / "err"
    err_dir.mkdir()
    err_gh = _write_mock_gh(err_dir, error_repo="semcod/www")
    err_proc = subprocess.run(
        [sys.executable, "-m", "sorust.privacy_audit", "--matrix", str(matrix), "--gh-bin", str(err_gh)],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert err_proc.returncode == 1
    assert "ALERT: semcod/www [ACCESS_ERROR]" in err_proc.stderr
