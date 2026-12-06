# VoiceGuard change log

Dates are IST. This log records observed work, not planned features. Git commits
provide exact file-level diffs. Current development is not a frozen submission.
For causes, fixes and verification, see [issues and fixes](docs/ISSUES_AND_FIXES.md).

## 2026-12-06 — Financial references, contact controls and synthetic evaluation

Implementation commit: [2771d36](https://github.com/aayush-emmanuel/VoiceGuard/commit/2771d367bb10463beafbb0bc80a75a5b8ab7a7f6).
A subsequent documentation-only commit records this verification and the final
publication troubleshooting entry; implementation is unchanged.

### Added

- Frozen balance facts, purpose-specific voice preferences and contact records.
- Normalized financial-claim events referencing earlier agent speech.
- Exact integer-money comparison with account/customer/currency/balance-type and
  validity checks. Untrusted, missing, stale or conflicting evidence requires review.
- Outbound preference enforcement and configurable contact-frequency review trigger.
- Customer/account-bound history coverage and logical-call deduplication.
- Seeded simulator with eight original deterministic scenario families.
- Evaluation command exporting separate calls, contexts, expected and actual outcomes.
- Archived policy bundle 0.1.0; current bundle 0.2.0 and updated context hashes.
- This changelog and a maintained issue/fix register.

### Fixed

- Missing account identity could produce a per-rule contact-history PASS (VG-003).
- Contradictory records sharing a historical call ID were accepted (VG-004).

### Verified

- 44 unit/regression tests passed locally in 0.288 seconds.
- 80 generated cases matched their independently specified per-rule outcomes:
  30 PASS, 20 VIOLATION, 30 REVIEW_REQUIRED. These are agent-authored deterministic
  regression fixtures, not human-reviewed labels or a semantic accuracy benchmark.
- Frozen offline sample execution and lockfile check passed. No paid inference.
- [Hosted CI run 47601130792](https://github.com/aayush-emmanuel/VoiceGuard/actions/runs/47601130792)
  passed all tests, generated-case evaluation and Docker execution.

## 2026-12-06 — Reproducibility and successful hosted build

Commit: [e71d78c](https://github.com/aayush-emmanuel/VoiceGuard/commit/e71d78cdb7facdb586209124d3769ed9518e0b9c).

- Pinned Python container image to the digest observed in the first successful CI run.
- Recorded exact ABCD and Taskmaster upstream revisions; dataset bytes and checksums
  remain unacquired, and the manifest explicitly distinguishes these states.
- Recorded the initial hosted Compose build/run duration: 13 seconds, not a load test.
- Hosted [CI run 47564364399](https://github.com/aayush-emmanuel/VoiceGuard/actions/runs/47564364399)
  passed tests, sample commands and Docker execution.

## 2026-12-06 — First published deterministic core

Commit: [33eecf7](https://github.com/aayush-emmanuel/VoiceGuard/commit/33eecf73d0d4fcf81491240f64e13be5d4d62791).

- Published 44 project files to the user-supplied VoiceGuard repository through the
  authenticated GitHub connector; retained the initial README commit as parent.
- Added bounded canonical JSON call/event/policy contracts, immutable hashes and
  explicit policy applicability/effective dates.
- Added inclusive IST call-window checks, prior identity verification and exact
  action/customer/account/amount/currency authorization with expiry and revocation.
- Enforced single-use grants, decision precedence and review for unsupported checks.
- Added an offline audit CLI and a fourth synthetic out-of-hours scenario.
- Fixed unchecked type membership raising TypeError on malformed arrays (VG-002).
- 30 tests passed locally and in hosted CI; Docker samples ran successfully.

## 2026-12-06 — Initial local foundation

No local commit: `.git` creation was denied. Included in the first published commit.

- Read complete plan and original four-page assignment; preserved original files.
- Created required project layout, README, draft submission, instructions, architecture,
  invariant matrix, threat model, source notes, cost controls and progress/AI logs.
- Created Python 3.13.1 zero-dependency project and generated a genuine uv lockfile.
- Added Docker/Compose, Makefile, pinned-action CI workflow and ignore rules.
- Added offline-only settings, three synthetic transcripts and separate draft labels.
- Seven scaffold tests and frozen environment/smoke execution passed.
- Checked official RBI policy sources, future amendment commencement and public
  dataset license pages. No paid API calls or downloaded training corpus.

## Maintenance

For every coherent change, append or extend an entry with: date, behavior changed,
affected modules, issue IDs, commands/results, limitations and known commit/run links.
Keep historical counts as historical; never replace failed evidence with success claims.
Do not record secrets, customer data or raw tokens. Do not fabricate issue history.
