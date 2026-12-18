from collections import defaultdict, deque
from datetime import datetime, timezone

from fastapi import FastAPI
from pydantic import AwareDatetime, BaseModel, Field, IPvAnyAddress

app = FastAPI(title="Mini-SIEM")
events = defaultdict(lambda: deque(maxlen=1000))  # ip -> derniers événements


class Event(BaseModel):
    ip: IPvAnyAddress
    user: str = Field(min_length=1, max_length=64)
    success: bool
    timestamp: AwareDatetime | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/events", status_code=201)
def add_event(e: Event):
    events[str(e.ip)].append({
        "user": e.user,
        "success": e.success,
        "timestamp": e.timestamp or datetime.now(timezone.utc),
    })
    return {"recorded": True, "alert": False}