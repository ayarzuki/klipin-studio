# Arsitektur teknis

## Struktur

```
klipin/
  AGENTS.md                 instruksi kerja model berikut
  README.md                 instalasi dan penggunaan
  run-windows.bat           setup inti + launcher Windows
  enable-ai-windows.bat     setup Whisper dan OpenCV opsional
  run.sh                    Linux/macOS
  requirements*.txt         inti, AI, vision, dev
  dist/
    index.html              shell editor, dialog, kontrol
    styles.css              sistem desain + responsive layout
    app.js                  state editor, timeline, event, API, proyek
    engine.js               parse/rebase SRT, kandidat, motion, render canvas, MediaRecorder
    demo.mp4 / demo.srt     demo original silent
  backend/
    app.py                  FastAPI, validasi upload, job executor, transkripsi, FFmpeg, ZIP
    providers/stt.py        Deepgram/ElevenLabs batch STT, normalisasi word/cue, fallback
    intelligence.py         Ollama editorial ranking, OpenCV continuity (x/y), crop expression
    editorial.py            Smart MiniLM ONNX candidate ranker + editorial fallback
    speaker.py              VAD + Haar estimator ringan
    landmarks.py            MediaPipe geometry + VAD fusion
    captions.py             grouping word timing
    cinematic.py            kinetic ASS layout
    motion_scene.py         Original editorial ASS motion scenes
    automation.py           kandidat transkrip, fallback RMS, scene planner
  run-ai-windows.bat        launcher dengan AI dan vision
    launcher.py             menunggu health sebelum browser dibuka
  scripts/build_portable.py hasilkan HTML standalone dari source dist
  scripts/qa_auto.py        smoke test ASR/face/motion/ZIP pada video nyata
  tests/
    engine_test.mjs         assertions fungsi murni engine
    backend_test.py         integration nyata FFmpeg
  docs/                    memori proyek
```

## Alur

1. Browser memuat File→Object URL; video element menjadi sumber playback.
2. Metadata membaca durasi dan dimensi; state menyimpan rentang clip, caption, crop, motion, gambar dan gaya.
3. ASR (opsional) menyalin video ke worker localhost, decode PCM mono 16 kHz untuk Whisper; cloud yang dipilih eksplisit memakai FLAC audio-only dan Deepgram/ElevenLabs. Membuat segments/words + optional speaker labels. SRT import menyediakan cue frasa tanpa word timing.
4. Browser-only `proposeClips` memilih rentang dari transkrip berdasar batas waktu, pertanyaan, angka dan kata pembelajaran; Ollama dapat merangking kandidat, bukan membuat waktu palsu.
5. Canvas menampilkan video, reframe, overlay B-roll, judul/brand, motion, subtitle. Track timeline berasal dari rentang sungguhan (audio indikator rentang; klik Waveform pada mode lokal untuk 160 puncak sampel audio FFmpeg).
6. Export browser mencatat canvas captureStream dan audio sumber melalui AudioContext/MediaStreamDestination; MediaRecorder memilih MIME yang browser dukung. File tidak diposting ke Site.
7. Export lokal menyalin media ke runtime, FFmpeg menggunakan crop statis atau keyframe expression, image overlay, ASS, H.264/AAC, normalisasi opsional. Batch merender sequential dan mengemas hasil dalam ZIP. Auto pipeline menjalankan satu job untuk transkripsi, kandidat non-overlap, tracking per klip, template motion, render opsional. Contract rinci ada AUTO-PIPELINE.md.

## State/contract

`start`, `end`, `captions[].start/end`, `captions[].words[].start/end`, `motionCards[].start/end`, `broll[].start/end`, `cropKeyframes[].time` semuanya **detik waktu SUMBER**. Rebase ke 0 hanya di export. `aspect` 9:16/1:1/16:9. `width` artinya pendek sisi output 360/720/1080, misalnya 720→720×1280 portrait atau 1280×720 landscape. `cropX` 0 kiri, 1 kanan; `cropY` 0 atas, 1 bawah. `cropKeyframes` interpolasi linear `time,x,y`; y default .5. Scene cards: kind, secondary, metric (0–1), motif dan layout selain label/value/start/end. `broll` data JPEG/PNG yang sudah dikompres browser; draft browser metadata-only, draft server dan JSON ekspor menyertakan gambar. `captions` memuat teks, opsional word timestamps dan label speaker audio. `theme` studio/bold/clean. Auto podcast fields `podcastPreset=clean|cinematic|hybrid|legacy`, `openingEnabled`; direct RenderRequest opening is opt-in. Hybrid cards accept `layout=compact`, rendered with the same title/caption timing in Canvas and ASS. State schema draft JSON = 7; v3/v4/v5/v6 tetap diterima; moments menyimpan rencana independen dan overlayTitle. Export runtime tidak tersimpan dalam draft.

Preview / MP4 berbagi keputusan edit, tetapi typography/gradient/card shape masih berbeda (ASS dan canvas). SRT tidak berisi style atau word timing. Jangan klaim WYSIWYG pixel-identical sampai renderer disatukan atau visual regression lulus.

## API lokal

| Method dan path | Contract |
| --- | --- |
| GET `/api/health` | ok, ffmpeg, asr_available (paket), vision_available (paket), semantic_configured (env), embedding_supported, speaker_estimation, mode, version, limits |
| POST `/api/upload` | multipart `file`; metadata id,name,duration,width,height,has_audio,url,size_bytes |
| GET `/api/media/{id}` | media lokal, HTTP range |
| POST `/api/transcribe/{id}` | `{language,model}`; job result segments dan words; v0.7.1 provider/providerFallback |
| GET `/api/waveform/{id}` | `has_audio`, `peaks` 160 sampel amplitudo asli FFmpeg |
| POST `/api/rank` | `{candidates:[id,start,end,title,text]}` maks 20; job result clips dengan score editorial |
| POST `/api/auto/{id}` | AutoRequest; job result clips/captions/transcript_method/clipping_method/warnings/export; lihat AUTO-PIPELINE.md |
| POST `/api/track/{id}` | `{start,end,aspect,mode}`; job result keyframes,detections,samples,method |
| POST `/api/render/{id}` | state clip + normalizeAudio; job result url,filename,duration,width,height |
| POST `/api/batch/{id}` | `{clips:[RenderRequest]}` maks 8; job result url,filename,count |
| GET `/api/jobs/{id}` | status queued/running/cancelling/cancelled/interrupted/done/error, progress, attempt, checkpoints, request, result jika selesai |
| GET `/api/exports/{filename}` | MP4 atau ZIP unduhan |

Local storage v0.7: `KLIPIN_DATA_DIR` atau folder data user persisten OS (lihat README). Queue satu worker serial, maksimum 8 aktif; backend/jobs.py menyimpan request.json, record.json dan result.json terpisah (atomic write + fsync file). Checkpoints JSON per tahap; MP4 batch disimpan di jobs/<id>/clips setelah render dan probe berhasil, ZIP dipublikasikan melalui atomic replace. Restart menandai aktif interrupted, tidak otomatis meresume. Request dibekukan; resume/retry menggunakan ID sama dan attempt naik. Output belum selesai tidak bisa diunduh. Satu proses per runtime, tidak multi-process. Host/Origin guard tetap dan bind loopback. Durability pada pengujian process kill, bukan jaminan tahan disk rusak atau listrik putus.

| API tambahan | Contract |
| --- | --- |
| GET `/api/jobs` | ringkasan riwayat + status + label |
| POST `/api/jobs/{id}/cancel` | queued dibatalkan segera, running cancelling lalu cancelled |
| POST `/api/jobs/{id}/resume`, `/retry` | hanya error/interrupted/cancelled, checkpoint dipakai ulang |
| DELETE `/api/jobs/{id}?confirm=true` | hapus journal terminal; hasil aktif harus dihapus via pustaka dahulu |
| GET `/api/library` | sources, projects, outputs, storage (total/breakdown/free), preferences |
| GET/PUT `/api/preferences` | export_directory absolut existing writable, kosong internal |
| POST `/api/library/projects` | {media_id,project}; ID draft tervalidasi, maks 15MB JSON |
| GET `/api/library/projects/{id}` | draft + metadata sumber |
| GET/HEAD `/api/library/clips/{job_id}/{index}` | MP4 per klip yang selesai |
| POST `/api/library/outputs/{job_id}/copy` | salin ke preferensi folder, tidak menimpa |
| DELETE `/api/library/{outputs|projects|sources}/{id}?confirm=true` | terkonfirmasi, internal saja; source diblokir jika referensi draft/job aktif atau recoverable |

## Model AI dan batas

Whisper faster-whisper CPU int8, VAD, word timing; bobot download saat eksplisit transkripsi. Model 1 instance untuk mengurangi reload. OpenCV Haar cascade mengidentifikasi bounding box wajah secara lokal (bukan identitas), kontinuitas wajah berbobot area dan posisi, smoothing x/y, reset pada perubahan scene perkiraan, tracker klasik 60 sampel maksimal/clip; tracker klasik bukan diarization; default v0.6 memakai landmarks.py (MediaPipe Face Landmarker + geometry/VAD); speaker.py sebagai mode light/fallback. Baca SMART-ENGINE.md. Ollama `127.0.0.1:11434/api/chat`, format JSON, model dari env; hasil model divalidasi terhadap ID asli. B-roll gambar milik pengguna, tidak menciptakan ilustrasi generatif. Persentase, perbandingan, langkah, kutipan dan topic cutaway dari teks; angka eksplisit atau kata bilangan Indonesia dengan unit; tidak menciptakan data faktual baru.

## Pilihan desain

Tanpa Node build step supaya mudah dipakai di laptop dan statically hostable. Python worker dipisah karena FFmpeg/ASR butuh proses yang lebih berat daripada web Worker hosting. Backend rentang dan file diperiksa oleh Pydantic/FFprobe. Mode pribadi tanpa akun/auth/billing. Guard lokal bukan autentikasi; jangan expose server ke jaringan. v0.7.1 menyediakan adapter cloud STT, tidak mengubah ranking LLM. v0.7.2 menambah Hermes Director via loopback Runs API; provider LLM dikelola Hermes, bukan direct API dari worker. VPS masih rencana.

## Contract tambahan 0.5

RankingMode, framingMode dan graphicsMode di AutoRequest; MotionCard.layout optional default overlay. TrackRequest.mode speaker/face. Response clip.editorial (diagnostik 0–100), clip.tracking speaker_segments / counters; semua timestamp sumber. Draft v5 kompatibel v3/v4. Rincian data dan algoritme di SMART-ENGINE.md.


## Contract v0.6

- `AutoRequest.focus` maks180 karakter; `framingMode=speaker|light|face`, `graphicsMode=cinematic|editorial|overlay`, `captionGroup=punch|standard`. Default auto: speaker/cinematic/punch. `RenderRequest.cropY`, `captionGroup` (default standard untuk kompatibilitas). `MotionCard.layout=cinematic|editorial|overlay`.
- `tracking.vision_method`, `landmark_frames`, `haar_fallback_frames`, `switch_times`, `landmark_fallback`. Haar per-frame hanya continuity jika model neural tidak menemukan wajah. Bukti AV adalah estimasi threshold, bukan akurasi.
- `cropKeyframes` max60, upsert/delete waktu SUMBER, interpolate x/y; `manualEdited` menandai perubahan pengguna. Preset satu profil localStorage (brand, aspect, width, theme, captionGroup, graphicsMode, framingMode). Draft v6, baca 3/4/5 (caption standard untuk legacy).
- Health flags `landmark_available`, `personal_local`. Model cache runtime. Pada v0.6 job metadata masih in-memory; diganti v0.7. 

## Contract v0.7

- `RenderRequest.renderProfile=fast|balanced|quality`, `captionPosition=standard|safe`, `clipName` opsional. `AutoRequest` menerima profile, position, deliveryPackage. `BatchRequest.deliveryPackage` default false untuk API lama, UI true.
- MP4/ZIP + SRT/TXT/manifest; metadata caption berupa kutipan cue, bukan teks baru. Schema draft 7 membaca 3–6. Preset browser meliputi profile, caption position, delivery.
- `backend/library.py`: daftar managed files, source guard, disk usage, salinan pilihan; eksternal tidak dibersihkan. `backend/privacy.py`: HF dan ONNX optional telemetry off. Native AI/model loading cooperative cancel; FFmpeg registered/kill.

## Contract v0.7.1
- `TranscribeRequest` + `AutoRequest`: provider=local|deepgram|elevenlabs (default local untuk legacy), providerFallback=false (explicit alternate cloud, kedua key wajib). Auto transcriptMode=fresh memproses ulang walau sudah ada subtitle.
- `Word.speaker` dan `Caption.speaker` opsional (speaker_N); ASR cloud result punya speaker_segments dan attempts; Auto result stt metadata + transcript_method actual. ID audio tidak sama dengan ID visual. Health status configured saja.
- Fixed HTTPS endpoints, audio-only FLAC, response limit dan sanitized errors; no same-provider retry, no fallback to cloud from local, explicit cloud failover. Keys env server, no secrets in journals/front end. Privacy/timeout/cost/cancel: AI-PROVIDERS.md.
- ASR checkpoint reuse menghindari pemanggilan lagi setelah commit; crash sebelum commit bisa menagih jika retry. UI browser-only tetap jalan tanpa cloud. Render, draft schema7, local worker dan guard tidak berubah.


## Contract v0.7.2 — Hermes Director
- `backend/providers/hermes.py`: authenticated fixed-loopback client, preflight alias/tools, bounded excerpt input, one admission per job, status polling, stop best effort, strict plan parser dan audit structured provider/model yang dilaporkan Hermes. `backend/editorial.py` menyiapkan candidate pool (24, cue-bounded).
- AutoRequest menerima rankingMode=hermes (legacy smart). `hermes-run` checkpoint intent/run_id, `candidates` checkpoint canonical original candidate info + director audit. Resume candidates tidak memanggil LLM lagi; missing run ID setelah submit intent tidak re-submit. Result director null pada jalur non-Hermes. Jobs tetap satu worker.
- `config/hermes/` template profile baru dengan OpenCode Go dan Vercel Token Pass, tanpa alat, max_turns/retry budget; `scripts/qa_hermes.py` read-only preflight dan synthetic opt-in live QA. Health configured bukan connected.
- Isolasi OS user dan tidak ada MCP/plugins/skill/akses file tetap tanggung jawab setup. Preflight advertised toolsets bukan sandbox. Tidak menambah app auth atau public listener. Lihat HERMES-DIRECTOR.md.


## Contract v0.7.3–0.7.4
AutoRequest.smartZoom boolean (default true); RenderRequest.zoom 1–1.25, cover only. Auto clip results carry zoom, quality flags, grounded excerpt, tracking fusion diagnostics. Director candidates and motion options checkpoint before external run. UsageLedger in runtime/ai-control, locked/atomic single process; GET /api/control, PUT /api/control/settings, POST /api/control/hermes-check. See AI-CONTROL-CENTER.md. No key/client-provided remote destination.
