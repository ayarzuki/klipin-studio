# Hermes AI Director — v0.7.2 (30 Desember 2026)

**Keputusan pemilik Aulya:** Hermes sebagai orchestrator keputusan editorial; OpenCode Go DeepSeek V4.1 Flash utama, Vercel Token Pass DeepSeek V4.1 Flash cadangan. Seluruh job, file, STT, tracking, motion dan render tetap dikelola worker Klipin. Tidak ada akses shell, browser, file atau MCP yang diperlukan pada tahap ini. Tidak menambah login pengguna.

## Routing
| Lapisan | Rute | Model |
| --- | --- | --- |
| Klipin → Hermes | http://127.0.0.1:8642/v1/runs (Bearer internal, profil `klipin-director`) | alias `klipin-director` |
| Hermes primary | `opencode-go` / `OPENCODE_GO_API_KEY` | `deepseek-v4.1-flash` |
| Hermes fallback | `ai-gateway` / `AI_GATEWAY_API_KEY` | `deepseek/deepseek-v4.1-flash-1214` |
| Jika Hermes gagal/tidak valid | editorial lokal berbasis teks | tidak ada LLM/embedding tambahan |

Hermes sendiri mengatur fallback provider sesuai kategori error/versi; Klipin tidak memanggil provider langsung atau mencoba provider kedua sendiri. Jangan mengasumsikan semua status 402/429/auth memicu failover tepat waktu. Model ID diperiksa lewat katalog resmi, **belum diuji pada akun Aulya**. Pastikan workspace Go berlangganan dan model tersedia di picker Hermes/Console. Gunakan **Token Pass-scoped** key dari dashboard/CLI Vercel, bukan key AI Gateway biasa (key biasa dapat menggunakan saldo pay-as-you-go ketika jatah Token Pass habis). Tidak memasang atau membeli subscription otomatis. Billing aplikasi tidak ada. Laporan runtime dari Hermes bukan bukti jenis kredensial/penagihan; verifikasi di dashboard provider.

Dokumentasi resmi diperiksa 30 Desember 2026:
- [Hermes API Server / Runs API / capabilities / toolsets](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/api-server.md)
- [Hermes provider fallback, credentials](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/fallback-providers.md)
- [Hermes config](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/configuration.mdx)
- [Profile commands](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/reference/profile-commands.md)
- [OpenCode Go model catalog](https://models.opencode.ai/providers/opencode-go/) / [harness API](https://opencode.ai/docs/console/harnesses)
- [Vercel DeepSeek V4.1 Flash 1214 Token Pass](https://vercel.com/changelog/deepseek-v4-1-flash-1214-is-now-available-in-token-pass)
- [Token Pass scoped keys vs standard keys](https://changelog.vercel.com/kb/guide/vercel-token-pass-vs-opencode-go)

## Setup Linux (direkomendasikan untuk VPS nanti)

1. Instal Hermes resmi pada host yang sama menggunakan instruksi [Nous Research](https://hermes-agent.nousresearch.com/). Gunakan versi yang menyediakan authenticated `/v1/capabilities`, `/v1/toolsets`, Runs submission/status/stop dan runtime metadata. Jangan menggunakan agent pribadi yang memiliki alat/skill/akun. Jalankan dengan OS user non-root terpisah dari Klipin, tanpa izin baca runtime, data video, repo private, SSH key, key STT atau secrets lain. Jangan expose port 8642. Jika port dipakai agent lain, pindahkan agent lain; Klipin v0.7.2 sengaja fixed loopback port, alias.
2. Buat profil baru (tanpa clone). Jalankan dari direktori kosong, tidak dari folder source pribadi. `hermes profile create klipin-director --no-skills`. Lihat lokasi dengan `hermes profile list`. Default Linux `~/.hermes/profiles/klipin-director`. Jangan menimpa profil yang sudah berisi data. Salin/merge **template** `config/hermes/config.yaml.example` ke config.yaml profil baru setelah memeriksa kompatibilitas versi. `platform_toolsets.api_server: []` harus eksplisit. Jangan mengaktifkan MCP, plugins, delegation, memory, skill baru, model_routes/overrides, chat channel, cron atau gateway multiplexing. Set `agent.max_turns: 2`, `api_max_retries: 0`, `auto_recovery_cycles: 0`, `offline_wait_minutes: 0`, satu concurrent run, disable auto-title. Retry/fallback internal Hermes tetap bergantung versi.
3. Isi `profile.env.example` pada file .env milik profil baru (bukan repo); gunakan editor lokal, chmod 600. Isi key OpenCode Go dan Vercel Token Pass-scoped. Buat bearer internal acak dengan `python -c "import secrets; print(secrets.token_urlsafe(32))"`, simpan di `API_SERVER_KEY` Hermes dan secret Klipin yang sama. Jangan paste di chat. `API_SERVER_MODEL_NAME=klipin-director`. Tidak set CORS. Tidak gunakan key provider sebagai bearer internal.
4. Cek `hermes -p klipin-director model` bila perlu pilih model yang sama; `hermes -p klipin-director fallback list` dan `fallback check` sesuai versi CLI; jangan menerima route/provider tak diinginkan. Start foreground `hermes -p klipin-director gateway`. Verifikasi bind 127.0.0.1:8642, profile dan toolset. Gunakan terminal lain/OS user Klipin. Jangan jalankan gateway default atau multiplex pada port itu.
5. Atur Klipin di terminal server (sama dengan STT; API key LLM hanya di Hermes):
```bash
read -rsp "Hermes internal bearer: " KLIPIN_HERMES_API_KEY; echo
export KLIPIN_HERMES_API_KEY
export KLIPIN_HERMES_ENABLED=1
bash run.sh
```
Windows PowerShell (Hermes dapat dijalankan terpisah di host yang menyediakan localhost API; bila WSL, periksa loopback secara nyata):
```powershell
$env:KLIPIN_HERMES_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Hermes internal bearer" -AsSecureString)).Password
$env:KLIPIN_HERMES_ENABLED = "1"
.\run-windows.bat
```
`python -m scripts.qa_hermes` menjalankan **read-only preflight**, tidak meminta inferensi. `python -m scripts.qa_hermes --live` mengirim kandidat sintetis, menggunakan kuota sungguhan dan memverifikasi rute/plan; lakukan hanya jika siap. Setelah itu gunakan video pendek berizin pada QA auto:
```bash
python -m scripts.qa_auto path/to/owned.mp4 --provider deepgram --language id --ranking hermes --framing light --target 15 --count 1 --delivery
```
Uji ElevenLabs terpisah. CLI auto gagal jika Hermes fallback lokal agar kegagalan tidak dianggap live pass. Jangan sengaja memicu limit atau mengubah kredensial untuk menguji fallback tanpa persetujuan; jika ingin validasi Vercel secara nyata, gunakan profile baru/tanpa primary yang tidak terhubung ke main app dan cek dashboard.

## Kontrak Klipin

- /api/health.hermes: configured (opt-in env + key, **bukan koneksi**), agent, planned primary/fallback, verified=false (tidak ada call pada health). Legacy default rankingMode=smart.
- POST /api/auto/{media_id}: `rankingMode: "hermes"` secara eksplisit memberi izin untuk mengirim kandidat excerpt/focus ke Hermes dan chain LLM. Cloud STT consent/fallback tetap terpisah. SRT reuse dan audio-only bypass tetap bekerja; tidak ada transkrip, tidak ada Hermes call. Tidak ada key/URL/model override dari browser.
- Worker memilih hingga 24 kandidat dari local editorial pool (hingga 96 internal, dengan prioritas bucket waktu dan fokus). Tiap excerpt maksimal sekitar 1200 karakter (opening/ending jika dipotong, flag), total payload UTF-8 max 100kB. Kirim ID, batas waktu sumber, excerpt, fitur editorial lokal, target/count/focus saja. Tidak kirim file, media id, nama video, audio, full transkrip, speaker identity atau key provider. Kutipan bisa mengandung data pribadi; batasi sumber yang digunakan. Hermes menyimpan sesi dan provider bisa menyimpan data sesuai kebijakan mereka. Hapus sesi Hermes secara manual sesuai kebutuhan.
- Preflight: `GET /v1/capabilities` memastikan alias, auth dan run features, `GET /v1/toolsets` menolak toolset advertised enabled; **bukan verifikasi keamanan semua plugin/MCP/OS atau rute sebelum inference**. Config dan isolasi OS tetap wajib; jangan memakai agent general-purpose. Klipin tidak membuat tool atau MCP endpoint. Dedicated profile prompt menandai transcript/focus sebagai data tak tepercaya.
- POST satu kali per job dengan Idempotency-Key stabil dan session_id khusus. Simpan intent sebelum submit, simpan run_id setelah diterima, poll status. Deadline tunggu 150s (ditambah operasi HTTP aktif/stop bounded, bukan SLA). HTTP no redirect, trust_env=False, connect 3s/read 10s per operasi, response 512KiB. Stop best-effort saat cancel, timeout atau nonterminal error; provider yang sudah menerima request mungkin terus bekerja/menagih. Crash tanpa run ID → fallback lokal saat resume, tidak kirim ulang. Resume known run → poll, bukan submit lagi. Jika candidates checkpoint sudah committed, tidak ada request ke Hermes lagi walau key hilang. Jangan menghapus checkpoint untuk mengulang paid call.
- Accept hanya terminal `completed`, runtime provider/model sesuai allowlist, strict JSON tanpa markdown atau extra fields:
```json
{"selections":[{"id":"edit-1-3","score":84,"reason":"context"}]}
```
  Max jumlah sesuai setting; unique ID existing, nonoverlap ketat, skor integer 0–100, reason enum hook/context/closure/insight/focus/variety. Judul dan timestamp dari kandidat lokal, bukan model. Tidak mencampur hasil invalid dengan hasil sukses, tidak mengarang angka/motion, tidak prediksi viral. Output invalid → stage fallback editorial lokal, tanpa retry Hermes.
- Result `director`: requested,status=ok|local_fallback|skipped,candidate_count; pada sukses provider/model aktual dari runtime, fallback_used, run_id dan usage token integer jika dilaporkan; pada gagal error_code + warning. Tidak menyimpan raw output / response body / key dalam audit. Metadata token **bukan** biaya riil. Kandidat dan rencana berisi excerpt lokal yang sudah ada. UI menunjukkan rute aktual, bukan label rute yang diasumsikan, dan fallback reason.
- Renderer Framing/FFmpeg & motion planner tetap deterministic; no LLM-generated render commands. v0.7.3 akan meningkatkan selection/grounded motion/speaker fusion lebih lanjut.

## Batas dan QA
Mock transport menjalankan contract, fallback audit dan actual FFmpeg ZIP, cancel/resume. Belum menjalankan Hermes asli atau LLM akun Aulya; belum memvalidasi fallback/timing rute nyata, akurasi editorial, billing, Windows fisik, deployment VPS. Jangan klaim agent berjalan live hanya karena health configured. Check provider quotas before retry. Dengan kedua provider gagal, Klipin tetap local editorial. No public deployment.


## v0.7.3–0.7.4
Optional motion_ids are strictly validated against each frozen candidate motion_options. Usage admission is recorded before the run POST and usage_id persisted with intent; known runs reuse existing event. Personal daily run cap only counts admissions, not internal gateway calls. Control Center read-only preflight does not verify external provider connectivity.
