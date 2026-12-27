"""Secure custom avatar upload, validation, optimization, and lifecycle management."""

from __future__ import annotations

import base64
import io
import logging
import re
import uuid
from pathlib import Path
from typing import Any

from werkzeug.datastructures import FileStorage

from config.settings import settings

logger = logging.getLogger(__name__)

_MAGIC_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpg"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
)


def _detect_format_by_magic(data: bytes) -> str | None:
    for sig, fmt in _MAGIC_SIGNATURES:
        if data.startswith(sig):
            return fmt
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def _is_safe_filename(name: str) -> bool:
    return bool(re.fullmatch(r"avatar_[a-f0-9]{16,32}\.(png|jpg|jpeg|webp|gif)", name))


def _remove_file_if_owned(avatar_url: str) -> None:
    if not avatar_url or "/static/uploads/" not in avatar_url:
        return
    filename = avatar_url.rsplit("/", 1)[-1].split("?", 1)[0]
    if not _is_safe_filename(filename):
        return
    target = (settings.UPLOAD_FOLDER / filename).resolve()
    try:
        if target.parent == settings.UPLOAD_FOLDER.resolve() and target.exists():
            target.unlink()
    except OSError as exc:
        logger.warning("Could not delete old avatar %s: %s", filename, exc)


def save_avatar_upload(file_storage: FileStorage, previous_url: str = "") -> dict[str, Any]:
    """Validate, strip metadata, resize if Pillow is present, and safely persist an avatar image."""
    if file_storage is None or not file_storage.filename:
        raise ValueError("Please select an image file to upload.")

    ext = file_storage.filename.rsplit(".", 1)[-1].lower() if "." in file_storage.filename else ""
    if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("Unsupported file type. Upload a PNG, JPG, JPEG, WEBP, or GIF image.")

    raw = file_storage.read(settings.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if not raw:
        raise ValueError("The uploaded file is empty.")
    if len(raw) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise ValueError(f"Image exceeds the maximum allowed size of {settings.MAX_UPLOAD_MB} MB.")

    detected = _detect_format_by_magic(raw)
    if not detected:
        raise ValueError("File content is not a valid supported image.")

    settings.ensure_directories()
    out_bytes = raw
    out_ext = "jpg" if detected == "jpg" else detected
    mime = f"image/{'jpeg' if out_ext == 'jpg' else out_ext}"

    # Optimize & strip EXIF metadata via Pillow when available (keeps exact facial identity untouched).
    try:
        from PIL import Image, ImageOps  # type: ignore

        with Image.open(io.BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img)
            img.thumbnail((640, 640), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            if detected == "png" or (detected == "webp" and img.mode in ("RGBA", "LA")):
                img.save(buf, format="WEBP" if detected == "webp" else "PNG", optimize=True)
                out_ext = "webp" if detected == "webp" else "png"
                mime = f"image/{out_ext}"
            elif detected == "gif":
                # Keep original GIF frame(s) untouched if small enough
                out_bytes = raw
                buf = None
            else:
                rgb = img.convert("RGB")
                rgb.save(buf, format="JPEG", quality=88, optimize=True)
                out_ext = "jpg"
                mime = "image/jpeg"
            if buf is not None:
                out_bytes = buf.getvalue()
    except ImportError:
        logger.info("Pillow unavailable; storing validated image bytes as-is.")
    except Exception as exc:
        raise ValueError("Could not process image file. Please try another photograph.") from exc

    filename = f"avatar_{uuid.uuid4().hex[:24]}.{out_ext}"
    target_path = Path(settings.UPLOAD_FOLDER) / filename
    target_path.write_bytes(out_bytes)

    _remove_file_if_owned(previous_url)

    # Compact backup data URL for browser localStorage persistence across free-tier restarts (<= 350 KB)
    data_url = ""
    if len(out_bytes) <= 350 * 1024:
        b64 = base64.b64encode(out_bytes).decode("ascii")
        data_url = f"data:{mime};base64,{b64}"

    return {
        "avatar_url": f"/static/uploads/{filename}",
        "backup_data_url": data_url,
        "size_bytes": len(out_bytes),
        "mime_type": mime,
        "identity_note": "Displayed strictly as a visual avatar. MY AI does not claim to be any real person in the image.",
    }


def remove_avatar(previous_url: str) -> None:
    _remove_file_if_owned(previous_url)
