"""Dependency-free verifier for the `sorust.php-component/v1` manifest.

This module is intentionally separate from the dual-artifact runtime so a PHP
consumer can verify a native package without importing Cython or loading Rust.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

__all__ = ["PHP_MODES", "verify_php_component"]

PHP_MODES = {
    "ffi": {"kind": "php-ffi-cdylib", "prefix": "_native/", "suffixes": {".so", ".dylib", ".dll"}, "headers": True},
    "extension": {"kind": "php-extension", "prefix": "_native/", "suffixes": {".so", ".dylib", ".dll"}, "headers": False},
    "worker": {"kind": "php-worker", "prefix": "_bin/", "suffixes": set(), "headers": False},
}
_HASH = re.compile(r"^[a-f0-9]{64}$")
_PACKAGE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*(?:\.[a-zA-Z_][a-zA-Z0-9_]*)*$")
_VERSION = re.compile(r"^[0-9]+\.[0-9]+$")


class PhpComponentError(ValueError):
    """The manifest or a declared artifact is missing, unsafe or inconsistent."""


def _entry(item: Any, prefix: str, suffixes: set[str], *, field: str) -> dict[str, Any]:
    if not isinstance(item, dict) or set(item) != {"path", "sha256"}:
        raise PhpComponentError(f"invalid {field} entry")
    path = item["path"]
    if not isinstance(path, str) or not path.startswith(prefix) or ".." in path or "\\" in path or ":" in path:
        raise PhpComponentError(f"invalid {field} path")
    if "/" in path[len(prefix):]:
        raise PhpComponentError(f"{field} must be a direct child of {prefix}")
    if suffixes and Path(path).suffix not in suffixes:
        raise PhpComponentError(f"invalid {field} suffix")
    if not isinstance(item["sha256"], str) or not _HASH.fullmatch(item["sha256"]):
        raise PhpComponentError(f"invalid {field} sha256")
    return item


def _check_file(root: Path, item: dict[str, Any]) -> None:
    path = root / item["path"]
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        raise PhpComponentError(f"missing or unsafe artifact: {item['path']}")
    if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
        raise PhpComponentError(f"checksum mismatch: {item['path']}")


def verify_php_component(package_dir: str | Path) -> dict[str, Any]:
    """Verify one PHP component package directory and return its manifest."""
    root = Path(package_dir).resolve()
    manifest_path = root / "sorust-artifacts.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise PhpComponentError("sorust-artifacts.json missing or symlinked")
    try:
        manifest = json.loads(manifest_path.read_text())
    except (OSError, ValueError) as error:
        raise PhpComponentError(f"invalid manifest JSON: {error}") from error
    if not isinstance(manifest, dict):
        raise PhpComponentError("manifest must be an object")
    fields = {"schema", "abi_version", "package", "platform", "rustc", "source_sha256", "php", "headers", "artifacts"}
    if set(manifest) != fields:
        raise PhpComponentError("manifest fields are not closed")
    if manifest["schema"] != "sorust.php-component/v1" or manifest["abi_version"] != 1:
        raise PhpComponentError("unsupported schema or ABI")
    if not isinstance(manifest["package"], str) or not _PACKAGE.fullmatch(manifest["package"]):
        raise PhpComponentError("invalid package")
    for key in ("platform", "rustc"):
        if not isinstance(manifest[key], str) or not manifest[key].strip():
            raise PhpComponentError(f"missing {key}")
    if not isinstance(manifest["source_sha256"], str) or not _HASH.fullmatch(manifest["source_sha256"]):
        raise PhpComponentError("invalid source_sha256")

    php = manifest["php"]
    if not isinstance(php, dict) or set(php) - {"mode", "min_version", "max_version", "api", "zts"}:
        raise PhpComponentError("invalid php block")
    mode = php.get("mode")
    if mode not in PHP_MODES:
        raise PhpComponentError("invalid php mode")
    for key in ("min_version", "max_version"):
        if not isinstance(php.get(key), str) or not _VERSION.fullmatch(php[key]):
            raise PhpComponentError(f"invalid {key}")
    if tuple(map(int, php["min_version"].split("."))) > tuple(map(int, php["max_version"].split("."))):
        raise PhpComponentError("min_version is newer than max_version")
    if mode == "extension" and (
        not isinstance(php.get("api"), str) or not php["api"].isdigit() or type(php.get("zts")) is not bool
    ):
        raise PhpComponentError("extension requires numeric api and boolean zts")

    artifacts = manifest["artifacts"]
    if not isinstance(artifacts, list) or len(artifacts) != 1 or not isinstance(artifacts[0], dict):
        raise PhpComponentError("exactly one artifact is required")
    artifact = artifacts[0]
    if set(artifact) != {"kind", "path", "sha256"} or artifact.get("kind") != PHP_MODES[mode]["kind"]:
        raise PhpComponentError("artifact kind does not match php mode")
    _entry({"path": artifact["path"], "sha256": artifact["sha256"]},
           PHP_MODES[mode]["prefix"], PHP_MODES[mode]["suffixes"], field="artifact")

    headers = manifest["headers"]
    if not isinstance(headers, list):
        raise PhpComponentError("headers must be a list")
    if PHP_MODES[mode]["headers"] and not headers:
        raise PhpComponentError("ffi requires a C header")
    if not PHP_MODES[mode]["headers"] and headers:
        raise PhpComponentError("only ffi accepts headers")
    for header in headers:
        _entry(header, "_native/", {".h"}, field="header")
        if not header["path"].endswith(".h"):
            raise PhpComponentError("invalid header suffix")

    for item in [artifact, *headers]:
        _check_file(root, item)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify a sorust.php-component/v1 package")
    parser.add_argument("package_dir", type=Path)
    args = parser.parse_args(argv)
    try:
        manifest = verify_php_component(args.package_dir)
    except PhpComponentError as error:
        print(f"FAIL: {error}")
        return 1
    artifact = manifest["artifacts"][0]
    print(f"OK: {manifest['package']} {manifest['php']['mode']} {artifact['path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
