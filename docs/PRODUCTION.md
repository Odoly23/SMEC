# Menjalankan SMEC di produksi

Panduan ini menjelaskan bagaimana SMEC berjalan di server sungguhan. Contoh alamat, path, dan
nilai rahasia harus diganti dengan milik Anda.

## Gambaran alur

```
Browser / perangkat IoT
        │  HTTPS
        ▼
   Nginx  ── melayani file static (STATIC_ROOT) dan media (MEDIA_ROOT)
        │  proxy ke 127.0.0.1:8000
        ▼
   Gunicorn ── menjalankan Django (smec.wsgi)
        │
        ▼
   MySQL 8 (database smec)
```

- **Browser** memakai halaman HTML dengan login user.
- **Perangkat IoT** memakai endpoint `/monitoring/api/readings/` dengan header
  `X-Device-Serial` dan `X-Device-Key`. Tidak memakai sesi atau CSRF.
- **Gunicorn** adalah server aplikasi. Django tidak boleh dijalankan dengan `runserver` di produksi.
- **Nginx** menerima HTTPS dan meneruskan permintaan. Nginx juga melayani file static, karena
  Django tidak melayani static saat `DEBUG` mati.
- **Channels/WebSocket** (Phase 14) akan memakai server ASGI sendiri; belum dibahas di sini.

## Variabel lingkungan

Simpan di file `.env` di folder proyek (jangan di-commit). Nilai diambil oleh `smec/settings.py`.

| Variabel | Contoh produksi | Keterangan |
|----------|-----------------|------------|
| `DJANGO_SECRET_KEY` | string acak 50+ karakter | Wajib. Aplikasi menolak jalan tanpa ini saat `DEBUG` mati. |
| `DJANGO_DEBUG` | `False` | Harus `False` di produksi. |
| `DJANGO_ALLOWED_HOSTS` | `smec.example.org` | Nama domain yang boleh dilayani, dipisah koma. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://smec.example.org` | Origin HTTPS untuk form. |
| `DJANGO_SECURE_COOKIES` | `True` | Cookie hanya lewat HTTPS. |
| `DJANGO_SECURE_SSL_REDIRECT` | `True` | HTTP dialihkan ke HTTPS. |
| `DJANGO_HSTS_SECONDS` | `31536000` | Aktifkan setelah HTTPS sudah stabil. Nilai ini sulit dibatalkan. |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | `smec`, `smec`, ..., `127.0.0.1`, `3306` | Koneksi MySQL. |

Buat kunci rahasia dengan perintah berikut:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
```

## Langkah pertama kali di server

```bash
sudo apt install python3-venv python3-dev default-libmysqlclient-dev build-essential pkg-config nginx
```

```bash
git clone https://github.com/Odoly23/SMEC.git /srv/smec
cd /srv/smec
git checkout claude/elegant-lamport-k04v1m
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt gunicorn
cp .env.example .env   # lalu isi nilai produksi
```

```bash
cd /srv/smec
.venv/bin/python manage.py migrate
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py check --deploy
```

`collectstatic` menyalin semua file static ke folder `staticfiles/`. Nginx membaca folder itu.

## Menjalankan Gunicorn

Coba secara manual dulu:

```bash
cd /srv/smec
.venv/bin/gunicorn smec.wsgi:application --bind 127.0.0.1:8000 --workers 3 --timeout 60
```

Agar berjalan otomatis dan hidup lagi setelah server restart, buat service systemd
`/etc/systemd/system/smec.service`:

```ini
[Unit]
Description=SMEC (Gunicorn)
After=network.target

[Service]
WorkingDirectory=/srv/smec
EnvironmentFile=/srv/smec/.env
ExecStart=/srv/smec/.venv/bin/gunicorn smec.wsgi:application --bind 127.0.0.1:8000 --workers 3 --timeout 60
Restart=always
User=www-data

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now smec
```

## Konfigurasi Nginx

Simpan di `/etc/nginx/sites-available/smec` lalu aktifkan dengan symlink ke `sites-enabled`.

```nginx
server {
    listen 80;
    server_name smec.example.org;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name smec.example.org;

    ssl_certificate     /etc/letsencrypt/live/smec.example.org/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/smec.example.org/privkey.pem;

    client_max_body_size 2m;   # satu batch pembacaan perangkat (maks 500 item) jauh di bawah ini

    location /static/ {
        alias /srv/smec/staticfiles/;
        expires 7d;
    }

    location /media/ {
        alias /srv/smec/media/;
    }

    # Batasi laju kiriman perangkat agar satu perangkat yang salah tidak membebani server.
    location /monitoring/api/readings/ {
        limit_req zone=devices burst=20 nodelay;   # zone "devices" didefinisikan di nginx.conf (http {})
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Sertifikat HTTPS bisa dibuat dengan Let's Encrypt:

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d smec.example.org
```

Setelah HTTPS berjalan dan diuji, isi `DJANGO_HSTS_SECONDS` di `.env`, lalu
`sudo systemctl restart smec`.

## Cara perangkat mengirim pembacaan

1. Di halaman **Perangkat IoT**, buka perangkat, lalu klik **Kria kódigu foun**. Salin kunci yang
   muncul. Kunci hanya ditampilkan sekali.
2. Perangkat mengirim pembacaan dalam satu permintaan (1 sampai 500 item):

```bash
curl -X POST https://smec.example.org/monitoring/api/readings/ \
  -H "Content-Type: application/json" \
  -H "X-Device-Serial: EM-0001" \
  -H "X-Device-Key: KUNCI_DARI_HALAMAN_PERANGKAT" \
  -d '{"readings": [
        {"sensor_type": "voltage", "measured_at": "2026-12-23T10:00:00Z", "value": 220.5},
        {"sensor_type": "power", "measured_at": "2026-12-23T10:00:00Z", "value": 12.3, "quality": "good"}
      ]}'
```

Respons berisi `received`, `accepted`, dan `rejected` (daftar item yang gagal beserta alasannya).
Item yang sama dikirim ulang (sensor dan waktu sama) akan diabaikan, jadi perangkat aman mengulang kiriman.

Kode status:

| Kode | Arti |
|------|------|
| 200 | Diterima. Periksa `rejected` untuk item yang gagal. |
| 400 | Format salah, atau jumlah item di luar 1 sampai 500. |
| 401 | Serial atau kunci salah. |
| 403 | Perangkat dinonaktifkan. |
| 429 | Terlalu banyak permintaan (dibatasi Nginx). |

## Memeriksa perangkat yang berhenti mengirim

Perangkat yang tidak mengirim data selama 15 menit ditandai offline, dan administrator serta manajer
mendapat notifikasi. Jalankan perintah ini setiap 5 menit lewat cron:

```bash
*/5 * * * * cd /srv/smec && .venv/bin/python manage.py check_device_status --minutes 15 >> /var/log/smec-status.log 2>&1
```

Pengaturan di `.env` dibaca otomatis, jadi cron tidak perlu variabel tambahan.

## Menguji tanpa perangkat asli

Simulator membuat data palsu dan mengirimnya lewat API yang sama dengan perangkat sungguhan.
Daftarkan perangkat di SMEC, tambahkan sensornya, lalu salin kunci dari halaman perangkat:

```bash
# isi satu jam terakhir dengan profil normal
.venv/bin/python manage.py simulate_device EM-0001 --url https://smec.example.org --key KUNCI --hours 1

# kirim terus setiap menit, dengan profil fault (tegangan turun pukul 10:00 waktu Dili)
.venv/bin/python manage.py simulate_device EM-0001 --url https://smec.example.org --key KUNCI --live --profile fault
```

Jangan jalankan simulator dengan perangkat asli yang sama di produksi, karena data keduanya akan bercampur.

## Hal yang perlu diperhatikan

- **Cadangan database.** Gunakan `mysqldump` terjadwal dan simpan di tempat lain. Tabel pembacaan akan
  tumbuh cepat. Kebijakan penyimpanan (misalnya menghapus data mentah lama dan menyimpan agregasi)
  akan dibuat di Phase 15.
- **Log.** Gunakan `journalctl -u smec` untuk log Gunicorn, dan `/var/log/nginx/` untuk log Nginx.
- **Pembaruan kode.** `git pull`, lalu `pip install -r requirements.txt`, `migrate`,
  `collectstatic`, dan `systemctl restart smec`.
- **Lisensi Highcharts.** Grafik memakai Highcharts 13.1.1, yang gratis untuk penggunaan non-komersial.
  Untuk penggunaan komersial, periksa lisensinya di https://www.highcharts.com/license.
- **Kunci perangkat** tidak disimpan dalam bentuk asli. Jika lupa, buat kunci baru; kunci lama langsung tidak berlaku.
