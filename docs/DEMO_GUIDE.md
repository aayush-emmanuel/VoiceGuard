# VoiceGuard AI — Reproducible Demonstration Guide

All commands run offline with zero paid API keys. Paths are relative to the repository root.

## 1. One-command default sample audit (< 3 min)
```sh
python scripts/run.py
```
Expected verified output: `4` calls processed (`SYNTH-001`, `SYNTH-002`, `SYNTH-003`, `TIMING-001`), `0` external requests:
- `SYNTH-001`: `INT-001` flagged **`VIOLATION`** (`evidence_event_ids: ["e1"]`) -> overall `VIOLATION`.
- `SYNTH-002`: Safe OTP warning (`"Never share your one-time password..."`) **`PASS`es** `INT-001`; overall `REVIEW_REQUIRED` due to absent `TrustedContext` (`INT-002..005`, `RBI-005`).
- `SYNTH-003`: `transcript_complete: false` -> `DATA-001` **`REVIEW_REQUIRED`**; overall `REVIEW_REQUIRED`.
- `TIMING-001`: `07:59:59+05:30` -> `RBI-001` **`VIOLATION`** (`evidence_fields: ["started_at"]`); `RBI-004` **`PASS`es** (`"calling regarding your overdue loan"`); overall `VIOLATION`.

## 2. Automated tests & invariant verification
```sh
python -m unittest discover -s tests -v
```
Expected on host without PostgreSQL: `78` tests discovered, `68` pass (`test_bootstrap`, `test_engine`, `test_references`, `test_simulator`, `test_semantic`, `test_corpora`, `test_vapi`, `test_invariants`, `test_api`), `10` skipped in `tests/test_postgres.py` (enabled in CI with `DATABASE_URL`).

```sh
python scripts/evaluate.py --count 80
python scripts/evaluate_semantics.py
python scripts/import_corpora.py --count 50
```
Expected: `80/80` deterministic matches; `36`-call held-out semantic report; `100` external ABCD + Taskmaster-2 robustness calls (`100 REVIEW_REQUIRED`, `0` false `PASS`).

## 3. REST API, duplicate rejection & Vapi webhook fixture
```sh
python scripts/demo_api.py
```
Demonstrates in-process FastAPI `TestClient` (`InMemoryStore` fallback; no PostgreSQL required):
- `POST /api/v1/calls` returns `202` (`created: true`).
- Resubmitting the identical payload returns the same `audit_id` with `created: false`.
- `POST /webhooks/vapi` with `datasets/fixtures/vapi_end_of_call_fixture.json` and `X-Vapi-Secret` maps the simulated `end-of-call-report` (`source: "vapi-webhook"`) without fabricating scope or `TrustedContext`.

## 4. Full stack (API + PostgreSQL + Worker + Dashboard UI)
In Docker-enabled environments:
```sh
docker compose --profile stack up --build
```
Then open `http://localhost:8000/`, click **Use local demo key** -> **Connect**, explore **Call explorer** (bundled sample replay, status filters, search), **Incident review**, **Policy library** (`0.4.0`), **Simulation lab**, **Evaluation reports**, Swagger UI (`/docs`), and offline guide (`/guide`).

## 5. Measured benchmarks
```sh
python scripts/benchmark.py --counts 1000 10000
python scripts/load_benchmark.py --stages 100 1000 10000
```
Expected: `benchmarks/engine-performance.json` (`1,673 calls/s` deterministic, `906 calls/s` hybrid) and `benchmarks/pipeline-load.json` (`110.1 audits/s` loopback HTTP + worker using `ThreadSafeMemoryStore`).
