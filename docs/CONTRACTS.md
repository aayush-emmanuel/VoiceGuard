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
