# Klipin Studio 0.7.4+podcast.1

Studio clipping **pribadi dan lokal, tanpa autentikasi, login, kredit, subscription atau billing**, untuk podcast, wawancara, edukasi, dan konten kreator. Produk independen dari Lolosin dan api-indo; nama **Klipin** masih nama kerja.

**Mulai dari sini:** [docs/README.md](docs/README.md), kemudian [docs/CURRENT-STATE.md](docs/CURRENT-STATE.md) dan [docs/HANDOFF.md](docs/HANDOFF.md). Riwayat perubahan ada di [docs/CHANGELOG.md](docs/CHANGELOG.md), rencana berikutnya di [docs/ROADMAP-PRODUK.md](docs/ROADMAP-PRODUK.md).

## Repo GitHub

Repository resmi private: [ayarzuki/klipin-studio](https://github.com/ayarzuki/klipin-studio). Gunakan branch main; lihat [docs/GITHUB.md](docs/GITHUB.md).

## Coba tanpa instalasi (mode browser)

Buka `Klipin-Studio-Preview-v0.7.4.html` dari paket rilis di Chrome/Edge desktop. Editor dan demo sudah disatukan dalam satu file HTML; impor lokal, crop, SRT, motion, export browser tersedia. Fitur mesin lokal hanya aktif ketika server dijalankan dari alamat localhost.

## Jalankan di Windows 11 / Lenovo

1. Ekstrak ZIP ke folder baru, misalnya `C:\Users\Lenovo\Documents\klipin`. Jangan timpa folder proyek lama sebelum backup.
2. Pasang Python 3.11 atau 3.12 dari [python.org](https://www.python.org/downloads/windows/). Centang Add Python to PATH.
3. Pasang FFmpeg lengkap. Di Windows Terminal: `winget install Gyan.FFmpeg`. Tutup dan buka terminal baru; cek `ffmpeg -version` dan `ffprobe -version`.
4. Untuk semua fitur otomatis, klik dua kali **run-ai-windows.bat**. Script memasang dependensi inti, Whisper, ONNX embedding, OpenCV dan MediaPipe Face Landmarker, kemudian membuka browser localhost. Untuk mode inti tanpa AI, gunakan **run-windows.bat**.
5. Akses **http://127.0.0.1:8765**. Jangan tutup jendela terminal selama mengedit. Klik `Coba demo`, lalu impor video sendiri.
6. Impor video → klik **Auto clipping** → pilih durasi, jumlah maksimum, model, strategi Smart / Neural landmark / Cinematic, fokus topik opsional, dan render ZIP → klik Mulai proses. Pada pemakaian pertama model resmi diunduh. Base default, Tiny lebih ringan. Jika unduhan gagal, impor SRT atau gunakan folder bobot CTranslate2 resmi. Untuk menambah AI pada instalasi lama gunakan enable-ai-windows.bat, lalu restart.

Alternatif PowerShell dari direktori proyek:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-ai.txt -r requirements-vision.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8765
```

Jika memiliki folder model CTranslate2 yang sah dan berisi `model.bin`, gunakan ` $env:KLIPIN_WHISPER_MODEL_DIR = 'C:\models\faster-whisper-tiny' ` sebelum menjalankan server. Pemilihan Tiny/Base/Small di UI diabaikan apabila override folder tersebut diaktifkan. Whisper lokal tidak perlu API key. Jangan memasukkan file model atau video pribadi ke Git.

## External STT (v0.7.1)
Deepgram Nova-3 dan ElevenLabs Scribe v3 tersedia di dialog Subtitle dan Auto clipping. Instal requirements.txt; set DEEPGRAM_API_KEY, ELEVENLABS_API_KEY, KLIPIN_STT_PRIMARY=deepgram di environment server lalu restart. Pilih provider, bahasa, opsional fallback cloud; audio saja dikirim jika dipilih, bukan video. API request lama tetap local. Fallback cloud dapat menambah biaya, berbeda dari signal fallback. API key configured bukan health check live. Word timing dan anonymous audio speaker labels disimpan di checkpoint. Lihat [AI-PROVIDERS.md](docs/AI-PROVIDERS.md) untuk setup Windows/Linux, privacy, error/fallback dan live QA. Tidak ada panggilan nyata dalam QA mock.

## Podcast presets (v0.7.4+podcast.1)
In **Auto clipping**, choose Clean Podcast, Cinematic Podcast, or Smart Hybrid. Clean Podcast is selected for a new install and adds a short opening still and hook selected from the clip transcript. Audio and subtitles continue during the opening. Toggle the opening off to keep a moving frame. Cinematic places grounded full-screen motion after the opening. Smart Hybrid uses at most two compact number or comparison panels, with combined duration capped at 15% of the short. Review the hook and subtitles before publishing.

## Advanced clipping & AI Control Center (v0.7.3–v0.7.4)

- Auto clipping yang lebih selektif: kandidat beragam dan tidak tumpang tindih, motion berdasarkan kutipan yang terdapat dalam klip, diarization + visual speaker fusion konservatif, smart zoom, dan penanda review. Lihat [advanced clipping](docs/ADVANCED-CLIPPING.md).
- Klik **AI Control** di sidebar lokal: atur default STT/ranking, opt-in fallback, profil dan resolusi render, review sebelum render, batas harian external request, harga estimasi opsional, riwayat penggunaan, status konfigurasi vs observasi. Default 120 menit audio / 20 run Hermes per hari UTC; nol memblokir cloud admission. Bukan billing/balance API. Lihat [panduan AI Control](docs/AI-CONTROL-CENTER.md).
- Semua cloud calls tetap explicit. Tidak ada key di UI. VPS v0.7.5 menunggu kesiapan pemilik; tetap bind localhost, akses secara privat.

## Hermes AI Director (v0.7.2)
Pilih **Hermes Director · DeepSeek V4.1 Flash** di Auto clipping setelah menyiapkan profil Hermes khusus. OpenCode Go utama dan Vercel Token Pass-scoped (AI Gateway) cadangan diatur oleh Hermes, bukan di browser. Klipin hanya mengirim hingga 24 excerpt kandidat dan menerima ID, skor editorial, reason enum; timestamp, judul, framing dan render tetap lokal. Jika AI gagal/invalid, editorial lokal melanjutkan. Default tetap Smart lokal, cloud opt-in. Lihat [docs/HERMES-DIRECTOR.md](docs/HERMES-DIRECTOR.md) dan template config/hermes; tidak ada key asli, Hermes live atau biaya provider diuji dalam patch ini.

## Smart engine dan active speaker (v0.6)

Mode Smart default memakai embedding multilingual MiniLM ONNX lokal. Bobot pertama sekitar 127 MB selain Whisper. Mode Smart/Whisper lokal tidak membutuhkan API key dan tidak mengirim transkrip ke LLM. External STT adalah opsi eksplisit. Gunakan mode Editorial bila ingin tanpa model embedding; jika bobot gagal, fallback dengan warning. Override offline: `$env:KLIPIN_SEMANTIC_MODEL_DIR = 'C:\models\minilm-multilingual'` (snapshot resmi berisi tokenizer dan ONNX sesuai platform). Framing Neural landmark memakai MediaPipe Face Landmarker resmi (unduhan awal 3,7 MB), geometri bibir temporal, blendshapes dan VAD; mode Mouth motion ringan memanfaatkan Haar, mode Face kontinuitas. Ini estimasi, bukan model AV diarization. Fokus topik opsional menambah relevansi embedding atau lexical. Motion Cinematic memiliki animasi bertahap, ring persentase, perbandingan dan ilustrasi topik original; Editorial dan Overlay tetap ada. Lihat docs/PERSONAL-WORKFLOW.md. Lihat [SMART-ENGINE.md](docs/SMART-ENGINE.md) dan [QA-REPORT.md](docs/QA-REPORT.md).

### Mode laptop ringan

Gunakan fresh venv saat berpindah versi. Jangan instal `requirements-vision.txt` dan `requirements-vision-light.txt` bersamaan: keduanya memakai namespace cv2. Jika MediaPipe tidak cocok, instal vision-light menggantikan vision-full dan pilih Mouth motion ringan. Override offline resmi:

```powershell
$env:KLIPIN_LANDMARK_MODEL_PATH = 'C:\models\face_landmarker.task'
```

Pilih label brand, format/resolusi, gaya subtitle dan tempo Kinetik/Standar. Simpan preset pribadi di browser. Untuk crop, gunakan slider X/Y atau Edit keyframe crop → waktu sumber, posisi X/Y, Tambah/perbarui. Setelah edit, render ulang; ZIP hasil awal tidak berubah.

## Analisis semantik opsional (LLM lokal)

Pasang [Ollama](https://ollama.com/) dari vendor resminya, pilih model yang benar-benar tersedia dan sesuai RAM laptop, lalu jalankan server Ollama di port default 11434. Contoh konfigurasi di PowerShell (ganti nama sesuai `ollama list`):

```powershell
$env:KLIPIN_OLLAMA_MODEL = 'qwen3:4b'
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8765
```

`Auto clipping` menyiapkan transkrip Deepgram/ElevenLabs/Whisper/SRT, memilih momen pada batas cue, melacak wajah, membuat motion graphics dan secara opsional merender semua MP4 ke ZIP. Default Smart memakai embedding konteks multilingual; Ollama hanya jika dipilih dan dikonfigurasi. Editorial tanpa bobot memakai aturan berbasis teks asli. Bukan prediksi viral. Jika transkrip gagal, opsi fallback sinyal audio / interval jelas berlabel, tanpa caption palsu atau grafis semantik. Baca [docs/AUTO-PIPELINE.md](docs/AUTO-PIPELINE.md). Tidak ada panggilan cloud LLM atau biaya token default.

## Linux/macOS

Pasang Python dan FFmpeg; jalankan `bash run.sh`. Untuk fitur AI/vision: `.venv/bin/python -m pip install -r requirements-ai.txt -r requirements-vision.txt`, lalu jalankan ulang server.

## Mode browser dan mesin lokal

| Fungsi | Browser | Server lokal |
| --- | --- | --- |
| Impor video, preview, crop manual, edit trim | Ya | Ya |
| SRT/VTT, subtitle gaya Studio/Bold/Clean, motion cards | Ya | Ya |
| B-roll gambar pengguna | Ya | Ya |
| Animasi kata | Jika tersedia word timestamps | Jika tersedia word timestamps |
| Saran klip | Aturan transkrip | Smart embedding + aturan; Ollama/Hermes opsional |
| ASR Bahasa Indonesia | Impor SRT | Deepgram Nova-3 / ElevenLabs Scribe v3 (mock QA), faster-whisper (Tiny/Base historis) |
| Auto clipping lengkap | Tidak (editor offline) | Ya: transkrip → cut → framing → motion → ZIP MP4 |
| Face-based reframe | Manual X/Y + keyframes | Neural landmark + VAD; mode ringan/face, fallback |
| Preset pribadi | Browser lokal | Browser lokal |
| Ekspor video | MediaRecorder real time; WebM atau MP4 jika didukung | FFmpeg H.264 MP4; batch ZIP maksimal 8 |
| Volume leveling dan waveform | Audio asli | loudnorm opsional + waveform sinyal nyata |
| Proyek | Draft browser dan JSON, butuh pilih sumber kembali | Draft disk lengkap dan sumber yang tersimpan |
| Antrean, resume/cancel/retry | Tidak | Ya, checkpoint per tahap dan klip |
| Pustaka, folder ekspor, cleanup | Tidak | Ya |
| Batch delivery | Tidak | MP4 + SRT + TXT + manifest (opsional) |

Batas render: 180 detik/klip, 2 jam/sumber, 1 GB unggahan lokal (dapat dikonfigurasi), enam gambar B-roll. Import direct HTTPS MP4/WebM bergantung izin CORS sumber, maksimal 300 MB. Untuk video milik sendiri di YouTube, unduh melalui YouTube Studio lalu impor; tidak ada pengunduh halaman YouTube otomatis.

## Workflow v0.7: alat pribadi, bukan SaaS

- **Antrean:** lihat status, tutup dialog tanpa membatalkan, hentikan, lanjutkan atau coba lagi. Saat server berhenti, pekerjaan aktif menjadi Terhenti pada start berikutnya. Resume memakai request/ID yang sama dan checkpoint valid; tahap yang belum selesai diulang. Hentikan FFmpeg aktif; model native berhenti pada batas callback/stage. Jangan menjalankan dua server pada satu data directory.
- **Pustaka:** tab Hasil / Draft / Sumber. Simpan proyek untuk menyimpan sumber yang diunggah dan JSON lengkap, termasuk gambar sisipan. Buka sumber atau draft tanpa memilih file lagi. Unduh ZIP, MP4 per klip atau MP4 tunggal. Hapus internal hanya dengan konfirmasi; source dilindungi jika ada draft atau pekerjaan yang bisa dilanjutkan.
- **Folder ekspor:** buat folder sendiri, misalnya `C:\Users\Lenovo\Videos\Klipin`, lalu masukkan path absolut di Pustaka. Hasil baru otomatis disalin; hasil lama dapat disalin. Tidak menimpa nama yang sudah ada; salinan pengguna tidak dihapus oleh cleanup internal. Folder kosong = penyimpanan internal saja.
- **Paket unggah:** default UI Auto clipping / batch menyertakan MP4, SRT (waktu relatif klip), TXT judul + kutipan transkrip, manifest. Tanpa transkrip SRT kosong, tidak ada kutipan yang dibuat-buat. Cek sebelum unggah manual ke akun sendiri.
- **Render:** Cepat (ultrafast/CRF25), Seimbang (veryfast/CRF22), Kualitas (medium/CRF19), CPU libx264; pada resolusi tinggi bisa berat. Safe area opsional menaikkan subtitle portrait; panduan garis preview tidak ikut ke output, bukan jaminan semua UI platform bebas overlap.

### Penyimpanan dan upgrade

Mode browser memakai file lokal; server loopback menyalin sumber ketika AI/render atau simpan draft lokal. Default v0.7 persisten: Windows `%LOCALAPPDATA%\KlipinStudio`, Linux `$XDG_DATA_HOME/klipin-studio` atau `~/.local/share/klipin-studio`, macOS `~/Library/Application Support/KlipinStudio`. Override `KLIPIN_DATA_DIR` menunjuk folder yang diinginkan (backup dahulu). Versi lama memakai direktori sementara `klipin-studio-data`; **tidak dipindah atau dihapus otomatis**. Salin folder lama secara manual atau set override, setelah menghentikan versi lama; file sumber lama dapat terlihat, hasil legacy tanpa jurnal tidak terindeks otomatis. Gunakan hanya satu proses/worker, jangan expose ke LAN/internet karena sengaja tanpa autentikasi. Model download resmi pada pemakaian pertama; telemetri Hugging Face/ONNX opsional dinonaktifkan dalam backend, namun kontrol egress QA menemukan upaya telemetri dependensi sehingga jangan menganggap semua library bebas telemetri. Untuk privasi ketat, unduh bobot resmi dan jalankan tanpa jaringan. Lihat QA-REPORT. Jika memilih Deepgram/ElevenLabs, FLAC audio dikirim ke provider sesuai kebijakan privasi dan kuota mereka; video penuh tidak dikirim; jika memilih Hermes Director, excerpt transkrip dan focus dikirim melalui Hermes ke provider LLM pilihan. Agent dapat menyimpan sesi; gunakan profil terisolasi. SRT/Whisper tidak mengirim audio ke cloud; Ollama opsional hanya localhost. Backup data secara berkala; batch menyimpan MP4 internal dan ZIP sehingga perlu ruang ekstra.

## Verifikasi

```bash
npm test
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -p '*_test.py' -v
```

Lihat [docs/QA-REPORT.md](docs/QA-REPORT.md) untuk hasil v0.7.4+podcast.1 dan riwayat v0.7.3–v0.7.4 dan [arsip v0.6](docs/QA-REPORT-v0.6.md). Raw podcast anotasi, Windows fisik, GPU, Ollama hidup dan parity piksel lengkap belum tervalidasi. Ini checkpoint lokal pribadi, bukan deployment publik. Tidak ada target v0.8 hingga v1.0.
