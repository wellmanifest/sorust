"""Automated Plesk PHP component deployment with atomic symlink swap, ABI smoke test, and rollback."""

from __future__ import annotations

import argparse
import ctypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import socket
import subprocess
import time
from typing import Any, Sequence

from .php_component import PhpComponentError, verify_php_component

_RELEASE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")

__all__ = [
    "PleskDeployError",
    "check_abi_smoke",
    "deploy_plesk_component",
    "main",
    "plan_plesk_deploy",
]


class PleskDeployError(RuntimeError):
    """Raised when Plesk component verification, atomic swap, reload, or ABI check fails."""


def _validate_release_id(release_id: str) -> str:
    if not isinstance(release_id, str) or not _RELEASE_ID_RE.fullmatch(release_id) or ".." in release_id:
        raise PleskDeployError(f"invalid release_id: {release_id!r}")
    return release_id


def _read_previous_target(current_link: Path) -> str | None:
    if current_link.is_symlink():
        return os.readlink(current_link)
    if current_link.exists():
        raise PleskDeployError(f"{current_link} exists and is not a symlink")
    return None


def _atomic_swap_symlink(link_path: Path, target_rel: str) -> None:
    tmp_link = link_path.parent / f".{link_path.name}.next.{os.getpid()}.{time.time_ns()}"
    os.symlink(target_rel, tmp_link)
    try:
        os.replace(tmp_link, link_path)
    except OSError:
        tmp_link.unlink(missing_ok=True)
        raise


def _restore_symlink(link_path: Path, previous_target: str | None) -> str | None:
    if previous_target is None:
        link_path.unlink(missing_ok=True)
        return None
    _atomic_swap_symlink(link_path, previous_target)
    return previous_target


def _run_command(cmd: Sequence[str] | str, *, extra_env: dict[str, str] | None = None) -> dict[str, Any]:
    argv = shlex.split(cmd) if isinstance(cmd, str) else list(cmd)
    if not argv:
        raise PleskDeployError("empty command")
    env = {**os.environ, **(extra_env or {})}
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, check=False, env=env)
    except OSError as error:
        return {"cmd": argv, "returncode": 127, "stdout": "", "stderr": str(error)}
    return {
        "cmd": argv,
        "returncode": int(proc.returncode),
        "stdout": proc.stdout.strip(),
        "stderr": proc.stderr.strip(),
    }


def _stage_verified_release(pkg_root: Path, release_dir: Path, manifest: dict[str, Any]) -> None:
    releases_root = release_dir.parent
    releases_root.mkdir(parents=True, exist_ok=True)
    os.chmod(releases_root, 0o755)
    staging = releases_root / f".staging-{release_dir.name}-{os.getpid()}.{time.time_ns()}"
    staging.mkdir(mode=0o755)
    try:
        manifest_dst = staging / "sorust-artifacts.json"
        shutil.copyfile(pkg_root / "sorust-artifacts.json", manifest_dst)
        os.chmod(manifest_dst, 0o644)
        items = [manifest["artifacts"][0], *manifest["headers"]]
        for item in items:
            rel = item["path"]
            src = pkg_root / rel
            dst = staging / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.chmod(dst.parent, 0o755)
            shutil.copyfile(src, dst)
            os.chmod(dst, 0o755 if rel.startswith("_bin/") else 0o644)
        os.chmod(staging, 0o755)
        verify_php_component(staging)
        if release_dir.exists():
            shutil.rmtree(release_dir)
        staging.rename(release_dir)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def _write_backup_record(
    backups_dir: Path,
    plan: dict[str, Any],
    manifest: dict[str, Any],
) -> Path:
    backups_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(backups_dir, 0o755)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_path = backups_dir / f"backup-{stamp}-{plan['release_id']}.json"
    record = {
        "schema": "sorust.plesk-deploy-backup/v1",
        "recorded_at": stamp,
        "package": manifest["package"],
        "mode": manifest["php"]["mode"],
        "abi_version": manifest["abi_version"],
        "source_sha256": manifest["source_sha256"],
        "release_id": plan["release_id"],
        "previous_target": plan["previous_target"],
        "artifact": manifest["artifacts"][0],
    }
    backup_path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.chmod(backup_path, 0o644)
    return backup_path


def plan_plesk_deploy(
    package_dir: str | Path,
    target_dir: str | Path,
    *,
    release_id: str | None = None,
) -> dict[str, Any]:
    """Validate `sorust.php-component/v1` package and compute deployment plan without mutating disk."""
    pkg_root = Path(package_dir).resolve()
    target_root = Path(target_dir).resolve()
    try:
        manifest = verify_php_component(pkg_root)
    except PhpComponentError as error:
        raise PleskDeployError(f"manifest verification failed: {error}") from error
    resolved_id = _validate_release_id(
        release_id if release_id is not None else f"{manifest['platform']}-{manifest['source_sha256'][:12]}"
    )
    current_link = target_root / "current"
    previous_target = _read_previous_target(current_link)
    return {
        "schema": "sorust.plesk-deploy-plan/v1",
        "ok": True,
        "dry_run": True,
        "package": manifest["package"],
        "mode": manifest["php"]["mode"],
        "abi_version": int(manifest["abi_version"]),
        "source_sha256": manifest["source_sha256"],
        "release_id": resolved_id,
        "release_dir": str(target_root / "releases" / resolved_id),
        "current_link": str(current_link),
        "target_rel": f"releases/{resolved_id}",
        "previous_target": previous_target,
        "artifact_path": manifest["artifacts"][0]["path"],
        "headers": [item["path"] for item in manifest["headers"]],
        "manifest": manifest,
    }


def check_abi_smoke(
    current_dir: str | Path,
    manifest: dict[str, Any],
    *,
    socket_path: str | Path | None = None,
    smoke_cmd: Sequence[str] | str | None = None,
) -> dict[str, Any]:
    """Run post-activation ABI smoke verification for `ffi`, `extension`, or `worker`."""
    root = Path(current_dir).resolve()
    artifact_rel = manifest["artifacts"][0]["path"]
    artifact_path = root / artifact_rel
    expected_abi = int(manifest["abi_version"])
    mode = manifest["php"]["mode"]

    if smoke_cmd is not None:
        res = _run_command(
            smoke_cmd,
            extra_env={
                "SORUST_CURRENT_DIR": str(root),
                "SORUST_ARTIFACT_PATH": str(artifact_path),
                "SORUST_EXPECTED_ABI": str(expected_abi),
            },
        )
        if res["returncode"] != 0:
            detail = res["stderr"] or res["stdout"] or f"exit {res['returncode']}"
            raise PleskDeployError(f"smoke command failed: {detail}")
        return {"method": "command", "abi_version": expected_abi, "exit_code": 0, "stdout": res["stdout"]}

    if mode in ("ffi", "extension"):
        if not artifact_path.is_file():
            raise PleskDeployError(f"missing active artifact: {artifact_path}")
        try:
            lib = ctypes.CDLL(str(artifact_path))
            abi_fn = lib.sorust_abi_version
            abi_fn.argtypes = []
            abi_fn.restype = ctypes.c_uint32
            observed = int(abi_fn())
        except (OSError, AttributeError) as error:
            raise PleskDeployError(f"failed to load or inspect ABI from {artifact_path}: {error}") from error
        if observed != expected_abi:
            raise PleskDeployError(f"ABI mismatch: expected {expected_abi}, got {observed}")
        return {"method": "cdylib", "abi_version": observed, "artifact": str(artifact_path)}

    if socket_path is None:
        raise PleskDeployError("worker ABI smoke check requires socket_path or smoke_cmd")
    sock_path = Path(socket_path)
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(2.0)
            client.connect(str(sock_path))
            client.sendall(b'{"op":"health"}\n')
            line = client.makefile("r", encoding="utf-8").readline().strip()
        reply = json.loads(line)
    except (OSError, ValueError) as error:
        raise PleskDeployError(f"worker health probe failed on {sock_path}: {error}") from error
    if not isinstance(reply, dict) or reply.get("ok") is not True or reply.get("abi_version") != expected_abi:
        raise PleskDeployError(f"worker ABI/health mismatch: {reply!r}")
    return {"method": "unix_socket", "abi_version": int(reply["abi_version"]), "socket_path": str(sock_path)}


def deploy_plesk_component(
    package_dir: str | Path,
    target_dir: str | Path,
    *,
    release_id: str | None = None,
    reload_cmds: Sequence[Sequence[str] | str] = (),
    socket_path: str | Path | None = None,
    smoke_cmd: Sequence[str] | str | None = None,
    apply: bool = True,
) -> dict[str, Any]:
    """Atomically deploy a verified component package with backup, reload, ABI check, and rollback."""
    plan = plan_plesk_deploy(package_dir, target_dir, release_id=release_id)
    if not apply:
        return {k: v for k, v in plan.items() if k != "manifest"}

    manifest = plan["manifest"]
    pkg_root = Path(package_dir).resolve()
    target_root = Path(target_dir).resolve()
    release_dir = Path(plan["release_dir"])
    current_link = Path(plan["current_link"])
    previous_target = plan["previous_target"]
    target_rel = plan["target_rel"]

    if previous_target == target_rel:
        raise PleskDeployError(f"release {plan['release_id']} is already active as current")

    target_root.mkdir(parents=True, exist_ok=True)
    os.chmod(target_root, 0o755)
    _stage_verified_release(pkg_root, release_dir, manifest)
    backup_path = _write_backup_record(target_root / "backups", plan, manifest)
    _atomic_swap_symlink(current_link, target_rel)

    reload_results: list[dict[str, Any]] = []
    failure_stage: str | None = None
    failure_error: str | None = None
    smoke_result: dict[str, Any] | None = None

    for cmd in reload_cmds:
        res = _run_command(cmd)
        reload_results.append(res)
        if res["returncode"] != 0:
            failure_stage = "reload"
            detail = res["stderr"] or res["stdout"] or f"exit {res['returncode']}"
            failure_error = f"reload command failed ({res['argv'] if 'argv' in res else res['cmd']}): {detail}"
            break

    if failure_stage is None:
        try:
            smoke_result = check_abi_smoke(current_link, manifest, socket_path=socket_path, smoke_cmd=smoke_cmd)
        except PleskDeployError as error:
            failure_stage = "abi_smoke"
            failure_error = str(error)

    if failure_stage is not None:
        restored_target = _restore_symlink(current_link, previous_target)
        rollback_reload_results = [_run_command(cmd) for cmd in reload_cmds]
        return {
            "schema": "sorust.plesk-deploy-report/v1",
            "ok": False,
            "dry_run": False,
            "rolled_back": True,
            "failure_stage": failure_stage,
            "error": failure_error,
            "package": plan["package"],
            "mode": plan["mode"],
            "abi_version": plan["abi_version"],
            "release_id": plan["release_id"],
            "release_dir": str(release_dir),
            "previous_target": previous_target,
            "restored_target": restored_target,
            "backup_path": str(backup_path),
            "reload_results": reload_results,
            "rollback_reload_results": rollback_reload_results,
            "smoke_result": None,
        }

    return {
        "schema": "sorust.plesk-deploy-report/v1",
        "ok": True,
        "dry_run": False,
        "rolled_back": False,
        "package": plan["package"],
        "mode": plan["mode"],
        "abi_version": plan["abi_version"],
        "release_id": plan["release_id"],
        "release_dir": str(release_dir),
        "current_target": target_rel,
        "previous_target": previous_target,
        "backup_path": str(backup_path),
        "reload_results": reload_results,
        "smoke_result": smoke_result,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deploy a verified sorust.php-component/v1 package to Plesk")
    parser.add_argument("--package-dir", type=Path, required=True, help="Verified package directory")
    parser.add_argument("--target", type=Path, required=True, help="Plesk target install root (contains releases/ and current)")
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--dry-run", action="store_true", help="Validate manifest and print deploy plan (default)")
    mode_group.add_argument("--apply", action="store_true", help="Stage release, swap current symlink, reload, and verify ABI")
    parser.add_argument("--release-id", help="Explicit release identifier under releases/")
    parser.add_argument("--service", action="append", default=[], help="Systemd service to reload-or-restart")
    parser.add_argument("--fpm-service", action="append", default=[], help="Plesk PHP-FPM service to reload")
    parser.add_argument("--reload-cmd", action="append", default=[], help="Explicit reload command (repeatable)")
    parser.add_argument("--socket-path", type=Path, help="Worker Unix socket path for ABI health probe")
    parser.add_argument("--smoke-cmd", help="Explicit ABI smoke verification command")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    reload_cmds: list[list[str] | str] = [
        *(["systemctl", "reload-or-restart", unit] for unit in args.service),
        *(["systemctl", "reload", unit] for unit in args.fpm_service),
        *args.reload_cmd,
    ]
    try:
        report = deploy_plesk_component(
            args.package_dir,
            args.target,
            release_id=args.release_id,
            reload_cmds=reload_cmds,
            socket_path=args.socket_path,
            smoke_cmd=args.smoke_cmd,
            apply=bool(args.apply),
        )
    except PleskDeployError as error:
        if args.json:
            print(json.dumps({"schema": "sorust.plesk-deploy-report/v1", "ok": False, "error": str(error)}))
        else:
            print(f"FAIL: {error}")
        return 1

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    elif report.get("dry_run"):
        print(f"DRY RUN: {report['package']} {report['mode']} -> {report['target_rel']}")
    elif report["ok"]:
        print(f"OK: {report['package']} {report['mode']} active={report['current_target']} abi={report['abi_version']}")
    else:
        print(f"ROLLBACK: {report['failure_stage']}: {report['error']} (restored={report['restored_target']})")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
