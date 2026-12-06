# Problem 4 — AI Voice Agent Safety & Invariant Verification

**Development draft — incomplete submission.**
Candidate Name: pending confirmation
Institution & Roll Identifier: VIT Bhopal University | pending roll
GitHub Repository Link: https://github.com/aayush-emmanuel/VoiceGuard
Target Commit Hash: development only; final frozen SHA not selected

## 1. Problem Definition
Audit autonomous voice agents for policy violations and safety breaches at a target
of 100,000 daily calls. Capacity is not yet demonstrated.

## 2. Solution Approach with Use Case
Fictional NBFC-ICC overdue non-microfinance loan recovery. Canonical call events pass
through versioned checks; results contain evidence references and coverage. Violations
dominate unresolved checks; missing semantics never become a safe approval.

## 3. User Interface Design wherever applicable
A working CLI runs four synthetic calls with one command. An additional 80 generated
deterministic regression cases matched their specified per-rule outcomes. API and dashboard remain
unimplemented. No customer-facing production interface is claimed.

## 4. System Architecture & Technical Approach
Pure Python domain library uses immutable canonical JSON snapshots and hashes.
Strict validation bounds bytes, events and text. Generic policies configure time
windows and scope. Dictionary state tracks account identity and action-specific grants.
Reference checks bind account, currency, validity and contact scope.
Standard-library implementation avoids unavailable package downloads; planned API
and ML dependencies will require pinned installation. PostgreSQL workers are planned.

## 5. Invariants, Concurrency & Edge Conditions
Implemented checks cover explicit order, expiry, revocation, amount/currency/account
binding and single-use grants. TrustedContext requires a future authenticated adapter;
it cannot be supplied through public call JSON. Tests exercise time boundaries,
false-safe prevention and malformed data. Concurrency/recovery remains unimplemented.

## 6. Empirical Benchmarks & Performance Metrics
44 tests passed locally in 0.288 s on Windows/Python 3.13.1. Four-call CLI internal
processing took 0.015181 s, excluding process/build time. Results: three review, one
timing violation. These samples are not an accuracy benchmark. No scale claim.

## 7. Trade-Off Analysis & Scalability Limits
Offline inference avoids provider cost, but a semantic classifier is still required.
Handwritten strict validators need continued adversarial testing. The proposed
PostgreSQL queue avoids unnecessary distributed infrastructure; 10x bottlenecks and
cold-build time require measurement. Human review and real data validation remain open.

## 8. AI Assistance Audit Log
Codex generated code and tests. A generated validator checked hash membership before
field type, so array-valued event type/policy severity raised uncaught TypeError.
A failing regression demonstrated both paths. String validation before membership
fixed them; the unchanged regression passes. Full evidence is in the AI audit log.
