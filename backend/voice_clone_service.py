"""Consent-based reference audio upload & free open-source voice cloning (Gradio / HF Spaces)."""

from __future__ import annotations

import logging
import mimetypes
import re
import uuid
from pathlib import Path
from typing import Any

from werkzeug.datastructures import FileStorage

from backend.voice_service import clean_text_for_speech
from config.settings import settings

logger = logging.getLogger(__name__)

_VOICE_FILE_RE = re.compile(r"^voice_ref_[a-f0-9]{16,32}\.(wav|mp3|m4a|ogg|webm|flac)$")

_EXT_TO_MIME = {
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "ogg": "audio/ogg",
    "webm": "audio/webm",
    "flac": "audio/flac",
}


def _voices_dir() -> Path:
    path = settings.UPLOAD_FOLDER / "voices"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _detect_audio_format(data: bytes, declared_ext: str) -> str | None:
    """Verify uploaded bytes match a supported real audio container signature."""
    if len(data) < 12:
        return None
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if data.startswith(b"ID3"):
        return "mp3"
    # Raw MPEG audio frame sync (11 set bits)
    if data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:
        return "mp3"
    if data.startswith(b"OggS"):
        return "ogg"
    if data.startswith(b"fLaC"):
        return "flac"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    if data[4:8] == b"ftyp":
        return "m4a"
    # Allow fallback only if declared extension is allowed and bytes look binary
    if declared_ext in settings.ALLOWED_AUDIO_EXTENSIONS and b"\x00" in data[:1024]:
        return declared_ext
    return None


def resolve_ref_audio_path(ref_url: str) -> Path | None:
    """Safely map a stored `/static/uploads/voices/...` URL to a local file path."""
    if not ref_url or "/static/uploads/voices/" not in ref_url:
        return None
    filename = ref_url.rsplit("/", 1)[-1].split("?", 1)[0]
    if not _VOICE_FILE_RE.match(filename):
        return None
    target = (_voices_dir() / filename).resolve()
    if target.parent != _voices_dir().resolve() or not target.exists():
        return None
    return target


def remove_voice_reference(previous_url: str) -> None:
    target = resolve_ref_audio_path(previous_url)
    if target is None:
        return
    try:
        target.unlink()
    except OSError as exc:
        logger.warning("Could not remove old voice reference %s: %s", target.name, exc)


def save_voice_reference(
    file_storage: FileStorage,
    *,
    previous_url: str = "",
    consent_confirmed: bool = False,
) -> dict[str, Any]:
    """Validate and store a consent-confirmed WAV/MP3/M4A/OGG/WEBM/FLAC reference clip."""
    if not consent_confirmed:
        raise ValueError(
            "Explicit consent confirmation is required before uploading a reference voice clip."
        )
    if file_storage is None or not file_storage.filename:
        raise ValueError("Please select a WAV, MP3, M4A, OGG, WEBM, or FLAC audio file.")

    original_name = Path(file_storage.filename).name[:120]
    ext = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    if ext not in settings.ALLOWED_AUDIO_EXTENSIONS:
        raise ValueError(
            "Unsupported audio format. Upload a WAV, MP3, M4A, OGG, WEBM, or FLAC file."
        )

    max_bytes = settings.MAX_AUDIO_MB * 1024 * 1024
    raw = file_storage.read(max_bytes + 1)
    if not raw:
        raise ValueError("The uploaded audio file is empty.")
    if len(raw) > max_bytes:
        raise ValueError(f"Audio file exceeds the {settings.MAX_AUDIO_MB} MB limit.")

    detected = _detect_audio_format(raw, ext)
    if not detected:
        raise ValueError(
            "File content does not look like a valid audio file. "
            "Do not rename unrelated files or change extensions without converting."
        )

    filename = f"voice_ref_{uuid.uuid4().hex[:24]}.{detected}"
    target = _voices_dir() / filename
    target.write_bytes(raw)

    remove_voice_reference(previous_url)

    note = ""
    if ext == "wav" and detected == "mp3":
        note = "Note: This file is actually MP3-encoded audio, so it was saved cleanly as .mp3 (no manual rename needed)."
    elif ext != detected:
        note = f"Note: Detected actual container format as .{detected} and stored it accurately."

    return {
        "voice_ref_url": f"/static/uploads/voices/{filename}",
        "voice_ref_name": original_name,
        "format": detected,
        "size_bytes": len(raw),
        "mime_type": _EXT_TO_MIME.get(detected, "application/octet-stream"),
        "note": note,
        "consent_notice": "Reference stored strictly for consent-based synthesis. Do not impersonate real people without permission.",
    }


def _detect_engine() -> str:
    configured = (settings.VOICE_CLONE_ENGINE or "auto").lower()
    if configured in ("chatterbox", "f5tts"):
        return configured
    space = (settings.VOICE_CLONE_SPACE or "").lower()
    if "f5" in space:
        return "f5tts"
    return "chatterbox"


def _extract_audio_bytes(result: Any) -> tuple[bytes, str]:
    """Read audio file path returned by gradio_client into raw bytes."""
    path_str = ""
    if isinstance(result, str):
        path_str = result
    elif isinstance(result, (list, tuple)) and result:
        first = result[0]
        if isinstance(first, str):
            path_str = first
        elif isinstance(first, dict):
            path_str = str(first.get("path") or first.get("url") or "")
    elif isinstance(result, dict):
        path_str = str(result.get("path") or result.get("url") or "")

    if not path_str:
        raise RuntimeError("Voice cloning Space did not return an audio file.")

    p = Path(path_str)
    if not p.exists():
        raise RuntimeError("Generated cloned audio file could not be read from temporary path.")

    data = p.read_bytes()
    mime, _ = mimetypes.guess_type(str(p))
    if not mime:
        mime = "audio/wav" if p.suffix.lower() == ".wav" else "audio/mpeg"
    return data, mime


def synthesize_cloned_speech(
    text: str,
    ref_audio_path: Path,
    *,
    ref_text: str = "",
    speed: float = 1.0,
) -> tuple[bytes, str]:
    """Call a free open-source Gradio / Hugging Face voice-cloning Space."""
    if not settings.ENABLE_VOICE_CLONE:
        raise RuntimeError("Voice cloning is disabled on this server.")
    if not ref_audio_path or not ref_audio_path.exists():
        raise RuntimeError("No reference audio clip uploaded yet. Upload a clip in Voice Studio.")

    spoken = clean_text_for_speech(text)[:480]  # Keep chunks concise for ZeroGPU timeouts
    if not spoken:
        raise ValueError("No speakable text provided.")

    try:
        from gradio_client import Client, handle_file  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "gradio_client is not installed. Run `pip install -r requirements.txt` to enable free Gradio voice cloning."
        ) from exc

    space = settings.VOICE_CLONE_SPACE
    engine = _detect_engine()
    kwargs: dict[str, Any] = {}
    if settings.HF_TOKEN:
        kwargs["token"] = settings.HF_TOKEN

    try:
        client = Client(space, **kwargs)
        if engine == "f5tts":
            result = client.predict(
                ref_audio=handle_file(str(ref_audio_path)),
                ref_text=(ref_text or "").strip(),
                gen_text=spoken,
                remove_silence=True,
                api_name="/predict",
            )
        else:
            # Default: ResembleAI/Chatterbox-Multilingual-TTS
            result = client.predict(
                text_input=spoken,
                language_id=settings.VOICE_CLONE_LANG or "en",
                audio_prompt_path_input=handle_file(str(ref_audio_path)),
                api_name="/generate_tts_audio",
            )
        return _extract_audio_bytes(result)
    except Exception as exc:
        logger.warning("Free voice cloning call failed (%s): %s", space, exc)
        raise RuntimeError(
            f"Free voice-cloning Space ({space}) is busy, rate-limited, or unavailable right now. "
            "Falling back to standard free neural voice."
        ) from exc
