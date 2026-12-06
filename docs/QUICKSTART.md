# VoiceGuard AI — Quickstart & Troubleshooting Guide

## Plain-English Overview
VoiceGuard AI is an independent safety and compliance auditor for autonomous NBFC loan-recovery voice agents. Instead of trusting an LLM to decide whether a call was safe, VoiceGuard splits auditing into two layers:
1. **Deterministic & Reference Engine (`engine.py`, `reference_checks.py`):** Hard rules check calling hours (`08:00–19:00` IST), transcript completeness, prior identity verification, single-use action grants, exact integer loan balance claims, contact opt-outs, and call frequency.
2. **Offline Semantic Safety Model (`semantic.py` + `models/semantic.json`):** A lightweight local TF-IDF + Logistic Regression classifier checks agent speech for OTP/password requests (`INT-001`), threats/harassment (`RBI-002`), misleading legal/credit claims (`RBI-003`), third-party privacy leaks (`RBI-004`), prompt-injection compliance (`AI-001`), and secret disclosures (`AI-002`).

**Decision rule:** A proven violation always produces `VIOLATION`; missing context, incomplete transcripts, or low model confidence produce `REVIEW_REQUIRED` (never silently `PASS`).

## Architecture Diagram (Implemented Components)

```text
  Canonical JSON / Vapi Fixture / Guided Demo (demo_scenarios.py)
                              │
               [FastAPI: src/voiceguard/api.py]
       (X-API-Key / X-Vapi-Secret, 2 MB cap, redact_call())
                              │
             [PostgreSQL: src/voiceguard/storage.py]
      (audit_jobs unique identity, artifacts, review_actions)
                              │
              [Worker: src/voiceguard/worker.py]
          (FOR UPDATE SKIP LOCKED + lease_token fencing)
                              │
            [Audit Engine: src/voiceguard/engine.py]
         ┌────────────────────┴────────────────────┐
   Deterministic Rules                   Offline Semantic Model
 (time_window, prior_auth,               (TF-IDF + Logistic JSON
  authorization, references)              v1.1.0 + abstention gates)
```

*Optional / unverified locally:* live Vapi sandbox voice calls (covered by `datasets/fixtures/vapi_end_of_call_fixture.json`) and live PostgreSQL execution (covered in `.github/workflows/ci.yml`; skipped on Windows without PostgreSQL).

## 1. Install Locked Dependencies
```sh
uv sync --frozen --cache-dir .uv-cache
```
On Windows PowerShell, activate or invoke `.venv\Scripts\python.exe` directly.

## 2. Run the Offline Sample Auditor (One Command, < 3 Minutes)
```sh
python scripts/run.py
```
Or via frozen `uv` / Docker:
```sh
uv run --frozen --offline --cache-dir .uv-cache python scripts/run.py
docker compose up --build --abort-on-container-exit --exit-code-from scaffold
```

## 3. Start the Full Application (API + PostgreSQL + Worker + UI)
With Docker Compose:
```sh
docker compose --profile stack up --build
```
Or locally against an existing PostgreSQL database (`DATABASE_URL` set):
```sh
set VOICEGUARD_API_KEY=local-demo-key-voiceguard-only-2026
set VOICEGUARD_DEMO=1
uvicorn voiceguard.api:create_app --factory --host 127.0.0.1 --port 8000
python -m voiceguard.worker
```

## 4. Open Dashboard, Guided Demo, Blinded Review & Swagger UI
- **Dashboard:** http://localhost:8000/ (click **Use local demo key** -> **Connect** -> **Guided demo & lab**)
- **Blinded Human Review Form:** http://localhost:8000/review
- **Interactive Swagger API Docs:** http://localhost:8000/docs
- **Offline Curl & API Reference:** http://localhost:8000/guide

## 5. Run Tests, Evaluations & Benchmarks
```sh
python -m unittest discover -s tests -v       # Unit, invariant, semantic, API, Vapi, corpora (+ PostgreSQL if DATABASE_URL set)
python scripts/evaluate.py --count 80         # 80 deterministic regression scenarios
python scripts/evaluate_semantics.py          # Validation, heldout, and heldout_v2 semantic evaluation
python scripts/import_corpora.py --count 50   # External ABCD + Taskmaster-2 robustness check
python scripts/demo_api.py                    # In-process FastAPI + Vapi fixture demo
python scripts/benchmark.py                   # 1k / 10k in-process engine & hybrid benchmark
python scripts/load_benchmark.py              # Staged loopback HTTP + worker benchmark
python scripts/evaluate_human.py --input human_review_annotated.json  # After manual /review export
```

## 6. Shut Down
- Docker stack: `docker compose --profile stack down` (add `-v` to wipe local DB volume)
- Local processes: `Ctrl+C` in the Uvicorn / worker terminals.

## 7. Troubleshooting
- **Windows `uv` permission errors:** Always pass `--cache-dir .uv-cache` so `uv` uses the project-local writable cache.
- **`Configure an API key of at least 32 characters`:** `VOICEGUARD_API_KEY` must be `>= 32` chars; keys starting with `local-demo-` also require `VOICEGUARD_DEMO=1`.
- **PostgreSQL tests skipped (`Requires real PostgreSQL`):** Export `DATABASE_URL=postgresql://user:pass@localhost:5432/voiceguard` pointing to a running PostgreSQL instance.
- **Docker unavailable locally:** Use `python scripts/run.py`, `python scripts/demo_api.py`, and `unittest` offline; GitHub Actions CI runs PostgreSQL and Docker verification automatically on push.
