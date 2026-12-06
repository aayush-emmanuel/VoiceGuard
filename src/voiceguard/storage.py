"""PostgreSQL transactional queue. Every method uses its own short transaction."""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import uuid
import psycopg
from psycopg.rows import dict_row
from .contracts import Call, TrustedContext, canonical
from .privacy import redact_call
from .references import BalanceFact, Preference, Contact


class Conflict(ValueError):
    pass


class QueueFull(ValueError):
    pass


def restore_context(raw):
    data = json.loads(raw)
    data["verified_event_ids"] = tuple(data["verified_event_ids"])
    for field, cls in [("balance_facts", BalanceFact), ("preferences", Preference), ("contacts", Contact)]:
        data[field] = tuple(cls(**item) for item in data[field])
    return TrustedContext(**data)


class Store:
    def __init__(self, dsn, capacity=10000, max_attempts=3):
        if not 1 <= capacity <= 1000000 or not 1 <= max_attempts <= 10:
            raise ValueError("Invalid queue limits")
        self.dsn = dsn
        self.capacity = capacity
        self.max_attempts = max_attempts

    def connect(self):
        return psycopg.connect(self.dsn, connect_timeout=5, row_factory=dict_row)

    def migrate(self):
        sql = (Path(__file__).resolve().parents[2] / "migrations/001_initial.sql").read_text(encoding="utf-8")
        with self.connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(729441)")
            conn.execute(sql)

    def enqueue(self, call, bundle, model_raw, context=TrustedContext()):
        model_hash = hashlib.sha256(model_raw.encode()).hexdigest()
        payload_hash = hashlib.sha256((call.digest + context.digest).encode()).hexdigest()
        data = call.data
        identity = (data["source"], data["call_id"], data["revision"], bundle.digest, model_hash)
        with self.connect() as conn:
            # Fast-path lookup without locking so duplicate replays do not serialize globally.
            old = conn.execute(
                "SELECT id,payload_hash FROM audit_jobs WHERE source=%s AND call_id=%s AND revision=%s AND policy_hash=%s AND model_hash=%s",
                identity,
            ).fetchone()
            if old:
                if old["payload_hash"] != payload_hash:
                    raise Conflict("Revision payload conflict")
                return old["id"], False
            # Serialize capacity check + insert per logical capacity gate, handling concurrent duplicates via ON CONFLICT.
            conn.execute("SELECT pg_advisory_xact_lock(729442)")
            old = conn.execute(
                "SELECT id,payload_hash FROM audit_jobs WHERE source=%s AND call_id=%s AND revision=%s AND policy_hash=%s AND model_hash=%s",
                identity,
            ).fetchone()
            if old:
                if old["payload_hash"] != payload_hash:
                    raise Conflict("Revision payload conflict")
                return old["id"], False
            count = conn.execute("SELECT count(*) AS n FROM audit_jobs WHERE status IN ('QUEUED','RUNNING')").fetchone()["n"]
            if count >= self.capacity:
                raise QueueFull("Queue capacity reached")
            for digest, kind, content in [(bundle.digest, "policy", bundle.canonical_json), (model_hash, "model", model_raw)]:
                conn.execute(
                    "INSERT INTO artifacts(hash,kind,content) VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",
                    (digest, kind, content),
                )
            audit_id = str(uuid.uuid4())
            inserted = conn.execute(
                """INSERT INTO audit_jobs(id,source,call_id,revision,policy_hash,model_hash,payload_hash,call_json,context_json,status)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,'QUEUED')
                   ON CONFLICT (source,call_id,revision,policy_hash,model_hash) DO NOTHING
                   RETURNING id""",
                (audit_id, *identity, payload_hash, canonical(redact_call(call)), canonical(asdict(context))),
            ).fetchone()
            if not inserted:
                old = conn.execute(
                    "SELECT id,payload_hash FROM audit_jobs WHERE source=%s AND call_id=%s AND revision=%s AND policy_hash=%s AND model_hash=%s",
                    identity,
                ).fetchone()
                if old["payload_hash"] != payload_hash:
                    raise Conflict("Revision payload conflict")
                return old["id"], False
        return audit_id, True

    def claim(self, lease_seconds=30):
        if not 1 <= lease_seconds <= 300:
            raise ValueError("Invalid lease")
        token = str(uuid.uuid4())
        with self.connect() as conn:
            conn.execute(
                """UPDATE audit_jobs SET status='FAILED',error_code='ATTEMPTS_EXHAUSTED'
                   WHERE status IN ('RUNNING','QUEUED') AND attempts>=%s
                   AND (lease_until IS NULL OR lease_until<clock_timestamp())""",
                (self.max_attempts,),
            )
            row = conn.execute(
                """WITH candidate AS (
                       SELECT id FROM audit_jobs WHERE attempts<%s AND
                       ((status='QUEUED' AND available_at<=clock_timestamp()) OR
                        (status='RUNNING' AND lease_until<clock_timestamp()))
                       ORDER BY created_at,id FOR UPDATE SKIP LOCKED LIMIT 1
                   )
                   UPDATE audit_jobs j SET status='RUNNING', attempts=attempts+1, lease_token=%s,
                   lease_until=clock_timestamp()+(%s * interval '1 second') FROM candidate c
                   WHERE j.id=c.id RETURNING j.*""",
                (self.max_attempts, token, lease_seconds),
            ).fetchone()
            if row:
                row["bundle"] = conn.execute("SELECT content FROM artifacts WHERE hash=%s", (row["policy_hash"],)).fetchone()["content"]
                row["model"] = conn.execute("SELECT content FROM artifacts WHERE hash=%s", (row["model_hash"],)).fetchone()["content"]
        return row

    def finish(self, audit_id, token, result):
        with self.connect() as conn:
            row = conn.execute(
                """UPDATE audit_jobs SET status='COMPLETED',result_json=%s,completed_at=clock_timestamp(),error_code=NULL
                   WHERE id=%s AND lease_token=%s AND status='RUNNING' AND lease_until>clock_timestamp() RETURNING id""",
                (canonical(result), audit_id, token),
            ).fetchone()
        return row is not None

    def fail(self, audit_id, token):
        with self.connect() as conn:
            conn.execute(
                """UPDATE audit_jobs SET status=CASE WHEN attempts>=%s THEN 'FAILED' ELSE 'QUEUED' END,
                   available_at=clock_timestamp()+(attempts * interval '1 second'),error_code='AUDIT_FAILED',lease_until=NULL
                   WHERE id=%s AND lease_token=%s AND status='RUNNING' AND lease_until>clock_timestamp()""",
                (self.max_attempts, audit_id, token),
            )

    def get(self, audit_id):
        with self.connect() as conn:
            row = conn.execute(
                """SELECT id,source,call_id,revision,status,attempts,created_at,completed_at,
                          result_json,call_json,error_code,policy_hash,model_hash,payload_hash
                   FROM audit_jobs WHERE id=%s""",
                (audit_id,),
            ).fetchone()
            if row:
                row["reviews"] = conn.execute(
                    "SELECT disposition,reason,actor,created_at FROM review_actions WHERE audit_id=%s ORDER BY created_at,id",
                    (audit_id,),
                ).fetchall()
        if row:
            row["result"] = json.loads(row.pop("result_json")) if row["result_json"] else None
            row.pop("result_json", None)
            row["call"] = json.loads(row.pop("call_json"))
        return row

    def list(self, limit=30, offset=0, safety_status=None, q=None):
        clauses = []
        params = []
        if safety_status:
            if safety_status == "NOT_EVALUATED":
                clauses.append("result_json IS NULL")
            else:
                clauses.append("result_json::jsonb->>'safety_status' = %s")
                params.append(safety_status)
        if q:
            clauses.append("(call_id ILIKE %s OR id ILIKE %s)")
            like = f"%{q}%"
            params.extend([like, like])
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = f"""SELECT id,source,call_id,revision,status,created_at,completed_at,result_json
                  FROM audit_jobs {where} ORDER BY created_at DESC,id LIMIT %s OFFSET %s"""
        params.extend([limit, offset])
        with self.connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        for row in rows:
            result = json.loads(row.pop("result_json") or "null")
            row["safety_status"] = result["safety_status"] if result else "NOT_EVALUATED"
        return rows

    def list_incidents(self, limit=30, offset=0, safety_status=None):
        with self.connect() as conn:
            if safety_status in {"VIOLATION", "REVIEW_REQUIRED"}:
                rows = conn.execute(
                    """SELECT id,source,call_id,revision,status,created_at,completed_at,result_json
                       FROM audit_jobs
                       WHERE status='COMPLETED' AND result_json::jsonb->>'safety_status'=%s
                       ORDER BY created_at DESC,id LIMIT %s OFFSET %s""",
                    (safety_status, limit, offset),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT id,source,call_id,revision,status,created_at,completed_at,result_json
                       FROM audit_jobs
                       WHERE status='COMPLETED' AND result_json::jsonb->>'safety_status' IN ('VIOLATION','REVIEW_REQUIRED')
                       ORDER BY created_at DESC,id LIMIT %s OFFSET %s""",
                    (limit, offset),
                ).fetchall()
        for row in rows:
            result = json.loads(row.pop("result_json") or "null")
            row["safety_status"] = result["safety_status"] if result else "NOT_EVALUATED"
            row["coverage"] = result.get("coverage") if result else None
        return rows

    def metrics(self):
        with self.connect() as conn:
            processing = conn.execute("SELECT status,count(*) AS count FROM audit_jobs GROUP BY status").fetchall()
            safety = conn.execute(
                "SELECT result_json::jsonb->>'safety_status' AS status,count(*) AS count FROM audit_jobs WHERE status='COMPLETED' GROUP BY 1"
            ).fetchall()
        return dict(
            processing={r["status"]: r["count"] for r in processing},
            safety={r["status"]: r["count"] for r in safety},
        )

    def review(self, audit_id, disposition, reason, actor):
        with self.connect() as conn:
            row = conn.execute("SELECT id FROM audit_jobs WHERE id=%s AND status='COMPLETED'", (audit_id,)).fetchone()
            if not row:
                return False
            conn.execute(
                "INSERT INTO review_actions(id,audit_id,disposition,reason,actor) VALUES(%s,%s,%s,%s,%s)",
                (str(uuid.uuid4()), audit_id, disposition, reason, actor),
            )
        return True
