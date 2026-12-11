"""Real Google Drive API v3 & OAuth 2.0 integration (never simulated)."""

from dataclasses import dataclass
import io
import json
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.system import SystemSetting

GOOGLE_DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive.file"]

GDRIVE_TOKEN_SETTING_KEY = "gdrive_oauth_token"
GDRIVE_PKCE_SETTING_KEY = "gdrive_pkce_states"

DRIVE_SUBFOLDERS = (
    "01_Original_Sources",
    "02_Extracted_Figures",
    "03_Exported_Modules",
    "04_Database_Backups",
)


@dataclass
class DriveStatus:
    enabled: bool
    client_secrets_present: bool
    token_present: bool
    authenticated: bool
    account_email: str | None
    status_label: str
    message: str


class GoogleDriveService:
    """Manages OAuth 2.0 flow and file synchronization with Google Drive API v3."""

    def __init__(self, db: Session | None = None) -> None:
        self.settings = get_settings()
        self._db = db
        self.client_secrets_path = Path(self.settings.google_oauth_client_secrets_file).resolve()
        self.token_path = Path(self.settings.google_oauth_token_file).resolve()

    def _db_get_setting(self, key: str) -> dict | None:
        try:
            if self._db is not None:
                row = self._db.get(SystemSetting, key)
                return dict(row.value_json) if row and isinstance(row.value_json, dict) else None
            with SessionLocal() as db:
                row = db.get(SystemSetting, key)
                return dict(row.value_json) if row and isinstance(row.value_json, dict) else None
        except Exception:
            return None

    def _db_set_setting(self, key: str, value: dict) -> None:
        try:
            if self._db is not None:
                row = self._db.get(SystemSetting, key)
                if row:
                    row.value_json = value
                else:
                    self._db.add(SystemSetting(key=key, value_json=value))
                self._db.commit()
                return
            with SessionLocal() as db:
                row = db.get(SystemSetting, key)
                if row:
                    row.value_json = value
                else:
                    db.add(SystemSetting(key=key, value_json=value))
                db.commit()
        except Exception:
            pass

    def _db_delete_setting(self, key: str) -> bool:
        try:
            if self._db is not None:
                row = self._db.get(SystemSetting, key)
                if row:
                    self._db.delete(row)
                    self._db.commit()
                    return True
                return False
            with SessionLocal() as db:
                row = db.get(SystemSetting, key)
                if row:
                    db.delete(row)
                    db.commit()
                    return True
                return False
        except Exception:
            return False

    def _load_client_config(self) -> dict | None:
        if self.client_secrets_path.exists():
            try:
                data = json.loads(self.client_secrets_path.read_text(encoding="utf-8"))
                return data if isinstance(data, dict) else None
            except Exception:
                return None
        raw = (self.settings.google_oauth_client_secrets_json or "").strip()
        if raw:
            try:
                data = json.loads(raw)
                return data if isinstance(data, dict) else None
            except Exception:
                return None
        return None

    def _has_client_secrets(self) -> bool:
        return self._load_client_config() is not None

    def _load_token_info(self) -> dict | None:
        # Check local file first if explicitly written, or DB for cloud persistence
        db_val = self._db_get_setting(GDRIVE_TOKEN_SETTING_KEY)
        if db_val:
            return db_val
        if self.token_path.exists():
            try:
                data = json.loads(self.token_path.read_text(encoding="utf-8"))
                return data if isinstance(data, dict) else None
            except Exception:
                return None
        raw = (self.settings.google_oauth_token_json or "").strip()
        if raw:
            try:
                data = json.loads(raw)
                return data if isinstance(data, dict) else None
            except Exception:
                return None
        return None

    def _load_credentials(self) -> Credentials | None:
        info = self._load_token_info()
        if not info:
            return None
        creds = Credentials.from_authorized_user_info(info, GOOGLE_DRIVE_SCOPES)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            self._save_credentials(creds)
        return creds if creds and creds.valid else None

    def _save_credentials(self, creds: Credentials) -> None:
        raw_json = creds.to_json()
        try:
            self._db_set_setting(GDRIVE_TOKEN_SETTING_KEY, json.loads(raw_json))
        except Exception:
            pass
        try:
            self.token_path.parent.mkdir(parents=True, exist_ok=True)
            self.token_path.write_text(raw_json, encoding="utf-8")
        except Exception:
            pass

    def get_status(self) -> DriveStatus:
        """Inspect real configuration and OAuth state without faking connectivity."""
        secrets_exists = self._has_client_secrets()
        token_exists = self._load_token_info() is not None

        if not self.settings.google_drive_enabled:
            return DriveStatus(
                enabled=False,
                client_secrets_present=secrets_exists,
                token_present=token_exists,
                authenticated=False,
                account_email=None,
                status_label="local_only",
                message=(
                    "Google Drive sync is disabled (GOOGLE_DRIVE_ENABLED=false). "
                    "Files are stored safely in local storage."
                ),
            )

        if not secrets_exists:
            return DriveStatus(
                enabled=True,
                client_secrets_present=False,
                token_present=token_exists,
                authenticated=False,
                account_email=None,
                status_label="missing_client_secrets",
                message=(
                    f"Missing OAuth client JSON at {self.client_secrets_path} or GOOGLE_OAUTH_CLIENT_SECRETS_JSON. "
                    "Download Web Application OAuth credentials from Google Cloud Console."
                ),
            )

        try:
            creds = self._load_credentials()
        except Exception as exc:  # pragma: no cover - requires live OAuth error
            return DriveStatus(
                enabled=True,
                client_secrets_present=True,
                token_present=token_exists,
                authenticated=False,
                account_email=None,
                status_label="token_error",
                message=f"Saved OAuth token could not be refreshed: {exc}",
            )

        if not creds:
            return DriveStatus(
                enabled=True,
                client_secrets_present=True,
                token_present=token_exists,
                authenticated=False,
                account_email=None,
                status_label="awaiting_oauth",
                message="Client secrets found. Complete OAuth sign-in to connect your 2 TB Google Drive.",
            )

        email = None
        try:
            service = build("drive", "v3", credentials=creds, cache_discovery=False)
            about = service.about().get(fields="user(emailAddress)").execute()
            email = about.get("user", {}).get("emailAddress")
        except Exception as exc:  # pragma: no cover - requires live API
            return DriveStatus(
                enabled=True,
                client_secrets_present=True,
                token_present=True,
                authenticated=False,
                account_email=None,
                status_label="connection_error",
                message=f"Authenticated token failed Drive API check: {exc}",
            )

        return DriveStatus(
            enabled=True,
            client_secrets_present=True,
            token_present=True,
            authenticated=True,
            account_email=email,
            status_label="connected",
            message=f"Connected to Google Drive as {email or 'authenticated user'}.",
        )

    def _pkce_state_path(self) -> Path:
        return self.token_path.parent / ".oauth_pkce_state.json"

    def _save_pkce_verifier(self, state: str, code_verifier: str | None) -> None:
        if not state or not code_verifier:
            return
        existing: dict[str, str] = {}
        db_existing = self._db_get_setting(GDRIVE_PKCE_SETTING_KEY)
        if db_existing:
            existing.update({str(k): str(v) for k, v in db_existing.items()})
        store_path = self._pkce_state_path()
        if not existing and store_path.exists():
            try:
                existing = json.loads(store_path.read_text(encoding="utf-8"))
            except Exception:
                existing = {}
        existing[state] = code_verifier
        # Keep only the 10 most recent pending states
        if len(existing) > 10:
            for k in list(existing.keys())[:-10]:
                existing.pop(k, None)
        self._db_set_setting(GDRIVE_PKCE_SETTING_KEY, existing)
        try:
            store_path.parent.mkdir(parents=True, exist_ok=True)
            store_path.write_text(json.dumps(existing), encoding="utf-8")
        except Exception:
            pass

    def _pop_pkce_verifier(self, state: str | None) -> str | None:
        if not state:
            return None
        verifier: str | None = None
        db_existing = self._db_get_setting(GDRIVE_PKCE_SETTING_KEY)
        if db_existing and state in db_existing:
            verifier = str(db_existing.pop(state))
            if db_existing:
                self._db_set_setting(GDRIVE_PKCE_SETTING_KEY, db_existing)
            else:
                self._db_delete_setting(GDRIVE_PKCE_SETTING_KEY)

        store_path = self._pkce_state_path()
        if store_path.exists():
            try:
                existing: dict[str, str] = json.loads(store_path.read_text(encoding="utf-8"))
            except Exception:
                existing = {}
            file_verifier = existing.pop(state, None)
            if verifier is None:
                verifier = file_verifier
            if existing:
                store_path.write_text(json.dumps(existing), encoding="utf-8")
            else:
                store_path.unlink(missing_ok=True)
        return verifier

    def build_oauth_flow(
        self, state: str | None = None, code_verifier: str | None = None
    ) -> Flow:
        """Create a Google OAuth 2.0 Flow from the configured client secrets JSON."""
        if self.client_secrets_path.exists():
            return Flow.from_client_secrets_file(
                str(self.client_secrets_path),
                scopes=GOOGLE_DRIVE_SCOPES,
                redirect_uri=self.settings.google_oauth_redirect_uri,
                state=state,
                code_verifier=code_verifier,
            )
        client_config = self._load_client_config()
        if not client_config:
            raise FileNotFoundError(
                f"Google OAuth client secrets not found at {self.client_secrets_path} or GOOGLE_OAUTH_CLIENT_SECRETS_JSON"
            )
        return Flow.from_client_config(
            client_config,
            scopes=GOOGLE_DRIVE_SCOPES,
            redirect_uri=self.settings.google_oauth_redirect_uri,
            state=state,
            code_verifier=code_verifier,
        )

    def create_authorization_url(self) -> tuple[str, str]:
        """Generate an OAuth consent URL and persist PKCE code_verifier for callback exchange."""
        flow = self.build_oauth_flow()
        auth_url, state = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        self._save_pkce_verifier(state, getattr(flow, "code_verifier", None))
        return auth_url, state

    def exchange_code(self, code: str, state: str | None = None) -> None:
        """Exchange OAuth authorization code for refreshable credentials using saved PKCE verifier."""
        verifier = self._pop_pkce_verifier(state)
        flow = self.build_oauth_flow(state=state, code_verifier=verifier)
        flow.fetch_token(code=code)
        self._save_credentials(flow.credentials)

    def _get_drive_client(self) -> Any:
        creds = self._load_credentials()
        if not creds:
            raise RuntimeError("Google Drive is not authenticated.")
        return build("drive", "v3", credentials=creds, cache_discovery=False)

    def _find_or_create_folder(self, service: Any, name: str, parent_id: str | None = None) -> str:
        safe_name = name.replace("'", "\\'")
        query = f"name='{safe_name}' and mimeType='application/vnd.google-apps.folder' and trashed=false"
        if parent_id:
            query += f" and '{parent_id}' in parents"

        resp = service.files().list(q=query, spaces="drive", fields="files(id, name)").execute()
        files = resp.get("files", [])
        if files:
            return files[0]["id"]

        metadata: dict[str, Any] = {
            "name": name,
            "mimeType": "application/vnd.google-apps.folder",
        }
        if parent_id:
            metadata["parents"] = [parent_id]
        created = service.files().create(body=metadata, fields="id").execute()
        return created["id"]

    def ensure_folder_hierarchy(self) -> dict[str, str]:
        """Ensure the root app folder and standard subfolders exist on Google Drive."""
        service = self._get_drive_client()
        root_id = self._find_or_create_folder(service, self.settings.google_drive_root_folder_name)
        folders = {"root": root_id}
        for sub in DRIVE_SUBFOLDERS:
            folders[sub] = self._find_or_create_folder(service, sub, parent_id=root_id)
        return folders

    def upload_file(
        self,
        local_path: Path,
        mime_type: str,
        subfolder: str = "01_Original_Sources",
        target_name: str | None = None,
    ) -> dict[str, str]:
        """Upload a local file to the designated Google Drive subfolder."""
        folders = self.ensure_folder_hierarchy()
        parent_id = folders.get(subfolder, folders["root"])
        service = self._get_drive_client()

        file_metadata = {
            "name": target_name or local_path.name,
            "parents": [parent_id],
        }
        media = MediaFileUpload(str(local_path), mimetype=mime_type, resumable=True)
        uploaded = (
            service.files()
            .create(body=file_metadata, media_body=media, fields="id, webViewLink")
            .execute()
        )
        return {
            "file_id": uploaded["id"],
            "web_view_link": uploaded.get("webViewLink", ""),
        }

    def download_file(self, file_id: str, target_path: Path) -> Path:
        """Download a file from Google Drive to target_path atomically."""
        service = self._get_drive_client()
        target_path.parent.mkdir(parents=True, exist_ok=True)
        partial = target_path.with_name(f"{target_path.name}.partial")
        try:
            request = service.files().get_media(fileId=file_id)
            with io.FileIO(partial, "wb") as fh:
                downloader = MediaIoBaseDownload(fh, request)
                done = False
                while not done:
                    _, done = downloader.next_chunk()
            partial.replace(target_path)
            return target_path
        except Exception:
            partial.unlink(missing_ok=True)
            raise

    def disconnect(self) -> bool:
        """Remove persisted OAuth tokens (DB and local file) to disconnect Google Drive."""
        removed_db = self._db_delete_setting(GDRIVE_TOKEN_SETTING_KEY)
        removed_file = False
        if self.token_path.exists():
            self.token_path.unlink()
            removed_file = True
        return removed_db or removed_file
