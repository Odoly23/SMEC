# DEVELOPMENT_PROGRESS — SMEC

Dokumen ini mencatat kemajuan per fase. Status hanya diubah menjadi **selesai**
setelah kode, verifikasi, dan commit berhasil. Setiap entri menyebut commit yang
memverifikasinya.

Legenda status: `selesai` · `berjalan` · `diblokir` · `belum dimulai`

## Ringkasan fase

| Fase | Judul | Status | Catatan |
|------|-------|--------|---------|
| 0 | Membaca dan menganalisis repository | selesai | Repository kosong; tidak ada kode untuk dibaca |
| 1 | Analisis struktur, model, view, URL, template, dan API yang ada | diblokir | Tidak ada struktur yang ada; menunggu keputusan pemilik (lihat PROJECT_CONTEXT.md §8) |
| 2 | Konfigurasi Django, MySQL, dan variabel lingkungan | belum dimulai | |
| 3 | Multibahasa dengan Tetun INL sebagai default | belum dimulai | Glosarium awal sudah dibuat |
| 4 | Autentikasi Django Allauth | belum dimulai | |
| 5 | Peran dan izin | belum dimulai | |
| 6 | REST API dengan autentikasi JWT | belum dimulai | |
| 7 | Dashboard Bootstrap 5 multibahasa | belum dimulai | |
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

### Fase 1 — Analisis struktur yang ada (diblokir)

- Tidak ada `models.py`, `views.py`, `urls.py`, template, static file, API,
  atau migrasi untuk dianalisis.
- Tidak ada konvensi folder yang bisa diikuti.
- Dibutuhkan: unggahan proyek yang sudah ada, atau persetujuan atas struktur usulan.

## Verifikasi commit dokumentasi ini

- Perubahan hanya berupa file Markdown di `docs/`.
- Tidak ada kode, konfigurasi, atau file biner yang berubah.
- Tidak ada test yang dijalankan karena belum ada kode. Pemeriksaan yang dilakukan:
  file ada, struktur Markdown dan tabel valid, dan tidak ada nilai rahasia di dokumen.
- Perintah Django (`check`, `makemigrations --check`, `makemessages`, `compilemessages`,
  `test`) belum dapat dijalankan karena proyek belum ada.

## Langkah berikutnya

1. Menunggu keputusan pemilik: unggah proyek yang ada, atau setujui struktur usulan.
2. Setelah itu: Phase 1 (jika ada proyek) atau Phase 2 (jika kerangka baru disetujui).
