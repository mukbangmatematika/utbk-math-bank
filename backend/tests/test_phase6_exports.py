"""Phase 6 tests: LaTeX Document Builder, 3 output modes, Original & Simulation modules, and real MiKTeX PDF build."""

import io
from PIL import Image


def _make_png() -> bytes:
    img = Image.new("RGB", (200, 140), color=(30, 80, 120))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _seed_orig_and_mod(test_client) -> tuple[str, str]:
    up = test_client.post(
        "/api/uploads",
        data={"title": "UTBK 2026 Paket 1", "year": "2026"},
        files=[("files", ("p1.png", _make_png(), "image/png"))],
    )
    fid = up.json()["files"][0]["id"]
    imp_orig = test_client.post(
        "/api/ocr/import",
        json={
            "file_ids": [fid],
            "questions": [
                {
                    "question_number": "1",
                    "question_latex": "Tentukan nilai dari $\\frac{3^2 + 4^2}{5}$.",
                    "options": {"A": "3", "B": "4", "C": "5", "D": "6", "E": "7"},
                    "suggested_topic": "Bilangan",
                }
            ],
        },
    )
    orig_id = imp_orig.json()["question_ids"][0]
    test_client.post(
        f"/api/reviews/questions/{orig_id}/decision",
        json={
            "action": "approve",
            "updates": {
                "correct_answer": "C",
                "solution_latex": "$\\frac{9 + 16}{5} = \\frac{25}{5} = 5$.",
            },
        },
    )

    imp_mod = test_client.post(
        "/api/generator/import",
        json={
            "reference_question_ids": [orig_id],
            "topic": "Bilangan",
            "questions": [
                {
                    "question_latex": "Hitunglah hasil dari $\\sqrt{6^2 + 8^2} + 2$.",
                    "options": {"A": "10", "B": "11", "C": "12", "D": "13", "E": "14"},
                    "correct_answer": "C",
                    "solution_latex": "$\\sqrt{36 + 64} + 2 = 10 + 2 = 12$.",
                    "verification_expression": "sqrt(6**2 + 8**2) + 2",
                }
            ],
        },
    )
    mod_id = imp_mod.json()[0]["id"]
    test_client.post(f"/api/modified-questions/{mod_id}/decision", json={"action": "approve"})
    return orig_id, mod_id


def test_preview_tex_and_all_three_output_modes(test_client):
    orig_id, mod_id = _seed_orig_and_mod(test_client)

    for mode, expected_marker in [
        ("questions_only", "\\section*{Daftar Soal}"),
        ("answer_key", "\\section*{Kunci Jawaban}"),
        ("full_solutions", "\\textbf{Pembahasan:}"),
    ]:
        res = test_client.post(
            "/api/exports/preview-tex",
            json={
                "title": "MODUL ORIGINAL UTBK 2026",
                "module_type": "original_module",
                "output_mode": mode,
                "include_cover": True,
                "include_tikz": True,
                "items": [{"question_source": "original", "question_id": orig_id}],
            },
        )
        assert res.status_code == 200
        tex = res.json()["latex_source"]
        assert expected_marker in tex
        assert "\\begin{titlepage}" in tex
        assert "\\usepackage{tikz}" in tex

    # Modified simulation build (tex_only mode for fast deterministic test)
    build_res = test_client.post(
        "/api/exports/build",
        json={
            "title": "MODUL SIMULASI UTBK MODIFIKASI",
            "module_type": "modified_simulation",
            "output_mode": "full_solutions",
            "compile_pdf": False,
            "items": [{"question_source": "modified", "question_id": mod_id}],
        },
    )
    assert build_res.status_code == 201
    doc = build_res.json()
    assert doc["compile_status"] == "tex_only"
    assert doc["has_tex"] is True

    # Download .tex
    dl_tex = test_client.get(f"/api/exports/{doc['id']}/download?format=tex")
    assert dl_tex.status_code == 200
    assert "MODIFIED UTBK SIMULATION MODULE" in dl_tex.text

    # List & Delete
    assert len(test_client.get("/api/exports").json()) == 1
    assert test_client.delete(f"/api/exports/{doc['id']}").status_code == 204
    assert len(test_client.get("/api/exports").json()) == 0


def test_real_miktex_pdf_compilation_if_installed(test_client):
    status = test_client.get("/api/exports/compiler-status").json()
    orig_id, _ = _seed_orig_and_mod(test_client)

    build_res = test_client.post(
        "/api/exports/build",
        json={
            "title": "Uji Kompilasi PDF UTBK 2026",
            "module_type": "original_module",
            "output_mode": "full_solutions",
            "include_cover": True,
            "include_tikz": False,
            "compile_pdf": True,
            "items": [{"question_source": "original", "question_id": orig_id}],
        },
    )
    assert build_res.status_code == 201
    doc = build_res.json()
    assert doc["has_tex"] is True
    if status["available"]:
        assert doc["compile_status"] == "compiled", f"MiKTeX failed: {doc.get('compile_log')}"
        assert doc["has_pdf"] is True
        dl_pdf = test_client.get(f"/api/exports/{doc['id']}/download?format=pdf")
        assert dl_pdf.status_code == 200
        assert dl_pdf.content.startswith(b"%PDF")
