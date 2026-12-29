@echo off
chcp 65001 >nul
cd /d "%~dp0"
title SQLi Tespit - Testler
if not exist .venv\Scripts\python.exe (
  echo Önce 1_KURULUM.bat dosyasını çalıştırın.
  pause
  exit /b 1
)
.venv\Scripts\python -m pip install --disable-pip-version-check -q pytest httpx
.venv\Scripts\python -m pytest -v
pause
