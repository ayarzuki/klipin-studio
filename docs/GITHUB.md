# Repository resmi Klipin Studio

Private repository: https://github.com/ayarzuki/klipin-studio
Branch: main. Baseline v0.7.0 remote 621d2d74266a00ee9eebac4502f2068ba700c0d1, isi identik dengan baseline ZIP. Versi fitur historis didokumentasikan di CHANGELOG, bukan histori commit terpisah v0.1–v0.6. Patch v0.7.1 remote c4a3f6c516d9c8516d395411c9961d5f2176bb46; v0.7.2 mengikuti head tersebut.

## Clone ke Lenovo Windows

```powershell
Set-Location -LiteralPath "C:\Users\Lenovo\Documents"
git clone https://github.com/ayarzuki/klipin-studio.git
Set-Location klipin-studio
git status
git log --oneline -5
```

Jika folder sudah ada, backup perubahan lokal; clone ke nama folder lain jika perlu. GitHub Credential Manager menangani login repo private. Jangan salin token/password ke Git URL atau code. Repo lama dari paket GitHub-ready memiliki commit root lokal berbeda; jangan force push atau reset tanpa backup. Clone main yang terverifikasi.

## Development
```powershell
git status
git pull --ff-only
# edit, tests, docs
git add <files>
git diff --cached --stat
git commit -m "Deskripsi patch"
git push origin main
```

Jangan commit secrets (.env, keys, config pribadi), footage/audio/transkrip, model weights, runtime journal, project data atau output besar. Demo original MP4/SRT dan portable preview rilis adalah source yang sengaja disertakan. Uji provider mock tanpa key; gunakan API keys env di server bila live. Lihat AI-PROVIDERS.md, HERMES-DIRECTOR.md dan AGENTS.md. Private repo bukan pengganti akses jaringan privat; jangan expose worker ke internet.

Baseline v0.7.2 verified remote main 5710798bbce4cbde59e802786c2a5d456282e656 (tree 353a2116795e63d5c81b45543e8acaa399d54ef9). v0.7.3 dan v0.7.4 dikembangkan satu rangkaian patch, dengan changelog terpisah; gunakan main terbaru.
