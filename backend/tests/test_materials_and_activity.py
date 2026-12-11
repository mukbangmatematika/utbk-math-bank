"""Tests for Smart .tex/.zip Material+Question importer, Material Library, PNG asset serving, and Activity Logs."""

import io
import zipfile

from fastapi.testclient import TestClient


def _sample_zip_bytes() -> bytes:
    tex = r"""
\documentclass[12pt]{article}
\begin{document}
\section{Aljabar dan Fungsi Kuadrat}
\begin{theo}[Rumus Puncak Parabola]
Untuk fungsi $f(x) = ax^2 + bx + c$, koordinat titik puncaknya adalah $x_p = -\frac{b}{2a}$.
\end{theo}

Latihan Soal:
\begin{enumerate}
\item Perhatikan grafik fungsi berikut!
\begin{center}
\includegraphics[width=0.5\textwidth]{grafik_fungsi.png}
\end{center}
Nilai minimum fungsi $f(x) = x^2 - 6x + 11$ adalah \dots
\begin{pilgan}
\item $1$
\item $2$
\item $3$
\item $4$
\item $5$
\end{pilgan}
Kunci: B
Pembahasan: $x_p = 3$, maka $f(3) = 9 - 18 + 11 = 2$.
\end{enumerate}
\end{document}
""".strip()

    # Valid minimal 1x1 PNG header
    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00"
        b"\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("modul_kuadrat.tex", tex.encode("utf-8"))
        zf.writestr("grafik_fungsi.png", png_bytes)
    return buf.getvalue()


def test_zip_smart_import_separates_materials_questions_images_and_logs_activity(
    test_client: TestClient,
):
    zip_data = _sample_zip_bytes()
    parse_res = test_client.post(
        "/api/materials/import/parse-upload",
        files={"files": ("modul_utbk_kuadrat.zip", zip_data, "application/zip")},
    )
    assert parse_res.status_code == 200, parse_res.text
    parsed = parse_res.json()
    assert parsed["source_filename"] == "modul_kuadrat.tex"
    assert len(parsed["materials"]) == 1
    assert len(parsed["questions"]) == 1
    assert "grafik_fungsi.png" in parsed["resolved_assets"]
    assert parsed["missing_image_refs"] == []

    copied_asset = parsed["resolved_assets"]["grafik_fungsi.png"]
    assert f"utbk_assets/{copied_asset}" in parsed["questions"][0]["question_latex"]
    assert parsed["questions"][0]["options"]["B"] == "$2$"
    assert parsed["questions"][0]["correct_answer"] == "B"

    # Commit both Material and Question
    commit_res = test_client.post(
        "/api/materials/import/commit",
        json={
            "source_filename": parsed["source_filename"],
            "year": 2025,
            "question_status": "approved",
            "materials": parsed["materials"],
            "questions": parsed["questions"],
        },
    )
    assert commit_res.status_code == 201, commit_res.text
    cbody = commit_res.json()
    assert cbody["materials_created"] == 1
    assert cbody["questions_created"] == 1

    # Material Library lists the separated material
    mats = test_client.get("/api/materials").json()
    assert mats["total"] == 1
    assert mats["items"][0]["material_type"] == "theorem"

    # Asset PNG is served over HTTP 200
    asset_res = test_client.get(f"/api/materials/assets/{copied_asset}")
    assert asset_res.status_code == 200
    assert asset_res.content.startswith(b"\x89PNG")

    # Activity log recorded the import
    logs = test_client.get("/api/activity").json()
    assert len(logs) >= 1
    assert any(row["action"] == "smart_tex_import" for row in logs)


def test_topic_catalog_creation_and_multi_topic_commit(test_client: TestClient):
    initial = test_client.get("/api/materials/topics")
    assert initial.status_code == 200, initial.text
    topics = initial.json()["topics"]
    assert "Aljabar" in topics

    created = test_client.post("/api/materials/topics", json={"name": "Fungsi Komposisi"})
    assert created.status_code == 201, created.text
    assert created.json()["topic"] == "Fungsi Komposisi"
    assert "Fungsi Komposisi" in created.json()["topics"]

    after = test_client.get("/api/materials/topics").json()["topics"]
    assert "Fungsi Komposisi" in after

    zip_data = _sample_zip_bytes()
    parsed = test_client.post(
        "/api/materials/import/parse-upload",
        files={"files": ("modul_multi_topik.zip", zip_data, "application/zip")},
    ).json()

    commit_res = test_client.post(
        "/api/materials/import/commit",
        json={
            "source_filename": parsed["source_filename"],
            "year": 2025,
            "default_topics": ["Aljabar", "Fungsi Komposisi"],
            "question_status": "approved",
            "materials": parsed["materials"],
            "questions": parsed["questions"],
        },
    )
    assert commit_res.status_code == 201, commit_res.text

    mat_list = test_client.get("/api/materials", params={"topic": "Fungsi Komposisi"}).json()
    assert mat_list["total"] == 1
    assert "Aljabar" in mat_list["available_topics"]
    assert "Fungsi Komposisi" in mat_list["available_topics"]
    assert mat_list["items"][0]["tags_json"] == ["Aljabar", "Fungsi Komposisi"]

    lib_list = test_client.get("/api/library/questions", params={"topic": "Aljabar"}).json()
    assert lib_list["total"] == 1
    assert "Aljabar" in lib_list["available_topics"]
    assert "Fungsi Komposisi" in lib_list["available_topics"]
    assert lib_list["items"][0]["tags_json"] == ["Aljabar", "Fungsi Komposisi"]


def test_stage_latex_bundle_download_asset_upload_and_commit_marks_imported(
    test_client: TestClient,
):
    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00"
        b"\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Pertemuan 1.tex", r"\input{Bilangan}\input{Aljabar}".encode("utf-8"))
        zf.writestr("Bilangan.tex", r"\section{Bilangan}".encode("utf-8"))
        zf.writestr("Aljabar.tex", r"\section{Aljabar}".encode("utf-8"))
        zf.writestr("flowchart_1.png", png_bytes)

    stage_res = test_client.post(
        "/api/materials/import/stage-bundle",
        files={"files": ("Pertemuan_1.zip", buf.getvalue(), "application/zip")},
        data={
            "title": "Modul Pertemuan 1",
            "year": "2026",
            "topics": "Bilangan & Operasi, Aljabar",
            "difficulty": "medium",
            "question_status": "approved",
        },
    )
    assert stage_res.status_code == 201, stage_res.text
    bundle = stage_res.json()
    bundle_id = bundle["bundle_id"]
    assert bundle["status"] == "pending_antigravity"
    assert set(bundle["tex_files"]) == {"Pertemuan 1.tex", "Bilangan.tex", "Aljabar.tex"}
    assert bundle["image_files"] == ["flowchart_1.png"]
    assert bundle["topics"] == ["Bilangan & Operasi", "Aljabar"]

    list_res = test_client.get("/api/materials/import/bundles")
    assert list_res.status_code == 200
    assert any(b["bundle_id"] == bundle_id for b in list_res.json())

    dl_res = test_client.get(f"/api/materials/import/bundles/{bundle_id}/download")
    assert dl_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(dl_res.content), "r") as zf:
        assert "Bilangan.tex" in zf.namelist()

    asset_up = test_client.post(
        "/api/materials/import/upload-asset",
        files={"file": ("flowchart_1.png", png_bytes, "image/png")},
    )
    assert asset_up.status_code == 201, asset_up.text
    asset_info = asset_up.json()
    assert asset_info["latex_path"].startswith("utbk_assets/")
    served = test_client.get(f"/api/materials/assets/{asset_info['asset_name']}")
    assert served.status_code == 200
    assert served.content.startswith(b"\x89PNG")

    commit_res = test_client.post(
        "/api/materials/import/commit",
        json={
            "bundle_id": bundle_id,
            "source_filename": "Pertemuan_1.zip",
            "year": 2026,
            "default_topics": ["Bilangan & Operasi", "Aljabar"],
            "question_status": "approved",
            "materials": [
                {
                    "temp_id": "m1",
                    "title": "Catatan Bilangan",
                    "material_type": "notes",
                    "content_latex": "Prima dimulai dari $2$.",
                }
            ],
            "questions": [
                {
                    "temp_id": "q1",
                    "question_number": "1",
                    "question_type": "mcq_5",
                    "question_latex": rf"Perhatikan \includegraphics{{{asset_info['latex_path']}}}. Nilai $x$?",
                    "options": {"A": "1", "B": "2", "C": "3", "D": "4", "E": "5"},
                    "correct_answer": "B",
                }
            ],
        },
    )
    assert commit_res.status_code == 201, commit_res.text

    updated_bundles = test_client.get("/api/materials/import/bundles").json()
    matched = next(b for b in updated_bundles if b["bundle_id"] == bundle_id)
    assert matched["status"] == "imported"
    assert matched["imported_materials_count"] == 1
    assert matched["imported_questions_count"] == 1

    del_res = test_client.delete(f"/api/materials/import/bundles/{bundle_id}")
    assert del_res.status_code == 204
    after_del = test_client.get("/api/materials/import/bundles").json()
    assert all(b["bundle_id"] != bundle_id for b in after_del)


