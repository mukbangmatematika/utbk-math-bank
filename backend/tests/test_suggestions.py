"""Tests for Suggestions & Feedback board with Process / Done / Denied status checklist."""

from pathlib import Path
from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.database import Base, build_engine, get_db
from app.main import create_app
from app.services.seed import seed_initial_data


@pytest.fixture()
def suggestions_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "suggestions.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("GOOGLE_DRIVE_ENABLED", "false")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("AUTH_SECRET_KEY", "test-suggestions-secret")
    get_settings.cache_clear()

    engine = build_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as db:
        seed_initial_data(db)

    app = create_app()

    def _override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


def test_suggestions_create_filter_status_checklist_and_delete(suggestions_client: TestClient):
    # Setup admin & create coworker
    assert (
        suggestions_client.post(
            "/api/auth/setup",
            json={"username": "rozy", "full_name": "Rozy Admin", "password": "Password123"},
        ).status_code
        == 201
    )
    assert (
        suggestions_client.post(
            "/api/auth/users",
            json={
                "username": "designer",
                "full_name": "Coworker Designer",
                "password": "Password123",
                "role": "tutor",
            },
        ).status_code
        == 201
    )

    # Coworker logs in and posts 2 suggestions
    suggestions_client.post("/api/auth/logout")
    assert (
        suggestions_client.post(
            "/api/auth/login", json={"username": "designer", "password": "Password123"}
        ).status_code
        == 200
    )

    s1 = suggestions_client.post(
        "/api/suggestions",
        json={
            "title": "Tombol filter di HP dibuat sticky",
            "description": "Biar gampang klik saat scroll panjang.",
            "category": "ui_ux",
            "priority": "high",
        },
    )
    assert s1.status_code == 201
    id1 = s1.json()["id"]
    assert s1.json()["status"] == "process"
    assert s1.json()["author_username"] == "designer"

    s2 = suggestions_client.post(
        "/api/suggestions",
        json={
            "title": "Tambah tema warna pastel",
            "description": "Opsional tambahan warna.",
            "category": "ui_ux",
            "priority": "low",
        },
    )
    assert s2.status_code == 201
    id2 = s2.json()["id"]

    # Coworker cannot change status (403), CAN add notes
    assert (
        suggestions_client.patch(
            f"/api/suggestions/{id1}", json={"status": "done"}
        ).status_code
        == 403
    )
    note_ok = suggestions_client.patch(
        f"/api/suggestions/{id1}", json={"admin_note": "Contoh layout HP terlampir"}
    )
    assert note_ok.status_code == 200

    # Admin posts a suggestion; coworker CANNOT delete Admin's suggestion (403)
    suggestions_client.post("/api/auth/logout")
    assert (
        suggestions_client.post(
            "/api/auth/login", json={"username": "rozy", "password": "Password123"}
        ).status_code
        == 200
    )
    s_admin = suggestions_client.post(
        "/api/suggestions",
        json={"title": "Saran dari admin", "priority": "medium", "category": "feature"},
    )
    assert s_admin.status_code == 201
    admin_sid = s_admin.json()["id"]

    suggestions_client.post("/api/auth/logout")
    suggestions_client.post(
        "/api/auth/login", json={"username": "designer", "password": "Password123"}
    )
    assert suggestions_client.delete(f"/api/suggestions/{admin_sid}").status_code == 403
    # Coworker CAN delete their own suggestion
    assert suggestions_client.delete(f"/api/suggestions/{id2}").status_code == 204

    # Priority sort: high before medium
    all_res = suggestions_client.get("/api/suggestions?status=all&sort=priority_desc")
    assert all_res.status_code == 200
    body = all_res.json()
    assert body["counts"] == {"all": 2, "process": 2, "done": 0, "denied": 0}
    assert body["items"][0]["id"] == id1

    # Admin CAN change checklist status & delete any
    suggestions_client.post("/api/auth/logout")
    suggestions_client.post(
        "/api/auth/login", json={"username": "rozy", "password": "Password123"}
    )
    up1 = suggestions_client.patch(
        f"/api/suggestions/{id1}",
        json={"status": "done", "admin_note": "Sudah di-update ke mobile layout"},
    )
    assert up1.status_code == 200
    assert up1.json()["status"] == "done"

    done_res = suggestions_client.get("/api/suggestions?status=done").json()
    assert [x["id"] for x in done_res["items"]] == [id1]

    assert suggestions_client.delete(f"/api/suggestions/{admin_sid}").status_code == 204
