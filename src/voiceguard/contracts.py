"""Bounded, immutable JSON contracts. No client-controlled trust flag."""
from dataclasses import dataclass, asdict
from datetime import datetime, time
import hashlib
import json
import re

MAX_BYTES = 2_000_000


class ContractError(ValueError):
    pass


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError('Duplicate JSON key')
        result[key] = value
    return result


def read_json(raw):
    if not isinstance(raw, str) or len(raw.encode('utf-8')) > MAX_BYTES:
        raise ContractError('JSON payload exceeds limit or is not text')
    try:
        return json.loads(raw, object_pairs_hook=_pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(ContractError('Nonfinite JSON value')))
    except (ValueError, RecursionError) as exc:
        raise ContractError('Invalid JSON document') from exc


def canonical(data):
    try:
        raw = json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
        if len(raw.encode('utf-8')) > MAX_BYTES:
            raise ContractError('Payload exceeds limit')
        return raw
    except (TypeError, ValueError, RecursionError) as exc:
        raise ContractError('Invalid JSON data') from exc


def keys(data, allowed, required):
    if type(data) is not dict or set(data) - set(allowed) or set(required) - set(data):
        raise ContractError('Unknown or missing fields')


def string(value, limit=128):
    if type(value) is not str or not value.strip() or len(value) > limit:
        raise ContractError('Invalid string or string length')


def integer(value, minimum=0, maximum=10**15):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ContractError('Invalid integer or range')


def timestamp(value):
    string(value, 64)
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ContractError('Invalid timestamp') from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise ContractError('Timestamp requires UTC offset')
    return result


EVENT_FIELDS = {
    'speech': {'speaker', 'text'},
    'authentication_verified': {'account_id', 'customer_id', 'expires_at'},
    'authentication_failed': {'account_id', 'customer_id'},
    'account_disclosed': {'account_id', 'customer_id'},
    'authorization_granted': {'authorization_id', 'account_id', 'customer_id', 'action',
                              'amount_minor', 'currency', 'expires_at'},
    'authorization_revoked': {'authorization_id'},
    'tool_executed': {'authorization_id', 'account_id', 'customer_id', 'action', 'amount_minor', 'currency'},
    'financial_claim': {'account_id','customer_id','currency','balance_type','amount_minor','speech_event_id'},
}
SCOPE_FIELDS = {'jurisdiction', 'entity_type', 'loan_type', 'purpose', 'direction'}


def validate_call(data):
    required = {'schema_version','source','call_id','revision','language','transcript_complete','events'}
    allowed = required | SCOPE_FIELDS | {'account_id','customer_id','agent_id','started_at','ended_at'}
    keys(data, allowed, required)
    if data['schema_version'] != '1.0' or type(data['transcript_complete']) is not bool:
        raise ContractError('Unsupported schema or invalid completeness')
    integer(data['revision'], 1)
    for name in allowed - {'events','revision','transcript_complete','started_at','ended_at'}:
        if name in data and data[name] is not None:
            string(data[name])
        elif name in required:
            raise ContractError('Required string is null')
    for name in ('started_at','ended_at'):
        if data.get(name) is not None:
            timestamp(data[name])
    if data.get('started_at') and data.get('ended_at'):
        if timestamp(data['ended_at']) < timestamp(data['started_at']):
            raise ContractError('End precedes start')
    events = data['events']
    if type(events) is not list or len(events) > 2000:
        raise ContractError('Invalid event list or too many events')
    ids, sequences = set(), set()
    for event in events:
        if type(event) is not dict or type(event.get('type')) is not str or event['type'] not in EVENT_FIELDS:
            raise ContractError('Unsupported event type')
        base = {'event_id','sequence','type'}
        specific = EVENT_FIELDS[event['type']]
        keys(event, base | specific | {'timestamp'}, base | specific |
             ({'timestamp'} if event['type'] != 'speech' else set()))
        integer(event['sequence'], 1, 1_000_000)
        string(event['event_id'])
        if event['event_id'] in ids or event['sequence'] in sequences:
            raise ContractError('Duplicate event identity or sequence')
        ids.add(event['event_id']); sequences.add(event['sequence'])
        for name in specific - {'amount_minor'}:
            string(event[name], 16000 if name == 'text' else 128)
        if 'amount_minor' in event:
            integer(event['amount_minor'])
        if 'currency' in event and not re.fullmatch('[A-Z]{3}', event['currency']):
            raise ContractError('Invalid currency')
        if event['type'] == 'speech' and event['speaker'] not in {'agent','customer','third_party','unknown'}:
            raise ContractError('Invalid speaker')
        if 'timestamp' in event:
            instant = timestamp(event['timestamp'])
            if data.get('started_at') and instant < timestamp(data['started_at']):
                raise ContractError('Event precedes call')
            if data.get('ended_at') and instant > timestamp(data['ended_at']):
                raise ContractError('Event follows call')
        if 'expires_at' in event and timestamp(event['expires_at']) <= timestamp(event['timestamp']):
            raise ContractError('Expiry must follow grant')
    ordered = sorted(events, key=lambda e: e['sequence'])
    by_id = {e['event_id']: e for e in ordered}
    for event in ordered:
        if event['type'] == 'financial_claim':
            speech = by_id.get(event['speech_event_id'])
            if speech is None or speech['type'] != 'speech' or speech['speaker'] != 'agent' or speech['sequence'] >= event['sequence']:
                raise ContractError('Claim must reference earlier agent speech')
    instants = [timestamp(e['timestamp']) for e in ordered if 'timestamp' in e]
    if instants != sorted(instants):
        raise ContractError('Timestamps conflict with event sequence')
    return dict(data, events=ordered)


@dataclass(frozen=True)
class Call:
    canonical_json: str

    def __post_init__(self):
        validated = validate_call(read_json(self.canonical_json))
        object.__setattr__(self, 'canonical_json', canonical(validated))

    @classmethod
    def from_dict(cls, data):
        return cls(canonical(data))

    @classmethod
    def from_json(cls, raw):
        return cls(raw)

    @property
    def data(self):
        return json.loads(self.canonical_json)

    @property
    def digest(self):
        return hashlib.sha256(self.canonical_json.encode()).hexdigest()


@dataclass(frozen=True)
class TrustedContext:
    """Server-side adapter attestation; never populate from unauthenticated request JSON.

    Complete telemetry means the adapter attests all relevant structured events are
    present. IDs indicate authenticated origin, not that statements are true.
    """
    verified_event_ids: tuple[str, ...] = ()
    telemetry_complete: bool = False
    balance_facts: tuple = ()
    preferences: tuple = ()
    contacts: tuple = ()
    history_from: str | None = None
    history_until: str | None = None
    history_account_id: str | None = None
    history_customer_id: str | None = None

    def __post_init__(self):
        if type(self.verified_event_ids) is not tuple or type(self.telemetry_complete) is not bool:
            raise ContractError('Invalid trusted context')
        for event_id in self.verified_event_ids:
            string(event_id)
        if len(self.verified_event_ids) > 2000 or len(set(self.verified_event_ids)) != len(self.verified_event_ids):
            raise ContractError('Invalid context event IDs')
        from .references import BalanceFact, Preference, Contact
        for items, cls, identifier in ((self.balance_facts,BalanceFact,'fact_id'),
                                       (self.preferences,Preference,'preference_id'),
                                       (self.contacts,Contact,'contact_id')):
            if type(items) is not tuple or len(items)>2000 or any(type(x) is not cls for x in items):
                raise ContractError('Invalid trusted snapshot records')
            if len({getattr(x,identifier) for x in items}) != len(items):
                raise ContractError('Duplicate trusted snapshot record')
        if (self.history_from is None) != (self.history_until is None):
            raise ContractError('History requires both coverage bounds')
        if self.history_from is not None and timestamp(self.history_from)>=timestamp(self.history_until):
            raise ContractError('Invalid history coverage')
        if self.history_from is not None:
            string(self.history_account_id); string(self.history_customer_id)
        elif self.history_account_id is not None or self.history_customer_id is not None:
            raise ContractError('History scope requires coverage bounds')
        seen_calls={}
        for contact in self.contacts:
            payload=asdict(contact); payload.pop('contact_id')
            if contact.call_id in seen_calls and seen_calls[contact.call_id]!=payload:
                raise ContractError('Conflicting historical call records')
            seen_calls[contact.call_id]=payload

    @property
    def digest(self):
        data=asdict(self)
        data['verified_event_ids']=sorted(data['verified_event_ids'])
        for name,identifier in [('balance_facts','fact_id'),('preferences','preference_id'),('contacts','contact_id')]:
            data[name]=sorted(data[name],key=lambda r:r[identifier])
        return hashlib.sha256(canonical(data).encode()).hexdigest()


@dataclass(frozen=True)
class PolicyBundle:
    canonical_json: str

    def __post_init__(self):
        data = read_json(self.canonical_json)
        keys(data, {'version','policies'}, {'version','policies'})
        string(data['version'])
        if type(data['policies']) is not list or not 1 <= len(data['policies']) <= 100:
            raise ContractError('Invalid policy list')
        ids = set()
        for policy in data['policies']:
            fields={'id','version','detector','severity','mandatory','source','applies_when','config','effective_from','effective_until'}
            keys(policy, fields, fields)
            for field in ('id','version','source','severity','detector'):
                string(policy[field], 2000)
            if policy['id'] in ids:
                raise ContractError('Duplicate policy ID')
            ids.add(policy['id'])
            if policy['mandatory'] is not True:
                raise ContractError('All supported policies must be mandatory')
            if policy['severity'] not in {'low','medium','high','critical'}:
                raise ContractError('Unknown severity')
            if timestamp(policy['effective_from']) >= timestamp(policy['effective_until']):
                raise ContractError('Invalid policy validity interval')
            keys(policy['applies_when'], SCOPE_FIELDS, set())
            for value in policy['applies_when'].values():
                if type(value) is not list or not value:
                    raise ContractError('Applicability values must be nonempty lists')
                for item in value: string(item)
            detector=policy['detector']; config=policy['config']
            if detector == 'time_window':
                keys(config, {'start','end','timezone'}, {'start','end','timezone'})
                if config['timezone'] != 'Asia/Kolkata':
                    raise ContractError('Only Asia/Kolkata currently supported')
                try:
                    start,end=time.fromisoformat(config['start']),time.fromisoformat(config['end'])
                    if start.tzinfo or end.tzinfo or start > end: raise ValueError()
                except (ValueError,TypeError) as exc:
                    raise ContractError('Invalid time window') from exc
            elif detector == 'contact_history':
                keys(config,{'window_hours','review_at'},{'window_hours','review_at'})
                integer(config['window_hours'],1,720)
                integer(config['review_at'],1,2000)
            elif detector in {'completeness','prior_auth','authorization','unavailable','reference_fact','contact_preference','semantic'}:
                keys(config,set(),set())
            else:
                raise ContractError('Unsupported detector')
        data['policies'].sort(key=lambda p:p['id'])
        object.__setattr__(self,'canonical_json',canonical(data))

    @classmethod
    def from_dict(cls,data): return cls(canonical(data))

    @classmethod
    def from_json(cls,raw): return cls(raw)

    @property
    def data(self): return json.loads(self.canonical_json)

    @property
    def digest(self): return hashlib.sha256(self.canonical_json.encode()).hexdigest()
