#!/usr/bin/env python3
"""Verify a Sorust PHP component manifest without third-party packages."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

MODES = {
    "ffi": {"kind": "php-ffi-cdylib", "suffixes": {".so", ".dylib", ".dll"}},
    "extension": {"kind": "php-extension", "suffixes": {".so", ".dylib", ".dll"}},
    "worker": {"kind": "php-worker", "suffixes": set()},
}
PACKAGE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*(?:\.[a-zA-Z_][a-zA-Z0-9_]*)*$")
HASH = re.compile(r"^[a-f0-9]{64}$")
VERSION = re.compile(r"^[0-9]+\.[0-9]+$")


class Invalid(ValueError):
    pass


def _entry(item, keys, path_prefix):
    if not isinstance(item, dict) or set(item) != keys:
        raise Invalid("invalid manifest entry")
    if not isinstance(item["path"], str) or not item["path"].startswith(path_prefix):
        raise Invalid("invalid artifact path")
    if "/" in item["path"][len(path_prefix):] or ".." in item["path"]:
        raise Invalid("artifact must be a direct child")
    if not HASH.fullmatch(item.get("sha256", "")):
        raise Invalid("invalid sha256")
    return item


def verify(root: Path) -> dict:
    manifest_path = root / "sorust-artifacts.json"
    manifest = json.loads(manifest_path.read_text())
    required = {"schema", "abi_version", "package", "platform", "rustc", "source_sha256", "php", "headers", "artifacts"}
    if set(manifest) != required:
        raise Invalid("manifest fields are not closed")
    if manifest["schema"] != "sorust.php-component/v1" or manifest["abi_version"] != 1:
        raise Invalid("unsupported schema or ABI")
    if not PACKAGE.fullmatch(manifest["package"]):
        raise Invalid("invalid package")
    for key in ("platform", "rustc"):
        if not isinstance(manifest[key], str) or not manifest[key]:
            raise Invalid(f"missing {key}")
    if not HASH.fullmatch(manifest["source_sha256"]):
        raise Invalid("invalid source digest")
    php = manifest["php"]
    if not isinstance(php, dict) or set(php) - {"mode", "min_version", "max_version", "api", "zts"}:
        raise Invalid("invalid php block")
    mode = php.get("mode")
    if mode not in MODES:
        raise Invalid("invalid php mode")
    for key in ("min_version", "max_version"):
        if not isinstance(php.get(key), str) or not VERSION.fullmatch(php[key]):
            raise Invalid(f"invalid {key}")
    if tuple(map(int, php["min_version"].split("."))) > tuple(map(int, php["max_version"].split("."))):
        raise Invalid("min_version is newer than max_version")
    if mode == "extension" and (not isinstance(php.get("api"), str) or not php["api"].isdigit() or type(php.get("zts")) is not bool):
        raise Invalid("extension requires api and zts")
    artifacts = manifest["artifacts"]
    if not isinstance(artifacts, list) or len(artifacts) != 1:
        raise Invalid("exactly one artifact is required")
    artifact = _entry(artifacts[0], {"kind", "path", "sha256"}, "_native/" if mode != "worker" else "_bin/")
    if artifact["kind"] != MODES[mode]["kind"]:
        raise Invalid("artifact kind does not match php mode")
    if MODES[mode]["suffixes"] and Path(artifact["path"]).suffix not in MODES[mode]["suffixes"]:
        raise Invalid("invalid artifact suffix")
    headers = manifest["headers"]
    if not isinstance(headers, list):
        raise Invalid("headers must be a list")
    if mode == "ffi" and not headers:
        raise Invalid("ffi requires a C header")
    if mode != "ffi" and headers:
        raise Invalid("only ffi accepts headers")
    for header in headers:
        _entry(header, {"path", "sha256"}, "_native/")
        if not header["path"].endswith(".h"):
            raise Invalid("invalid header suffix")
    for item in [artifact, *headers]:
        path = root / item["path"]
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
            raise Invalid(f"unsafe or missing artifact {item['path']}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise Invalid(f"checksum mismatch for {item['path']}")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package_dir", type=Path)
    args = parser.parse_args()
    try:
        manifest = verify(args.package_dir.resolve())
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"FAIL: {error}")
        return 1
    print(f"OK: {manifest['package']} {manifest['php']['mode']} {manifest['artifacts'][0]['path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
