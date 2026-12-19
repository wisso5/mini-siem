import os
import json
import logging
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, HTTPException, Request
from pydantic import AwareDatetime, BaseModel, Field, IPvAnyAddress

from prometheus_client import Counter, Gauge
from prometheus_fastapi_instrumentator import Instrumentator

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor


THRESHOLD = int(os.getenv("THRESHOLD", "5"))
WINDOW = int(os.getenv("WINDOW_SECONDS", "60"))
MAX_EVENTS = 1000  # borne la mémoire par IP ; au-delà, les plus anciens sont supprimés
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(), format="%(message)s")
logging.getLogger("uvicorn.access").disabled = True  # remplacé par nos logs JSON
log = logging.getLogger("siem")
provider = TracerProvider(resource=Resource.create({"service.name": "mini-siem"}))
provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
trace.set_tracer_provider(provider)
app = FastAPI(title="Mini-SIEM")
events = defaultdict(lambda: deque(maxlen=MAX_EVENTS))  # ip -> derniers événements
EVENTS = Counter("siem_events_total", "Événements reçus", ["success"])
Gauge("siem_active_alerts", "IP actuellement en alerte").set_function(lambda: len(alerts()))
Instrumentator(excluded_handlers=["/metrics"]).instrument(app).expose(app)


class Event(BaseModel):
    ip: IPvAnyAddress
    user: str = Field(min_length=1, max_length=64)
    success: bool
    timestamp: AwareDatetime | None = None


def failures(ip):
    """Dates des échecs de cette IP dans la fenêtre glissante."""
    limit = datetime.now(timezone.utc) - timedelta(seconds=WINDOW)
    return [e["timestamp"] for e in events[ip]
            if not e["success"] and e["timestamp"] >= limit]
@app.middleware("http")
async def log_requests(request: Request, call_next):
    if request.url.path in ("/metrics", "/health"):
        return await call_next(request)
    start, status = time.perf_counter(), 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        level = logging.ERROR if status >= 500 else logging.WARNING if status >= 400 else logging.INFO
        log.log(level, json.dumps({
            "time": datetime.now(timezone.utc).isoformat(),
            "level": logging.getLevelName(level),
            "method": request.method,
            "path": request.url.path,
            "status": status,
            "duration_ms": round((time.perf_counter() - start) * 1000, 1),
            "trace_id": format(trace.get_current_span().get_span_context().trace_id, "032x"),
        }))
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Cache-Control"] = "no-store"
    return response

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/events", status_code=201)
def add_event(e: Event):
    ip = str(e.ip)
    EVENTS.labels(success=str(e.success).lower()).inc()
    events[ip].append({
        "user": e.user,
        "success": e.success,
        "timestamp": e.timestamp or datetime.now(timezone.utc),
    })
    return {"recorded": True, "alert": len(failures(ip)) >= THRESHOLD}


@app.get("/alerts")
def alerts():
    result = []
    for ip in list(events):
        f = failures(ip)
        if len(f) >= THRESHOLD:
            result.append({"ip": ip, "failures": len(f), "window_seconds": WINDOW,
                           "first_seen": min(f), "last_seen": max(f)})
    return result
@app.get("/ips/{ip}")
def ip_history(ip: IPvAnyAddress):
    key = str(ip)
    if key not in events:
        raise HTTPException(status_code=404, detail="IP inconnue")
    f = failures(key)
    return {"ip": key, "events": list(events[key]),
            "failures_in_window": len(f), "alert": len(f) >= THRESHOLD}


@app.get("/stats")
def stats():
    total = sum(len(es) for es in list(events.values()))
    per_ip = {ip: sum(not e["success"] for e in es) for ip, es in list(events.items())}
    failed = sum(per_ip.values())
    top = sorted(per_ip.items(), key=lambda kv: -kv[1])[:5]
    return {"total": total, "success": total - failed, "failed": failed,
            "active_alerts": len(alerts()),
            "top_ips": [{"ip": ip, "failures": n} for ip, n in top]}
FastAPIInstrumentor.instrument_app(app, excluded_urls="metrics,health")