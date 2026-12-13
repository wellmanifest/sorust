# Ticket 031: Add automated Plesk PHP component deployer with ABI smoke test and rollback

- **ID**: ticket-031
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-13
- **Related issue**: `wellmanifest/sorust#29` (`PLF-19993`)

## Goal and scope

Implement `src/sorust/plesk_deploy.py` and `tests/test_plesk_deploy.py` to automate
deployment of verified `sorust.php-component/v1` packages on Plesk with release
backup metadata, atomic `current` symlink swap, systemd/PHP-FPM reload hooks,
post-reload ABI smoke verification (`ffi`/`extension` cdylib or `worker` Unix
socket health), and automatic rollback restoring the previous `current` target on failure.

## Acceptance criteria

- [x] AC-01: Validates `sorust.php-component/v1` manifest and SHA-256 digests via `verify_php_component` before touching target state (`--dry-run` and `--apply`).
- [x] AC-02: Records backup metadata, stages release atomically under `releases/<release_id>`, swaps `current` via `os.replace`, and executes reload hooks.
- [x] AC-03: Runs post-reload ABI smoke test (`sorust_abi_version` or worker Unix-socket health) and automatically restores `previous_target` + reloads on failure.
