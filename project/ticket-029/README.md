# Ticket 029: Add native, worker, and fallback PHP parity corpus runner and tests

- **ID**: ticket-029
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-13
- **Related issue**: `wellmanifest/sorust#30` (`PLF-19995` 1/2)

## Goal and scope

Add a deterministic native/worker/fallback PHP parity corpus and CLI runner
(`src/sorust/php_parity.py`) plus regression tests (`tests/test_php_parity.py`)
verifying semantic parity between the Rust `sorust-kernel` C ABI library (`ffi`
and `AF_UNIX` `worker` modes), automatic PHP `fallback` recovery, and non-zero
failure on semantic divergence.

## Acceptance criteria

- [x] AC-01: Deterministic >=200-case parity corpus covering ASCII whitespace, NUL, UTF-8 NBSP, and high-byte boundaries without secrets (`sorust.php_parity.default_token_corpus`).
- [x] AC-02: Strict `native` (PHP FFI), `worker` (`AF_UNIX` NDJSON socket), and `fallback` execution modes verified against PHP reference implementation (`tests/test_php_parity.py`).
- [x] AC-03: Semantic regressions, ABI mismatches, broken worker payloads, and missing worker sockets in strict mode are explicitly detected and exit non-zero via `python -m sorust.php_parity`.
