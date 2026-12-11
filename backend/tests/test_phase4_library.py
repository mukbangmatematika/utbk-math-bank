"""Phase 4 tests: Original UTBK Library search, filtering, duplicate detection, archive, and LaTeX export."""

import io
from pathlib import Path
from PIL import Image

from app.api.routes.ocr import get_ocr_pipeline
from app.services.ai.base import ExtractedQuestionItem, VisionAIProvider, VisionOCRResponse
from app.services.ocr.ocr_pipeline import OCRPipelineService


def _make_png(color: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", (200, 150), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class _LibraryStubProvider(VisionAIProvider):
    provider_name = "stub-gemini"

    def __init__(self, items: list[ExtractedQuestionItem]) -> None:
        self._items = items

    def extract_questions_from_images(
        self,
        image_paths: list[Path],
        system_prompt: str,
        user_prompt: str,
        model_name: str,
    ) -> VisionOCRResponse:
        return VisionOCRResponse(
            questions=self._items,
            raw_payload={"questions": []},
            input_tokens=500,
            output_tokens=200,
            model_name=model_name,
            provider_name=self.provider_name,
        )


def _ingest_questions(test_client, items: list[ExtractedQuestionItem], year: int = 2025) -> list[str]:
    stub = _LibraryStubProvider(items)
    test_client.app.dependency_overrides[get_ocr_pipeline] = lambda: OCRPipelineService(provider=stub)

    up = test_client.post(
        "/api/uploads",
        data={"title": f"Batch {year}", "year": str(year)},
        files=[("files", (f"page_{year}.png", _make_png((year % 200, 40, 80)), "image/png"))],
    )
    fid = up.json()["files"][0]["id"]
    test_client.post("/api/ocr/run", json={"file_ids": [fid], "mode": "per_page"})
    queue = test_client.get("/api/reviews/queue?status=pending_review").json()
    return [q["id"] for q in queue["items"]]


def test_only_approved_enter_library_with_search_and_filters(test_client):
    q_ids = _ingest_questions(
        test_client,
        [
            ExtractedQuestionItem(
                question_number="1",
                question_latex="Hitunglah integral $\\int_0^2 3x^2 \\, dx$.",
                options={"A": "4", "B": "6", "C": "8", "D": "10", "E": "12"},
                suggested_topic="Integral",
                suggested_difficulty="easy",
            ),
            ExtractedQuestionItem(
                question_number="2",
                question_latex="Tentukan determinan matriks $A = \\begin{bmatrix} 2 & 1 \\\\ 3 & 4 \\end{bmatrix}$.",
                options={"A": "3", "B": "5", "C": "7", "D": "8", "E": "11"},
                suggested_topic="Matriks",
                suggested_difficulty="hard",
            ),
            ExtractedQuestionItem(
                question_number="3",
                question_latex="Soal ini masih pending review.",
                options={"A": "1", "B": "2", "C": "3", "D": "4", "E": "5"},
                suggested_topic="Peluang",
                suggested_difficulty="medium",
            ),
        ],
        year=2024,
    )
    assert len(q_ids) == 3

    # Approve first 2, leave 3rd as pending_review
    test_client.post("/api/reviews/bulk-decision", json={"question_ids": q_ids[:2], "action": "approve"})

    lib_all = test_client.get("/api/library/questions").json()
    assert lib_all["total"] == 2
    assert 2024 in lib_all["available_years"]
    assert "Integral" in lib_all["available_topics"]

    # Keyword search
    lib_mat = test_client.get("/api/library/questions?q=determinan").json()
    assert lib_mat["total"] == 1
    assert lib_mat["items"][0]["topic"] == "Matriks"

    # Difficulty filter
    lib_easy = test_client.get("/api/library/questions?difficulty=easy").json()
    assert lib_easy["total"] == 1
    assert lib_easy["items"][0]["topic"] == "Integral"


def test_near_duplicate_detection_and_export_latex(test_client):
    q_ids = _ingest_questions(
        test_client,
        [
            ExtractedQuestionItem(
                question_number="10",
                question_latex="Jika $x$ memenuhi persamaan $\\log_2(x^2 - 3) = 2$ untuk $x > 0$, tentukan nilai $x$.",
                options={"A": "1", "B": "2", "C": "\\sqrt{7}", "D": "3", "E": "4"},
                suggested_topic="Logaritma",
            ),
            ExtractedQuestionItem(
                question_number="11",
                question_latex="Jika x memenuhi persamaan log_2(x^2 - 3) = 2 untuk x > 0, tentukan nilai x!",
                options={"A": "1", "B": "2", "C": "\\sqrt{7}", "D": "3", "E": "4"},
                suggested_topic="Logaritma",
            ),
        ],
        year=2025,
    )
    test_client.post("/api/reviews/bulk-decision", json={"question_ids": q_ids, "action": "approve"})

    dup = test_client.get("/api/library/duplicates?threshold=0.72").json()
    assert dup["total_checked"] == 2
    assert dup["matches_count"] == 1
    assert dup["matches"][0]["similarity"] >= 0.85

    # Edit, archive, restore
    test_client.patch(
        f"/api/library/questions/{q_ids[0]}",
        json={"correct_answer": "C", "solution_latex": "$x^2 - 3 = 4 \\implies x = \\sqrt{7}$"},
    )
    test_client.post(f"/api/library/questions/{q_ids[1]}/archive")
    assert test_client.get("/api/library/questions").json()["total"] == 1
    assert test_client.get("/api/library/questions?include_archived=true").json()["total"] == 1
    test_client.post(f"/api/library/questions/{q_ids[1]}/restore")
    assert test_client.get("/api/library/questions").json()["total"] == 2

    # Export LaTeX
    exp = test_client.post(
        "/api/library/export-latex",
        json={
            "question_ids": [q_ids[0]],
            "title": "Latihan Logaritma UTBK",
            "include_answers": True,
            "include_solutions": True,
        },
    )
    assert exp.status_code == 200
    tex = exp.json()["latex_source"]
    assert "\\documentclass[11pt,a4paper]{article}" in tex
    assert "\\usepackage[indonesian]{babel}" in tex
    assert "Kunci Jawaban:" in tex
    assert "Pembahasan:" in tex
