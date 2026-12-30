# Studio pribadi v0.7.4+podcast.1

Scope Aulya: pemakaian akun clipper pribadi. Tidak ada registrasi/login aplikasi, credits, billing, multi-tenant, integrasi kredensial sosial atau milestone v0.8–v1.0. Jalankan hanya localhost:8765; unggah output secara manual.

## Dari video panjang menjadi paket short

1. Jalankan paket lokal. Impor sumber berizin dan SRT jika ada. Untuk sumber yang sudah dipakai, Pustaka → Sumber → Buka sumber.
2. Siapkan key STT di environment server bila memakai cloud. Auto clipping: pilih Deepgram Nova-3 / ElevenLabs Scribe v3 atau Whisper lokal, bahasa Indonesia, target 15–90 detik, maksimal 8 klip, Smart/Editorial/Ollama/Hermes Director opsional, fokus topik, neural landmark/mouth motion ringan/face. Pilih Clean Podcast (default), Cinematic Podcast atau Smart Hybrid. Clean membuka dengan still dan hook dari teks clip, Cinematic menambah motion full-frame, Hybrid membatasi dua panel angka ringkas. Matikan opening untuk mempertahankan gerak dari frame pertama. Matikan render langsung untuk review. UI default paket upload ON.
3. Antrean memuat pending/running/cancelling/cancelled/interrupted/done/error. Tutup dialog = job tetap berjalan. Hentikan = cancel; FFmpeg berhenti, model native menyelesaikan operasi aktif sebelum checkpoint. Pada restart status job terhenti, Lanjutkan / Coba lagi memakai request lama. Model yang baru terpasang atau setting baru: mulai job baru.
4. Review momen, skor editorial bukan prediksi viral, subtitle, angka, motion, speaker lane, fallback. Koreksi crop X/Y atau Edit keyframe crop (waktu sumber, X/Y).
5. Safe area portrait menaikkan subtitle; panduan preview saja. Posisi Standard tetap ada. Profil render Cepat/Seimbang/Kualitas mengubah preset/CRF CPU FFmpeg. Preset browser menyimpan brand/theme/ratio/width/group/graphics/framing/placement/profile/delivery. Pilih 360p untuk draft, 720/1080 untuk final.
6. Simpan proyek: browser draft kecil + bila server lokal, salinan sumber dan JSON lengkap termasuk B-roll. Pustaka → Draft → Buka editor. Ekspor JSON juga sebagai backup pengaturan; tanpa video. Tidak ada akun.
7. Pustaka → Hasil: unduh ZIP atau MP4 individual; ZIP dapat menyertakan SRT, TXT kutipan dan manifest. Tulis ulang caption manual sesuai suara, jangan klaim angka/momen yang tidak ada. Render ulang setelah edit; ZIP awal tetap.
8. Pustaka → folder salinan ekspor (path absolut folder yang sudah ada); hasil berikut otomatis disalin, tombol Salin untuk hasil lama. Tidak menimpa file. Jika folder hilang, hasil internal tetap tersedia dan warning ditampilkan.
9. Audit ruang penyimpanan; hapus hasil/draft/sumber/journal hanya dengan konfirmasi. Sumber tidak boleh dihapus selama dibutuhkan draft atau job aktif/recoverable. File eksternal tidak dihapus. ZIP + MP4 internal menggandakan kebutuhan ruang; backup sebelum cleanup.

Runtime persisten di folder data user; lihat README untuk path/migrasi. Satu server per data directory. Tidak menjamin power-loss, GPU, AV accuracy real-world atau parity pixel antara Canvas dan ASS.

## Cloud STT
Pilih Fresh bila perlu mentranskripsikan ulang sumber yang sudah punya subtitle. Fallback provider cloud opt-in; berbeda dengan fallback tanpa transkrip. Hasil kosong manual tidak menimpa subtitle lama. Periksa actual provider, warning dan speaker label audio. Live API dapat menagih penggunaan; simpan secret di backend dan periksa provider sebelum retry job yang timeout. Lihat AI-PROVIDERS.md.


## Hermes Director
Siapkan dedicated profile sesuai HERMES-DIRECTOR.md. Pilih Hermes di Seleksi klip untuk mengirim excerpt dan fokus ke chain LLM. UI status configured belum menunjukkan koneksi. Review skor editorial dan rute aktual (OpenCode Go / Vercel AI Gateway) atau warning fallback. Kuota provider dapat terpakai; jika run tidak pasti, periksa Hermes dan dashboard sebelum mulai job baru. No shell/tools; backend tetap menjalankan seluruh media pipeline.


## v0.7.4+podcast.1
Clean Podcast adds a tracked opening still for up to two seconds. The title comes from the selected clip's source transcript. Audio and subtitle timing continue. Review the hook before upload. If the clip has no suitable complete phrase, the still has no hook and the plan shows a review warning. Cinematic Podcast shows grounded full-screen motion after the still. Smart Hybrid shows up to two compact number/comparison panels, limited to 15% combined clip coverage. Older queued requests keep their saved legacy defaults.

## v0.7.4
AI Control stores default STT, ranking, render profile/resolution, and review-first plus daily limits. Settings apply to UI/new jobs, not immutable jobs; ledger independent of job deletion. Back up ai-control alongside runtime.
