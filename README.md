# WhyTranslate

Terjemahan cepat dan pribadi, langsung dari browser.

WhyTranslate adalah halaman web sederhana yang menerjemahkan teks lewat API
DeepL, tanpa harus membuka situs penerjemah lain. Jalankan sendiri di
laptop, server rumah, atau jaringan kantor.

Versi saat ini: **0.2.0** (sama dengan `version` di `app.py`).

## Kenapa WhyTranslate?

- **Pribadi.** API Key milik Anda, request dikirim langsung ke API DeepL
  tanpa layanan perantara.
- **Ringan.** Halaman satu laman, tanpa framework berat, berjalan di
  belakang Docker.

## Persyaratan

- Docker (untuk cara Docker) atau Python 3.12+ (untuk cara lokal)
- API Key DeepL. Daftar di DeepL dan buat API key:
  - Key **Free** berakhiran `:fx` dan otomatis memakai `api-free.deepl.com`.
  - Key **Pro** (tanpa `:fx`) memakai `api.deepl.com`.
  - Free punya kuota karakter bulanan terbatas, jadi ada batas di app ini.

## Batasan yang perlu diketahui

- Maksimal **750 karakter** per terjemahan (sama di UI dan API).
- Rate limit **30 request per menit per IP** untuk `POST /translate`.
- Bahasa: 29 bahasa di dropdown UI, termasuk deteksi otomatis untuk sumber.
  Tombol tukar bahasa mati saat sumber masih "Deteksi otomatis", karena
  target tidak punya pilihan otomatis.

## Cara Menjalankan

### Opsi A: Docker Compose (paling gampang)

1. Siapkan API Key:

   ```bash
   cp .env.example .env
   ```

   Lalu edit `.env` dan isi `DEEPL_API_KEY` dengan API Key milik Anda.

2. Jalankan:

   ```bash
   docker compose up -d --build
   ```

3. Buka http://localhost:5000

   Berhenti: `docker compose down`

### Opsi B: Docker manual

```bash
cp .env.example .env
# edit .env, isi DEEPL_API_KEY
docker build -t whytranslate:0.2.0 .
docker run -d --name whytranslate --restart unless-stopped \
  -p 127.0.0.1:5000:5000 \
  --env-file .env \
  whytranslate:0.2.0
```

### Opsi C: Lokal tanpa Docker

```bash
cp .env.example .env
# edit .env, isi DEEPL_API_KEY
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 5000
```

Lalu buka http://localhost:5000

Supaya bisa diakses dari perangkat lain di jaringan, bind ke `0.0.0.0`
(contoh: `--host 0.0.0.0`, atau di Compose ubah port jadi `"5000:5000"`).
Ingat: siapa pun di jaringan itu bisa memakai kuota DeepL Anda, rate
limit per IP di atas tetap berlaku.

## API

| Method | Path | Fungsi |
|---|---|---|
| GET | /health | Mengecek service hidup. Mengembalikan juga `deepl_configured` (true/false). |
| GET | /usage | Menampilkan sisa kuota karakter akun DeepL |
| POST | /translate | Menerjemahkan teks |

Contoh `POST /translate`:

```bash
curl -s http://localhost:5000/translate \
  -H "Content-Type: application/json" \
  -d '{"text":"Halo, selamat pagi! Bagaimana kabar Anda hari ini?","target_lang":"EN"}'
```

Error yang dibedakan (bukan lagi semua 502):

| Kondisi | Respons |
|---|---|
| `DEEPL_API_KEY` belum diset | 503, "DEEPL_API_KEY belum diset" |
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

WhyTranslate adalah project pribadi dan tidak berafiliasi, disponsori, atau
disahkan oleh DeepL SE. Project ini hanyalah antarmuka yang memanfaatkan API
publik DeepL lewat API Key milik Anda. Anda bertanggung jawab atas pemakaian
API Key dan wajib mematuhi syarat layanan DeepL.
