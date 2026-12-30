# Kondisi terakhir — v0.7.2 (30 Desember 2026)

Baseline patch v0.7.1 private main commit c4a3f6c516d9c8516d395411c9961d5f2176bb46, tree 9ab8515e37ff160a0b216eca1c706d3c5a733bae diverifikasi identik dengan checkout sebelum patch. Scope Aulya: personal clipper 0.7.x, tanpa login aplikasi, billing, akun, multi-tenant, public deployment atau v0.8–v1.0.

## Implemented
- Hermes AI Director opsional: fixed loopback Runs API, dedicated profile alias, read-only preflight toolsets/capabilities, one paid admission per job + intent/run ID checkpoint, bounded poll/stop, local fallback. OpenCode Go DeepSeek V4.1 Flash primary dan Vercel Token Pass-scoped AI Gateway DeepSeek V4.1 Flash 1214 fallback melalui template Hermes; belum live. Provider/model aktual dari Hermes runtime hanya diterima bila di allowlist. Tidak ada LLM bypass/direct. Max24 kandidat cue-bounded; strict ID, skor int, enum reason, strict nonoverlap. No new timestamps/title/facts/FFmpeg instructions. Audit result + UI route and token counts if reported. Default Smart/local; opt-in explicit.
- STT v0.7.1: Deepgram Nova-3 + ElevenLabs Scribe v3 FLAC audio-only, cues/speaker/word timing, opt-in cloud fallback, fresh mode, ASR checkpoint. SRT/Whisper legacy tetap.
- v0.6 tracking landmark/VAD/Haar, speaker estimate, Cinematic motion, subtitle & crop; v0.7 queue/job checkpoints, Pustaka, per-clip MP4/SRT/TXT/manifest, render profiles, safe area, draft schema7. Loopback Host/Origin guard, single server/worker.

## Verified / batas
53 Python tests lulus (41 sebelumnya + 12 Hermes), 26 JS engine assertions + 2 UI DOM-control suites. Actual FFmpeg/ZIP hasil mock Hermes/STT, strict rejection, preflight fail closed, stop request/cancel, state reuse, no automatic resubmission after unknown admission. Hermes service asli, provider accounts, scoped key entitlement/billing, real fallback failover/timing, benchmark kualitas belum diuji; tidak ada API key pengguna atau live cost. Browser visual terbaru belum diuji; Windows fisik, raw podcast anotasi, diarization-to-face, GPU, VPS, exact Canvas/ASS parity, disk penuh belum. Preflight advertised toolsets bukan security sandbox; dedicated OS user/profile tanpa tools/plugins/MCP/secrets lain wajib.

## Next
v0.7.3: smarter editorial search/selection, grounded motion planning, fusion diarization audio dan face evidence; jangan mengubah fakta/timestamp sumber tanpa validasi. v0.7.4 control center/usage/quality, v0.7.5 private VPS resource/retention benchmark. GreenCloud shared CPU policy dan FFmpeg/private access perlu konfirmasi. Lihat HERMES-DIRECTOR, AI-PROVIDERS, ROADMAP, HANDOFF. Private main source of truth; jangan commit key/media/runtime/model.
