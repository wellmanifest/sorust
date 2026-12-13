# Ticket 034: Add private-audit script wrapper and scheduled CI workflow

- **ID**: ticket-034
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-13
- **Related issue**: `wellmanifest/sorust#31` (`PLF-19996`)

## Goal and scope

Add executable `infra/audit/private-audit.sh` and SHA-pinned GitHub Actions
workflow `.github/workflows/privacy-audit.yml` (workstream `infrastructure`,
paired with `ticket-033`) to run privacy audit unit/mock tests on PRs/pushes
and fail loudly on public exposure or missing access during scheduled/manual
live audits of all 14 PHP/Plesk adopter repositories.

## Acceptance criteria

- [x] AC-01: Executable `infra/audit/private-audit.sh` passes `bash -n` and invokes `sorust.privacy_audit` against `docs/information/sorust-php-plesk-adoption-matrix.md` (with fallback to `examples/php-plesk/private-audit.sh`).
- [x] AC-02: SHA-pinned `.github/workflows/privacy-audit.yml` validates unit/mock tests on `pull_request`/`push` and enforces live audit via `SORUST_PRIVACY_AUDIT_TOKEN` on `schedule`/`workflow_dispatch`.
