# Analisis referensi Klipin Studio

Tanggal analisis: 27 Desember 2026. **Klipin** merupakan nama sementara untuk aplikasi baru yang mengubah video panjang menjadi video pendek. Dokumen ini mencatat bukti dari dua video unggahan dan keputusan produk yang diturunkan dari bukti tersebut.

## Ringkasan

Referensi menunjukkan dua lapisan produk: hasil short dengan crop portrait, caption, dan motion graphic; serta editor yang memperlihatkan sumber, hasil, timeline, dan status lima modul editing. Nilai yang dituju adalah membantu pengguna menemukan potongan menarik, menjaga pembicara terlihat jelas, memperbaiki keterbacaan subtitle, dan mengekspor hasil yang benar-benar dapat digunakan.

Kedua video memperlihatkan hasil dan demonstrasi antarmuka. Keduanya belum membuktikan provider AI, proses otomatis penuh, kualitas pemilihan highlight dari video panjang, maupun arsitektur lima agent yang berjalan secara independen.

## Video A: perbandingan hasil

Sumber: `1000293411.mp4`, durasi **28,25 detik**, dimensi **771 × 720**. Waktu di bawah adalah posisi dalam video unggahan.

Tampilan membandingkan **Oyen Clips** di kiri dan **Motion Clips** di kanan. Sisi kiri menempatkan video landscape dalam area dengan latar blur. Sisi kanan memakai crop portrait yang lebih rapat pada pembicara, warna navy dan emas, teks besar, serta ilustrasi penjelas.

| Waktu | Yang terlihat | Implikasi produk |
| --- | --- | --- |
| 00:00 | Pembicara dan slate nama/judul | Template pembuka dan identitas konten |
| 00:02,86 | Penekanan kata “LIHAT DEH” | Caption atau keyword yang menonjol |
| 00:05,71 | Ilustrasi laporan keuangan dan tag harga saham | Sisipan visual sesuai konteks pembicaraan |
| 00:08,57 | Pembicara dengan penekanan kata “BAGUS” | Bergantian antara pembicara dan penjelasan visual |
| 00:11,43–00:14,29 | Ilustrasi laporan/kinerja dengan tanda centang | Template visual untuk menjelaskan gagasan |
| 00:17,14 | Pembicara kembali ditampilkan | Menjaga kesinambungan narasi |
| 00:20,00 | Kata “MENURUT SAYA” | Penekanan frasa yang sinkron |
| 00:22,86 | Adegan grafik dan tag harga | Grafik/ilustrasi sebagai bagian hasil akhir |
| 00:25,71 | Kata “INDONESIAN” | Teks besar di dalam komposisi short |

Nama yang tampil merupakan teks di video. Analisis ini tidak memverifikasi identitas orang dari wajah. Grafik dan ilustrasi merupakan bukti gaya editing; tidak ada bukti bahwa gambar tersebut dibuat otomatis oleh model tertentu.

## Video B: editor dan demonstrasi workflow

Sumber: `1000293410.mp4`, durasi **19,895 detik**, dimensi **1047 × 720**, sekitar **23,976 fps**, memiliki track audio. Temuan di bawah berasal dari inspeksi frame dan teks visual.

Antarmuka berlabel **Oyen Render LAB** dan **Demo replay**. Teks proyek adalah “Ferry Irwandi / Leverage 10×”. Terdapat panel **Source**, **Preview 9:16**, dan **Editing agents 05**.

| Waktu | Bukti visual | Kebutuhan yang dapat diturunkan |
| --- | --- | --- |
| 00:00 | Source dengan kotak crop/grid; preview portrait dengan judul dan subtitle | Perbandingan sumber dan hasil; crop yang dapat dipantau |
| 00:00–00:02 | Cut berubah dari “Cutting the hook” ke “Removing 5.46 s”; indikator −5.46 s dan area belang pada timeline | Penentuan hook dan penghapusan bagian tertentu |
| 00:02–00:08 | Label Framing berubah antara headroom dan tracking; kotak crop bergerak/berubah ukuran | Pengaturan posisi dan skala crop; tracking sebagai pengembangan berikutnya |
| 00:04 | Kartu ilustrasi “MODAL AWAL Rp100 juta” | Template angka dan judul sesuai caption |
| 00:06–00:08 | Ilustrasi Rp100 juta menuju Rp1 miliar, lalu “Leverage 10×” | Motion graphic penjelas dengan timing |
| 00:10 | “Harga turun 10%” dan bagian ilustrasi berwarna merah | Penekanan informasi melalui warna dan gerak |
| 00:12–00:14 | “Rugi sebesar MODAL AWAL” dan dua nilai Rp100 juta | Template perbandingan dan simpulan |
| 00:16–00:18 | Preview kembali ke pembicara; subtitle berubah per frasa, sebagian kata ditebalkan | Caption dengan timing, penekanan, dan pengaturan baris |
| Sepanjang rekaman | Track Video, Motion, Captions, Speech; waveform, playhead, play/pause, volume, reset, dan toggle Cursors | Timeline, kontrol playback, dan status edit yang mudah dipahami |

### Lima modul yang ditampilkan

| Modul | Perilaku yang digambarkan oleh label demo |
| --- | --- |
| Cut | Memilih hook, membuang bagian, menyambung take, memangkas akhir |
| Framing | Centering, headroom, tracking wajah, close-up, reframe 9:16 |
| Motion | Judul, ilustrasi angka, penekanan informasi |
| Captions | Sinkronisasi, pemeriksaan angka, timing, line breaks |
| Sound | Peak audio, blending cut, leveling, balancing speech |

Source menampilkan timecode sekitar 07:19–07:42. Total durasi sumber asli tidak diperlihatkan. Aktivitas lima modul terlihat sebagai label dan animasi demo; implementasi sebenarnya tidak dapat ditentukan dari video ini.

## Hal yang belum terverifikasi dari kedua referensi

- Upload, import URL, batas ukuran, atau durasi video yang didukung.
- Algoritme pemilihan beberapa highlight dan validitas skor viral.
- Provider AI, model, biaya API, serta backend yang dipakai.
- Ekspor MP4, antrian render, unduhan, dan publikasi ke media sosial.
- Transkripsi asli, pemrosesan audio yang nyata, dan face tracking nyata.
- Autentikasi, pembayaran, paket langganan, dan penyimpanan proyek.

## Keputusan untuk Klipin

**Scope v0.6:** observasi fitur referensi bukan requirement monetisasi. Aplikasi clipper pribadi tanpa auth, SaaS, billing atau milestone v0.8/v1.0. Penyimpanan proyek lokal relevan.

MVP memprioritaskan pekerjaan yang bisa diperiksa langsung: pilih video lokal, edit rentang klip, impor/edit transkrip, usulkan highlight dengan aturan yang dijelaskan, sesuaikan crop, tampilkan caption dan kartu angka sederhana, lalu ekspor hasil. Jalur backend lokal menambahkan render FFmpeg dan integrasi transkripsi opsional. Status validasi aplikasi dicatat terpisah dari bukti referensi.

Pengembangan berikutnya dapat menambah pemilihan highlight semantik, tracking pembicara, dan rangkaian ilustrasi kontekstual seperti referensi. UI harus membedakan saran berbasis aturan, transkripsi ASR, serta proses yang memerlukan backend agar pengguna memahami kemampuan yang sedang tersedia.
