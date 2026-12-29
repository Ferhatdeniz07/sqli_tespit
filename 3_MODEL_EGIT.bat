@echo off
chcp 65001 >nul
cd /d "%~dp0"
title SQLi Tespit - Model egitimi
if not exist .venv\Scripts\python.exe (
  echo Önce 1_KURULUM.bat dosyasını çalıştırın.
  pause
  exit /b 1
)
echo Beş model eğitiliyor. Birkaç dakika sürebilir.
.venv\Scripts\python -m ml.train
pause
