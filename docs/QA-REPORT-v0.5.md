# Laporan pengujian 0.5.0

Tanggal 27 Desember 2026. Cloud Linux, Python 3.12, FFmpeg, Node, faster-whisper dan OpenCV, ONNXRuntime CPU. Windows fisik belum diuji. Riwayat v0.4 dipertahankan di QA-REPORT-v0.4.md.

## Regresi

- Syntax JS (dist/app.js, dist/engine.js) dan backend py_compile: lulus.
- Node engine: 15 pemeriksaan lama + 7 baru = **22 assertions lulus**. Motion numeric scale, ambiguous unit, persentase, layout serta SRT/crop regression.
- Python unittest: **18 test lulus** (14 lama + 4 baru): real MP4 H.264/AAC, ZIP, SRT, keyframe, waveform, B-roll pixel, silent handling, one click, editorial failure fallback, nonoverlap, ratios, speaker speech gating + hysteresis, keyframe compression.
- Model nyata MiniLM 384 dimensi, cosine contoh terkait Indonesia ~0.484 vs tidak terkait ~-0.007. Ini sanity check embedding, bukan evaluasi akurasi penilaian klip. Model resmi berhasil dimuat; bukan mock pada end-to-end.

## Real-model E2E — model Base + smart embedding + speaker + editorial + render ZIP

Input adalah dua screen recording referensi yang sudah diedit/split-screen (bukan dua raw angle). Uji target 15 s, maksimal 2 klip, 360p, strict transkrip. Hasil final:

| Input | ASR | Klip MP4 | Wajah/sampel | Bukti AV / sampel | Multi-face | Keyframes | Motion |
|---|---|---|---|---|---|---|---|
| B 19.895 s | 11 cue, 54 words | 1 x 12.70 s | 34/102 | 8/102 | 0 | 12 | 3 editorial (metric, metric, percentage) |
| A 28.25 s | 14 cue, 55 words | 1 x 13.56 s | 38/109 | 15/109 | 23 | 28 | quote overlay + concept editorial |

Keduanya memakai faster-whisper + embedding (bukan fallback), Silero VAD, ZIP berisi MP4, tanpa job warning; pemeriksaan ZIP checksum. 0 pergantian AV terdeteksi di kedua klip terpilih. Maks 2 bukan jaminan; batas nonoverlap & score memilih masing-masing 1. Referensi bukan raw dan dapat berisi wajah yang sama beberapa kali, crop/overlay sumber tidak dapat sepenuhnya dihilangkan. Tidak ada ground truth ASR/active speaker. Motion/angka tetap harus dicek.

## Active speaker QA kontrol

Private fixture 4 s: dua cuplikan dari reference, kiri bergerak (0–2s) sementara kanan frozen, lalu sebaliknya (2–4s), audio dipotong dan digabung sesuai cuplikan. Ini komposisi diagnostik, bukan percakapan alami; tidak dibundel.
- 32 frame sample, 32 deteksi wajah, 24 multi-face, 32 speech samples, 5 frame evidence AV, 27 fallback.
- Evidence speaker ID 1 pada 0.25–0.75s, ID 2 pada 3.50–4.00s. Satu pergantian evidence sesuai dua fase, terlambat sekitar 1.5 s setelah transisi fixture; posisi crop awal kiri (x .05), akhir kanan (x .84). Fallback mulai bergeser sebelum transisi karena wajah kiri hilang dari detector.
- Hasil membuktikan jalur switch berjalan, bukan kualitas siap produksi; coverage rendah dan fallback bisa memilih wajah lain. Uji long-form raw multi-person dengan anotasi manusia wajib sebelum claim akurasi. Jangan menyebut angka evidence sebagai confidence percentage.

## Browser QA

- Chrome pada preview mesin lokal: dialog opsi Smart/active speaker/editorial tersedia, demo 24s tanpa audio + 6 cue SRT, AI embedding nyata target 15s/360p, progress nyata, **2 MP4** (16s dan 8s) + 4 motion cards. Hasil menampilkan skor editorial 88 dan 71, hook/context/closure/coherence dan status **0 bukti speaker**, bukan deteksi palsu. Speaker lane tampil dengan fallback; playback frame 3 langkah editorial terlihat. Klik download ZIP diinisiasi; isi ZIP diuji terpisah melalui API.
- UI screenshot diperiksa. Dialog dapat scroll, options terbaca, timeline lima lane. Uji terakhir UI pada build sebelum polish label track count, tone help dan tuning threshold tracker; perubahan final diuji syntax/regresi.
- Mode browser standalone dibangun dari source yang sama; backend tidak aktif di HTML offline.

## Sample rilis dan visual MP4

Sample original silent 22 s (720x1280 H.264) dirender via API dari cue contoh buatan: comparison 100 juta vs 1 miliar bar 1:10, 25% gauge, 3 langkah tiles, document dan risk vector. ffprobe durasi/dimensi/codec dan lima frame visual diperiksa. Angka ilustrasi, bukan fakta perusahaan. Tidak ada user media, musik, bobot model atau data pribadi pada output rilis.

## Pending

- Raw 3–10 menit: ASR accuracy, label speaker, switch lag, ambiguity, crop quality, cut reviewer, benchmark smart vs rules; Tiny/Base jalan, Small belum. Model neural AV/diarization belum.
- Windows fisik, 1080p/landscape/square editorial parity, mobile, schema 5 full roundtrip; Ollama live belum. Motion template procedural, bukan model generatif gambar/video.
- Cancel/retry, durable jobs, retention, auth/billing, cloud workers belum. Site privat tidak live; source Git TLS gagal sebelumnya, tidak dibypass.

## Reproduksi

`python -m unittest discover -s tests -p backend_test.py -v`; `npm test`; setelah install model deps, `python -m scripts.qa_auto "path/to/raw.mp4" --model base --language id --target 15 --count 2`. Laporan mencetak aggregate diagnostics saja; baca SMART-ENGINE dan AUTO-PIPELINE.
