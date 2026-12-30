# Handoff — v0.7.4+podcast.1

Source: https://github.com/ayarzuki/klipin-studio (private main), current code patch `e3768e4`, followed by the QA/docs update. Clone the current GitHub main; never force-push from old ZIP. Read AGENTS.md, CURRENT-STATE, ROADMAP-PRODUK, CHANGELOG, QA-REPORT, ARCHITECTURE, AI-PROVIDERS, HERMES-DIRECTOR, ADVANCED-CLIPPING, AI-CONTROL-CENTER, AUTO-PIPELINE, PERSONAL-WORKFLOW. Aulya personal workflow only.

## Run + recovery
- Windows Python 3.11/3.12, FFmpeg: run-windows.bat / run-ai-windows.bat; Linux bash run.sh. Hermes isolated dedicated OS user/profile, scoped keys; see HERMES-DIRECTOR. Only configure actual keys when owner ready. Browser-only preview stays offline.
- `npm test`, `python -m unittest discover -s tests -p '*_test.py' -v`. `python -m scripts.qa_hermes` read-only preflight; --live and qa_auto external modes can cost money; only with owner approval.
- Back up data directory including ai-control/settings.json, event-*.json, job checkpoints and library. Resume known Hermes run, don't submit unknown intents again; STT retries when result not committed may charge and count again. Daily limits UTC; no tagihan exact. Keep one process per runtime. No secrets/media/model weights in source.
- Key implementation: backend/advanced.py, fusion.py, editorial.py, landmarks.py, speaker.py, providers/hermes.py, providers/stt.py, control.py, app.py and dist. Old checkpoints preserved; do not retroactively regenerate completed clips on resume.

## Podcast preset contract
- AutoRequest `podcastPreset=clean|cinematic|hybrid` defaults clean, with `openingEnabled=true`. Clean suppresses semantic graphics and brand. Cinematic uses bounded grounded motion after the intro. Hybrid allows up to two numeric or comparison cards and caps aggregate display at 15% of clip duration. The compact panel uses ASS and Canvas.
- The opening duration is at most 2 seconds or one-third of a very short clip. The still samples the crop center near the opening. Hook selection uses cue-contained text or timed words wholly within the clip. Missing hook yields still only plus warning.
- Existing jobs without the field resume in legacy mode. Do not reinterpret frozen checkpoints. Direct manual RenderRequest opening remains opt-in.

## Next Codex task (only after owner confirms VPS)
> Prepare v0.7.5 private deployment of v0.7.4+podcast.1. Confirm VPS provider FFmpeg/CPU policy and OS. Benchmark 4 vCPU E5v4, 8 GB RAM, 60 GB SSD for one concurrent worker, FFmpeg CPU/full pipeline, disk retention and backups. External AI opt-in; keep dedicated Hermes profile and private network-only access, no open public unauthenticated service. Run mock/regression suite first, synthetic short smoke tests using user-approved keys/cost only. Inspect actual Indonesian podcast review quality and resource use. Update docs/changelog/QA and push non-force; don't introduce v0.8-v1.0, app auth, SaaS billing or social auto-upload. If VPS isn't ready, pause after repo verification.
