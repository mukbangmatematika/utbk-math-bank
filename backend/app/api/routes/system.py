"""System health routes: error log viewer and file/data integrity check (Phase 7)."""

from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.logging_config import get_log_file_path, tail_log
from app.models.document import SourceFile
from app.models.question import (
    ModifiedQuestion,
    ModifiedQuestionReference,
    OriginalQuestion,
    QuestionImage,
)

router = APIRouter(prefix="/system", tags=["System Health"])


@router.get("/logs")
def get_error_logs(lines: int = 200, level: str | None = None) -> dict:
    """Return the most recent application log lines (optionally only WARNING/ERROR)."""
    log_file = get_log_file_path(get_settings().storage_path)
    entries = tail_log(log_file, lines=lines * 5 if level else lines)
    if level:
        wanted = level.upper()
        keep = {"ERROR"} if wanted == "ERROR" else {"WARNING", "ERROR", "CRITICAL"}
        filtered: list[str] = []
        include_continuation = False
        for line in entries:
            parts = line.split(" | ")
            if len(parts) >= 3:
                include_continuation = parts[1].strip() in keep
                if include_continuation:
                    filtered.append(line)
            elif include_continuation:
                filtered.append(line)  # traceback lines
        entries = filtered[-lines:]
    return {"log_file": str(log_file), "lines": entries}


@router.get("/integrity")
def check_integrity(db: Session = Depends(get_db)) -> dict:
    """Verify that every referenced original file still exists and provenance links are intact."""
    source_files = db.scalars(select(SourceFile)).all()
    missing_sources = [
        {"id": str(sf.id), "filename": sf.original_filename, "path": sf.local_path}
        for sf in source_files
        if not Path(sf.local_path).exists()
    ]

    question_images = db.scalars(select(QuestionImage)).all()
    missing_images = [
        {
            "id": str(img.id),
            "question_id": str(img.question_id),
            "role": img.image_role,
            "path": img.local_path,
        }
        for img in question_images
        if not Path(img.local_path).exists()
    ]

    questions_with_images = select(QuestionImage.question_id).distinct()
    originals_without_scan = (
        db.scalar(
            select(func.count(OriginalQuestion.id)).where(
                OriginalQuestion.id.not_in(questions_with_images)
            )
        )
        or 0
    )

    modified_with_refs = select(ModifiedQuestionReference.modified_question_id).distinct()
    modified_without_provenance = (
        db.scalar(
            select(func.count(ModifiedQuestion.id)).where(ModifiedQuestion.id.not_in(modified_with_refs))
        )
        or 0
    )

    issues = len(missing_sources) + len(missing_images)
    return {
        "status": "ok" if issues == 0 else "issues_found",
        "checked_source_files": len(source_files),
        "missing_source_files": missing_sources[:50],
        "missing_source_files_count": len(missing_sources),
        "checked_question_images": len(question_images),
        "missing_question_images": missing_images[:50],
        "missing_question_images_count": len(missing_images),
        "original_questions_without_source_scan": originals_without_scan,
        "modified_questions_without_provenance": modified_without_provenance,
    }
