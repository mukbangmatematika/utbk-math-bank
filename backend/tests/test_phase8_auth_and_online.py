"""Phase 8 tests: Authentication, initial Admin bootstrap, HttpOnly session cookie, and Admin vs Coworker RBAC."""

from pathlib import Path
from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.database import Base, build_engine, get_db
from app.main import create_app
from app.services.seed import seed_initial_data


@pytest.fixture()
def auth_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "auth_test.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("GOOGLE_DRIVE_ENABLED", "false")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("AUTH_SECRET_KEY", "phase8-strong-test-secret")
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


def test_auth_bootstrap_login_and_admin_vs_coworker_rbac(auth_client):
    # 1. Before setup: /api/health is public, protected routes return 401
    assert auth_client.get("/api/health").status_code == 200
    st0 = auth_client.get("/api/auth/status").json()
    assert st0["auth_enabled"] is True
    assert st0["needs_setup"] is True
    assert st0["user"] is None
    assert auth_client.get("/api/dashboard/summary").status_code == 401

    # 2. First-time Admin setup logs Admin in via HttpOnly cookie
    setup_res = auth_client.post(
        "/api/auth/setup",
        json={"username": "rozy", "full_name": "Rozy Admin", "password": "PasswordAdmin123"},
    )
    assert setup_res.status_code == 201
    assert setup_res.json()["user"]["role"] == "admin"

    # Second setup attempt must be blocked (409)
    dup_setup = auth_client.post(
        "/api/auth/setup",
        json={"username": "hacker", "full_name": "Hacker", "password": "Password123"},
    )
    assert dup_setup.status_code == 409

    # Admin can access dashboard, backups, and create a coworker account
    assert auth_client.get("/api/dashboard/summary").status_code == 200
    assert auth_client.get("/api/backups").status_code == 200

    coworker_res = auth_client.post(
        "/api/auth/users",
        json={
            "username": "budi",
            "full_name": "Budi Coworker",
            "password": "CoworkerPass123",
            "role": "tutor",
        },
    )
    assert coworker_res.status_code == 201

    # 3. Logout Admin -> protected routes return 401 again
    auth_client.post("/api/auth/logout")
    assert auth_client.get("/api/dashboard/summary").status_code == 401

    # 4. Login as Coworker (tutor)
    login_res = auth_client.post(
        "/api/auth/login",
        json={"username": "budi", "password": "CoworkerPass123"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["role"] == "tutor"

    # Coworker CAN: view dashboard, create direct LaTeX question, view library, preview .tex
    assert auth_client.get("/api/dashboard/summary").status_code == 200
    direct = auth_client.post(
        "/api/library/questions/direct",
        json={
            "question_latex": "Nilai $3 + 4 = \\dots$",
            "options_json": {"A": "5", "B": "6", "C": "7", "D": "8", "E": "9"},
            "correct_answer": "C",
            "status": "approved",
        },
    )
    assert direct.status_code == 201
    qid = direct.json()["id"]
    assert auth_client.get("/api/library/questions").status_code == 200

    # Coworker CANNOT (403 Forbidden): Backup/Restore, System Logs, User Mgmt, AI Settings
    assert auth_client.get("/api/backups").status_code == 403
    assert auth_client.get("/api/system/integrity").status_code == 403
    assert auth_client.get("/api/auth/users").status_code == 403
    assert auth_client.patch("/api/ai/settings", json={"monthly_budget_usd": 999}).status_code == 403

    # Coworker CAN delete library questions, uploads, and exports
    assert auth_client.delete(f"/api/library/questions/{qid}").status_code == 204


def test_recycle_bin_soft_delete_restore_and_admin_purge(auth_client):
    # Setup Admin + Coworker
    auth_client.post(
        "/api/auth/setup",
        json={"username": "rozy", "full_name": "Rozy Admin", "password": "PasswordAdmin123"},
    )
    auth_client.post(
        "/api/auth/users",
        json={
            "username": "budi",
            "full_name": "Budi Coworker",
            "password": "CoworkerPass123",
            "role": "tutor",
        },
    )
    auth_client.post("/api/auth/logout")
    auth_client.post(
        "/api/auth/login",
        json={"username": "budi", "password": "CoworkerPass123"},
    )

    # Coworker creates a question, then soft-deletes it
    direct = auth_client.post(
        "/api/library/questions/direct",
        json={
            "question_latex": "Nilai $5 \\times 5 = \\dots$",
            "options_json": {"A": "10", "B": "15", "C": "20", "D": "25", "E": "30"},
            "correct_answer": "D",
            "status": "approved",
        },
    )
    assert direct.status_code == 201
    qid = direct.json()["id"]

    assert auth_client.delete(f"/api/library/questions/{qid}").status_code == 204
    assert auth_client.get("/api/library/questions").json()["total"] == 0

    trash1 = auth_client.get("/api/trash").json()
    assert trash1["counts"]["original_questions"] == 1
    assert trash1["original_questions"][0]["id"] == qid

    # Coworker CAN restore from Recycle Bin -> reappears in library
    restore_res = auth_client.post(f"/api/trash/original_question/{qid}/restore")
    assert restore_res.status_code == 200
    assert auth_client.get("/api/library/questions").json()["total"] == 1

    # Soft-delete again -> Coworker CANNOT purge permanently or empty Recycle Bin (403)
    assert auth_client.delete(f"/api/library/questions/{qid}").status_code == 204
    assert auth_client.delete(f"/api/trash/original_question/{qid}").status_code == 403
    assert auth_client.delete("/api/trash/empty").status_code == 403

    # Admin CAN permanently purge from Recycle Bin
    auth_client.post("/api/auth/logout")
    auth_client.post(
        "/api/auth/login",
        json={"username": "rozy", "password": "PasswordAdmin123"},
    )
    assert auth_client.delete(f"/api/trash/original_question/{qid}").status_code == 204
    trash2 = auth_client.get("/api/trash").json()
    assert trash2["counts"]["total"] == 0
