"""File validation for uploaded documents and images."""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from config import MEDIA_CONFIG

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
DOC_EXTENSIONS = {".pdf", ".docx", ".txt"}


@dataclass(frozen=True)
class MediaValidationResult:
    ok: bool
    kind: str
    message: str
    size_bytes: int


def validate_upload(filename: str, data: bytes) -> MediaValidationResult:
    """Validate file extension, size, and basic readability without touching disk."""
    ext = Path(filename or "").suffix.lower()
    allowed = tuple(MEDIA_CONFIG["allowed_extensions"])  # type: ignore[arg-type]
    if ext not in allowed:
        return MediaValidationResult(
            ok=False,
            kind="unknown",
            message=f"Unsupported file type '{ext}'. Allowed: {', '.join(allowed)}.",
            size_bytes=len(data or b""),
        )

    if not data:
        return MediaValidationResult(
            ok=False,
            kind=ext.lstrip("."),
            message="File is empty or unreadable.",
            size_bytes=0,
        )

    max_bytes = int(MEDIA_CONFIG["max_file_bytes"])  # type: ignore[arg-type]
    if len(data) > max_bytes:
        return MediaValidationResult(
            ok=False,
            kind=ext.lstrip("."),
            message=f"File exceeds maximum allowed size ({max_bytes // (1024 * 1024)} MB).",
            size_bytes=len(data),
        )

    if ext in IMAGE_EXTENSIONS:
        try:
            with Image.open(io.BytesIO(data)) as img:
                img.verify()
            with Image.open(io.BytesIO(data)) as img:
                width, height = img.size
        except (UnidentifiedImageError, OSError, ValueError):
            return MediaValidationResult(
                ok=False,
                kind="image",
                message="Image file is corrupted or unreadable.",
                size_bytes=len(data),
            )
        min_w = int(MEDIA_CONFIG["min_image_width"])  # type: ignore[arg-type]
        min_h = int(MEDIA_CONFIG["min_image_height"])  # type: ignore[arg-type]
        if width < min_w or height < min_h:
            return MediaValidationResult(
                ok=False,
                kind="image",
                message=f"Image resolution ({width}x{height}) is too low and may be unreadable.",
                size_bytes=len(data),
            )
        return MediaValidationResult(
            ok=True,
            kind="image",
            message="Valid image",
            size_bytes=len(data),
        )

    if ext == ".pdf" and not data.lstrip().startswith(b"%PDF"):
        return MediaValidationResult(
            ok=False,
            kind="pdf",
            message="Invalid or unreadable PDF header.",
            size_bytes=len(data),
        )

    return MediaValidationResult(
        ok=True,
        kind=ext.lstrip("."),
        message="Valid document",
        size_bytes=len(data),
    )
