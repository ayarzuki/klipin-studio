# QA v0.7.2 — 30 Desember 2026

Baseline remote main v0.7.1 c4a3f6c516d9c8516d395411c9961d5f2176bb46 tree 9ab8515e37ff160a0b216eca1c706d3c5a733bae cocok dengan checkout sebelum patch. Arsip [QA-REPORT-v0.7.1.md](QA-REPORT-v0.7.1.md) memuat STT QA.

## Lulus
- 53 Python tests (41 regresi + 12 Hermes), sekitar 33 detik; Python 3.12, FastAPI, FFmpeg nyata. Semua queue, render, cancel, restart, library, STT fallback/reuse lulus.
- Hermes contract fixture: correct loopback auth + idempotency key, max24 source-bound candidates, strict output unknown/duplicate/overlap/extra fields/noninteger/invalid reason, deny advertised enabled tools or wrong alias, primary and fallback actual runtime, reject unknown providers, token allowlist, ambiguous POST timeout not reposted, known run poll, timeouts/stop, cooperative cancellation.
- Real synthetic MP4 → SRT cues → mock Hermes → local validated selections → FFmpeg MP4/SRT/TXT/manifest delivery ZIP, no source filename leaked to director; restart after commit candidates with bearer absent, no second inference. Invalid model plan local fallback, explicit disabled/no transcript path does not contact Hermes. This tests actual local render, not real AI model quality.
- npm test: 26 existing engine assertions, STT UI DOM double and Hermes UI DOM double (configured not connected, opt-in explanation, selector disable); node --check app.js and engine.js. CLI qa_hermes.py syntax/help checked.
- No network provider calls, purchases or actual keys. Fixture keys excluded from journal/result/health, templates use empty values. No new media included.

## Belum diuji
- Live Hermes service installed, real OpenCode Go and Vercel Token Pass scoped credential/failover/quotas, runtime reporting with actual version; preflight contract based on official API/docs and source.
- Accuracy/editorial quality, STT live Indonesia and diarization-to-face, real podcast dataset, visual browser/mobile/Windows physical; browser logic QA is DOM double only. Actual pixel parity not verified.
- Live stop may not stop provider charges; run waiting deadline is not SLA. OS isolation/no tools profile configuration still must be verified on host before enabling. No public deployment.
- GreenCloud VPS CPU/storage/policy, resource guard, benchmark; v0.7.5.

## Reproduce
```bash
npm test
node --check dist/app.js
node --check dist/engine.js
python -m unittest discover -s tests -p '*_test.py' -v
```
Read-only preflight `python -m scripts.qa_hermes` requires installed isolated profile and bearer. `--live` sends synthetic text and may incur quota. Real QA walkthrough in HERMES-DIRECTOR and AI-PROVIDERS.
