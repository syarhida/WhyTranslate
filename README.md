# WhyTranslate

WhyTranslate menerjemahkan teks lewat API DeepL, dari browser. Anda menjalankan servernya sendiri, dengan API key Anda sendiri. Request dikirim langsung ke DeepL, tanpa layanan perantara.

Versi: 0.2.0

## Cara kerja

Browser mengirim teks ke server ini. Server meneruskannya ke API DeepL
dan mengembalikan hasil terjemahannya. API key tersimpan di file `.env`
di server, bukan di browser. Halaman ini satu laman, tanpa framework
berat di frontend. Mendukung 29 bahasa, plus deteksi otomatis untuk
bahasa sumber.

## Persyaratan

- Docker, atau Python 3.12+
- API key DeepL. Buat key di akun DeepL Anda.
    - Key yang berakhiran `:fx` memakai `api-free.deepl.com`.
    - Key lain memakai `api.deepl.com`.
- Kuota mengikuti plan DeepL Anda. WhyTranslate membatasi tiap request ke
  750 karakter supaya kuota tidak cepat habis.

## Batasan

- 750 karakter per terjemahan, di UI dan di API.
- 30 request per menit per IP untuk `POST /translate`.

## Menjalankan

### Docker Compose

1. Siapkan API key:

```bash
   cp .env.example .env
```

   Edit `.env` dan isi `DEEPL_API_KEY` dengan API key Anda.

2. Jalankan:

```bash
   docker compose up -d --build
```

3. Buka http://localhost:5000

   Berhenti: `docker compose down`

### Docker manual

```bash
cp .env.example .env
# edit .env, isi DEEPL_API_KEY
docker build -t whytranslate:0.2.0 .
docker run -d --name whytranslate --restart unless-stopped \
  -p 127.0.0.1:5000:5000 \
  --env-file .env \
  whytranslate:0.2.0
```

### Tanpa Docker

```bash
cp .env.example .env
# edit .env, isi DEEPL_API_KEY
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 5000
```

Lalu buka http://localhost:5000

Untuk diakses dari perangkat lain di jaringan, bind ke `0.0.0.0`
(contoh: `--host 0.0.0.0`, atau di Compose ubah port jadi `"5000:5000"`).
Siapa pun di jaringan bisa memakai kuota DeepL Anda. Rate limit
per IP di atas tetap berlaku.

## API

| Method | Path | Fungsi |
| --- | --- | --- |
| GET | /health | Mengecek service hidup, termasuk `deepl_configured` (true/false). |
| GET | /usage | Menampilkan sisa kuota karakter akun DeepL |
| POST | /translate | Menerjemahkan teks |

Contoh `POST /translate`:

```bash
curl -s http://localhost:5000/translate \
  -H "Content-Type: application/json" \
  -d '{"text":"Halo, selamat pagi! Bagaimana kabar Anda hari ini?","target_lang":"EN"}'
```

Kalau request gagal, server mengembalikan kode berikut:

| Kondisi | Respons |
| --- | --- |
| `DEEPL_API_KEY` belum diset | 503, "DEEPL\_API\_KEY belum diset" |
| API key tidak valid | 502, "API key DeepL tidak valid" |
| Kuota DeepL habis | 502, "Kuota DeepL habis" |
| Bahasa tidak didukung | 400/422, pesan bahasa tidak didukung |
| Teks kosong / lebih dari 750 karakter | 422 |
| Lebih dari 30 request/menit/IP | 429 |
| DeepL tidak bisa dihubungi | 502, "Tidak bisa terhubung ke DeepL" |

Dokumentasi API interaktif (`/docs`, `/redoc`, `/openapi.json`) mati
secara default. Nyalakan hanya untuk dev lokal dengan `ENABLE_DOCS=1`,
misalnya `ENABLE_DOCS=1 uvicorn app:app`.

## Test

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

## Disclaimer

WhyTranslate tidak berafiliasi dengan DeepL SE, tidak disponsori atau
disahkan oleh DeepL SE. WhyTranslate memakai API publik DeepL dengan
API key Anda. Anda bertanggung jawab penuh atas pemakaian key itu dan wajib
mematuhi syarat layanan DeepL.