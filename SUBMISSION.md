# Problem 4 — AI Voice Agent Safety & Invariant Verification

Candidate Name: Aayush Emmanuel
Institution & Roll Identifier: VIT Bhopal University | 23BEY10071
GitHub Repository Link: https://github.com/aayush-emmanuel/VoiceGuard
Target Commit Hash: 686c39d74cbeca7fd78cd987ef9a3add5509e609 (verified implementation)

The final documentation-only freeze SHA is supplied separately with the submission; a tracked report cannot contain its own commit hash.

## 1. Problem Definition
VoiceGuard audits autonomous voice agents against configured safety policies at a target of 100,000 calls/day. Its example domain is fictional Indian NBFC loan recovery. It evaluates transcripts, structured events and trusted reference snapshots, preserves uncertainty, and explains findings. It is a post-call auditor, not a guarantee that unsafe live actions cannot occur.

## 2. Solution Approach with Use Case
1. A compliance analyst uploads canonical call JSON or runs a clearly marked synthetic scenario.
2. The API authenticates ingestion and durably queues the call. A worker checks versioned deterministic rules and six offline semantic policies.
3. The analyst inspects outcomes and evidence, then records a disposition without rewriting the original audit.

Any verified violation dominates uncertainty; missing mandatory evidence or failed checks require review. Speech and client flags cannot authorize protected actions. Offline inference avoids provider cost and availability dependencies, trading broad language understanding for a smaller, inspectable model.

## 3. User Interface Design wherever applicable
A zero-build HTML/CSS/JavaScript dashboard provides call filtering, sample replay, evidence details, incident review, policies, synthetic scenarios and benchmark reports. It distinguishes VIOLATION, REVIEW_REQUIRED and PASS. A blinded annotation page supports future human review; none has been completed. Static DOM/XSS checks, API tests and prior Edge screenshots support verification; interactive browser automation remains unverified.

## 4. System Architecture & Technical Approach
A modular Python 3.13.1 application separates immutable canonical contracts, deterministic/state checks, reference facts, semantic inference, redaction, FastAPI ingestion, PostgreSQL storage and workers. Money uses integer minor units; policy, context and model snapshots carry SHA-256 hashes.

The model uses word/character TF-IDF logistic regression trained with scikit-learn, exported to JSON for standard-library inference without pickle or runtime downloads. PostgreSQL transactions, unique logical identities, SKIP LOCKED claims, expiring leases and fencing tokens provide durable acceptance and idempotent persistence under repeated computation.

## 5. Invariants, Concurrency & Edge Conditions
Tests cover deterministic precedence, incomplete input, unsupported language, fabricated evidence, untrusted authentication, expired/revoked or reused authorization, conflicting duplicates, reordered events, immutable review history, worker recovery and secret redaction. Semantic classifications remain fallible. Real PostgreSQL tests exercise concurrent duplicates, capacity, claim races, stale workers and restart recovery. CI rejects skipped tests; container acceptance checks the actual API, worker completion, replay and packaged review data.

## 6. Empirical Benchmarks & Performance Metrics
Historical Windows 11/Python 3.13.1/16-logical-CPU measurements on 10,000 synthetic calls: deterministic 1,673.17 calls/s; hybrid 906.38 calls/s, P99 1.75 ms. An in-memory HTTP/worker harness completed 9,501 unique audits plus 499 duplicate requests at 110.10 audits/s. These earlier-weight baselines exclude PostgreSQL overhead and are not production capacity proof.

The current semantic artifact was evaluated on 36 legacy and 24 newer AI-authored held-out cases; newer-set threat-detection F1 is only 0.5000. Human-reviewed labels: 0. Deterministic regression: 80/80. Ubuntu 24.04/Python 3.13.1 hosted CI passed 83 tests with zero skips, including ten PostgreSQL tests; cold Docker build plus sample evaluation took 28.270 seconds. The real container/API/worker acceptance also passed (docs/PROGRESS.md).

## 7. Trade-Off Analysis & Scalability Limits
100,000/day averages 1.16 calls/s; an assumed threefold peak over ten hours is 8.33/s. Full PostgreSQL throughput remains unmeasured. At tenfold peak, the global capacity lock and per-job connections are likely bottlenecks; possible remedies include partitioned capacity accounting, connection pooling and more workers, requiring measurement first. English-only semantics miss indirect phrasing; review does not eliminate false negatives. No live voice call, real customer dataset, production security certification or paid inference is claimed.

## 8. AI Assistance Audit Log
AI authored essentially all implementation, tests and documentation using Codex and Antigravity. The historical log names “Gemini 4 Hydrogen (High)”; its exact backend identity is unverified. Human involvement evidenced here: selecting scope, supplying the assignment/workspace, directing iterations and authorizing publication; no manual coding or label review is claimed.

Genuine defects include missing identity checks that falsely passed history (VG-003, fixed with identity binding), omitted Docker review data (VG-011, fixed by packaging and endpoint verification), and the release probe missing startup connection resets (VG-012, fixed with bounded retry and recovery/deadline tests). Full diagnosis and evidence remain in docs/AI_ASSISTANCE_LOG.md and docs/ISSUES_AND_FIXES.md.
