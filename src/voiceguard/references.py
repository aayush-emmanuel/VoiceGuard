"""Immutable trusted snapshots; only authenticated adapters may construct these."""
from dataclasses import dataclass
import re
from .contracts import ContractError, string, integer, timestamp


def interval(start, end):
    if timestamp(start) >= timestamp(end):
        raise ContractError('Invalid reference validity interval')


@dataclass(frozen=True)
class BalanceFact:
    fact_id: str
    account_id: str
    customer_id: str
    currency: str
    balance_type: str
    amount_minor: int
    valid_from: str
    valid_until: str

    def __post_init__(self):
        for value in (self.fact_id,self.account_id,self.customer_id,self.currency,self.balance_type): string(value)
        if not re.fullmatch('[A-Z]{3}',self.currency): raise ContractError('Invalid fact currency')
        integer(self.amount_minor)
        interval(self.valid_from,self.valid_until)


@dataclass(frozen=True)
class Preference:
    preference_id: str
    account_id: str
    customer_id: str
    purpose: str
    channel: str
    blocked: bool
    valid_from: str
    valid_until: str

    def __post_init__(self):
        for value in (self.preference_id,self.account_id,self.customer_id,self.purpose,self.channel): string(value)
        if type(self.blocked) is not bool: raise ContractError('Invalid preference state')
        interval(self.valid_from,self.valid_until)


@dataclass(frozen=True)
class Contact:
    contact_id: str
    account_id: str
    customer_id: str
    call_id: str
    purpose: str
    channel: str
    direction: str
    started_at: str

    def __post_init__(self):
        for value in (self.contact_id,self.account_id,self.customer_id,self.call_id,self.purpose,self.channel,self.direction): string(value)
        if self.direction not in {'inbound','outbound'}: raise ContractError('Invalid contact direction')
        timestamp(self.started_at)
