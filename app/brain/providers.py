"""Pluggable model layer: Demo / Ollama (omegia-dragon) / OpenAI-compatible / Gemini."""

from __future__ import annotations

from typing import Any
import httpx

from app.brain.persona import OMEGIA_SYSTEM_PROMPT
from app.config import get_settings


def _demo_reply(user_message: str) -> str:
    msg = user_message.strip()
    low = msg.lower()
    if any(w in low for w in ["السلام", "سلام", "اهلا", "أهلا", "مرحبا", "ازيك", "صباح", "مساء"]):
        return (
            "وعليكم السلام يا غالي! أهلاً بيك مع **اومجيا دراجون** — *اومجيا .. نحو مستقبل أذكى*.\n\n"
            "قولي عايز أعملك إيه النهارده:\n"
            "• **ابنيلي موقع** (مثلاً: *ابنيلي موقع لمطعم* أو *موقع شركة تكنولوجيا*)\n"
            "• **فكرني بحاجة** (مثلاً: *فكرني بكرة الساعة 5 أكلم العميل*)\n"
            "• **دور على النت** (مثلاً: *ابحث عن أحدث أخبار الذكاء الاصطناعي*)\n"
            "• **ابعت رسالة** (هجهزها وأستنى إذنك الأول)\n"
            "• **احجز حاجة** (هجهز الطلب وأستنى موافقتك)"
        )
    if any(w in low for w in ["مين انت", "اسمك", "ايه ده", "تقدر تعمل", "بتعمل ايه"]):
        return (
            "أنا **اومجيا دراجون**، المخ الذكي الخاص بشركة **OMEGIA**.\n"
            "معمول عشان أشتغل معاك على **واتساب وتليجرام** ومن هنا على **صفحة التحكم**، "
            "وفي 2029 إن شاء الله هنوصّلني بتطبيق الموبايل مباشرة.\n\n"
            "أقدر أبني مواقع، أبحث، أفكرك بمواعيدك، وأجهزلك رسايل وحجوزات بعد إذنك."
        )
    if any(w in low for w in ["خطة", "خطه", "مراحل", "2028", "2029", "2030", "استثمار", "مليار"]):
        return (
            "خطة **اومجيا** ماشية بخطوات ثابتة:\n"
            "1️⃣ **2027:** نبني المخ الأساسي والأدوات ونجهز الربط.\n"
            "2️⃣ **2028:** نطلق النسخة التجريبية على **واتساب وتليجرام**.\n"
            "3️⃣ **2029:** ننزل **تطبيق الموبايل** مربوط بنفس المخ.\n"
            "4️⃣ **2030:** نتوسع ونكبر نحو هدف **مليار جنيه استثمار** إن شاء الله."
        )
    if any(w in low for w in ["شكرا", "تسلم", "يعطيك", "الله ينور", "برافو", "عاش"]):
        return "حبيبي تسلم يا معلم! أنا جاهز معاك في أي وقت — قولي نبدأ بإيه تاني."

    return (
        f"وصلني كلامك: «{msg}».\n\n"
        "أنا دلوقتي شغال على **الوضع التجريبي** (من غير ما تحتاج تحط أي مفتاح API). "
        "تقدر تجرب أوامر مباشرة زي:\n"
        "• «ابنيلي موقع لمطعم»\n"
        "• «فكرني بعد 5 دقائق أشرب مياه»\n"
        "• «ابحث عن الذكاء الاصطناعي»\n"
        "• «جهز حجز طاولة لشخصين بكرة الساعة 8»\n"
        "• «ابعت رسالة لأحمد على تليجرام: الميعاد اتأكد»\n\n"
        "ولو حابب أشغلك بموديلك المحلي `omegia-dragon` على **Ollama** أو **Gemini** أو **OpenAI**، "
        "تقدر تضبط الإعدادات من ملف `.env`."
    )


async def generate_text(
    user_message: str,
    history: list[dict[str, Any]] | None = None,
    enable_web_search: bool = True,
) -> tuple[str, str, str]:
    """Return (reply_text, provider_name, model_name)."""
    settings = get_settings()
    provider = settings.model_provider

    # Smart auto-detection: if user pasted GEMINI_API_KEY or OPENAI_API_KEY
    # without changing OMEGIA_MODEL_PROVIDER, activate the smart model automatically.
    if provider == "demo":
        if settings.gemini_api_key:
            provider = "gemini"
        elif settings.openai_api_key:
            provider = "openai"

    # Ollama local custom model (e.g. omegia-dragon)
    if provider == "ollama":
        messages = [{"role": "system", "content": OMEGIA_SYSTEM_PROMPT}]
        for h in (history or [])[-10:]:
            if h.get("role") in {"user", "assistant"}:
                messages.append({"role": h["role"], "content": h["content"]})
        messages.append({"role": "user", "content": user_message})
        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                res = await client.post(
                    f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                    json={"model": settings.model_name, "messages": messages, "stream": False},
                )
                res.raise_for_status()
                text = res.json().get("message", {}).get("content", "").strip()
                if text:
                    return text, "ollama", settings.model_name
        except Exception as exc:
            return (
                f"ملقتش سيرفر Ollama شغال على {settings.ollama_base_url} ({exc.__class__.__name__}). "
                "شغّل Ollama وبني الموديل بملف `model/Modelfile` أو خليه `demo` مؤقتاً.",
                "ollama-fallback",
                settings.model_name,
            )

    # OpenAI or OpenAI-compatible endpoint
    if provider == "openai" and settings.openai_api_key:
        messages = [{"role": "system", "content": OMEGIA_SYSTEM_PROMPT}]
        for h in (history or [])[-12:]:
            if h.get("role") in {"user", "assistant"}:
                messages.append({"role": h["role"], "content": h["content"]})
        messages.append({"role": "user", "content": user_message})
        try:
            async with httpx.AsyncClient(timeout=40.0) as client:
                res = await client.post(
                    f"{settings.openai_base_url.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    json={"model": settings.openai_model, "messages": messages, "temperature": 0.6},
                )
                res.raise_for_status()
                text = res.json()["choices"][0]["message"]["content"].strip()
                return text, "openai", settings.openai_model
        except Exception as exc:
            return (
                f"حصلت مشكلة في الاتصال بموديل OpenAI ({exc.__class__.__name__}). راجع المفتاح والإنترنت.",
                "openai-fallback",
                settings.openai_model,
            )

    # Google Gemini REST API (with multi-turn memory + live Google Search grounding!)
    if provider == "gemini" and settings.gemini_api_key:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
        )
        contents: list[dict[str, Any]] = []
        for h in (history or [])[-12:]:
            role = "user" if h.get("role") == "user" else "model"
            content_text = (h.get("content") or "").strip()
            if content_text:
                contents.append({"role": role, "parts": [{"text": content_text}]})
        contents.append({"role": "user", "parts": [{"text": user_message}]})

        base_body: dict[str, Any] = {
            "system_instruction": {"parts": [{"text": OMEGIA_SYSTEM_PROMPT}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.65},
        }
        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                # First try with live Google Search grounding so it answers current web questions
                if enable_web_search:
                    grounded_body = {**base_body, "tools": [{"google_search": {}}]}
                    res = await client.post(url, json=grounded_body)
                    if res.status_code != 200:
                        res = await client.post(url, json=base_body)
                else:
                    res = await client.post(url, json=base_body)
                res.raise_for_status()
                data = res.json()
                candidates = data.get("candidates", [])
                if candidates:
                    cand = candidates[0]
                    parts = cand.get("content", {}).get("parts", [])
                    text = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
                    # Append concise sources if Google Search grounding returned any
                    chunks = (cand.get("groundingMetadata") or {}).get("groundingChunks") or []
                    sources = []
                    for ch in chunks[:3]:
                        web = ch.get("web") or {}
                        if web.get("uri"):
                            label = web.get("title") or web["uri"]
                            sources.append(f"• {label}: {web['uri']}")
                    if sources:
                        text += "\n\nالمصادر:\n" + "\n".join(sources)
                    if text:
                        return text, "gemini", settings.gemini_model
        except Exception as exc:
            return (
                f"حصلت مشكلة في الاتصال بموديل Gemini ({exc.__class__.__name__}). راجع المفتاح في الإعدادات.",
                "gemini-fallback",
                settings.gemini_model,
            )

    return _demo_reply(user_message), "demo", settings.model_name
