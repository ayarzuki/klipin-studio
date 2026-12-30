# Kondisi terakhir — v0.7.1 (30 Desember 2026)

Baseline v0.7.0 private main commit 621d2d7, tree lokal identik. Scope Aulya: personal clipper, patch v0.7.x sesuai kebutuhan. Tidak ada signup/login aplikasi, billing, multi-tenant, v0.8–v1.0 maupun deployment publik.

## Implemented
- v0.7.1 Deepgram Nova-3 + ElevenLabs Scribe v3 batch STT, audio-only FLAC 16kHz, word timestamps, normalized speaker labels, configurable default dan UI provider/fallback. Explicit fresh mode. Legacy local Whisper tetap default request; no implicit cloud. Env-only keys, health configured, sanitized errors, max bounds.
- Provider fallback satu kali opt-in, no same-provider retries. ASR checkpoint reuse. Cloud timeout/cancel kooperatif; bila request diterima sebelum checkpoint, tagihan mungkin terjadi. Lihat AI-PROVIDERS.md.
- v0.6 pipeline Whisper/Smart multilingual dan fokus, active speaker estimasi landmark + VAD/Haar/audio, Cinematic/Editorial/Overlay, subtitle kinetik dan crop X/Y.
- v0.7 durable jobs, Pustaka, file stat/cleanup, resume/cancel, MP4/ZIP/SRT/TXT/manifest, CPU render profiles, safe area, draft schema7. Single instance + loopback/Host/Origin guard.

## Verified / batas
41 Python tests (31 baseline + 10 STT) lulus, 26 JS engine + UI logic DOM double. Actual FFmpeg MP4/ZIP dan mocked provider requests; live Deepgram/ElevenLabs, WER/diarization raw podcast, browser visual terbaru (Chromium binary tidak tersedia), Windows fisik, VPS, GPU, exact Canvas/ASS parity, disk penuh belum diuji. Tidak memetakan speaker audio ke identitas/wajah.

## Next
v0.7.2 Hermes Agent sebagai editorial orchestrator, OpenCode Go (DeepSeek V4.1 Flash) + Vercel Token Pass (AI Gateway), schema/tool allowlist/cost guard; belum diimplementasikan. Jangan beri agent shell/autonomous access ke secrets/files. VPS GreenCloud shared CPU punya batas penggunaan; perlu konfirmasi provider sebelum deploy. v0.7.3–.5 sesuai ROADMAP. GitHub private main source of truth; backup source ZIP, jangan commit audio/transkrip/runtime/model/key.
