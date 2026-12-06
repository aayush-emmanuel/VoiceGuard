"""Authenticated API; only the synthetic simulator can supply demo trusted context."""
from contextlib import asynccontextmanager
import hmac
import json
import os
from pathlib import Path
from typing import Literal
import uuid
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from .contracts import Call, ContractError, MAX_BYTES, PolicyBundle
from .demo_scenarios import DEMO_SCENARIOS_BY_ID, get_demo_scenarios
from .privacy import redact_text
from .semantic import SemanticModel
from .simulator import generate
from .storage import Conflict, QueueFull, Store
from .vapi import UnsupportedWebhookEvent, WebhookAuthError, parse_vapi_webhook, verify_vapi_secret

ROOT = Path(__file__).resolve().parents[2]
MAX_BATCH_CALLS = 100


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    disposition: Literal["confirmed", "disputed", "closed"]
    reason: str = Field(min_length=5, max_length=2000)


class SimulationInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    seed: int = Field(default=20261206, ge=0, le=2147483647)
    scenario: int = Field(default=0, ge=0, le=7)


def _sample_catalog() -> dict[str, Path]:
    files = {}
    for folder in ("samples", "scenarios"):
        for path in sorted((ROOT / "datasets" / folder).glob("*.json")):
            if "vapi" not in path.name:
                files[path.name] = path
    return files


def create_app(store=None):
    key = os.environ.get("VOICEGUARD_API_KEY", "")
    demo = os.environ.get("VOICEGUARD_DEMO") == "1"
    vapi_secret = os.environ.get("VOICEGUARD_VAPI_SECRET", "")
    if len(key) < 32 or (key.startswith("local-demo-") and not demo):
        raise RuntimeError("Configure an API key of at least 32 characters; demo key requires demo mode")
    if store is None:
        store = Store(os.environ["DATABASE_URL"])
    bundle = PolicyBundle.from_json((ROOT / "policies/baseline.json").read_text(encoding="utf-8"))
    model_raw = (ROOT / "models/semantic.json").read_text(encoding="utf-8")
    SemanticModel.from_json(model_raw)

    @asynccontextmanager
    async def lifespan(app):
        store.migrate()
        yield

    app = FastAPI(
        title="VoiceGuard AI",
        version=bundle.data["version"],
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
    )
    app.state.store = store

    def authorize(x_api_key: str = Header(default="")):
        if not hmac.compare_digest(x_api_key.encode(), key.encode()):
            raise HTTPException(401, "Invalid API key")
        return "configured-reviewer"

    @app.middleware("http")
    async def bounds(request, call_next):
        correlation = str(uuid.uuid4())
        if request.method in {"POST", "PATCH", "PUT"}:
            try:
                total = 0
                chunks = []
                async for chunk in request.stream():
                    total += len(chunk)
                    if total > MAX_BYTES:
                        return JSONResponse({"detail": "Payload too large"}, 413)
                    chunks.append(chunk)
                request._body = b"".join(chunks)
            except Exception:
                return JSONResponse({"detail": "Invalid request body"}, 400)
        try:
            response = await call_next(request)
        except Exception:
            response = JSONResponse({"detail": "Service unavailable", "request_id": correlation}, 503)
        response.headers["X-Request-ID"] = correlation
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Conflict)
    async def conflict(_, exc):
        return JSONResponse({"detail": "Conflicting call revision"}, 409)

    @app.exception_handler(QueueFull)
    async def full(_, exc):
        return JSONResponse({"detail": "Queue full; retry later"}, 429, headers={"Retry-After": "5"})

    @app.exception_handler(RequestValidationError)
    async def invalid(_, exc):
        return JSONResponse({"detail": "Invalid request fields"}, 422)

    @app.get("/health/live")
    def live():
        return {"status": "alive"}

    @app.get("/health/ready")
    def ready():
        with store.connect() as conn:
            conn.execute("SELECT 1")
        return {"status": "ready"}

    @app.post("/api/v1/calls", status_code=202, dependencies=[Depends(authorize)])
    async def enqueue(request: Request):
        try:
            call = Call.from_json((await request.body()).decode("utf-8"))
        except (ValueError, UnicodeError):
            raise HTTPException(422, "Invalid canonical call")
        # External request cannot supply trusted context. Public Call rejects extra fields.
        audit_id, created = await run_in_threadpool(store.enqueue, call, bundle, model_raw)
        return {"audit_id": audit_id, "created": created, "status_url": f"/api/v1/audits/{audit_id}"}

    @app.post("/api/v1/calls/batch", status_code=202, dependencies=[Depends(authorize)])
    async def enqueue_batch(request: Request):
        try:
            payload = json.loads((await request.body()).decode("utf-8"))
        except (ValueError, UnicodeError):
            raise HTTPException(422, "Invalid batch JSON")
        if type(payload) is not dict or set(payload) != {"calls"} or type(payload["calls"]) is not list:
            raise HTTPException(422, "Batch body must be {\"calls\": [...]}")
        items = payload["calls"]
        if not 1 <= len(items) <= MAX_BATCH_CALLS:
            raise HTTPException(422, f"Batch size must be 1..{MAX_BATCH_CALLS}")
        results = []
        accepted = 0
        rejected = 0
        for idx, raw_call in enumerate(items):
            try:
                if type(raw_call) is not dict:
                    raise ContractError("Call item must be object")
                call = Call.from_dict(raw_call)
                audit_id, created = await run_in_threadpool(store.enqueue, call, bundle, model_raw)
                accepted += 1
                results.append({
                    "index": idx,
                    "call_id": call.data["call_id"],
                    "status": "accepted",
                    "audit_id": audit_id,
                    "created": created,
                })
            except Conflict:
                rejected += 1
                results.append({"index": idx, "status": "conflict", "detail": "Conflicting call revision"})
            except QueueFull:
                rejected += 1
                results.append({"index": idx, "status": "queue_full", "detail": "Queue full"})
            except (ContractError, ValueError):
                rejected += 1
                results.append({"index": idx, "status": "invalid", "detail": "Invalid canonical call"})
        return {"accepted": accepted, "rejected": rejected, "results": results}

    @app.get("/api/v1/calls", dependencies=[Depends(authorize)])
    def calls(
        limit: int = Query(30, ge=1, le=100),
        offset: int = Query(0, ge=0, le=1000000),
        safety_status: Literal["PASS", "VIOLATION", "REVIEW_REQUIRED", "NOT_EVALUATED"] | None = Query(default=None),
        q: str | None = Query(default=None, max_length=128),
    ):
        return {"items": store.list(limit, offset, safety_status=safety_status, q=q)}

    @app.get("/api/v1/calls/{audit_id}", dependencies=[Depends(authorize)])
    def call_detail(audit_id: str):
        row = store.get(audit_id)
        if not row:
            raise HTTPException(404, "Call audit not found")
        return {
            "audit_id": row["id"],
            "status": row["status"],
            "policy_hash": row["policy_hash"],
            "model_hash": row["model_hash"],
            "call": row["call"],
        }

    @app.get("/api/v1/audits/{audit_id}", dependencies=[Depends(authorize)])
    def detail(audit_id: str):
        row = store.get(audit_id)
        if not row:
            raise HTTPException(404, "Audit not found")
        return row

    @app.get("/api/v1/incidents", dependencies=[Depends(authorize)])
    def incidents(
        limit: int = Query(30, ge=1, le=100),
        offset: int = Query(0, ge=0, le=1000000),
        safety_status: Literal["VIOLATION", "REVIEW_REQUIRED"] | None = Query(default=None),
    ):
        return {"items": store.list_incidents(limit, offset, safety_status=safety_status)}

    @app.get("/api/v1/metrics", dependencies=[Depends(authorize)])
    def metrics():
        return store.metrics()

    @app.get("/api/v1/policies", dependencies=[Depends(authorize)])
    def policies():
        return {"hash": bundle.digest, **bundle.data}

    @app.get("/api/v1/samples", dependencies=[Depends(authorize)])
    def samples():
        return {"samples": sorted(_sample_catalog().keys())}

    @app.get("/api/v1/samples/{name}", dependencies=[Depends(authorize)])
    def sample_item(name: str):
        catalog = _sample_catalog()
        if name not in catalog:
            raise HTTPException(404, "Sample not found")
        return json.loads(catalog[name].read_text(encoding="utf-8"))

    @app.post("/api/v1/simulations", status_code=202, dependencies=[Depends(authorize)])
    def simulation(body: SimulationInput):
        if not demo:
            raise HTTPException(403, "Synthetic simulator disabled")
        case = list(generate(body.seed, 8))[body.scenario]
        audit_id, created = store.enqueue(case.call, bundle, model_raw, case.context)
        return {"audit_id": audit_id, "created": created, "synthetic": True}

    @app.get("/api/v1/demo/scenarios", dependencies=[Depends(authorize)])
    def demo_scenarios():
        if not demo:
            raise HTTPException(403, "Demo scenarios disabled")
        return {
            "scenarios": [
                {
                    "scenario_id": s.scenario_id,
                    "title": s.title,
                    "category": s.category,
                    "expected_outcome": s.expected_outcome,
                    "summary": s.summary,
                    "call_id": s.call.data["call_id"],
                }
                for s in get_demo_scenarios()
            ]
        }

    @app.post("/api/v1/demo/scenarios/{scenario_id}", status_code=202, dependencies=[Depends(authorize)])
    def run_demo_scenario(scenario_id: str):
        if not demo:
            raise HTTPException(403, "Demo scenarios disabled")
        scenario = DEMO_SCENARIOS_BY_ID.get(scenario_id)
        if not scenario:
            raise HTTPException(404, "Demo scenario not found")
        audit_id, created = store.enqueue(scenario.call, bundle, model_raw, scenario.context)
        return {
            "audit_id": audit_id,
            "created": created,
            "synthetic": True,
            "demo_trusted_context": True,
            "scenario_id": scenario_id,
            "status_url": f"/api/v1/audits/{audit_id}",
        }

    @app.get("/api/v1/review-packet", dependencies=[Depends(authorize)])
    def review_packet():
        return json.loads((ROOT / "datasets/evaluation/human_review_packet.json").read_text(encoding="utf-8"))

    @app.patch("/api/v1/incidents/{audit_id}")
    def review(audit_id: str, body: ReviewInput, actor=Depends(authorize)):
        if not store.review(audit_id, body.disposition, redact_text(body.reason), actor):
            raise HTTPException(404, "Completed audit not found")
        return {"recorded": True, "original_audit_unchanged": True}

    @app.get("/api/v1/benchmarks", dependencies=[Depends(authorize)])
    def benchmarks():
        return {"reports": [json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "benchmarks").glob("*.json"))]}

    @app.post("/webhooks/vapi", status_code=202)
    async def vapi_webhook(request: Request, x_vapi_secret: str = Header(default="")):
        if not vapi_secret:
            raise HTTPException(503, "Vapi webhook adapter is not configured")
        try:
            verify_vapi_secret(x_vapi_secret, vapi_secret)
        except WebhookAuthError:
            raise HTTPException(401, "Invalid webhook credential")
        try:
            raw_body = (await request.body()).decode("utf-8")
            call, meta = parse_vapi_webhook(raw_body)
        except UnsupportedWebhookEvent as exc:
            return JSONResponse({"ignored": True, "reason": str(exc)}, 200)
        except (ContractError, ValueError, UnicodeError):
            raise HTTPException(422, "Invalid Vapi webhook payload")
        audit_id, created = await run_in_threadpool(store.enqueue, call, bundle, model_raw)
        return {
            "audit_id": audit_id,
            "created": created,
            "status_url": f"/api/v1/audits/{audit_id}",
            **meta,
        }

    @app.get("/")
    def index():
        return FileResponse(ROOT / "frontend/index.html")

    @app.get("/guide", include_in_schema=False)
    def guide():
        return FileResponse(ROOT / "frontend/docs.html")

    @app.get("/review", include_in_schema=False)
    def review_ui():
        return FileResponse(ROOT / "frontend/review.html")

    app.mount("/assets", StaticFiles(directory=ROOT / "frontend"), name="assets")
    return app
