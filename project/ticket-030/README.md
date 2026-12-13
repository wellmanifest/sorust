# Ticket 030: Add CI workflow gate for native, worker, and fallback PHP parity

- **ID**: ticket-030
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-13
- **Related issue**: `wellmanifest/sorust#30` (`PLF-19995` 1/2)

## Goal and scope

Add `.github/workflows/php-parity.yml` (workstream `infrastructure`) as a read-only
CI gate building `sorust-kernel`, running PHP FFI selftest and component manifest
verification, and executing `tests/test_php_parity.py` plus `sorust.php_parity`
across `native`, `worker`, and `fallback` modes to block semantic regressions.

## Acceptance criteria

- [x] AC-01: SHA-pinned workflow `.github/workflows/php-parity.yml` runs on `pull_request`, `push` to `main`, and `workflow_dispatch` with `permissions: contents: read`.
- [x] AC-02: Workflow builds `crates/sorust-kernel` cdylib, validates PHP FFI selftest (`examples/php-plesk/ffi-selftest.sh`) and `tests/test_php_component.py`, and executes `tests/test_php_parity.py` + `python -m sorust.php_parity --modes native,worker,fallback` when present.
