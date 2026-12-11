"""Phase 3 tests: Module B Review Editor queue, draft edits, approve/reject, bulk review, and reprocess."""

import io
from pathlib import Path
from PIL import Image

from app.api.routes.ocr import get_ocr_pipeline
from app.services.ai.base import (
    ExtractedQuestionItem,
    VisionAIProvider,
    VisionOCRResponse,
)
from app.services.ocr.ocr_pipeline import OCRPipelineService


def _make_png(color: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", (320, 240), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class _ReviewStubProvider(VisionAIProvider):
    provider_name = "stub-gemini"

    def __init__(self, mode: str = "initial") -> None:
        self.mode = mode
        self.calls: list[str] = []

    def extract_questions_from_images(
        self,
        image_paths: list[Path],
        system_prompt: str,
        user_prompt: str,
        model_name: str,
    ) -> VisionOCRResponse:
        self.calls.append(model_name)
        latex = (
            "Jika $f(x) = x^2 + 2x$, maka $f'(3) = \\dots$"
            if self.mode == "initial"
            else "Jika $f(x) = x^2 + 4x$, maka nilai $f'(3)$ adalah $\\dots$"
        )
        item = ExtractedQuestionItem(
            question_number="5",
            question_latex=latex,
            options={"A": "6", "B": "8", "C": "10", "D": "12", "E": "14"},
            suggested_category_slug="pengetahuan-kuantitatif",
            suggested_topic="Turunan Fungsi",
            suggested_difficulty="medium",
            confidence=0.92,
        )
        raw = {"questions": [{"question_number": "5", "question_latex": latex, "options": item.options}]}
        return VisionOCRResponse(
            questions=[item],
            raw_payload=raw,
            input_tokens=1000,
            output_tokens=300,
            model_name=model_name,
            provider_name=self.provider_name,
        )


def _seed_pending_questions(test_client, count: int = 2) -> list[str]:
    stub = _ReviewStubProvider(mode="initial")
    test_client.app.dependency_overrides[get_ocr_pipeline] = lambda: OCRPipelineService(provider=stub)

    files = [("files", (f"q{i}.png", _make_png((10 * i + 20, 50, 90)), "image/png")) for i in range(count)]
    up = test_client.post("/api/uploads", data={"title": "Paket Turunan", "year": "2025"}, files=files)
    assert up.status_code == 201
    file_ids = [f["id"] for f in up.json()["files"]]

    run = test_client.post(
        "/api/ocr/run",
        json={"file_ids": file_ids, "mode": "per_page", "model_tier": "economical"},
    )
    assert run.status_code == 201
    queue = test_client.get("/api/reviews/queue?status=pending_review").json()
    return [q["id"] for q in queue["items"]]


def test_review_queue_draft_approve_reject_and_versions(test_client):
    q_ids = _seed_pending_questions(test_client, count=2)
    assert len(q_ids) == 2

    q0_id, q1_id = q_ids[0], q_ids[1]

    # Save as draft edits without approving
    draft_res = test_client.patch(
        f"/api/reviews/questions/{q0_id}",
        json={
            "question_latex": "Jika $f(x) = x^2 + 2x + 1$, maka $f'(3) = \\dots$",
            "correct_answer": "B",
            "topic": "Turunan Aljabar",
            "difficulty": "hard",
            "tags_json": ["turunan", "utbk-2025"],
        },
    )
    assert draft_res.status_code == 200
    d_body = draft_res.json()
    assert d_body["status"] == "pending_review"
    assert d_body["correct_answer"] == "B"
    assert len(d_body["versions"]) == 2

    # Serve original scan image attached to q0
    scan_img_id = d_body["images"][0]["id"]
    img_res = test_client.get(f"/api/reviews/images/{scan_img_id}")
    assert img_res.status_code == 200

    # Approve q0
    approve_res = test_client.post(
        f"/api/reviews/questions/{q0_id}/decision",
        json={"action": "approve"},
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "approved"

    # Reject q1 -> Needs Correction
    reject_res = test_client.post(
        f"/api/reviews/questions/{q1_id}/decision",
        json={"action": "reject", "reason": "Opsi C kurang jelas"},
    )
    assert reject_res.status_code == 200
    assert reject_res.json()["status"] == "needs_correction"

    # Verify queue counts across all 3 statuses
    q_after = test_client.get("/api/reviews/queue?status=all").json()
    assert q_after["counts"]["approved"] == 1
    assert q_after["counts"]["needs_correction"] == 1
    assert q_after["counts"]["pending_review"] == 0


def test_reprocess_question_updates_latex_and_version(test_client):
    q_ids = _seed_pending_questions(test_client, count=1)
    qid = q_ids[0]

    # Swap stub provider to return updated LaTeX on reprocess
    reproc_stub = _ReviewStubProvider(mode="reprocessed")
    test_client.app.dependency_overrides[get_ocr_pipeline] = lambda: OCRPipelineService(
        provider=reproc_stub
    )

    res = test_client.post(
        f"/api/reviews/questions/{qid}/reprocess",
        json={"model_tier": "high_accuracy"},
    )
    assert res.status_code == 200
    body = res.json()
    assert "x^2 + 4x" in body["question_latex"]
    assert body["ocr_model_used"] == "gemini-2.5-pro"
    assert body["status"] == "pending_review"
    assert len(body["versions"]) == 2
    assert reproc_stub.calls == ["gemini-2.5-pro"]


def test_bulk_review_decision(test_client):
    q_ids = _seed_pending_questions(test_client, count=2)
    res = test_client.post(
        "/api/reviews/bulk-decision",
        json={"question_ids": q_ids, "action": "approve", "reason": "Batch verified"},
    )
    assert res.status_code == 200
    assert res.json()["updated_count"] == 2

    approved_q = test_client.get("/api/reviews/queue?status=approved").json()
    assert len(approved_q["items"]) == 2
