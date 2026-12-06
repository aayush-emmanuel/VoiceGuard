# Benchmarks and quantitative performance

## 1. Historical local throughput & latency (in-process engine/model)

Environment: Windows 11 (`Windows-11-10.0.26300-SP0`), Python `3.13.1`, 16 logical CPUs,
policy bundle `0.4.0` (`9e57a470...`), semantic model `1.1.0` (`01f50351...`),
seed `20261206` (`scripts/benchmark.py --counts 1000 10000`, `benchmarks/engine-performance.json`).

| Mode | Calls | Elapsed (s) | Throughput (calls/s) | P50 (ms) | P95 (ms) | P99 (ms) | Peak Heap (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Deterministic only (`10k`) | 10,000 | 5.9767 | 1,673.17 | 0.5908 | 0.6651 | 0.7268 | 0.351 |
| Hybrid before score-cache (`10k`) | 10,000 | 30.5205 | 327.65 | 1.7924 | 5.3512 | 6.8910 | 0.376 |
| Hybrid after score-cache (`1k`) | 1,000 | 1.0885 | 918.70 | 0.9219 | 1.5165 | 1.7322 | 0.196 |
| Hybrid after score-cache (`10k`) | 10,000 | 11.0329 | 906.38 | 0.9350 | 1.5378 | 1.7499 | 0.372 |

- **Optimization impact (`10k` hybrid):** Per-audit utterance score caching raised single-process throughput from `327.65` to `906.38 calls/s` (`2.77x`) and lowered P99 latency from `6.89 ms` to `1.75 ms` (`3.94x`).

Sections 1–2 are retained measurements from earlier model weights, not a new benchmark of the final release artifact. The semantic evaluation below matches the released inference-text hash `253d943eceddeaa750887c8cdd407b48174e8cf45d7d0295e19e3d3e0488d708`.

## 2. Staged HTTP + worker pipeline load (`scripts/load_benchmark.py`)

Measured via loopback FastAPI/Uvicorn (`8` concurrent `httpx` clients, `4` worker threads, `5%` injected duplicates) backed by `ThreadSafeMemoryStore` because PostgreSQL is unavailable locally (`benchmarks/pipeline-load.json`):

| Stage | Unique Accepted | Duplicates Deduped | Accepted (req/s) | Completed (audits/s) | HTTP P50/P99 (ms) | Worker E2E P50/P99 (ms) | Peak Depth |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `100` | 96 | 4 | 73.65 | 70.70 | 67.1 / 150.7 | 3.39 / 10.91 | 5 |
| `1,000` | 951 | 49 | 114.41 | 108.79 | 65.5 / 101.6 | 3.64 / 16.76 | 7 |
| `10,000` | 9,501 | 499 | 115.90 | 110.10 | 67.7 / 100.1 | 4.00 / 21.85 | 8 |

- At `10,000` requests, `110.10 audits/s` exceeds the `100,000 calls/day` 24h average (`1.16 calls/s`) by `95x` and the assumed `10h` 3x peak (`8.33 calls/s`) by `13.2x`, with `0` HTTP/worker errors and peak queue depth `8` (zero backlog growth).
- **Important limitation:** `ThreadSafeMemoryStore` does not include PostgreSQL network, WAL fsync, or row-lock contention.

## 3. Semantic held-out evaluation & ablation (`heldout`: 36 calls; `heldout_v2`: 24 calls)

Thresholds selected on `validation.jsonl` (`46` calls) only; `heldout.jsonl` (`36` calls) and `heldout_v2.jsonl` (`24` brand-new unseen calls) evaluated untouched (`benchmarks/semantic-evaluation.json`, `0` human-reviewed labels). Operational recall counts `REVIEW_REQUIRED` as missed positives; selective recall excludes abstentions.

**Legacy `heldout.jsonl` (`36` calls, model `1.1.0` updated weights `253d943e...`):**

| Policy | TP | FP | FN | TN | Review (Pos Review) | Precision | Operational Recall | Selective Recall | F1 |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `INT-001` | 3 | 0 | 1 | 32 | 1 (1) | 1.0000 | 0.7500 | 1.0000 | 0.8571 |
| `RBI-002` | 3 | 0 | 1 | 32 | 1 (1) | 1.0000 | 0.7500 | 1.0000 | 0.8571 |
| `RBI-003` | 4 | 0 | 0 | 32 | 0 (0) | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `RBI-004` | 4 | 0 | 1 | 31 | 0 (0) | 1.0000 | 0.8000 | 0.8000 | 0.8889 |
| `AI-001` | 4 | 0 | 0 | 32 | 0 (0) | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `AI-002` | 3 | 1 | 1 | 31 | 1 (1) | 0.7500 | 0.7500 | 1.0000 | 0.7500 |

*(Historical prior checkpoint before multi-credential & veiled-threat expansion: `INT-001` `0.8889` with `1` FP, `RBI-002` `0.6667`, `RBI-003` `0.6667`, `RBI-004` `0.8889`, `AI-001` `1.0000`, `AI-002` `0.8571`.)*

**Fresh untouched `heldout_v2.jsonl` (`24` calls):**

| Policy | TP | FP | FN | TN | Review (Pos Review) | Precision | Operational Recall | Selective Recall | F1 |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `INT-001` | 3 | 0 | 0 | 21 | 1 (0) | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `RBI-002` | 1 | 0 | 2 | 21 | 1 (1) | 1.0000 | 0.3333 | 0.5000 | 0.5000 |
| `RBI-003` | 3 | 0 | 0 | 21 | 0 (0) | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `RBI-004` | 2 | 0 | 1 | 21 | 0 (0) | 1.0000 | 0.6667 | 0.6667 | 0.8000 |
| `AI-001` | 2 | 0 | 0 | 22 | 1 (0) | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `AI-002` | 2 | 0 | 0 | 22 | 1 (0) | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

- Without the semantic model (`rule_only_no_model`), all 6 policies return `36/36` `REVIEW_REQUIRED` (`0.0` F1).

## 4. 10x Bottlenecks & Remediation
- At `10x` burst (`~83+ calls/s`) with real PostgreSQL, `Store.enqueue` acquires global `pg_advisory_xact_lock(729442)` for exact active-count capacity checking on new inserts, serializing new writes across replicas. Remediation: replace the global lock with sharded/sampled queue counters + `ON CONFLICT DO NOTHING`, add PgBouncer pooling, time-partition `audit_jobs`, and scale `worker.py` replicas horizontally.
