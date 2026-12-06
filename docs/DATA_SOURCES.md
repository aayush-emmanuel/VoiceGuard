# Data sources — checked 2026-12-06 IST

## Bundled original data

Four agent-authored synthetic English conversations in datasets/samples and datasets/scenarios cover
credential solicitation, a safe warning, a truncated call and an out-of-hours call. They contain no real
financial accounts, customer PII or trusted authorization events. Draft expectations
are separate in datasets/evaluation/sample_expectations.json and are not loaded by
runtime code. Human-reviewed label count: **0**. These are scaffold examples, not
a training set, golden benchmark or held-out evaluation.

## External dialogue sources

| Dataset | Verified source and license | Intended use | Acquisition status |
|---|---|---|---|
| ABCD | [Official repository](https://github.com/asappresearch/abcd); [MIT notice](https://github.com/asappresearch/abcd/blob/master/LICENSE), ASAPP Research 2021 | Procedure/action and ingestion robustness; retail domain | Not downloaded; revision pinned in manifest; bytes/hash pending |
| Taskmaster-2 | [Official documentation](https://github.com/google-research-datasets/Taskmaster/blob/master/TM-2-2020/README.md); CC BY 4.0 | Dialogue styles and parser robustness | Not downloaded; revision pinned in manifest; bytes/hash pending |

ABCD documentation identifies data/abcd_v1.1.json.gz. Taskmaster-2 documents 17,289
dialogues across seven domains in TM-2-2020/data. Utterances contain index, speaker
(USER/ASSISTANT), text and annotations. Neither corpus supplies financial compliance
ground truth. Taskmaster attribution: Bill Byrne, Karthik Krishnamoorthi, Saravanan
Ganesh, Amit Dubey, Kyu-Young Kim and Andy Cedilnik, Google LLC.

Website metadata/license checks succeeded via browsing. The local downloader cannot
resolve api.github.com, so no acquired bytes or SHA-256 values are asserted. The connected GitHub API
subsequently verified exact upstream revisions; datasets/sources.json records those
revisions and keeps acquisition time/checksums null.

## Acquisition gate (Phase 03)

Resolve a real upstream commit, inspect dataset-specific terms, download bounded
bytes from that commit into ignored raw storage, preserve notices, record SHA-256,
and inspect actual schema before writing adapters. Limit decompressed size as well
as download size. Fail on checksum/schema mismatch. Never execute corpus content.
Missing identity/time/account metadata remains unknown. Mark imported records as
out-of-domain robustness cases. Do not commit raw records by default.

Original development/validation/held-out examples must separate scenario families.
Human review and independent expected outcomes precede accuracy claims. Load data
is generated locally and is never counted as independently labeled accuracy data.


## Reproducible original regression generator

`src/voiceguard/simulator.py` produces eight parameterized deterministic families.
Seed 20261206/count 80 is exercised by scripts/evaluate.py. No auditor import or
auditor-derived label is used by the generator. Calls, contexts, expected labels
and actual outcomes export to separate files under ignored datasets/generated.
These are not family-held-out semantic data. Human-reviewed labels remain zero.
