"""Outbound messaging tool (SMTP email / Telegram / WhatsApp) gated by user approval."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage
from typing import Any

from app.config import get_settings
from app.database import create_approval_row, log_audit


def queue_message_approval(
    session_id: str,
    channel: str,
    destination: str,
    recipient: str,
    body: str,
    subject: str = "رسالة من اومجيا دراجون",
) -> dict[str, Any]:
    """Create a pending approval request instead of sending blindly."""
    approval = create_approval_row(
        session_id=session_id,
        channel=channel,
        action_type="send_message",
        title=f"إرسال رسالة ({destination}) إلى {recipient}",
        summary=body,
        payload={
            "destination": destination,
            "recipient": recipient,
            "subject": subject,
            "body": body,
        },
    )
    log_audit(channel, "agent", "queue_send_message", f"Pending approval {approval['id']} -> {recipient}")
    return approval


async def execute_send_message(payload: dict[str, Any]) -> str:
    """Execute an approved send_message payload."""
    settings = get_settings()
    destination = payload.get("destination", "note").lower()
    recipient = payload.get("recipient", "")
    subject = payload.get("subject", "رسالة من اومجيا دراجون")
    body = payload.get("body", "")

    if destination == "email":
        if not (settings.smtp_host and settings.smtp_username and settings.smtp_password):
            return (
                "تمت الموافقة وحُفظت الرسالة، لكن إعدادات الإيميل (SMTP) لسه مش متسجلة في .env. "
                f"أول ما تضيفها هتتبعت لـ {recipient}."
            )
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from_email or settings.smtp_username
        msg["To"] = recipient
        msg.set_content(body)
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            server.starttls()
            server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(msg)
        return f"تم إرسال الإيميل بنجاح إلى {recipient}."

    if destination == "telegram":
        from app.channels.telegram_bot import send_telegram_message

        ok = await send_telegram_message(recipient, body)
        if ok:
            return f"تم إرسال رسالة تليجرام بنجاح إلى {recipient}."
        return "تمت الموافقة، بس TELEGRAM_BOT_TOKEN مش متسجل أو حصل خطأ في الإرسال."

    if destination == "whatsapp":
        from app.channels.whatsapp import send_whatsapp_message

        ok = await send_whatsapp_message(recipient, body)
        if ok:
            return f"تم إرسال رسالة واتساب بنجاح إلى {recipient}."
        return "تمت الموافقة، بس مفاتيح WhatsApp Cloud API مش متسجلة في .env."

    return f"تم اعتماد الرسالة وتجهيزها للمستلم ({recipient}) — الوضع التجريبي."
