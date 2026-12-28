---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "atlas-r629-s04-sorust-benchmark",
  "kind": "analysis",
  "version": 1,
  "title": "Atlas r6.29 S04: Sorust CPU, RAM, cold-start, and parity benchmark",
  "status": "proposed",
  "owner": "wellmanifest/sorust",
  "scope": "repository",
  "created": "2026-12-28",
  "updated": "2026-12-28",
  "review_after": "2027-03-28",
  "source_revision": "db043ea1dd715ba081d8f6a406a8c853018a9ef5",
  "affected_repositories": [
    "wellmanifest/sorust"
  ],
  "evidence": [
    "repo://docs/analysis/atlas-r629-s04-sorust-benchmark.json",
    "repo://src/sorust/__init__.py",
    "repo://src/sorust/_compat.py"
  ]
}
---

# Atlas r6.29 S04: Sorust CPU, RAM, cold-start, and parity benchmark

<!-- docs:section question -->
## Question
Does the existing local `wellmanifest/sorust` dual-artifact wheel (`Cython` + `Rust cdylib` C ABI v1) deliver measurable CPU, Python heap, and cold-start gains over stdlib `bytes.split()` while keeping exact semantic parity, and where should rewrites be avoided?

<!-- docs:section scope -->
## Scope
Read-only local qualification of `wellmanifest/sorust` (`db043ea`, `sorust.artifacts/v1`, `abi_version=1`) on `Linux x86_64` (`kernel 6.17.0-41-generic`, `CPython 3.13.12`, `rustc 1.97.1`). No runtime code, build pipeline, or production setting was altered.

<!-- docs:section method -->
## Method
1. Verified artifact integrity via `sorust.verify_artifacts()`.
2. Checked exact semantic parity across 7 edge-case byte payloads (empty, ASCII whitespace set, UTF-8 NBSP `\u00a0`, 10 KB single token, 1000 mixed tokens, `bytes` subclass).
3. Measured 10-trial subprocess cold start (`stdlib`, `rust`, `compiled-python`).
4. Benchmarked throughput (`MB/s`, median/p95 ms) and `tracemalloc` Python peak heap across `1 KiB`, `64 KiB`, `1 MiB`, and `10 MiB` for 5 paths: `bytes.split()`, `count_ascii_tokens` (`compiled-python` and `rust`), and `prepare_ascii_token_counter` (`compiled-python` and `rust`).

<!-- docs:section evidence -->
## Evidence
Complete raw measurements live in [atlas-r629-s04-sorust-benchmark.json](atlas-r629-s04-sorust-benchmark.json). Code inspection confirmed `_kernel()` uses `@lru_cache(maxsize=1)` whereas `_compiled()` is uncached in `src/sorust/__init__.py`.

<!-- docs:section facts -->
## Facts
- **Integrity & Parity**: `verify_artifacts()` passed; `7/7` parity cases returned identical counts across all backends.
- **Cold Start (10 subprocess trials, p50 / p95)**: stdlib `18.87 / 22.22 ms`, Rust C ABI `38.12 / 41.01 ms` (`+19.25 ms`), compiled-python `43.43 / 50.51 ms` (`+24.56 ms`).
- **Throughput & Python Heap (`10 MiB` payload)**:
  - `bytes.split()`: `127.28 ms` (`78.6 MB/s`, `74,421 KiB` heap).
  - `compiled-python` call (uncached): `54.38 ms` (`184.1 MB/s`, `401.24 KiB` heap); at `1 KiB` it regresses to `1.2741 ms` (`0.8 MB/s`) due to per-call SHA-256 verification.
  - `compiled-python` prepared: `45.41 ms` (`220.4 MB/s`, `0.06 KiB` heap; `0.0046 ms` at `1 KiB`).
  - `rust` prepared: `11.02 ms` (`908.6 MB/s`, `0.46 KiB` heap) — `11.5x` faster than `bytes.split()`, `4.1x` faster than prepared Cython, and `161,785x` lower Python heap peak.

<!-- docs:section hypotheses -->
## Hypotheses
Caching `_compiled()` via `@lru_cache` (or routing repeated callers through `prepare_ascii_token_counter`) would remove the `~1.27 ms` / `401 KiB` per-call overhead for `compiled-python` while preserving startup-time artifact checks.

<!-- docs:section limitations -->
## Limitations
- Results cover `linux-x86_64` / `CPython 3.13.12` only; `linux-arm64 / Debian` wheels and PHP FFI/extension/worker paths remain `NOT_RUN`.
- `tracemalloc` tracks Python heap allocations only, not native Rust stack/RSS pages.

<!-- docs:section recommendations -->
## Recommendations
1. **Do not rewrite `< 64 KiB` one-shot CLIs**: `+19.25 ms` import latency outweighs compute savings.
2. **Use Rust C ABI for `>= 64 KiB` / streaming / memory-constrained daemons**: `11.5x` speed and near-zero Python heap (`0.46 KiB`) eliminate GC pressure.
3. **Require `prepare_ascii_token_counter()` in hot loops** and open a separate scoped ticket if caching `_compiled()` is desired.
