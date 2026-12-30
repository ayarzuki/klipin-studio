# QA v0.7.1 — 30 Desember 2026

Baseline: remote main v0.7.0 commit 621d2d74266a00ee9eebac4502f2068ba700c0d1, tree c9c1952802f5c19ab58c6fcadec8bf6fe537e90f identik dengan checkout lokal. Arsip [QA-REPORT-v0.7.md](QA-REPORT-v0.7.md) menyimpan pengujian lama.

## Verifikasi patch ini
- 41 Python tests lulus (31 regresi + 10 baru), Linux Python 3.12, FastAPI, FFmpeg 7.1.6; final regression sekitar 26 detik. Real server process kill, render, ZIP, resumable jobs, cancel dan library masih lulus. Test localhost explicitly trust_env=False untuk menghindari konfigurasi proxy jaringan pada loopback.
- 26 pemeriksaan engine JS lama lulus; pemeriksaan tambahan STT UI DOM double lulus: pilihan provider dari health, status key, toggle fallback, disable Whisper model, reuse SRT, mode fresh dan key hilang. Node syntax app/engine lulus.
- Fixture API: request Deepgram audio/flac (magic, Content-Length, query auth), ElevenLabs multipart FLAC (model/timing/auth), tidak mengirim nama/video sumber; speaker/time normalization, skip spacing/audio event, invalid timestamp, key missing/unknown provider, opt-in fallback, 429 fallback ke ElevenLabs, timeout/auth/empty tidak fallback, connect failure fallback, cancellation mock in-flight tidak mengulang/membuat checkpoint, provided/audio bypass.
- Nyata (bukan mock renderer): FFmpeg mengekstrak audio dari synthetic 8s MP4, fixture STT masuk ke pipeline auto, caption/speaker checkpoint, FFmpeg H.264, ZIP delivery dengan SRT; simulasi interrupted setelah asr commit dilanjutkan dengan key kosong tanpa call ulang. API response/job journal tidak mengandung fixture key; temp FLAC dihapus setelah job terminal.
- Test client HTTP memakai MockTransport, tidak ada koneksi atau biaya Deepgram/ElevenLabs. Tidak ada model download atau media pribadi.
- Browser visual smoke dicoba via Playwright, tetapi binary Chromium tidak tersedia di environment ini; hanya logic DOM double dan syntax yang terverifikasi. Jangan klaim visual/mobile browser pass.

## Belum diverifikasi
- Live Deepgram/ElevenLabs dengan API key asli dan video berizin; performa Bahasa Indonesia, mixed-language, speaker diarization ground truth, offset A/V kompleks dan durasi 2 jam.
- Network failures nyata/pembatalan HTTP live, batas/tagihan provider, API timeout, disk penuh, Windows fisik dan VPS.
- Speaker audio ID belum diasosiasikan dengan track wajah; active speaker visual tetap estimasi lama.
- Hermes, OpenCode Go, Vercel Token Pass, Docker, resource limiter/automatic retention deployment belum diimplementasikan.
- No public deployment or application login; private network access remains future requirement.

## Reproduksi
```bash
npm test
node --check dist/app.js
node --check dist/engine.js
python -m unittest discover -s tests -p '*_test.py' -v
```
Uji live opt-in dan langkah konfigurasi: [AI-PROVIDERS.md](AI-PROVIDERS.md). Gunakan hanya media berizin dan kredensial di environment server.
