"""Local file cache, SHA-256 hashing, and thumbnail generation service."""

import hashlib
from pathlib import Path
import re
import uuid

from PIL import Image

from app.core.config import get_settings

THUMBNAIL_MAX_SIZE = (480, 480)


def sanitize_filename(filename: str) -> str:
    """Strip unsafe path characters and normalize a filename."""
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or f"file_{uuid.uuid4().hex[:8]}"


def compute_sha256(data: bytes) -> str:
    """Return hex SHA-256 digest for deduplication and OCR caching."""
    return hashlib.sha256(data).hexdigest()


class LocalStorageService:
    """Manages local original files, extracted PDF pages, and UI thumbnails."""

    def __init__(self, base_dir: Path | None = None) -> None:
        settings = get_settings()
        self.base_dir = (base_dir or settings.storage_path).resolve()
        self.originals_dir = self.base_dir / "originals"
        self.pages_dir = self.base_dir / "pages"
        self.thumbnails_dir = self.base_dir / "thumbnails"
        for directory in (self.originals_dir, self.pages_dir, self.thumbnails_dir):
            directory.mkdir(parents=True, exist_ok=True)

    def save_bytes(self, subdir: str, document_id: uuid.UUID, filename: str, content: bytes) -> Path:
        """Persist bytes safely inside a document-scoped subdirectory."""
        target_dir = (self.base_dir / subdir / str(document_id)).resolve()
        if not str(target_dir).startswith(str(self.base_dir)):
            raise ValueError("Invalid storage target path.")
        target_dir.mkdir(parents=True, exist_ok=True)

        safe_name = sanitize_filename(filename)
        target_path = target_dir / safe_name
        # Never silently overwrite an existing original file with different content
        if target_path.exists() and target_path.read_bytes() != content:
            stem = target_path.stem
            suffix = target_path.suffix
            target_path = target_dir / f"{stem}_{uuid.uuid4().hex[:6]}{suffix}"
        target_path.write_bytes(content)
        return target_path

    def create_thumbnail(self, source_image_path: Path, document_id: uuid.UUID, thumb_name: str) -> Path | None:
        """Generate a lightweight PNG thumbnail for fast UI previews."""
        thumb_dir = (self.thumbnails_dir / str(document_id)).resolve()
        thumb_dir.mkdir(parents=True, exist_ok=True)
        thumb_path = thumb_dir / f"{Path(thumb_name).stem}_thumb.png"

        with Image.open(source_image_path) as img:
            rgb = img.convert("RGB")
            rgb.thumbnail(THUMBNAIL_MAX_SIZE, Image.Resampling.LANCZOS)
            rgb.save(thumb_path, format="PNG", optimize=True)
        return thumb_path

    def resolve_safe_path(self, stored_path: str) -> Path:
        """Resolve a stored path, re-anchor cross-OS storage subpaths, and verify it stays inside base_dir."""
        normalized = (stored_path or "").replace("\\", "/").strip()
        if not normalized:
            raise PermissionError("Empty storage path is forbidden.")

        parts = [p for p in normalized.split("/") if p]
        if ".." in parts:
            raise PermissionError("Path traversal outside storage directory is forbidden.")

        candidate = Path(stored_path).resolve()
        if candidate.is_relative_to(self.base_dir):
            return candidate

        storage_subdirs = {
            "originals",
            "pages",
            "thumbnails",
            "figures",
            "exports",
            "backups",
            "utbk_assets",
        }
        for idx in range(len(parts) - 1, -1, -1):
            if parts[idx] in storage_subdirs and (len(parts) - idx) >= 2:
                rel = Path(*parts[idx:])
                reanchored = (self.base_dir / rel).resolve()
                if reanchored.is_relative_to(self.base_dir):
                    return reanchored

        raise PermissionError("Access outside storage directory is forbidden.")
