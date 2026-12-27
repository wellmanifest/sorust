# Sorust Error Catalog

Consumer-facing index of runtime exceptions raised by `wellmanifest/sorust` under `src/sorust/`.

`sorust` does not currently emit custom string error codes; manifest validation, native artifact verification, PHP/Rust parity checks, Plesk deployment, and privacy audits raise typed exception classes and standard Python exceptions with explicit diagnostic messages.

## Custom Exception Classes

| Class | Module | Purpose |
|---|---|---|
| `NativeArtifactError` | [`src/sorust/__init__.py`](../src/sorust/__init__.py) | Native artifact manifest/loading failures |
| `PhpComponentError` | [`src/sorust/php_component.py`](../src/sorust/php_component.py) | PHP component manifest, path, schema, or SHA-256 verification failures |
| `ParityError` | [`src/sorust/php_parity.py`](../src/sorust/php_parity.py) | Native worker vs fallback PHP parity verification failures |
| `PleskDeployError` | [`src/sorust/plesk_deploy.py`](../src/sorust/plesk_deploy.py) | Plesk component deployment, symlink, ABI smoke, or health-probe failures |
| `PrivacyAuditError` | [`src/sorust/privacy_audit.py`](../src/sorust/privacy_audit.py) | Adoption matrix parsing or repository slug validation failures |

## Module Exceptions

| Module | Source | Exception | Condition |
|---|---|---|---|
| `sorust.__init__` | [`src/sorust/__init__.py:34-118`](../src/sorust/__init__.py#L34) | `ValueError`, `NativeArtifactError` | Non-canonical/unsafe resource or artifact paths, missing manifest v2 resources, conflicting resource paths, invalid Rust component metadata/ABI/library entries, or missing required native artifact kinds |
| `sorust._compat` | [`src/sorust/_compat.py:10`](../src/sorust/_compat.py#L10) | `TypeError` | Expected `bytes` input |
| `sorust.backend` | [`src/sorust/backend.py:27-101`](../src/sorust/backend.py#L27) | `ValueError` | Missing/conflicting `rust-manifest` or `rust-component`, invalid `tool.sorust` fields, duplicate/out-of-package `python-modules`, invalid Rust library name, escaping manifest path, missing `Cargo.lock`, missing/unsafe source, conflicting local headers, or invalid `rust-component` pin metadata |
| `sorust.php_component` | [`src/sorust/php_component.py:34-78`](../src/sorust/php_component.py#L34) | `PhpComponentError` | Invalid entry/path/suffix/SHA-256, missing/unsafe/mismatched artifact, missing/symlinked `sorust-artifacts.json`, invalid JSON, non-closed fields, unsupported schema/ABI, invalid package, or missing/invalid `source_sha256` |
| `sorust.php_parity` | [`src/sorust/php_parity.py:93-433`](../src/sorust/php_parity.py#L93) | `ParityError` | Empty/invalid corpus entry, native kernel non-zero status, mode mismatch/unsupported mode, manifest verification failure, PHP runner non-zero exit or invalid output, or no modes specified |
| `sorust.plesk_deploy` | [`src/sorust/plesk_deploy.py:38-260`](../src/sorust/plesk_deploy.py#L38) | `PleskDeployError` | Invalid `release_id`, non-symlink `current` path, empty command, manifest verification failure, smoke command failure, missing artifact, ABI load/mismatch error, missing socket/smoke probe config, worker probe failure/mismatch, or release already active |
| `sorust.privacy_audit` | [`src/sorust/privacy_audit.py:58-189`](../src/sorust/privacy_audit.py#L58) | `PrivacyAuditError` | Unreadable adoption matrix, missing privacy section or audit block, invalid/empty repository list or slug |
| `sorust.rust_backend` | [`src/sorust/rust_backend.py:34`](../src/sorust/rust_backend.py#L34) | `ValueError` | In-place editable build requested (only installable wheels are supported) |

## See Also

- Documentation index: [`docs/README.md`](../docs/README.md)
- Repository overview: [`README.md`](../README.md)
- Release configuration: [`goal.yaml`](../goal.yaml)
