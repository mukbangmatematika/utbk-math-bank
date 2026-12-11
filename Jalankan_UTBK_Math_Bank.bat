@echo off
title Launcher UTBK Math Bank
echo Menyalakan Backend (FastAPI) dan Frontend (Next.js)...

start "UTBK Math Bank - Backend (Port 8000)" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0start_backend.ps1"
start "UTBK Math Bank - Frontend (Port 3000)" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0start_frontend.ps1"

echo Menunggu server siap lalu membuka browser...
timeout /t 5 /nobreak >nul
start "" "http://localhost:3000"
