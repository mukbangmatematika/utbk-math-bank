"""Cloud readiness tests: DB URL normalization, cross-OS storage paths, DB Drive tokens, and Drive cache recovery."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings, normalize_database_url
from app.core.database import Base, build_engine, get_db
from app.main import create_app
from app.models.document import SourceDocument, SourceFile
from app.models.question import OriginalQuestion, QuestionImage
from app.services.storage.cloud_cache import ensure_source_file_local
from app.services.storage.gdrive import DriveStatus, GoogleDriveService
from app.services.storage.local_store import LocalStorageService


def test_normalize_database_url():
    assert (
        normalize_database_url("postgres://user:pass@host:5432/db?sslmode=require")
        == "postgresql+psycopg://user:pass@host:5432/db?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert (
        normalize_database_url("postgresql+psycopg://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert normalize_database_url("sqlite:///./data/utbk_local.db") == "sqlite:///./data/utbk_local.db"


def test_resolve_safe_path_reanchors_cross_os_and_blocks_traversal(tmp_path: Path):
    storage = LocalStorageService(base_dir=tmp_path / "storage")
    win_stored = r"C:\Users\Rozy\utbk-math-bank\backend\data\storage\pages\doc-123\page_001.png"
    resolved = storage.resolve_safe_path(win_stored)
    expected = (storage.base_dir / "pages" / "doc-123" / "page_001.png").resolve()
    assert resolved == expected

    rel_stored = "figures/q-1/fig_1.png"
    assert storage.resolve_safe_path(rel_stored) == (
        storage.base_dir / "figures" / "q-1" / "fig_1.png"
    ).resolve()

    with pytest.raises(PermissionError):
        storage.resolve_safe_path("../../secrets/google_drive_token.json")

    with pytest.raises(PermissionError):
        storage.resolve_safe_path("/etc/passwd")


def test_gdrive_env_secrets_and_db_token_persistence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "cloud_drive.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("GOOGLE_DRIVE_ENABLED", "true")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_SECRETS_FILE", str(tmp_path / "missing_client.json"))
    monkeypatch.setenv("GOOGLE_OAUTH_TOKEN_FILE", str(tmp_path / "token.json"))
    monkeypatch.setenv(
        "GOOGLE_OAUTH_CLIENT_SECRETS_JSON",
        json.dumps(
            {
                "web": {
                    "client_id": "test-client-id.apps.googleusercontent.com",
                    "project_id": "test-proj",
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "client_secret": "test-secret",
                    "redirect_uris": ["https://example.onrender.com/api/storage/gdrive/callback"],
                }
            }
        ),
    )
    get_settings.cache_clear()

    engine = build_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as db:
        svc = GoogleDriveService(db=db)
        assert svc._has_client_secrets() is True
        flow = svc.build_oauth_flow(state="state-1")
        assert flow is not None

        # Simulate PKCE verifier round-trip in DB
        svc._save_pkce_verifier("state-1", "verifier-xyz")
        # Remove local file so pop must come from DB
        svc._pkce_state_path().unlink(missing_ok=True)
        assert svc._pop_pkce_verifier("state-1") == "verifier-xyz"

        # Save token in DB + verify reload & disconnect
        svc._db_set_setting(
            "gdrive_oauth_token",
            {
                "token": "ya29.test",
                "refresh_token": "1//refresh-test",
                "token_uri": "https://oauth2.googleapis.com/token",
                "client_id": "test-client-id.apps.googleusercontent.com",
                "client_secret": "test-secret",
                "scopes": ["https://www.googleapis.com/auth/drive.file"],
            },
        )
        # Remove file token to prove DB fallback works on ephemeral container restart
        svc.token_path.unlink(missing_ok=True)
        loaded = svc._load_token_info()
        assert loaded is not None
        assert loaded["refresh_token"] == "1//refresh-test"
        assert svc.disconnect() is True
        assert svc._load_token_info() is None

    engine.dispose()
    get_settings.cache_clear()


def test_cloud_cache_recovers_missing_file_from_drive(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "cache_test.db"
    storage = LocalStorageService(base_dir=tmp_path / "storage")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("GOOGLE_DRIVE_ENABLED", "true")
    get_settings.cache_clear()

    engine = build_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    class _FakeStatus:
        enabled = True
        authenticated = True

    class _FakeDrive:
        def get_status(self):
            return _FakeStatus()

        def download_file(self, file_id: str, target_path: Path) -> Path:
            assert file_id == "drive-file-999"
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_bytes(b"\x89PNG\r\n\x1a\nfakepng")
            return target_path

    with TestingSession() as db:
        doc = SourceDocument(title="SBMPTN 2020", source_type="single_image", total_pages=1)
        db.add(doc)
        db.flush()
        sf = SourceFile(
            document_id=doc.id,
            original_filename="soal1.png",
            stored_filename="001_soal1.png",
            file_role="original_image",
            page_number=1,
            mime_type="image/png",
            file_size_bytes=123,
            sha256_hash="a" * 64,
            # Legacy Windows path from another machine, absent locally
            local_path=rf"C:\Users\Rozy\utbk-math-bank\backend\data\storage\originals\{doc.id}\001_soal1.png",
            gdrive_file_id="drive-file-999",
            storage_backend="gdrive_synced",
        )
        db.add(sf)
        db.commit()
        db.refresh(sf)

        recovered = ensure_source_file_local(
            db=db,
            source_file=sf,
            local_store=storage,
            thumbnail=False,
            gdrive=_FakeDrive(),  # type: ignore[arg-type]
        )
        assert recovered is not None
        assert recovered.exists()
        assert recovered.is_relative_to(storage.base_dir)
        assert recovered.read_bytes().startswith(b"\x89PNG")

    engine.dispose()
    get_settings.cache_clear()


def test_agent_access_key_authenticates_protected_routes_and_rejects_wrong_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_file = tmp_path / "agent_auth.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("GOOGLE_DRIVE_ENABLED", "false")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("AUTH_SECRET_KEY", "test-auth-secret-for-agent")
    monkeypatch.setenv("AGENT_ACCESS_KEY", "test-agent-bridge-secret")
    get_settings.cache_clear()

    engine = build_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    app = create_app()

    def _override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as client:
        assert client.get("/api/uploads").status_code == 401
        assert client.get("/api/uploads", headers={"X-Agent-Key": "wrong-key"}).status_code == 401
        assert (
            client.get("/api/uploads", headers={"X-Agent-Key": "test-agent-bridge-secret"}).status_code
            == 200
        )
        assert (
            client.get(
                "/api/dashboard/summary",
                headers={"Authorization": "Bearer test-agent-bridge-secret"},
            ).status_code
            == 200
        )

    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


def test_storage_upload_asset_and_sync_all_updates_drive_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_file = tmp_path / "sync_assets.db"
    storage = LocalStorageService(base_dir=tmp_path / "storage")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(storage.base_dir))
    monkeypatch.setenv("GOOGLE_DRIVE_ENABLED", "true")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("AUTH_SECRET_KEY", "test-auth-secret-sync")
    monkeypatch.setenv("AGENT_ACCESS_KEY", "test-agent-sync-key")
    get_settings.cache_clear()

    engine = build_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    monkeypatch.setattr(
        GoogleDriveService,
        "get_status",
        lambda self: DriveStatus(
            enabled=True,
            client_secrets_present=True,
            token_present=True,
            authenticated=True,
            account_email="tutor@example.com",
            status_label="connected",
            message="Connected",
        ),
    )
    upload_calls: list[str] = []

    def _fake_upload(self, local_path: Path, mime_type: str, subfolder: str = "", target_name: str | None = None):
        upload_calls.append(f"{subfolder}/{target_name or local_path.name}")
        return {
            "file_id": f"drv-{len(upload_calls)}",
            "web_view_link": f"https://drive.google.com/file/d/drv-{len(upload_calls)}/view",
        }

    monkeypatch.setattr(GoogleDriveService, "upload_file", _fake_upload)

    with TestingSession() as db:
        doc = SourceDocument(title="TPS 2025", source_type="single_image", total_pages=1)
        db.add(doc)
        db.flush()
        sf_path = storage.base_dir / "originals" / str(doc.id) / "001_scan.png"
        sf_path.parent.mkdir(parents=True, exist_ok=True)
        sf_path.write_bytes(b"\x89PNG\r\n\x1a\nlocalscan")
        sf = SourceFile(
            document_id=doc.id,
            original_filename="scan.png",
            stored_filename="001_scan.png",
            file_role="original_image",
            page_number=1,
            mime_type="image/png",
            file_size_bytes=20,
            sha256_hash="b" * 64,
            local_path=str(sf_path),
        )
        q = OriginalQuestion(question_code="UTBK-2025-TEST-1", question_latex="Soal test")
        db.add_all([sf, q])
        db.flush()

        # Diagram image NOT yet present on disk (ephemeral reset scenario)
        missing_fig = storage.base_dir / "figures" / str(q.id) / "fig_1.png"
        qimg = QuestionImage(
            question_id=q.id,
            source_file_id=sf.id,
            image_role="extracted_diagram",
            figure_label="fig_1",
            local_path=str(missing_fig),
        )
        db.add(qimg)
        db.commit()
        sf_id = sf.id
        qimg_id = qimg.id

    app = create_app()

    def _override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    headers = {"X-Agent-Key": "test-agent-sync-key"}

    with TestClient(app) as client:
        # 1. Sync-all catches existing local SourceFile without touching missing diagram
        sync_res = client.post("/api/storage/gdrive/sync-all", headers=headers)
        assert sync_res.status_code == 200
        assert sync_res.json()["synced_source_files"] == 1
        assert sync_res.json()["synced_diagrams"] == 0

        # 2. Upload-asset rehydrates missing diagram onto local disk + Drive
        rehydrate_res = client.post(
            "/api/storage/gdrive/upload-asset",
            headers=headers,
            data={"asset_type": "question_image", "asset_id": str(qimg_id)},
            files={"file": ("fig_1.png", b"\x89PNG\r\n\x1a\ndiagram", "image/png")},
        )
        assert rehydrate_res.status_code == 200
        body = rehydrate_res.json()
        assert body["saved_local"] is True
        assert body["gdrive_file_id"] == "drv-2"
        assert missing_fig.exists()

    with TestingSession() as db:
        assert db.get(SourceFile, sf_id).gdrive_file_id == "drv-1"
        assert db.get(QuestionImage, qimg_id).gdrive_file_id == "drv-2"

    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()
