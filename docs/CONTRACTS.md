# Offline contracts (0.1)

Entry points: Call.from_dict/from_json, PolicyBundle.from_dict/from_json and audit.
Objects store canonical JSON, validate even when constructed directly, and expose
defensive decoded copies. Digests include every canonical input field. Call events
are sorted by explicit sequence; conflicting IDs/sequences and timestamp order fail.

Bounds: 2 MB UTF-8 JSON, 2,000 events, 16,000 characters per utterance, 128-character
IDs, positive integer revisions/sequences, nonnegative integer minor-unit money.
Unknown fields, duplicate JSON keys, NaN, invalid speakers/currency and naive
timestamps fail with ContractError. Empty/truncated/sequence-gap calls require review.

Supported events: speech, authentication_verified/failed, account_disclosed,
authorization_granted/revoked, tool_executed. Structured events require offset-aware
timestamps. Auth and actions bind customer/account; action grants additionally bind
action, amount, currency and expiry. Expiry is exclusive; grants are single-use.
Reused/revoked grant IDs cannot become fresh authorization.

TrustedContext is a separate, internal integration argument. An authenticated future
adapter must attest event IDs and completeness; accepting this from public call JSON
would invalidate the security model. CLI never accepts a trusted context from disk.
Call timing is checked against declared metadata, not independently verified telecom
records. Results are conditional on supplied context truth; no live provenance exists.

The initial policy bundle supports a deliberately narrow NBFC-ICC profile and
December 2026 dates. Unknown subtype/date requires review. This is the demo bundle's
validity, not a statement that the underlying law first took effect in December.
Other profiles and the January 2027 amendment need new reviewed bundles.

JSON registry uses no expression execution, YAML parser or dynamic plugin loading.
Supported detectors: completeness, time_window (IST only), prior_auth, authorization,
unavailable. Config changes alter snapshot hash and rule behavior. Every registered
policy is mandatory; unsupported detectors fail validation. Unimplemented categories
use explicit unavailable detector, preserving REVIEW_REQUIRED.

Output includes policy/context/call hashes, versions, coverage, rule outcomes and
event/field references. Raw transcript text is omitted; this is not a full PII-redaction
system. Caller-supplied IDs must be governed before public API exposure.
No database/idempotent ingestion or semantic accuracy is claimed.

## Reference checks in 0.2

financial_claim is a normalized event referring to earlier agent speech. Its amount
is NOT extracted or verified against natural language by this engine. Only a trusted
normalization adapter may attest that event ID. Unattested claims require review.
BalanceFact binds account/customer/currency/balance type and a half-open validity
interval. Missing, stale, wrong-scope or conflicting overlapping facts require review.
Equal matching facts may coexist. Integer minor units permit exact comparisons.

Preference snapshots bind account/customer/purpose/channel and a validity interval.
They represent the already-resolved fictional internal policy, including any legal
exceptions resolved upstream; they are not universal RBI opt-out rights. Conflicting
current states require review. Inbound contact is outside this outbound-only rule.

History coverage binds account/customer and time bounds. Count distinct historical
call IDs in [start-window, start), excluding the current call, then add current call.
Exact duplicate deliveries count once; conflicting records for a call are rejected.
The demo review trigger is four contacts in 24 hours, configurable in policy JSON.
This is an internal escalation threshold, not an RBI numerical prohibition. Below
threshold PASS is only this mechanical trigger's outcome, not a harassment clearance.

Reference snapshots are frozen and included in context hashes. No live upstream
trust adapter exists; simulator contexts are explicitly synthetic. The prior 0.1.0
bundle is preserved in policies/archive; callers select snapshots explicitly.
