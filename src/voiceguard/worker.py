"""Bounded worker process; job persistence and fencing live in PostgreSQL."""
import os
import signal
import time
from .contracts import Call, PolicyBundle
from .engine import audit
from .semantic import SemanticModel
from .storage import Store, restore_context


def run_one(store):
    job=store.claim()
    if not job: return False
    try:
        model=SemanticModel.from_json(job['model'])
        result=audit(Call.from_json(job['call_json']),PolicyBundle.from_json(job['bundle']),
                     restore_context(job['context_json']),model=model)
        result['input_payload_hash']=job['payload_hash']
        store.finish(job['id'],job['lease_token'],result)
    except Exception:
        store.fail(job['id'],job['lease_token'])
    return True


def main():
    store=Store(os.environ['DATABASE_URL']); store.migrate(); running=True
    def stop(*_):
        nonlocal running
        running=False
    signal.signal(signal.SIGTERM,stop); signal.signal(signal.SIGINT,stop)
    while running:
        try:
            if not run_one(store): time.sleep(0.2)
        except Exception:
            # Database outages leave acknowledged jobs durable; no input is logged.
            time.sleep(1)


if __name__=='__main__': main()
