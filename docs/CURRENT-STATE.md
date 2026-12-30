# Kondisi terakhir — v0.7.4+podcast.1 (30 Desember 2026)

Code patch `e3768e4` is on private `main`; this verification and documentation follow it. Check GitHub `main` before using this workspace snapshot; no force push. Patch is additive on v0.7.4; personal local scope, no app login or SaaS, and no v0.8–v1.0.

## Implemented
- v0.7.3–v0.7.4 features remain in place: grounded clip candidates and motion, cautious AV evidence, smart zoom, AI Control defaults and durable admission caps.
- New Clean Podcast default, Cinematic Podcast, and Smart Hybrid presets. Clean disables graphics and brand. Cinematic keeps grounded full-screen scenes. Hybrid chooses at most two number/comparison cards with total coverage capped at 15% and compact panel layout.
- Automatic opening still is taken from the tracked source frame. A short title hook is selected from complete, in-range transcript cues or timestamped words. A missing usable hook leaves a still without title and adds a warning. Source audio and subtitle timestamps continue.
- Old in-flight job requests missing the new preset field resume as legacy. Direct MP4 titles without the opening option retain their previous full-clip display.

## Verification / boundaries
`docs/QA-REPORT.md`: JavaScript unit/DOM-double tests and 71 Python tests pass, with actual local FFmpeg MP4 rendering and caption/title frame checks. Synthetic and supplied-source render samples were reviewed. The connected browser cannot reach this isolated workspace, so full browser visual testing is pending. No live Deepgram, ElevenLabs, Hermes, OpenCode Go, Vercel or account billing was tested. Speech accuracy needs owner-approved natural podcast ground truth. No Windows hardware or VPS benchmark.

## Next
v0.7.5 stays gated on Aulya's VPS purchase. Then assess FFmpeg policy, CPU/disk and backup with private access. No v0.8–v1.0.
