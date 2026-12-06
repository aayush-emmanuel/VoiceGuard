"""Evaluate original generated deterministic cases; not a semantic accuracy benchmark."""
import argparse
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
import platform
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from voiceguard.contracts import PolicyBundle
from voiceguard.engine import audit
from voiceguard.simulator import generate


def evaluate(seed, count, output=None):
    bundle=PolicyBundle.from_json((ROOT/'policies/baseline.json').read_text(encoding='utf-8'))
    scenarios=list(generate(seed,count))
    failures=[]; outcomes=Counter(); families=Counter(); actual=[]
    start=time.perf_counter()
    for case in scenarios:
        result=audit(case.call,bundle,case.context)
        outcome=next(r['outcome'] for r in result['results'] if r['policy_id']==case.policy_id)
        outcomes[outcome]+=1; families[case.family]+=1
        actual.append(dict(call_id=case.call.data['call_id'],policy_id=case.policy_id,outcome=outcome))
        if outcome!=case.expected:
            failures.append(dict(call_id=case.call.data['call_id'],policy_id=case.policy_id,expected=case.expected,actual=outcome))
    report=dict(kind='synthetic_deterministic_regression',seed=seed,cases=count,matched=count-len(failures),
                failures=failures,policy_hash=bundle.digest,elapsed_seconds=round(time.perf_counter()-start,6),
                python=platform.python_version(),platform=platform.platform(),outcomes=dict(outcomes),families=dict(families),
                human_reviewed_labels=0,limitations='Agent-authored regression cases; not independent human labels, held-out ML evaluation or production throughput.')
    if output:
        output.mkdir(parents=True,exist_ok=True)
        # Labels live outside the call and reference input files. Runtime sees neither family nor expected outcome.
        for filename,rows in [('calls.jsonl',[c.call.data for c in scenarios]),
                              ('contexts.jsonl',[dict(call_id=c.call.data['call_id'],context=asdict(c.context)) for c in scenarios]),
                              ('expected.jsonl',[dict(call_id=c.call.data['call_id'],policy_id=c.policy_id,expected=c.expected,family=c.family) for c in scenarios]),
                              ('actual.jsonl',actual)]:
            (output/filename).write_text(''.join(json.dumps(row,sort_keys=True)+'\n' for row in rows),encoding='utf-8')
        (output/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed',type=int,default=20261206)
    parser.add_argument('--count',type=int,default=80)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    result=evaluate(args.seed,args.count,args.output)
    print(json.dumps(result,indent=2))
    raise SystemExit(bool(result['failures']))
