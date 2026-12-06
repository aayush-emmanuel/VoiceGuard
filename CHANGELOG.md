# VoiceGuard change log

## 2026-12-06 — AI audit wording

- Revised the required AI audit into a concise account of tools, contributions and documented fixes. Empirical limitations remain intact. Documentation only.

## 2026-12-06 — Release verification

- Verified all 108 archived files against SHA-256 manifest and current source; preserved remote history in a separate clone.
- Fixed missing Docker review packet (VG-011), restricted demo port to loopback, added real container/API/worker acceptance and explicit under-three-minute build/run timing. CI fails if any test skips.
- Documented AI tools and contributions, dataset review counts and genuine defect evidence.
- Hosted run `47623575372`: 81/81 tests pass, zero skips; cold Docker sample 20.659 s. Fixed the subsequent readiness-probe startup reset (VG-012), added bounded-retry regressions, and pinned PostgreSQL to its observed image digest. Rerun `47623783609` passed 83 tests with zero skips, Docker build/run in 28.270 s and real container stack acceptance. No optional features added.

Dates are IST. This log records observed work, not planned features. Earlier environment blockers below are historical; the Codex release session restored authorized GitHub publication and verified hosted execution.

## 2026-12-06 — External corpora, 6-policy semantic model, API/Vapi/UI hardening & benchmarks

### Added / Changed
- **Environment & cleanup:** Installed all `27` locked dependencies from `uv.lock` into `.venv` (`uv sync --frozen`); removed duplicate `.dependency-bundle.tmp` and `.model-bundle.tmp`.
- **External data acquisition (`scripts/fetch_data.py`, `src/voiceguard/corpora.py`, `scripts/import_corpora.py`):** Downloaded pinned `ABCD v1.1` (`2bdf53ac...`) and `Taskmaster-2 food-ordering.json` (`0a042e56...`) into ignored `datasets/raw/`, recorded verified SHA-256 hashes in `datasets/sources.json`, and normalized `100` out-of-domain robustness calls (`100 REVIEW_REQUIRED`, `0` false `PASS`).
- **Semantic safety layer (`src/voiceguard/semantic.py`, `scripts/train_model.py`, `scripts/evaluate_semantics.py`, `policies/baseline.json` `0.4.0`):** Archived `0.3.0.json`; expanded `datasets/semantic/` (`199` dev, `40` val, `36` held-out; `0` human-reviewed labels) across `INT-001`, `RBI-002`, `RBI-003`, `RBI-004`, `AI-001`, `AI-002`; added validation-only per-policy threshold selection (`models/semantic.json` `1.1.0`) and per-audit utterance score caching in `engine.py`.
- **API, privacy, Vapi webhook & UI (`src/voiceguard/{api,storage,privacy,vapi}.py`, `frontend/*`):** Added `POST /api/v1/calls/batch`, `GET /api/v1/calls/{audit_id}`, `GET /api/v1/incidents`, `GET /api/v1/samples`, `POST /webhooks/vapi` (fixture `datasets/fixtures/vapi_end_of_call_fixture.json`), interactive `/docs` Swagger + offline `/guide`, `Bearer`/`postgres://`/`PAN` redaction, non-locking duplicate fast-path in `Store.enqueue`, and UI filters/sample loader.
- **Tests, Compose/CI & benchmarks (`tests/test_{api,corpora,invariants,vapi,semantic}.py`, `scripts/{benchmark,load_benchmark,demo_api}.py`, `Dockerfile`, `compose.yaml`, `Makefile`, `.github/workflows/ci.yml`):** Added `postgres:16.6-bookworm` CI service and `stack` Compose profile; ran `1k`/`10k` throughput benchmarks, `rule-only` vs `hybrid` ablation, and staged loopback HTTP+worker load (`100`/`1k`/`10k`).
- **Self-demonstrating product experience, human review & semantic refinement (`src/voiceguard/demo_scenarios.py`, `frontend/{index.html,app.js,review.html,style.css}`, `scripts/evaluate_human.py`, `docs/QUICKSTART.md`, `docs/screenshots/`):**
  - Added 7 guided offline demo scenarios (timing violation, OTP solicitation, safe OTP warning, threat/coercion, incomplete transcript, balance mismatch, fully compliant call) + duplicate idempotency tester and verdict legend in UI.
  - Added blinded human annotation form (`/review`, `frontend/review.html`) and comparison script (`scripts/evaluate_human.py`) without model leakage or auto-retraining.
  - Added multi-credential safe warnings and veiled-threat/credit-repair examples to `development.jsonl` (`211`) and `validation.jsonl` (`46`) with validation-margin tie-breaking in `scripts/train_model.py`; evaluated on legacy `heldout.jsonl` (`36`) and fresh untouched `heldout_v2.jsonl` (`24`).
  - Added `test_demo_mode_disabled_by_default_and_auth_enforced` verifying demo routes return `403` when `VOICEGUARD_DEMO=0`, `401` without auth, and `422` on forged `trusted_context`.
  - Added developer onboarding & defense preparation suite: `docs/DEVELOPER_ONBOARDING.md` (12 chapters), `docs/INTERVIEW_PREPARATION.md` (~40 Q&As), and `docs/PRESENTATION_SCRIPT.md`.
  - Captured and visually inspected live Edge headless screenshots (`dashboard_overview.png`, `blinded_review.png`, `dashboard_mobile.png`) and wrote `docs/QUICKSTART.md`.

### Fixed
- `VG-005`–`VG-009` preserved; added `VG-010`: fixed `balance_mismatch` `TrustedContext` event-ID mismatch (`e1..e4`) and validation probability-margin tie-breaking in `scripts/train_model.py` (`AI-002` `heldout_v2` F1 `1.0000`, `INT-001` legacy `heldout` `0` FP).

### Verified
- `python -m unittest discover -s tests -v`: `81` tests discovered; `71` passed (`10` in `test_postgres.py` skipped locally without PostgreSQL).
- `python scripts/run.py` (`0.197 s` wall-clock) & `uv run --frozen --offline` (`0.233 s` wall-clock); `80/80` deterministic regression; `100` external ABCD/Taskmaster-2 calls (`0` false `PASS`); `scripts/demo_api.py`; `node --check frontend/app.js`; headless Edge screenshots inspected.

### Remaining limitations
- Local `.git` unavailable and no GitHub credentials/connector (`83da2686` is last remote HEAD; portable archive created in `dist/`).
- Docker and PostgreSQL unavailable on host (`test_postgres.py` and Compose cold build await CI).
- Live Chrome/Playwright browser automation blocked (`ENOENT DevToolsActivePort`); `0` human-reviewed labels.

## 2026-12-06 — Financial references, contact controls and synthetic evaluation
Implementation commit: [2771d36](https://github.com/aayush-emmanuel/VoiceGuard/commit/2771d367bb10463beafbb0bc80a75a5b8ab7a7f6).
Hosted CI run [47601130792](https://github.com/aayush-emmanuel/VoiceGuard/actions/runs/47601130792) passed (`44` tests, `80` generated deterministic cases, Docker). Fixed `VG-003` and `VG-004`.

## 2026-12-06 — Reproducibility and successful hosted build
Commit: [e71d78c](https://github.com/aayush-emmanuel/VoiceGuard/commit/e71d78cdb7facdb586209124d3769ed9518e0b9c).
Pinned Python image digest from CI run [47564189304](https://github.com/aayush-emmanuel/VoiceGuard/actions/runs/47564189304) (`13s` Compose build/run). CI run [47564364399](https://github.com/aayush-emmanuel/VoiceGuard/actions/runs/47564364399) passed.

## 2026-12-06 — First published deterministic core & Initial local foundation
Commit: [33eecf7](https://github.com/aayush-emmanuel/VoiceGuard/commit/33eecf73d0d4fcf81491240f64e13be5d4d62791).
`30` tests passed locally and in CI; fixed `VG-002`.
