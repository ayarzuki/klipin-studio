# Petunjuk untuk Codex / model berikutnya

Sebelum mengubah kode:
1. Baca `docs/CURRENT-STATE.md`, `docs/ROADMAP-PRODUK.md`, `docs/CHANGELOG.md`, `docs/HANDOFF.md`, `docs/ARCHITECTURE.md`, `docs/AUTO-PIPELINE.md`, `docs/SMART-ENGINE.md`, `docs/PERSONAL-WORKFLOW.md`, `docs/AI-PROVIDERS.md`, `docs/HERMES-DIRECTOR.md`, `docs/ADVANCED-CLIPPING.md` dan `docs/AI-CONTROL-CENTER.md`.
2. Cek `git status`, file nyata, dependency, dan hasil tes. Catatan adalah petunjuk; kode dan pengujian tetap sumber kebenaran. Jangan mengubah status dari "direncanakan" menjadi "terverifikasi" tanpa bukti.
3. Pertahankan frontend statis yang bisa dijalankan offline/browser dan backend Python lokal. **Scope pemilik Aulya: penggunaan clipper pribadi, tanpa autentikasi, akun aplikasi, kredit, subscription, billing, multi-tenant, deployment publik atau milestone v0.8 sampai v1.0.** Jangan menambah scope itu kecuali instruksi baru. Instruksi 30 Desember 2026: patch v0.7.1 STT Deepgram + ElevenLabs; v0.7.2 Hermes AI Director + OpenCode Go/Vercel Token Pass, VPS sebagai patch terpisah, bukan SaaS. Cloud STT dan Hermes hanya opt-in. Director hanya bounded excerpt/focus, tanpa file/akses shell/MCP, dan isolated profile. Jangan kirim key, video penuh, atau data pribadi tak berizin ke provider. Nama produk masih sementara. Jangan mengubah proyek Lolosin atau api-indo.
4. Semua timestamp editor berada pada waktu video SUMBER; rebase hanya saat export SRT/ASS/render. Gunakan contract di `docs/ARCHITECTURE.md`.
5. Jangan memasukkan video, transkrip pribadi, bobot model, API key, environment virtual, database runtime atau output besar ke Git/ZIP rilis. Jangan menggunakan skor viral palsu, progress palsu, atau memberikan klaim AI yang tidak didukung.
6. Uji jalur yang berubah dengan tes yang relevan. Preview dan file hasil wajib diperiksa bila mengubah renderer. Jangan memaksakan deployment ke hosting statis untuk tugas FFmpeg/Python.
7. Sebelum berhenti, update `docs/CHANGELOG.md`, `docs/CURRENT-STATE.md`, `docs/QA-REPORT.md`, `docs/HANDOFF.md` dan checklist roadmap. Catat file yang diubah, keputusan, hasil tes, keterbatasan, blocker, perintah selanjutnya dan langkah pemulihan.

## Perintah inti

- `python -m scripts.qa_hermes` (read-only preflight jika profil nyata dikonfigurasi; --live hanya opt-in, dapat berbiaya).

- `node --check dist/app.js` dan `node --check dist/engine.js`
- `npm test`
- `python -m unittest discover -s tests -p '*_test.py' -v`
- `python -m scripts.qa_auto path/to/video.mp4 --model base --language id --target 15 --count 2` (memerlukan model nyata)
- `python -m uvicorn backend.app:app --host 127.0.0.1 --port 8765`

Bind server hanya 127.0.0.1, pertahankan Host/Origin guard, jangan membuka server tanpa auth ke jaringan. Jangan hapus data tanpa instruksi. Simpan checkpoint source ZIP sebelum pause bila diperlukan; GitHub private main menjadi source of truth. Workspace dapat dibersihkan.
