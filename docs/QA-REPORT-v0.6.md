# QA v0.6.0 — 27 Desember 2026

## Status recovery dan bukti rilis saat ini
Development awal v0.6 telah berjalan, tetapi workspace utama dihapus oleh maintenance sebelum ZIP selesai. Source ini dibangun ulang dari v0.5 tersimpan dan catatan fitur. **Hasil uji di bagian ini berasal dari source pemulihan yang dirilis.** Video demo asli tetap utuh dan dirender ulang dari source pemulihan. Jangan menyamakan angka uji historis dengan akurasi source baru.

- Environment Linux Python 3.12, FFmpeg, MediaPipe 0.10.35, OpenCV contrib 5.1.0, Whisper Base CPU int8, MiniLM multilingual quantized ONNX. Instal dependency berhasil; model Face Landmarker resmi 3.758.596 bytes, SHA256 sesuai pinned model; inferensi CPU nyata. Tidak ada bobot di ZIP.
- `node tests/engine_test.mjs`: 26 assertions lulus. `python -m unittest discover -s tests -p backend_test.py -v`: 26 tests, OK. Termasuk FFmpeg actual MP4 + ZIP, B-roll, audio, crop statis vertikal dan interpolasi keyframe terverifikasi melalui piksel red/blue video hasil, VAD gating/hysteresis, association, validasi hash, fallback, focus, ring ASS, word grouping.
- QA actual UI localhost: demo 24s, SRT 6 cues, keyframe t=5 X100% Y50% tertera 1/60 dan marker timeline, preset disimpan, auto Editorial + fokus subtitle + neural landmark + cinematic, target15 max1 360p → MP4/ZIP siap, 16s (8–24), skor editorial 83, 1 motion, 0 evidence speaker/wajah (silent demo). UI menggunakan jalur editorial karena model embedding diuji lewat actual E2E.
- QA output Cinematic dengan source demo original silent 22s: empat H.264 MP4 diprobe 720×1280, 1280×720, 720×720, 1080×1920, visual frame portrait/landscape/square diperiksa. Tidak ada musik; 5 contoh cuplikan visual (comparison, ring, steps, document/risk concepts) angka dari naskah ilustrasi, bukan fakta pasar. Canvas/ASS belum pixel-identical.

### Pengujian real pada referensi
Kedua file adalah screen recording, bukan ground truth podcast asli; satu klip per file. Tidak mencetak transkrip private. Whisper Base, MiniLM dan neural landmark, Cinematic, target15, 360px short side; 3410 cue dan word timing hasil ASR, fokus "investasi saham". 3411 tanpa fokus. 

| Referensi | Cue / kata bertimestamp | Durasi klip | Sampel / wajah | AV evidence / switch | Motion |
| --- | --- | ---: | --- | --- | --- |
| 1000293410.mp4 | 11 / 54 | 12,70s | 153 / 50 | 17 / 0 | metric, metric, percentage |
| 1000293411.mp4 | 14 / 55 | 13,56s | 163 / 78 | 63 / 1 | quote, concept |

3410: landmark frames 19, Haar continuity frames 31, fallback samples 136, 15 keyframes, skor editorial 74. MP4 di ZIP diprobe H.264, dimensi dan durasi. 3411: 18 keyframes, editorial 66; ZIP intact, 1 MP4. Kedua job sukses tanpa warning pipeline. Selain E2E, inferensi landmark langsung pada 0–6 s kedua file (72 sampel masing-masing): deteksi landmark 37/36; evidence 35/34; masing-masing 0 switch. Detection/evidence bukan prediksi probabilitas/akurasi, dan tidak membuktikan pembicara yang benar.

### Pengujian awal v0.6 (sebelum maintenance, histori bukan hasil tes ZIP ini)
- Uji fixture dua wajah fase frozen 4s, transisi t2s: v0.5 32 samples/5 AV evidence, switch t3,50s; implementasi awal v0.6 48 samples/44 AV evidence, switch t2,417s. Perbedaan sampling 8 versus 12 fps, sebagian hold ketika transisi, bukan ground truth real. Fixture private dan source awal tidak lagi tersedia; belum diulang identik pada source pemulihan.
- Uji montage gabungan/repetisi screen recording 192,701s (bukan podcast raw): Base + embedding, target 15, focus, 2 MP4 12,7s/14,24s, 71 cue, 442 word timing; 5 scene. Bukan benchmark akurasi; belum diulang pada source pemulihan. 
- Render 4 rasio/resolusi dan actual UI sebelumnya juga lulus; telah diulang untuk source pemulihan seperti di atas.

## Belum diverifikasi
Windows fisik Lenovo, mobile UX lengkap, raw 3–10+ menit dengan multi-face dan ground truth, human evaluation ASR/cut/editorial, model Small dan Ollama live, stabilitas restart/cancel/resume, disk lifecycle dan pixel parity. Active speaker merupakan estimate, bukan identifikasi biometrik atau model neural AV diarization; fallback diberi label. Skor editorial bukan prediksi viral. Server hanya loopback, tanpa auth berdasarkan scope personal; jangan expose jaringan. 
