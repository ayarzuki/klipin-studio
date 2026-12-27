# QA v0.7.0 — 27 Desember 2026

## Sumber dan lingkungan
Rilis dibangun dari ZIP v0.6.0 yang sebelumnya disimpan, bukan source ephemeral. Linux container, Python 3.12, FFmpeg/FFprobe nyata, Node, FastAPI TestClient, browser Chrome cloud. Tidak mengandung user footage, private transcript, runtime journal, model weights, secrets atau .venv. Built-in demo silent original v0.3–v0.7.

## Hasil yang terverifikasi
- **31 tes backend lulus**: 26 regresi v0.6, 5 tes baru (tests/workflow_test.py). Final run 16,769 detik. Includes FFmpeg vertical/landscape/crop X/Y, keyframes, B-roll, audio, ASS dan model fallback.
- **26 pemeriksaan engine JS lulus** (15 +7 +4); node syntax check app/engine. Safe area ASS margin 14%→22% (portrait), canvas anchor berubah sejajar konsep, bukan pixel-identical.
- **Restart sungguhan**: uvicorn subprocess membuat batch 2 klip; klip 1 selesai, proses server di-kill ketika MP4 partial klip 2 ada. Server baru mendeteksi interrupted, ZIP belum bisa diunduh (409), resume pada ID sama attempt 2; klip 1 mtime tidak berubah; ZIP final dua MP4. Ini process kill, bukan power-loss test.
- **Cancel sungguhan**: FFmpeg real-time (testsrc2) dihentikan via proses registry, poll status cancelled, checkpoint tersimpan; queued job juga cancelled; resume memakai checkpoint dan attempt 2. Native model load/compute tidak bisa dipaksa berhenti seketika secara aman.
- **Stage recovery**: fixture auto selesai dengan transcript/candidates/framing-01, simulasi journal interrupted setelah checkpoint; startup/resume memakai MP4 byte & mtime yang sama. ASR stage checkpoint dibangun dalam kode, restart aktif saat ASR native belum diuji.
- **Library**: save/reopen setelah restart, per-clip MP4, source guard, disk usage, copy file ke direktori pilihan, retry copy tidak overwrite file pengguna, confirm required; hapus internal tidak menghapus sumber asli atau eksternal. Origin mutation dari domain lain ditolak.
- **Delivery**: actual ZIP 2 MP4 + masing-masing SRT/TXT + manifest; cue clip-relative tepat, empty SRT saat tidak ada transkrip. API legacy deliveryPackage=false tetap ZIP MP4 saja.
- **Browser UI (desktop)**: buka preview worker localhost, klik Coba demo, save draft (toast success), Auto clipping Editorial + 360p + framing off + SRT provided, tutup dialog ketika berjalan, antrean status Selesai, pustaka menunjukkan 2 MP4/ZIP dan ukuran, reopen draft tanpa memilih file dan reopen rencana dari job. Screenshot internal diperiksa: layout modal, tabs, per-clip files, preview dan sidebar tampil. Browser extension Lenovo tidak tersedia (timeout), sehingga bukan test perangkat fisik. Poll daftar dioptimasi agar DOM tidak dibangun ulang jika job tidak berubah.
- **Demo delivery terpisah**: source built-in 24 detik+SRT; auto Editorial, cinematic, safe caption, tracking off, CPU balanced 720p, 2 klip (16,000 dan 8,000 detik), kedua H.264 720×1280 tanpa audio karena sumber silent. ZIP CRC OK 7 entries. Visual contact sheet nyata lima frame dari MP4 pertama: quote, animated 3 steps, scene transition, caption dan 15 detik metric; subtitle naik dari sisi bawah. Ini demo grafis original dan bukan footage podcast.
- **CPU benchmark ilustratif**: render 8 detik built-in demo 720×1280 di container lokal, termasuk polling (bukan laptop Lenovo). Fast 0,67 s / 65.969 bytes; Balanced 0,73 s / 33.518 bytes; Quality 0,88 s / 46.008 bytes. Batch 24 s 9,29 s termasuk ranking, render dan ZIP saat QA paralel. Angka bukan janji kinerja atau ukuran umum; tidak mengukur RAM/GPU.

## Batas model dan privasi
v0.6 menguji Whisper Tiny/Base, embedding dan landmark pada 2 screen recording referensi (lihat QA-REPORT-v0.6.md). Pada v0.7 pengujian ulang model dengan referensi memang dimulai, tetapi pemeriksaan egress lingkungan memblokir upaya telemetri Microsoft yang tidak diperlukan. backend/privacy.py mematikan optional HF/ONNX telemetry sebelum model session; uji ulang dengan bobot Whisper/landmark lokal dan mode Editorial juga dihentikan pemeriksaan egress saat fase landmark, sehingga **tidak ada hasil end-to-end neural v0.7 yang lengkap** dan tidak ada klaim bahwa seluruh dependensi bebas telemetri. Pengujian synthetic dan SRT actual berhasil. Jangan mengizinkan telemetri untuk mengejar status lulus. Untuk privasi ketat, unduh bobot resmi lalu jalankan di mesin tanpa jaringan/terapkan proteksi egress sendiri; gunakan mode Editorial atau subtitle tersedia apabila model tidak siap.

- AI core diwarisi v0.6, bukan akurasi baru; speaker adalah estimasi, tidak ada jaminan keakuratan raw podcast. User footage screen recordings bukan raw 2-speaker annotated.
- Tidak diuji pada Windows Lenovo fisik, GPU, Ollama live, power-loss, media 2 jam, low disk, full pixel parity, semua ukuran layar dan platform safe area. Tidak ada versi rencana v0.8–v1.0; pemeliharaan sesuai kebutuhan.
- ASR abort kooperatif (stage/callback). Setelah hard kill, proses FFmpeg orphan OS bisa sementara menyisakan partial; output partial unik tidak terpublikasi, resume ulang hanya yang belum commit. Backup data dan jangan jalankan beberapa proses pada runtime yang sama.

## Reproduce

    npm test
    python -m unittest discover -s tests -p '*_test.py' -v
    python -m scripts.qa_auto path/to/authorized-video.mp4 --model base --language id --target 15 --count 2 --ranking editorial --delivery

Gunakan model yang sudah diperoleh dari sumber resmi, hindari jaringan eksternal tak perlu. Hasil pengujian lama terpisah dari v0.7.
