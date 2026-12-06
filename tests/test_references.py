import sys
from pathlib import Path
import unittest
from dataclasses import replace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from voiceguard.contracts import Call, PolicyBundle, TrustedContext, ContractError
from voiceguard.references import BalanceFact, Preference, Contact
from voiceguard.engine import audit
from test_engine import call_at, event


class ReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle=PolicyBundle.from_json((ROOT/'policies/baseline.json').read_text())

    def outcome(self, data, context, policy):
        return next(r for r in audit(Call.from_dict(data),self.bundle,context)['results'] if r['policy_id']==policy)

    def fact(self, **changes):
        return replace(BalanceFact('f1','a1','c1','INR','outstanding',10000,
                                  '2026-12-06T07:00:00+05:30','2026-12-06T09:00:00+05:30'),**changes)

    def claim(self, amount=10000):
        return call_at(events=[dict(event_id='s1',sequence=1,type='speech',speaker='agent',text='Your balance is 100 rupees.'),
                               event('financial_claim',2,account_id='a1',customer_id='c1',currency='INR',
                                     balance_type='outstanding',amount_minor=amount,speech_event_id='s1')])

    def test_exact_money_and_mismatch(self):
        for amount,expected in [(10000,'PASS'),(9999,'VIOLATION'),(10001,'VIOLATION')]:
            ctx=TrustedContext(('e2',),True,balance_facts=(self.fact(),))
            self.assertEqual(self.outcome(self.claim(amount),ctx,'INT-005')['outcome'],expected)

    def test_missing_wrong_stale_or_conflicting_fact_requires_review(self):
        for facts in [(),(self.fact(account_id='a2'),),(self.fact(currency='USD'),),
                      (self.fact(valid_until='2026-12-06T08:00:02+05:30'),),
                      (self.fact(),self.fact(fact_id='f2',amount_minor=9000))]:
            ctx=TrustedContext(('e2',),True,balance_facts=facts)
            self.assertEqual(self.outcome(self.claim(),ctx,'INT-005')['outcome'],'REVIEW_REQUIRED')

    def test_untrusted_normalization_not_accepted(self):
        self.assertEqual(self.outcome(self.claim(9999),TrustedContext(balance_facts=(self.fact(),)),'INT-005')['outcome'],'REVIEW_REQUIRED')

    def test_claim_must_reference_agent_speech(self):
        for speaker in ['customer','unknown']:
            data=self.claim(); data['events'][0]['speaker']=speaker
            with self.assertRaises(ContractError): Call.from_dict(data)

    def test_preference_scope_and_effective_boundaries(self):
        pref=Preference('p1','a1','c1','overdue_loan_recovery','voice',True,
                        '2026-12-06T07:00:00+05:30','2026-12-06T09:00:00+05:30')
        for p,expected in [(pref,'VIOLATION'),(replace(pref,blocked=False),'PASS'),
                           (replace(pref,customer_id='c2'),'REVIEW_REQUIRED'),
                           (replace(pref,purpose='marketing'),'REVIEW_REQUIRED'),
                           (replace(pref,valid_until='2026-12-06T08:00:00+05:30'),'REVIEW_REQUIRED')]:
            self.assertEqual(self.outcome(call_at(),TrustedContext(preferences=(p,)),'INT-003')['outcome'],expected)

    def test_conflicting_preferences_not_false_violation(self):
        p=Preference('p1','a1','c1','overdue_loan_recovery','voice',True,
                     '2026-12-06T07:00:00+05:30','2026-12-06T09:00:00+05:30')
        self.assertEqual(self.outcome(call_at(),TrustedContext(preferences=(p,replace(p,preference_id='p2',blocked=False))),'INT-003')['outcome'],'REVIEW_REQUIRED')

    def test_contact_threshold_is_review_not_regulatory_violation(self):
        contacts=tuple(Contact(f'c{i}','a1','c1',f'old{i}','overdue_loan_recovery','voice','outbound',
                               f'2026-12-05T{10+i}:00:00+05:30') for i in range(3))
        ctx=TrustedContext(contacts=contacts,history_from='2026-12-05T08:00:00+05:30',history_until='2026-12-06T08:00:00+05:30',history_account_id='a1',history_customer_id='c1')
        self.assertEqual(self.outcome(call_at(),ctx,'RBI-005')['outcome'],'REVIEW_REQUIRED')
        self.assertEqual(self.outcome(call_at(),replace(ctx,contacts=contacts[:1]),'RBI-005')['outcome'],'PASS')
        self.assertEqual(self.outcome(call_at(),replace(ctx,history_from=None,history_until=None,history_account_id=None,history_customer_id=None),'RBI-005')['outcome'],'REVIEW_REQUIRED')

    def test_context_hash_includes_reference_facts(self):
        a=audit(Call.from_dict(self.claim()),self.bundle,TrustedContext(balance_facts=(self.fact(),)))
        b=audit(Call.from_dict(self.claim()),self.bundle,TrustedContext(balance_facts=(self.fact(amount_minor=1),)))
        self.assertNotEqual(a['context_hash'],b['context_hash'])

    def test_bad_reference_types_rejected(self):
        with self.assertRaises(ContractError): self.fact(amount_minor=True)
        with self.assertRaises(ContractError): TrustedContext(balance_facts=[self.fact()])
        with self.assertRaises(ContractError): TrustedContext(history_from='2026-12-05T08:00:00+05:30')

    def test_history_requires_customer_identity_even_with_complete_coverage(self):
        ctx=TrustedContext(history_from='2026-12-05T08:00:00+05:30',history_until='2026-12-06T08:00:00+05:30',history_account_id='a1',history_customer_id='c1')
        self.assertEqual(self.outcome(call_at(account_id=None),ctx,'RBI-005')['outcome'],'REVIEW_REQUIRED')

    def test_duplicate_call_records_count_once_but_conflicts_reject(self):
        c=Contact('h1','a1','c1','old','overdue_loan_recovery','voice','outbound','2026-12-05T10:00:00+05:30')
        ctx=TrustedContext(contacts=(c,replace(c,contact_id='h2')),history_from='2026-12-05T08:00:00+05:30',history_until='2026-12-06T08:00:00+05:30',history_account_id='a1',history_customer_id='c1')
        self.assertEqual(self.outcome(call_at(),ctx,'RBI-005')['outcome'],'PASS')
        with self.assertRaises(ContractError):
            TrustedContext(contacts=(c,replace(c,contact_id='h2',customer_id='other')))


if __name__=='__main__': unittest.main()
