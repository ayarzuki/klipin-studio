# Auto pipeline v0.7.4 (AI inti v0.6)

**Checkpoint: 30 Desember 2026 — mesin lokal + opt-in cloud STT, alpha.** Jalur otomatis sudah diuji dengan video referensi aktual serta demo. Jangan menyamakan model yang mampu menghasilkan output dengan akurasi editorial produksi.

## Urutan eksekusi yang nyata

1. Browser mengunggah video ke localhost hanya ketika fungsi mesin lokal dipilih.
2. `POST /api/auto/{media_id}` mengantre satu job. Jika transkrip sudah tersedia, gunakan timestamp itu; jika tidak, Whisper melakukan inferensi CPU. FFmpeg mendekode mono 16 kHz float32 terlebih dahulu agar tidak bergantung pada API pembuka container PyAV. Pada v0.7.1 pilih Deepgram/ElevenLabs untuk FLAC audio saja; request legacy tetap Whisper.
3. `backend/editorial.py` menyiapkan jendela cue dan sinyal hook, konteks, akhir, kepadatan dan target. Smart default menjalankan embedding local MiniLM untuk coherence, diversity, dan topik fokus opsional; tidak overlap. Editorial tanpa model dan Ollama opsional tersedia. Tidak ada skor viral.
4. Per klip `backend/landmarks.py` menggabungkan Face Landmarker resmi dengan Silero VAD, lip geometry/blendshapes dan association/hysteresis/smoothing x/y. Sampai 12 fps / 1080 sampel; max 60 keyframes. Haar kontinuitas ketika landmark kosong; light estimator Haar mouth motion / face kontinuitas. Ambigu/no speech: continuity atau tengah; tidak mengklaim speaker.
5. Planner motion grounded dari cue. Cinematic kinetic dan Editorial layout full-frame, ring persentase dan panel animasi, comparison proportional bersyarat, persentase skala 0–100, step tiles, motif topik original; quote Cinematic full frame, Editorial overlay. Caption/brand dan audio asli tetap berjalan. Overlay dapat dipilih.
6. `render=true` membuat MP4 H.264/AAC tiap klip dengan FFmpeg/libass, menaruhnya dalam ZIP, dan mengembalikan link yang nyata. Jika render RuntimeError, pekerjaan dapat mengembalikan rencana edit dengan warning tanpa ZIP. `render=false` hanya rencana. Job progress berasal dari fase/progress FFmpeg/sampel tracking, bukan timer animasi.
7. Browser memuat rencana, pengguna memilih klip untuk melihat crop dan motion masing-masing, menyimpan perubahan saat beralih klip, lalu merender ulang batch jika diperlukan. Unduh ZIP hasil awal berisi hasil saat proses awal: **bukan** hasil dari edit setelahnya.

## API / data

`AutoRequest`: language (id/en/auto), model (tiny/base/small), targetDuration (15/30/45/60/90), maxClips (1–8, maksimum bukan jaminan), aspect (9:16/1:1/16:9), width (360/720/1080 short side), theme, captions (opsional), transcriptMode (auto/fresh/provided/audio), provider (local/deepgram/elevenlabs), providerFallback, allowFallback, faceTracking, motionEnabled, captionsEnabled, wordHighlight, captionGroup (punch/standard), focus (opsional), normalizeAudio, titleOverlay, brand, render, rankingMode (smart/editorial/ollama), framingMode (speaker/light/face), graphicsMode (cinematic/editorial/overlay).

Result: `clips[]` (id,start,end,title,overlayTitle,reason,method,score,editorial,aspect,cropX,cropY,cropKeyframes[],tracking,motionCards[]), `captions[]` (words jika ASR), transcript_method, clipping_method, warnings[], export (url/filename/count atau null). Semua timestamp tetap waktu sumber. CropPoint sekarang punya y (default .5 untuk draft lama). MotionCard kind = metric, percentage, steps, comparison, quote, concept; secondary, metric (0–1), motif document/market/risk/insight. MotionCard.layout cinematic/editorial/overlay/compact; tracking evidence + speaker_segments/vision_method/landmark_frames/haar_fallback_frames/switch_times. Schema draft 6 membuka schema 3/4/5; hasil ZIP runtime tidak disimpan ke draft.

**Fallback:** tanpa speech model atau tidak ada ucapan, pengguna yang mengizinkan fallback mendapat batas berdasarkan energi RMS dan jeda aktual (atau interval waktu jika silent); transkrip kosong; tidak mengarang subtitle/motion. Mode strict menolak hasil tanpa transkrip. Bila ASR menemukan speech namun aturan tidak menghasilkan kandidat yang sesuai target, fallback ditampilkan eksplisit.

## Keputusan dan batas

- Model Base sebagai nilai awal UI; Tiny untuk laptop rendah daya. Bobot Tiny dan Base resmi berhasil diunduh dalam QA setelah menambahkan socksio untuk proxy yang dipakai environment. Model Small belum diuji. Model dir dapat dioverride melalui env.
- CPU int8, tidak wajib API key. Mode Whisper lokal tidak mengirim audio atau transkrip ke provider; mode cloud secara eksplisit mengirim FLAC audio saja; download model pertama perlu internet. Tidak ada source video/model weights/hasil private QA dalam ZIP.
- Estimasi speaker audio-visual bukan diarization/pengenal identitas. Dapat gagal pada backlight, profil, screen recording, occlusion, duplikat wajah dan beberapa orang. Lihat SMART-ENGINE untuk kendali kualitas.
- Grafik bertumpu pada ASR yang dapat salah. Review subtitle dan angka sebelum publish. Tidak ada asset dari internet; nilai visual hanya dari transkrip. Persentase berseparator 3 digit yang ambigu ditampilkan sebagai angka literal alih-alih bar. Concept motif hanyalah simbol, bukan ilustrasi fotorealistik.
- Judul overlay default mati agar tidak menduplikasi subtitle. Bisa diaktifkan atau diedit.
- Tidak ada jaminan durasi target eksak bila batas cue berbeda. Clip max 180s, source max 2h, maksimal delapan render. Sejak v0.7 job memiliki checkpoint persisten; draft browser sendiri tidak menyertakan sumber video.

## Reproduksi QA model

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-ai.txt -r requirements-vision.txt -r requirements-dev.txt
.\.venv\Scripts\python.exe -m scripts.qa_auto "C:\path\video.mp4" --model base --language id --target 15 --count 2
```

QA mencetak jumlah cue, words, face samples dan jenis scene, tidak mencetak isi transkrip pribadi. Uji reguler tidak mengunduh bobot. Baca QA-REPORT untuk hasil aktual.

## Checkpoint dan delivery v0.7

- Request tersimpan sebelum job queued. ASR penuh disimpan sebagai `asr`; pipeline menyimpan `transcript`, `candidates`, `framing-01` dst (hasil track dan kartu). Resume melanjutkan tahap berikutnya, bukan resume frame tengah Whisper/FFmpeg. Fallback yang sudah tercatat tetap dipakai untuk request yang sama; buat job baru untuk memaksa analisis dengan model baru.
- Sebelum setiap klip, periksa checkpoint MP4 dengan FFprobe (dimensi dan toleransi durasi). Render ke file partial unik; rename hanya setelah sukses. ZIP partial diganti atomik. Jika gagal: error, checkpoint berhasil tetap ada. Tidak ada progress palsu atau klaim viral.
- Output `export.items` dan `delivery_package`; UI default paket lengkap. `manifest.json` mencatat nama MP4, waktu sumber, title, caption excerpt, profile. SRT direbase ke klip dan memotong batas cue.
- State aktif menjadi interrupted setelah restart; pilih Lanjutkan di Antrean. Hentikan mematikan FFmpeg yang terdaftar, model native cooperative.

## v0.7.1 external STT
`providerFallback` hanya untuk Deepgram ↔ ElevenLabs; berbeda dari allowFallback audio/time. Mode auto reuse caption, fresh abaikan caption lama. Normalisasi word timing dan label speaker anonim; ASR checkpoint dipakai ulang untuk resume. Auto result stt metadata, actual transcript_method, warnings. Jika source tanpa audio fresh error. Model lokal opsional, cloud memerlukan key env. Detail contract, safe fallback policy dan live-QA di [AI-PROVIDERS.md](AI-PROVIDERS.md).


## v0.7.2 Hermes Director
Pilih rankingMode=hermes secara eksplisit. Setelah transcript checkpoint, pilih max24 alternatif lokal; Hermes hanya memberi pilihan ID, integer editorial score, reason enum. Strict validation dan provider/model allowlist dari runtime; no overlapping/forged ranges, no model-generated titles. Jika gagal, fallback editorial lokal dengan warning. Checkpoint hermes-run mencegah submit ulang pada resume, candidates menyimpan rencana final dan audit. Tidak memanggil Hermes tanpa kandidat transkrip, dan default legacy tetap lokal. Framing, motion dan MP4/SRT/TXT/manifest tidak berubah. Setup dan batas di HERMES-DIRECTOR.md.

## v0.7.3–0.7.4
See ADVANCED-CLIPPING and AI-CONTROL-CENTER. Frozen candidate/motion pool before Hermes, strict motion ID selection, local grounded cards, diarization/visual fusion, safe zoom, quality flags. External STT attempts and new Hermes runs reserve persisted daily admissions before network; saved checkpoints do not reserve again. Review-first is default in UI; API legacy defaults stay compatible.
