# DEVELOPMENT_PROGRESS — SMEC

Dokumen ini mencatat kemajuan per fase. Status hanya diubah menjadi **selesai**
setelah kode, verifikasi, dan commit berhasil. Setiap entri menyebut commit yang
memverifikasinya.

Legenda status: `selesai` · `berjalan` · `diblokir` · `belum dimulai`

## Ringkasan fase

| Fase | Judul | Status | Catatan |
|------|-------|--------|---------|
| 0 | Membaca dan menganalisis repository | selesai | Repository kosong; tidak ada kode untuk dibaca |
| 1 | Analisis struktur, model, view, URL, template, dan API yang ada | berjalan (sebagian) | Template dan pohon folder dianalisis (`docs/PHASE1_ANALYSIS.md`); models, views, dan URL proyek lama belum tersedia |
| 2 | Konfigurasi Django, MySQL, dan variabel lingkungan | selesai | `smec/settings.py`, `.env.example`; diuji di MariaDB 10.11 |
| 3 | Multibahasa dengan Tetun INL sebagai default | selesai | Empat katalog, middleware, pemilih bahasa, 27 test; terjemahan Tetun masih draf |
| 4 | Autentikasi Django Allauth | berjalan | Login, logout, dan ganti kata sandi memakai view bawaan Django; Allauth belum dipasang |
| 5 | Peran dan izin | berjalan | Empat peran dipakai di semua modul lewat `HasRole` dan `allowed_users`; antarmuka untuk mengubah peran pengguna belum ada (dilakukan lewat admin Django) |
| 6 | REST API dengan autentikasi JWT | belum dimulai | |
| 7 | Dashboard Bootstrap 4 multibahasa | berjalan | Layout dari template pemilik, navbar, beranda, halaman error; widget belum ada |
| 8 | Lokasi, gedung, dan ruang | berjalan | Model `Location` dan `Building` dengan CRUD, pencarian, validasi zona waktu dan kode gedung unik per lokasi, 47 test |
| 9 | Manajemen mesin | berjalan | Model `Machine` (tipe, daya, status, teknisi penanggung jawab) dengan CRUD, filter lokasi dan status, pencarian, dan perlindungan hapus gedung; status masih diatur manual |
| 10 | Manajemen perangkat IoT dan sensor | berjalan | Model `Device` dan `Sensor`, kunci perangkat hanya disimpan sebagai hash dan ditampilkan sekali, protokol HTTP dipilih; 93 test |
| 11 | API monitoring konsumsi listrik | berjalan | Endpoint pembacaan perangkat dengan kunci, halaman monitoring dengan if/else (daftar dan sensor), grafik Highcharts, ekspor CSV; 118 test |
| 12 | Simulator perangkat keras | berjalan | Aplikasi `simulator` dengan profil normal, peak, dan fault; mengirim lewat API perangkat yang sama dengan perangkat asli; notifikasi dalam aplikasi |
| 13 | Integrasi perangkat fisik | berjalan | Protokol MQTT (listener dengan ACL broker) dan Modbus TCP (poller); satu jalur ingest untuk semua protokol; diuji dengan Mosquitto dan server Modbus simulasi; 171 test |
| 14 | Monitoring real-time dengan WebSocket (Django Channels) | berjalan | Grafik sensor menerima titik baru lewat WebSocket (`/ws/monitoring/sensor/<id>/`), dengan Redis sebagai channel layer; diuji lintas proses (poller Modbus ke browser); 177 test |
| 15 | Perhitungan konsumsi energi | berjalan | Konsumsi per mesin per jam, hari, dan bulan (dari sensor energi atau daya); halaman dan API konsumsi; retensi pembacaan mentah; 193 test |
| 16 | Deteksi anomali dan prediksi AI | berjalan | Anomali per jam (robust z-score terhadap 4 minggu sebelumnya) dan prediksi 24 jam; halaman `/ai/`; notifikasi; 214 test |
| 17 | Notifikasi (email, Telegram, dalam aplikasi) | berjalan | Email dan Telegram lewat antrean (`send_notifications` tiap menit); preferensi per pengguna; percobaan ulang dan galat tanpa token; badge dan daftar hanya dalam aplikasi; 232 test |
| 18 | Pemeliharaan dan simulasi kontrol peralatan yang diotorisasi | berjalan | Perintah kerja pemeliharaan; kontrol simulasi dengan persetujuan orang lain dan izin administrator per perangkat; kontak organisasi di footer; 263 test |
| 19 | Laporan PDF dan Excel multibahasa | berjalan | Laporan PDF dan Excel untuk energi per mesin, jam tidak biasa, dan perintah kerja; empat bahasa; unduhan dengan pemeriksaan izin; file di luar folder media; pembersihan terjadwal; 282 test |
| 20 | Keamanan, performa, dan test otomatis | berjalan | Pembatasan peran untuk data aset (sebelumnya terbuka untuk semua pengguna masuk); pembatasan percobaan login; test keamanan untuk semua URL; test performa daftar; cache bersama lewat Redis |
| 21 | Konfigurasi deployment produksi | berjalan | Skrip pemasangan dan pembaruan, unit systemd untuk web, MQTT, dan Modbus, jadwal cron, konfigurasi Nginx, dan test untuk berkas deployment; form memakai crispy-forms |
| 22 | Dokumentasi lengkap dan verifikasi akhir | berjalan | README, panduan produksi, skema, dan progres diperbarui; `main/test_docs.py` memeriksa dokumen terhadap kode; test peran dan pemeriksaan semua halaman |

Urutan fase mengikuti spesifikasi terbaru dan menggantikan penomoran sebelumnya.

## Catatan per fase

### Fase 0 — Membaca repository (selesai)

- Repository `Odoly23/SMEC` diakses melalui GitHub REST API dan `git ls-remote`.
- Hasil: repository kosong (`This repository is empty`). Tidak ada branch.
- Pada percobaan sebelumnya, kerangka Django yang dibuat sementara sudah dihapus
  sebelum commit apa pun, sesuai instruksi untuk tidak membuat proyek pengganti.

### Fase 2 — Konfigurasi (selesai, contoh)

- `smec/settings.py` membaca konfigurasi dari variabel lingkungan. `.env` dimuat
  dengan `python-dotenv`; `.env` tidak di-commit.
- Database MySQL (`django.db.backends.mysql`, `utf8mb4`). Diuji dengan MariaDB 10.11,
  bukan MySQL 8.x.
- `DJANGO_SECRET_KEY` wajib jika `DJANGO_DEBUG=False`.
- Pengaturan keamanan produksi (HTTPS redirect, HSTS, cookie aman) bisa diatur lewat
  variabel lingkungan dan default aktif.

### Fase 3 — Multibahasa (selesai, contoh)

- Bahasa default Tetun (`tet`), dengan metadata khusus ditambahkan ke
  `django.conf.locale.LANG_INFO` karena Django tidak menyediakan Tetun.
- Middleware `core.middleware.SMECLocaleMiddleware` mengabaikan header
  `Accept-Language`. Urutan prioritas: preferensi akun, cookie `django_language`,
  lalu default Tetun.
- Pemilih bahasa memakai `core.views.change_language` (membungkus `set_language`
  bawaan Django). Halaman dan filter dipertahankan lewat parameter `next`.
  Pilihan disimpan ke cookie dan, untuk pengguna login, ke `preferred_language`.
- Katalog `django.po` dan `djangojs.po` untuk empat bahasa, dengan `.mo` yang di-commit.
- Penting: Django menolak berjalan jika katalog bahasa default belum ada.
  Karena itu `.mo` Tetun harus ikut di-commit.
- Belum selesai: terjemahan Django Allauth, admin, dan pesan dari paket pihak ketiga
  (fallback ke English). Pesan PDF dan API belum ada karena fasenya belum dikerjakan.

### Fase 1 — Analisis struktur yang ada (berjalan, sebagian)

- Sumber yang diterima: `layout.html`, `navbar.html`, `adm.html`, `home.html`, dan pohon
  folder (109 folder, 420 file). Hasil lengkap ada di `docs/PHASE1_ANALYSIS.md`.
- Temuan utama: proyek yang diunggah adalah sistem sekolah (CSMA/SI-ECSMA), bukan
  sistem energi; memakai Bootstrap 4; tiga template navbar tidak ada; ada data pribadi
  dan dump database di pohon.
- Belum bisa diselesaikan: nama URL, model, dan konfigurasi.
- Yang lama (diblokir karena tidak ada proyek) sudah tidak berlaku.

- Tidak ada `models.py`, `views.py`, `urls.py`, template, static file, API,
  atau migrasi untuk dianalisis.
- Tidak ada konvensi folder yang bisa diikuti.
- Dibutuhkan: unggahan proyek yang sudah ada, atau persetujuan atas struktur usulan.

## Verifikasi contoh (fase 2, 3, 4 sementara, 7 sementara)

Dijalankan di Python 3.13, Django 5.2.20, MariaDB 10.11 (protokol MySQL):

| Pemeriksaan | Hasil |
|-------------|-------|
| `manage.py check` | Tidak ada masalah |
| `makemigrations --check --dry-run` | Tidak ada perubahan yang belum termigrasi |
| `migrate` | Berhasil di database MariaDB |
| `makemessages` (django dan djangojs, empat bahasa) | Berhasil |
| `compilemessages` dan `msgfmt --check` | Berhasil, tanpa entri fuzzy |
| `manage.py test core accounts` | 25 test lulus |
| `check --deploy` (DEBUG mati, HTTP lokal) | Hanya peringatan HTTPS/HSTS/cookie aman, yang memang diharapkan di HTTP lokal |
| Browser (Chromium): beranda, pemilihan bahasa, login, keyboard, mobile | Berhasil; konsol bersih; tidak ada 404 |

Catatan: pengujian dilakukan di lingkungan lokal, bukan di server produksi. Hasil
pengujian browser dilihat langsung (screenshot desktop dan mobile).

## Keputusan pemilik

- Target proyek: sistem informasi sekolah (CSMA / SI-ECSMA). Lihat `PROJECT_CONTEXT.md` §0.
- Frontend: Bootstrap 4 (menggantikan Bootstrap 5 untuk proyek ini).
- Menunggu berkas untuk Phase 1 penuh: `sjdf/settings.py`, `sjdf/urls.py`, `models.py` dan
  `views.py` tiap aplikasi, `users/urls.py`, `report/api/*.py`, `requirements.txt`, dan tiga
  template yang hilang (atau konfirmasi tidak dipakai).

## Pengerjaan terbaru: dokumentasi dan verifikasi akhir (Phase 22)

- **Dokumen dicocokkan dengan kode.** Lima tabel dan kolom di `DATABASE_SCHEMA.md` memakai nama lama (`accounts_*`, `maintenance_work_order`, `control_command`, `reports_export_job`) dan dua kolom yang tidak ada. Sudah diperbaiki. Tujuh variabel lingkungan yang dipakai kode belum ada di `.env.example`. Sudah ditambahkan.
- **Status fase.** Fase 5 dan 12 masih tertulis "belum dimulai" padahal sudah dipakai. Fase 22 juga. Sekarang tidak ada fase yang kosong, kecuali Fase 6 (JWT), yang memang belum dipasang.
- **Test dokumen (`main/test_docs.py`).** Membandingkan `.env.example`, `DATABASE_SCHEMA.md`, README, dan `DEVELOPMENT_PROGRESS.md` dengan kode. Test gagal jika ada nama yang tidak sesuai, misalnya tabel yang di-rename atau app baru yang tidak dicatat.
- **Komentar REVIEW untuk Tetun.** Aturan proyek mewajibkan setiap draft Tetun diberi `REVIEW:`. Ternyata tidak ada satu pun di repository (0 dari 517): komentar yang dibuat sebagai komentar ekstrak hilang saat `makemessages`. Sekarang setiap entri (533) memakai komentar penerjemah `# REVIEW:`, yang tetap ada setelah `makemessages`. `main/test_docs.py` memeriksanya.
- **Smoke test peran.** `main/test_smoke.py` memastikan setiap peran membuka semua halaman baca yang seharusnya bisa dilihat, dengan status 200.
- **Tombol form.** Setiap form sekarang punya tombol Simpan dan Batal di kanan bawah. Batal kembali ke halaman sebelumnya di riwayat browser. Form inline di halaman daftar tidak punya Batal.
- **Ringkasan akhir.** Semua fase 0–22 sudah dikerjakan, kecuali Fase 6 yang sengaja ditunda. Hal yang belum selesai dan keputusan yang masih terbuka ada di bagian "Keputusan yang masih terbuka" di bawah ini.

## Pengerjaan sebelumnya: deployment produksi (Phase 21)

- **Pemasangan dan pembaruan.** `deploy/scripts/install.sh` memasang semuanya untuk pertama kali dan bisa dijalankan ulang. `deploy/scripts/update.sh` menarik commit terbaru (hanya maju), memasang dependensi, migrasi, mengumpulkan static, lalu me-restart service.
- **Service.** `smec-web` (Daphne), `smec-mqtt`, dan `smec-modbus` berjalan sebagai user `smec`, dengan `NoNewPrivileges`, `PrivateTmp`, dan `ProtectSystem=full`. User `smec` hanya boleh me-restart ketiga service itu (sudoers).
- **Jadwal.** `deploy/cron/smec.crontab` berisi tujuh tugas. Semua log ke `/var/log/smec/`. Sebelumnya log ditulis ke `/var/log/`, yang tidak bisa ditulis user `smec`.
- **Nginx.** `deploy/nginx/smec.conf`. Uji sintaks dengan sertifikat sementara lolos. Batas laju untuk kiriman perangkat dipindah ke level `http`, karena `limit_req_zone` tidak boleh di dalam `server`.
- **Pemeriksaan.** `systemd-analyze verify` tidak menemukan kesalahan sintaks. `shellcheck` lulus untuk kedua skrip. `main/test_deploy.py` memastikan setiap perintah di unit dan cron ada, dan bahwa `check --deploy` dengan nilai produksi hanya menyisakan dua peringatan HSTS yang disengaja.
- **Form (crispy-forms).** Semua form memakai `FormHelper` dengan `Layout`, `Row`, dan `Column`, seperti contoh. Paket: `django-crispy-forms` 2.7 dengan paket Bootstrap 4 (`crispy-bootstrap4`). Tombol kirim memakai `main/forms.py`. Label dan kelas tombol mengikuti halaman. Form inline memakai `form_action` agar tetap mengirim ke URL yang sama. Template memanggil `{% crispy form %}` dan tidak lagi merender field satu per satu.
- **Belum diverifikasi.** Skrip belum dijalankan di server sungguhan. `systemd` dan `nginx` diuji secara statis saja. Redis, MariaDB, dan mosquitto tidak dijalankan di sini.

## Pengerjaan sebelumnya: keamanan dan performa (Phase 20)

- **Celah yang ditemukan dan diperbaiki.** View tambah, ubah, dan hapus untuk mesin, lokasi, gedung, perangkat, dan sensor hanya memeriksa "sudah login". Operator bisa membuat atau mengubah data aset, dan kunci API perangkat bisa dibuat ulang oleh siapa saja yang sudah masuk. Sekarang hanya administrator dan manajer.
- **Test yang ikut diperbaiki.** Beberapa test memakai akun bernama `manager1` tanpa peran, sehingga default-nya operator. Peran diset ke manajer sesuai namanya (`machines`, `locations`, `iot`).
- **Pembatasan login.** Lima kegagalan per pasangan (nama, IP) dalam 15 menit. Penghitung di cache; `REDIS_URL` membuatnya dibagi antar worker.
- **Cache.** `CACHES` memakai Redis bila `REDIS_URL` diisi, selain itu memori lokal.
- **Test.** 297 test lulus, termasuk pemeriksaan semua URL tanpa login, akses tiap halaman tulis per peran, pembatasan login, dan jumlah query halaman daftar.
- **Browser.** Operator mendapat 403 saat membuka halaman tambah mesin dan tidak melihat tombol tulis. Manajer melihat tombol tersebut.
- **Belum diverifikasi.** Pembatasan login belum diuji lewat Redis sungguhan. Di belakang Nginx, alamat yang dihitung adalah alamat proxy, sehingga nilai `X-Forwarded-For` belum dipakai.

## Pengerjaan sebelumnya: laporan PDF dan Excel (Phase 19)

- App `reports`: `ExportJob` sesuai skema. Tiga jenis laporan, masing-masing satu fungsi data (`reports/catalog.py`) yang dipakai bersama oleh PDF dan Excel, sehingga isinya sama.
- Konten diambil dari data yang sama dengan halaman energi (`EnergySummary`, `Anomaly`, `WorkOrder`). Total energi di laporan cocok dengan halaman energi.
- Bahasa: teks laporan dibuat di bawah `translation.override(bahasa)`. Angka tetap angka, sehingga Excel bisa menjumlahkan.
- Keamanan: file disimpan di `private_reports/`, di luar folder media. Unduhan memeriksa pemilik atau peran; permintaan milik orang lain dijawab 404. Jalur file dicek agar tidak keluar dari folder laporan.
- Kegagalan dicatat di job (nama jenis galat saja), detail ke log. Pengguna tidak melihat jejak galat.
- Pustaka: `openpyxl`, `reportlab`. Font DejaVu disalin ke repositori agar PDF bisa memuat huruf Tetun dan Portugis di server mana pun.
- Verifikasi: 282 test lulus. Di browser: laporan PDF dibuat dalam bahasa Tetun dan dapat diunduh dengan tipe `application/pdf`. Excel dengan bahasa Portugis memuat header yang benar.
- Keputusan terbuka: laporan dibuat saat diminta, bukan lewat antrean pekerja. Untuk periode sangat panjang, sebaiknya dipindah ke proses terpisah. Status `queued` sudah ada di skema.

## Pengerjaan sebelumnya: pemeliharaan dan simulasi kontrol (Phase 18)

- App `maintenance`: `WorkOrder` sesuai skema dengan transisi status yang dibatasi (`done` bersifat final, `cancelled` bisa dibuka lagi), teknisi penanggung jawab, dan notifikasi.
- App `control`: `ControlCommand` sesuai skema dengan tiga perintah tertutup. Hanya simulasi. Persetujuan oleh orang lain; pemeriksaan ulang saat disetujui (mesin atau perangkat bisa sudah berubah).
- `iot_device.control_allowed`: hanya administrator yang bisa mengubahnya.
- Footer menampilkan kontak organisasi dari gambar yang diberikan (kantor Delta I, Dom Aleixo, Dili; tiga telepon; tiga email). Media sosial belum tersedia dan ditampilkan bila diisi.
- Verifikasi: 263 test lulus. Di browser, permintaan yang tidak sesuai kondisi mesin ditolak, persetujuan oleh manajer mengubah status simulasi, perintah kerja tersimpan dan tampil dengan status terlambat, dan footer menampilkan kontak dengan tautan `tel:` dan `mailto:`.
- Keputusan terbuka: kontrol fisik tidak dibuat. Daftar perintah dan aturan status perlu ditinjau sebelum dipakai untuk peralatan sungguhan. Tautan media sosial belum ada.

## Pengerjaan sebelumnya: notifikasi email dan Telegram (Phase 17)

- Preferensi per pengguna (`NotificationPreference`), halaman `/notifikasi/pengaturan/` dengan validasi: email hanya jika akun punya alamat, Telegram hanya jika token diatur dan chat ID berupa angka.
- Antrean: `notify()` membuat baris dalam aplikasi dan baris `pending` untuk email atau Telegram. `manage.py send_notifications` mengirimnya; galat dicatat dengan token disensor; setelah 3 percobaan ditandai gagal.
- Badge, dropdown, daftar, dan "tandai semua" hanya menghitung baris dalam aplikasi.
- Verifikasi: 232 test lulus. Email terkirim dengan tautan absolut dan bahasa penerima. Pengiriman Telegram gagal di lingkungan ini karena jaringan memblokir `api.telegram.org`; galat tercatat dengan benar, token tidak bocor, dan antrean terus berjalan. Pengiriman Telegram yang berhasil baru teruji dengan HTTP tiruan.
- Keputusan terbuka: pesan Telegram melewati server pihak ketiga; pengguna perlu diberi tahu. Cara resmi mendapatkan chat ID belum dibuat.

## Pengerjaan sebelumnya: analisis AI (Phase 16)

- App `ai`: tabel `ai_anomaly` dan `ai_forecast` sesuai skema, plus kolom `actual_kwh` dan `expected_kwh` agar anomali bisa dinilai. Keduanya tidak menyimpan prediksi sebelum riwayat cukup.
- Metode sederhana dan bisa dijelaskan: median musiman 4 minggu dengan MAD. Tidak memakai scikit-learn atau statsmodels; keputusan ini menjawab pertanyaan terbuka tentang pustaka AI.
- `manage.py detect_anomalies` (notifikasi hanya untuk anomali baru), `manage.py forecast_consumption` (`--backtest` untuk mengukur ketepatan).
- Halaman `/ai/` (status anomali; operator hanya melihat) dan `/ai/forecast/`; API `/ai/api/forecast/`.
- Verifikasi: 214 test lulus. Pada data demo (5 jam), perintah berjalan dan melaporkan "riwayat belum cukup" dengan benar; halaman tampil tanpa error. Pengujian dengan 4 minggu data nyata belum dilakukan.
- Keputusan terbuka: model yang lebih canggih (misalnya Prophet atau gradient boosting) belum dipakai. Metode ini bisa diganti karena fungsi `baseline` dan tabel tetap sama.

## Pengerjaan sebelumnya: konsumsi energi dan retensi (Phase 15)

- Tabel `monitoring_energy_summary` (sesuai skema): per mesin, per jam, hari, dan bulan. Jam dihitung dari pembacaan, hari dan bulan adalah jumlah jam.
- Sumber konsumsi: sensor energi (selisih penghitung, reset dihitung sebagai nilai baru) atau sensor daya (kW × waktu, celah > 30 menit tidak dihitung). Jika ada penghitung, daya tidak dipakai, agar tidak dihitung dua kali.
- `manage.py calculate_energy` (per jam, dihitung ulang 2 hari) dan `manage.py purge_readings` (ringkasan dulu, baru hapus pembacaan mentah yang lebih tua dari `READING_RETENTION_DAYS`).
- Halaman `/monitoring/energy/` (total kWh, biaya bila tarif diisi, grafik per mesin dan per hari, tabel) dan API `/monitoring/api/energy/`.
- Verifikasi: 193 test lulus. Dengan data demo, perhitungan dua kali menghasilkan baris yang sama. Halaman energi tampil di browser tanpa error.
- Keputusan terbuka: partisi MySQL per bulan belum dipakai (penghapusan dibatasi per 5000 baris). Tarif satu harga global, belum per lokasi.

## Pengerjaan sebelumnya: monitoring real-time (Phase 14)

- Channels dengan `smec/asgi.py`. Daphne melayani HTTP dan WebSocket. `runserver` juga memakai Daphne karena `daphne` ada di `INSTALLED_APPS`.
- Setelah commit, ingest mengirim titik baru ke grup `sensor-<id>` (`monitoring/live.py`). Karena dikirim setelah commit, browser tidak pernah menerima data yang di-rollback.
- Consumer `SensorLiveConsumer`: hanya pengguna login dengan role pemantauan yang bisa terhubung. Sensor yang tidak ada ditolak. Browser hanya menerima.
- Halaman sensor menambahkan titik ke grafik yang sudah ada, dengan indikator status dan percobaan ulang otomatis (1 s sampai 30 s).
- Redis dipakai bila `REDIS_URL` diisi (produksi). Tanpa itu, in-memory layer hanya berlaku dalam satu proses.
- Verifikasi: 177 test lulus. Browser sungguhan terhubung ke server, lalu poller Modbus (proses terpisah) menerbitkan dua pembacaan lewat Redis. Grafik bertambah dari 6 ke 8 titik tanpa reload.
- Temuan: redis-py 8.2 menyebabkan read timeout pada channels-redis 4.3. redis-py 5.3 berfungsi, jadi versinya dipin di `requirements.txt`.
- Belum diuji: beberapa proses web di belakang Nginx dengan Redis sungguhan di server produksi; konfigurasi Nginx untuk `/ws/` belum dijalankan.
- Kartu statistik tidak ikut diperbarui. Halaman perlu dimuat ulang untuk itu.

## Pengerjaan sebelumnya: integrasi perangkat fisik (Phase 13)

- Pipeline ingest dipindah ke `monitoring/ingest.py`. HTTP, MQTT, dan Modbus memakai fungsi yang sama, sehingga aturan validasi, kalibrasi, dan duplikat hanya ada di satu tempat.
- MQTT: `monitoring/mqtt.py` dan `manage.py mqtt_ingest`. Perangkat menerbitkan ke `smec/<serial>/readings`. Keamanan dari ACL broker (akun per perangkat, hanya boleh menulis ke topiknya).
- Modbus TCP: `monitoring/modbus.py` dan `manage.py modbus_poll`. SMEC membaca holding register per sensor (uint16, int16, float32, dengan skala). Perangkat yang tidak terjangkau ditandai offline dan notifikasi dikirim sekali.
- Field baru: `Device.host`, `port`, `unit_id`; `Sensor.register_address`, `data_type`, `scale`. Validasi memastikan perangkat Modbus punya host dan sensornya punya alamat register.
- Verifikasi di sini: broker Mosquitto dengan autentikasi dan ACL. Publish dari akun perangkat tersimpan, publish ke topik perangkat lain ditolak broker. Server Modbus TCP (pymodbus) sebagai meter palsu: nilai 2205 × 0,1 = 220,5 dan float32 12,5 terbaca benar. Port yang ditutup membuat perangkat offline, dan kembali online setelah port diperbaiki.
- Belum diuji: perangkat fisik sungguhan, broker dengan TLS (port 8883), dan register yang berbeda-beda per merek meter.
- Catatan: log dari listener dan poller masih dalam bahasa Inggris (bukan teks UI).

## Pengerjaan sebelumnya: simulator dan notifikasi (Phase 12)

- Aplikasi `simulator`: generator data deterministik (`--seed`) dengan profil `normal`, `peak`, dan `fault` (tegangan turun dan kualitas buruk pukul 10:00 waktu lokal). Pengiriman memakai HTTP ke API perangkat, sama seperti perangkat sungguhan.
- Perintah `python manage.py simulate_device <serial> --key <kunci>`: mode backfill (`--hours`) atau `--live` (terus mengirim tiap `--interval-seconds`).
- Endpoint baru `GET /monitoring/api/sensors/`: perangkat membaca daftar sensor aktifnya. Autentikasi perangkat dipindah ke satu helper `authenticate_device`.
- Aplikasi `notifications`: model `Notification` (teks disimpan sebagai kunci dan parameter, sehingga tampil dalam bahasa penerima). Halaman `/notifications/` memakai pola if/else pada `page`.
- Lonceng di navbar memanggil `/notifications/api/badge/` setiap 5 detik. Dropdown memuat 8 notifikasi terbaru lewat `/notifications/api/latest/`.
- Pemicu: mesin berubah ke rusak atau perawatan (teknisi penanggung jawab, administrator, dan manajer), perangkat offline oleh perintah `check_device_status` (administrator dan manajer, sekali per kejadian).
- Verifikasi: 149 test lulus; simulator mengirim 50 pembacaan (0 ditolak) ke server berjalan; lonceng menampilkan angka 2 dan dropdown tampil di browser tanpa error.

## Pengerjaan sebelumnya: monitoring (Phase 11)

- Aplikasi `monitoring`: `Reading` (sensor, waktu ukur UTC, nilai hasil kalibrasi, kualitas), dengan unique (sensor, waktu) sehingga kiriman ulang diabaikan.
- Endpoint `POST /monitoring/api/readings/` menerima batch 1 sampai 500 item, dengan autentikasi kunci perangkat. Item yang salah dilaporkan tanpa menggagalkan item lain.
- Halaman `/monitoring/` (daftar dengan filter perangkat, jenis sensor, dan tanggal) dan `/monitoring/sensor/<id>/` (statistik, grafik, tabel). Keduanya memakai satu template dengan `{% if page == ... %}`.
- Ekspor CSV yang di-stream, dengan BOM agar Excel membaca karakter UTF-8 dengan benar.
- API grafik `/monitoring/api/sensor/<id>/series/` dipanggil dengan `$.ajax` dan dirender dengan Highcharts.
- Helper baru dari proyek lama: `users/decorators.py` (`allowed_users`) dan `users/permissions.py` (`HasRole` untuk DRF). Role dibaca dari `user.role`, bukan dari grup.
- DRF ditambahkan (`djangorestframework`), hanya render JSON.
- Panduan produksi: `docs/PRODUCTION.md`.
- Verifikasi: 118 test lulus; uji end-to-end (kiriman curl ke API, lalu halaman dan grafik di browser); gunicorn dan `collectstatic` berjalan.

## Pengerjaan sebelumnya: modul IoT (Phase 10)

- Aplikasi `iot`: `Device` (nomor seri unik, tipe, protokol, mesin opsional, status, terakhir terlihat) dan `Sensor` (tipe, satuan otomatis, offset kalibrasi, aktif; satu tipe per perangkat).
- Keputusan: protokol **HTTP dengan kunci perangkat**. MQTT dan Modbus belum didukung karena butuh broker atau perangkat keras; kolom protokol sudah disiapkan untuk menambahnya nanti.
- Kunci perangkat dibuat 256-bit, hanya hash SHA-256 yang disimpan, ditampilkan sekali dengan header `no-store`, dan kunci lama langsung tidak berlaku saat dibuat ulang. Method `authenticate()` menolak perangkat yang nonaktif; endpoint pembacaan memakainya di Phase 11.
- Perangkat yang masih punya sensor tidak bisa dihapus; mesin yang dihapus membuat perangkat kembali tidak terpasang.
- Status perangkat masih diatur manual; pembaruan `last_seen_at` akan datang dari data pembacaan (Phase 11).
- Perbaikan katalog: `makemessages` sempat menyalin terjemahan string mirip ke entri fuzzy yang salah. Semua entri sudah diperbaiki, dan test baru mencegah entri fuzzy tersisa.
- Verifikasi: 93 test lulus; uji browser daftar, detail, dan halaman kunci sekali tampil.

## Pengerjaan sebelumnya: modul mesin (Phase 9)

- Aplikasi `machines`: `Machine` terikat ke gedung (`PROTECT`), nama unik per gedung, daya > 0, status (running, idle, stopped, maintenance, fault), tanggal pasang, dan teknisi penanggung jawab (hanya peran teknisi).
- Gedung yang masih punya mesin tidak bisa dihapus, dengan pesan error.
- Status diatur manual; data langsung dari IoT akan masuk di Phase 10 dan 14.
- Verifikasi: 65 test lulus; uji browser daftar dan form mesin dengan data contoh.

## Pengerjaan sebelumnya: modul lokasi (Phase 8)

- Aplikasi `locations`: `Location` (nama, alamat, zona waktu IANA, status) dan `Building` (kode unik per lokasi, nama, status).
- Halaman daftar dengan pencarian dan pagination, detail lokasi dengan daftar gedung, form tambah dan ubah, konfirmasi hapus.
- Lokasi yang masih punya gedung tidak bisa dihapus (`PROTECT`). Pesan error ditampilkan, bukan halaman 500.
- Semua halaman wajib login. Hak akses per peran belum diterapkan (Phase 5).
- Verifikasi: 47 test lulus; uji browser dengan data contoh; pesan duplikat kode gedung tampil di form.

## Pengerjaan sebelumnya (proyek energi baru, Bootstrap 4)

- Struktur baru: `smec/`, `users/`, `main/`, `locale/`. Contoh Bootstrap 5 dihapus dari working tree.
- Template dari pemilik dipakai sebagai acuan: `layout.html`, `navbar.html`, `home.html`,
  dengan perbaikan (lang mengikuti bahasa aktif, pemetaan kelas pesan, tag `h3` diperbaiki,
  teks diterjemahkan, favicon dan logo dari logo pemilik).
- Verifikasi: 27 test lulus di MariaDB; pemeriksaan browser (Bootstrap 4, pemilihan bahasa,
  login, mobile) berhasil; screenshot desktop dan mobile sudah dilihat.
- Catatan: halaman 404 di browser hanya memakai template kustom saat `DEBUG` mati; di
  mode debug Django menampilkan halaman debug bawaan.

## Langkah berikutnya

1. Menunggu proyek asli dari pemilik. Contoh ini akan digantikan setelah diunggah,
   dan Phase 1 (analisis struktur) dilakukan ulang terhadap proyek tersebut.
2. Phase 4 (Allauth) dan Phase 5 (peran dan izin) berikutnya.
3. Terjemahan Tetun harus ditinjau penutur asli sebelum rilis.

## Keputusan yang masih terbuka

- **Tinjauan penutur asli Tetun.** Semua terjemahan Tetun masih draf dan diberi komentar `REVIEW:`. Belum ada yang meninjau.
- **Tarif listrik.** Masih satu tarif global (`ENERGY_TARIFF_USD_PER_KWH`). Tarif per lokasi belum dibuat.
- **Kontrol fisik.** Perintah kontrol hanya simulasi. Tidak ada perintah yang dikirim ke perangkat sungguhan.
- **Pengiriman email dan Telegram.** Belum diuji dengan server sungguhan. Telegram ke `api.telegram.org` diblokir dari lingkungan pengembangan.
- **HSTS.** `DJANGO_HSTS_SECONDS` dan dua opsi subdomain dan preload diatur saat HTTPS sudah teruji (lihat `docs/PRODUCTION.md`).
- **Lisensi Highcharts.** Gratis untuk penggunaan non-komersial. Untuk penggunaan komersial perlu lisensi.
- **Akun uji di database pengembangan.** Akun `manager-local`, `tech1`, dan `demo` dibuat hanya untuk pengujian lokal. Hapus sebelum data sungguhan dimasukkan.
- **Pembatasan login di belakang proxy.** Penghitung memakai alamat proxy. Membaca `X-Forwarded-For` perlu dipercayai secara eksplisit.
- **Peran dan pengguna.** Belum ada halaman untuk mengelola pengguna dan peran. Dilakukan lewat admin Django.
- **Pembuatan laporan panjang.** Laporan dibuat langsung saat diminta. Untuk periode yang sangat panjang, sebaiknya dipindahkan ke antrean.
- **JWT (Fase 6).** Belum dipasang. API yang ada memakai kunci perangkat dan sesi.
