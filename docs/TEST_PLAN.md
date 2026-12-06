# Test plan and verification summary

## Automated suite (`python -m unittest discover -s tests -v`)

Total discovered tests: **81** (`71` executed and passing locally; `10` in `tests/test_postgres.py` skipped locally because `DATABASE_URL` / PostgreSQL is unavailable on this Windows host and enabled in `.github/workflows/ci.yml` via `postgres:16.6-bookworm`).

- `tests/test_bootstrap.py` (`7` passed): offline cost ceilings, zero external budget enforcement, working-directory independence, secret-free error output.
- `tests/test_engine.py` (`23` passed): strict JSON contracts, malformed types, IST boundaries, out-of-scope vs unknown-scope handling, auth/authorization binding, revocation, single-use grants, reordering, violation precedence.
- `tests/test_references.py` (`11` passed): integer minor-unit balance facts, validity intervals, preference scopes, history coverage identity, duplicate vs conflicting call records.
- `tests/test_simulator.py` (`3` passed): deterministic seed reproducibility, label isolation, 80-case scenario parity.
- `tests/test_semantic.py` (`7` passed): request vs warning distinction, all 6 semantic policies + counterexamples, customer injection refusal, customer speech attribution, abstention on unsupported/quoted/sarcasm/gibberish inputs, broken/hallucinated model defense.
- `tests/test_corpora.py` (`2` passed): ABCD and Taskmaster-2 normalization preserving unknown scope (`0` false `PASS`).
- `tests/test_vapi.py` (`3` passed): Vapi `end-of-call-report` fixture mapping, incomplete `endedReason` handling, secret verification, unsupported event rejection.
- `tests/test_invariants.py` (`6` passed): randomized property checks for `INV-01`/`INV-02`/`INV-05`/`INV-07`/`INV-08`/`INV-11`, prompt-injection refusal, and heavy obfuscation abstention.
- `tests/test_api.py` (`8` passed, in-memory store): FastAPI auth, key hardening, demo-mode `403` enforcement when `VOICEGUARD_DEMO=0`, `/health/*`, `/docs`, `/guide`, `/review`, `/openapi.json`, `/api/v1/calls`, `/api/v1/calls/batch` partial failures, conflict `409`, forged trust `422`, size limit `413`, `/api/v1/incidents`, `/webhooks/vapi`, `/api/v1/samples`, `7` guided demo scenarios + duplicate replay, `/api/v1/review-packet`, DOM/XSS safety, `scripts/evaluate_human.py` check, and redaction.
- `tests/test_postgres.py` (`10` skipped locally, requires `DATABASE_URL`): real PostgreSQL concurrent duplicate ingestion, capacity enforcement, `SKIP LOCKED` claim race, expired lease recovery & stale-token fencing, attempt limits, immutable reviews, redacted persistence, and FastAPI end-to-end tests.

## Additional verification scripts

- `python scripts/run.py`: runs 4 bundled samples against `0.4.0` policy bundle and `1.1.0` semantic model.
- `python scripts/evaluate.py --count 80`: `80/80` deterministic regression match (`0` failures).
- `python scripts/evaluate_semantics.py`: measures validation (`40`) and held-out (`36`) metrics across all 6 semantic policies (`benchmarks/semantic-evaluation.json`).
- `python scripts/import_corpora.py --count 50`: validates `100` external ABCD/Taskmaster-2 dialogues (`100 REVIEW_REQUIRED`, `0` false `PASS`).
- `python scripts/demo_api.py`: exercises FastAPI ingestion, replay, Vapi webhook fixture, and worker completion end-to-end in-process.
- `python scripts/benchmark.py --counts 1000 10000`: measures `1k`/`10k` deterministic and hybrid throughput/latency and `rule-only` vs `hybrid` ablation.
- `node --check frontend/app.js`: syntax-validates dashboard client script.
