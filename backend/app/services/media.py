from datetime import UTC, datetime, timedelta
from pathlib import PurePosixPath
from urllib.parse import quote
import re

from app.core.config import get_settings

DEFAULT_STORAGE_BUCKET = "issue-evidence"


def sanitize_file_name(file_name: str) -> str:
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", file_name.strip()).strip("-")
    return safe_name or "upload.bin"


def build_report_session_storage_path(session_id: str, file_name: str) -> str:
    safe_name = sanitize_file_name(file_name)
    return str(PurePosixPath("report-sessions") / session_id / safe_name)


def build_issue_media_storage_url(storage_bucket: str, storage_path: str) -> str:
    settings = get_settings()
    encoded_path = quote(storage_path, safe="/")
    if settings.supabase_url:
        return f"{settings.supabase_url.rstrip('/')}/storage/v1/object/public/{storage_bucket}/{encoded_path}"
    return f"https://storage.local/{storage_bucket}/{encoded_path}"


def build_upload_url(storage_bucket: str, storage_path: str) -> tuple[str, datetime]:
    expires_at = datetime.now(tz=UTC) + timedelta(minutes=10)
    encoded_path = quote(storage_path, safe="/")
    settings = get_settings()
    if settings.supabase_url:
        return f"{settings.supabase_url.rstrip('/')}/storage/v1/object/{storage_bucket}/{encoded_path}", expires_at
    return f"https://storage.local/upload/{storage_bucket}/{encoded_path}", expires_at
