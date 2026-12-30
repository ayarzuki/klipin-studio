# External speech-to-text — v0.7.1

**Keputusan 30 Desember 2026 (Aulya):** Deepgram + ElevenLabs untuk transkripsi batch podcast/video; Whisper lokal dan import SRT dipertahankan. LLM OpenCode Go/DeepSeek + Vercel Token Pass melalui Hermes diimplementasikan pada v0.7.2; lihat [HERMES-DIRECTOR.md](HERMES-DIRECTOR.md). Bagian ini khusus STT dan tetap berlaku.

## Konfigurasi (server, bukan browser)

Instal dependency inti (`pip install -r requirements.txt`), FFmpeg/FFprobe. Whisper/embedding/vision adalah dependency opsional; STT cloud tidak perlu mengunduh bobot ASR. `requirements-vision-light.txt` dapat dipakai untuk tracking ringan; pilih Editorial untuk ranking tanpa embedding.

Linux/macOS (isi API key melalui secret manager atau prompt shell, hindari command history):
```bash
read -rsp "Deepgram API key: " DEEPGRAM_API_KEY; echo
export DEEPGRAM_API_KEY
read -rsp "ElevenLabs API key: " ELEVENLABS_API_KEY; echo
export ELEVENLABS_API_KEY
export KLIPIN_STT_PRIMARY=deepgram
bash run.sh
```

Windows PowerShell (contoh prompt masked, jalankan server dari terminal sama):
```powershell
$env:DEEPGRAM_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Deepgram API key" -AsSecureString)).Password
$env:ELEVENLABS_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "ElevenLabs API key" -AsSecureString)).Password
$env:KLIPIN_STT_PRIMARY = "deepgram"
.\run-windows.bat
```

Kunci hanya di environment proses. `.env.example` adalah template dokumentasi (bukan dimuat otomatis oleh launcher). Jangan kirim key melalui chat atau URL, frontend, job JSON, Git. Boot tanpa key tetap bisa menggunakan SRT/Whisper. Rekomendasi UI: `KLIPIN_STT_PRIMARY=local|deepgram|elevenlabs`; bila tidak disetel, Deepgram jika key tersedia, lalu ElevenLabs, kemudian local. Rekomendasi saja, bukan autentikasi maupun hasil uji koneksi. API legacy default `provider=local` walaupun key tersedia. UI menjelaskan indikasi bahwa audio dikirim sebelum memulai job.

## Provider contract

| Provider | API resmi | Model | Payload |
| --- | --- | --- | --- |
| Deepgram | POST https://api.deepgram.com/v1/listen | nova-3 | FLAC body, Authorization Token; language=id/en atau multi untuk auto; punctuate, smart_format, diarize_model=latest |
| ElevenLabs | POST https://api.elevenlabs.io/v1/speech-to-text | scribe_v3 | multipart file audio.flac, xi-api-key; language_code opsional untuk auto; diarize=true, timestamps_granularity=word, tag_audio_events=false |
| Whisper lokal | faster-whisper CPU | tiny/base/small | PCM lokal (legacy) |

Dokumentasi provider yang diperiksa 30 Desember 2026:
- [Deepgram pre-recorded audio](https://developers.deepgram.com/reference/speech-to-text/listen-pre-recorded)
- [Deepgram diarization](https://developers.deepgram.com/docs/diarization/)
- [Deepgram multilingual](https://developers.deepgram.com/docs/nova-3-language-prompting)
- [ElevenLabs speech-to-text endpoint](https://elevenlabs.io/docs/api-reference/speech-to-text/convert)
- [ElevenLabs transcription models](https://elevenlabs.io/docs/overview/capabilities/speech-to-text)

Endpoint tetap, HTTPS, tidak menerima URL/base_url atau API key dari browser, tidak follow redirect. HTTPX menggunakan environment proxy jika dikonfigurasi (SOCKS extra terpasang dari requirements). Respons dibatasi 32 MiB, 100.000 entri kata, 5.000 cue. Jangan log raw payload/error body/headers.

## Model data

Semua timestamp dalam detik waktu SUMBER. FFmpeg mengekstrak **audio saja** ke FLAC mono 16 kHz pada folder job; gunakan resampling timestamp-aware untuk initial offset, batasi durasi sesuai probe. File sementara dihapus saat selesai/gagal/batal; jika hard kill bisa tertinggal sampai job di-resume. Tidak mengunggah frame/video penuh. Provider memproses audio berdasarkan terms dan kebijakan retention masing-masing; tidak mengklaim zero data retention/opt-out. Hanya gunakan sumber berizin.

Normalisasi label `speaker_N` anonim, cue dibatasi dan dipisah ketika speaker berubah/jeda/kalimat; kata memiliki `word,start,end,speaker?`. Tidak mengarang waktu; invalid word dilewati dengan warning, payload rusak atau teks tanpa timing valid gagal. Empty transcript dianggap sukses kosong (tanpa fallback otomatis); manual UI mempertahankan subtitle lama. Label audio tidak berarti identitas atau lokasi wajah. Tracker AV existing memakai speech cue, belum melakukan pemetaan diarization-ke-wajah.

### Request

```json
{
  "provider": "deepgram",
  "providerFallback": true,
  "language": "id",
  "model": "base"
}
```

POST /api/transcribe/{media_id}; model Tiny/Base/Small hanya berlaku pada local.
POST /api/auto/{media_id} memakai field yang sama + `transcriptMode=auto|fresh|provided|audio`. `auto` memakai subtitle lama jika ada; `fresh` secara eksplisit abaikan subtitle lama dan butuh track audio; `provided` dan `audio` tidak memanggil STT. UI menunjukkan key configured, disable model Whisper saat cloud dan disable provider jika subtitle lama/bypass.

GET /api/health mempertahankan `asr_available` (paket Whisper); menambah `stt_available`, `stt_providers` (boolean configured, model, cloud) dan `stt_default_provider`. Tidak melakukan panggilan health API berbayar, tidak membocorkan key.

Result transcribe cloud: `segments, speaker_segments, language, engine, provider, model, timing, requested_provider, attempts, source_duration_seconds, audio_bytes, warnings, note`. `attempts` hanya provider/status/elapsed_seconds (bukan biaya real). Auto result: `transcript_method` provider aktual, `captions` termasuk speaker, `stt` metadata, warnings. Checkpoint asr menyimpan hasil normalisasi sebelum ranking/framing/render. Request journal berisi pilihan provider/fallback (bukan secret). Model data lama tetap kompatibel, draft schema7.

## Fallback, biaya dan kegagalan

- Default fallback cloud **OFF**. Pilih salah satu provider; aktifkan providerFallback hanya bila keduanya memiliki key. Provider alternatif adalah provider cloud lainnya; tidak pernah pindah ke cloud dari Whisper. Tidak ada same-provider retry tersembunyi.
- Fallback satu kali hanya HTTP 402/429/500/502/503/504 atau kegagalan connect; bisa memicu biaya kedua. HTTP 401/403, 400, 413, malformed response, timeout/putus setelah submit, dan transkrip kosong tidak otomatis fallback. Read timeout socket 900 detik; connect 15, write 120. Batas bukan SLA atau hard total wall clock.
- Fallback tanpa transkrip (signal/time) adalah **opsi terpisah** dari fallback cloud; legacy API default allowFallback=true, UI baru default off. Strict mode error jika ucapan tidak tersedia.
- Cancel HTTP request kooperatif; bisa menunggu respons/timeout, tidak membatalkan inference/tagihan yang sudah terjadi di provider. Resume setelah checkpoint sukses tidak mengulang STT; jika crash sebelum commit walaupun provider telah menerima request, retry manual bisa menagih ulang. Cek dashboard provider sebelum retry timeout/unknown.
- Tidak ada tarif/kredit fiktif; cek biaya aktual akun provider. Tidak ada billing aplikasi. Provider key yang tersedia belum membuktikan koneksi berfungsi.
- Jalur lama, single-worker queue, Host/Origin guard dan loopback dipertahankan. Jangan expose ke internet tanpa proteksi jaringan pribadi.

## QA dan langkah berikutnya

Mock HTTP contract + FFmpeg nyata: tests/stt_test.py. Uji live dengan audio pendek berizin dan key sendiri **secara sadar menggunakan kuota**:
```bash
python -m scripts.qa_auto path/to/owned-video.mp4 --provider deepgram --language id --ranking editorial --framing light --target 15 --count 1 --delivery
python -m scripts.qa_auto path/to/owned-video.mp4 --provider elevenlabs --language id --ranking editorial --framing light --target 15 --count 1 --delivery
```
Tambahkan --provider-fallback hanya jika setuju panggilan kedua. Instal requirements-dev dan vision light sesuai kebutuhan. QA run ini belum dilakukan dengan key asli; belum ada benchmark WER/diarization.


## v0.7.4
Control Center stores default selection and daily combined audio-admission cap. Each attempted provider including fallback counts independently; committed ASR checkpoints do not incur another admission. No keys stored. Rate estimates optional, not provider bill. See AI-CONTROL-CENTER.md.
