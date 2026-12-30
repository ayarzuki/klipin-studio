# Roadmap Klipin Studio — personal edition

30 Desember 2026 · v0.7.4+podcast.1 patch. Scope Aulya: pribadi, tanpa autentikasi akun aplikasi, subscription, credits, billing, public deployment, multi-tenant atau milestone v0.8–v1.0. Patch perawatan 0.7.x sesuai permintaan.

| Tahap | Prioritas/deliverable | Status |
| --- | --- | --- |
| v0.7.0 | Durable jobs, library, delivery, safe area, CPU profiles | Teruji: FFmpeg, restart/cancel, ZIP, draft |
| v0.7.1 | Deepgram/ElevenLabs, fallback explicit, normalized cue/speaker, UI, audit/checkpoint | Implemented, 41 Python tests + JS. Belum live API/visual browser |
| v0.7.2 | Hermes Director, OpenCode Go DeepSeek V4.1 Flash / Vercel Token Pass fallback | Implemented: 53 Python tests + JS, mock Runs API, actual FFmpeg; config templates, strict plan, checkpoint/run stop. Live accounts/provider failover belum |
| v0.7.3 | Editorial clip selection, grounded motion plan, AV speaker fusion | Implemented; synthetic/fixture QA, real podcast ground truth pending |
| v0.7.4 | AI control center, usage/cost/quality monitoring | Implemented; durable admission, status, rate-based estimate. No billing |
| v0.7.4+podcast.1 | Podcast preset workflows and automatic intro | Implemented; default Clean, Cinematic, compact Smart Hybrid, cue-grounded hook and tracked still |
| v0.7.5 | Docker/private VPS, CPU/disk limits, benchmark | Menunggu pembelian VPS Aulya. GreenCloud CPU policy dan retention harus dikonfirmasi |

## Acceptance
- [x] STT Deepgram/ElevenLabs mocked contract, normalized timeline, reusable ASR checkpoint, actual ZIP.
- [x] Hermes dedicated profile templates, token internal, zero toolset target, transcript sebagai data, bounded selection, strict ID/score/reason, runtime audit, fallback lokal dan durable admission.
- [x] Backend tetap deterministic, satu worker; persist rencana sebelum render. Mock tests tidak mengulang STT/Hermes setelah checkpoint.
- [ ] Setup profil Hermes asli sebagai OS user terpisah tanpa akses file/secret, verify no tools/plugins/MCP, read-only preflight, synthetic opt-in live test kedua rute dengan key yang tepat; cek model catalog/account/Token Pass scoped limits, dashboard billing. Tidak menguji fallback dengan account limit buatan tanpa consent.
- [ ] Live provider test pendek berizin, kedua STT, cek timing dan akurasi Indonesia/campuran bahasa, diarization ground truth; test timeout/cancel/2 jam dan biaya riil.
- [x] v0.7.3 implementation: editorial diversity, bounded grounded motion, AV fusion safety, review flags, zoom.
- [x] v0.7.4+podcast.1 presets: Clean Podcast default, Cinematic, Smart Hybrid, automatic hook/photo intro, deterministic local render.
- [x] v0.7.4 Control Center: persistent defaults, admission limits, partial cost, observed status, quality flags.
- [ ] Validasi akurasi/penghematan nyata pada sumber podcast berizin dan benchmark local vs Hermes; human review.
- [ ] Raw podcast annotated, physical Windows, visual canvas/ASS, low disk, VPS resource metrics. Jika GreenCloud dipilih, minta izin FFmpeg dan private preview secara tertulis; no full sustained CPU.
- [ ] Backup dan push private main tiap patch; verifikasi output/push saat release. Tidak expand ke SaaS/auth.
