"""Tests for automated Plesk PHP component deployment, ABI smoke test, and rollback."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from sorust.php_parity import SorustPhpWorkerServer
from sorust.plesk_deploy import PleskDeployError, deploy_plesk_component, plan_plesk_deploy

_REPO_ROOT = Path(__file__).resolve().parents[1]
_HEADER_DECL = "uint32_t sorust_abi_version(void);\n"


@pytest.fixture(scope="module")
def kernel_library() -> Path:
    manifest = _REPO_ROOT / "crates" / "sorust-kernel" / "Cargo.toml"
    proc = subprocess.run(
        ["cargo", "build", "--quiet", "--release", "--manifest-path", str(manifest)],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"cargo build failed: {proc.stderr}"
    lib_path = _REPO_ROOT / "crates" / "sorust-kernel" / "target" / "release" / "libsorust_kernel.so"
    assert lib_path.is_file(), f"missing built library at {lib_path}"
    return lib_path


def _build_component_package(
    root: Path,
    lib_path: Path,
    *,
    mode: str = "ffi",
    name: str = "pkg",
    payload_bytes: bytes | None = None,
) -> Path:
    pkg = root / name
    if mode == "ffi":
        (pkg / "_native").mkdir(parents=True)
        header = pkg / "_native" / "sorust_kernel.h"
        header.write_text(_HEADER_DECL, encoding="utf-8")
        artifact_rel = "_native/libsorust_kernel.so"
        shutil.copyfile(lib_path, pkg / artifact_rel)
        headers = [{"path": "_native/sorust_kernel.h", "sha256": hashlib.sha256(header.read_bytes()).hexdigest()}]
        kind = "php-ffi-cdylib"
    elif mode == "worker":
        (pkg / "_bin").mkdir(parents=True)
        artifact_rel = "_bin/demo-worker"
        (pkg / artifact_rel).write_bytes(payload_bytes or b"#!/bin/sh\necho ok\n")
        headers = []
        kind = "php-worker"
    else:
        raise ValueError(mode)
    artifact_sha = hashlib.sha256((pkg / artifact_rel).read_bytes()).hexdigest()
    manifest = {
        "schema": "sorust.php-component/v1",
        "abi_version": 1,
        "package": "demo_php",
        "platform": "linux_x86_64",
        "rustc": "1.97.1",
        "source_sha256": hashlib.sha256(name.encode("utf-8")).hexdigest(),
        "php": {"mode": mode, "min_version": "8.1", "max_version": "8.4"},
        "headers": headers,
        "artifacts": [{"kind": kind, "path": artifact_rel, "sha256": artifact_sha}],
    }
    (pkg / "sorust-artifacts.json").write_text(json.dumps(manifest), encoding="utf-8")
    return pkg


def test_dry_run_validates_manifest_without_mutating_target(tmp_path: Path, kernel_library: Path) -> None:
    pkg = _build_component_package(tmp_path, kernel_library, mode="ffi", name="pkg-dry")
    target = tmp_path / "opt-target"
    plan = plan_plesk_deploy(pkg, target, release_id="rel-dry")
    assert plan["ok"] is True
    assert plan["dry_run"] is True
    assert plan["release_id"] == "rel-dry"
    assert not target.exists()


def test_rejects_tampered_artifact_before_touching_current(tmp_path: Path, kernel_library: Path) -> None:
    pkg = _build_component_package(tmp_path, kernel_library, mode="ffi", name="pkg-bad")
    (pkg / "_native" / "libsorust_kernel.so").write_bytes(b"corrupted")
    target = tmp_path / "opt-target"
    with pytest.raises(PleskDeployError, match="checksum"):
        deploy_plesk_component(pkg, target, release_id="bad-1", apply=True)
    assert not target.exists()


def test_atomic_deploy_ffi_with_backup_and_real_abi_smoke(tmp_path: Path, kernel_library: Path) -> None:
    pkg_v1 = _build_component_package(tmp_path, kernel_library, mode="ffi", name="pkg-v1")
    target = tmp_path / "opt-target"
    marker = tmp_path / "reload.log"
    reload_cmd = [sys.executable, "-c", f"import pathlib; pathlib.Path({str(marker)!r}).write_text('reloaded')"]

    res1 = deploy_plesk_component(pkg_v1, target, release_id="v1", reload_cmds=[reload_cmd], apply=True)
    assert res1["ok"] is True
    assert res1["rolled_back"] is False
    assert res1["previous_target"] is None
    assert res1["current_target"] == "releases/v1"
    assert res1["smoke_result"]["abi_version"] == 1
    assert os.readlink(target / "current") == "releases/v1"
    assert Path(res1["backup_path"]).is_file()
    assert marker.read_text(encoding="utf-8") == "reloaded"

    pkg_v2 = _build_component_package(tmp_path, kernel_library, mode="ffi", name="pkg-v2")
    res2 = deploy_plesk_component(pkg_v2, target, release_id="v2", apply=True)
    assert res2["ok"] is True
    assert res2["previous_target"] == "releases/v1"
    assert os.readlink(target / "current") == "releases/v2"
    backup_data = json.loads(Path(res2["backup_path"]).read_text(encoding="utf-8"))
    assert backup_data["previous_target"] == "releases/v1"


def test_atomic_deploy_worker_with_exec_mode_and_unix_socket_abi_health(
    tmp_path: Path, kernel_library: Path
) -> None:
    pkg = _build_component_package(tmp_path, kernel_library, mode="worker", name="worker-v1")
    target = tmp_path / "opt-worker"
    sock = tmp_path / "worker.sock"
    with SorustPhpWorkerServer(kernel_library, sock):
        res = deploy_plesk_component(pkg, target, release_id="w1", socket_path=sock, apply=True)
    assert res["ok"] is True
    assert res["smoke_result"]["method"] == "unix_socket"
    assert res["smoke_result"]["abi_version"] == 1
    assert (target / "releases" / "w1" / "_bin" / "demo-worker").stat().st_mode & 0o111


def test_automatic_rollback_on_reload_failure_restores_previous_current(
    tmp_path: Path, kernel_library: Path
) -> None:
    pkg1 = _build_component_package(tmp_path, kernel_library, mode="ffi", name="pkg-r1")
    pkg2 = _build_component_package(tmp_path, kernel_library, mode="ffi", name="pkg-r2")
    target = tmp_path / "opt-rollback-reload"
    assert deploy_plesk_component(pkg1, target, release_id="v1", apply=True)["ok"] is True

    state_file = tmp_path / "reload-calls.txt"
    reload_script = (
        "import os, pathlib, sys; "
        f"p = pathlib.Path({str(state_file)!r}); "
        "cur = os.readlink(sys.argv[1]); "
        "p.write_text((p.read_text() if p.exists() else '') + cur + '\\n'); "
        "sys.exit(2 if 'v2' in cur else 0)"
    )
    failing_reload = [sys.executable, "-c", reload_script, str(target / "current")]
    res2 = deploy_plesk_component(pkg2, target, release_id="v2", reload_cmds=[failing_reload], apply=True)

    assert res2["ok"] is False
    assert res2["rolled_back"] is True
    assert res2["failure_stage"] == "reload"
    assert res2["previous_target"] == "releases/v1"
    assert res2["restored_target"] == "releases/v1"
    assert os.readlink(target / "current") == "releases/v1"
    assert state_file.read_text(encoding="utf-8").splitlines() == ["releases/v2", "releases/v1"]


def test_automatic_rollback_on_abi_mismatch_restores_previous_current(
    tmp_path: Path, kernel_library: Path
) -> None:
    w1 = _build_component_package(tmp_path, kernel_library, mode="worker", name="w-ok")
    w2 = _build_component_package(tmp_path, kernel_library, mode="worker", name="w-bad")
    target = tmp_path / "opt-rollback-abi"
    ok_sock = tmp_path / "ok.sock"
    bad_sock = tmp_path / "bad.sock"
    with SorustPhpWorkerServer(kernel_library, ok_sock):
        assert deploy_plesk_component(w1, target, release_id="w1", socket_path=ok_sock, apply=True)["ok"] is True

    with SorustPhpWorkerServer(kernel_library, bad_sock, abi_override=99):
        res2 = deploy_plesk_component(w2, target, release_id="w2", socket_path=bad_sock, apply=True)

    assert res2["ok"] is False
    assert res2["rolled_back"] is True
    assert res2["failure_stage"] == "abi_smoke"
    assert res2["restored_target"] == "releases/w1"
    assert os.readlink(target / "current") == "releases/w1"


def test_cli_dry_run_apply_and_rollback_exit_codes(tmp_path: Path, kernel_library: Path) -> None:
    env = {**os.environ, "PYTHONPATH": str(_REPO_ROOT / "src")}
    pkg1 = _build_component_package(tmp_path, kernel_library, mode="ffi", name="cli-1")
    pkg2 = _build_component_package(tmp_path, kernel_library, mode="ffi", name="cli-2")
    target = tmp_path / "opt-cli"

    dry = subprocess.run(
        [sys.executable, "-m", "sorust.plesk_deploy", "--package-dir", str(pkg1), "--target", str(target), "--json"],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert dry.returncode == 0
    assert json.loads(dry.stdout)["dry_run"] is True
    assert not target.exists()

    good = subprocess.run(
        [
            sys.executable,
            "-m",
            "sorust.plesk_deploy",
            "--package-dir",
            str(pkg1),
            "--target",
            str(target),
            "--release-id",
            "r1",
            "--apply",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert good.returncode == 0
    assert json.loads(good.stdout)["current_target"] == "releases/r1"

    bad = subprocess.run(
        [
            sys.executable,
            "-m",
            "sorust.plesk_deploy",
            "--package-dir",
            str(pkg2),
            "--target",
            str(target),
            "--release-id",
            "r2",
            "--apply",
            "--smoke-cmd",
            f"{sys.executable} -c 'import sys; sys.exit(3)'",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert bad.returncode == 1
    bad_report = json.loads(bad.stdout)
    assert bad_report["rolled_back"] is True
    assert bad_report["restored_target"] == "releases/r1"
    assert os.readlink(target / "current") == "releases/r1"
