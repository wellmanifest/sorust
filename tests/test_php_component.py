import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from sorust.php_component import PhpComponentError, verify_php_component


def build(tmp_path: Path, mode: str = "ffi", **changes) -> Path:
    root = tmp_path / mode
    (root / "_native").mkdir(parents=True)
    (root / "_native/demo.h").write_bytes(b"int demo(void);\n")
    artifact = "_native/libdemo.so" if mode != "worker" else "_bin/demo-worker"
    if artifact.startswith("_bin/"):
        (root / "_bin").mkdir()
    path = root / artifact
    path.write_bytes(b"native")
    php = {"mode": mode, "min_version": "8.1", "max_version": "8.4"}
    headers = []
    kind = "php-ffi-cdylib"
    if mode == "ffi":
        headers = [{"path": "_native/demo.h", "sha256": hashlib.sha256((root / "_native/demo.h").read_bytes()).hexdigest()}]
    elif mode == "extension":
        kind = "php-extension"
        php.update(api="20240924", zts=False)
    else:
        kind = "php-worker"
    manifest = {
        "schema": "sorust.php-component/v1",
        "abi_version": 1,
        "package": "demo_php",
        "platform": "linux_x86_64",
        "rustc": "1.97.1",
        "source_sha256": "a" * 64,
        "php": php,
        "headers": headers,
        "artifacts": [{"kind": kind, "path": artifact, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}],
    }
    manifest.update(changes)
    (root / "sorust-artifacts.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


@pytest.mark.parametrize("mode", ["ffi", "extension", "worker"])
def test_php_component_modes_verify(tmp_path, mode):
    root = build(tmp_path, mode)
    assert verify_php_component(root)["php"]["mode"] == mode


def test_php_component_rejects_tampered_artifact(tmp_path):
    root = build(tmp_path)
    (root / "_native/libdemo.so").write_bytes(b"tampered")
    with pytest.raises(PhpComponentError, match="checksum"):
        verify_php_component(root)


@pytest.mark.parametrize("changes", [
    {"php": {"mode": "extension", "min_version": "8.1", "max_version": "8.4"}},
    {"php": {"mode": "worker", "min_version": "9.0", "max_version": "8.4"}},
    {"headers": [{"path": "../escape.h", "sha256": "b" * 64}]},
    {"artifacts": [{"kind": "php-worker", "path": "_bin/demo", "sha256": "c" * 64}]},
])
def test_php_component_rejects_invalid_manifests(tmp_path, changes):
    root = build(tmp_path)
    manifest_path = root / "sorust-artifacts.json"
    manifest = json.loads(manifest_path.read_text())
    manifest.update(changes)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(PhpComponentError):
        verify_php_component(root)


def test_php_component_cli_reports_success_and_failure(tmp_path):
    root = build(tmp_path)
    env = {"PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
    ok = subprocess.run([sys.executable, "-m", "sorust.php_component", str(root)], capture_output=True, text=True, env={**__import__("os").environ, **env})
    assert ok.returncode == 0 and ok.stdout.startswith("OK:")
    (root / "_native/libdemo.so").write_bytes(b"tampered")
    bad = subprocess.run([sys.executable, "-m", "sorust.php_component", str(root)], capture_output=True, text=True, env={**__import__("os").environ, **env})
    assert bad.returncode == 1 and bad.stdout.startswith("FAIL:")
