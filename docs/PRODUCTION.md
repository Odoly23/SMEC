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
   Daphne ── menjalankan Django (HTTP) dan Channels (WebSocket) lewat smec.asgi
        │
        ├──▶ Redis (channel layer; dipakai juga oleh mqtt_ingest dan modbus_poll)
        ▼
   MySQL 8 (database smec)
```

- **Browser** memakai halaman HTML dengan login user.
- **Perangkat IoT** memakai endpoint `/monitoring/api/readings/` dengan header
  `X-Device-Serial` dan `X-Device-Key`. Tidak memakai sesi atau CSRF.
- **Daphne** adalah server aplikasi. Ia melayani HTTP dan WebSocket. `runserver` tidak dipakai di produksi.
- **Nginx** menerima HTTPS dan meneruskan permintaan. Nginx juga melayani file static, karena
  Django tidak melayani static saat `DEBUG` mati.
- **Redis** dipakai untuk grafik langsung (WebSocket). Tanpa Redis, pembacaan dari `mqtt_ingest` dan `modbus_poll` tidak sampai ke browser.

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
.venv/bin/pip install -r requirements.txt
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

## Menjalankan Daphne dan Redis

Coba secara manual dulu:

```bash
cd /srv/smec
.venv/bin/daphne -b 127.0.0.1 -p 8000 smec.asgi:application
```

Daphne melayani HTTP dan WebSocket dalam satu proses. Untuk grafik langsung, Redis harus berjalan dan `REDIS_URL` harus diisi:

```bash
sudo apt install redis-server
sudo systemctl enable --now redis-server
```

Di `.env`: `REDIS_URL=redis://127.0.0.1:6379/0`. Redis tidak boleh terbuka ke internet (biarkan `bind 127.0.0.1` di `/etc/redis/redis.conf`).

Agar berjalan otomatis dan hidup lagi setelah server restart, buat service systemd
`/etc/systemd/system/smec.service`:

```ini
[Unit]
Description=SMEC (Daphne)
After=network.target redis-server.service

[Service]
WorkingDirectory=/srv/smec
EnvironmentFile=/srv/smec/.env
ExecStart=/srv/smec/.venv/bin/daphne -b 127.0.0.1 -p 8000 smec.asgi:application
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

    # WebSocket for live charts. The Upgrade headers are required, and the timeout is longer than the default.
    location /ws/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 1h;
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

## Perangkat MQTT dan Modbus TCP

Setiap perangkat memakai salah satu dari tiga protokol. Pilihannya ada di halaman perangkat.

| Protokol | Siapa yang memulai | Cara autentikasi | Yang perlu dijalankan |
|----------|--------------------|------------------|----------------------|
| HTTP | perangkat mengirim | kunci perangkat (`X-Device-Key`) | tidak ada |
| MQTT | perangkat mengirim ke broker | akun broker per perangkat (ACL) | `manage.py mqtt_ingest` |
| Modbus TCP | SMEC membaca perangkat | tidak ada (jaringan terkunci) | `manage.py modbus_poll` |

Kunci perangkat hanya dipakai untuk HTTP. Untuk MQTT dan Modbus, kunci tidak dipakai.

### MQTT

Perangkat mempublikasikan ke topik `smec/<serial>/readings` dengan isi yang sama seperti
endpoint HTTP: `{"readings": [...]}`. SMEC mendengarkan semua topik itu.

Keamanan ada di broker, bukan di SMEC. Buat satu akun untuk SMEC yang hanya boleh membaca, dan satu akun
per perangkat yang hanya boleh menulis ke topiknya sendiri. Contoh untuk Mosquitto 2.x:

```bash
sudo mosquitto_passwd -c /etc/mosquitto/passwd smec-ingest
sudo mosquitto_passwd /etc/mosquitto/passwd EM-MQ1
```

`/etc/mosquitto/acl`:

```
user smec-ingest
topic read smec/+/readings

user EM-MQ1
topic write smec/EM-MQ1/readings
```

`/etc/mosquitto/conf.d/smec.conf`:

```
listener 8883
allow_anonymous false
password_file /etc/mosquitto/passwd
acl_file /etc/mosquitto/acl
certfile /etc/letsencrypt/live/mqtt.smec.example.org/fullchain.pem
keyfile /etc/letsencrypt/live/mqtt.smec.example.org/privkey.pem
```

Di `.env` SMEC, isi `MQTT_HOST`, `MQTT_PORT=8883`, `MQTT_USERNAME=smec-ingest`,
`MQTT_PASSWORD`, dan `MQTT_CA_CERTS` (file CA dari Let's Encrypt, atau sertifikat yang dipakai broker).

Listener dijalankan sebagai service. Pesan dari perangkat yang tidak dikenal, dikirim ke topik yang salah, atau berisi data
yang tidak valid dicatat di log dan dilewati. Pesan lain tetap diproses.

`/etc/systemd/system/smec-mqtt.service`:

```ini
[Unit]
Description=SMEC MQTT listener
After=network.target mosquitto.service

[Service]
WorkingDirectory=/srv/smec
EnvironmentFile=/srv/smec/.env
ExecStart=/srv/smec/.venv/bin/python manage.py mqtt_ingest
Restart=always
User=www-data

[Install]
WantedBy=multi-user.target
```

### Modbus TCP

SMEC membaca perangkat sendiri setiap beberapa detik. Di halaman perangkat, isi alamat IP (atau nama host),
port (kosong berarti 502), dan ID unit. Di tiap sensor, isi nomor register holding, tipe data, dan skala.
Nilai yang disimpan adalah `register × skala + offset kalibrasi`.

- `uint16` dan `int16` memakai 1 register. `float32` memakai 2 register, urutan big-endian.
- Hanya holding register yang didukung. Lihat buku panduan perangkat untuk alamatnya.
- Perangkat yang tidak bisa dijangkau ditandai offline dan administrator mendapat notifikasi sekali.
  Ketika perangkat kembali, statusnya kembali online otomatis.

Jalankan poller sebagai service, `/etc/systemd/system/smec-modbus.service`:

```ini
[Unit]
Description=SMEC Modbus poller
After=network.target

[Service]
WorkingDirectory=/srv/smec
EnvironmentFile=/srv/smec/.env
ExecStart=/srv/smec/.venv/bin/python manage.py modbus_poll --interval 10
Restart=always
User=www-data

[Install]
WantedBy=multi-user.target
```

Setelah membuat service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now smec-mqtt smec-modbus
```

Modbus TCP tidak punya autentikasi. Jangan biarkan port 502 terbuka ke internet. Letakkan perangkat
di jaringan lokal atau lewat VPN, lalu batasi akses di firewall ke server SMEC.

## Grafik langsung

Halaman sensor menerima pembacaan baru lewat WebSocket di `/ws/monitoring/sensor/<id>/`.
Indikator **Dadus ao vivo** (Live) di kartu grafik menunjukkan koneksi aktif. Jika koneksi putus,
halaman mencoba lagi sendiri (1 detik, lalu naik sampai 30 detik).

- Hanya pengguna yang sudah login dengan role pemantauan (semua role saat ini) yang bisa terhubung.
- Titik baru hanya ditambahkan jika periode grafik berakhir hari ini. Periode lampau tidak berubah.
- Kartu statistik (jumlah, minimum, maksimum, rata-rata) dihitung saat halaman dibuka. Muat ulang halaman untuk memperbaruinya.
- Pembacaan yang dikirim ulang oleh perangkat dilewati di grafik. Pembacaan yang datang terlambat (tidak lebih baru dari titik terakhir) juga dilewati, dan baru terlihat setelah halaman dimuat ulang.

## Konsumsi energi dan retensi

Konsumsi per mesin dihitung dari pembacaan sensornya dan disimpan per jam, lalu dijumlahkan per hari dan per bulan.
Aturannya ada di `monitoring/energy.py`:

- Jika mesin punya sensor **energi** (penghitung kWh kumulatif), konsumsi adalah kenaikan penghitung. Jika penghitung turun, itu dianggap reset.
- Jika tidak ada, dipakai sensor **daya** (kW) dikali waktu antara dua pembacaan. Celah lebih dari 30 menit tidak dihitung.
- Pembacaan berkualitas `bad` diabaikan.

Dua perintah dijalankan terjadwal. Tambahkan ke cron server:

```bash
# tiap jam: hitung ulang 2 hari terakhir (aman dijalankan berulang)
0 * * * * cd /srv/smec && .venv/bin/python manage.py calculate_energy >> /var/log/smec-energy.log 2>&1
# tiap hari jam 02:30: hitung total lalu hapus pembacaan mentah yang lebih tua dari retensi
30 2 * * * cd /srv/smec && .venv/bin/python manage.py purge_readings >> /var/log/smec-energy.log 2>&1
```

Variabel di `.env`:

| Variabel | Default | Keterangan |
|----------|---------|------------|
| `READING_RETENTION_DAYS` | `365` | Berapa hari pembacaan mentah disimpan. Total per jam tetap disimpan. |
| `ENERGY_TARIFF_USD_PER_KWH` | kosong | Tarif listrik (USD per kWh). Kosong berarti biaya tidak dihitung. |

Pembacaan dari perangkat yang belum ditugaskan ke mesin tidak punya total, dan akan ikut terhapus saat purge.
Setelah pembacaan dihapus, totalnya tidak bisa dihitung ulang dari data mentah.

## Analisis AI: anomali dan prediksi

Metode (versi `seasonal-median-4w-v1`, di `ai/analytics.py`), tanpa pustaka tambahan:

- Konsumsi yang diharapkan untuk sebuah jam = median jam yang sama dalam 4 minggu sebelumnya (perbedaan 168 jam).
- Jam dianggap tidak biasa jika skor robust z ≥ 3,5 dan selisihnya ≥ 1 kWh. Skor memakai MAD (median absolute deviation).
- Prediksi memakai data yang sudah ada saja. Jika riwayat kurang dari 3 minggu, tidak ada prediksi untuk jam itu.

Dua perintah dijalankan terjadwal, setelah `calculate_energy`:

```bash
# tiap jam, 5 menit setelah calculate_energy: cari anomali 24 jam terakhir dan kirim notifikasi
5 * * * * cd /srv/smec && .venv/bin/python manage.py detect_anomalies >> /var/log/smec-ai.log 2>&1
# tiap jam: simpan prediksi 24 jam ke depan, dan cetak ketepatan 7 hari terakhir
10 * * * * cd /srv/smec && .venv/bin/python manage.py forecast_consumption --hours 24 --backtest 7 >> /var/log/smec-ai.log 2>&1
```

Halaman: `/ai/` (daftar anomali; admin, manajer, dan teknisi dapat mengubah status) dan `/ai/forecast/` (grafik terukur dan prediksi).

## Notifikasi: email dan Telegram

Notifikasi selalu muncul di aplikasi. Email dan Telegram hanya dikirim jika pengguna mengaktifkannya di
halaman **Notifikasi → Pengaturan** (`/notifications/settings/`). Semuanya nonaktif secara default.

Pesan tidak langsung dikirim saat kejadian terjadi. Pesan masuk antrean dan dikirim oleh perintah
`send_notifications`, yang harus berjalan tiap menit. Gunakan `flock` agar dua proses tidak mengirim pesan yang sama:

```bash
* * * * * cd /srv/smec && flock -n /var/lock/smec-notify.lock .venv/bin/python manage.py send_notifications >> /var/log/smec-notify.log 2>&1
```

Variabel di `.env`:

| Variabel | Keterangan |
|----------|------------|
| `SITE_URL` | Alamat publik, misalnya `https://smec.example.org`. Dipakai untuk tautan di email dan Telegram. |
| `EMAIL_BACKEND` | Default: cetak ke konsol. Produksi: `django.core.mail.backends.smtp.EmailBackend`. |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` | Server SMTP. Kata sandi hanya di `.env`, jangan di repositori. |
| `DEFAULT_FROM_EMAIL` | Alamat pengirim. |
| `TELEGRAM_BOT_TOKEN` | Token bot dari BotFather. Kosong berarti Telegram tidak ditawarkan. **Rahasia**: jangan ditulis di dokumen, log, atau repositori. |
| `NOTIFICATION_MAX_ATTEMPTS` | Berapa kali satu pesan dicoba sebelum ditandai gagal. Default 3. |

Catatan:

- Pesan Telegram melewati server Telegram. Pesan hanya berisi nama mesin, lokasi, dan tautan, tanpa data pribadi atau kata sandi. Jaga agar tetap begitu saat menambah pesan baru.
- Chat ID Telegram diisi pengguna sendiri. Administrator dapat memberi tahu cara mendapatkannya, misalnya dengan mengirim pesan ke bot lalu membaca ID dari pembaruan bot.
- Galat pengiriman dicatat di kolom `last_error` tanpa token. Lihat di admin Django (`Notifikasi`).

## Pemeliharaan, kontrol simulasi, dan kontak organisasi

- **Pemeliharaan** (`/maintenance/`): perintah kerja dengan prioritas, teknisi penanggung jawab, dan
  status `open` → `in_progress` → `done`. Teknisi hanya bisa mengubah status perintah yang diberikan kepadanya.
  Perintah kritis memberi notifikasi ke administrator dan manajer.
- **Kontrol simulasi** (`/control/`): **bukan kontrol fisik**. Hanya ada tiga perintah: `start`, `stop`, dan
  `reset_fault`, yang didefinisikan di `control/rules.py`. Perintah yang disetujui hanya mengubah status mesin di SMEC.
  Tidak ada sinyal yang dikirim ke peralatan. Kontrol fisik memerlukan desain tersendiri yang ditinjau.
  - Administrator mengizinkan perangkat dengan mencentang **control allowed** di formulir perangkat.
  - Pengaju tidak bisa menyetujui permintaannya sendiri. Persetujuan dilakukan oleh administrator atau manajer lain.
  - Hasil dicatat di kolom `result_code`. Teks hasil di notifikasi mengikuti bahasa penyetuju.
- **Kontak organisasi**: nama, alamat kantor, telepon, dan email tampil di footer. Diatur di `ORGANIZATION` (`smec/settings.py`).
  Tautan media sosial diisi lewat `SOCIAL_WEBSITE`, `SOCIAL_FACEBOOK`, `SOCIAL_INSTAGRAM`, `SOCIAL_LINKEDIN`, `SOCIAL_YOUTUBE`
  di `.env`. Kosong berarti tidak ditampilkan.

## Keamanan (Phase 20)

**Siapa boleh mengubah data aset.** Mesin, lokasi, gedung, perangkat, sensor, dan kunci API perangkat hanya bisa diubah oleh
administrator dan manajer (`users/mixins.py`, `MANAGE_ROLES`). Operator dan teknisi tetap bisa melihat daftar dan detail.
Tombol ubah dan hapus tidak ditampilkan kepada mereka, dan jika URL dibuka langsung, server menjawab 403.
Test `main/test_security.py` memeriksa setiap halaman tulis untuk setiap peran.

**Pembatasan percobaan login.** Lima kegagalan dalam 15 menit untuk pasangan (nama pengguna, alamat IP) mengunci pasangan itu
selama 15 menit (`users/throttle.py`). Penghitung disimpan di cache Django:

- Tanpa `REDIS_URL`, cache berada di memori tiap proses. Pembatasan tetap berjalan, tetapi setiap worker menghitung sendiri.
- Di produksi isi `REDIS_URL`. Cache lalu memakai Redis yang sama dengan Channels, dan penghitungnya dibagi antar worker.
- Server di belakang Nginx hanya melihat alamat proxy. Akibatnya percobaan dari semua klien dengan nama yang sama
  berbagi satu hitungan. Ini disengaja: penyerang tidak bisa mengunci orang lain dengan nama yang berbeda.

**Hasil `check --deploy`.** Dengan `DJANGO_DEBUG=False`, `DJANGO_SECURE_SSL_REDIRECT=True`, `DJANGO_SECURE_COOKIES=True`,
dan `DJANGO_HSTS_SECONDS=3600`, tersisa dua peringatan yang sengaja tidak diubah:

- `SECURE_HSTS_INCLUDE_SUBDOMAINS`: aktifkan hanya jika semua subdomain `smec` memakai HTTPS.
- `SECURE_HSTS_PRELOAD`: aktifkan hanya jika domain siap didaftarkan ke daftar preload browser. Ini sulit dibatalkan.

Mulai dengan `DJANGO_HSTS_SECONDS=3600`, lalu naikkan secara bertahap ke nilai yang lebih besar setelah yakin.

**Halaman tanpa login.** Hanya beranda, halaman masuk, pergantian bahasa, dan katalog terjemahan JavaScript yang bisa dibuka
tanpa masuk. Test `AnonymousAccessTests` memeriksa semua URL lain dan gagal bila ada yang terbuka.

**Performa halaman daftar.** `main/test_performance.py` memastikan jumlah query halaman daftar tidak naik saat jumlah baris
bertambah dari 3 ke 30.

## Laporan PDF dan Excel

Laporan dibuat dari halaman **Laporan** (`/reports/`). Ada tiga jenis: konsumsi energi per mesin, jam energi
tidak biasa, dan perintah kerja pemeliharaan. Bahasa laporan bisa dipilih: Tetun, Bahasa Indonesia, English, atau Português.

- File disimpan di `REPORTS_ROOT` (default `private_reports/`), **bukan** di folder media. Folder media dilayani
  tanpa login di produksi, sedangkan laporan hanya bisa diunduh oleh orang yang membuatnya, atau oleh administrator dan manajer.
  Jangan arahkan Nginx ke `private_reports/`.
- Laporan dibuat langsung saat diminta. Periode maksimum 366 hari.
- File dihapus setelah `REPORT_RETENTION_DAYS` hari (default 30). Catatan permintaan tetap ada, tanpa file.

Jalankan sekali sehari, misalnya jam 03:00:

```bash
0 3 * * * cd /srv/smec && .venv/bin/python manage.py purge_report_files >> /var/log/smec-reports.log 2>&1
```

Font untuk PDF ada di `reports/fonts/` (DejaVu Sans, lisensi di `LICENSE-DejaVu.txt`). Tidak perlu dipasang di server.

## Hal yang perlu diperhatikan

- **Cadangan database.** Gunakan `mysqldump` terjadwal dan simpan di tempat lain. Tabel pembacaan akan
  tumbuh cepat. Pembacaan mentah dihapus setelah `READING_RETENTION_DAYS` hari (lihat bagian
  "Konsumsi energi dan retensi").
- **Log.** Gunakan `journalctl -u smec` untuk log Daphne, dan `/var/log/nginx/` untuk log Nginx.
- **Pembaruan kode.** `git pull`, lalu `pip install -r requirements.txt`, `migrate`,
  `collectstatic`, dan `systemctl restart smec`.
- **Lisensi Highcharts.** Grafik memakai Highcharts 13.1.1, yang gratis untuk penggunaan non-komersial.
  Untuk penggunaan komersial, periksa lisensinya di https://www.highcharts.com/license.
- **Kunci perangkat** tidak disimpan dalam bentuk asli. Jika lupa, buat kunci baru; kunci lama langsung tidak berlaku.
