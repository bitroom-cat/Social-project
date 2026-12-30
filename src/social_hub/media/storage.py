"""Media inspection & local storage helper."""

import hashlib
import io
import uuid
from datetime import datetime, timezone
from math import gcd
from pathlib import Path

from PIL import Image

from social_hub.config import get_settings
from social_hub.core.schemas import MediaAssetOut


def _compute_aspect_ratio(width: int, height: int) -> str:
    if width <= 0 or height <= 0:
        return "unknown"
    divisor = gcd(width, height)
    return f"{width // divisor}:{height // divisor}"


def inspect_and_store_upload(
    campaign_id: str,
    filename: str,
    content_type: str,
    data: bytes,
) -> MediaAssetOut:
    settings = get_settings()
    asset_id = f"ast_{uuid.uuid4().hex[:10]}"
    safe_name = Path(filename or "upload.bin").name
    ext = Path(safe_name).suffix.lower() or ".bin"
    stored_filename = f"{asset_id}{ext}"

    target_dir = settings.media_path / campaign_id
    target_dir.mkdir(parents=True, exist_ok=True)
    target_file = target_dir / stored_filename
    target_file.write_bytes(data)

    sha256 = hashlib.sha256(data).hexdigest()

    width: int | None = None
    height: int | None = None
    aspect_ratio: str | None = None

    if content_type.startswith("image/"):
        media_kind = "image"
        try:
            with Image.open(io.BytesIO(data)) as img:
                width, height = img.size
                aspect_ratio = _compute_aspect_ratio(width, height)
        except Exception:
            pass
    elif content_type.startswith("video/"):
        media_kind = "video"
    else:
        media_kind = "other"

    return MediaAssetOut(
        asset_id=asset_id,
        filename=safe_name,
        content_type=content_type or "application/octet-stream",
        size_bytes=len(data),
        media_kind=media_kind,
        width=width,
        height=height,
        aspect_ratio=aspect_ratio,
        sha256=sha256,
        url=f"/media/{campaign_id}/{stored_filename}",
        uploaded_at=datetime.now(timezone.utc),
    )
