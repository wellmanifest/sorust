# Ticket 032: Add Plesk PHP component deployment wrapper script

- **ID**: ticket-032
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-13
- **Related issue**: `wellmanifest/sorust#29` (`PLF-19993`)

## Goal and scope

Add the executable Plesk operations entrypoint
`infra/plesk/deploy-php-component.sh` (workstream `infrastructure`) delegating to
`python -m sorust.plesk_deploy` (paired with PR `#35` / `ticket-031`) for verified
atomic component rollout, reload hooks, ABI verification, and automatic rollback.

## Acceptance criteria

- [x] AC-01: Executable `infra/plesk/deploy-php-component.sh` passes `bash -n` and delegates safely to `sorust.plesk_deploy`.
- [x] AC-02: Ticket adheres cleanly to `infrastructure` workstream scope and passes `./project/governance-check.sh --base origin/main`.
