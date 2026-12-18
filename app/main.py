import os
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI
from pydantic import AwareDatetime, BaseModel, Field, IPvAnyAddress

THRESHOLD = int(os.getenv("THRESHOLD", "5"))
WINDOW = int(os.getenv("WINDOW_SECONDS", "60"))
MAX_EVENTS = 1000  # borne la mémoire par IP ; au-delà, les plus anciens sont supprimés
app = FastAPI(title="Mini-SIEM")
events = defaultdict(lambda: deque(maxlen=MAX_EVENTS))  # ip -> derniers événements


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


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/events", status_code=201)
def add_event(e: Event):
    ip = str(e.ip)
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