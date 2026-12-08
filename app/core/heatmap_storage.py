import base64
import binascii
from pathlib import Path
from typing import Optional
from uuid import uuid4

from app.core.file_storage import MEDIA_DIR, delete_media_file

HEATMAP_SUBDIR = "heatmaps"
DATA_URL_PREFIX = "data:image/png;base64,"


def save_heatmap_from_data_url(
    data_url: Optional[str],
    media_dir: Optional[Path] = None,
) -> str:
    """워커가 만든 CAM 히트맵(base64 Data-URL)을 media/heatmaps/에 PNG로 저장하고 URL을 반환합니다.

    히트맵이 없거나 형식이 올바르지 않으면 빈 문자열("")을 반환합니다. (요구사항상 히트맵은 선택사항)
    """
    if not data_url or not data_url.startswith(DATA_URL_PREFIX):
        return ""

    try:
        png_bytes = base64.b64decode(data_url.removeprefix(DATA_URL_PREFIX), validate=True)
    except (binascii.Error, ValueError):
        return ""

    heatmap_dir = (media_dir or MEDIA_DIR) / HEATMAP_SUBDIR
    heatmap_dir.mkdir(parents=True, exist_ok=True)

    saved_name = f"{uuid4().hex}.png"
    (heatmap_dir / saved_name).write_bytes(png_bytes)
    return f"/media/{HEATMAP_SUBDIR}/{saved_name}"


def delete_heatmap(heatmap_url: Optional[str], media_dir: Optional[Path] = None) -> bool:
    """저장된 히트맵 파일을 삭제합니다. (DB 저장 실패 시 롤백용)"""
    return delete_media_file(heatmap_url, media_dir=media_dir)