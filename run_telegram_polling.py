"""Simple Telegram Long-Polling runner (great for running on your laptop with no public URL!).

Usage:
  1. Put TELEGRAM_BOT_TOKEN in .env
  2. Run: python run_telegram_polling.py
"""

from __future__ import annotations

import asyncio
import httpx

from app.brain.agent import run_agent
from app.config import get_settings
from app.database import init_db
from app.channels.telegram_bot import send_telegram_message


async def main() -> None:
    init_db()
    settings = get_settings()
    token = settings.telegram_bot_token
    if not token:
        print("حط TELEGRAM_BOT_TOKEN في ملف .env الأول!")
        return

    print("🐉 Omegia Dragon Telegram Bot شغال دلوقتي... (اضغط Ctrl+C للإيقاف)")
    offset = 0
    base = f"https://api.telegram.org/bot{token}"

    async with httpx.AsyncClient(timeout=35.0) as client:
        while True:
            try:
                res = await client.get(
                    f"{base}/getUpdates",
                    params={"offset": offset, "timeout": 25},
                )
                data = res.json()
                for update in data.get("result", []):
                    offset = update["update_id"] + 1
                    msg = update.get("message")
                    if not msg or not msg.get("text"):
                        continue
                    chat_id = str(msg["chat"]["id"])
                    text = msg["text"].strip()
                    print(f"[TG] {chat_id}: {text}")
                    result = await run_agent(
                        user_message=text,
                        session_id=f"tg-{chat_id}",
                        channel="telegram",
                        user_id=f"tg:{chat_id}",
                        target_id=chat_id,
                    )
                    await send_telegram_message(chat_id, result["reply"])
            except asyncio.CancelledError:
                break
            except Exception as exc:
                print(f"خطأ مؤقت: {exc}")
                await asyncio.sleep(3)


if __name__ == "__main__":
    asyncio.run(main())
