# Roadmap Klipin Studio — pribadi

27 Desember 2026 · checkpoint **v0.7.0 alpha lokal**. Scope sesuai Aulya: alat clipper pribadi, bukan SaaS. **Tidak ada milestone v0.8, v0.9, v1.0, autentikasi, akun aplikasi, kredensial sosial, subscription, billing, kredit, deployment publik atau multi-tenant.** Versi setelah ini hanya perawatan bila dibutuhkan; tidak ada target rilis baru.

## Deliverables v0.7

| Prioritas | Task | Status |
| --- | --- | --- |
| P0 | Durable jobs, restart/retry/cancel | Teruji: kill server FFmpeg di batch, reuse MP4/checkpoint, antrean, pembatalan subprocess |
| P0 | Pustaka, draft, direktori ekspor, cleanup | Teruji: persist setelah restart, konfirmasi, penjagaan draft/source, browser flow |
| P0 | QA podcast raw 3–10+ menit 2+ speaker berizin | Belum tersedia; referensi screen recording tidak merupakan ground truth |
| P1 | Laptop ringan, CPU/GPU | CPU profiles implemented; kinerja Windows fisik/GPU belum diukur |
| P1 | Safe area, brand preset, parity | Posisi/guide/preset ditambah; pixel parity dan safe area platform tidak dijamin |
| P1 | ZIP MP4 + SRT + judul/caption | Teruji: rebase, data asli, manifest, klip individual, delivery opsional |

## Checklist maintenance (bukan milestone versi)

- [ ] Coba sumber raw milik pengguna 3–10+ menit dua pembicara; anotasi speaker/momen; review ASR, cut, tracking, motion, subtitle yang tertutup UI platform.
- [ ] Uji Windows Lenovo fisik, pemakaian RAM, durasi sumber panjang, variasi format dan kapasitas/low disk.
- [ ] Uji visual parity Canvas/ASS pada semua tema/rasio/resolusi termasuk cinematic, subtitle panjang, B-roll.
- [ ] Jika diperlukan sesuai perangkat, evaluasi GPU dengan fallback CPU; **tidak diimplementasikan**.
- [ ] Jika diperlukan, lock antarproses runtime dan handle disk penuh/power-loss/restore dari backup; saat ini satu server per dir.
- [ ] Regular backup, perbaiki bug atas kebutuhan nyata. Jangan expand ke SaaS/auth.

Histori fitur versi sebelumnya tetap di CHANGELOG dan QA arsip.
