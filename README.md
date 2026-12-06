# VoiceGuard AI

**Yubi Problem 4 — AI Voice Agent Safety & Invariant Verification**

[GitHub repository](https://github.com/aayush-emmanuel/VoiceGuard)

Status: verified offline deterministic + 6-policy local semantic audit engine, FastAPI/PostgreSQL durable queue, Vapi webhook fixture adapter, and dashboard; **challenge prototype; release verification is recorded in [PROGRESS](docs/PROGRESS.md)**.
Canonical specification: [plan.md](plan.md). Release gate: [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md).

## Architecture

```text
  Canonical JSON / Vapi Fixture / Simulator
                    │
             [FastAPI: api.py]  ── X-API-Key / X-Vapi-Secret, 2 MB limit, redact_call()
                    │
         [PostgreSQL: storage.py]  ── audit_jobs (unique logical key) + artifacts + review_actions
                    │
          [Worker: worker.py]  ── FOR UPDATE SKIP LOCKED + lease_token fencing
                    │
          [Engine: engine.py]
            ├── Deterministic Evaluators (engine.py, reference_checks.py)
            └── Offline Semantic Model (semantic.py + models/semantic.json 1.1.0)
                    │
          [Precedence Merge]  ── VIOLATION > REVIEW_REQUIRED > PASS
```

## Quick Start (One-Command Execution)

Canonical build-and-run command (Docker with Compose; initial build downloads pinned dependencies):

```sh
docker compose up --build --abort-on-container-exit --exit-code-from scaffold
```

The container runs the four bundled sample audits with network access disabled. Hosted timing and verification are recorded in [PROGRESS](docs/PROGRESS.md). For an already installed Python **3.13.1**, the same offline audit needs no package installation:

```sh
python scripts/run.py
```

Audits bundled sample calls (`datasets/samples/`, `datasets/scenarios/`) using policy bundle `0.4.0` and semantic model `1.1.0`, printing per-policy outcomes, evidence IDs, coverage, and immutable SHA-256 hashes.

Frozen `uv` (`0.11.16`) workflow:

```sh
uv sync --frozen --cache-dir .uv-cache
uv run --frozen --offline --cache-dir .uv-cache python scripts/run.py
```

Optional full API + PostgreSQL + worker + UI stack (demo credentials, bound to localhost):

```sh
docker compose --profile stack up --build
```

## API, Vapi Fixture & Dashboard

- Interactive Swagger UI: `GET /docs` | Offline curl guide: `GET /guide` | Blinded review UI: `GET /review` | Dashboard: `GET /` (see [docs/QUICKSTART.md](docs/QUICKSTART.md) and `docs/screenshots/`)
- Key endpoints: `POST /api/v1/calls`, `POST /api/v1/calls/batch`, `GET /api/v1/calls`, `GET /api/v1/calls/{id}`, `GET /api/v1/audits/{id}`, `GET /api/v1/incidents`, `PATCH /api/v1/incidents/{id}`, `GET /api/v1/policies`, `POST /api/v1/simulations`, `GET/POST /api/v1/demo/scenarios`, `POST /webhooks/vapi`, `GET /health/live`, `GET /health/ready`.
- Reproducible in-process API + Vapi fixture demo: `python scripts/demo_api.py` (uses `datasets/fixtures/vapi_end_of_call_fixture.json`, explicitly labeled as fixture simulation).

## Verification & Benchmarks

```sh
python -m unittest discover -s tests -v       # 81 tests (71 local pass; 10 PostgreSQL tests run in CI)
python scripts/evaluate.py --count 80         # 80/80 deterministic regression scenarios
python scripts/evaluate_semantics.py          # 46 val / 36 legacy heldout / 24 fresh heldout_v2 report
python scripts/import_corpora.py --count 50   # 100 ABCD + Taskmaster-2 dialogues (0 false PASS)
python scripts/benchmark.py                   # 1k/10k in-process throughput & ablation
python scripts/load_benchmark.py              # Staged loopback HTTP + worker load (in-memory queue)
```

Historical local performance baselines (Windows 11, Python `3.13.1`, `16` CPUs; earlier model weights, not remeasured for the release artifact):
- **Engine throughput (`10k`):** `1,673.17 calls/s` deterministic; `906.38 calls/s` hybrid (`P99 1.75 ms`, `2.77x` faster after score caching).
- **Loopback HTTP + worker (`10k`, in-memory queue without PostgreSQL):** `110.10 audits/s` (`9,501` unique + `499` deduplicated, `0` errors).

## Data, Policy Sources, Security & Limitations

- **Policies:** RBI NBFC Responsible Business Conduct Directions (Nov 2025, updated Jul 2026, §100) for `RBI-001`–`005`; fictional internal security policies for `INT-001`–`005` and `AI-001`–`002`. See [docs/POLICY_SOURCES.md](docs/POLICY_SOURCES.md).
- **Data:** `211` dev / `46` val / `36` legacy held-out / `24` fresh `heldout_v2` English rows (`human_reviewed_count = 0`; blinded review form at `/review`); pinned `ABCD` (`MIT`) and `Taskmaster-2` (`CC-BY-4.0`) acquired to ignored `datasets/raw/` as out-of-domain robustness inputs only. See [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).
- **Security:** `TrustedContext` never accepted from public JSON; `redact_text` masks credentials/PII while preserving dates and monetary figures (`VG-009`); dashboard uses safe `textContent` rendering.
- **Limitations:** `10` PostgreSQL tests in `tests/test_postgres.py` are skipped locally (Docker/PostgreSQL absent on host); UI visually verified via headless Edge screenshots (`docs/screenshots/`) without interactive Playwright/Chrome clicks; no live Vapi call executed; full PostgreSQL load throughput remains unmeasured.

[Quickstart](docs/QUICKSTART.md) | [Developer onboarding](docs/DEVELOPER_ONBOARDING.md) | [Interview prep](docs/INTERVIEW_PREPARATION.md) | [Presentation script](docs/PRESENTATION_SCRIPT.md) | [Changelog](CHANGELOG.md) | [Issues & fixes](docs/ISSUES_AND_FIXES.md) | [Release checklist](docs/RELEASE_CHECKLIST.md)
