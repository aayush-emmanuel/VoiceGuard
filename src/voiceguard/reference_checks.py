"""Checks against explicit reference snapshots; no transcript amount extraction."""
from datetime import timedelta
from .contracts import timestamp


def matches(record,call):
    return (record.account_id,record.customer_id)==(call.get('account_id'),call.get('customer_id'))


def reference_fact(call,context):
    uncertain=not context.telemetry_complete
    violations=[]
    for event in call['events']:
        if event['type']!='financial_claim': continue
        if event['event_id'] not in context.verified_event_ids:
            uncertain=True; continue
        if (event['account_id'],event['customer_id'])!=(call.get('account_id'),call.get('customer_id')):
            uncertain=True; continue
        now=timestamp(event['timestamp'])
        facts=[f for f in context.balance_facts if matches(f,call) and
               f.currency==event['currency'] and f.balance_type==event['balance_type'] and
               timestamp(f.valid_from)<=now<timestamp(f.valid_until)]
        values={f.amount_minor for f in facts}
        if len(values)!=1:
            uncertain=True
        elif event['amount_minor']!=next(iter(values)):
            violations.append(event['event_id'])
    if violations: return 'VIOLATION',violations,'Normalized agent claim differs from the matching authoritative fact.'
    if uncertain: return 'REVIEW_REQUIRED',[],'Claim normalization or matching current reference fact is unavailable or conflicting.'
    return 'PASS',[],'Observed normalized claims match applicable facts; this does not verify unnormalized speech.'


def contact_preference(call,context):
    if call.get('direction')=='inbound': return 'NOT_APPLICABLE',[],'Inbound call is outside outbound contact preference rule.'
    if call.get('direction')!='outbound' or not call.get('purpose'):
        return 'REVIEW_REQUIRED',[],'Call direction or purpose is unknown.'
    now=timestamp(call['started_at'])
    records=[p for p in context.preferences if matches(p,call) and p.channel=='voice' and
             p.purpose==call['purpose'] and timestamp(p.valid_from)<=now<timestamp(p.valid_until)]
    states={p.blocked for p in records}
    if len(states)!=1: return 'REVIEW_REQUIRED',[],'Applicable current preference snapshot is missing or conflicting.'
    if True in states: return 'VIOLATION',[],'Outbound call conflicts with applicable internal voice-contact preference.'
    return 'PASS',[],'Applicable internal voice-contact preference permits this call.'


def contact_history(call,context,config):
    if not call.get('account_id') or not call.get('customer_id'):
        return 'REVIEW_REQUIRED',[],'Customer/account identity is required to evaluate history.'
    now=timestamp(call['started_at']); start=now-timedelta(hours=config['window_hours'])
    records=[c for c in context.contacts if matches(c,call) and c.direction=='outbound' and
             c.channel=='voice' and c.purpose==call.get('purpose') and c.call_id!=call['call_id'] and
             start<=timestamp(c.started_at)<now]
    # Several delivery records for the same historical call count once.
    count=len({c.call_id for c in records})+1
    if count>=config['review_at']:
        return 'REVIEW_REQUIRED',[],f'Observed {count} calls including current call reach an internal review trigger; not a regulatory violation finding.'
    complete=(context.history_from is not None and
              (context.history_account_id,context.history_customer_id)==(call['account_id'],call['customer_id']) and
              timestamp(context.history_from)<=start and
              timestamp(context.history_until)>=now)
    if not complete: return 'REVIEW_REQUIRED',[],'Contact history does not cover the complete configured lookback.'
    return 'PASS',[],f'Observed {count} calls below the internal trigger; this does not prove absence of harassment.'
