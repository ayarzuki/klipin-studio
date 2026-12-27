@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 atau 3.12 belum ditemukan. Lihat README.md.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements-ai.txt -r requirements-vision.txt
if errorlevel 1 goto fail
echo AI transcription, embedding, neural landmarks dan face detection terpasang.
echo Model Whisper diunduh ketika transkripsi pertama diminta.
echo Jalankan run-windows.bat. Tutup mesin Klipin yang masih terbuka sebelum restart.
pause
exit /b 0
:fail
echo Instalasi AI gagal. Baca pesan error dan README.md.
pause
exit /b 1
