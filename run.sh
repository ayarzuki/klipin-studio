#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
command -v python3 >/dev/null || { echo 'Python 3.11/3.12 diperlukan.'; exit 1; }
command -v ffmpeg >/dev/null || { echo 'Instal FFmpeg terlebih dahulu.'; exit 1; }
command -v ffprobe >/dev/null || { echo 'FFprobe dari paket FFmpeg diperlukan.'; exit 1; }
if [[ ! -x .venv/bin/python ]]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install -r requirements.txt
echo 'Klipin: http://127.0.0.1:8765 — tekan Ctrl+C untuk berhenti.'
exec .venv/bin/python -m uvicorn backend.app:app --host 127.0.0.1 --port 8765
