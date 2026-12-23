# PROJECT_CONTEXT — Smart Energy Monitoring and Control System (SMEC)

Dokumen ini merangkum tujuan, lingkup, batasan, dan keputusan teknis proyek.
Sumber kebenaran untuk kode adalah repository ini. Dokumen ini harus diperbarui
setiap kali keputusan penting berubah.

## 0. Keputusan pemilik (2026-12-23)

| Topik | Keputusan | Catatan |
|-------|-----------|---------|
| Sistem | **Pemantauan dan kontrol energi** (spesifikasi di bawah) | Proyek baru |
| Basis | Proyek baru; layout, navbar, dan struktur template dari proyek pemilik sebagai acuan | Modul sekolah (CSMA / SI-ECSMA) tidak dibawa |
| Frontend | **Bootstrap 4** (jQuery, Font Awesome 4.7) | Menggantikan ketentuan Bootstrap 5 di §4 |
| Struktur | Aplikasi `users` dan `main`, template dan static di dalam tiap aplikasi | Mengikuti pola proyek pemilik; modul energi ditambahkan per fase |
| Repo contoh | Contoh Bootstrap 5 sudah diganti dengan proyek ini | Riwayat commit lama tetap ada |

## 1. Ringkasan

Sistem pemantauan dan kontrol konsumsi listrik untuk gedung, lokasi, dan mesin.
Sistem menerima data dari perangkat IoT dan sensor, menghitung konsumsi energi,
menampilkan dashboard real-time, mendeteksi anomali dan membuat prediksi dengan AI,
mengirim notifikasi, mengelola pemeliharaan, serta menyediakan laporan PDF dan Excel.

## 2. Status repository (Phase 0 dan Phase 1)

Hasil analisis repository `Odoly23/SMEC` pada 2026-12-23:

- Repository terhubung dan dapat diakses, tetapi **kosong**: tidak ada branch, commit,
  maupun file.
- Default branch yang tercatat (`main`) belum ada.
- Branch kerja `claude/elegant-lamport-k04v1m` belum ada di remote.
- Tidak ada proyek Django, model, view, URL, template, static file, migrasi,
  atau file API yang bisa dianalisis.
- Karena itu **struktur folder yang sudah ada belum bisa diikuti**. Struktur di
  dokumen ini bersifat usulan dan belum disetujui.

Konsekuensi: dokumen ini tidak menyatakan adanya fitur yang sudah berjalan.
Setiap item di roadmap berstatus "belum dimulai" sampai kode dan verifikasinya
di-commit.

## 2a. Identitas visual (logo)

Logo diunggah pemilik (Funan Santalum, "Since 2019"; cap merah dengan bunga merah dan daun hijau).
Warna antarmuka mengikuti logo:

| Peran | Warna | Dipakai untuk |
|-------|-------|---------------|
| Merah (`--smec-red`) | `#A4041C` | Tombol utama, tautan, navigasi aktif, garis navbar |
| Merah tua (`--smec-red-dark`) | `#7E0315` | Hover dan keadaan aktif |
| Hijau (`--smec-green`) | `#0C6C24` | Aksen sekunder (kartu, garis footer) |

Berkas: `static/img/logo.png` (512 px), `static/img/favicon.png` (64 px), `static/css/app.css`.
Nama merek di navbar masih "SMEC"; konfirmasi dari pemilik apakah nama di logo yang dipakai.

## 3. Pengguna dan peran

| Peran | Lingkup tanggung jawab (rancangan awal) |
|-------|------------------------------------------|
| Administrator | Mengelola pengguna, peran, lokasi, gedung, dan konfigurasi sistem |
| Manager | Melihat laporan, mengelola mesin dan jadwal pemeliharaan |
| Technician | Mengelola perangkat IoT, sensor, dan pekerjaan pemeliharaan |
| Operator | Memantau dashboard dan menerima notifikasi; kontrol terbatas sesuai izin |

Hak akses per peran akan dirinci di Phase 5.

## 4. Teknologi wajib

| Area | Teknologi |
|------|-----------|
| Backend | Django (versi LTS yang didukung; rencana: Django 5.2 LTS) |
| Database | MySQL |
| Frontend | HTML5, CSS3, Bootstrap 5, JavaScript secukupnya |
| Autentikasi | Django Allauth |
| REST API | Django REST Framework |
| Token API | Simple JWT |
| Real-time | Django Channels (WebSocket) |
| Integrasi IoT | Adapter untuk meter energi dan perangkat fisik (Phase 10, 13) |
| AI | Deteksi anomali dan prediksi konsumsi (Phase 16; pustaka dipilih saat fase itu) |
| Internasionalisasi | Framework i18n bawaan Django dengan GNU gettext |

## 5. Bahasa dan lokalisasi

| Urutan | Bahasa | Kode | Catatan |
|--------|--------|------|---------|
| 1 (default) | Tetun INL | `tet` | Mengikuti ortografi standar Instituto Nacional de Linguística (INL), Timor-Leste |
| 2 | Bahasa Indonesia | `id` | |
| 3 | English | `en` | Bahasa sumber untuk identifier pesan |
| 4 | Português | `pt` | |

- Zona waktu default: `Asia/Dili`
- Mata uang default: `USD`
- Pengguna baru selalu melihat Tetun sampai memilih bahasa lain, tanpa
  bergantung pada bahasa browser.
- Pilihan bahasa disimpan di cookie dan, untuk pengguna yang login, di preferensi akun.
- Identifier pemrograman (variabel, field, nama tabel, endpoint, kode error API)
  tetap dalam bahasa Inggris dan tidak diterjemahkan.
- Istilah dan terjemahan dikelola di `docs/TRANSLATION_GLOSSARY.md`.
- Terjemahan Tetun belum divalidasi oleh penutur asli atau INL. Setiap entri
  Tetun ditandai ⚠ sampai ditinjau.

## 6. Aturan kerja (dari spesifikasi)

- Bekerja langsung di repository GitHub yang terhubung; tidak membuat repository baru.
- Setiap fase: cek status, jalankan `check`, cek migrasi, kompilasi terjemahan,
  jalankan test, tinjau diff, lalu commit dan push ke branch yang diizinkan.
- Tidak pernah force push, menghapus branch, atau menimpa perubahan yang tidak terkait.
- Tidak pernah commit `.env`, kata sandi, kunci API, kunci penandatanganan JWT,
  private key, backup database, virtual environment, `__pycache__`, data pribadi,
  atau data telemetri produksi.
- Tidak ada operasi database yang destruktif tanpa persetujuan.
- Perubahan struktur folder memerlukan penjelasan dan persetujuan pemilik proyek.
- Commit memakai Conventional Commits (`feat`, `fix`, `refactor`, `test`, `docs`, `chore`).

## 7. Lingkungan pengembangan

- Lingkungan lokal yang diuji: Python 3.13, Django 5.2.20, MariaDB 10.11 (kompatibel
  dengan protokol MySQL), gettext 0.21.
- Target produksi: MySQL 8.x. Versi ini belum diverifikasi di lingkungan produksi.
- Konfigurasi rahasia dibaca dari variabel lingkungan; `.env.example` akan berisi nama
  variabel tanpa nilai rahasia (dibuat di Phase 2).

## 8. Pertanyaan terbuka

1. Apakah proyek Django yang sudah ada akan diunggah ke repository? Jika ya, dokumen
   ini dan struktur folder akan disesuaikan dengan proyek tersebut.
2. Jika belum ada proyek, apakah kerangka Django baru boleh dibuat dengan struktur
   usulan di `DATABASE_SCHEMA.md` dan roadmap di `DEVELOPMENT_PROGRESS.md`?
3. Pustaka AI mana yang diizinkan (misalnya scikit-learn atau statsmodels)? *Dijawab di Phase 16: belum memakai pustaka tambahan; metode statistik sederhana dulu.*
4. Perangkat IoT dan meter energi apa yang akan dipakai (protokol MQTT, HTTP, Modbus)?
5. Apakah repository boleh tetap publik? Karena repository ini publik, pastikan tidak
   ada data sensitif yang di-commit.
6. Siapa penutur asli Tetun yang bisa meninjau glosarium?
