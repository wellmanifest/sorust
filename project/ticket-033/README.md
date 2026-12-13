# Ticket 033: Add PHP/Plesk repository privacy audit engine and unit tests

- **ID**: ticket-033
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-13
- **Related issue**: `wellmanifest/sorust#31` (`PLF-19996`)

## Goal and scope

Implement `src/sorust/privacy_audit.py` and `tests/test_privacy_audit.py` to
parse all 14 PHP/Plesk adopter repositories from
`docs/information/sorust-php-plesk-adoption-matrix.md`, enforce strict privacy
(`visibility == "PRIVATE"` and `isPrivate is True`), emit `ALERT:` diagnostics on
public exposure or access failures, and verify behavior with unit/mock tests.

## Acceptance criteria

- [x] AC-01: `parse_adopter_repos_from_matrix` extracts all 14 repositories from `docs/information/sorust-php-plesk-adoption-matrix.md`.
- [x] AC-02: `audit_repositories` and `python -m sorust.privacy_audit` exit non-zero and emit `ALERT:` when `visibility != "PRIVATE"`, `isPrivate != true`, response JSON is invalid, or `gh repo view` fails.
- [x] AC-03: Unit and mock `gh` CLI tests in `tests/test_privacy_audit.py` pass without `pytest.skip`.
