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

    # Determine ordered candidate providers (auto-detect keys when set to demo!)
    candidates_order: list[str] = []
    if provider == "demo":
        if settings.gemini_api_key:
            candidates_order.append("gemini")
        if settings.openai_api_key:
            candidates_order.append("openai")
    else:
        candidates_order.append(provider)
        if provider == "gemini" and settings.openai_api_key:
            candidates_order.append("openai")
        elif provider == "openai" and settings.gemini_api_key:
            candidates_order.append("gemini")

    last_error = ""

    for active_provider in candidates_order:
        # 1. Ollama local custom model (e.g. omegia-dragon)
        if active_provider == "ollama":
            messages = [{"role": "system", "content": OMEGIA_SYSTEM_PROMPT}]
            for h in (history or [])[-12:]:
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

        # 2. Google Gemini REST API (multi-turn memory + live Google Search grounding + model fallback)
        if active_provider == "gemini" and settings.gemini_api_key:
            gemini_models = list(
                dict.fromkeys([settings.gemini_model, "gemini-2.5-flash", "gemini-2.0-flash"])
            )
            contents: list[dict[str, Any]] = []
            for h in (history or [])[-14:]:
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
                    for g_model in gemini_models:
                        url = (
                            f"https://generativelanguage.googleapis.com/v1beta/models/"
                            f"{g_model}:generateContent?key={settings.gemini_api_key}"
                        )
                        res = None
                        if enable_web_search:
                            res = await client.post(url, json={**base_body, "tools": [{"google_search": {}}]})
                            if res.status_code in {400, 404}:
                                res = await client.post(url, json=base_body)
                        else:
                            res = await client.post(url, json=base_body)

                        if res.status_code == 404:
                            last_error = f"Model {g_model} not found"
                            continue
                        res.raise_for_status()
                        data = res.json()
                        cands = data.get("candidates", [])
                        if cands:
                            cand = cands[0]
                            parts = cand.get("content", {}).get("parts", [])
                            text = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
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
                                return text, "gemini", g_model
            except Exception as exc:
                last_error = f"Gemini ({exc.__class__.__name__})"
                continue

        # 3. OpenAI / ChatGPT (or OpenAI-compatible API) with live web-search context when helpful
        if active_provider == "openai" and settings.openai_api_key:
            system_prompt = OMEGIA_SYSTEM_PROMPT
            if enable_web_search:
                try:
                    from app.tools.search import web_search

                    sr = await web_search(user_message, max_results=4)
                    if sr.get("results"):
                        ctx_lines = [
                            f"- {r.get('title', '')}: {r.get('snippet', '')} ({r.get('url', '')})"
                            for r in sr["results"]
                        ]
                        system_prompt += "\n\nنتائج بحث حديثة من الإنترنت (استفد منها لو السؤال حديث):\n" + "\n".join(ctx_lines)
                except Exception:
                    pass

            messages = [{"role": "system", "content": system_prompt}]
            for h in (history or [])[-14:]:
                if h.get("role") in {"user", "assistant"}:
                    messages.append({"role": h["role"], "content": h["content"]})
            messages.append({"role": "user", "content": user_message})
            try:
                async with httpx.AsyncClient(timeout=45.0) as client:
                    res = await client.post(
                        f"{settings.openai_base_url.rstrip('/')}/chat/completions",
                        headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                        json={"model": settings.openai_model, "messages": messages, "temperature": 0.65},
                    )
                    res.raise_for_status()
                    text = res.json()["choices"][0]["message"]["content"].strip()
                    if text:
                        return text, "openai", settings.openai_model
            except Exception as exc:
                last_error = f"OpenAI ({exc.__class__.__name__})"
                continue

    if candidates_order and last_error:
        return (
            f"حصلت مشكلة مؤقتة في الاتصال بموديل الذكاء الاصطناعي ({last_error}). راجع المفتاح والإنترنت في إعدادات الاستضافة.",
            "provider-fallback",
            settings.model_name,
        )

    return _demo_reply(user_message), "demo", settings.model_name
