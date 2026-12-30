# AI Control Center — v0.7.4

Personal dashboard; no account, login, billing, credits or SaaS. Open **AI Control** in the sidebar while using the local worker. Portable HTML has no server ledger. No model credentials are accepted through the settings endpoint.

## Workflow
- Set default STT (Whisper/Deepgram/ElevenLabs), opt-in cross-cloud fallback, smart/editorial/Ollama/Hermes selection, render profile, resolution, and review-before-render. Defaults are applied to the current/new UI workflow, not retroactively to queued jobs; each auto dialog still exposes provider/mode and sends explicit job options. Defaults local/STT, smart ranking, 720p balanced, review-first.
- Server configuration status comes from environment/installed packages. Recent observed statuses originate from actual jobs, not health checks. OpenCode/Vercel rows indicate planned Hermes routes; they do not certify real credentials/entitlement. **Periksa profil Hermes** explicitly runs a read-only loopback profile preflight, no inference, no gateway connection proof. Model routes remain fixed to the dedicated Hermes profile (see HERMES-DIRECTOR).
- Daily combined external STT admission cap defaults 120 minutes; Hermes run cap defaults 20; day rolls over at UTC midnight. 0 blocks new requests. Local Whisper/SRT/editorial/render unaffected. A cloud fallback counts separately. Denied STT attempt fails cleanly (explicit signal fallback remains possible); denied Hermes run uses editorial local. Caps are local admission guardrails, not exact external service quotas.
- Each external admission is atomically journaled before submission. Pending/failed/unknown attempts count; job deletion does not delete usage ledger; previous-version calls are not backfilled. Committed STT result and saved Hermes runs reuse checkpoints without a new paid admission. A crash before STT checkpoint may require explicit retry; each new call counts again. Hermes internal retries/failover may consume more than one provider request for a single recorded run.
- Rate inputs optional USD per audio hour (STT) or million input/output tokens (LLM); a successful request's simple estimate uses snapshot rates when admitted. Unknown rates, failed/pending requests, missing token fields or unknown runtime route yield unknown cost. Estimated sum is **partial**, not account spend or balance: actual subscription, cache, free tiers, taxes, rounding, internal retries/fallbacks and provider-specific billing are not inferred. Do not enter subscription/token-pass fees as token rates unless calculating your own effective estimate.
- Review count is heuristic flags on recent completed auto results (up to 100 recent jobs), not human review status or AI accuracy. Raw captions and keys not exposed by control status.

## Data and API
- `GET /api/control` — settings, UTC aggregates, last observed status, newest 50 admissions, recent job quality, provider configured status. Read-only, no cloud request.
- `PUT /api/control/settings` — validated full settings; invalid input rejected. Store preferences and rates only, no keys, URLs or models.
- `POST /api/control/hermes-check` — authenticated fixed loopback preflight, no run POST.
- `KLIPIN_DATA_DIR/ai-control/settings.json` and `event-*.json`; atomic JSON, one process/worker per runtime. Keep this directory with runtime backup; no automatic pruning/deletion. Corrupt JSON blocks new admissions instead of resetting limits. No keys or transcript excerpts. Protect runtime as private data.
- Keep existing host/origin guards. On VPS, bind loopback and use private tunnel/VPN. Do not expose without network-level access control; no app login by request.

## QA/deferred
Mocked STT and Hermes only. Actual account tariffs, credit limits, network quality and real provider connection require owner credentials and explicitly approved live short test. VPS deployment, retention, disk/CPU benchmark deferred to v0.7.5.
