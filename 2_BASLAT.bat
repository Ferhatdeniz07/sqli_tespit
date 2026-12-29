@echo off
chcp 65001 >nul
cd /d "%~dp0"
title SQLi Tespit - Sunucu
if not exist .venv\Scripts\python.exe (
  echo Önce 1_KURULUM.bat dosyasını çalıştırın.
  pause
  exit /b 1
)
.venv\Scripts\python -c "import socket,sys; sys.exit(socket.socket().connect_ex(('127.0.0.1',8000))==0)"
if errorlevel 1 (
  echo 8000 portu dolu: servis büyük olasılıkla başka bir pencerede zaten çalışıyor.
  echo Tarayıcı açılıyor. Yeniden başlatmak için önce diğer pencereyi kapatın.
  start "" http://127.0.0.1:8000
  pause
  exit /b 0
)
echo Arayüz: http://127.0.0.1:8000    API belgesi: http://127.0.0.1:8000/docs
echo Durdurmak için bu pencerede CTRL+C tuşlarına basın.
start "" /b cmd /c "%SystemRoot%\System32\ping.exe -n 7 127.0.0.1 >nul & start http://127.0.0.1:8000"
.venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
pause
