import logging
import uuid
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.dependencies import CurrentUser, Database
from app.core.config import get_settings
from app.models import Asset, Project
from app.schemas.assets import AssetResponse, AssetUpdate
from app.storage import resolve_storage_path

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/assets", tags=["assets"])

FORMATS = {
    ".png": ("image", "image/png"),
    ".jpg": ("image", "image/jpeg"),
    ".jpeg": ("image", "image/jpeg"),
    ".gif": ("image", "image/gif"),
    ".webp": ("image", "image/webp"),
    ".mp3": ("audio", "audio/mpeg"),
    ".wav": ("audio", "audio/wav"),
    ".m4a": ("audio", "audio/mp4"),
    ".ogg": ("audio", "audio/ogg"),
    ".mp4": ("video", "video/mp4"),
    ".mov": ("video", "video/quicktime"),
    ".webm": ("video", "video/webm"),
    ".txt": ("text", "text/plain"),
}
CHUNK_SIZE = 1024 * 1024


def validate_header(extension: str, header: bytes) -> bool:
    if extension == ".png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    if extension in {".jpg", ".jpeg"}:
        return header.startswith(b"\xff\xd8\xff")
    if extension == ".gif":
        return header.startswith((b"GIF87a", b"GIF89a"))
    if extension == ".webp":
        return header.startswith(b"RIFF") and header[8:12] == b"WEBP"
    if extension == ".wav":
        return header.startswith(b"RIFF") and header[8:12] == b"WAVE"
    if extension == ".mp3":
        return header.startswith(b"ID3") or (len(header) > 1 and header[0] == 0xFF and header[1] & 0xE0 == 0xE0)
    if extension in {".m4a", ".mp4", ".mov"}:
        return len(header) >= 12 and header[4:8] == b"ftyp"
    if extension == ".ogg":
        return header.startswith(b"OggS")
    if extension == ".webm":
        return header.startswith(b"\x1aE\xdf\xa3")
    return False


@router.post("/upload", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
async def upload_asset(
    db: Database,
    user: CurrentUser,
    file: UploadFile = File(...),
    project_id: UUID | None = Form(default=None),
):
    settings = get_settings()
    original_name = Path((file.filename or "upload").replace("\\", "/")).name
    original_name = "".join(character for character in original_name if ord(character) >= 32)[:255] or "upload"
    extension = Path(original_name).suffix.lower()
    format_info = FORMATS.get(extension)
    if format_info is None:
        raise HTTPException(status_code=415, detail="This file format is not supported")

    if project_id is not None:
        owns_project = db.scalar(
            select(Project.id).where(Project.id == project_id, Project.user_id == user.id)
        )
        if owns_project is None:
            raise HTTPException(status_code=404, detail="Project not found")

    file_type, expected_mime = format_info
    header = await file.read(32)
    if not validate_header(extension, header):
        raise HTTPException(status_code=415, detail="The uploaded file content does not match its extension")

    relative_path = Path(str(user.id)) / f"{uuid.uuid4().hex}{extension}"
    destination = resolve_storage_path(relative_path.as_posix())
    destination.parent.mkdir(parents=True, exist_ok=True)
    total_size = len(header)
    try:
        with destination.open("xb") as output:
            output.write(header)
            while chunk := await file.read(CHUNK_SIZE):
                total_size += len(chunk)
                if total_size > settings.max_upload_size:
                    raise HTTPException(status_code=413, detail="File exceeds the upload size limit")
                output.write(chunk)
        asset = Asset(
            user_id=user.id,
            project_id=project_id,
            filename=destination.name,
            original_filename=original_name,
            file_type=file_type,
            mime_type=expected_mime,
            file_size=total_size,
            storage_path=relative_path.as_posix(),
            asset_metadata={"provider": "upload"},
        )
        db.add(asset)
        db.commit()
        db.refresh(asset)
        return asset
    except Exception:
        db.rollback()
        destination.unlink(missing_ok=True)
        raise
    finally:
        await file.close()


@router.get("", response_model=list[AssetResponse])
def list_assets(
    db: Database,
    user: CurrentUser,
    file_type: str | None = Query(default=None, pattern="^(image|audio|video|text)$"),
    project_id: UUID | None = None,
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    query = select(Asset).where(Asset.user_id == user.id).order_by(Asset.created_at.desc())
    if file_type:
        query = query.where(Asset.file_type == file_type)
    if project_id:
        query = query.where(Asset.project_id == project_id)
    if search:
        query = query.where(Asset.original_filename.ilike(f"%{search}%"))
    return db.scalars(query.offset(offset).limit(limit)).all()


@router.get("/{asset_id}", response_model=AssetResponse)
def get_asset(asset_id: UUID, db: Database, user: CurrentUser):
    asset = db.scalar(select(Asset).where(Asset.id == asset_id, Asset.user_id == user.id))
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    return asset


@router.get("/{asset_id}/download")
def download_asset(asset_id: UUID, db: Database, user: CurrentUser):
    asset = db.scalar(select(Asset).where(Asset.id == asset_id, Asset.user_id == user.id))
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    path = resolve_storage_path(asset.storage_path)
    if not path.is_file():
        logger.error("Stored asset file is missing for asset id %s", asset.id)
        raise HTTPException(status_code=404, detail="Asset file not found")
    return FileResponse(
        path,
        media_type=asset.mime_type,
        filename=asset.original_filename,
        content_disposition_type="attachment",
    )


@router.get("/{asset_id}/preview")
def preview_asset(asset_id: UUID, db: Database, user: CurrentUser):
    asset = db.scalar(select(Asset).where(Asset.id == asset_id, Asset.user_id == user.id))
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    path = resolve_storage_path(asset.storage_path)
    if not path.is_file():
        logger.error("Stored asset file is missing for asset id %s", asset.id)
        raise HTTPException(status_code=404, detail="Asset file not found")
    return FileResponse(
        path,
        media_type=asset.mime_type,
        filename=asset.original_filename,
        content_disposition_type="inline",
    )


@router.patch("/{asset_id}", response_model=AssetResponse)
def update_asset(asset_id: UUID, payload: AssetUpdate, db: Database, user: CurrentUser):
    asset = db.scalar(select(Asset).where(Asset.id == asset_id, Asset.user_id == user.id))
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")

    changes = payload.model_dump(exclude_unset=True)
    if "project_id" in changes and changes["project_id"] is not None:
        owns_project = db.scalar(
            select(Project.id).where(Project.id == changes["project_id"], Project.user_id == user.id)
        )
        if owns_project is None:
            raise HTTPException(status_code=404, detail="Project not found")
    for key, value in changes.items():
        setattr(asset, key, value)
    db.commit()
    db.refresh(asset)
    return asset


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(asset_id: UUID, db: Database, user: CurrentUser):
    asset = db.scalar(select(Asset).where(Asset.id == asset_id, Asset.user_id == user.id))
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    path = resolve_storage_path(asset.storage_path)
    db.delete(asset)
    db.commit()
    if path.is_file():
        path.unlink()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
