"""Telegram Bot adapter (Webhook + outbound push) for Omegia Dragon."""

from __future__ import annotations

from typing import Any
import httpx

from app.brain.agent import run_agent
from app.config import get_settings


async def send_telegram_message(chat_id: str | int, text: str) -> bool:
    """Send a plain text message via Telegram Bot API."""
    settings = get_settings()
    if not settings.telegram_bot_token:
        return False
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            res = await client.post(url, json={"chat_id": chat_id, "text": text})
            return res.status_code == 200
    except Exception:
        return False


async def handle_telegram_update(update: dict[str, Any]) -> dict[str, Any]:
    """Process an incoming Telegram webhook update using the unified Omegia brain."""
    msg = update.get("message") or update.get("edited_message")
    if not msg:
        return {"ok": True, "ignored": True}

    chat = msg.get("chat") or {}
    chat_id = str(chat.get("id", ""))
    text = (msg.get("text") or "").strip()
    sender = msg.get("from") or {}
    user_id = str(sender.get("id") or chat_id or "tg-user")

    if not chat_id or not text:
        return {"ok": True, "ignored": True}

    result = await run_agent(
        user_message=text,
        session_id=f"tg-{chat_id}",
        channel="telegram",
        user_id=f"tg:{user_id}",
        target_id=chat_id,
    )
    sent = await send_telegram_message(chat_id, result["reply"])
    return {"ok": True, "sent": sent, "reply": result["reply"], "tool_used": result["tool_used"]}
