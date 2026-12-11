"""Section 2 API routes: LaTeX Document Builder, MiKTeX PDF Compilation, and Exported Documents Archive."""

from datetime import datetime, timezone
from pathlib import Path
import re
import shutil
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.question import ModifiedQuestion, OriginalQuestion
from app.models.system import ExportDocument, ExportDocumentItem
from app.schemas.exporter import (
    BuildDocumentRequest,
    ExportDocumentOut,
    ExportSelectionItem,
    PreviewTexResponse,
)
from app.services.exporter.module_renderer import (
    ModuleQuestionEntry,
    ModuleRenderConfig,
    render_module_latex,
)
from app.services.exporter.pdf_compiler import compile_latex_to_pdf, find_latex_compiler
from app.services.storage.cloud_cache import ensure_export_file_local
from app.services.storage.gdrive import GoogleDriveService
from app.services.storage.local_store import LocalStorageService

router = APIRouter(prefix="/exports", tags=["LaTeX Document Builder & Exports"])


def _resolve_entries(
    db: Session, items: list[ExportSelectionItem]
) -> list[ModuleQuestionEntry]:
    orig_ids = [it.question_id for it in items if it.question_source == "original"]
    mod_ids = [it.question_id for it in items if it.question_source == "modified"]

    orig_map = (
        {
            q.id: q
            for q in db.scalars(
                select(OriginalQuestion).where(OriginalQuestion.id.in_(orig_ids))
            ).all()
        }
        if orig_ids
        else {}
    )
    mod_map = (
        {
            q.id: q
            for q in db.scalars(
                select(ModifiedQuestion).where(ModifiedQuestion.id.in_(mod_ids))
            ).all()
        }
        if mod_ids
        else {}
    )

    entries: list[ModuleQuestionEntry] = []
    for it in items:
        if it.question_source == "original":
            q = orig_map.get(it.question_id)
            if not q:
                raise HTTPException(
                    status_code=404, detail=f"Original question {it.question_id} not found."
                )
            entries.append(
                ModuleQuestionEntry(
                    question_code=q.question_code,
                    question_source="original",
                    question_latex=q.question_latex,
                    options_json=q.options_json,
                    correct_answer=q.correct_answer,
                    solution_latex=q.solution_latex,
                    year=q.year,
                    topic=q.topic,
                    custom_number=it.custom_number,
                )
            )
        else:
            q = mod_map.get(it.question_id)
            if not q:
                raise HTTPException(
                    status_code=404, detail=f"Modified question {it.question_id} not found."
                )
            entries.append(
                ModuleQuestionEntry(
                    question_code=q.question_code,
                    question_source="modified",
                    question_latex=q.question_latex,
                    options_json=q.options_json,
                    correct_answer=q.correct_answer,
                    solution_latex=q.solution_latex,
                    year=None,
                    topic=q.topic,
                    custom_number=it.custom_number,
                )
            )
    return entries


def _build_render_config(payload: BuildDocumentRequest, storage_base: Path) -> ModuleRenderConfig:
    return ModuleRenderConfig(
        title=payload.title,
        subtitle=payload.subtitle,
        author=payload.author,
        institution=payload.institution,
        module_type=payload.module_type,
        output_mode=payload.output_mode,
        include_cover=payload.include_cover,
        header_left=payload.header_left,
        header_right=payload.header_right,
        footer_left=payload.footer_left,
        footer_right=payload.footer_right,
        start_number=payload.start_number,
        include_tikz=payload.include_tikz,
        instructions=payload.instructions,
        graphics_base_dir=storage_base,
        compiler=payload.preferred_compiler,
    )


def _to_export_out(doc: ExportDocument) -> ExportDocumentOut:
    out = ExportDocumentOut.model_validate(doc)
    local_store = LocalStorageService()
    tex_exists = False
    if doc.tex_local_path:
        try:
            tex_exists = local_store.resolve_safe_path(doc.tex_local_path).exists()
        except Exception:
            tex_exists = False
    pdf_exists = False
    if doc.pdf_local_path:
        try:
            pdf_exists = local_store.resolve_safe_path(doc.pdf_local_path).exists()
        except Exception:
            pdf_exists = False
    out.has_tex = bool(tex_exists or doc.tex_gdrive_file_id)
    out.has_pdf = bool(pdf_exists or doc.pdf_gdrive_file_id)
    if isinstance(doc.config_json, dict):
        out.compile_log = doc.config_json.get("compile_log")
    return out


@router.get("/compiler-status")
def get_latex_compiler_status() -> dict:
    """Detect whether pdflatex or xelatex is installed locally for PDF compilation."""
    name, path = find_latex_compiler("pdflatex")
    return {
        "available": bool(path),
        "compiler_name": name,
        "compiler_path": path,
    }


@router.post("/preview-tex", response_model=PreviewTexResponse)
def preview_module_tex(
    payload: BuildDocumentRequest, db: Session = Depends(get_db)
) -> PreviewTexResponse:
    """Generate live LaTeX source preview without saving to disk or compiling."""
    local_store = LocalStorageService()
    entries = _resolve_entries(db, payload.items)
    cfg = _build_render_config(payload, local_store.base_dir)
    tex = render_module_latex(entries, cfg)
    return PreviewTexResponse(latex_source=tex, item_count=len(entries))


@router.post("/build", response_model=ExportDocumentOut, status_code=201)
def build_and_compile_document(
    payload: BuildDocumentRequest, db: Session = Depends(get_db)
) -> ExportDocumentOut:
    """Save .tex module, optionally compile to PDF via MiKTeX/TeX Live, and archive in DB (+ Drive if connected)."""
    local_store = LocalStorageService()
    entries = _resolve_entries(db, payload.items)
    cfg = _build_render_config(payload, local_store.base_dir)
    tex_source = render_module_latex(entries, cfg)

    export_doc = ExportDocument(
        title=payload.title.strip(),
        module_type=payload.module_type,
        output_mode=payload.output_mode,
        config_json={
            "subtitle": payload.subtitle,
            "author": payload.author,
            "institution": payload.institution,
            "include_cover": payload.include_cover,
            "header_left": payload.header_left,
            "header_right": payload.header_right,
            "footer_left": payload.footer_left,
            "footer_right": payload.footer_right,
            "start_number": payload.start_number,
            "include_tikz": payload.include_tikz,
            "preferred_compiler": payload.preferred_compiler,
        },
        compile_status="draft",
    )
    db.add(export_doc)
    db.flush()

    for idx, it in enumerate(payload.items, start=1):
        db.add(
            ExportDocumentItem(
                export_document_id=export_doc.id,
                question_source=it.question_source,
                question_id=it.question_id,
                sort_order=idx,
                custom_number=it.custom_number,
            )
        )

    slug = re.sub(r"[^a-z0-9]+", "_", payload.title.lower()).strip("_") or "utbk_module"
    job_name = f"{slug}_{payload.output_mode}"
    export_dir = (local_store.base_dir / "exports" / str(export_doc.id)).resolve()
    export_dir.mkdir(parents=True, exist_ok=True)
    tex_path = export_dir / f"{job_name}.tex"
    tex_path.write_text(tex_source, encoding="utf-8")
    export_doc.tex_local_path = str(tex_path)

    cfg_meta = dict(export_doc.config_json or {})
    if payload.compile_pdf:
        res = compile_latex_to_pdf(
            tex_source=tex_source,
            output_dir=export_dir,
            job_name=job_name,
            preferred_compiler=payload.preferred_compiler,
        )
        cfg_meta["compiler_used"] = res.compiler_used
        cfg_meta["compile_log"] = res.log_excerpt
        if res.success and res.pdf_path:
            export_doc.pdf_local_path = str(res.pdf_path)
            export_doc.compile_status = "compiled"
        else:
            export_doc.compile_status = "compile_failed"
    else:
        export_doc.compile_status = "tex_only"

    export_doc.config_json = cfg_meta

    # Optional automatic Drive sync if authenticated
    gdrive = GoogleDriveService(db=db)
    g_status = gdrive.get_status()
    if g_status.enabled and g_status.authenticated:
        try:
            tex_up = gdrive.upload_file(tex_path, "application/x-tex", subfolder="03_Exported_Modules")
            export_doc.tex_gdrive_file_id = tex_up["file_id"]
            if export_doc.pdf_local_path and Path(export_doc.pdf_local_path).exists():
                pdf_up = gdrive.upload_file(
                    Path(export_doc.pdf_local_path), "application/pdf", subfolder="03_Exported_Modules"
                )
                export_doc.pdf_gdrive_file_id = pdf_up["file_id"]
        except Exception:
            pass

    db.commit()
    reloaded = db.scalar(
        select(ExportDocument)
        .options(selectinload(ExportDocument.items))
        .where(ExportDocument.id == export_doc.id)
        .execution_options(populate_existing=True)
    )
    return _to_export_out(reloaded)


@router.get("", response_model=list[ExportDocumentOut])
def list_exports(limit: int = 50, db: Session = Depends(get_db)) -> list[ExportDocumentOut]:
    """List active (non-trashed) exported LaTeX & PDF modules."""
    rows = db.scalars(
        select(ExportDocument)
        .options(selectinload(ExportDocument.items))
        .where(ExportDocument.deleted_at.is_(None))
        .order_by(ExportDocument.created_at.desc())
        .limit(min(limit, 200))
    ).all()
    return [_to_export_out(r) for r in rows]


@router.get("/{export_id}/download")
def download_export_artifact(
    export_id: uuid.UUID, format: str = "pdf", db: Session = Depends(get_db)
) -> FileResponse:
    """Download the generated .tex or .pdf artifact (recovering from Google Drive if needed)."""
    doc = db.get(ExportDocument, export_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Exported document not found.")

    local_store = LocalStorageService()
    if format == "tex":
        if not doc.tex_local_path and not doc.tex_gdrive_file_id:
            raise HTTPException(status_code=404, detail="LaTeX file not available.")
        resolved = ensure_export_file_local(doc, "tex", local_store, db=db)
        if not resolved or not resolved.exists():
            raise HTTPException(status_code=404, detail="LaTeX file missing on disk.")
        return FileResponse(path=resolved, media_type="application/x-tex", filename=resolved.name)

    if not doc.pdf_local_path and not doc.pdf_gdrive_file_id:
        raise HTTPException(status_code=404, detail="PDF file not compiled for this document.")
    resolved = ensure_export_file_local(doc, "pdf", local_store, db=db)
    if not resolved or not resolved.exists():
        raise HTTPException(status_code=404, detail="PDF file missing on disk.")
    return FileResponse(path=resolved, media_type="application/pdf", filename=resolved.name)


@router.delete("/{export_id}", status_code=204)
def delete_export(export_id: uuid.UUID, db: Session = Depends(get_db)) -> None:
    """Move an exported document to Recycle Bin (soft delete, files kept until Admin purge)."""
    doc = db.get(ExportDocument, export_id)
    if not doc or doc.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Exported document not found.")
    doc.deleted_at = datetime.now(timezone.utc)
    db.commit()
