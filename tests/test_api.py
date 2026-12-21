"""End-to-end API tests for Omegia Dragon Core v1."""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OMEGIA_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OMEGIA_DB_PATH", str(tmp_path / "data" / "test.db"))
    monkeypatch.setenv("OMEGIA_SANDBOX_DIR", str(tmp_path / "sandbox"))
    monkeypatch.setenv("OMEGIA_MODEL_PROVIDER", "demo")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setenv("WHATSAPP_ACCESS_TOKEN", "")
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "")
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "test-wa-token")

    from app.database import init_db
    from app.main import app

    init_db()
    with TestClient(app) as tc:
        yield tc


def test_health_and_console_assets(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["model_name"] == "omegia-dragon"
    assert body["channels"]["web"]["configured"] is True

    page = client.get("/")
    assert page.status_code == 200
    assert "اومجيا دراجون" in page.text

    logo = client.get("/static/assets/omegia-logo.jpg")
    assert logo.status_code == 200


def test_roadmap(client: TestClient):
    res = client.get("/api/v1/roadmap")
    assert res.status_code == 200
    years = [x["year"] for x in res.json()["items"]]
    assert years == ["2027", "2028", "2029", "2030"]


def test_chat_website_builder_and_file_safety(client: TestClient):
    res = client.post(
        "/api/v1/chat",
        json={"message": "ابنيلي موقع لمطعم وكافيه", "session_id": "s1", "channel": "web"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["tool_used"] == "build_website"
    slug = data["data"]["project"]["slug"]

    f = client.get(f"/api/v1/projects/{slug}/files/index.html")
    assert f.status_code == 200
    assert "<!DOCTYPE html>" in f.json()["content"]

    # Directory traversal must be blocked
    bad = client.get(f"/api/v1/projects/{slug}/files/..%2F..%2Fetc%2Fpasswd")
    assert bad.status_code in {400, 404}


def test_chat_reminder_and_due_dispatch(client: TestClient):
    res = client.post(
        "/api/v1/chat",
        json={"message": "فكرني بعد 5 دقائق أكلم العميل", "session_id": "s2", "channel": "web"},
    )
    assert res.status_code == 200
    assert res.json()["tool_used"] == "create_reminder"

    # Add an overdue reminder manually and verify dispatcher marks it due
    past_due = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()
    created = client.post(
        "/api/v1/reminders",
        json={"title": "ميعاد قديم", "due_at": past_due},
    )
    assert created.status_code == 200
    rid = created.json()["reminder"]["id"]

    from app.tools.reminders import dispatch_due_reminders

    triggered = asyncio.run(dispatch_due_reminders())
    assert triggered >= 1

    all_rems = client.get("/api/v1/reminders").json()["reminders"]
    match = next(r for r in all_rems if r["id"] == rid)
    assert match["status"] == "due"

    done = client.post(f"/api/v1/reminders/{rid}/done")
    assert done.status_code == 200
    assert done.json()["reminder"]["status"] == "done"


def test_approval_gating_for_booking_and_message(client: TestClient):
    # Booking queued for approval
    r_book = client.post(
        "/api/v1/chat",
        json={"message": "جهز حجز طاولة لشخصين بكرة الساعة 8", "session_id": "s3"},
    )
    assert r_book.status_code == 200
    assert r_book.json()["tool_used"] == "booking_request"
    book_id = r_book.json()["data"]["approval"]["id"]

    # Outbound message queued for approval
    r_msg = client.post(
        "/api/v1/chat",
        json={"message": "ابعت رسالة لأحمد على تليجرام: الميعاد اتأكد", "session_id": "s3"},
    )
    assert r_msg.status_code == 200
    assert r_msg.json()["tool_used"] == "send_message"
    msg_id = r_msg.json()["data"]["approval"]["id"]

    # Approve booking, reject message
    ok = client.post(f"/api/v1/approvals/{book_id}/decide", json={"decision": "approve"})
    assert ok.status_code == 200
    assert ok.json()["approval"]["status"] == "approved"

    rej = client.post(f"/api/v1/approvals/{msg_id}/decide", json={"decision": "reject"})
    assert rej.status_code == 200
    assert rej.json()["approval"]["status"] == "rejected"


def test_telegram_and_whatsapp_webhooks(client: TestClient):
    tg = client.post(
        "/webhooks/telegram",
        json={"message": {"chat": {"id": 12345}, "from": {"id": 12345}, "text": "السلام عليكم"}},
    )
    assert tg.status_code == 200
    assert tg.json()["ok"] is True
    assert "اومجيا دراجون" in tg.json()["reply"]

    bad_wa = client.get(
        "/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "999"},
    )
    assert bad_wa.status_code == 403

    good_wa = client.get(
        "/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "test-wa-token", "hub.challenge": "999"},
    )
    assert good_wa.status_code == 200
    assert good_wa.text == "999"

    wa_in = client.post(
        "/webhooks/whatsapp",
        json={
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "messages": [
                                    {
                                        "from": "201000000000",
                                        "type": "text",
                                        "text": {"body": "خطة 2030"},
                                    }
                                ]
                            }
                        }
                    ]
                }
            ]
        },
    )
    assert wa_in.status_code == 200
    assert len(wa_in.json()["handled"]) == 1
