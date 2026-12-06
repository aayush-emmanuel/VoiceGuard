"""Release acceptance against the running Compose API and PostgreSQL worker."""
import json
from pathlib import Path
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:8000'
KEY = 'local-demo-key-voiceguard-only-2026'


def request(path, body=None):
    payload = None if body is None else json.dumps(body).encode()
    req = Request(BASE + path, data=payload,
                  headers={'X-API-Key': KEY, 'Content-Type': 'application/json'})
    with urlopen(req, timeout=5) as response:
        return json.load(response)


def wait_ready():
    deadline = time.monotonic() + 60
    while True:
        try:
            assert request('/health/ready')['status'] == 'ready'
            break
        except (URLError, TimeoutError, ConnectionError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)


def main():
    wait_ready()
    deadline = time.monotonic() + 60
    expected_packet = json.loads((ROOT / 'datasets/evaluation/human_review_packet.json').read_text())
    assert request('/api/v1/review-packet') == expected_packet, 'Container review asset differs/missing'
    call = json.loads((ROOT / 'datasets/samples/credential_request.json').read_text())
    submitted = request('/api/v1/calls', call)
    replay = request('/api/v1/calls', call)
    assert replay['audit_id'] == submitted['audit_id'] and not replay['created']
    while True:
        result = request(submitted['status_url'])
        assert result['status'] != 'FAILED', result
        if result['status'] == 'COMPLETED':
            assert result['result']['safety_status'] == 'VIOLATION', result
            break
        if time.monotonic() >= deadline:
            raise TimeoutError('Accepted audit did not complete')
        time.sleep(.2)
    print('STACK_VERIFIED: PostgreSQL acceptance, duplicate replay, worker VIOLATION and bundled review packet')


if __name__ == '__main__':
    main()
