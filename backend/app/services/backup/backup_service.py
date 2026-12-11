"""Full database + file backup/restore in a vendor-independent ZIP format.

Backup ZIP layout:
    manifest.json                      metadata, table counts, format version
    README.txt                         human-readable explanation
    database/<table>.json              every row of every table (UUIDs/datetimes as strings)
    latex/original_utbk_questions_approved.tex
    latex/modified_utbk_questions_approved.tex
    storage/...                        original scans, PDF pages, cropped figures, exports

Absolute local paths are stored as "{{STORAGE}}/relative/path" so a backup can be
restored on another computer or a future cloud server.
"""

from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import re
import shutil
from typing import Any
import uuid
import zipfile

from sqlalchemy import DateTime, Uuid, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base
import app.models  # noqa: F401 - ensure all tables are registered
from app.models.question import ModifiedQuestion, OriginalQuestion
from app.services.library.latex_exporter import render_questions_to_latex
from app.services.storage.local_store import LocalStorageService

logger = logging.getLogger("utbk.backup")

APP_ID = "utbk-math-bank"
BACKUP_FORMAT_VERSION = 1
STORAGE_TOKEN = "{{STORAGE}}/"
BACKUP_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+\.zip$")
EXCLUDED_STORAGE_DIRS = {"backups"}

README_TEXT = """UTBK Math Bank - Full Backup
============================

This archive is independent of any AI provider and can be read without the app.

- manifest.json         : backup metadata and row counts per table
- database/*.json       : complete contents of every database table
- latex/*.tex           : approved Original and Modified questions as compilable LaTeX
- storage/              : original scans/PDF pages, cropped figures, exported modules

Original UTBK questions and AI-generated (Modified) questions are stored in
separate tables (original_questions vs modified_questions) and separate .tex files.

Restore: AI Usage & Settings > Backup & Restore, then type RESTORE to confirm.
"""


class BackupError(Exception):
    """Raised for invalid backup files or failed restore operations."""


class BackupService:
    """Creates, lists, validates, and restores full application backups."""

    def __init__(self, local_store: LocalStorageService | None = None) -> None:
        self.local_store = local_store or LocalStorageService()
        self.base_dir = self.local_store.base_dir.resolve()
        self.backups_dir = (self.base_dir / "backups").resolve()
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        self._base_str = str(self.base_dir)

    # ------------------------------------------------------------------ helpers
    def _serialize_value(self, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, uuid.UUID):
            return str(value)
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, str) and value.startswith(self._base_str):
            rel = value[len(self._base_str):].lstrip("\\/").replace("\\", "/")
            return STORAGE_TOKEN + rel
        return value

    def _deserialize_value(self, column: Any, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, str) and value.startswith(STORAGE_TOKEN):
            rel = value[len(STORAGE_TOKEN):]
            return str((self.base_dir / Path(rel)).resolve())
        if isinstance(column.type, Uuid) and isinstance(value, str):
            return uuid.UUID(value)
        if isinstance(column.type, DateTime) and isinstance(value, str):
            return datetime.fromisoformat(value)
        return value

    def resolve_backup_path(self, filename: str) -> Path:
        """Validate a backup filename and return its absolute path (prevents path traversal)."""
        if not BACKUP_NAME_RE.match(filename or ""):
            raise BackupError("Nama file backup tidak valid.")
        path = (self.backups_dir / filename).resolve()
        if path.parent != self.backups_dir:
            raise BackupError("Lokasi file backup tidak valid.")
        if not path.exists():
            raise FileNotFoundError(filename)
        return path

    @staticmethod
    def read_manifest(zip_path: Path) -> dict | None:
        try:
            with zipfile.ZipFile(zip_path) as zf:
                return json.loads(zf.read("manifest.json"))
        except Exception:
            return None

    # ------------------------------------------------------------------ listing
    def list_backups(self) -> list[dict]:
        items: list[dict] = []
        for path in sorted(self.backups_dir.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True):
            manifest = self.read_manifest(path) or {}
            items.append(
                {
                    "filename": path.name,
                    "size_bytes": path.stat().st_size,
                    "created_at": manifest.get("created_at")
                    or datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat(),
                    "label": manifest.get("label"),
                    "include_files": bool(manifest.get("include_files", False)),
                    "file_count": int(manifest.get("file_count", 0)),
                    "table_counts": manifest.get("table_counts", {}),
                    "valid": bool(manifest),
                }
            )
        return items

    # ------------------------------------------------------------------ create
    def create_backup(self, db: Session, include_files: bool = True, label: str | None = None) -> dict:
        """Write a complete backup ZIP into storage/backups and return its summary."""
        alembic_revision = None
        try:
            alembic_revision = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
        except Exception:
            db.rollback()

        now = datetime.now(timezone.utc)
        safe_label = re.sub(r"[^a-z0-9]+", "_", (label or "").lower()).strip("_")[:40]
        filename = f"utbk_backup_{now:%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:6]}"
        if safe_label:
            filename += f"_{safe_label}"
        filename += ".zip"
        target = self.backups_dir / filename
        partial = self.backups_dir / f"{filename}.partial"

        table_counts: dict[str, int] = {}
        file_count = 0
        try:
            with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as zf:
                for table in Base.metadata.sorted_tables:
                    rows = db.execute(select(table)).mappings().all()
                    data = [{key: self._serialize_value(val) for key, val in row.items()} for row in rows]
                    table_counts[table.name] = len(data)
                    zf.writestr(
                        f"database/{table.name}.json",
                        json.dumps(data, ensure_ascii=False, indent=1),
                    )

                originals = list(
                    db.scalars(
                        select(OriginalQuestion)
                        .where(OriginalQuestion.status == "approved")
                        .order_by(OriginalQuestion.year, OriginalQuestion.created_at)
                    ).all()
                )
                if originals:
                    zf.writestr(
                        "latex/original_utbk_questions_approved.tex",
                        render_questions_to_latex(
                            originals,
                            title="Original UTBK Questions (Approved) - Backup",
                            include_answers=True,
                            include_solutions=True,
                        ),
                    )

                modified = list(
                    db.scalars(
                        select(ModifiedQuestion)
                        .where(ModifiedQuestion.status == "approved")
                        .order_by(ModifiedQuestion.created_at)
                    ).all()
                )
                if modified:
                    zf.writestr(
                        "latex/modified_utbk_questions_approved.tex",
                        render_questions_to_latex(
                            modified,  # type: ignore[arg-type]
                            title="MODIFIED UTBK QUESTIONS (AI-Generated, Approved) - Backup",
                            include_answers=True,
                            include_solutions=True,
                        ),
                    )

                if include_files:
                    for path in sorted(self.base_dir.rglob("*")):
                        if not path.is_file():
                            continue
                        rel = path.relative_to(self.base_dir)
                        if rel.parts and rel.parts[0] in EXCLUDED_STORAGE_DIRS:
                            continue
                        zf.write(path, f"storage/{rel.as_posix()}")
                        file_count += 1

                manifest = {
                    "app": APP_ID,
                    "format_version": BACKUP_FORMAT_VERSION,
                    "created_at": now.isoformat(),
                    "label": label,
                    "database_dialect": "postgresql" if get_settings().is_postgres else "sqlite",
                    "alembic_revision": alembic_revision,
                    "include_files": include_files,
                    "file_count": file_count,
                    "table_counts": table_counts,
                }
                zf.writestr("manifest.json", json.dumps(manifest, indent=2))
                zf.writestr("README.txt", README_TEXT)
            partial.replace(target)
        except Exception:
            partial.unlink(missing_ok=True)
            logger.exception("Backup creation failed")
            raise

        logger.info("Backup created: %s (%d files, tables=%s)", filename, file_count, table_counts)
        return {
            "filename": filename,
            "size_bytes": target.stat().st_size,
            "created_at": now.isoformat(),
            "label": label,
            "include_files": include_files,
            "file_count": file_count,
            "table_counts": table_counts,
            "valid": True,
        }

    # ------------------------------------------------------------------ restore
    def restore_backup(
        self,
        db: Session,
        zip_path: Path,
        restore_files: bool = True,
        create_safety_backup: bool = True,
    ) -> dict:
        """Replace all database contents with the backup (atomic), then restore files.

        A safety backup of the current database is always created first, so a restore
        can itself be undone.
        """
        if not zipfile.is_zipfile(zip_path):
            raise BackupError("File bukan arsip ZIP yang valid.")

        with zipfile.ZipFile(zip_path) as zf:
            names = set(zf.namelist())
            if "manifest.json" not in names:
                raise BackupError("manifest.json tidak ditemukan — ini bukan file backup UTBK Math Bank.")
            manifest = json.loads(zf.read("manifest.json"))
            if manifest.get("app") != APP_ID:
                raise BackupError("File backup berasal dari aplikasi lain.")
            if int(manifest.get("format_version", 0)) > BACKUP_FORMAT_VERSION:
                raise BackupError("Format backup lebih baru dari versi aplikasi ini.")

            table_data: dict[str, list[dict]] = {}
            for table in Base.metadata.sorted_tables:
                member = f"database/{table.name}.json"
                table_data[table.name] = json.loads(zf.read(member)) if member in names else []

            safety_backup = None
            if create_safety_backup:
                safety_backup = self.create_backup(db, include_files=False, label="pre_restore_safety")["filename"]

            restored_counts: dict[str, int] = {}
            try:
                conn = db.connection()
                for table in reversed(Base.metadata.sorted_tables):
                    conn.execute(table.delete())
                for table in Base.metadata.sorted_tables:
                    columns = {col.name: col for col in table.columns}
                    rows = [
                        {key: self._deserialize_value(columns[key], val) for key, val in raw.items() if key in columns}
                        for raw in table_data[table.name]
                    ]
                    if rows:
                        conn.execute(table.insert(), rows)
                    restored_counts[table.name] = len(rows)
                db.commit()
            except Exception as exc:
                db.rollback()
                logger.exception("Restore failed for %s — rolled back", zip_path.name)
                raise BackupError(f"Restore database gagal dan dibatalkan (rollback): {exc}") from exc
            db.expire_all()

            files_restored = 0
            if restore_files:
                base_prefix = self._base_str + os.sep
                for member in zf.infolist():
                    if member.is_dir() or not member.filename.startswith("storage/"):
                        continue
                    rel = member.filename[len("storage/"):]
                    if not rel or rel.split("/")[0] in EXCLUDED_STORAGE_DIRS:
                        continue
                    dest = (self.base_dir / rel).resolve()
                    if not str(dest).startswith(base_prefix):
                        logger.warning("Skipped unsafe path in backup: %s", member.filename)
                        continue
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(member) as src, open(dest, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    files_restored += 1

        logger.info("Restore completed from %s (files=%d)", zip_path.name, files_restored)
        return {
            "source_backup": zip_path.name,
            "restored_counts": restored_counts,
            "files_restored": files_restored,
            "safety_backup": safety_backup,
        }
