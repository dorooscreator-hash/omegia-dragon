"""Central agent orchestrator for Omegia Dragon (shared by Web, Telegram, WhatsApp, and Mobile API)."""

from __future__ import annotations

import re
from typing import Any

from app.brain.providers import generate_text
from app.config import get_settings
from app.database import list_messages, log_audit, save_message
from app.tools.booking import queue_booking_approval
from app.tools.builder import build_website
from app.tools.messaging import queue_message_approval
from app.tools.reminders import parse_due_time_arabic, schedule_reminder
from app.tools.search import web_search


def _extract_search_query(text: str) -> str:
    q = re.sub(
        r"^(ابحث\s*عن|دور\s*على|دورلى\s*على|دورلي\s*على|بحث\s*عن|هات\s*معلومات\s*عن|search\s*for|search)\s*",
        "",
        text.strip(),
        flags=re.IGNORECASE,
    ).strip()
    return q or text.strip()


def _extract_message_parts(text: str) -> tuple[str, str, str]:
    """Return (destination, recipient, body)."""
    low = text.lower()
    if "إيميل" in low or "ايميل" in low or "email" in low or "@" in text:
        destination = "email"
    elif "واتس" in low or "whatsapp" in low:
        destination = "whatsapp"
    elif "تليجرام" in low or "تلجرام" in low or "telegram" in low:
        destination = "telegram"
    else:
        destination = "whatsapp"

    body = text
    if ":" in text:
        head, body = text.split(":", 1)
        body = body.strip()
    else:
        head = text

    email_match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", head)
    phone_match = re.search(r"\+?\d{7,15}", head)
    if email_match:
        recipient = email_match.group(0)
    elif phone_match:
        recipient = phone_match.group(0)
    else:
        m_to = re.search(r"(لـ|إلى|الى|ل|to)\s+([^\s:]+)", head)
        recipient = m_to.group(2) if m_to else "المستلم"

    return destination, recipient, body.strip() or text.strip()


def _extract_booking_parts(text: str) -> tuple[str, str, int]:
    low = text.lower()
    if "مطعم" in low or "طاولة" in low or "ترابيزة" in low:
        service = "حجز مطعم"
    elif "دكتور" in low or "عيادة" in low or "كشف" in low:
        service = "حجز عيادة/دكتور"
    elif "تذكرة" in low or "طيران" in low or "قطر" in low or "فندق" in low or "سفر" in low:
        service = "حجز سفر/فندق"
    else:
        service = "حجز موعد"

    m_people = re.search(r"(\d+)\s*(أفراد|افراد|أشخاص|اشخاص|شخص)", text)
    people = int(m_people.group(1)) if m_people else (2 if "شخصين" in text else 1)

    m_when = re.search(r"(بكرة|بكره|النهارده|اليوم|غداً|غدا).*$", text)
    when = m_when.group(0)[:80] if m_when else "يُحدد عند التأكيد"
    return service, when, people


async def run_agent(
    user_message: str,
    session_id: str = "web-default",
    channel: str = "web",
    user_id: str = "founder",
    target_id: str | None = None,
) -> dict[str, Any]:
    """Process one incoming message across any channel."""
    settings = get_settings()
    text = user_message.strip()
    low = text.lower()

    history = list_messages(session_id, limit=12)
    save_message(session_id=session_id, channel=channel, role="user", content=text)

    tool_used: str | None = None
    data: dict[str, Any] = {}
    reply = ""
    provider = settings.model_provider
    model = settings.model_name

    # 1. Website / coding builder
    if any(
        k in low
        for k in ["ابنيلي موقع", "اعمل موقع", "اعمل لى موقع", "اعملي موقع", "بناء موقع", "صمم موقع", "build website", "build site", "برمج موقع"]
    ):
        project = build_website(prompt=text, channel=channel, actor=user_id)
        tool_used = "build_website"
        data = {"project": project}
        reply = (
            f"على راسي يا معلم! بنيتلك الموقع وحفظته في المجلد الآمن:\n"
            f"• **اسم المشروع:** {project['title']}\n"
            f"• **الملفات:** {', '.join(project['files'])}\n"
            f"• **رابط المعاينة:** {project['preview_url']}\n\n"
            "افتح قسم **المواقع والكود** عشان تشوفه لايف وتراجع الكود بتاعه!"
        )

    # 2. Reminder / scheduler
    elif any(
        k in low
        for k in ["فكرني", "فكرنى", "ذكرني", "ذكرنى", "تذكير", "remind me", "نبهني", "نبهنى"]
    ):
        due_iso, clean_title = parse_due_time_arabic(text)
        rem = schedule_reminder(
            session_id=session_id,
            channel=channel,
            title=clean_title,
            due_at=due_iso,
            note=text,
            target_id=target_id,
        )
        tool_used = "create_reminder"
        data = {"reminder": rem}
        reply = (
            f"تمام يا غالي! سجلتلك التذكير:\n"
            f"• **التذكير:** {rem['title']}\n"
            f"• **الميعاد (UTC):** `{rem['due_at']}`\n\n"
            "أول ما يجي وقته هينبهك تلقائي من قسم **التذكيرات** (وعلى واتساب/تليجرام لما تربطهم)."
        )

    # 3. Booking / reservation request (always gated by approval!)
    elif any(k in low for k in ["احجز", "حجز", "book ", "reserve"]):
        service, when, people = _extract_booking_parts(text)
        approval = queue_booking_approval(
            session_id=session_id,
            channel=channel,
            request_text=text,
            service=service,
            when=when,
            people=people,
        )
        tool_used = "booking_request"
        data = {"approval": approval}
        reply = (
            f"جهزتلك طلب **{service}** ومأكّدتش حاجة من نفسي عشان أمانك:\n"
            f"• **الميعاد:** {when}\n"
            f"• **عدد الأفراد:** {people}\n\n"
            "ادخل قسم **الموافقات** ودوس **وافق ونفذ** لما تبقى جاهز!"
        )

    # 4. Outbound message/email (always gated by approval!)
    elif any(
        k in low
        for k in ["ابعت رسالة", "ابعت رساله", "ابعت إيميل", "ابعت ايميل", "ارسل رسالة", "send email", "send message", "ابعت ل"]
    ):
        destination, recipient, body = _extract_message_parts(text)
        approval = queue_message_approval(
            session_id=session_id,
            channel=channel,
            destination=destination,
            recipient=recipient,
            body=body,
        )
        tool_used = "send_message"
        data = {"approval": approval}
        reply = (
            f"كتبتلك الرسالة وجهزتها على ({destination}) لـ **{recipient}**، ومبعتهاش غير بعد إذنك:\n"
            f"«{body}»\n\n"
            "ادخل قسم **الموافقات** وراجعها ودوس **وافق ونفذ** عشان تتبعت."
        )

    # 5. Web search (if Gemini smart mode is active, answer + search together via Google Search grounding!)
    elif any(
        k in low
        for k in [
            "ابحث عن", "دور على", "دورلى على", "دورلي على", "بحث عن", "هات معلومات عن",
            "search ", "سعر ", "اخبار", "أخبار", "مباراة", "الطقس", "طقس ", "مين هو", "إيه هو", "ايه هو",
        ]
    ):
        smart_ai = (settings.gemini_api_key or settings.openai_api_key) and settings.model_provider in {"demo", "gemini", "openai"}
        if smart_ai:
            tool_used = "web_search"
            reply, provider, model = await generate_text(text, history=history, enable_web_search=True)
        else:
            query = _extract_search_query(text)
            search_res = await web_search(query)
            tool_used = "web_search"
            data = {"search": search_res}
            if search_res["results"]:
                lines = [f"دي أهم النتايج اللي لقيتها عن «{query}»:"]
                for i, r in enumerate(search_res["results"], start=1):
                    url_part = f" — {r['url']}" if r.get("url") else ""
                    lines.append(f"{i}. **{r['title']}**: {r['snippet']}{url_part}")
                reply = "\n".join(lines)
            else:
                reply = f"جربت أدور على «{query}» — {search_res['note']}"

    # 6. General conversation via configured model provider (auto-grounded with web search when Gemini is active)
    else:
        reply, provider, model = await generate_text(text, history=history, enable_web_search=True)

    save_message(
        session_id=session_id,
        channel=channel,
        role="assistant",
        content=reply,
        tool_name=tool_used,
        metadata={"provider": provider, "model": model},
    )
    log_audit(channel, user_id, tool_used or "chat", text[:160])

    return {
        "session_id": session_id,
        "channel": channel,
        "reply": reply,
        "tool_used": tool_used,
        "data": data,
        "provider": provider,
        "model": model,
    }
