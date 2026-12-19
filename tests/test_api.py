from datetime import datetime, timedelta, timezone
import json
import logging
import pytest
from fastapi.testclient import TestClient

from app.main import THRESHOLD, WINDOW, app, events

client = TestClient(app)
IP = "203.0.113.7"


@pytest.fixture(autouse=True)
def clean_state():
    """Repart d'un état vide avant chaque test."""
    events.clear()


def post(ip=IP, user="admin", success=False, ts=None):
    body = {"ip": ip, "user": user, "success": success}
    if ts:
        body["timestamp"] = ts.isoformat()
    return client.post("/events", json=body)


def alerts():
    return client.get("/alerts").json()


# --- /health ---

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


# --- POST /events ---

def test_post_event_valid():
    r = post()
    assert r.status_code == 201
    assert r.json() == {"recorded": True, "alert": False}


@pytest.mark.parametrize("body", [
    {"ip": "pas-une-ip", "user": "admin", "success": False},
    {"ip": IP, "user": "", "success": False},
    {"ip": IP, "user": "x" * 65, "success": False},
    {"ip": IP},
    {"ip": IP, "user": "admin", "success": False, "timestamp": "2026-12-18T12:00:00"},
])
def test_post_event_invalid(body):
    assert client.post("/events", json=body).status_code == 422


# --- Détection de brute force ---

def test_no_alert_below_threshold():
    for _ in range(THRESHOLD - 1):
        assert post().json()["alert"] is False
    assert alerts() == []


def test_alert_at_threshold():
    for _ in range(THRESHOLD - 1):
        post()
    assert post().json()["alert"] is True
    result = alerts()
    assert len(result) == 1
    assert result[0]["ip"] == IP
    assert result[0]["failures"] == THRESHOLD
    assert result[0]["window_seconds"] == WINDOW


def test_no_duplicate_alert():
    for _ in range(THRESHOLD + 2):
        post()
    result = alerts()
    assert len(result) == 1
    assert result[0]["failures"] == THRESHOLD + 2


def test_successes_are_not_counted():
    for _ in range(THRESHOLD + 2):
        post(success=True)
    assert alerts() == []


def test_old_failures_are_ignored():
    old = datetime.now(timezone.utc) - timedelta(seconds=WINDOW + 60)
    for _ in range(THRESHOLD - 1):
        post()
    post(ts=old)  # un échec hors fenêtre ne doit pas compter
    assert alerts() == []


def test_ips_are_counted_separately():
    for _ in range(THRESHOLD - 1):
        post(ip="203.0.113.7")
        post(ip="198.51.100.9")
    assert alerts() == []


# --- GET /ips/{ip} ---

def test_ip_history():
    post()
    post(success=True)
    r = client.get(f"/ips/{IP}")
    assert r.status_code == 200
    data = r.json()
    assert data["ip"] == IP
    assert len(data["events"]) == 2
    assert data["failures_in_window"] == 1
    assert data["alert"] is False


def test_ip_unknown_returns_404():
    assert client.get("/ips/198.51.100.9").status_code == 404


def test_ip_invalid_returns_422():
    assert client.get("/ips/abc").status_code == 422


# --- GET /stats ---

def test_stats_empty():
    data = client.get("/stats").json()
    assert data["total"] == 0
    assert data["top_ips"] == []


def test_stats():
    post()
    post()
    post(success=True)
    post(ip="198.51.100.9")
    data = client.get("/stats").json()
    assert data["total"] == 4
    assert data["success"] == 1
    assert data["failed"] == 3
    assert data["active_alerts"] == len(alerts())
    assert data["top_ips"][0] == {"ip": IP, "failures": 2}
# --- GET /metrics ---

def test_metrics_endpoint():
    post()
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "http_requests_total" in r.text
    assert "siem_events_total" in r.text
    assert "siem_active_alerts" in r.text
# --- Logs structurés ---

def test_request_is_logged_as_json(caplog):
    with caplog.at_level(logging.INFO, logger="siem"):
        client.get("/stats")
    entry = json.loads(caplog.records[-1].getMessage())
    assert entry["method"] == "GET"
    assert entry["path"] == "/stats"
    assert entry["status"] == 200
    assert entry["level"] == "INFO"
    assert "trace_id" in entry


def test_client_error_is_logged_as_warning(caplog):
    with caplog.at_level(logging.INFO, logger="siem"):
        client.get("/ips/abc")
    entry = json.loads(caplog.records[-1].getMessage())
    assert entry["status"] == 422
    assert entry["level"] == "WARNING"
def test_security_headers():
    r = client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["cross-origin-resource-policy"] == "same-origin"
    assert r.headers["cache-control"] == "no-store"
