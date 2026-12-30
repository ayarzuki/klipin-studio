# QA v0.7.4+podcast.1 — 30 Desember 2026

## Commands and results
- `node --check dist/app.js && node --check dist/engine.js`: pass.
- `npm test`: pass, including 15 baseline engine assertions, prior UI checks and the podcast preset/canvas timing test doubles.
- `python -m unittest discover -s tests -p '*_test.py' -v`: 71 tests pass. Includes 7 focused podcast tests and actual FFmpeg checks for intro still timing, resume-compatible clean default, caption and title rendering, and compact Smart Hybrid motion output.
- `python scripts/build_portable.py Klipin-Studio-Preview-v0.7.4.html`: built the standalone preview from current `dist` source.
- FFprobe confirmed H.264/AAC portrait exports from supplied podcast material. Sample frames reviewed for opening, live podcast and cinematic motion. Hybrid render was also verified with a synthetic source.

## Coverage
- Clean default disables motion and branding and creates an intro title only from transcript text in clip bounds. Partial ASR phrases use contained timed words. Missing qualifying hook remains empty. Intro duration never exceeds 2 seconds and leaves motion after the intro.
- Cinematic retains grounded concepts and real FFmpeg render/ZIP path. Smart Hybrid selects only numeric/comparison cards, at most two per clip, with total duration no greater than 15 percent. Compact panel renderer works in FFmpeg.
- Canvas unit test verifies preset switching, opening start/end, hook, and compact scene timing. FFmpeg pixel-delta checks confirm the intro samples one still while the later frame resumes motion.
- Older requests with no preset field enter legacy mode during dispatch. New request schemas reject invalid preset names.

## Boundaries
- A connected browser was attempted, but its workspace is isolated from this execution container and cannot reach `127.0.0.1:8765`. No full browser or mobile screenshot test. DOM tests use a test double.
- Tests use synthetic FFmpeg media and the owner's supplied podcast references. There is no annotated natural dual-speaker accuracy benchmark. Caption wording and hook quality still need review against actual STT output.
- No live Deepgram, ElevenLabs, Hermes, OpenCode Go, Vercel Token Pass, provider cost or external model validation. No Windows device or VPS benchmark.

## Reproduce
```bash
node --check dist/app.js && node --check dist/engine.js
npm test
python -m unittest discover -s tests -p '*_test.py' -v
python scripts/build_portable.py Klipin-Studio-Preview-v0.7.4.html
```
