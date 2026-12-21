"""WhatsApp Cloud API (Meta) adapter for Omegia Dragon."""

from __future__ import annotations

from typing import Any
import httpx

from app.brain.agent import run_agent
from app.config import get_settings


def verify_whatsapp_webhook(mode: str | None, token: str | None, challenge: str | None) -> str | None:
    """Validate Meta's GET verification handshake for WhatsApp Cloud API."""
    settings = get_settings()
    if mode == "subscribe" and token == settings.whatsapp_verify_token and challenge:
        return challenge
    return None


async def send_whatsapp_message(to_phone: str, text: str) -> bool:
    """Send a text message through WhatsApp Cloud API."""
    settings = get_settings()
    if not (settings.whatsapp_access_token and settings.whatsapp_phone_number_id):
        return False
    url = (
        f"https://graph.facebook.com/{settings.whatsapp_api_version}/"
        f"{settings.whatsapp_phone_number_id}/messages"
    )
    headers = {
        "Authorization": f"Bearer {settings.whatsapp_access_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "text",
        "text": {"body": text[:4096]},
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            res = await client.post(url, headers=headers, json=payload)
            return res.status_code in {200, 201}
    except Exception:
        return False


async def handle_whatsapp_webhook(payload: dict[str, Any]) -> dict[str, Any]:
    """Extract text messages from Meta webhook payloads and run them through Omegia Core."""
    handled = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value") or {}
            for msg in value.get("messages", []):
                if msg.get("type") != "text":
                    continue
                sender = str(msg.get("from", ""))
                body = ((msg.get("text") or {}).get("body") or "").strip()
                if not sender or not body:
                    continue
                result = await run_agent(
                    user_message=body,
                    session_id=f"wa-{sender}",
                    channel="whatsapp",
                    user_id=f"wa:{sender}",
                    target_id=sender,
                )
                sent = await send_whatsapp_message(sender, result["reply"])
                handled.append({"to": sender, "sent": sent, "tool_used": result["tool_used"]})
    return {"ok": True, "handled": handled}
