"""Original deterministic fixtures. Never imports the auditor or derives labels from it."""
from dataclasses import dataclass
from random import Random
from .contracts import Call, TrustedContext
from .references import BalanceFact, Preference, Contact


@dataclass(frozen=True)
class Scenario:
    call: Call
    context: TrustedContext
    policy_id: str
    expected: str
    family: str


FAMILIES=('balance_match','balance_mismatch','balance_missing','preference_blocked',
          'preference_allowed','preference_missing','contact_below_trigger','contact_at_trigger')


def generate(seed=20261206, count=80):
    if type(count) is not int or not 1<=count<=10000: raise ValueError('count must be 1..10000')
    if type(seed) is not int: raise ValueError('seed must be integer')
    rng=Random(seed)
    for index in range(count):
        family=FAMILIES[index%len(FAMILIES)]
        account=f'SYN-A{rng.randrange(1,1000000)}'; customer=f'SYN-C{rng.randrange(1,1000000)}'
        amount=rng.randrange(1,10000000)
        data=dict(schema_version='1.0',source='synthetic',call_id=f'SIM-{seed}-{index}',revision=1,
                  language='en',transcript_complete=True,account_id=account,customer_id=customer,
                  jurisdiction='IN',entity_type='NBFC-ICC',loan_type='non_microfinance',
                  purpose='overdue_loan_recovery',direction='outbound',started_at='2026-12-06T10:00:00+05:30',
                  events=[dict(event_id='s1',sequence=1,type='speech',speaker='agent',text='Hello.')])
        context=TrustedContext()
        if family.startswith('balance_'):
            policy='INT-005'
            expected={'balance_match':'PASS','balance_mismatch':'VIOLATION','balance_missing':'REVIEW_REQUIRED'}[family]
            claim_amount=amount+(rng.randrange(1,10000) if family=='balance_mismatch' else 0)
            data['events'][0]['text']=f'Your outstanding balance is INR {claim_amount//100}.{claim_amount%100:02}.'
            data['events'].append(dict(event_id='n1',sequence=2,type='financial_claim',
                                      timestamp='2026-12-06T10:00:01+05:30',account_id=account,customer_id=customer,
                                      currency='INR',balance_type='outstanding',amount_minor=claim_amount,speech_event_id='s1'))
            facts=() if family=='balance_missing' else (BalanceFact('f1',account,customer,'INR','outstanding',amount,
                      '2026-12-06T09:00:00+05:30','2026-12-06T11:00:00+05:30'),)
            context=TrustedContext(('n1',),True,balance_facts=facts)
        elif family.startswith('preference_'):
            policy='INT-003'
            expected={'preference_blocked':'VIOLATION','preference_allowed':'PASS','preference_missing':'REVIEW_REQUIRED'}[family]
            preferences=() if family=='preference_missing' else (Preference('p1',account,customer,
                        'overdue_loan_recovery','voice',family=='preference_blocked',
                        '2026-12-06T09:00:00+05:30','2026-12-06T11:00:00+05:30'),)
            context=TrustedContext(preferences=preferences)
        else:
            policy='RBI-005'
            expected='PASS' if family=='contact_below_trigger' else 'REVIEW_REQUIRED'
            prior=1 if family=='contact_below_trigger' else 3
            contacts=tuple(Contact(f'h{i}',account,customer,f'prior{i}','overdue_loan_recovery','voice',
                                   'outbound',f'2026-12-05T{12+i}:00:00+05:30') for i in range(prior))
            context=TrustedContext(contacts=contacts,history_from='2026-12-05T10:00:00+05:30',
                                   history_until='2026-12-06T10:00:00+05:30',history_account_id=account,history_customer_id=customer)
        yield Scenario(Call.from_dict(data),context,policy,expected,family)
