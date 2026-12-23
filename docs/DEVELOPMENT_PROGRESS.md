# DEVELOPMENT_PROGRESS — SMEC

Dokumen ini mencatat kemajuan per fase. Status hanya diubah menjadi **selesai**
setelah kode, verifikasi, dan commit berhasil. Setiap entri menyebut commit yang
memverifikasinya.

Legenda status: `selesai` · `berjalan` · `diblokir` · `belum dimulai`

## Ringkasan fase

| Fase | Judul | Status | Catatan |
|------|-------|--------|---------|
| 0 | Membaca dan menganalisis repository | selesai | Repository kosong; tidak ada kode untuk dibaca |
| 1 | Analisis struktur, model, view, URL, template, dan API yang ada | berjalan (sebagian) | Template dan pohon folder sudah dianalisis (`docs/PHASE1_ANALYSIS.md`); settings, models, views, URL belum tersedia |
| 2 | Konfigurasi Django, MySQL, dan variabel lingkungan | selesai (contoh) | `smec/settings.py`, `.env.example`; diuji di MariaDB 10.11 |
| 3 | Multibahasa dengan Tetun INL sebagai default | selesai (contoh) | Locale 4 bahasa, middleware, pemilih bahasa, 25 test; terjemahan Tetun masih draf |
| 4 | Autentikasi Django Allauth | berjalan | Sementara: login bawaan Django (`accounts/urls.py`); Allauth belum dipasang |
| 5 | Peran dan izin | belum dimulai | |
| 6 | REST API dengan autentikasi JWT | belum dimulai | |
| 7 | Dashboard Bootstrap 5 multibahasa | berjalan (contoh) | Layout Bootstrap 5.3.8 dan beranda placeholder; widget belum ada |
| 8 | Manajemen lokasi dan gedung | belum dimulai | |
| 9 | Manajemen mesin | belum dimulai | |
| 10 | Manajemen perangkat IoT dan sensor | belum dimulai | |
| 11 | API monitoring konsumsi listrik | belum dimulai | |
| 12 | Simulator perangkat keras | belum dimulai | |
| 13 | Integrasi perangkat fisik | belum dimulai | |
| 14 | Monitoring real-time dengan WebSocket (Django Channels) | belum dimulai | |
| 15 | Perhitungan konsumsi energi | belum dimulai | |
| 16 | Deteksi anomali dan prediksi AI | belum dimulai | |
| 17 | Notifikasi (email, Telegram, dalam aplikasi) | belum dimulai | |
| 18 | Pemeliharaan dan simulasi kontrol peralatan yang diotorisasi | belum dimulai | |
| 19 | Laporan PDF dan Excel multibahasa | belum dimulai | |
| 20 | Keamanan, performa, dan test otomatis | belum dimulai | |
| 21 | Konfigurasi deployment produksi | belum dimulai | |
| 22 | Dokumentasi lengkap dan verifikasi akhir | belum dimulai | |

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

## Langkah berikutnya

1. Menunggu proyek asli dari pemilik. Contoh ini akan digantikan setelah diunggah,
   dan Phase 1 (analisis struktur) dilakukan ulang terhadap proyek tersebut.
2. Phase 4 (Allauth) dan Phase 5 (peran dan izin) berikutnya.
3. Terjemahan Tetun harus ditinjau penutur asli sebelum rilis.
