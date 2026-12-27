"""Free neural text-to-speech service via edge-tts with curated multi-style voice catalog."""

from __future__ import annotations

import asyncio
import io
import logging
import re
from typing import Any

from config.settings import settings

logger = logging.getLogger(__name__)

# Curated high-quality neural voices (zero cost via Microsoft Edge Read Aloud endpoint).
VOICE_CATALOG: list[dict[str, str]] = [
    # US English
    {"id": "en-US-AriaNeural", "name": "Aria", "gender": "female", "accent": "US English", "style": "Soft & Friendly", "description": "Warm, expressive, natural companion voice."},
    {"id": "en-US-AvaMultilingualNeural", "name": "Ava", "gender": "female", "accent": "US English", "style": "Conversational", "description": "Fluid, modern voice great for everyday dialogue."},
    {"id": "en-US-JennyNeural", "name": "Jenny", "gender": "female", "accent": "US English", "style": "Professional", "description": "Clear, calm assistant tone ideal for explanations."},
    {"id": "en-US-GuyNeural", "name": "Guy", "gender": "male", "accent": "US English", "style": "Deep & Calm", "description": "Grounded, confident voice suited for tutoring."},
    {"id": "en-US-ChristopherNeural", "name": "Christopher", "gender": "male", "accent": "US English", "style": "Professional", "description": "Crisp, articulate newsreader and coding assistant tone."},
    {"id": "en-US-AndrewMultilingualNeural", "name": "Andrew", "gender": "male", "accent": "US English", "style": "Warm & Friendly", "description": "Natural, relaxed conversational male voice."},
    # UK English
    {"id": "en-GB-SoniaNeural", "name": "Sonia", "gender": "female", "accent": "British English", "style": "Soft & Polished", "description": "Refined British tone with gentle warmth."},
    {"id": "en-GB-LibbyNeural", "name": "Libby", "gender": "female", "accent": "British English", "style": "Friendly", "description": "Bright, approachable British assistant voice."},
    {"id": "en-GB-RyanNeural", "name": "Ryan", "gender": "male", "accent": "British English", "style": "Deep & Professional", "description": "Classic composed British male voice."},
    # Indian English
    {"id": "en-IN-NeerjaNeural", "name": "Neerja", "gender": "female", "accent": "Indian English", "style": "Warm & Clear", "description": "Natural Indian English voice with gentle clarity."},
    {"id": "en-IN-PrabhatNeural", "name": "Prabhat", "gender": "male", "accent": "Indian English", "style": "Professional", "description": "Clear, confident Indian English male voice."},
    # Australian & Canadian & Irish
    {"id": "en-AU-NatashaNeural", "name": "Natasha", "gender": "female", "accent": "Australian English", "style": "Friendly", "description": "Relaxed, upbeat Australian voice."},
    {"id": "en-AU-WilliamNeural", "name": "William", "gender": "male", "accent": "Australian English", "style": "Deep & Calm", "description": "Smooth Australian baritone tone."},
    {"id": "en-CA-ClaraNeural", "name": "Clara", "gender": "female", "accent": "Canadian English", "style": "Soft & Friendly", "description": "Gentle North American conversational tone."},
    {"id": "en-IE-ConnorNeural", "name": "Connor", "gender": "male", "accent": "Irish English", "style": "Warm & Friendly", "description": "Expressive Irish voice with inviting cadence."},
]

ALLOWED_VOICE_IDS = {v["id"] for v in VOICE_CATALOG}


def list_voices() -> list[dict[str, str]]:
    return VOICE_CATALOG


def clean_text_for_speech(text: str) -> str:
    """Strip markdown syntax and code fences so spoken replies sound natural."""
    s = text or ""
    # Replace fenced code blocks with a brief spoken note
    s = re.sub(r"```[\s\S]*?```", " I've included the code block on screen for you. ", s)
    # Inline code
    s = re.sub(r"`([^`]+)`", r"\1", s)
    # Links: [label](url) -> label
    s = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", s)
    # Citation brackets [1]
    s = re.sub(r"\[\d+\]", "", s)
    # Headings, bold, italic, bullet symbols
    s = re.sub(r"[#*_~>]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[: settings.TTS_MAX_CHARS]


def _speed_to_rate(speed: float) -> str:
    clamped = max(0.6, min(1.6, float(speed or 1.0)))
    pct = round((clamped - 1.0) * 100)
    return f"+{pct}%" if pct >= 0 else f"{pct}%"


def _pitch_to_hz(pitch_percent: int | float) -> str:
    clamped = max(-25, min(25, round(float(pitch_percent or 0))))
    return f"+{clamped}Hz" if clamped >= 0 else f"{clamped}Hz"


async def _synthesize_async(text: str, voice_id: str, rate: str, pitch: str) -> bytes:
    import edge_tts  # type: ignore

    communicate = edge_tts.Communicate(text=text, voice=voice_id, rate=rate, pitch=pitch)
    buf = io.BytesIO()
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            buf.write(chunk["data"])
    audio = buf.getvalue()
    if not audio:
        raise RuntimeError("No audio data returned by neural TTS service.")
    return audio


def synthesize_speech(
    text: str,
    voice_id: str = "en-US-AriaNeural",
    speed: float = 1.0,
    pitch: int | float = 0,
) -> tuple[bytes, str]:
    """Generate MP3 speech bytes using edge-tts. Raises RuntimeError if unavailable."""
    if not settings.ENABLE_EDGE_TTS:
        raise RuntimeError("Neural TTS is disabled on this server; use browser voices instead.")

    clean_voice = voice_id if voice_id in ALLOWED_VOICE_IDS else "en-US-AriaNeural"
    spoken = clean_text_for_speech(text)
    if not spoken:
        raise ValueError("No speakable text provided.")

    rate = _speed_to_rate(speed)
    pitch_str = _pitch_to_hz(pitch)

    try:
        audio_bytes = asyncio.run(_synthesize_async(spoken, clean_voice, rate, pitch_str))
        return audio_bytes, "audio/mpeg"
    except ImportError as exc:
        raise RuntimeError("edge-tts package is not installed on this server.") from exc
    except Exception as exc:
        logger.warning("edge-tts synthesis failed (%s): %s", clean_voice, exc)
        raise RuntimeError(
            "Free neural voice service is temporarily unreachable or rate-limited. Falling back to browser voice."
        ) from exc
