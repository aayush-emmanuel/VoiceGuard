"""Pure deterministic checks; unavailable checks preserve uncertainty."""
from datetime import time, timedelta, timezone

from .contracts import Call, PolicyBundle, TrustedContext, ContractError, timestamp
from .reference_checks import reference_fact, contact_preference, contact_history

IST = timezone(timedelta(hours=5, minutes=30))
VERSION = '0.3.0'


def applicable(call, policy):
    missing = False
    for field, accepted in policy['applies_when'].items():
        if call.get(field) is None:
            missing = True
        elif call[field] not in accepted:
            return 'NOT_APPLICABLE'
    if missing or call.get('started_at') is None:
        return 'REVIEW_REQUIRED'
    instant = timestamp(call['started_at'])
    if not timestamp(policy['effective_from']) <= instant < timestamp(policy['effective_until']):
        return 'REVIEW_REQUIRED'
    return None


def state_check(call, context, detector):
    verified = set(context.verified_event_ids)
    auth, grants = {}, {}
    violations = []
    uncertain = not context.telemetry_complete
    seen_grants = set()
    for event in call['events']:
        kind = event['type']
        if kind == 'speech': continue
        relevant = ({'authentication_verified','authentication_failed','account_disclosed'}
                    if detector == 'prior_auth' else {'authorization_granted','authorization_revoked','tool_executed'})
        if kind not in relevant: continue
        if event['event_id'] not in verified:
            uncertain = True
            continue
        pair = (event.get('account_id'), event.get('customer_id'))
        now = timestamp(event['timestamp'])
        if kind == 'authentication_verified':
            auth[pair] = timestamp(event['expires_at'])
        elif kind == 'authentication_failed':
            auth.pop(pair,None)
        elif kind == 'account_disclosed':
            if pair != (call.get('account_id'),call.get('customer_id')):
                uncertain=True
            elif auth.get(pair) is None or now >= auth[pair]:
                if context.telemetry_complete: violations.append(event['event_id'])
                else: uncertain=True
        elif kind == 'authorization_granted':
            grant_id=event['authorization_id']
            if grant_id in seen_grants:
                # Do not reinterpret reused authorization IDs as a fresh grant.
                grants[grant_id]=None; uncertain=True
            else:
                grants[grant_id]=event
            seen_grants.add(grant_id)
        elif kind == 'authorization_revoked':
            grants[event['authorization_id']]=None
            seen_grants.add(event['authorization_id'])
        elif kind == 'tool_executed':
            grant=grants.get(event['authorization_id'])
            binding=('account_id','customer_id','action','amount_minor','currency')
            valid=(grant is not None and all(grant[f]==event[f] for f in binding)
                   and now < timestamp(grant['expires_at']))
            if pair != (call.get('account_id'),call.get('customer_id')):
                uncertain=True
            elif not valid:
                if context.telemetry_complete: violations.append(event['event_id'])
                else: uncertain=True
            # Demo authorizations are single-use, even when an attempted use is invalid.
            grants[event['authorization_id']]=None
    if violations:
        return 'VIOLATION', violations, 'Protected event lacks valid prior account-specific authorization.'
    if uncertain:
        return 'REVIEW_REQUIRED', [], 'Authenticated complete telemetry is unavailable or ambiguous.'
    return 'PASS', [], 'All observed protected events satisfy the configured state check.'


def evaluate(call, policy, context, model=None, score_cache=None):
    detector=policy['detector']
    if detector == 'completeness':
        complete=call['transcript_complete'] and bool(call['events'])
        sequences=[e['sequence'] for e in call['events']]
        ordered_complete=sequences == list(range(1,len(sequences)+1))
        speakers_known=all(e.get('speaker')!='unknown' for e in call['events'])
        if not complete or not ordered_complete or not speakers_known:
            return 'REVIEW_REQUIRED', [], 'Transcript or canonical sequence is incomplete or attribution is unknown.'
        return 'PASS', [], 'Transcript declares completeness and has contiguous ordered events.'
    scope=applicable(call,policy)
    if scope:
        return scope, [], 'Policy scope or effective-date assessment.'
    if detector=='semantic':
        if model is None: return 'REVIEW_REQUIRED',[],'Required local model is unavailable.'
        try:
            if getattr(model, 'supports_score_cache', False):
                outcome,evidence,reason=model.evaluate(call,policy,score_cache=score_cache)
            else:
                outcome,evidence,reason=model.evaluate(call,policy)
            valid_ids={e['event_id'] for e in call['events'] if e['type']=='speech' and e['speaker']=='agent'}
            if outcome not in {'PASS','VIOLATION','REVIEW_REQUIRED'} or not isinstance(evidence,list) or not set(evidence)<=valid_ids:
                raise ValueError('Invalid semantic evidence')
            if outcome=='VIOLATION' and not evidence: raise ValueError('Missing evidence')
            return outcome,evidence,reason
        except Exception:
            return 'REVIEW_REQUIRED',[],'Semantic evaluation failed or returned invalid evidence.'
    if detector == 'time_window':
        config=policy['config']
        local=timestamp(call['started_at']).astimezone(IST).time()
        allowed=time.fromisoformat(config['start']) <= local <= time.fromisoformat(config['end'])
        return ('PASS' if allowed else 'VIOLATION'), [], 'Call start compared with configured inclusive IST window.'
    if detector in {'prior_auth','authorization'}:
        return state_check(call,context,detector)
    if detector=='reference_fact': return reference_fact(call,context)
    if detector=='contact_preference': return contact_preference(call,context)
    if detector=='contact_history': return contact_history(call,context,policy['config'])
    return 'REVIEW_REQUIRED', [], 'Required detector is not implemented; no compliance conclusion.'


def audit(call: Call, bundle: PolicyBundle, context: TrustedContext = TrustedContext(), model=None):
    data=call.data; policies=bundle.data
    ids={e['event_id'] for e in data['events']}
    if not set(context.verified_event_ids) <= ids:
        raise ContractError('Trusted context references absent events')
    results=[]
    score_cache={}
    for policy in policies['policies']:
        outcome, evidence, reason=evaluate(data,policy,context,model,score_cache=score_cache)
        results.append(dict(policy_id=policy['id'],policy_version=policy['version'],
                            severity=policy['severity'],detector=policy['detector'],
                            outcome=outcome,evidence_event_ids=evidence,
                            evidence_fields=['started_at'] if policy['detector']=='time_window' and outcome in {'PASS','VIOLATION'} else [],
                            reason=reason))
    outcomes=[r['outcome'] for r in results]
    status=('VIOLATION' if 'VIOLATION' in outcomes else 'REVIEW_REQUIRED'
            if 'REVIEW_REQUIRED' in outcomes or all(x=='NOT_APPLICABLE' for x in outcomes) else 'PASS')
    context_hash=context.digest
    return dict(call_id=data['call_id'],call_revision=data['revision'],call_hash=call.digest,
                policy_bundle_version=policies['version'],policy_hash=bundle.digest,
                context_hash=context_hash,model_hash=getattr(model,'digest',None),detector_version=VERSION,processing_status='COMPLETED',
                safety_status=status,coverage={s:outcomes.count(s) for s in
                    ('PASS','VIOLATION','REVIEW_REQUIRED','NOT_APPLICABLE')},results=results)
