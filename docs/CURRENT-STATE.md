# Kondisi terakhir — v0.7.0 (27 Desember 2026)

Source checkpoint dari ZIP v0.6 yang tersimpan, bukan rekonstruksi. Produk lokal pribadi. Scope akhir: **v0.7**, tanpa rencana v0.8–v1.0 dan tanpa autentikasi.

## Implemented
- v0.6 pipeline Whisper/Smart multilingual dan fokus, active speaker estimasi neural landmark + VAD, fallback Haar/audio, Cinematic/Editorial/Overlay, subtitle kinetik, crop X/Y dan keyframes. Tidak mengklaim prediksi viral/diarization ground truth.
- v0.7 journal request/record/result, status interrupted, checkpoint ASR/transcript/ranking/framing dan MP4 per klip. Cancel FFmpeg; retry/resume di Antrean. Output atomic/partial tersembunyi.
- Pustaka sumber/draft/hasil, folder ekspor, cleanup terkonfirmasi, storage stats, reopen source dan draft lengkap. Batch delivery MP4/SRT/TXT/manifest dan per-clip MP4. Draft schema7 membaca 3–6. CPU render profiles, subtitle safe area, guide/preset.
- Default runtime persisten OS, override KLIPIN_DATA_DIR, tidak migrasi temp lama otomatis. No public network bind/auth.

## Verifikasi dan batas
Lihat QA-REPORT.md. Regresi dan pengujian v0.7 menggunakan FFmpeg nyata dan real server kill; browser UI demo berhasil. Uji neural aktual v0.7 tidak selesai karena blokir upaya telemetry eksternal; QA v0.6 ada di arsip dan bukan bukti v0.7. QA raw podcast anotasi, Windows fisik, GPU, Ollama, exact Canvas/ASS parity, disk penuh/power loss belum tervalidasi. Model baru tidak direkonstruksi dari referensi. ZIP dan MP4 internal membutuhkan ruang ganda; cleanup manual. Satu instance server per runtime; model native cancellation cooperatively.

Source utama: backend/app.py, jobs.py, library.py, privacy.py, editorial.py, speaker.py, landmarks.py, automation.py, dist/app.js, engine.js, index.html, styles.css; tests/workflow_test.py, scripts/qa_auto.py. Simpan ZIP rilis dan doc sebagai checkpoint durabel; jangan mengandalkan workspace.
