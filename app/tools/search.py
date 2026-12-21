"""Web search tool for Omegia Dragon (Tavily -> DuckDuckGo fallback -> honest offline notice)."""

from __future__ import annotations

from typing import Any
import httpx

from app.config import get_settings


async def web_search(query: str, max_results: int = 5) -> dict[str, Any]:
    """Search the web using Tavily if configured, otherwise DuckDuckGo instant answers."""
    settings = get_settings()
    clean_query = query.strip()
    if not clean_query:
        return {"query": "", "source": "none", "results": [], "note": "مفيش جملة بحث واضحة."}

    # 1. Tavily API (recommended for production)
    if settings.tavily_api_key:
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                res = await client.post(
                    "https://api.tavily.com/search",
                    json={
                        "api_key": settings.tavily_api_key,
                        "query": clean_query,
                        "max_results": max_results,
                    },
                )
                res.raise_for_status()
                payload = res.json()
                results = [
                    {
                        "title": item.get("title", ""),
                        "url": item.get("url", ""),
                        "snippet": item.get("content", "")[:260],
                    }
                    for item in payload.get("results", [])[:max_results]
                ]
                return {"query": clean_query, "source": "tavily", "results": results, "note": ""}
        except Exception as exc:
            fallback_note = f"تعذر الوصول لـ Tavily ({exc.__class__.__name__})، تم تجربة البحث البديل."
    else:
        fallback_note = ""

    # 2. DuckDuckGo Instant Answer API (free, no key)
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                "https://api.duckduckgo.com/",
                params={"q": clean_query, "format": "json", "no_html": "1", "skip_disambig": "1"},
            )
            if res.status_code == 200:
                data = res.json()
                results: list[dict[str, str]] = []
                if data.get("AbstractText"):
                    results.append(
                        {
                            "title": data.get("Heading") or clean_query,
                            "url": data.get("AbstractURL") or "",
                            "snippet": data["AbstractText"][:300],
                        }
                    )
                for topic in data.get("RelatedTopics", []):
                    if isinstance(topic, dict) and topic.get("Text"):
                        results.append(
                            {
                                "title": topic.get("Text", "")[:60],
                                "url": topic.get("FirstURL", ""),
                                "snippet": topic.get("Text", "")[:260],
                            }
                        )
                    if len(results) >= max_results:
                        break
                if results:
                    return {
                        "query": clean_query,
                        "source": "duckduckgo",
                        "results": results,
                        "note": fallback_note,
                    }
    except Exception:
        pass

    return {
        "query": clean_query,
        "source": "offline",
        "results": [],
        "note": (
            "دلوقتي البحث المباشر مش متاح (يا إما مفيش إنترنت أو محتاج تحط TAVILY_API_KEY في ملف .env). "
            "أول ما تضيف المفتاح، اومجيا دراجون هيبحث في النت ويجيبلك أحدث نتايج."
        ),
    }
