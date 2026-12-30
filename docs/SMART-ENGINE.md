# Smart engine 0.6 — contract dan batas

Checkpoint algoritme 27 Desember 2026; pembaruan STT v0.7.1 30 Desember. Ranking lokal default, Hermes opsional pada v0.7.2; framing dan rendering tetap lokal; transkripsi cloud opsional. Ini adalah alpha, bukan benchmark kualitas produk.

## Clipping yang lebih kontekstual

- `backend/editorial.py` membangun beberapa jendela cue per awal, membatasi gap dan waktu, memberi nilai hook, kemandirian konteks, penutup, kepadatan informasi, kedekatan target dan cakupan ucapan. Kandidat yang dimulai dengan penghubung atau pengantar kosong dipenalti; akhir kalimat utuh dan penyelesaian diberi bobot. Sebaran waktu dan variasi awal dipertahankan ketika membuat pool (maksimal 96).
- Mode `smart` (default): model resmi [sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`. ONNX quantized AVX2 x86 / arm64, tokenizer 128 token, mask mean pooling, L2 normalization. Inferensi menghasilkan vektor 384 dimensi. Cosine awal/isi/akhir menjadi sinyal konsistensi topik (20% bobot); pasangan kandidat mirip dipenalti. Tidak overlap, maksimal jumlah yang diminta, durasi target toleran.
- `editorial` adalah mode tanpa unduhan embedding. `ollama` opsional: adapter LLM lokal menilai kandidat valid; belum live-tested. Jika smart gagal memuat model, warning + method editorial. Tanpa caption gunakan fallback audio/waktu hanya sesuai opsi. Nama klip tetap kutipan sumber, bukan klaim baru.
- Skor 0–100 = sinyal editorial internal, bukan peluang viral, akurasi ASR, maupun hasil engagement riil. Nilai hook/context/closure/density/coherence/diversity diberikan sebagai diagnostik; coherence tidak ada pada mode tanpa model. Truncation 128 token bisa mengurangi representasi klip panjang. Belum ada evaluasi manusia berskala besar.
- First run download ONNX + tokenizer sekitar 127 MB (selain Whisper); cache runtime `models/embeddings`. Override folder snapshot resmi dengan `KLIPIN_SEMANTIC_MODEL_DIR` berisi tokenizer.json dan onnx/model_quint8_avx2.onnx (atau arm64 sesuai platform). Model weights tidak ikut ZIP. Tidak kirim kutipan atau video ke HF. `embedding_supported` hanya indikator dependency, bukan bobot siap; CPU AVX2 yang tidak didukung akan fallback.

## Active speaker ringan (v0.5, mode light/fallback)

`backend/speaker.py`:
1. FFmpeg decode PCM 16kHz, Silero VAD dari faster-whisper untuk interval speech. Pada exception VAD, timed cue yang ada dapat menjadi gate. Silent/no audio: tidak ada speaker claim.
2. Haar faces hingga 8 fps (maks 720 frame), anon track within-shot berdasarkan jarak + ukuran. Pertahankan ID lokal, reset pada cut perkiraan. Normalisasi patch abu-abu 64×64; registrasi upper-face untuk mengurangi jitter; lower-face motion dikurangi upper-face/global motion.
3. Skor mean+peak jendela lima sampel; perlu gate speech dan dominasi (threshold relatif, bukan calibrated probability). Dua vote berurutan sebelum berganti; hold wajah baru hilang hingga 0.8 s, lalu fallback kontinuitas wajah atau center.
4. Keyframe x/y dengan smoothing; switch yang terkonfirmasi dapat langsung digeser, reduksi max 60 keyframe, pertahankan endpoints dan perubahan penting sebisa mungkin. ID tidak berarti nama atau identity global.
5. `tracking`: method av-speaker / face-continuity / center; samples, detections, multi_face_samples, shot_changes, speech_samples, active_speaker_samples, speaker_switches, fallback_samples, speech_method, speaker_segments [{speaker,start,end,samples}] dalam timestamp sumber. Hanya segmen evidence ditampilkan, bukan seluruh rentang bicara. `framingMode=face` memilih tracker lama; fallback tidak diklaim speaker.

Ini memperkirakan speech presence + gerak mulut, bukan audio-to-face synchrony neural atau speaker diarization; noise, duplikat layar, nonfrontal wajah, occlusion dan dua orang bicara dapat membuat evidence rendah atau salah. Jangan gunakan jumlah switches sebagai metrik akurasi. Uji raw two-person ground truth, tuning dan model AV pretrained masih P0. Crop editable dan disable tracking tersedia.

## Motion editorial (mode lama tetap tersedia)

`backend/motion_scene.py` dan `dist/engine.js` Canvas twin: latar full frame, grid, panel central, accent, transisi fade, grow bar, step count, vector document/market/risk/insight. Comparison hanya proportional jika angka/unit kompatibel dan literal tak ambigu; persentase 0–100 dengan skala 0–100; tanpa data valid tampil angka saja. Tidak membuat waktu seri, chart keuangan atau fakta baru. Caption dan brand di layer atas, audio sumber tetap berjalan. `MotionCard.layout=editorial|overlay` (legacy overlay default), `graphicsMode` default editorial, quote default overlay. Bisa diedit per card. Perbedaan font/ASS vs Canvas masih mungkin; v0.6 menambah Cinematic, preset, caption grouping dan editor crop; parity piksel belum dijamin.


## v0.6 default landmark neural

- `backend/landmarks.py` memakai [MediaPipe Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker/python) resmi float16 v1, 3,7MB, hash SHA256 `64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`; [model](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task). Cache models/landmark, env KLIPIN_LANDMARK_MODEL_PATH, verifikasi hash dan TLS. Tidak membundel bobot.
- 478 landmark + blendshapes, temporal lip aperture/spread/jaw/funnel/pucker, association greedy global (IoU + velocity + area), tiles pada frame lebar, gating Silero VAD, korelasi envelope audio lemah, two-vote hysteresis dan hold, shot reset, deadzone, max12fps/1080 sampel dan 60 crop points. Haar fallback per frame hanya continuity, bukan evidence landmark. Mode light = estimator klasik. Bukan neural AV diarization atau identitas.
- Focus opsional memberi 30% bobot relevansi query embedding (atau lexical overlap). Skor editorial bukan viral predictor. 
- `backend/cinematic.py` dan Canvas twin: staggers, fade/slide, proportional comparison (unit compatible), ring 36 segmen dengan nilai literal, tiles bernomor, quote dan vector motif. Tidak mengarang data atau menghasilkan generative B-roll. 
- Caption group standard sampai6 / punch sampai4, batas char/jeda/sentence, timing ASR; phrase SRT fallback. Preview/ASS tidak pixel-identical.
- Hasil QA di QA-REPORT. Perhatikan bahwa workspace awal v0.6 telah dipangkas sebelum ZIP; source dipulihkan dari v0.5 dan implementasi v0.6 dibangun ulang. Hasil uji pertama adalah historis, bukan benchmark source pemulihan. 

## v0.7 integration
Model algoritme inti tidak diganti; checkpoint per stage, per klip dan delivery ditambah. Optional HF/ONNX telemetry dinonaktifkan melalui privacy.py (bukan jaminan semua library bebas network). QA egress membatasi retest model aktual; lihat QA-REPORT terbaru, jangan gunakan angka v0.6 sebagai benchmark v0.7.

## v0.7.1
Deepgram dan ElevenLabs menambah diarization audio dan timing per kata. Cue menyimpan speaker_N dan dapat membantu speech gating yang sudah ada; belum ada ground-truth pemetaan speaker audio ke face track. Smart editorial, semantic ranking, motion planner tidak diganti. Hermes/DeepSeek eksternal ditambahkan pada v0.7.2.


## v0.7.2 Hermes
Candidate pool curated, max24; local lexical focus/features and limited excerpt with truncation flag. Model selects existing IDs, short enum editorial reason and subjective score. Range/title/source facts immutable. Non-overlap strict; reject full invalid plan. Local fallback deterministic. No generation of motion plan or audio-to-face association yet; v0.7.3. See HERMES-DIRECTOR.md.


## v0.7.3
Grounded motion, lexical duplicate filter, more balanced candidate selection, audio/visual fusion and safe zoom; all heuristics not measured identity/accuracy. See ADVANCED-CLIPPING.md for limits.
