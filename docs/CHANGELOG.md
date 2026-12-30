# Changelog

Versi menggunakan versi produk, bukan versi deployment. Tulis entri baru paling atas pada tiap sesi.

## 0.7.4+podcast.1 — 30 Desember 2026 — Podcast presets
- Clean Podcast becomes the Auto Clipping default. Disable graphics and brand. Optionally render an opening still from the tracked source frame, with an on-clip subtitle hook for up to two seconds. Original audio and subtitle timing continue.
- Cinematic Podcast retains grounded full-screen motion scenes after the intro. Smart Hybrid selects at most two numeric/comparison cards, caps their combined duration at 15% of the clip, and displays compact panels.
- Hook selection uses only complete cue text or fully contained timed words inside the selected clip. If none qualifies, show the opening still without a title and flag it for review. No generated hook wording.
- Preview and FFmpeg use the same opening duration and crop sample. Legacy direct-render titles keep their full-range behavior when the opening option is off. Requests persisted before this patch receive `podcastPreset=legacy` on resume.
- Validation: `npm test` and the complete Python suite pass, including a real FFmpeg export for compact Smart Hybrid. Live provider, audio accuracy, Windows laptop and native browser rendering remain unverified. See QA-REPORT.md.

## 0.7.4 — 30 Desember 2026 — Personal AI Control Center
- Sidebar AI Control: provider configuration vs observed outcomes, explicit Hermes read-only preflight, persistent route/defaults/presets, review-first, local guardrail 120 STT minutes and 20 Hermes admissions per UTC day by default, owner-editable including zero.
- Atomic usage journal across jobs/restarts, separate provider fallback attempts, conservative unknown/pending accounting, no repeat admission for saved checkpoints. Rate snapshot & partial USD estimate only with owner-supplied rates and reported fields; no billing, credit, or balance API.
- Review flags from recent jobs, failures, usage; no secrets, no public access/auth. See AI-CONTROL-CENTER, CURRENT-STATE, QA, HANDOFF. VPS deferred until owner ready.

## 0.7.3 — 30 Desember 2026 — Advanced clipping
- More diverse cue-bounded candidates, context/coverage/duration/closure heuristics, nonoverlap and lexical near-duplicate removal. Hermes optional selects existing motion IDs only; durable frozen pool. No new facts or generated times.
- Grounded motion with conservative numeric caveats, maximum four cutaways and coverage budget. Within-shot diarization + independent mouth-motion evidence fusion, hysteresis/conflict/silence/reset safeguards, separate diagnostics.
- Smart zoom up to 112% automatic on stable single face, manual 100–125% in preview and render. Quality review flags, literal excerpt and export description. No claim of measured viral potential or verified face identity.
- Existing 53 tests passed before v0.7.4; combined regression and new tests in QA report. Docs/ADVANCED-CLIPPING.md.

## 0.7.2 — 30 Desember 2026 — Hermes AI Director
- Optional rankingMode=hermes via authenticated loopback Runs API with dedicated profile. Config templates set OpenCode Go DeepSeek V4.1 Flash primary and AI Gateway Vercel Token Pass-scoped DeepSeek V4.1 Flash 1214 fallback. No direct LLM calls by Klipin.
- Bounded 24 candidate alternatives, lexical focus, original ranges/title, strict JSON ID/int score/reason enum and nonoverlap. Invalid plan, unexpected route, timeout/offline → editorial lokal with warning.
- Preflight profile alias/advertised tools, disabled tools/memory/auto-title/bounded iteration/retry template, private OS isolation guidance. One submission per job; intent/run ID checkpoint; stop best-effort, known ID poll/reuse; audit actual provider/model and reported token counts. No raw model response or key in audit.
- UI selectable Director, configured not online, explicit consent to transcript excerpts/focus, actual route/fallback display. Default legacy remains Smart/local, Deepgram/ElevenLabs/Whisper/SRT unchanged. No new dependency or app login.
- 53 Python tests (12 new) + JS engine and DOM controls passed, actual FFmpeg ZIP via mock Hermes. No live Hermes/provider key, model quality, browser visual or VPS verification. Added standalone preflight CLI.
- Update docs/HERMES-DIRECTOR.md, config templates, CHANGELOG, ROADMAP, CURRENT-STATE, HANDOFF, QA, architecture, portable release. Next v0.7.3 smarter clipping/grounded motion/speaker fusion; no v0.8–v1.0.

## 0.7.1 — 30 Desember 2026 — External STT & provider foundation
- Deepgram Nova-3 dan ElevenLabs Scribe v3: fixed HTTPS batch API, FLAC mono 16kHz audio-only, word timestamps, speaker labels, normalisasi cue/validation.
- Provider selector dan status configured pada Subtitle dan Auto clipping, fresh transcription, explicit cloud fallback satu kali, tanpa same-provider retry. Whisper/SRT/legacy request tetap bekerja. No key input frontend; environment-only.
- Durable ASR checkpoint berisi provider aktual, attempts dan metadata, replay tanpa call baru setelah commit. Temp audio cleanup, sanitized errors dan bounded response. Fallback sinyal terpisah; UI default off.
- 41 Python tests lulus (10 baru), JS regresi/DOM control checks lulus. Actual FFmpeg/ZIP + mocked HTTP, tidak ada live provider calls/kredensial pengguna. Browser visual dan model accuracy belum diuji.
- Update AI-PROVIDERS, ARCHITECTURE, AUTO-PIPELINE, QA, HANDOFF, CURRENT-STATE, roadmap; portable preview rebuild. Selanjutnya Hermes/DeepSeek (v0.7.2), tidak ada SaaS/auth/public deployment.

## Repo GitHub-ready — baseline v0.7.0

- Persiapan repositori Git lokal (main, commit baseline, tag v0.7.0), konfigurasi line ending, .gitignore untuk data/media/model pribadi dan docs/GITHUB.md. Tidak ada perubahan engine, versi aplikasi tetap v0.7.0.
- Belum terhubung ke GitHub dan tidak di-push otomatis; pemilik menentukan remote dan visibilitas repo.

## 0.7.0 — 27 Desember 2026

### Ditambahkan
- Durable local queue: jurnal atomik, checkpoint ASR/transcript/ranking/per-klip framing+render, cancel, retry, resume, interrupted recovery; tetap satu worker serial.
- Antrean dengan status nyata, riwayat, buka rencana auto, buka output, hapus checkpoint terminal.
- Pustaka sumber/draft/hasil, penyimpanan OS persisten, pilihan folder salinan ekspor, ukuran disk, konfirmasi cleanup terpilih dan guard sumber terkait. Draft schema 7 membaca 3–6.
- ZIP delivery MP4 + SRT relatif klip + TXT judul/kutipan + manifest; unduh MP4 individual; default UI on, API lama default MP4 ZIP.
- Render CPU Cepat/Seimbang/Kualitas, safe area subtitle vertikal dan guide preview-only, preset ditambah profile/placement/delivery.
- Telemetri opsional ONNX dan Hub dinonaktifkan. QA aktual, portable HTML, sample delivery ZIP terpisah.

### Diperbaiki
- Render partial tidak diekspos; batch render selesai dapat dipakai kembali setelah restart. Warning render gagal tidak lagi ditandai selesai.
- Hentikan lokal berbeda dari tutup dialog; source+state dapat dibuka ulang dari disk.

### Batas / scope
- v0.7 checkpoint final fitur untuk pemakaian pribadi. Tidak ada v0.8–v1.0/auth/kredit/billing/akun/social upload. Peningkatan selanjutnya hanya maintenance bila diminta.
- Resume stage-level bukan frame-level. Belum menguji akurasi raw podcast 2+ speaker/Lenovo fisik/GPU/Ollama/pixel parity lengkap. Tidak ada auto-delete/quotas; ZIP dan MP4 individual membutuhkan disk tambahan. Satu server per data dir.
- Default runtime baru; tidak otomatis memigrasikan/menghapus temp data lama. Model/footage pribadi/runtime tidak dikemas.

## 0.6.0 — 27 Desember 2026

### Scope
- Penggunaan pribadi: batal auth/login, SaaS, subscription, credits/billing, multi-tenant, milestone v0.8/v1.0. v0.7 fokus local reliability. Loopback dan guard dipertahankan.
### Added
- MediaPipe Face Landmarker official pinned hash, temporal lip/jaw features, global greedy association/velocity/IoU, VAD, audio envelope, hysteresis/hold, tiled detection, fallback Haar continuity. Light/Face modes.
- Query focus optional, MiniLM semantic + lexical fallback.
- Motion Cinematic full-frame, staged animation, segmented percentage ring, comparable values, original motifs serta pilihan Overlay/Editorial.
- Subtitle punch/standard, crop X/Y + keyframe editor/track, personal preset lokal, schema6 membaca3/4/5.
- Full/light requirements, personal workflow docs, scope/roadmap/handoff. 
### Verified / pending
- Lihat QA-REPORT untuk hasil source pemulihan dan laporan historis sebelum workspace dipangkas. Windows fisik, raw annotated podcast, Ollama live, pixel parity dan jobs durability masih pending. Tidak ada benchmark akurasi umum.
### Recovery 
- Workspace v0.6 awal dipangkas sebelum ZIP dibuat. Demo MP4 masih ada. Source rilis dibangun ulang dari 0.5 dan catatan, tes diulang. Simpan checkpoint source/artefak di Library sebelum pause.

## 0.5.0 — 27 Desember 2026

### Added
- `backend/editorial.py`: kandidat dengan hook/konteks/closure/density, local MiniLM multilingual ONNX 384D (model resmi pinned), coherence dan diversity; opsi Smart, Editorial dan Ollama.
- `backend/speaker.py`: audio speech VAD + normalized mouth motion dan anonymous face tracks, hysteresis, hold occlusion, evidence segments dan fallback, crop dua sumbu terkompresi. Bukan diarization.
- `backend/motion_scene.py` + Canvas equivalent: scene editorial comparison skala literal, gauge persentase, numbered steps, vector topic motifs, metric/quote; bar tumbuh dan fade in/out.
- Dialog tiga strategi, diagnostic editorial, timeline Speaker, status evidence/fallback, pilihan layout per motion card. Schema draft 5 baca 3/4.
- `docs/SMART-ENGINE.md` dan reproduksi QA, dependency ONNX/tokenizers/HF; override model offline.
### Changed
- Auto default Smart + speaker + editorial scene; pilihan face/overlay/aturan tetap dapat dipakai. Jumlah klip adalah maksimum.
- Manual framing menggunakan speaker estimator, fallback tracker lama. Overlay concept tetap mempertahankan source di luar panel.
- Verifikasi angka ambigu tanpa bar; tidak ada fake viral score atau nama identitas.
### Verified / pending
- Regresi 18 backend tests dan 22 JS assertions. Inferensi Base + embedding nyata, actual MP4 pada dua referensi, demo UI + ZIP, sample 720p 5 scene. Lihat QA untuk detail final dan batas speaker. Active speaker belum dapat diandalkan pada raw podcast dan bukan produk production-ready.
- Windows fisik, Ollama hidup, ground-truth long form, parity piksel, job durability dan SaaS belum diverifikasi.

## 0.4.0 — 27 Desember 2026

### Added
- One-click Auto clipping: satu job pemilihan klip, tracking wajah, motion planner dan render ZIP; opsi review-first.
- `backend/automation.py`: kandidat bounded cue, non-overlap; fallback RMS/jeda nyata atau interval transparan tanpa transkrip.
- Tracking wajah x/y dengan kontinuitas, smoothing, reinitialisasi saat perubahan scene, detail jumlah deteksi per klip.
- Enam scene: angka, persentase/bar, langkah, dua angka, kutipan, dan concept cutaway dengan simbol topik; konversi bilangan Indonesia yang eksplisit. Tidak mengarang data. Canvas dan ASS menerapkan schema bersama.
- Per-clip edit plan dan hasil awal ZIP; draft schema 4 dapat membuka v3. Dialog otomatis, kontrol bahasa/model/durasi/jumlah/resolusi, stage progress, per-clip detection/motion counts, warning fallback.
- Launcher Windows semua AI `run-ai-windows.bat`, QA model reproducible `scripts/qa_auto.py`, dokumentasi AUTO-PIPELINE.

### Fixed
- Root cause unduh Whisper di QA: dukungan SOCKS proxy (`socksio`) belum terpasang. Official Tiny/Base kini berhasil dimuat.
- PyAV `av.open(... metadata_errors=...)` tidak kompatibel di QA; gunakan decode PCM FFmpeg sebelum Whisper.
- Judul hook default tidak ditempel agar subtitle tidak duplikat. Crop dua sumbu, template visual actual di render, kandidat batch mempertahankan rencana per klip.

### Verified
- 15 browser-engine assertions + 14 integration tests FFmpeg/API lulus.
- Dua video referensi asli diproses seluruh pipeline menggunakan Tiny, menghasilkan total 13 cue, 116 words bertimestamp, 3 MP4 H.264/AAC portrait dan 4 motion scenes. Diperiksa ffprobe dan frame; hasil Tiny masih salah beberapa kata.
- Base juga diuji pada referensi kedua: 11 cue, 54 words, 1 MP4, 2 scene, 19/47 sampel wajah terdeteksi. Ini uji tambahan, bukan total dari Tiny.
- Preview browser mesin lokal: demo dengan SRT, 2 klip MP4 dalam ZIP, berpindah kandidat mengubah rentang/motion track, tombol download bekerja menginisiasi unduhan. Tidak ada klaim live hosting.
- Belum uji formal akurasi Indonesia, raw podcast panjang, active speaker, Ollama hidup, Windows fisik/mobile atau WYSIWYG pixel-identical.

## 0.3.0 — 27 Desember 2026

### Added
- Studio UI tema charcoal/coral dengan editor source, preview center, inspector yang dapat discroll, timeline video/motion/subtitle/audio, desain mobile.
- Demo original silent 24 detik + SRT, penemuan momen dan pilihan batch.
- Impor/edit SRT/VTT, judul/brand, preset durasi, format 9:16 / 1:1 / 16:9, 360/720/1080 short-side, keyboard I/O/Space.
- Kartu motion angka/keyword, animasi berbasis template, editor timing manual, B-roll gambar lokal.
- Highlight kata hanya dari timestamp ASR aktual; fallback subtitle per frasa bila timing kata belum tersedia.
- Endpoint OpenCV sampled face tracking dengan smoothing, keyframe dan FFmpeg crop expression.
- Endpoint Ollama lokal untuk menilai kandidat dengan JSON output dan editorial score; model dipilih melalui env.
- Waveform dari sinyal audio asli melalui FFmpeg, bukan grafik dummy.
- Endpoint job FFmpeg, render MP4 H.264, level audio, batch ZIP maks. 8; browser export actual canvas/audio; SRT rebase; simpan draft dan JSON proyek.
- Instalasi otomatis Windows inti dan installer AI/vision terpisah; option folder model CTranslate2 offline.
- HTML portabel tanpa instalasi, dibangun dari source editor, dengan demo embedded.
- Folder docs lengkap, `AGENTS.md`, uji Python dan JavaScript, privacy dan status runtime jujur.

### Changed / fixed
- Melanjutkan checkout HTML/CSS/JS FastAPI yang sempat belum utuh; app.js dan demo dilengkapi. Menggantikan UI Streamlit v0.1 sebagai arah produk.
- Memperbaiki struktur desktop editor agar source dan preview sejajar, ukuran teks lebih mudah dibaca, kontrol mobile.
- Normalisasi resolusi short-side yang sama pada canvas dan FFmpeg, trim SRT ke waktu relatif output, reframe manual vs keyframe terpisah.
- Menangani file invalid, range invalid, API offline, pembatasan host loopback dan upload media container. Progress batch mengikuti jumlah clip.
- Paket AI & OpenCV berhasil dipasang di environment QA; model Whisper tiny tidak berhasil diunduh.

### Validation
- Node: 8 assertion lulus.
- FastAPI/FFmpeg: 10 integration test lulus, termasuk 2 MP4 dalam ZIP dan B-roll piksel aktual.
- OpenCV: 41 keyframe dari video referensi, 12 sampel wajah terdeteksi.
- Browser desktop: load demo, 3 detik trim playback, ekspor browser selesai, rasio, simpan proyek, dialog kartu motion.
- Situs live belum diterbitkan karena TLS repo Site. Tidak ada payment/auth produksi.

## 0.2.0 — pekerjaan dasar sebelumnya (27 Desember 2026)

- Analisis kedua video referensi. Struktur awal Site privat, HTML/CSS, browser rendering engine, backend FastAPI/FFmpeg, dokumentasi awal. Editor belum lengkap dan belum dipublikasikan pada saat sesi dihentikan.

## 0.1.0 — MVP awal (27 Desember 2026)

- Paket `klipin-mvp.zip` berbasis Streamlit, faster-whisper, heuristik kandidat, FFmpeg trim/crop dan SRT. Pemeriksaan sintaks dilakukan, belum end-to-end. Jangan gabungkan code Streamlit sebagai frontend produk utama.
