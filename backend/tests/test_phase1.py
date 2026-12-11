"""Phase 1 tests: health check, seeded/editable categories, Google Drive status, and image/PDF uploads."""

import io
import pymupdf
from PIL import Image


def _make_png_bytes(color: tuple[int, int, int] = (20, 40, 120)) -> bytes:
    img = Image.new("RGB", (240, 160), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_pdf_bytes(num_pages: int = 2) -> bytes:
    doc = pymupdf.open()
    for i in range(num_pages):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 100), f"Soal UTBK Matematika Halaman {i + 1}", fontsize=16)
    data = doc.tobytes()
    doc.close()
    return data


def test_health_and_gdrive_status_are_honest(test_client):
    res = test_client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database_connected"] is True
    assert body["database_dialect"] == "sqlite"
    assert body["gemini_api_configured"] is False
    assert body["google_drive"]["enabled"] is False
    assert body["google_drive"]["authenticated"] is False
    assert body["google_drive"]["status_label"] == "local_only"


def test_initial_seven_categories_seeded_and_editable(test_client):
    res = test_client.get("/api/categories")
    assert res.status_code == 200
    cats = res.json()
    names = [c["name"] for c in cats]
    assert len(cats) == 7
    assert "Penalaran Matematika" in names
    assert "Pengetahuan Kuantitatif" in names

    create_res = test_client.post(
        "/api/categories",
        json={"name": "Matematika Lanjut", "description": "Kategori tambahan", "sort_order": 8},
    )
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["slug"] == "matematika-lanjut"

    patch_res = test_client.patch(
        f"/api/categories/{created['id']}",
        json={"name": "Matematika Lanjutan", "is_active": False},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["name"] == "Matematika Lanjutan"
    assert patch_res.json()["is_active"] is False


def test_upload_image_batch_and_serve_preview(test_client):
    png1 = _make_png_bytes((20, 40, 120))
    png2 = _make_png_bytes((120, 40, 20))

    res = test_client.post(
        "/api/uploads",
        data={"title": "Latihan Aljabar Batch", "year": "2025"},
        files=[
            ("files", ("soal_1.png", png1, "image/png")),
            ("files", ("soal_2.png", png2, "image/png")),
        ],
    )
    assert res.status_code == 201
    doc = res.json()
    assert doc["source_type"] == "image_batch"
    assert doc["total_pages"] == 2
    assert len(doc["files"]) == 2
    assert doc["files"][0]["storage_backend"] == "local"

    img_res = test_client.get(f"/api/uploads/files/{doc['files'][0]['id']}/image?thumbnail=true")
    assert img_res.status_code == 200
    assert img_res.headers["content-type"] == "image/png"


def test_upload_pdf_splits_into_pages_and_updates_dashboard(test_client):
    pdf_bytes = _make_pdf_bytes(num_pages=2)
    res = test_client.post(
        "/api/uploads",
        data={"title": "UTBK 2026 PDF Sample", "year": "2026"},
        files=[("files", ("utbk_2026.pdf", pdf_bytes, "application/pdf"))],
    )
    assert res.status_code == 201
    doc = res.json()
    assert doc["source_type"] == "pdf"
    assert doc["total_pages"] == 2
    # 1 original_pdf + 2 page_image files
    assert len(doc["files"]) == 3
    page_files = [f for f in doc["files"] if f["file_role"] == "page_image"]
    assert len(page_files) == 2

    dash_res = test_client.get("/api/dashboard/summary")
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert dash["total_source_documents"] == 1
    assert dash["total_source_pages_pending_ocr"] == 2
    assert len(dash["recent_uploads"]) == 1
    assert dash["recent_uploads"][0]["title"] == "UTBK 2026 PDF Sample"

    del_res = test_client.delete(f"/api/uploads/{doc['id']}")
    assert del_res.status_code == 204
    assert test_client.get(f"/api/uploads/{doc['id']}").status_code == 404


def test_gdrive_reports_missing_secrets_when_enabled_without_json(test_client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("GOOGLE_DRIVE_ENABLED", "true")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_SECRETS_FILE", "./secrets/does_not_exist.json")
    get_settings.cache_clear()

    res = test_client.get("/api/storage/gdrive/status")
    assert res.status_code == 200
    body = res.json()
    assert body["enabled"] is True
    assert body["client_secrets_present"] is False
    assert body["authenticated"] is False
    assert body["status_label"] == "missing_client_secrets"

    auth_res = test_client.get("/api/storage/gdrive/auth-url")
    assert auth_res.status_code == 400
    get_settings.cache_clear()
