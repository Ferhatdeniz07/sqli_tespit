@echo off
chcp 65001 >nul
cd /d "%~dp0"
title SQLi Tespit - Kurulum
python --version || (echo Python bulunamadı. python.org adresinden 3.12 veya üstünü kurun ve "Add to PATH" kutusunu işaretleyin. & pause & exit /b 1)
python -c "import sys; sys.exit(sys.version_info < (3,12))" || (echo Python 3.12 veya üstü gerekir. & pause & exit /b 1)
echo Sanal ortam hazırlanıyor...
if not exist .venv python -m venv .venv
.venv\Scripts\python -m pip install --disable-pip-version-check -r requirements.txt || (echo Kurulum başarısız. İnternet bağlantısını denetleyin. & pause & exit /b 1)
echo.
echo Kurulum tamamlandı. Şimdi 2_BASLAT.bat dosyasını çalıştırın.
pause
