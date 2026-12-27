@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 atau 3.12 belum ditemukan. Instal dari https://www.python.org/downloads/windows/
  echo Centang Add Python to PATH, lalu buka ulang file ini.
  pause
  exit /b 1
)
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo FFmpeg belum ditemukan. Instal dengan: winget install Gyan.FFmpeg
  echo Setelah instalasi, buka ulang terminal dan file ini.
  pause
  exit /b 1
)
where ffprobe >nul 2>nul
if errorlevel 1 (
  echo FFprobe belum ditemukan. Pastikan instalasi FFmpeg lengkap dan ada di PATH.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo.
echo Klipin akan berjalan di http://127.0.0.1:8765
echo Biarkan jendela ini terbuka. Tekan Ctrl+C untuk menghentikan aplikasi.
echo AI opsional: .venv\Scripts\python -m pip install -r requirements-ai.txt
".venv\Scripts\python.exe" -m backend.launcher
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo Aplikasi belum dapat dijalankan. Periksa pesan di atas.
pause
exit /b 1
