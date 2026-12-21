"""Reminders tool & background scheduler dispatcher for Omegia Dragon."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from app.database import (
    create_reminder_row,
    list_reminders,
    log_audit,
    mark_reminder_status,
)


def parse_due_time_arabic(text: str, now: datetime | None = None) -> tuple[str, str]:
    """Extract a sensible reminder timestamp (UTC ISO) and clean title from Arabic/English text."""
    base = now or datetime.now(timezone.utc)
    t = text.strip()

    due = None
    # Relative minutes: "بعد 5 دقائق" / "بعد دقيقتين" / "in 5 min"
    m_min = re.search(r"بعد\s*(\d+)\s*(دقيقة|دقايق|دقائق)", t)
    if m_min:
        due = base + timedelta(minutes=int(m_min.group(1)))
    elif "بعد دقيقة" in t:
        due = base + timedelta(minutes=1)
    elif "بعد دقيقتين" in t:
        due = base + timedelta(minutes=2)

    # Relative hours: "بعد ساعتين" / "بعد 3 ساعات"
    if due is None:
        m_hr = re.search(r"بعد\s*(\d+)\s*(ساعة|ساعات)", t)
        if m_hr:
            due = base + timedelta(hours=int(m_hr.group(1)))
        elif "بعد ساعة" in t or "بعد ساعه" in t:
            due = base + timedelta(hours=1)
        elif "بعد ساعتين" in t:
            due = base + timedelta(hours=2)

    # Explicit ISO or YYYY-MM-DD HH:MM
    if due is None:
        m_iso = re.search(r"(\d{4}-\d{2}-\d{2})[T\s](\d{2}:\d{2})", t)
        if m_iso:
            dt = datetime.strptime(f"{m_iso.group(1)} {m_iso.group(2)}", "%Y-%m-%d %H:%M")
            due = dt.replace(tzinfo=timezone.utc)

    # Tomorrow with optional hour: "بكرة الساعة 5"
    if due is None and ("بكرة" in t or "بكره" in t or "غدا" in t or "غداً" in t):
        tomorrow = base + timedelta(days=1)
        m_clock = re.search(r"الساعة\s*(\d{1,2})(?::(\d{2}))?", t)
        if m_clock:
            hour = int(m_clock.group(1))
            minute = int(m_clock.group(2) or 0)
            if hour < 12 and ("مساء" in t or "بالليل" in t or "بليل" in t or "العصر" in t or "المغرب" in t):
                hour += 12
            due = tomorrow.replace(hour=hour % 24, minute=minute, second=0, microsecond=0)
        else:
            due = tomorrow.replace(hour=9, minute=0, second=0, microsecond=0)

    # Default: +1 hour
    if due is None:
        due = base + timedelta(hours=1)

    cleaned = re.sub(
        r"^(فكرني|ذكرني|فكرنى|اعمل تذكير|تذكير|remind me)\s*(بـ|ب|ان|أن|إني|اني|to)?\s*",
        "",
        t,
        flags=re.IGNORECASE,
    ).strip()
    cleaned = re.sub(r"(بعد\s*\d*\s*(دقيقة|دقايق|دقائق|ساعة|ساعه|ساعات|دقيقتين|ساعتين))", "", cleaned).strip()
    title = cleaned or "تذكير مهم من اومجيا دراجون"

    return due.replace(microsecond=0).isoformat(), title[:200]


def schedule_reminder(
    session_id: str,
    channel: str,
    title: str,
    due_at: str,
    note: str = "",
    target_id: str | None = None,
) -> dict[str, Any]:
    # Normalize "YYYY-MM-DD HH:MM" to UTC ISO
    raw_due = due_at.strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}$", raw_due):
        dt = datetime.strptime(raw_due, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
        raw_due = dt.isoformat()
    elif re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$", raw_due):
        dt = datetime.strptime(raw_due, "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
        raw_due = dt.isoformat()

    row = create_reminder_row(
        session_id=session_id,
        channel=channel,
        title=title,
        due_at=raw_due,
        note=note,
        target_id=target_id,
    )
    log_audit(channel, "agent", "create_reminder", f"{title} @ {raw_due}")
    return row


async def dispatch_due_reminders() -> int:
    """Check pending reminders and mark/send any that are due."""
    now = datetime.now(timezone.utc)
    pending = list_reminders(status="pending")
    triggered = 0
    for rem in pending:
        try:
            due = datetime.fromisoformat(rem["due_at"].replace("Z", "+00:00"))
            if due.tzinfo is None:
                due = due.replace(tzinfo=timezone.utc)
        except Exception:
            continue
        if due <= now:
            sent_externally = False
            text = f"⏰ تذكير من اومجيا دراجون:\n{rem['title']}"
            if rem.get("note"):
                text += f"\n\nملاحظة: {rem['note']}"
            if rem["channel"] == "telegram" and rem.get("target_id"):
                from app.channels.telegram_bot import send_telegram_message

                sent_externally = await send_telegram_message(rem["target_id"], text)
            elif rem["channel"] == "whatsapp" and rem.get("target_id"):
                from app.channels.whatsapp import send_whatsapp_message

                sent_externally = await send_whatsapp_message(rem["target_id"], text)

            mark_reminder_status(rem["id"], "sent" if sent_externally else "due")
            log_audit(rem["channel"], "scheduler", "reminder_triggered", rem["title"])
            triggered += 1
    return triggered
