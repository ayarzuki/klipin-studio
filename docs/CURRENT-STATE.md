# Kondisi terakhir — v0.7.4 (30 Desember 2026)

Baseline v0.7.2 private main 5710798bbce4cbde59e802786c2a5d456282e656, tree 353a2116795e63d5c81b45543e8acaa399d54ef9 identik checkout sebelum patch. Scope Aulya: personal clipper, tidak ada akun aplikasi, login, SaaS billing, multi-tenant, public exposure atau v0.8–v1.0.

## Implemented in this patch
- v0.7.3: smarter editorial candidates, strict nonoverlap/duplicate screening, grounded bounded cutaway options, Hermes selection by existing IDs only; freeze candidate pool before submit. Audio diarization + independently supported in-shot mouth evidence (not identity), separate counts, smart zoom, quality flags + grounded description. Existing video/caption/motion, ZIP and checkpoints preserved.
- v0.7.4: server-owned Control Center defaults/usage/rates, provider configuration vs observed outcomes, explicit read-only Hermes profile preflight; 120 minutes external audio, 20 Hermes runs UTC day by default, adjustable; attempts counted before call, crash/resume conservative, no key in UI, partial estimate optional only. Current-control quality flags across recent jobs, no automatic external calls.
- See ADVANCED-CLIPPING.md and AI-CONTROL-CENTER.md; previous v0.7.2 documented in QA-REPORT-v0.7.2.md.

## Verification / boundaries
See QA-REPORT.md for test counts and actual results. Real provider credentials, gateway entitlement/rates, live model accuracy, actual podcast quality, Windows physical laptop, VPS benchmark not confirmed. No claim of render parity at all pixel/zoom settings, or provider failover in real accounts. Default local/Smart, cloud opt-in. No user login; private access via loopback/network boundary is mandatory.

## Next
v0.7.5 deferred until owner buys VPS. Prepare private deployment only after confirmation: FFmpeg permission/sustained CPU policy, 4-core/8GB/60GB storage benchmark, retention and cleanup, secure private tunnel/VPN, real short live API tests with approval, backup of runtime including ai-control journal. No v0.8–v1.0.
