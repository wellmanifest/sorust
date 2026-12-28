# Ticket 040: Atlas r6.29 S04 Sorust CPU/RAM/cold-start and parity benchmark report

- **ID**: ticket-040
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-28

## Goal and scope

Publish the read-only Atlas r6.29 S04 local benchmark report (`docs/analysis/atlas-r629-s04-sorust-benchmark.md` and companion JSON) comparing `bytes.split()`, `compiled-python` (call and prepared), and `rust` C ABI v1 across cold start, throughput, Python heap (`tracemalloc`), and 7-case semantic parity on `linux-x86_64`, without modifying runtime code.

## Acceptance criteria

- [x] AC-01: Benchmark data (cold start, throughput, Python heap, 7/7 parity, `verify_artifacts()`, and `NOT_RUN` disclosures) is recorded in `docs/analysis/atlas-r629-s04-sorust-benchmark.md` and `.json`.
- [x] AC-02: `docs/README.md` indexes the analysis deliverable and `project/governance-check.sh` passes cleanly.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 50 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
