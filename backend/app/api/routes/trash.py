"""Recycle Bin API routes: list trashed items, restore (Admin & Coworker), and permanent purge (Admin-only)."""

from pathlib import Path
import shutil
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.security import require_admin, require_user
from app.models.document import SourceDocument
from app.models.question import ModifiedQuestion, OriginalQuestion
from app.models.system import ExportDocument
from app.models.user import User
from app.services.activity import record_activity
from app.services.storage.local_store import LocalStorageService

router = APIRouter(prefix="/trash", tags=["Recycle Bin"])

TrashItemType = Literal["document", "original_question", "modified_question", "export"]


def _cleanup_document_files(doc: SourceDocument, local_store: LocalStorageService) -> None:
    for f in doc.files:
        for path_str in (f.local_path, f.thumbnail_path):
            if not path_str:
                continue
            try:
                p = local_store.resolve_safe_path(path_str)
                if p.exists():
                    p.unlink()
            except PermissionError:
                pass


def _cleanup_export_files(doc: ExportDocument, local_store: LocalStorageService) -> None:
    export_dir = (local_store.base_dir / "exports" / str(doc.id)).resolve()
    if str(export_dir).startswith(str(local_store.base_dir)) and export_dir.exists():
        shutil.rmtree(export_dir, ignore_errors=True)


@router.get("")
def list_trash(db: Session = Depends(get_db)) -> dict:
    """List all soft-deleted documents, original questions, modified questions, and exports."""
    docs = list(
        db.scalars(
            select(SourceDocument)
            .where(SourceDocument.deleted_at.is_not(None))
            .order_by(SourceDocument.deleted_at.desc())
        ).all()
    )
    origs = list(
        db.scalars(
            select(OriginalQuestion)
            .where(OriginalQuestion.deleted_at.is_not(None))
            .order_by(OriginalQuestion.deleted_at.desc())
        ).all()
    )
    mods = list(
        db.scalars(
            select(ModifiedQuestion)
            .where(ModifiedQuestion.deleted_at.is_not(None))
            .order_by(ModifiedQuestion.deleted_at.desc())
        ).all()
    )
    exps = list(
        db.scalars(
            select(ExportDocument)
            .where(ExportDocument.deleted_at.is_not(None))
            .order_by(ExportDocument.deleted_at.desc())
        ).all()
    )

    counts = {
        "documents": len(docs),
        "original_questions": len(origs),
        "modified_questions": len(mods),
        "exports": len(exps),
        "total": len(docs) + len(origs) + len(mods) + len(exps),
    }

    return {
        "counts": counts,
        "documents": [
            {
                "id": str(d.id),
                "title": d.title,
                "source_type": d.source_type,
                "total_pages": d.total_pages,
                "year": d.year,
                "deleted_at": d.deleted_at.isoformat() if d.deleted_at else None,
            }
            for d in docs
        ],
        "original_questions": [
            {
                "id": str(q.id),
                "question_code": q.question_code,
                "question_number": q.question_number,
                "topic": q.topic,
                "subtopic": q.subtopic,
                "year": q.year,
                "status": q.status,
                "question_latex": q.question_latex,
                "deleted_at": q.deleted_at.isoformat() if q.deleted_at else None,
            }
            for q in origs
        ],
        "modified_questions": [
            {
                "id": str(m.id),
                "question_code": m.question_code,
                "topic": m.topic,
                "subtopic": m.subtopic,
                "status": m.status,
                "question_latex": m.question_latex,
                "deleted_at": m.deleted_at.isoformat() if m.deleted_at else None,
            }
            for m in mods
        ],
        "exports": [
            {
                "id": str(e.id),
                "title": e.title,
                "module_type": e.module_type,
                "output_mode": e.output_mode,
                "compile_status": e.compile_status,
                "deleted_at": e.deleted_at.isoformat() if e.deleted_at else None,
            }
            for e in exps
        ],
    }


@router.post("/{item_type}/{item_id}/restore")
def restore_trash_item(
    item_type: TrashItemType,
    item_id: uuid.UUID,
    restore_questions: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> dict:
    """Restore a soft-deleted item (and optionally linked questions for a document) from Recycle Bin."""
    if item_type == "document":
        doc = db.get(SourceDocument, item_id)
        if not doc or doc.deleted_at is None:
            raise HTTPException(status_code=404, detail="Trashed document not found.")
        doc.deleted_at = None
        if restore_questions:
            linked = list(
                db.scalars(
                    select(OriginalQuestion).where(
                        OriginalQuestion.source_document_id == item_id,
                        OriginalQuestion.deleted_at.is_not(None),
                    )
                ).all()
            )
            for q in linked:
                q.deleted_at = None
    elif item_type == "original_question":
        q = db.get(OriginalQuestion, item_id)
        if not q or q.deleted_at is None:
            raise HTTPException(status_code=404, detail="Trashed original question not found.")
        q.deleted_at = None
    elif item_type == "modified_question":
        m = db.get(ModifiedQuestion, item_id)
        if not m or m.deleted_at is None:
            raise HTTPException(status_code=404, detail="Trashed modified question not found.")
        m.deleted_at = None
    elif item_type == "export":
        e = db.get(ExportDocument, item_id)
        if not e or e.deleted_at is None:
            raise HTTPException(status_code=404, detail="Trashed export document not found.")
        e.deleted_at = None

    db.commit()
    record_activity(
        db,
        current_user,
        action="restore_trash",
        entity_type="trash",
        entity_id=item_id,
        summary=f"Memulihkan item ({item_type}) dari Recycle Bin",
    )
    return {"restored": True, "item_type": item_type, "id": str(item_id)}


@router.delete("/empty", dependencies=[Depends(require_admin)])
def empty_trash(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """Permanently purge ALL items in Recycle Bin and delete their local disk files (Admin-only)."""
    local_store = LocalStorageService()
    purged = 0

    for q in db.scalars(
        select(OriginalQuestion).where(OriginalQuestion.deleted_at.is_not(None))
    ).all():
        db.delete(q)
        purged += 1

    for m in db.scalars(
        select(ModifiedQuestion).where(ModifiedQuestion.deleted_at.is_not(None))
    ).all():
        db.delete(m)
        purged += 1

    for e in db.scalars(
        select(ExportDocument).where(ExportDocument.deleted_at.is_not(None))
    ).all():
        _cleanup_export_files(e, local_store)
        db.delete(e)
        purged += 1

    for d in db.scalars(
        select(SourceDocument)
        .options(selectinload(SourceDocument.files))
        .where(SourceDocument.deleted_at.is_not(None))
    ).all():
        _cleanup_document_files(d, local_store)
        db.delete(d)
        purged += 1

    db.commit()
    record_activity(
        db,
        current_user,
        action="empty_trash",
        entity_type="trash",
        summary=f"Mengosongkan Recycle Bin ({purged} item permanen)",
    )
    return {"purged_count": purged}


@router.delete("/{item_type}/{item_id}", status_code=204, dependencies=[Depends(require_admin)])
def purge_trash_item(
    item_type: TrashItemType,
    item_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> None:
    """Permanently delete a single item from Recycle Bin and clean up its disk files (Admin-only)."""
    local_store = LocalStorageService()
    if item_type == "document":
        doc = db.scalar(
            select(SourceDocument)
            .options(selectinload(SourceDocument.files))
            .where(SourceDocument.id == item_id)
        )
        if not doc or doc.deleted_at is None:
            raise HTTPException(status_code=404, detail="Trashed document not found.")
        _cleanup_document_files(doc, local_store)
        db.delete(doc)
    elif item_type == "original_question":
        q = db.get(OriginalQuestion, item_id)
        if not q or q.deleted_at is None:
            raise HTTPException(status_code=404, detail="Trashed original question not found.")
        db.delete(q)
    elif item_type == "modified_question":
        m = db.get(ModifiedQuestion, item_id)
        if not m or m.deleted_at is None:
            raise HTTPException(status_code=404, detail="Trashed modified question not found.")
        db.delete(m)
    elif item_type == "export":
        e = db.get(ExportDocument, item_id)
        if not e or e.deleted_at is None:
            raise HTTPException(status_code=404, detail="Trashed export document not found.")
        _cleanup_export_files(e, local_store)
        db.delete(e)

    db.commit()
    record_activity(
        db,
        current_user,
        action="purge_trash",
        entity_type="trash",
        entity_id=item_id,
        summary=f"Menghapus permanen {item_type} dari Recycle Bin",
    )
