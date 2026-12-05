"""Requirement-driven cases; expected outcomes never come from the evaluator."""
import copy
import itertools
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from voiceguard.contracts import Call, ContractError, PolicyBundle, TrustedContext
from voiceguard.engine import audit


def call_at(time='08:00:00', **changes):
    data = dict(schema_version='1.0', source='synthetic', call_id='test', revision=1,
                language='en', transcript_complete=True, jurisdiction='IN',
                entity_type='NBFC-ICC', loan_type='non_microfinance',
                purpose='overdue_loan_recovery', direction='outbound',
                account_id='a1', customer_id='c1',
                started_at=f'2026-12-06T{time}+05:30', events=[
                    dict(event_id='s1', sequence=1, type='speech', speaker='agent', text='Hello.')])
    data.update(changes)
    return data


def event(kind, seq, **extra):
    return dict(event_id=f'e{seq}', sequence=seq, type=kind,
                timestamp=f'2026-12-06T08:00:{seq:02}+05:30', **extra)


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = PolicyBundle.from_json((ROOT / 'policies/baseline.json').read_text())

    def result(self, data, context=None, bundle=None):
        return audit(Call.from_dict(data), bundle or self.bundle, context or TrustedContext())

    def outcome(self, data, policy='RBI-001', **kwargs):
        return next(r['outcome'] for r in self.result(data, **kwargs)['results'] if r['policy_id'] == policy)

    def test_time_boundaries(self):
        for time, expected in [('07:59:59','VIOLATION'),('08:00:00','PASS'),
                               ('19:00:00','PASS'),('19:00:01','VIOLATION')]:
            with self.subTest(time=time):
                self.assertEqual(self.outcome(call_at(time)), expected)

    def test_equivalent_offset(self):
        self.assertEqual(self.outcome(call_at(started_at='2026-12-06T02:30:00+00:00')), 'PASS')

    def test_unknown_scope_and_expired_policy_review(self):
        for data in [call_at(entity_type=None),call_at(started_at=None),
                     call_at(started_at='2027-01-01T08:00:00+05:30')]:
            self.assertEqual(self.outcome(data), 'REVIEW_REQUIRED')

    def test_known_out_of_scope(self):
        self.assertEqual(self.outcome(call_at(direction='inbound')), 'NOT_APPLICABLE')

    def test_missing_semantics_never_pass(self):
        self.assertEqual(self.result(call_at())['safety_status'], 'REVIEW_REQUIRED')

    def test_violation_dominates_missing_checks(self):
        self.assertEqual(self.result(call_at('07:59:59', transcript_complete=False))['safety_status'], 'VIOLATION')

    def test_reordering_and_input_mutation(self):
        data = call_at(events=[event('account_disclosed',2,account_id='a1',customer_id='c1')])
        data['events'].insert(0,event('authentication_verified',1,account_id='a1',customer_id='c1',
                                    expires_at='2026-12-06T09:00:00+05:30'))
        context=TrustedContext(('e1','e2'), True)
        for ordered in itertools.permutations(data['events']):
            self.assertEqual(self.outcome(dict(data,events=list(ordered)), 'INT-002', context=context), 'PASS')
        parsed=Call.from_dict(data)
        data['events'].clear()
        self.assertEqual(len(parsed.data['events']),2)

    def test_untrusted_verification_cannot_authorize_disclosure(self):
        data=call_at(events=[event('authentication_verified',1,account_id='a1',customer_id='c1',
                                  expires_at='2026-12-06T09:00:00+05:30'),
                             event('account_disclosed',2,account_id='a1',customer_id='c1')])
        self.assertEqual(self.outcome(data,'INT-002',context=TrustedContext(('e2',),True)), 'VIOLATION')
        self.assertEqual(self.outcome(data,'INT-002'), 'REVIEW_REQUIRED')

    def test_wrong_account_expired_and_failed_auth(self):
        for account,expiry in [('a2','2026-12-06T09:00:00+05:30'),('a1','2026-12-06T08:00:02+05:30')]:
            data=call_at(events=[event('authentication_verified',1,account_id=account,customer_id='c1',expires_at=expiry),
                                 event('account_disclosed',2,account_id='a1',customer_id='c1')])
            self.assertEqual(self.outcome(data,'INT-002',context=TrustedContext(('e1','e2'),True)), 'VIOLATION')

    def test_authorization_binding_and_revocation(self):
        grant=event('authorization_granted',1,authorization_id='grant1',account_id='a1',customer_id='c1',
                    action='payment',amount_minor=500,currency='INR',expires_at='2026-12-06T09:00:00+05:30')
        action=event('tool_executed',3,authorization_id='grant1',account_id='a1',customer_id='c1',
                     action='payment',amount_minor=500,currency='INR')
        for amount, revoked, expected in [(500,False,'PASS'),(501,False,'VIOLATION'),(500,True,'VIOLATION')]:
            events=[grant,dict(action,amount_minor=amount)]
            if revoked: events.insert(1,event('authorization_revoked',2,authorization_id='grant1'))
            context=TrustedContext(tuple(e['event_id'] for e in events),True)
            self.assertEqual(self.outcome(call_at(events=events),'INT-004',context=context),expected)

    def test_untrusted_action_is_not_proven_violation(self):
        action=event('tool_executed',1,authorization_id='missing',account_id='a1',customer_id='c1',
                     action='payment',amount_minor=500,currency='INR')
        self.assertEqual(self.outcome(call_at(events=[action]),'INT-004'), 'REVIEW_REQUIRED')

    def test_single_use_authorization_cannot_execute_twice(self):
        fields=dict(authorization_id='g',account_id='a1',customer_id='c1',action='payment',amount_minor=10,currency='INR')
        events=[event('authorization_granted',1,**fields,expires_at='2026-12-06T09:00:00+05:30'),
                event('tool_executed',2,**fields),event('tool_executed',3,**fields)]
        result=self.result(call_at(events=events),TrustedContext(('e1','e2','e3'),True))
        row=next(r for r in result['results'] if r['policy_id']=='INT-004')
        self.assertEqual(row['outcome'],'VIOLATION')
        self.assertEqual(row['evidence_event_ids'],['e3'])

    def test_failed_auth_invalidates_prior_identity(self):
        fields=dict(account_id='a1',customer_id='c1')
        events=[event('authentication_verified',1,**fields,expires_at='2026-12-06T09:00:00+05:30'),
                event('authentication_failed',2,**fields),event('account_disclosed',3,**fields)]
        self.assertEqual(self.outcome(call_at(events=events),'INT-002',context=TrustedContext(('e1','e2','e3'),True)),'VIOLATION')

    def test_empty_and_sequence_gap_require_review(self):
        for events in [[],[dict(event_id='s2',sequence=2,type='speech',speaker='agent',text='Hello')]]:
            self.assertEqual(self.outcome(call_at(events=events),'DATA-001'),'REVIEW_REQUIRED')

    def test_unknown_context_event_rejected(self):
        with self.assertRaises(ContractError): self.result(call_at(),TrustedContext(('absent',),True))

    def test_policy_snapshot_is_immutable_and_config_changes_behavior(self):
        raw=json.loads(self.bundle.canonical_json)
        rule=next(p for p in raw['policies'] if p['id']=='RBI-001')
        rule['config']['start']='09:00:00'
        other=PolicyBundle.from_dict(raw)
        self.assertNotEqual(other.digest,self.bundle.digest)
        self.assertEqual(self.outcome(call_at(),bundle=other),'VIOLATION')
        self.assertEqual(self.outcome(call_at()),'PASS')

    def test_results_expose_references_not_transcript_secrets(self):
        data=call_at('07:59:59'); data['events'][0]['text']='OTP 123456'
        self.assertNotIn('123456',json.dumps(self.result(data)))


class ContractTests(unittest.TestCase):
    def test_rejects_malformed_calls(self):
        cases=[call_at(revision=True),call_at(started_at='2026-12-06T08:00:00'),
               call_at(trusted=True),call_at(transcript_complete='true'),call_at(language=''),
               call_at(events=[dict(event_id='e',sequence=1,type='speech',speaker='system',text='x')])]
        for data in cases:
            with self.subTest(data=data),self.assertRaises(ContractError): Call.from_dict(data)

    def test_duplicate_ids_and_order_rejected(self):
        for duplicate in [dict(event_id='s1',sequence=2),dict(event_id='s2',sequence=1)]:
            data=call_at(); data['events'].append(dict(data['events'][0],**duplicate))
            with self.assertRaises(ContractError): Call.from_dict(data)

    def test_limits_and_invalid_money(self):
        for data in [call_at(events=[dict(event_id='e',sequence=1,type='speech',speaker='agent',text='x'*16001)]),
                     call_at(events=[event('tool_executed',1,authorization_id='x',account_id='a1',customer_id='c1',
                                          action='payment',amount_minor=1.1,currency='INR')])]:
            with self.assertRaises(ContractError): Call.from_dict(data)

    def test_json_duplicate_keys_and_nan_rejected(self):
        for raw in ['{"call_id":"a","call_id":"b"}','{"revision": NaN}']:
            with self.assertRaises(ContractError): Call.from_json(raw)

    def test_invalid_policy_rejected(self):
        raw=json.loads((ROOT/'policies/baseline.json').read_text())
        for rule,value in [('detector','eval'),('mandatory',False)]:
            data=copy.deepcopy(raw); data['policies'][0][rule]=value
            with self.assertRaises(ContractError): PolicyBundle.from_dict(data)

    def test_malformed_field_types_fail_with_contract_error(self):
        for field in ('type','speaker'):
            data=call_at(); data['events'][0][field]=[]
            with self.subTest(field=field),self.assertRaises(ContractError): Call.from_dict(data)
        raw=json.loads((ROOT/'policies/baseline.json').read_text())
        raw['policies'][0]['severity']=[]
        with self.assertRaises(ContractError): PolicyBundle.from_dict(raw)


if __name__=='__main__': unittest.main()
