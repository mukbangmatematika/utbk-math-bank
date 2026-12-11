"""Dashboard analytics summary endpoint backed by real database aggregates."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.category import Category
from app.models.document import SourceDocument, SourceFile
from app.models.question import ModifiedQuestion, OriginalQuestion
from app.models.system import ExportDocument
from app.schemas.dashboard import (
    DashboardSummaryOut,
    RecentExportItem,
    RecentUploadItem,
    SectionCount,
    YearCount,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryOut)
def get_dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummaryOut:
    """Aggregate live KPI counts, breakdowns, and recent activity from the database."""
    total_original = (
        db.scalar(
            select(func.count(OriginalQuestion.id)).where(
                OriginalQuestion.deleted_at.is_(None),
                OriginalQuestion.is_archived.is_(False),
            )
        )
        or 0
    )
    total_approved = (
        db.scalar(
            select(func.count(OriginalQuestion.id)).where(
                OriginalQuestion.deleted_at.is_(None),
                OriginalQuestion.is_archived.is_(False),
                OriginalQuestion.status == "approved",
            )
        )
        or 0
    )
    pending_reviews = (
        db.scalar(
            select(func.count(OriginalQuestion.id)).where(
                OriginalQuestion.deleted_at.is_(None),
                OriginalQuestion.is_archived.is_(False),
                OriginalQuestion.status == "pending_review",
            )
        )
        or 0
    )
    needs_correction = (
        db.scalar(
            select(func.count(OriginalQuestion.id)).where(
                OriginalQuestion.deleted_at.is_(None),
                OriginalQuestion.is_archived.is_(False),
                OriginalQuestion.status == "needs_correction",
            )
        )
        or 0
    )
    total_modified = (
        db.scalar(
            select(func.count(ModifiedQuestion.id)).where(
                ModifiedQuestion.deleted_at.is_(None),
                ModifiedQuestion.is_archived.is_(False),
            )
        )
        or 0
    )
    total_source_docs = (
        db.scalar(
            select(func.count(SourceDocument.id)).where(SourceDocument.deleted_at.is_(None))
        )
        or 0
    )
    pages_pending_ocr = (
        db.scalar(
            select(func.count(SourceFile.id))
            .join(SourceDocument, SourceFile.document_id == SourceDocument.id)
            .where(
                SourceDocument.deleted_at.is_(None),
                SourceFile.extraction_status == "pending_ocr",
                SourceFile.file_role.in_(["page_image", "original_image"]),
            )
        )
        or 0
    )

    section_rows = db.execute(
        select(Category.id, Category.name, func.count(OriginalQuestion.id))
        .outerjoin(
            OriginalQuestion,
            (OriginalQuestion.category_id == Category.id)
            & (OriginalQuestion.deleted_at.is_(None))
            & (OriginalQuestion.is_archived.is_(False)),
        )
        .where(Category.is_active.is_(True))
        .group_by(Category.id, Category.name, Category.sort_order)
        .order_by(Category.sort_order.asc())
    ).all()

    year_rows = db.execute(
        select(OriginalQuestion.year, func.count(OriginalQuestion.id))
        .where(
            OriginalQuestion.deleted_at.is_(None),
            OriginalQuestion.is_archived.is_(False),
        )
        .group_by(OriginalQuestion.year)
        .order_by(OriginalQuestion.year.desc())
    ).all()

    recent_docs = db.scalars(
        select(SourceDocument)
        .where(SourceDocument.deleted_at.is_(None))
        .order_by(SourceDocument.created_at.desc())
        .limit(6)
    ).all()

    recent_exports = db.scalars(
        select(ExportDocument)
        .where(ExportDocument.deleted_at.is_(None))
        .order_by(ExportDocument.created_at.desc())
        .limit(6)
    ).all()

    return DashboardSummaryOut(
        total_original_questions=total_original,
        total_approved_questions=total_approved,
        pending_reviews=pending_reviews,
        needs_correction=needs_correction,
        total_modified_questions=total_modified,
        total_source_documents=total_source_docs,
        total_source_pages_pending_ocr=pages_pending_ocr,
        questions_by_section=[
            SectionCount(category_id=row[0], category_name=row[1], count=row[2])
            for row in section_rows
        ],
        questions_by_year=[YearCount(year=row[0], count=row[1]) for row in year_rows],
        recent_uploads=[
            RecentUploadItem(
                id=doc.id,
                title=doc.title,
                source_type=doc.source_type,
                total_pages=doc.total_pages,
                upload_status=doc.upload_status,
                year=doc.year,
                created_at=doc.created_at,
            )
            for doc in recent_docs
        ],
        recent_exports=[
            RecentExportItem(
                id=exp.id,
                title=exp.title,
                module_type=exp.module_type,
                compile_status=exp.compile_status,
                created_at=exp.created_at,
            )
            for exp in recent_exports
        ],
    )
