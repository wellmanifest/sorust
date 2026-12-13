"""Tests for native/worker/fallback PHP parity corpus and regression detection."""

from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from sorust.php_parity import (
    SorustPhpWorkerServer,
    default_token_corpus,
    reference_count_ascii_tokens,
    run_parity_suite,
    run_php_parity,
)

_REPO_ROOT = Path(__file__).resolve().parents[1]
_HEADER_DECL = (
    "uint32_t sorust_abi_version(void);\n"
    "int32_t sorust_count_ascii_tokens_v1(const uint8_t *input, size_t length, uint64_t *output);\n"
)


@pytest.fixture(scope="module")
def kernel_library() -> Path:
    """Build release `sorust-kernel` cdylib once per test module and verify presence."""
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


def _build_ffi_package(root: Path, lib_path: Path) -> Path:
    pkg = root / "ffi-pkg"
    (pkg / "_native").mkdir(parents=True)
    header = pkg / "_native" / "sorust_kernel.h"
    header.write_text(_HEADER_DECL, encoding="utf-8")
    target_lib = pkg / "_native" / "libsorust_kernel.so"
    shutil.copyfile(lib_path, target_lib)
    manifest = {
        "schema": "sorust.php-component/v1",
        "abi_version": 1,
        "package": "sorust_kernel_php",
        "platform": "linux_x86_64",
        "rustc": "1.97.1",
        "source_sha256": "a" * 64,
        "php": {"mode": "ffi", "min_version": "8.1", "max_version": "8.4"},
        "headers": [{"path": "_native/sorust_kernel.h", "sha256": hashlib.sha256(header.read_bytes()).hexdigest()}],
        "artifacts": [
            {
                "kind": "php-ffi-cdylib",
                "path": "_native/libsorust_kernel.so",
                "sha256": hashlib.sha256(target_lib.read_bytes()).hexdigest(),
            }
        ],
    }
    (pkg / "sorust-artifacts.json").write_text(json.dumps(manifest), encoding="utf-8")
    return pkg


def test_default_corpus_covers_edge_cases_and_size() -> None:
    corpus = default_token_corpus()
    assert len(corpus) >= 200
    raw_by_id = {entry["id"]: base64.b64decode(entry["input_b64"]) for entry in corpus}
    for required in (
        b"",
        b" ",
        b"\t",
        b"\n",
        b"\x0b",
        b"\x0c",
        b"\r",
        b"\x00",
        b"\xc2\xa0",
        b"\xff",
    ):
        assert required in raw_by_id.values()
    for entry in corpus:
        payload = base64.b64decode(entry["input_b64"])
        assert entry["expected"] == reference_count_ascii_tokens(payload)


def test_native_ffi_mode_matches_php_reference_across_corpus(tmp_path: Path, kernel_library: Path) -> None:
    pkg = _build_ffi_package(tmp_path, kernel_library)
    suite = run_parity_suite(library=kernel_library, package_dir=pkg, modes=("native",))
    assert suite["ok"] is True
    assert suite["corpus_size"] >= 200
    native = suite["results"]["native"]
    assert native["ok"] is True
    assert native["failed"] == 0
    assert native["passed"] == native["total"] >= 200
    assert native["abi_version"] == 1


def test_worker_unix_socket_mode_matches_php_reference_across_corpus(tmp_path: Path, kernel_library: Path) -> None:
    sock = tmp_path / "worker.sock"
    with SorustPhpWorkerServer(kernel_library, sock):
        report = run_php_parity(mode="worker", library=kernel_library, socket_path=sock)
    assert report["ok"] is True
    assert report["failed"] == 0
    assert report["passed"] == report["total"] >= 200
    assert report["fallback_count"] == 0
    assert report["abi_version"] == 1


def test_fallback_mode_recovers_on_missing_and_broken_worker(tmp_path: Path, kernel_library: Path) -> None:
    absent = run_php_parity(mode="fallback", library=kernel_library, socket_path=tmp_path / "missing.sock")
    assert absent["ok"] is True
    assert absent["failed"] == 0
    assert absent["fallback_count"] == absent["total"] >= 200
    assert absent["fallback_reasons"]

    broken_sock = tmp_path / "broken.sock"
    with SorustPhpWorkerServer(kernel_library, broken_sock, broken_response=True):
        broken = run_php_parity(mode="fallback", library=kernel_library, socket_path=broken_sock)
    assert broken["ok"] is True
    assert broken["failed"] == 0
    assert broken["fallback_count"] == broken["total"] >= 200
    assert broken["fallback_reasons"]

    bad_abi_sock = tmp_path / "abi.sock"
    with SorustPhpWorkerServer(kernel_library, bad_abi_sock, abi_override=99):
        bad_abi = run_php_parity(mode="fallback", library=kernel_library, socket_path=bad_abi_sock)
    assert bad_abi["ok"] is True
    assert bad_abi["failed"] == 0
    assert bad_abi["fallback_count"] == bad_abi["total"] >= 200
    assert bad_abi["fallback_reasons"]


def test_semantic_regression_is_detected_and_blocked(tmp_path: Path, kernel_library: Path) -> None:
    drift_sock = tmp_path / "drift.sock"
    with SorustPhpWorkerServer(kernel_library, drift_sock, drift_offset=1):
        drifted = run_php_parity(mode="worker", library=kernel_library, socket_path=drift_sock)
    assert drifted["ok"] is False
    assert drifted["failed"] == drifted["total"] >= 200
    assert drifted["mismatches"]
    first = drifted["mismatches"][0]
    assert {"id", "expected", "actual"}.issubset(first)
    assert first["actual"] == first["expected"] + 1

    corrupted = [
        {"id": "corrupted-case", "input_b64": base64.b64encode(b"alpha beta").decode("ascii"), "expected": 999}
    ]
    native_bad = run_php_parity(mode="native", library=kernel_library, corpus=corrupted)
    assert native_bad["ok"] is False
    assert native_bad["failed"] == 1
    assert native_bad["mismatches"][0]["id"] == "corrupted-case"

    missing_worker = run_php_parity(mode="worker", library=kernel_library, socket_path=tmp_path / "no-such.sock")
    assert missing_worker["ok"] is False
    assert missing_worker["error"]


def test_php_parity_cli_passes_and_blocks_regression(tmp_path: Path, kernel_library: Path) -> None:
    env = {**os.environ, "PYTHONPATH": str(_REPO_ROOT / "src")}
    ok_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "sorust.php_parity",
            "--library",
            str(kernel_library),
            "--modes",
            "native,worker,fallback",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert ok_proc.returncode == 0, ok_proc.stderr or ok_proc.stdout
    ok_report = json.loads(ok_proc.stdout)
    assert ok_report["ok"] is True
    assert set(ok_report["results"]) == {"native", "worker", "fallback"}

    bad_corpus = tmp_path / "bad-corpus.json"
    bad_corpus.write_text(json.dumps([{"id": "reg-0", "input": "one two", "expected": 7}]), encoding="utf-8")
    bad_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "sorust.php_parity",
            "--library",
            str(kernel_library),
            "--corpus",
            str(bad_corpus),
            "--modes",
            "native",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert bad_proc.returncode == 1
    bad_report = json.loads(bad_proc.stdout)
    assert bad_report["ok"] is False
    assert bad_report["results"]["native"]["mismatches"][0]["id"] == "reg-0"
