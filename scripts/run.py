"""Offline end-to-end sample audit; exit 0 = processing succeeded, not safe call."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from voiceguard.config import Settings
from voiceguard.contracts import Call, PolicyBundle, MAX_BYTES
from voiceguard.engine import audit
from voiceguard.semantic import SemanticModel


def bounded_read(path):
    with path.open('rb') as stream:
        data=stream.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES: raise ValueError('Input exceeds byte limit')
    return data.decode('utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('call',nargs='?',type=Path)
    parser.add_argument('--policies',type=Path,default=ROOT/'policies/baseline.json')
    args=parser.parse_args()
    start=time.perf_counter()
    try:
        Settings.from_env(os.environ)
        bundle=PolicyBundle.from_json(bounded_read(args.policies))
        paths=([args.call] if args.call else sorted((ROOT/'datasets/samples').glob('*.json'))+
               sorted((ROOT/'datasets/scenarios').glob('*.json')))
        if not paths: raise ValueError('No sample files')
        model=SemanticModel.load(ROOT/'models/semantic.json') if (ROOT/'models/semantic.json').exists() else None
        results=[audit(Call.from_json(bounded_read(path)),bundle,model=model) for path in paths]
        print(json.dumps(dict(mode='offline',external_requests=0,audits=results,
                              elapsed_seconds=round(time.perf_counter()-start,6)),indent=2))
        return 0
    except (ValueError,OSError):
        # Do not echo user-controlled transcript, file content or secrets in errors.
        print(json.dumps(dict(error='Invalid input/configuration or unreadable file',
                              safety_status='NOT_EVALUATED')),file=sys.stderr)
        return 2


if __name__=='__main__': raise SystemExit(main())
