# Studio pribadi v0.7

Scope Aulya: pemakaian akun clipper pribadi. Tidak ada registrasi/login aplikasi, credits, billing, multi-tenant, integrasi kredensial sosial atau milestone v0.8–v1.0. Jalankan hanya localhost:8765; unggah output secara manual.

## Dari video panjang menjadi paket short

1. Jalankan paket lokal. Impor sumber berizin dan SRT jika ada. Untuk sumber yang sudah dipakai, Pustaka → Sumber → Buka sumber.
2. Auto clipping: pilih Bahasa Indonesia, Tiny/Base/Small, target 15–90 detik, maksimal 8 klip, Smart/Editorial/Ollama opsional, fokus topik, neural landmark/mouth motion ringan/face, Cinematic/Editorial/Overlay. Matikan render langsung untuk review. UI default paket upload ON.
3. Antrean memuat pending/running/cancelling/cancelled/interrupted/done/error. Tutup dialog = job tetap berjalan. Hentikan = cancel; FFmpeg berhenti, model native menyelesaikan operasi aktif sebelum checkpoint. Pada restart status job terhenti, Lanjutkan / Coba lagi memakai request lama. Model yang baru terpasang atau setting baru: mulai job baru.
4. Review momen, skor editorial bukan prediksi viral, subtitle, angka, motion, speaker lane, fallback. Koreksi crop X/Y atau Edit keyframe crop (waktu sumber, X/Y).
5. Safe area portrait menaikkan subtitle; panduan preview saja. Posisi Standard tetap ada. Profil render Cepat/Seimbang/Kualitas mengubah preset/CRF CPU FFmpeg. Preset browser menyimpan brand/theme/ratio/width/group/graphics/framing/placement/profile/delivery. Pilih 360p untuk draft, 720/1080 untuk final.
6. Simpan proyek: browser draft kecil + bila server lokal, salinan sumber dan JSON lengkap termasuk B-roll. Pustaka → Draft → Buka editor. Ekspor JSON juga sebagai backup pengaturan; tanpa video. Tidak ada akun.
7. Pustaka → Hasil: unduh ZIP atau MP4 individual; ZIP dapat menyertakan SRT, TXT kutipan dan manifest. Tulis ulang caption manual sesuai suara, jangan klaim angka/momen yang tidak ada. Render ulang setelah edit; ZIP awal tetap.
8. Pustaka → folder salinan ekspor (path absolut folder yang sudah ada); hasil berikut otomatis disalin, tombol Salin untuk hasil lama. Tidak menimpa file. Jika folder hilang, hasil internal tetap tersedia dan warning ditampilkan.
9. Audit ruang penyimpanan; hapus hasil/draft/sumber/journal hanya dengan konfirmasi. Sumber tidak boleh dihapus selama dibutuhkan draft atau job aktif/recoverable. File eksternal tidak dihapus. ZIP + MP4 internal menggandakan kebutuhan ruang; backup sebelum cleanup.

Runtime persisten di folder data user; lihat README untuk path/migrasi. Satu server per data directory. Tidak menjamin power-loss, GPU, AV accuracy real-world atau parity pixel antara Canvas dan ASS.
