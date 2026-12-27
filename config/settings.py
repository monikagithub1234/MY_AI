"""Centralized configuration for MY AI Personal Assistant."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_int(value: str | None, default: int) -> int:
    try:
        return int(value) if value is not None else default
    except ValueError:
        return default


def _resolve_path(raw: str, fallback: Path) -> Path:
    path = Path(raw) if raw else fallback
    if not path.is_absolute():
        path = BASE_DIR / path
    return path


class Settings:
    """Application settings sourced strictly from environment variables."""

    APP_NAME = "MY AI"
    APP_TAGLINE = "Your AI. Your Voice. Your World."
    APP_VERSION = "1.0.0"

    # Flask & security
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
    DEBUG = _as_bool(os.getenv("FLASK_DEBUG"), default=False)
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = _as_int(os.getenv("PORT"), 5000)

    # Storage paths
    DATABASE_PATH = _resolve_path(
        os.getenv("DATABASE_PATH", ""), BASE_DIR / "database" / "my_ai.db"
    )
    UPLOAD_FOLDER = _resolve_path(
        os.getenv("UPLOAD_FOLDER", ""),
        BASE_DIR / "frontend" / "static" / "uploads",
    )
    MAX_UPLOAD_MB = max(1, min(_as_int(os.getenv("MAX_UPLOAD_MB"), 5), 10))
    MAX_AUDIO_MB = max(1, min(_as_int(os.getenv("MAX_AUDIO_MB"), 10), 20))
    MAX_CONTENT_LENGTH = max(MAX_UPLOAD_MB, MAX_AUDIO_MB) * 1024 * 1024 + 512 * 1024
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
    ALLOWED_AUDIO_EXTENSIONS = {"wav", "mp3", "m4a", "ogg", "webm", "flac"}

    # Free AI providers (keys remain server-side only)
    DEFAULT_AI_PROVIDER = os.getenv("DEFAULT_AI_PROVIDER", "auto").strip().lower()
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()

    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
    OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip()

    AI_REQUEST_TIMEOUT = max(10, min(_as_int(os.getenv("AI_REQUEST_TIMEOUT"), 45), 90))
    MAX_MESSAGE_CHARS = 8000
    MAX_CONTEXT_MESSAGES = 16
    APP_URL = os.getenv("APP_URL", "http://localhost:5000").strip()

    # Optional free live web search
    ENABLE_WEB_SEARCH = _as_bool(os.getenv("ENABLE_WEB_SEARCH"), default=True)
    WEB_SEARCH_MAX_RESULTS = max(1, min(_as_int(os.getenv("WEB_SEARCH_MAX_RESULTS"), 4), 8))

    # Optional free neural TTS
    ENABLE_EDGE_TTS = _as_bool(os.getenv("ENABLE_EDGE_TTS"), default=True)
    TTS_MAX_CHARS = max(200, min(_as_int(os.getenv("TTS_MAX_CHARS"), 2200), 4000))

    # Optional free open-source zero-shot voice cloning via Gradio / Hugging Face Space
    ENABLE_VOICE_CLONE = _as_bool(os.getenv("ENABLE_VOICE_CLONE"), default=True)
    VOICE_CLONE_SPACE = os.getenv(
        "VOICE_CLONE_SPACE", "ResembleAI/Chatterbox-Multilingual-TTS"
    ).strip()
    VOICE_CLONE_ENGINE = os.getenv("VOICE_CLONE_ENGINE", "auto").strip().lower()
    VOICE_CLONE_LANG = os.getenv("VOICE_CLONE_LANG", "en").strip().lower()
    HF_TOKEN = os.getenv("HF_TOKEN", "").strip()

    @classmethod
    def ensure_directories(cls) -> None:
        cls.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
        cls.UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
        (cls.UPLOAD_FOLDER / "voices").mkdir(parents=True, exist_ok=True)

    @classmethod
    def provider_status(cls) -> list[dict]:
        """Return non-sensitive metadata describing configured free providers."""
        return [
            {
                "id": "gemini",
                "name": "Google Gemini",
                "model": cls.GEMINI_MODEL,
                "configured": bool(cls.GEMINI_API_KEY),
                "free_tier_note": "Free AI Studio key (no card). Rate-limited per minute/day; free-tier prompts may be used to improve Google models.",
                "key_url": "https://aistudio.google.com/app/apikey",
            },
            {
                "id": "groq",
                "name": "Groq",
                "model": cls.GROQ_MODEL,
                "configured": bool(cls.GROQ_API_KEY),
                "free_tier_note": "Free fast LPU inference (no card). Strict RPM/TPM/RPD caps apply per model.",
                "key_url": "https://console.groq.com/keys",
            },
            {
                "id": "openrouter",
                "name": "OpenRouter (:free)",
                "model": cls.OPENROUTER_MODEL,
                "configured": bool(cls.OPENROUTER_API_KEY),
                "free_tier_note": "Free rotating :free models via one key (no card). Daily request limits apply.",
                "key_url": "https://openrouter.ai/keys",
            },
        ]


settings = Settings()
