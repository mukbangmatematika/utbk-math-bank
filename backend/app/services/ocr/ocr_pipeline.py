"""Mathematical OCR orchestration pipeline with hash caching, cost guards, and quota resilience."""

import hashlib
from pathlib import Path
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.document import SourceDocument, SourceFile
from app.models.ocr import OCRCache, OCRJob
from app.models.question import OriginalQuestion, QuestionImage, QuestionVersion
from app.models.system import AIUsageLog
from app.services.ai.base import (
    ExtractedQuestionItem,
    ProviderNotConfiguredError,
    QuotaExhaustedError,
    VisionAIProvider,
    VisionOCRResponse,
)
from app.services.ai.pricing import (
    calculate_token_cost_usd,
    check_budget_allows,
    estimate_ocr_batch_cost,
)
from app.services.ai.registry import get_vision_provider, resolve_ocr_model_name
from app.services.ocr.diagram_cropper import DiagramCropperService
from app.services.ocr.prompts import (
    OCR_PROMPT_VERSION,
    UTBK_MATH_OCR_SYSTEM_PROMPT,
    build_ocr_user_prompt,
)
from app.services.storage.cloud_cache import ensure_question_image_local, ensure_source_file_local
from app.services.storage.gdrive import GoogleDriveService
from app.services.storage.local_store import LocalStorageService


def _compute_group_hash(files: list[SourceFile]) -> str:
    joined = "|".join(f.sha256_hash for f in files)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def _generate_question_code(year: int | None, category_slug: str | None) -> str:
    yr = str(year or "XXXX")
    sec = (category_slug or "MAT")[:4].upper().replace("-", "")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"UTBK-{yr}-{sec}-{suffix}"


class OCRPipelineService:
    """Coordinates cost estimation, cached vision OCR, diagram cropping, and pending-review storage."""

    def __init__(
        self,
        provider: VisionAIProvider | None = None,
        local_store: LocalStorageService | None = None,
    ) -> None:
        self.provider = provider or get_vision_provider()
        self.local_store = local_store or LocalStorageService()
        self.cropper = DiagramCropperService(self.local_store)

    def _maybe_upload_figure_to_drive(
        self, db: Session, question_id: uuid.UUID, fig_label: str, fig_path: Path
    ) -> str | None:
        try:
            gdrive = GoogleDriveService(db=db)
            status = gdrive.get_status()
            if not (status.enabled and status.authenticated):
                return None
            uploaded = gdrive.upload_file(
                local_path=fig_path,
                mime_type="image/png",
                subfolder="02_Extracted_Figures",
                target_name=f"{question_id}_{fig_label}_{fig_path.name}",
            )
            return uploaded.get("file_id")
        except Exception:
            return None

    def _load_target_files(self, db: Session, file_ids: list[uuid.UUID]) -> list[SourceFile]:
        if not file_ids:
            raise HTTPException(status_code=400, detail="Select at least one source page/image.")
        files = list(db.scalars(select(SourceFile).where(SourceFile.id.in_(file_ids))).all())
        by_id = {f.id: f for f in files}
        ordered: list[SourceFile] = []
        for fid in file_ids:
            sf = by_id.get(fid)
            if not sf:
                raise HTTPException(status_code=404, detail=f"Source file {fid} not found.")
            if sf.file_role == "original_pdf":
                raise HTTPException(
                    status_code=400,
                    detail="Cannot run Vision OCR directly on raw PDF container; select extracted page images.",
                )
            ordered.append(sf)
        return ordered

    def estimate_job(
        self,
        db: Session,
        file_ids: list[uuid.UUID],
        mode: str = "per_page",
        model_tier: str = "economical",
        explicit_model: str | None = None,
    ) -> dict:
        """Compute cache hits, uncached API units, token/cost estimate, and budget check."""
        files = self._load_target_files(db, file_ids)
        model_name = resolve_ocr_model_name(db, tier=model_tier, explicit_model=explicit_model)

        groups = [files] if mode == "multi_image_single_question" else [[f] for f in files]
        cached_units = 0
        uncached_images = 0
        uncached_units = 0

        for grp in groups:
            grp_hash = _compute_group_hash(grp)
            cached = db.scalar(
                select(OCRCache).where(
                    OCRCache.content_hash == grp_hash,
                    OCRCache.model_name == model_name,
                    OCRCache.prompt_version == OCR_PROMPT_VERSION,
                )
            )
            if cached:
                cached_units += 1
            else:
                uncached_units += 1
                uncached_images += len(grp)

        est = estimate_ocr_batch_cost(model_name, uncached_images, uncached_units)
        allowed, current_spend, monthly_limit = check_budget_allows(
            db, float(est["estimated_cost_usd"])
        )

        return {
            "mode": mode,
            "model_name": model_name,
            "total_files": len(files),
            "total_units": len(groups),
            "cached_units": cached_units,
            "uncached_units": uncached_units,
            "estimated_input_tokens": est["estimated_input_tokens"],
            "estimated_output_tokens": est["estimated_output_tokens"],
            "estimated_cost_usd": est["estimated_cost_usd"],
            "current_monthly_spend_usd": current_spend,
            "monthly_budget_usd": monthly_limit,
            "within_budget": allowed,
        }

    def _persist_extracted_questions(
        self,
        db: Session,
        group_files: list[SourceFile],
        image_paths: list[Path],
        extracted_items: list[ExtractedQuestionItem],
        raw_payload: dict,
        model_name: str,
    ) -> list[OriginalQuestion]:
        primary_doc = db.get(SourceDocument, group_files[0].document_id)
        categories_by_slug = {c.slug: c for c in db.scalars(select(Category)).all()}
        saved_questions: list[OriginalQuestion] = []

        for item in extracted_items:
            matched_cat = categories_by_slug.get(item.suggested_category_slug or "")
            category_id = matched_cat.id if matched_cat else (primary_doc.category_id if primary_doc else None)
            cat_slug = matched_cat.slug if matched_cat else None

            question = OriginalQuestion(
                question_code=_generate_question_code(primary_doc.year if primary_doc else None, cat_slug),
                source_document_id=primary_doc.id if primary_doc else None,
                category_id=category_id,
                year=primary_doc.year if primary_doc else None,
                subject="Matematika",
                topic=item.suggested_topic,
                subtopic=item.suggested_subtopic,
                question_number=item.question_number,
                question_type=item.question_type or "mcq_5",
                question_latex=item.question_latex,
                options_json=item.options or {},
                difficulty=item.suggested_difficulty or "medium",
                status="pending_review",  # NEVER auto-approve OCR output
                has_diagram=bool(item.diagrams),
                ocr_confidence=item.confidence,
                ocr_model_used=model_name,
                raw_ai_response=raw_payload,
            )
            db.add(question)
            db.flush()

            updated_latex, saved_figs = self.cropper.crop_and_attach(
                question_id=question.id,
                image_paths=image_paths,
                diagrams=item.diagrams,
                question_latex=question.question_latex,
            )
            question.question_latex = updated_latex

            sort_idx = 0
            for sf in group_files:
                db.add(
                    QuestionImage(
                        question_id=question.id,
                        source_file_id=sf.id,
                        image_role="source_scan",
                        figure_label=f"page_{sf.page_number}",
                        local_path=sf.local_path,
                        gdrive_file_id=sf.gdrive_file_id,
                        sort_order=sort_idx,
                    )
                )
                sort_idx += 1

            for fig_label, fig_path in saved_figs:
                fig_drive_id = self._maybe_upload_figure_to_drive(
                    db=db, question_id=question.id, fig_label=fig_label, fig_path=fig_path
                )
                db.add(
                    QuestionImage(
                        question_id=question.id,
                        source_file_id=group_files[0].id,
                        image_role="extracted_diagram",
                        figure_label=fig_label,
                        local_path=str(fig_path),
                        gdrive_file_id=fig_drive_id,
                        sort_order=sort_idx,
                    )
                )
                sort_idx += 1

            db.add(
                QuestionVersion(
                    question_id=question.id,
                    version_number=1,
                    snapshot_json={
                        "question_latex": question.question_latex,
                        "options_json": question.options_json,
                        "status": question.status,
                        "topic": question.topic,
                    },
                    change_note=f"Initial OCR extraction via {model_name}",
                )
            )
            saved_questions.append(question)

        return saved_questions

    def run_ocr_job(
        self,
        db: Session,
        file_ids: list[uuid.UUID],
        mode: str = "per_page",
        model_tier: str = "economical",
        explicit_model: str | None = None,
        bypass_cache: bool = False,
    ) -> OCRJob:
        """Execute OCR for selected pages or a multi-image question group."""
        files = self._load_target_files(db, file_ids)
        model_name = resolve_ocr_model_name(db, tier=model_tier, explicit_model=explicit_model)

        estimate = self.estimate_job(
            db, file_ids=file_ids, mode=mode, model_tier=model_tier, explicit_model=explicit_model
        )
        if not estimate["within_budget"]:
            raise HTTPException(
                status_code=402,
                detail=(
                    f"Monthly AI budget limit (${estimate['monthly_budget_usd']:.2f}) would be exceeded "
                    f"(current spend: ${estimate['current_monthly_spend_usd']:.4f})."
                ),
            )

        groups = [files] if mode == "multi_image_single_question" else [[f] for f in files]
        job = OCRJob(
            document_id=files[0].document_id,
            mode=mode,
            model_name=model_name,
            status="processing",
            total_units=len(groups),
            processed_units=0,
            extracted_questions_count=0,
            estimated_cost_usd=float(estimate["estimated_cost_usd"]),
            actual_cost_usd=0.0,
            source_file_ids_json=[str(f.id) for f in files],
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        for grp in groups:
            for sf in grp:
                sf.extraction_status = "ocr_processing"
                sf.ocr_error = None
            db.commit()

            image_paths = [
                ensure_source_file_local(db, sf, self.local_store, thumbnail=False)
                or self.local_store.resolve_safe_path(sf.local_path)
                for sf in grp
            ]
            grp_hash = _compute_group_hash(grp)

            cached_row = None
            if not bypass_cache:
                cached_row = db.scalar(
                    select(OCRCache).where(
                        OCRCache.content_hash == grp_hash,
                        OCRCache.model_name == model_name,
                        OCRCache.prompt_version == OCR_PROMPT_VERSION,
                    )
                )

            try:
                if cached_row:
                    raw_payload = cached_row.response_json
                    items = [
                        ExtractedQuestionItem(
                            question_number=q.get("question_number"),
                            question_latex=q.get("question_latex", ""),
                            options=q.get("options") or {},
                            question_type=q.get("question_type") or "mcq_5",
                            suggested_category_slug=q.get("suggested_category_slug"),
                            suggested_topic=q.get("suggested_topic"),
                            suggested_subtopic=q.get("suggested_subtopic"),
                            suggested_difficulty=q.get("suggested_difficulty") or "medium",
                            confidence=float(q.get("confidence") or 0.9),
                        )
                        for q in (raw_payload.get("questions") or [])
                    ]
                    # Re-hydrate diagram metadata if present in cached payload
                    from app.services.ai.base import ExtractedDiagramRegion

                    for item, raw_q in zip(items, raw_payload.get("questions") or []):
                        item.diagrams = [
                            ExtractedDiagramRegion(
                                figure_label=d.get("figure_label", f"fig_{i+1}"),
                                image_index=int(d.get("image_index", 0)),
                                box_2d=[int(v) for v in (d.get("box_2d") or [])],
                                caption=d.get("caption"),
                            )
                            for i, d in enumerate(raw_q.get("diagrams") or [])
                        ]
                else:
                    user_prompt = build_ocr_user_prompt(mode=mode, num_images=len(image_paths))
                    ocr_res: VisionOCRResponse = self.provider.extract_questions_from_images(
                        image_paths=image_paths,
                        system_prompt=UTBK_MATH_OCR_SYSTEM_PROMPT,
                        user_prompt=user_prompt,
                        model_name=model_name,
                    )
                    cost_usd = calculate_token_cost_usd(
                        model_name, ocr_res.input_tokens, ocr_res.output_tokens
                    )
                    db.add(
                        AIUsageLog(
                            task_type="ocr",
                            provider=ocr_res.provider_name,
                            model_name=ocr_res.model_name,
                            input_tokens=ocr_res.input_tokens,
                            output_tokens=ocr_res.output_tokens,
                            estimated_cost_usd=cost_usd,
                            status="success",
                        )
                    )
                    db.add(
                        OCRCache(
                            content_hash=grp_hash,
                            model_name=model_name,
                            prompt_version=OCR_PROMPT_VERSION,
                            response_json=ocr_res.raw_payload,
                            input_tokens=ocr_res.input_tokens,
                            output_tokens=ocr_res.output_tokens,
                        )
                    )
                    job.actual_cost_usd = round(job.actual_cost_usd + cost_usd, 6)
                    items = ocr_res.questions
                    raw_payload = ocr_res.raw_payload

                created = self._persist_extracted_questions(
                    db=db,
                    group_files=grp,
                    image_paths=image_paths,
                    extracted_items=items,
                    raw_payload=raw_payload,
                    model_name=model_name,
                )
                for sf in grp:
                    sf.extraction_status = "ocr_done"
                job.processed_units += 1
                job.extracted_questions_count += len(created)
                db.commit()

            except ProviderNotConfiguredError as exc:
                for sf in grp:
                    sf.extraction_status = "pending_ocr"
                job.status = "failed"
                job.error_message = str(exc)
                db.commit()
                raise HTTPException(status_code=400, detail=str(exc)) from exc

            except QuotaExhaustedError as exc:
                for sf in grp:
                    sf.extraction_status = "pending_ocr"
                    sf.ocr_error = "Paused due to API quota exhaustion"
                db.add(
                    AIUsageLog(
                        task_type="ocr",
                        provider=self.provider.provider_name,
                        model_name=model_name,
                        input_tokens=0,
                        output_tokens=0,
                        estimated_cost_usd=0.0,
                        status="quota_exceeded",
                        error_message=str(exc),
                    )
                )
                job.status = "partial_quota_paused"
                job.error_message = str(exc)
                db.commit()
                db.refresh(job)
                return job

            except Exception as exc:
                for sf in grp:
                    sf.extraction_status = "ocr_failed"
                    sf.ocr_error = str(exc)
                db.add(
                    AIUsageLog(
                        task_type="ocr",
                        provider=self.provider.provider_name,
                        model_name=model_name,
                        input_tokens=0,
                        output_tokens=0,
                        estimated_cost_usd=0.0,
                        status="error",
                        error_message=str(exc),
                    )
                )
                job.status = "failed"
                job.error_message = str(exc)
                db.commit()
                db.refresh(job)
                return job

        job.status = "completed"
        db.commit()
        db.refresh(job)
        return job

    def reprocess_question(
        self,
        db: Session,
        question: OriginalQuestion,
        model_tier: str = "high_accuracy",
        explicit_model: str | None = None,
    ) -> OriginalQuestion:
        """Re-run multimodal OCR on a question's original source scan images."""
        scan_images = sorted(
            [img for img in question.images if img.image_role == "source_scan"],
            key=lambda im: im.sort_order,
        )
        if not scan_images:
            raise HTTPException(
                status_code=400,
                detail="This question has no attached source scan images to reprocess.",
            )

        image_paths = [
            ensure_question_image_local(db, img, self.local_store)
            or self.local_store.resolve_safe_path(img.local_path)
            for img in scan_images
        ]
        model_name = resolve_ocr_model_name(db, tier=model_tier, explicit_model=explicit_model)

        est = estimate_ocr_batch_cost(model_name, len(image_paths), 1)
        allowed, current_spend, monthly_limit = check_budget_allows(
            db, float(est["estimated_cost_usd"])
        )
        if not allowed:
            raise HTTPException(
                status_code=402,
                detail=(
                    f"Monthly AI budget limit (${monthly_limit:.2f}) would be exceeded "
                    f"(current spend: ${current_spend:.4f})."
                ),
            )

        mode = "multi_image_single_question" if len(image_paths) > 1 else "per_page"
        user_prompt = build_ocr_user_prompt(mode=mode, num_images=len(image_paths))

        try:
            ocr_res = self.provider.extract_questions_from_images(
                image_paths=image_paths,
                system_prompt=UTBK_MATH_OCR_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                model_name=model_name,
            )
        except ProviderNotConfiguredError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except QuotaExhaustedError as exc:
            db.add(
                AIUsageLog(
                    task_type="reprocess_ocr",
                    provider=self.provider.provider_name,
                    model_name=model_name,
                    input_tokens=0,
                    output_tokens=0,
                    estimated_cost_usd=0.0,
                    status="quota_exceeded",
                    error_message=str(exc),
                )
            )
            db.commit()
            raise HTTPException(status_code=429, detail=str(exc)) from exc

        cost_usd = calculate_token_cost_usd(
            model_name, ocr_res.input_tokens, ocr_res.output_tokens
        )
        db.add(
            AIUsageLog(
                task_type="reprocess_ocr",
                provider=ocr_res.provider_name,
                model_name=ocr_res.model_name,
                input_tokens=ocr_res.input_tokens,
                output_tokens=ocr_res.output_tokens,
                estimated_cost_usd=cost_usd,
                status="success",
            )
        )

        if not ocr_res.questions:
            raise HTTPException(
                status_code=422, detail="OCR reprocess returned zero questions from source images."
            )

        # Pick matching question_number if multiple questions exist on page, else first
        chosen = ocr_res.questions[0]
        if question.question_number:
            for candidate in ocr_res.questions:
                if candidate.question_number == question.question_number:
                    chosen = candidate
                    break

        updated_latex, saved_figs = self.cropper.crop_and_attach(
            question_id=question.id,
            image_paths=image_paths,
            diagrams=chosen.diagrams,
            question_latex=chosen.question_latex,
        )

        if saved_figs:
            # Replace old extracted_diagram records cleanly
            for old_img in list(question.images):
                if old_img.image_role == "extracted_diagram":
                    db.delete(old_img)
            next_order = len(scan_images)
            source_file_id = scan_images[0].source_file_id
            for fig_label, fig_path in saved_figs:
                fig_drive_id = self._maybe_upload_figure_to_drive(
                    db=db, question_id=question.id, fig_label=fig_label, fig_path=fig_path
                )
                db.add(
                    QuestionImage(
                        question_id=question.id,
                        source_file_id=source_file_id,
                        image_role="extracted_diagram",
                        figure_label=fig_label,
                        local_path=str(fig_path),
                        gdrive_file_id=fig_drive_id,
                        sort_order=next_order,
                    )
                )
                next_order += 1

        question.question_latex = updated_latex
        question.options_json = chosen.options or question.options_json
        question.question_type = chosen.question_type or question.question_type
        question.has_diagram = bool(chosen.diagrams) or question.has_diagram
        question.ocr_confidence = chosen.confidence
        question.ocr_model_used = model_name
        question.raw_ai_response = ocr_res.raw_payload
        question.status = "pending_review"

        next_version = max((v.version_number for v in question.versions), default=0) + 1
        db.add(
            QuestionVersion(
                question_id=question.id,
                version_number=next_version,
                snapshot_json={
                    "question_latex": question.question_latex,
                    "options_json": question.options_json,
                    "status": question.status,
                    "topic": question.topic,
                },
                change_note=f"Reprocessed via {model_name}",
            )
        )
        db.commit()
        db.refresh(question)
        return question
