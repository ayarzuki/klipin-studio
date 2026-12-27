# Repo GitHub — Klipin Studio v0.7.0

Repo lokal sudah diinisialisasi dengan branch main, satu commit baseline v0.7.0, dan tag v0.7.0. Paket GitHub-ready berisi direktori .git agar histori tidak hilang. Ekstrak folder klipin-studio, jangan menyalin hanya file yang terlihat. Tidak ada remote atau credential yang disetel. Identitas commit baseline adalah Klipin Studio (klipin-studio@example.invalid), bukan identitas pribadi Aulya; konfigurasi identitas GitHub sendiri untuk commit selanjutnya.

## Lokasi Windows

Folder yang disarankan: C:\Users\Lenovo\Documents\klipin-studio

Di PowerShell:

    Set-Location -LiteralPath "C:\Users\Lenovo\Documents\klipin-studio"
    git status
    git log --oneline -1

Pasang Git for Windows bila git belum tersedia. Jangan jalankan git init lagi karena repo sudah siap.

## Push pertama

Buat repository GitHub baru bernama klipin-studio. Pilih Private karena ini alat clipper pribadi. Buat repository kosong (jangan tambah README, gitignore atau license otomatis). Salin HTTPS URL repository sendiri, ganti USERNAME dengan username GitHub yang sebenarnya:

    git remote add origin https://github.com/USERNAME/klipin-studio.git
    git push -u origin main
    git push origin v0.7.0

Gunakan mekanisme login GitHub yang disediakan Git/Git Credential Manager di laptop. Jangan memasukkan token atau password ke source, remote URL, atau chat. Jika origin sudah ada, cek git remote -v dan gunakan git remote set-url origin URL yang benar bila memang perlu. Jangan force-push repo yang sudah ada isinya.

## Pengembangan berikutnya

    git config user.name "Nama GitHub kamu"
    git config user.email "Email GitHub kamu"
    git status
    git add .
    git diff --cached --stat
    git commit -m "Deskripsi perubahan"
    git push

Periksa perubahan sebelum commit. Jangan commit footage pribadi, hasil clipping, transkrip, model AI, .env, virtual environment, jurnal/storage lokal, secrets, atau file cache. .gitignore sudah melindungi format/folder umum, tetapi tetap periksa git status. Demo MP4/SRT orisinal di dist memang bagian source. Tidak ada deployment publik, v0.8–v1.0, billing, atau autentikasi aplikasi. Lihat AGENTS.md, CHANGELOG dan HANDOFF; update docs setiap perubahan.

Catatan: file code baseline berasal dari ZIP Klipin Studio v0.7.0; persiapan repo hanya menambahkan konfigurasi Git dan panduan, tidak mengubah engine aplikasi. Status QA engine tetap sesuai docs/QA-REPORT.md; paket repo bukan pengujian ulang neural/Windows.
