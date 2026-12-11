"""Phase 2 tests: Mathematical OCR pipeline, caching, multi-image grouping, diagram cropping, and cost/quota guards."""

import io
from pathlib import Path

from PIL import Image

from app.api.routes.ocr import get_ocr_pipeline
from app.services.ai.base import (
    ExtractedDiagramRegion,
    ExtractedQuestionItem,
    QuotaExhaustedError,
    VisionAIProvider,
    VisionOCRResponse,
)
from app.services.ocr.ocr_pipeline import OCRPipelineService


def _make_png(color: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", (500, 400), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class _StubVisionProvider(VisionAIProvider):
    provider_name = "stub-gemini"

    def __init__(self, fail_on_call: int | None = None, multi_diagram: bool = False) -> None:
        self.calls: list[list[Path]] = []
        self.fail_on_call = fail_on_call
        self.multi_diagram = multi_diagram

    def extract_questions_from_images(
        self,
        image_paths: list[Path],
        system_prompt: str,
        user_prompt: str,
        model_name: str,
    ) -> VisionOCRResponse:
        self.calls.append(image_paths)
        if self.fail_on_call is not None and len(self.calls) == self.fail_on_call:
            raise QuotaExhaustedError("429 RESOURCE_EXHAUSTED")

        diagrams = []
        q_latex = "Tentukan nilai $x$ yang memenuhi $\\log_2(x^2 - 3) = 2$."
        if self.multi_diagram:
            diagrams = [
                ExtractedDiagramRegion("fig_1", 0, [50, 50, 450, 450]),
                ExtractedDiagramRegion("fig_2", min(1, len(image_paths) - 1), [100, 100, 700, 700]),
            ]
            q_latex = (
                "Perhatikan dua grafik berikut:\n<<FIGURE:fig_1>>\ndan\n<<FIGURE:fig_2>>\n"
                "Hitung luas daerah yang diarsir."
            )

        item = ExtractedQuestionItem(
            question_number="12",
            question_latex=q_latex,
            options={"A": "1", "B": "2", "C": "\\sqrt{7}", "D": "3", "E": "4"},
            question_type="mcq_5",
            suggested_category_slug="pengetahuan-kuantitatif",
            suggested_topic="Logaritma",
            suggested_subtopic="Persamaan Logaritma",
            suggested_difficulty="medium",
            confidence=0.95,
            diagrams=diagrams,
        )
        raw = {
            "questions": [
                {
                    "question_number": item.question_number,
                    "question_latex": item.question_latex,
                    "options": item.options,
                    "question_type": item.question_type,
                    "suggested_category_slug": item.suggested_category_slug,
                    "suggested_topic": item.suggested_topic,
                    "suggested_subtopic": item.suggested_subtopic,
                    "suggested_difficulty": item.suggested_difficulty,
                    "confidence": item.confidence,
                    "diagrams": [
                        {
                            "figure_label": d.figure_label,
                            "image_index": d.image_index,
                            "box_2d": d.box_2d,
                        }
                        for d in diagrams
                    ],
                }
            ]
        }
        return VisionOCRResponse(
            questions=[item],
            raw_payload=raw,
            input_tokens=1200,
            output_tokens=450,
            model_name=model_name,
            provider_name=self.provider_name,
        )


def test_ocr_run_requires_real_api_key_by_default(test_client):
    up = test_client.post(
        "/api/uploads",
        data={"title": "Soal Tanpa Key", "year": "2025"},
        files=[("files", ("q1.png", _make_png((30, 60, 90)), "image/png"))],
    )
    assert up.status_code == 201
    file_id = up.json()["files"][0]["id"]

    res = test_client.post(
        "/api/ocr/run",
        json={"file_ids": [file_id], "mode": "per_page", "model_tier": "economical"},
    )
    assert res.status_code == 400
    assert "GEMINI_API_KEY" in res.json()["detail"]


def test_ocr_estimate_execution_and_hash_cache_hit(test_client):
    stub = _StubVisionProvider()
    test_client.app.dependency_overrides[get_ocr_pipeline] = lambda: OCRPipelineService(provider=stub)

    up = test_client.post(
        "/api/uploads",
        data={"title": "Logaritma UTBK", "year": "2024"},
        files=[("files", ("log1.png", _make_png((10, 80, 40)), "image/png"))],
    )
    file_id = up.json()["files"][0]["id"]

    est1 = test_client.post(
        "/api/ocr/estimate",
        json={"file_ids": [file_id], "mode": "per_page", "model_tier": "economical"},
    ).json()
    assert est1["uncached_units"] == 1
    assert est1["cached_units"] == 0
    assert est1["within_budget"] is True

    run1 = test_client.post(
        "/api/ocr/run",
        json={"file_ids": [file_id], "mode": "per_page", "model_tier": "economical"},
    )
    assert run1.status_code == 201
    job1 = run1.json()
    assert job1["status"] == "completed"
    assert job1["extracted_questions_count"] == 1
    assert len(stub.calls) == 1

    # Verify question entered as pending_review (NOT approved)
    preview = test_client.get("/api/ocr/extracted-preview").json()
    assert len(preview) == 1
    assert preview[0]["status"] == "pending_review"
    assert preview[0]["topic"] == "Logaritma"

    # Second run on same file hits cache -> zero additional provider calls
    est2 = test_client.post(
        "/api/ocr/estimate",
        json={"file_ids": [file_id], "mode": "per_page", "model_tier": "economical"},
    ).json()
    assert est2["cached_units"] == 1
    assert est2["uncached_units"] == 0

    run2 = test_client.post(
        "/api/ocr/run",
        json={"file_ids": [file_id], "mode": "per_page", "model_tier": "economical"},
    )
    assert run2.status_code == 201
    assert len(stub.calls) == 1


def test_multi_image_question_with_multiple_diagrams(test_client):
    stub = _StubVisionProvider(multi_diagram=True)
    test_client.app.dependency_overrides[get_ocr_pipeline] = lambda: OCRPipelineService(provider=stub)

    up = test_client.post(
        "/api/uploads",
        data={"title": "Soal Geometri Dua Gambar", "year": "2025"},
        files=[
            ("files", ("part1.png", _make_png((100, 100, 20)), "image/png")),
            ("files", ("part2.png", _make_png((20, 100, 100)), "image/png")),
        ],
    )
    file_ids = [f["id"] for f in up.json()["files"]]

    run = test_client.post(
        "/api/ocr/run",
        json={
            "file_ids": file_ids,
            "mode": "multi_image_single_question",
            "model_tier": "high_accuracy",
        },
    )
    assert run.status_code == 201
    job = run.json()
    assert job["status"] == "completed"
    assert job["total_units"] == 1
    assert job["extracted_questions_count"] == 1
    assert len(stub.calls[0]) == 2

    preview = test_client.get("/api/ocr/extracted-preview").json()
    assert len(preview) == 1
    assert preview[0]["diagram_count"] == 2
    assert "\\includegraphics" in preview[0]["question_latex"]
    assert "fig_1.png" in preview[0]["question_latex"]
    assert "fig_2.png" in preview[0]["question_latex"]


def test_quota_exhaustion_pauses_gracefully_and_budget_guard(test_client):
    stub = _StubVisionProvider(fail_on_call=2)
    test_client.app.dependency_overrides[get_ocr_pipeline] = lambda: OCRPipelineService(provider=stub)

    up = test_client.post(
        "/api/uploads",
        data={"title": "Batch Kuota", "year": "2025"},
        files=[
            ("files", ("p1.png", _make_png((11, 22, 33)), "image/png")),
            ("files", ("p2.png", _make_png((44, 55, 66)), "image/png")),
        ],
    )
    file_ids = [f["id"] for f in up.json()["files"]]

    run = test_client.post(
        "/api/ocr/run",
        json={"file_ids": file_ids, "mode": "per_page", "model_tier": "economical"},
    )
    assert run.status_code == 201
    job = run.json()
    assert job["status"] == "partial_quota_paused"
    assert job["processed_units"] == 1
    assert job["extracted_questions_count"] == 1

    # Budget guard: set monthly cap to $0.0001 and try new uncached upload -> blocked with 402
    test_client.patch("/api/ai/settings", json={"monthly_budget_usd": 0.0001})
    up2 = test_client.post(
        "/api/uploads",
        data={"title": "Over Budget", "year": "2025"},
        files=[("files", ("p3.png", _make_png((77, 88, 99)), "image/png"))],
    )
    p3_id = up2.json()["files"][0]["id"]
    blocked = test_client.post(
        "/api/ocr/run",
        json={"file_ids": [p3_id], "mode": "per_page", "model_tier": "economical"},
    )
    assert blocked.status_code == 402
