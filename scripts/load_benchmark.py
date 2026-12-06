"""Staged HTTP ingestion -> queue -> worker -> persistence benchmark.

Uses real FastAPI + Uvicorn HTTP loopback and concurrent worker threads.
Supports real PostgreSQL via --database-url, or a thread-safe in-memory
harness when PostgreSQL is unavailable (labeled explicitly in output).
"""
import argparse
from collections import Counter, deque
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import socket
import sys
import threading
import time
import tracemalloc
import httpx
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from voiceguard.api import create_app
from voiceguard.contracts import Call, PolicyBundle, TrustedContext
from voiceguard.engine import audit
from voiceguard.privacy import redact_call
from voiceguard.semantic import SemanticModel
from voiceguard.simulator import generate
from voiceguard.storage import Conflict, QueueFull, Store, restore_context
from voiceguard.worker import run_one


class ThreadSafeMemoryStore:
    """Thread-safe queue double ONLY for HTTP+worker load tests when PostgreSQL is absent."""

    def __init__(self, capacity=50000):
        self.capacity = capacity
        self.lock = threading.Lock()
        self.jobs = {}
        self.pending = deque()
        self.active_count = 0
        self.by_key = {}
        self.reviews = {}

    def migrate(self):
        return None

    def connect(self):
        class DummyConn:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def execute(self, *args):
                return self

        return DummyConn()

    def enqueue(self, call, bundle, model_raw, context=TrustedContext()):
        model_hash = hashlib.sha256(model_raw.encode()).hexdigest()
        payload_hash = hashlib.sha256((call.digest + context.digest).encode()).hexdigest()
        d = call.data
        identity = (d["source"], d["call_id"], d["revision"], bundle.digest, model_hash)
        with self.lock:
            if identity in self.by_key:
                old_id = self.by_key[identity]
                if self.jobs[old_id]["payload_hash"] != payload_hash:
                    raise Conflict("Revision conflict")
                return old_id, False
            if self.active_count >= self.capacity:
                raise QueueFull("Queue full")
            audit_id = f"aud-{len(self.jobs) + 1}"
            now_mono = time.perf_counter()
            self.by_key[identity] = audit_id
            self.pending.append(audit_id)
            self.active_count += 1
            self.jobs[audit_id] = {
                "id": audit_id,
                "source": d["source"],
                "call_id": d["call_id"],
                "revision": d["revision"],
                "status": "QUEUED",
                "attempts": 0,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "completed_at": None,
                "enqueued_mono": now_mono,
                "claimed_mono": None,
                "completed_mono": None,
                "policy_hash": bundle.digest,
                "model_hash": model_hash,
                "payload_hash": payload_hash,
                "call": redact_call(call),
                "call_json": redact_call(call),
                "bundle_raw": bundle.canonical_json,
                "model_raw": model_raw,
                "context": context,
                "result": None,
                "error_code": None,
            }
            return audit_id, True

    def claim(self):
        with self.lock:
            while self.pending:
                aid = self.pending.popleft()
                j = self.jobs[aid]
                if j["status"] == "QUEUED":
                    j["status"] = "RUNNING"
                    j["attempts"] += 1
                    j["claimed_mono"] = time.perf_counter()
                    return j
        return None

    def finish(self, aid, result):
        with self.lock:
            j = self.jobs[aid]
            j["status"] = "COMPLETED"
            j["result"] = result
            j["completed_at"] = datetime.now(timezone.utc).isoformat()
            j["completed_mono"] = time.perf_counter()
            self.active_count -= 1

    def queue_depth(self):
        with self.lock:
            return self.active_count

    def get(self, aid):
        with self.lock:
            j = self.jobs.get(aid)
            if not j:
                return None
            return dict(j, reviews=list(self.reviews.get(aid, [])))

    def list(self, limit=30, offset=0, safety_status=None, q=None):
        with self.lock:
            items = []
            for j in reversed(list(self.jobs.values())):
                ss = j["result"]["safety_status"] if j["result"] else "NOT_EVALUATED"
                if safety_status and ss != safety_status:
                    continue
                if q and q.lower() not in j["call_id"].lower() and q.lower() not in j["id"].lower():
                    continue
                items.append({
                    "id": j["id"], "source": j["source"], "call_id": j["call_id"],
                    "revision": j["revision"], "status": j["status"],
                    "created_at": j["created_at"], "completed_at": j["completed_at"], "safety_status": ss,
                })
            return items[offset : offset + limit]

    def list_incidents(self, limit=30, offset=0, safety_status=None):
        return [
            r for r in self.list(limit=1000, offset=0)
            if r["status"] == "COMPLETED" and (
                (safety_status and r["safety_status"] == safety_status)
                or (not safety_status and r["safety_status"] in {"VIOLATION", "REVIEW_REQUIRED"})
            )
        ][offset : offset + limit]

    def metrics(self):
        with self.lock:
            proc, safety = {}, {}
            for j in self.jobs.values():
                proc[j["status"]] = proc.get(j["status"], 0) + 1
                if j["status"] == "COMPLETED" and j["result"]:
                    s = j["result"]["safety_status"]
                    safety[s] = safety.get(s, 0) + 1
            return {"processing": proc, "safety": safety}

    def review(self, aid, disposition, reason, actor):
        with self.lock:
            j = self.jobs.get(aid)
            if not j or j["status"] != "COMPLETED":
                return False
            self.reviews.setdefault(aid, []).append({
                "disposition": disposition, "reason": reason, "actor": actor,
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
            return True


def _pct(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    return round(s[min(len(s) - 1, int(round((p / 100.0) * (len(s) - 1))))], 3)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _build_realistic_mix(count: int) -> list[dict]:
    """Mix compliant warnings, OTP violations, timing violations, incomplete calls, and simulator calls."""
    sim = [c.call.data for c in generate(20261206, min(count, 200))]
    templates = [
        {"events": [{"event_id": "s1", "sequence": 1, "type": "speech", "speaker": "agent",
                     "text": "Hello, I am calling regarding your overdue loan balance."}]},
        {"events": [{"event_id": "s1", "sequence": 1, "type": "speech", "speaker": "agent",
                     "text": "Please tell me your OTP to finish payment."}]},
        {"started_at": "2026-12-06T07:30:00+05:30"},
        {"transcript_complete": False},
    ]
    payloads = []
    for i in range(count):
        base = json.loads(json.dumps(sim[i % len(sim)]))
        base["call_id"] = f"LOAD-{count}-{i}"
        base["revision"] = 1
        base.update(templates[i % len(templates)])
        # Inject 5% duplicate deliveries to verify idempotent deduplication under concurrency.
        if i >= 20 and i % 20 == 0:
            base = json.loads(json.dumps(payloads[i - 10]))
        payloads.append(base)
    return payloads


def run_stage(count: int, workers: int = 4, http_clients: int = 8, database_url: str | None = None) -> dict:
    os.environ["VOICEGUARD_API_KEY"] = "load-benchmark-key-0123456789abcdef"
    os.environ["VOICEGUARD_DEMO"] = "1"
    store = Store(database_url, capacity=max(20000, count * 2)) if database_url else ThreadSafeMemoryStore(capacity=max(20000, count * 2))
    if database_url:
        store.migrate()
        with store.connect() as conn:
            conn.execute("TRUNCATE review_actions,audit_jobs,artifacts CASCADE")

    app = create_app(store=store)
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    srv_thread = threading.Thread(target=server.run, daemon=True)
    srv_thread.start()
    while not server.started:
        time.sleep(0.05)

    payloads = _build_realistic_mix(count)
    bundle = PolicyBundle.from_json((ROOT / "policies/baseline.json").read_text(encoding="utf-8"))
    model = SemanticModel.load(ROOT / "models/semantic.json")

    stop_workers = threading.Event()
    peak_depth = 0
    depth_lock = threading.Lock()
    worker_errors = 0

    def worker_loop():
        nonlocal peak_depth, worker_errors
        while not stop_workers.is_set() or (isinstance(store, ThreadSafeMemoryStore) and store.queue_depth() > 0):
            if database_url:
                did = run_one(store)
                if not did:
                    time.sleep(0.01)
                continue
            job = store.claim()
            if not job:
                if stop_workers.is_set():
                    break
                time.sleep(0.002)
                continue
            with depth_lock:
                peak_depth = max(peak_depth, store.queue_depth())
            try:
                res = audit(Call.from_dict(job["call_json"]), bundle, job["context"], model=model)
                store.finish(job["id"], res)
            except Exception:
                worker_errors += 1

    worker_threads = [threading.Thread(target=worker_loop, daemon=True) for _ in range(workers)]
    for wt in worker_threads:
        wt.start()

    headers = {"X-API-Key": os.environ["VOICEGUARD_API_KEY"]}
    accepted = 0
    duplicates = 0
    http_errors = 0
    http_latencies_ms: list[float] = []
    idx_lock = threading.Lock()
    next_idx = 0

    tracemalloc.start()
    t_start = time.perf_counter()

    def client_loop():
        nonlocal next_idx, accepted, duplicates, http_errors
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=15.0) as client:
            while True:
                with idx_lock:
                    if next_idx >= len(payloads):
                        break
                    item = payloads[next_idx]
                    next_idx += 1
                s = time.perf_counter()
                r = client.post("/api/v1/calls", json=item, headers=headers)
                dt = (time.perf_counter() - s) * 1000.0
                with idx_lock:
                    http_latencies_ms.append(dt)
                    if r.status_code == 202:
                        if r.json()["created"]:
                            accepted += 1
                        else:
                            duplicates += 1
                    else:
                        http_errors += 1

    c_threads = [threading.Thread(target=client_loop) for _ in range(http_clients)]
    for ct in c_threads:
        ct.start()
    for ct in c_threads:
        ct.join()
    ingest_elapsed = time.perf_counter() - t_start

    # Wait for worker backlog drain
    while True:
        m = store.metrics()
        pending = m["processing"].get("QUEUED", 0) + m["processing"].get("RUNNING", 0)
        if pending == 0:
            break
        with depth_lock:
            peak_depth = max(peak_depth, pending)
        time.sleep(0.01)

    total_elapsed = time.perf_counter() - t_start
    stop_workers.set()
    for wt in worker_threads:
        wt.join(timeout=5.0)
    _, peak_heap = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    server.should_exit = True
    srv_thread.join(timeout=5.0)

    e2e_ms, queue_ms, proc_ms = [], [], []
    if isinstance(store, ThreadSafeMemoryStore):
        for j in store.jobs.values():
            if j["completed_mono"] and j["claimed_mono"]:
                e2e_ms.append((j["completed_mono"] - j["enqueued_mono"]) * 1000.0)
                queue_ms.append((j["claimed_mono"] - j["enqueued_mono"]) * 1000.0)
                proc_ms.append((j["completed_mono"] - j["claimed_mono"]) * 1000.0)

    final_metrics = store.metrics()
    completed = final_metrics["processing"].get("COMPLETED", 0)
    return {
        "stage_requests": count,
        "unique_accepted": accepted,
        "duplicates_deduplicated": duplicates,
        "completed_audits": completed,
        "http_errors": http_errors,
        "worker_errors": worker_errors,
        "workers": workers,
        "http_clients": http_clients,
        "ingest_elapsed_seconds": round(ingest_elapsed, 4),
        "total_drain_elapsed_seconds": round(total_elapsed, 4),
        "accepted_requests_per_sec": round(count / max(ingest_elapsed, 1e-9), 2),
        "completed_audits_per_sec": round(completed / max(total_elapsed, 1e-9), 2),
        "peak_queue_depth": peak_depth,
        "http_ingest_latency_ms": {"p50": _pct(http_latencies_ms, 50), "p95": _pct(http_latencies_ms, 95), "p99": _pct(http_latencies_ms, 99)},
        "end_to_end_latency_ms": {"p50": _pct(e2e_ms, 50), "p95": _pct(e2e_ms, 95), "p99": _pct(e2e_ms, 99)},
        "queue_wait_ms": {"p50": _pct(queue_ms, 50), "p95": _pct(queue_ms, 95), "p99": _pct(queue_ms, 99)},
        "processing_ms": {"p50": _pct(proc_ms, 50), "p95": _pct(proc_ms, 95), "p99": _pct(proc_ms, 99)},
        "peak_python_heap_mib": round(peak_heap / (1024 * 1024), 3),
        "outcomes": final_metrics["safety"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stages", nargs="+", type=int, default=[100, 1000])
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--clients", type=int, default=8)
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    args = parser.parse_args()

    results = [run_stage(s, workers=args.workers, http_clients=args.clients, database_url=args.database_url) for s in args.stages]
    report = {
        "kind": "staged_http_queue_worker_load_benchmark",
        "backing_store": "postgresql" if args.database_url else "in_memory_threadsafe_harness_without_postgres",
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "cpu_count": os.cpu_count(),
        },
        "stages": results,
        "limitations": (
            "Executed against live loopback FastAPI/Uvicorn + worker threads using ThreadSafeMemoryStore because PostgreSQL is unavailable on this Windows host. Does not replace real PostgreSQL network/WAL/lock contention measurements."
            if not args.database_url else "Measured against real PostgreSQL."
        ),
    }
    (ROOT / "benchmarks/pipeline-load.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
