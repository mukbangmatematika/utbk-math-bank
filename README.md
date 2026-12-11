# UTBK/SNBT Mathematics Question Bank & AI Generator

Platform privat berbasis web (*local-first Windows*, siap migrasi ke cloud) untuk digitalisasi soal UTBK/SNBT menjadi LaTeX, kurasi bank soal, generasi soal modifikasi dengan AI + verifikasi matematis, dan ekspor modul PDF.

## Status Pengembangan
- **Fase 1 (Aktif):** Fondasi aplikasi, skema database (PostgreSQL-ready & SQLite dev fallback), integrasi Google Drive OAuth 2.0, serta antarmuka Upload & Pemecahan Halaman PDF.

## Prasyarat Sistem (Windows)
1. **Python 3.11+** (disarankan via `uv`)
2. **Node.js 20+** & `npm`
3. **PostgreSQL 16 + pgvector** (direkomendasikan) — bisa diinstal via:
   - Installer resmi PostgreSQL Windows (+ ekstensi `pgvector`), **atau**
   - Docker Desktop: jalankan `docker compose up -d` dari root folder proyek ini.
   - *(Untuk uji coba cepat tanpa instalasi DB, `.env` default memakai SQLite lokal di `backend/data/utbk_local.db`.)*
4. **MiKTeX / TeX Live** (untuk kompilasi PDF di Fase 6).

## Panduan Setup Kredensial (Belum Perlu di Fase 1 jika memakai Mode Lokal)

### A. Membuat OAuth Client ID untuk Google Drive API (Gratis)
1. Buka [Google Cloud Console](https://console.cloud.google.com/) dan buat proyek baru (mis. `UTBK-Math-Bank`).
2. Masuk ke **APIs & Services → Library**, cari **Google Drive API**, lalu klik **Enable**.
3. Masuk ke **APIs & Services → OAuth consent screen**:
   - Pilih **External**, isi nama aplikasi, dan **tambahkan email Google Anda sendiri di bagian Test Users** (penting selama status masih Testing).
4. Masuk ke **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Pilih **Web application**.
   - Tambahkan **Authorized redirect URIs**: `http://127.0.0.1:8000/api/storage/gdrive/callback`.
5. Unduh file JSON kredensial dan simpan sebagai:
   `backend/secrets/google_oauth_client.json`
6. Di `backend/.env`, ubah `GOOGLE_DRIVE_ENABLED=true`, lalu hubungkan melalui halaman **AI Usage & Settings** (atau tombol *Connect Google Drive* di antarmuka).

### B. Membuat Gemini API Key (Untuk Fase 2+)
1. Buka [Google AI Studio](https://aistudio.google.com/).
2. Klik **Get API key → Create API key**.
3. Masukkan key ke `backend/.env` pada `GEMINI_API_KEY=...` (jangan pernah bagikan atau commit file `.env`).
> **Catatan:** Langganan Google One / Gemini Advanced tidak otomatis memberikan kuota Developer API. Perhatikan batasan *Free Tier* vs *Pay-as-you-go* di Google AI Studio.

## Menjalankan Aplikasi Secara Lokal
1. **Backend:**
   ```powershell
   cd backend
   copy .env.example .env
   uv venv
   .\.venv\Scripts\activate
   uv pip install -e ".[dev]"
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```
2. **Frontend:**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
3. Buka browser di `http://localhost:3000`.
