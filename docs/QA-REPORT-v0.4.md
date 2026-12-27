# Laporan pengujian 0.4.0

Tanggal 27 Desember 2026. Environment cloud Linux, Python 3.12, FFmpeg 7.1.6, Node 24, faster-whisper 1.2.1, OpenCV headless 4.14.0.94, CPU int8. Uji Windows fisik belum dilakukan.

## Regresi otomatis (lulus)

- `node --check dist/app.js`; `node --check dist/engine.js`; `python -m py_compile backend/*.py` — lulus.
- `node tests/engine_test.mjs` — **15 assertions lulus**: SRT, trim/rebase, reject timestamp, kandidat, motion including comparison/percentage/concept, x/y interpolation.
- `python -m unittest discover -s tests -p backend_test.py -v` — **14 tests OK**: regresi v0.3 (real H.264, AAC, SRT, B-roll pixel, range validation, upload, playback range, ZIP, waveform), plus planner grounded spoken numbers, one-click real two-MP4 ZIP, strict/fallback without speech, RMS actual audio. Uji biasa tidak perlu download model.
- Pemrosesan Tiny/Base tidak menggunakan model pengganti. Whisper pertama gagal karena SOCKS support; setelah instal socksio model termuat, tetapi PyAV incompatibility metadata_errors menolak decode. Diganti decode FFmpeg PCM 16 kHz, ASR berhasil.

## Uji end-to-end video nyata (Tiny)

Video referensi berupa screen recording/comparison yang sudah mengandung UI/overlay, bukan raw video produksi. Hanya dipakai lokal QA; tidak masuk ZIP sumber.

| Input | Hasil transkrip | Hasil auto | Face samples | Motion | MP4 |
| --- | --- | --- | --- | --- | --- |
| Referensi A (28.25 s) | 6 cue, 60 words timing | 2 klip (11.87 s dan 8.93 s) | 13/36 dan 12/27 | 3 concept cutaways | 2 × 360×640 H.264/AAC |
| Referensi B (19.895 s) | 7 cue, 56 words timing | 1 klip 15.57 s | 20/47 | 1 percentage bar | 1 × 360×640 H.264/AAC |

ffprobe memverifikasi video codec, audio codec, dimensi, dan durasi. Frame hasil face dan motion diperiksa: cutaway topic benar-benar mengganti frame, bar persentase terlihat, caption word-highlight terlihat. Source sudah split screen/editor, jadi crop tidak bisa menghapus seluruh UI referensi. Model Tiny salah mengenali beberapa istilah Indonesia/Inggris; akurasi formal tidak diukur. Perlu review sebelum publish.

**Uji tambahan Base** (referensi B, bobot Base resmi melalui override direktori): 11 cue, 54 words timing, 1 klip ~15.5 s, 19/47 face detections, 2 motion (metric/percentage), ZIP MP4 status done tanpa warning. Model Base default UI untuk kualitas, Tiny pilihan hemat. Tidak mengklaim Base selalu lebih akurat tanpa benchmark.

## UI browser
- Preview mesin lokal via browser Chrome: Coba demo 24 s tanpa audio (SRT ada), dialog Auto clipping (15 s, 360p), real progress, dua klip 12s, motion masing-masing, ZIP selesai. Klik klip kedua mengubah rentang menjadi 12–24 dan track Motion menjadi 15 detik. Klik unduh ZIP menginisiasi unduhan. Server benar-benar menghasilkan ZIP; browser unduhan tidak dimaterialisasi ulang untuk ffprobe (API output diuji secara terpisah).
- Screenshot dialog diperiksa, mode/opsi/model terbaca. Tidak diuji perangkat mobile fisik, Chrome headless lokal terpisah tidak memiliki binary; gunakan browser preview resmi. Perubahan planner terakhir memprioritaskan numeric/concept scene dan title overlay default mati; regression lulus.
- Portabel HTML dibangun ulang dari source editor; inline module lulus node --check dan demo embedded diverifikasi. Paket offline tidak mengaktifkan backend.

**Sample rilis**: demo visual original tanpa audio dengan SRT bawaan diproses melalui Auto API versi terakhir, 2 rencana @12 detik, 3 scene (quote, steps, metric). Satu klip contoh 12 detik dirender 720×1280 H.264 (ffprobe lulus). File contoh terpisah, bukan video referensi.

## Pending dan batas
- Uji 3–10 menit raw recording, kualitas ASR Base/Small per bahasa/noise, konsistensi cut dan audio sinkron; model Small belum dijalankan.
- Haar face continuity bukan active speaker diarization; shot cuts perkiraan; uji multi-person, occlusion, landscape/portrait dan durasi panjang. Jangan klaim identifikasi pembicara.
- Motion cutaway template, bukan generative illustrations; jumlah scene bergantung ucapan; motion/nilai harus diperiksa. Visual canvas vs ASS tidak pixel-identical. Uji 720/1080, mobile layout, roundtrip schema 4 dan edit ulang kompleks.
- Ollama adapter belum diuji dengan model hidup. Tidak ada auth, per-user storage, billing, scheduler durable atau live deployment.
- Site Git gagal TLS pada checkpoint v0.3; tidak dibypass. Fokus pipeline lokal. Bobot dan video pengguna tidak masuk rilis.

## Reproduksi

Baca AUTO-PIPELINE.md / README. Install requirements-dev untuk TestClient. `python -m scripts.qa_auto path/to/video.mp4 --model base --language id --target 15 --count 2` menjalankan pipeline nyata dalam runtime sementara dan mencetak jumlah saja, tanpa private transcript. Model pertama perlu koneksi resmi atau override folder model yang valid.
