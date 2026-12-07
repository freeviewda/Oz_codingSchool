from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status

BASE_DIR = Path(__file__).resolve().parent.parent.parent
MEDIA_DIR = BASE_DIR / "media"
XRAY_SUBDIR = "xrays"

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_XRAY_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10MB
CHUNK_SIZE = 1024 * 1024  # 1MB


async def save_xray_image(
    upload_file: UploadFile,
    media_dir: Optional[Path] = None,
) -> str:
    """업로드된 X-Ray 이미지를 검증하고 로컬 media/xrays/에 저장한 뒤 URL 경로를 반환합니다."""
    target_media_dir = media_dir or MEDIA_DIR

    filename = upload_file.filename or ""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="지원하지 않는 이미지 파일 형식입니다. (.jpg, .jpeg, .png, .webp만 허용)",
        )

    content_type = (upload_file.content_type or "").lower()
    if not content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="이미지 파일(image/*)만 업로드할 수 있습니다.",
        )

    xray_dir = target_media_dir / XRAY_SUBDIR
    xray_dir.mkdir(parents=True, exist_ok=True)

    saved_name = f"{uuid4().hex}{ext}"
    saved_path = xray_dir / saved_name

    total_bytes = 0
    try:
        with saved_path.open("wb") as buffer:
            while True:
                chunk = await upload_file.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_XRAY_FILE_SIZE_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="이미지 파일 크기는 최대 10MB까지 허용됩니다.",
                    )
                buffer.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="빈 파일은 업로드할 수 없습니다.",
            )
    except Exception:
        saved_path.unlink(missing_ok=True)
        raise

    return f"/media/{XRAY_SUBDIR}/{saved_name}"


def resolve_media_path(
    image_url: Optional[str],
    media_dir: Optional[Path] = None,
) -> Optional[Path]:
    """'/media/...' URL을 로컬 media 디렉터리 내부의 안전한 파일 경로로 변환합니다."""
    if not image_url or not image_url.startswith("/media/"):
        return None

    target_media_dir = (media_dir or MEDIA_DIR).resolve()
    relative_path = image_url.removeprefix("/media/").lstrip("/")
    if not relative_path:
        return None

    candidate = (target_media_dir / relative_path).resolve()
    if not candidate.is_relative_to(target_media_dir):
        return None
    return candidate


def delete_media_file(
    image_url: Optional[str],
    media_dir: Optional[Path] = None,
) -> bool:
    """로컬 media 디렉터리에 저장된 이미지 파일을 안전하게 삭제합니다."""
    file_path = resolve_media_path(image_url, media_dir=media_dir)
    if file_path is None or not file_path.is_file():
        return False

    try:
        file_path.unlink(missing_ok=True)
        return True
    except OSError:
        return False
