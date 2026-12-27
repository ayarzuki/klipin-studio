# Handoff — v0.7.0

Mulai dari ZIP **Klipin-Studio-v0.7.0.zip** yang tersimpan (bukan temp workspace/versi lama). Baca AGENTS.md, CURRENT-STATE, ROADMAP, CHANGELOG, QA-REPORT, ARCHITECTURE, AUTO-PIPELINE, SMART-ENGINE, PERSONAL-WORKFLOW. Pemilik Aulya hanya memerlukan penggunaan clipper pribadi. Tidak ada requirement milestone v0.8–v1.0, autentikasi, akun aplikasi, monetisasi atau upload sosial otomatis.

## Jalankan / uji
- Windows 11: ekstrak folder baru, Python 3.11/3.12, FFmpeg lengkap, run-ai-windows.bat; server 127.0.0.1:8765. Fresh venv; vision full **atau** light, bukan keduanya. Model resmi unduhan pertama, override offline README.
- Linux: bash run.sh; optional requirements AI/vision. Satu server per runtime. Default runtime persisten OS, data versi lama tidak dimigrasi; backup sebelum berpindah. File portable HTML browser-only berjalan tanpa server.
- `node --check dist/app.js && npm test`
- `python -m unittest discover -s tests -p '*_test.py' -v`
- `python -m scripts.qa_auto <video.mp4> --model base --language id --target 15 --count 2 --delivery` untuk raw video berizin; mode `--ranking editorial` tanpa embedding download. Lindungi media/transkrip pribadi. Disable telemetry.
- Deliverables tidak mengandung data runtime, model, referensi user atau secrets. Built-in demo original silent.

## Prompt Codex saat diperlukan
> Maintenance Klipin Studio v0.7 lokal untuk Aulya. Tidak membuat v0.8/v0.9/v1.0, autentikasi, credit, billing atau SaaS. Baca docs dahulu. Fokus hanya bug/optimalisasi yang diminta, QA Windows fisik/footage berizin, jujur tentang estimasi speaker dan skor editorial. Pertahankan request/checkpoint journal, atomic output, per-clip package, local library guard, schema 7 + legacy, localhost/Host/Origin dan telemetri off. Jangan hapus data tanpa konfirmasi. Uji nyata dan update docs/CHANGELOG/CURRENT-STATE/QA/HANDOFF/ROADMAP; simpan backup source.

## Distribusi repo GitHub-ready
Ekstrak paket GitHub-ready yang berisi direktori .git. Lihat docs/GITHUB.md; branch main dan tag v0.7.0 merupakan baseline awal, bukan histori commit v0.1–v0.6. Histori fitur terdokumentasi dalam CHANGELOG dan arsip QA. Jangan melakukan force-push atau memasukkan data pribadi.
