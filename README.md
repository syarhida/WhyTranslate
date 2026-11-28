# WhyTranslate

Terjemahan cepat dan pribadi, langsung dari browser.

WhyTranslate adalah halaman web sederhana yang menerjemahkan teks lewat API
DeepL, tanpa harus membuka situs penerjemah lain. Jalankan sendiri di
laptop, server rumah, atau jaringan kantor.

## Kenapa WhyTranslate?

- **Pribadi.** API Key milik Anda, request dikirim langsung ke API DeepL
  tanpa layanan perantara.
- **Ringan.** Halaman satu laman, tanpa framework berat, berjalan di
  belakang Docker.

## Persyaratan

- Docker
- API Key DeepL

## Cara Menjalankan

1. Siapkan API Key:

   ```bash
   cp .env.example .env
   ```

   Lalu edit `.env` dan isi `DEEPL_API_KEY` dengan API Key milik Anda.

2. Build dan jalankan:

   ```bash
   docker build -t whytranslate:0.1.0 .
   docker run -d --name whytranslate --restart unless-stopped \
     -p 5000:5000 \
     --env-file .env \
     whytranslate:0.1.0
   ```

3. Buka http://localhost:5000

Supaya bisa diakses dari perangkat lain di jaringan, ganti `-p` menjadi
`0.0.0.0:5000:5000`.

## API

| Method | Path | Fungsi |
|---|---|---|
| GET | /health | Mengecek service hidup |
| GET | /usage | Menampilkan sisa kuota karakter akun DeepL |
| POST | /translate | Menerjemahkan teks |

Contoh `POST /translate`:

```bash
curl -s http://localhost:5000/translate \
  -H "Content-Type: application/json" \
  -d '{"text":"Halo, selamat pagi! Bagaimana kabar Anda hari ini?","target_lang":"EN"}'
```

## Disclaimer

WhyTranslate adalah project pribadi dan tidak berafiliasi, disponsori, atau
disahkan oleh DeepL SE. Project ini hanyalah antarmuka yang memanfaatkan API
publik DeepL lewat API Key milik Anda. Anda bertanggung jawab atas pemakaian
API Key dan wajib mematuhi syarat layanan DeepL.
