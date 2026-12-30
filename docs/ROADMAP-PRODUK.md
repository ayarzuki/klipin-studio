# Roadmap Klipin Studio — personal edition

30 Desember 2026 · v0.7.1 patch. Scope Aulya: pribadi, tanpa autentikasi akun aplikasi, subscription, credits, billing, public deployment, multi-tenant atau milestone v0.8–v1.0. Patch perawatan 0.7.x sesuai permintaan.

| Tahap | Prioritas/deliverable | Status |
| --- | --- | --- |
| v0.7.0 | Durable jobs, library, delivery, safe area, CPU profiles | Teruji: FFmpeg, restart/cancel, ZIP, draft |
| v0.7.1 | Deepgram/ElevenLabs, fallback explicit, normalized cue/speaker, UI, audit/checkpoint | Implemented, 41 Python tests + JS. Belum live API/visual browser |
| v0.7.2 | Hermes Director, OpenCode Go DeepSeek V4.1 Flash / Vercel Token Pass fallback | Direncanakan. Verifikasi model discovery/account limits, bounded tools, strict edit-plan JSON |
| v0.7.3 | Editorial clip selection, grounded motion plan, AV speaker fusion | Direncanakan. Tidak mengarang timestamp/data/skor viral |
| v0.7.4 | AI control center, usage/cost/quality monitoring | Direncanakan. Tidak billing aplikasi |
| v0.7.5 | Docker/private VPS, CPU/disk limits, benchmark | Direncanakan. GreenCloud CPU policy dan retention harus dikonfirmasi |

## Acceptance berikutnya
- [ ] Live provider test pendek berizin, kedua STT, cek timing dan akurasi Indonesia/campuran bahasa, diarization ground truth; test timeout/cancel/2 jam dan biaya riil.
- [ ] Hermes profile khusus, token internal, allowed MCP tools minimal, no shell, input transkrip sebagai data; accept only original segment IDs/ranges; safe fallback dan logging tanpa key.
- [ ] Render pipeline tetap deterministic, satu worker; persist plan sebelum render. Verify no repeat paid STT upon checkpoint retry.
- [ ] Raw podcast annotated, physical Windows, visual canvas/ASS, low disk, VPS resource metrics. Jika GreenCloud yang dipilih, minta izin FFmpeg dan private preview secara tertulis; no full sustained CPU.
- [ ] Backup, docs, QA dan push private main tiap patch. Tidak expand ke SaaS/auth.
