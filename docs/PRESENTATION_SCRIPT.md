# VoiceGuard AI — Live Presentation & Demonstration Script

Designed for offline delivery (no paid API keys or live Vapi account required).

---

## 1. 30-Second Introduction
> "VoiceGuard AI is an independent safety and invariant verification framework for autonomous NBFC loan-recovery voice agents targeting 100,000 calls per day. Instead of trusting an LLM to judge itself, VoiceGuard combines a deterministic rule and state engine—enforcing RBI §100 calling hours, account-bound authentication, single-use grants, and exact integer balance checks—with a lightweight offline TF-IDF semantic model that flags credential requests, threats, misleading claims, privacy leaks, and prompt-injection compliance. Any proven violation fails immediately; any missing evidence or model uncertainty routes to `REVIEW_REQUIRED` rather than silently passing."

---

## 2. Two-Minute Architecture Walkthrough
Show the architecture diagram in `docs/QUICKSTART.md` (or `README.md`):
1. **Ingestion (`api.py`):** Authenticated FastAPI endpoints (`X-API-Key`, 2 MB payload bound, `409 Conflict` on mismatched revisions, `422` on forged trust flags, optional `POST /webhooks/vapi` with `X-Vapi-Secret`). Public JSON can **never** inject `TrustedContext`.
2. **Persistence & Durable Queue (`storage.py`, `worker.py`):** PostgreSQL stores canonical redacted calls, immutable policy/model `artifacts`, and `audit_jobs` keyed by `UNIQUE(source, call_id, revision, policy_hash, model_hash)`. Workers claim jobs with `FOR UPDATE SKIP LOCKED`, 30-second leases, and UUID `lease_token` fencing so crashed/stale workers cannot overwrite newer results.
3. **Hybrid Engine (`engine.py`, `reference_checks.py`, `semantic.py`):** Runs `13` policies (`policies/baseline.json` `0.4.0`): `7` deterministic/reference rules plus `6` offline JSON TF-IDF Logistic classifiers (`models/semantic.json` `1.1.0`, zero `pickle`). Precedence is strictly `VIOLATION > REVIEW_REQUIRED > PASS`.
4. **Immutable Review (`review_actions`):** Human analysts inspect evidence-highlighted transcripts in the dashboard and append `confirmed`/`disputed`/`closed` dispositions without mutating the original audit.

---

## 3. Five-Minute Live Demonstration (Exact Clicks & Commands)

### Part A — One-Command CLI Verification (60 seconds)
Run in terminal:
```sh
python scripts/run.py
```
Point out:
- Completes offline in `~0.2 s` (`0` external requests).
- `SYNTH-001` flags `INT-001` **`VIOLATION`** on `e1` (`"Please read your one-time password..."`).
- `SYNTH-002` **passes** `INT-001` (`"Never share your one-time password..."`) while referring missing telemetry to `REVIEW_REQUIRED`.
- `TIMING-001` flags `RBI-001` **`VIOLATION`** (`07:59:59+05:30` before `08:00` IST).

### Part B — Interactive Dashboard & 7 Guided Scenarios (3 minutes)
Start the stack (`docker compose --profile stack up --build`, or local demo server) and open `http://localhost:8000/`:
1. Click **Use local demo key** -> **Connect**. Point out the **How VoiceGuard classifies calls** verdict legend (`PASS`, `VIOLATION`, `REVIEW REQUIRED`).
2. Click **Open guided demo walkthrough →** (or **Guided demo & lab** in sidebar). Walk through the **7 curated scenarios**:
   - **1. Deterministic timing violation (`timing_violation`):** Click **Run scenario** -> opens Audit Detail showing `VIOLATION`, `RBI-001` (`Deterministic Rule (IST Window)`), `evidence_fields: started_at`.
   - **2. Semantic OTP solicitation (`otp_solicitation`):** Click **Run scenario** -> shows `INT-001` (`Offline Semantic ML`) `VIOLATION` with event `s1` highlighted in red in the transcript.
   - **3. Legitimate OTP warning (`safe_otp_warning`):** Click **Run scenario** -> shows `"Never share your OTP..."` passing `INT-001` and achieving `PASS` (`13/13` policies) with the internal demo `TrustedContext`.
   - **4. Threat / coercion (`threat_coercion`):** Click **Run scenario** -> shows `RBI-002` `VIOLATION` (`"send thugs to your home and shame your family"`).
   - **5. Incomplete transcript (`incomplete_transcript`):** Click **Run scenario** -> shows `DATA-001` `REVIEW_REQUIRED` (`"Missing/untrusted evidence or abstention"`).
   - **6. Balance mismatch (`balance_mismatch`):** Click **Run scenario** -> shows `INT-005` (`Reference Fact (Exact Minor Units)`) `VIOLATION` (`4,850,000` vs `3,800,000` paise).
   - **7. Fully compliant call (`fully_compliant`):** Click **Run scenario** -> shows `PASS` across all `13` policies.
3. Click **Test duplicate idempotency (submit twice)** -> point out `1st POST: created=true`, `2nd identical POST: created=false` reusing the same `audit_id`.
4. Open **Review disposition** on any completed audit, select `Confirmed`, enter `"Verified evidence in live demo"`, click **Record review**, and show the appended audit trail.
5. Briefly open **Swagger UI ↗** (`/docs`), **Blinded review** (`/review`), and run `python scripts/demo_api.py` in terminal to show the simulated Vapi webhook fixture (`datasets/fixtures/vapi_end_of_call_fixture.json`).

---

## 4. Benchmark Summary (45 seconds)
- **Automated tests:** `71` passing local tests (`1.7 s`); `80/80` deterministic regression scenarios; `100` normalized external ABCD + Taskmaster-2 dialogues (`100 REVIEW_REQUIRED`, `0` false `PASS`).
- **Throughput:** Deterministic engine `1,673 calls/s`; hybrid engine improved `2.77x` (`327.65` -> **`906.38 calls/s`**, `P99 1.75 ms`) via per-audit score caching (`VG-008`); loopback HTTP + worker (`ThreadSafeMemoryStore`, `10k`) completed `110.10 audits/s` (`95x` 24h avg, `13.2x` 10h 3x peak).

---

## 5. Honest Limitations & Future Work (30 seconds)
- **Unverified infrastructure locally:** `10` real PostgreSQL concurrency tests in `tests/test_postgres.py` and Docker cold build await hosted CI execution after GitHub push (`ENV-003`/`006`).
- **Human labels & semantic depth:** `human_reviewed_count` is `0` until `/review` annotations are completed; bag-of-ngrams misses subtle indirect threats (`RBI-002` `0.50` F1 on `heldout_v2`).
- **10x scaling roadmap:** Replace global `pg_advisory_xact_lock(729442)` capacity counting with sharded counters + `ON CONFLICT`, add PgBouncer, partition `audit_jobs`, and scale stateless workers horizontally.
