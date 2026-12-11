"""Tests for user UX improvements: direct LaTeX entry, .tex bulk import, subtopic filters, and bulk modified approve."""


def test_direct_latex_entry_and_tex_bulk_import_bypass_ocr(test_client):
    # 1. Direct single LaTeX question saved directly as approved (no pending OCR!)
    direct = test_client.post(
        "/api/library/questions/direct",
        json={
            "question_latex": "Tentukan nilai $x$ jika $2^x = 32$.",
            "options_json": {"A": "3", "B": "4", "C": "5", "D": "6", "E": "7"},
            "correct_answer": "C",
            "solution_latex": "$2^x = 2^5 \\implies x = 5$.",
            "year": 2023,
            "topic": "Eksponen",
            "subtopic": "Persamaan Eksponen",
            "difficulty": "easy",
            "status": "approved",
        },
    )
    assert direct.status_code == 201
    q = direct.json()
    assert q["status"] == "approved"
    assert q["subtopic"] == "Persamaan Eksponen"

    # 2. Parse & bulk import a multi-question .tex file with nested enumerate options, answers, and solutions
    sample_tex = r"""
    \documentclass{article}
    \begin{document}
    \begin{enumerate}
      \item Jika $\log_2 x = 3$, maka nilai $x^2$ adalah $\dots$
      \begin{enumerate}[label=(\Alph*)]
        \item 16
        \item 32
        \item 64
        \item 128
        \item 256
      \end{enumerate}
      \textbf{Kunci Jawaban:} C
      \textbf{Pembahasan:} $x = 2^3 = 8 \implies x^2 = 64$.

      \item Nilai dari $\sqrt{144} + \sqrt{25}$ adalah $\dots$
      \textbf{Kunci Jawaban:} 17
    \end{enumerate}
    \end{document}
    """
    parsed = test_client.post("/api/library/questions/parse-tex", json={"raw_tex": sample_tex})
    assert parsed.status_code == 200
    items = parsed.json()
    assert len(items) == 2
    assert items[0]["options"]["C"] == "64"
    assert items[0]["correct_answer"] == "C"
    assert "64" in (items[0]["solution_latex"] or "")
    assert items[1]["question_type"] == "short_answer"

    imp = test_client.post(
        "/api/library/questions/import-tex",
        json={
            "raw_tex": sample_tex,
            "year": 2022,
            "topic": "Aljabar",
            "subtopic": "Logaritma dan Akar",
            "difficulty": "medium",
            "status": "approved",
        },
    )
    assert imp.status_code == 201
    assert len(imp.json()) == 2

    # 3. Verify subtopic filter & available_subtopics facet
    lib = test_client.get("/api/library/questions?subtopic=Logaritma").json()
    assert lib["total"] == 2
    assert "Logaritma dan Akar" in lib["available_subtopics"]
    assert "Persamaan Eksponen" in lib["available_subtopics"]


def test_bulk_approve_all_modified_questions(test_client):
    imp = test_client.post(
        "/api/generator/import",
        json={
            "topic": "Aljabar",
            "questions": [
                {
                    "question_latex": "Nilai $2 + 3 = \\dots$",
                    "options": {"A": "4", "B": "5", "C": "6", "D": "7", "E": "8"},
                    "correct_answer": "B",
                    "verification_expression": "2 + 3",
                },
                {
                    "question_latex": "Nilai $4 \\times 5 = \\dots$",
                    "options": {"A": "15", "B": "18", "C": "20", "D": "22", "E": "25"},
                    "correct_answer": "C",
                    "verification_expression": "4 * 5",
                },
            ],
        },
    )
    assert imp.status_code == 201
    ids = [m["id"] for m in imp.json()]

    bulk = test_client.post(
        "/api/modified-questions/bulk-decision",
        json={"question_ids": ids, "action": "approve"},
    )
    assert bulk.status_code == 200
    assert bulk.json()["updated_count"] == 2
    assert len(test_client.get("/api/modified-questions?status=approved").json()) == 2
