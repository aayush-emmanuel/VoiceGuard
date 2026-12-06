# Data sources — verified 2026-12-06 IST

## 1. Bundled original samples & fixtures

- `datasets/samples/`: `credential_request.json` (`SYNTH-001`), `credential_warning.json` (`SYNTH-002`), `incomplete.json` (`SYNTH-003`).
- `datasets/scenarios/`: `outside_window.json` (`TIMING-001`).
- `datasets/fixtures/`: `vapi_end_of_call_fixture.json` (simulated Vapi `end-of-call-report` webhook payload).
- `datasets/evaluation/sample_expectations.json`: separate agent-authored draft expectations; never imported at runtime.
- `datasets/semantic/`: family-separated English splits (`development.jsonl`: `199` rows; `validation.jsonl`: `40` rows; `heldout.jsonl`: `36` rows). Human-reviewed label count: **0** (all agent-authored).

## 2. Acquired external dialogue corpora (out-of-domain robustness only)

Acquired into ignored `datasets/raw/` via `scripts/fetch_data.py` with bounded streaming limits and checksum verification recorded in `datasets/sources.json`:

| Dataset | Pinned revision & license | Verified SHA-256 | Acquired records | Use & boundary |
|---|---|---|---|---|
| ABCD (`data/abcd_v1.1.json.gz`) | `6b8700ce67c6b37b062dd7a60abc76d7ef832a97` · MIT (ASAPP Research 2021) | `2bdf53ac359543dcdc38d55bc6513e78df120363f8f44870716e909f4606de15` | `8,034` train / `1,004` dev / `1,004` test | Retail support dialogues normalized by `src/voiceguard/corpora.py` |
| Taskmaster-2 (`TM-2-2020/data/food-ordering.json`) | `d92cb6af3005f1dc09c39e75e7daf4a04905e00b` · CC-BY-4.0 (Google LLC) | `0a042e566a816a5d0abebe6f7e8cfd6abaa89729ffc42f433d327df7342b12f8` | `1,050` dialogs (`food-ordering`) | Conversational style/parser robustness |

`scripts/import_corpora.py --count 50 --write` normalized `100` external dialogues (`50` ABCD `dev` + `50` Taskmaster-2) into ignored `datasets/generated/external_robustness/calls.jsonl`. Unknown scope/identity/timestamps are preserved as `None`; auditing all `100` produced `100 REVIEW_REQUIRED` and **`0` false `PASS`**. Neither corpus represents financial compliance ground truth.

## 3. Reproducible synthetic regression generator

`src/voiceguard/simulator.py` generates `8` parameterized deterministic families (`balance_match`, `balance_mismatch`, `balance_missing`, `preference_blocked`, `preference_allowed`, `preference_missing`, `contact_below_trigger`, `contact_at_trigger`). `scripts/evaluate.py --count 80` (`seed=20261206`) passes `80/80` (`30 PASS`, `20 VIOLATION`, `30 REVIEW_REQUIRED`; `0` human-reviewed labels). Labels are exported separately and never visible to the auditor.
