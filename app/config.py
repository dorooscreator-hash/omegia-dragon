"""Configuration management for Omegia Dragon."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("OMEGIA_APP_NAME", "Omegia Dragon")
    brand_ar: str = "اومجيا دراجون"
    slogan_ar: str = "اومجيا .. نحو مستقبل أذكى"
    host: str = os.getenv("OMEGIA_HOST", "0.0.0.0")
    port: int = int(os.getenv("OMEGIA_PORT", "8000"))
    env: str = os.getenv("OMEGIA_ENV", "development")
    timezone: str = os.getenv("OMEGIA_TIMEZONE", "Africa/Cairo")

    # Storage paths
    data_dir: Path = Path(os.getenv("OMEGIA_DATA_DIR", str(BASE_DIR / "data")))
    db_path: Path = Path(
        os.getenv("OMEGIA_DB_PATH", str(BASE_DIR / "data" / "omegia.db"))
    )
    sandbox_dir: Path = Path(
        os.getenv("OMEGIA_SANDBOX_DIR", str(BASE_DIR / "sandbox"))
    )

    # Model layer
    model_provider: str = os.getenv("OMEGIA_MODEL_PROVIDER", "demo").lower()
    model_name: str = os.getenv("OMEGIA_MODEL_NAME", "omegia-dragon")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # Search
    tavily_api_key: str = os.getenv("TAVILY_API_KEY", "")

    # Telegram
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_webhook_secret: str = os.getenv(
        "TELEGRAM_WEBHOOK_SECRET", "omegia-tg-secret-change-me"
    )

    # WhatsApp Cloud API
    whatsapp_access_token: str = os.getenv("WHATSAPP_ACCESS_TOKEN", "")
    whatsapp_phone_number_id: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    whatsapp_verify_token: str = os.getenv(
        "WHATSAPP_VERIFY_TOKEN", "omegia-wa-verify-change-me"
    )
    whatsapp_api_version: str = os.getenv("WHATSAPP_API_VERSION", "v21.0")

    # SMTP Email
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_username: str = os.getenv("SMTP_USERNAME", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    smtp_from_email: str = os.getenv("SMTP_FROM_EMAIL", "")

    # Safety
    require_approval: bool = os.getenv("OMEGIA_REQUIRE_APPROVAL", "true").lower() in {
        "1",
        "true",
        "yes",
    }

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.sandbox_dir.mkdir(parents=True, exist_ok=True)


def get_settings() -> Settings:
    """Return fresh settings instance reflecting current environment."""
    s = Settings()
    s.ensure_dirs()
    return s
