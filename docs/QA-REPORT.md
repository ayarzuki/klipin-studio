# QA v0.7.3–v0.7.4 — 30 Desember 2026

## Scope and reproducible commands
- `node --check dist/app.js && node --check dist/engine.js`
- `npm test`: 30 engine assertions passed (26 prior + 4 zoom geometry), STT and Hermes DOM doubles.
- `python -m unittest discover -s tests -p '*_test.py' -v`: 63 tests passed, 53 regression + 6 advanced + 3 control + 1 real zoom pixel test. Includes actual synthetic FFmpeg MP4/ZIP delivery; external HTTP mocked only.
- Advanced: full cue/word containment, numeric negation fallback, cutaway budget, lexical dedupe, strict Hermes motion IDs, speaker fusion independent evidence, silence/overlap/reset, zoom criteria.
- Control: persistent admissions, UTC rollover, failed/pending requests count, unknown estimates, snapshot rates, secret exclusion, zero-cap denial before STT, origin guard, corrupt journal fails closed; STT/Hermes checkpoint resume does not add event. Quality counts from finished auto job.
- Renderer: actual FFmpeg synthetic red edge cropped away at 112% vs 100%; existing crop Y/animated pixels, captions/ASS, package ZIP and delivery tests remain. Canvas crop function assertions (not exact full visual parity).
- Initial regression found that requiring fully contained text for manual delivery removed a legacy overlapping-cue excerpt. Preserved manual caption, explicitly marked overlapping excerpt, and added grounded description; auto export uses strict contained excerpt.

## Not verified
- Live Deepgram, ElevenLabs, Hermes, OpenCode Go, Vercel Token Pass, DeepSeek runtime/catalog or actual billing. No real cloud requests or owner keys.
- Real podcast accuracy (active speaker mapping, word timing, clip editorial quality, motion), model downloads, native Windows, VPS 4-core/8GB/60GB sustained performance, actual video production workflow.
- Browser UI visual test attempted using Playwright/Chromium; wrapper exists but Chromium binary absent. Static DOM and engine tests only; manual desktop/mobile review remains. Do not claim visual parity.
- Test real accounts only on approved short source, with explicitly authorized spend, after isolating Hermes. v0.7.5 waits on VPS purchase.
