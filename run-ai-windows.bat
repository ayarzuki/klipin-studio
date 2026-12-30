@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Instal Python 3.11 atau 3.12 dari https://www.python.org/downloads/windows/ dan centang Add Python to PATH.
  pause
  exit /b 1
)
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo Instal FFmpeg lengkap: winget install Gyan.FFmpeg
  echo Setelah instalasi, buka terminal baru.
  pause
  exit /b 1
)
where ffprobe >nul 2>nul
if errorlevel 1 (
  echo FFprobe tidak ditemukan. Periksa instalasi FFmpeg.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements-ai.txt -r requirements-vision.txt
if errorlevel 1 goto fail
echo.
echo Klipin Studio v0.6 - Auto clipping dengan AI dan face tracking.
echo Model Whisper, embedding dan landmarks diunduh saat fitur pertama dipakai. Opsi Deepgram/ElevenLabs mengirim audio saja jika dipilih.
echo Jangan tutup terminal ini selama proses. Ctrl+C untuk berhenti.
".venv\Scripts\python.exe" -m backend.launcher
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup atau startup belum selesai. Periksa pesan di atas dan docs/HANDOFF.md.
pause
exit /b 1
