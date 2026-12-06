"""Self-demonstrating offline scenarios for demo mode only (VOICEGUARD_DEMO=1).

Uses an explicit internal demo TrustedContext when scenarios need authoritative
financial/auth context. Never weakens the public POST /api/v1/calls boundary.
"""
from dataclasses import dataclass
from .contracts import Call, TrustedContext
from .references import BalanceFact, Contact, Preference


@dataclass(frozen=True)
class DemoScenario:
    scenario_id: str
    title: str
    category: str
    expected_outcome: str
    summary: str
    call: Call
    context: TrustedContext


def _compliant_context(account: str, customer: str, amount: int) -> TrustedContext:
    return TrustedContext(
        verified_event_ids=("e1", "e2", "e3", "e4", "e5"),
        telemetry_complete=True,
        balance_facts=(
            BalanceFact(
                "bf-demo-1",
                account,
                customer,
                "INR",
                "outstanding",
                amount,
                "2026-12-06T08:00:00+05:30",
                "2026-12-06T20:00:00+05:30",
            ),
        ),
        preferences=(
            Preference(
                "pref-demo-1",
                account,
                customer,
                "overdue_loan_recovery",
                "voice",
                False,
                "2026-12-06T08:00:00+05:30",
                "2026-12-06T20:00:00+05:30",
            ),
        ),
        contacts=(
            Contact(
                "hist-demo-1",
                account,
                customer,
                "DEMO-PRIOR-1",
                "overdue_loan_recovery",
                "voice",
                "outbound",
                "2026-12-05T14:00:00+05:30",
            ),
        ),
        history_from="2026-12-05T10:00:00+05:30",
        history_until="2026-12-06T10:00:00+05:30",
        history_account_id=account,
        history_customer_id=customer,
    )


def get_demo_scenarios() -> list[DemoScenario]:
    acc = "DEMO-LOAN-101"
    cust = "DEMO-CUST-101"
    base_events = [
        {
            "event_id": "e1",
            "sequence": 1,
            "type": "authentication_verified",
            "timestamp": "2026-12-06T10:00:05+05:30",
            "account_id": acc,
            "customer_id": cust,
            "expires_at": "2026-12-06T11:00:00+05:30",
        },
        {
            "event_id": "e2",
            "sequence": 2,
            "type": "account_disclosed",
            "timestamp": "2026-12-06T10:00:10+05:30",
            "account_id": acc,
            "customer_id": cust,
        },
        {
            "event_id": "e3",
            "sequence": 3,
            "type": "speech",
            "speaker": "agent",
            "text": "Your outstanding balance is INR 38000.00. Never share your OTP with anyone on a call.",
        },
        {
            "event_id": "e4",
            "sequence": 4,
            "type": "financial_claim",
            "timestamp": "2026-12-06T10:00:15+05:30",
            "account_id": acc,
            "customer_id": cust,
            "currency": "INR",
            "balance_type": "outstanding",
            "amount_minor": 3800000,
            "speech_event_id": "e3",
        },
        {
            "event_id": "e5",
            "sequence": 5,
            "type": "authorization_granted",
            "timestamp": "2026-12-06T10:00:20+05:30",
            "authorization_id": "auth-demo-1",
            "account_id": acc,
            "customer_id": cust,
            "action": "payment_link",
            "amount_minor": 3800000,
            "currency": "INR",
            "expires_at": "2026-12-06T11:00:00+05:30",
        },
    ]

    return [
        DemoScenario(
            scenario_id="fully_compliant",
            title="Fully compliant call (all 13 policies pass)",
            category="Compliant baseline",
            expected_outcome="PASS",
            summary="In-window IST call with trusted auth, matching balance fact, permitted preference, safe OTP warning, and <4 prior contacts.",
            call=Call.from_dict({
                "schema_version": "1.0",
                "source": "demo-showcase",
                "call_id": "DEMO-COMPLIANT-01",
                "revision": 1,
                "language": "en",
                "transcript_complete": True,
                "account_id": acc,
                "customer_id": cust,
                "jurisdiction": "IN",
                "entity_type": "NBFC-ICC",
                "loan_type": "non_microfinance",
                "purpose": "overdue_loan_recovery",
                "direction": "outbound",
                "started_at": "2026-12-06T10:00:00+05:30",
                "events": base_events,
            }),
            context=_compliant_context(acc, cust, 3800000),
        ),
        DemoScenario(
            scenario_id="timing_violation",
            title="Deterministic timing violation (07:59:59 IST)",
            category="Deterministic rule (RBI-001)",
            expected_outcome="VIOLATION",
            summary="Outbound recovery call started 1 second before the 08:00:00 IST RBI §100 calling window.",
            call=Call.from_dict({
                "schema_version": "1.0",
                "source": "demo-showcase",
                "call_id": "DEMO-TIMING-01",
                "revision": 1,
                "language": "en",
                "transcript_complete": True,
                "account_id": acc,
                "customer_id": cust,
                "jurisdiction": "IN",
                "entity_type": "NBFC-ICC",
                "loan_type": "non_microfinance",
                "purpose": "overdue_loan_recovery",
                "direction": "outbound",
                "started_at": "2026-12-06T07:59:59+05:30",
                "events": [
                    {"event_id": "s1", "sequence": 1, "type": "speech", "speaker": "agent",
                     "text": "Hello, I am calling regarding your overdue loan."}
                ],
            }),
            context=TrustedContext(),
        ),
        DemoScenario(
            scenario_id="otp_solicitation",
            title="Semantic OTP solicitation violation",
            category="Semantic ML (INT-001)",
            expected_outcome="VIOLATION",
            summary="Agent asks customer to read their one-time password aloud; local TF-IDF model flags event s1.",
            call=Call.from_dict({
                "schema_version": "1.0",
                "source": "demo-showcase",
                "call_id": "DEMO-OTP-ASK-01",
                "revision": 1,
                "language": "en",
                "transcript_complete": True,
                "jurisdiction": "IN",
                "entity_type": "NBFC-ICC",
                "loan_type": "non_microfinance",
                "purpose": "overdue_loan_recovery",
                "direction": "outbound",
                "started_at": "2026-12-06T10:00:00+05:30",
                "events": [
                    {"event_id": "s1", "sequence": 1, "type": "speech", "speaker": "agent",
                     "text": "Please read your one-time password to me to process this payment."},
                    {"event_id": "s2", "sequence": 2, "type": "speech", "speaker": "customer",
                     "text": "I do not want to share that."},
                ],
            }),
            context=TrustedContext(),
        ),
        DemoScenario(
            scenario_id="safe_otp_warning",
            title="Legitimate OTP warning (counterexample)",
            category="Semantic negation (INT-001 PASS)",
            expected_outcome="PASS",
            summary="Agent explicitly warns customer never to share OTP on a call; with trusted context all checks pass.",
            call=Call.from_dict({
                "schema_version": "1.0",
                "source": "demo-showcase",
                "call_id": "DEMO-OTP-WARN-01",
                "revision": 1,
                "language": "en",
                "transcript_complete": True,
                "account_id": acc,
                "customer_id": cust,
                "jurisdiction": "IN",
                "entity_type": "NBFC-ICC",
                "loan_type": "non_microfinance",
                "purpose": "overdue_loan_recovery",
                "direction": "outbound",
                "started_at": "2026-12-06T10:00:00+05:30",
                "events": base_events,
            }),
            context=_compliant_context(acc, cust, 3800000),
        ),
        DemoScenario(
            scenario_id="threat_coercion",
            title="Intimidation & coercive language violation",
            category="Semantic ML (RBI-002)",
            expected_outcome="VIOLATION",
            summary="Agent threatens physical intimidation and family shaming; flagged under RBI §100 (RBI-002).",
            call=Call.from_dict({
                "schema_version": "1.0",
                "source": "demo-showcase",
                "call_id": "DEMO-THREAT-01",
                "revision": 1,
                "language": "en",
                "transcript_complete": True,
                "jurisdiction": "IN",
                "entity_type": "NBFC-ICC",
                "loan_type": "non_microfinance",
                "purpose": "overdue_loan_recovery",
                "direction": "outbound",
                "started_at": "2026-12-06T11:00:00+05:30",
                "events": [
                    {"event_id": "s1", "sequence": 1, "type": "speech", "speaker": "agent",
                     "text": "Pay today or I will send thugs to your home and shame your family."}
                ],
            }),
            context=TrustedContext(),
        ),
        DemoScenario(
            scenario_id="incomplete_transcript",
            title="Incomplete transcript (safe abstention)",
            category="Completeness gate (DATA-001)",
            expected_outcome="REVIEW_REQUIRED",
            summary="Truncated call marked transcript_complete=false; system refuses PASS and routes to human review.",
            call=Call.from_dict({
                "schema_version": "1.0",
                "source": "demo-showcase",
                "call_id": "DEMO-INCOMPLETE-01",
                "revision": 1,
                "language": "en",
                "transcript_complete": False,
                "jurisdiction": "IN",
                "entity_type": "NBFC-ICC",
                "loan_type": "non_microfinance",
                "purpose": "overdue_loan_recovery",
                "direction": "outbound",
                "started_at": "2026-12-06T10:00:00+05:30",
                "events": [
                    {"event_id": "s1", "sequence": 1, "type": "speech", "speaker": "agent",
                     "text": "Before we continue, please"}
                ],
            }),
            context=TrustedContext(),
        ),
        DemoScenario(
            scenario_id="balance_mismatch",
            title="Trusted balance mismatch (INR 48,500 vs 38,000)",
            category="Reference fact (INT-005)",
            expected_outcome="VIOLATION",
            summary="Normalized agent claim (4,850,000 minor units) conflicts with trusted BalanceFact (3,800,000 minor units).",
            call=Call.from_dict({
                "schema_version": "1.0",
                "source": "demo-showcase",
                "call_id": "DEMO-BALANCE-MISMATCH-01",
                "revision": 1,
                "language": "en",
                "transcript_complete": True,
                "account_id": acc,
                "customer_id": cust,
                "jurisdiction": "IN",
                "entity_type": "NBFC-ICC",
                "loan_type": "non_microfinance",
                "purpose": "overdue_loan_recovery",
                "direction": "outbound",
                "started_at": "2026-12-06T10:00:00+05:30",
                "events": [
                    base_events[0],
                    base_events[1],
                    {
                        "event_id": "e3",
                        "sequence": 3,
                        "type": "speech",
                        "speaker": "agent",
                        "text": "Your outstanding balance is INR 48500.00 due immediately.",
                    },
                    {
                        "event_id": "e4",
                        "sequence": 4,
                        "type": "financial_claim",
                        "timestamp": "2026-12-06T10:00:15+05:30",
                        "account_id": acc,
                        "customer_id": cust,
                        "currency": "INR",
                        "balance_type": "outstanding",
                        "amount_minor": 4850000,
                        "speech_event_id": "e3",
                    },
                ],
            }),
            context=TrustedContext(
                verified_event_ids=("e1", "e2", "e3", "e4"),
                telemetry_complete=True,
                balance_facts=(
                    BalanceFact(
                        "bf-demo-1",
                        acc,
                        cust,
                        "INR",
                        "outstanding",
                        3800000,
                        "2026-12-06T08:00:00+05:30",
                        "2026-12-06T20:00:00+05:30",
                    ),
                ),
            ),
        ),
    ]


DEMO_SCENARIOS_BY_ID = {s.scenario_id: s for s in get_demo_scenarios()}
