# PHASE1_ANALYSIS — analisis proyek yang diunggah (sebagian)

Tanggal: 2026-12-23
Status: **sebagian**. Hanya empat template dan pohon folder yang tersedia.

## 1. Sumber yang tersedia

| Sumber | Isi |
|--------|-----|
| `templates/main/layout.html` | Layout utama |
| `templates/main/navbar.html` | Navigasi, pemilihan peran berdasarkan grup |
| `templates/main/adm.html` | Menu untuk grup `admin` |
| `templates/home/home.html` | Halaman beranda |
| Pohon folder (109 folder, 420 file) | Struktur aplikasi, static, template, media, dan dump database |

**Belum tersedia:** `sjdf/settings.py`, `sjdf/urls.py`, semua `models.py`, `views.py`,
`urls.py`, `forms.py`, isi migrasi, `report/api/*.py`, `requirements`, dan `README.md`.
Karena itu nama URL, model, dan konfigurasi bahasa/database belum bisa diverifikasi.

## 2. Identitas proyek

- Nama folder lokal: `sjdf`. Judul dan brand di template: **CSMA** dan **SI-ECSMA**
  (Sistema Informasaun Eskola Colégio São Miguel Arcanjo).
- Ini adalah **sistem informasi sekolah**: siswa (`estudante`), dosen (`docente`),
  disiplin, internship, dan staf. Spesifikasi di `PROJECT_CONTEXT.md` menjelaskan sistem
  **pemantauan energi**. Keduanya berbeda. Lihat §6.
- Bahasa antarmuka: Tetun dan Portugis, dengan sebagian teks Inggris.

## 3. Struktur aplikasi (dari pohon)

| Aplikasi | Isi yang terlihat | Catatan |
|----------|-------------------|---------|
| `sjdf` | settings, urls, asgi, wsgi | Konfigurasi utama (belum dibaca) |
| `main` | templates `home/` dan `main/`, static `main/`, `views.py` | Tidak ada `models.py` |
| `colocar` | models, views, admin | Belum ada migrasi |
| `config` | models, views, utils, user_utils, decorators | Migrasi kosong |
| `custom` | models, views, urls, templates `custom/` (dropdown) | Migrasi 0001–0002 |
| `funsionario` | models, forms, views, urls, templates | Migrasi 0001–0008 |
| `kolokasaun` | models, views (`kol_m`, `kol_v1`, `kol_v2`), urls, templates | Migrasi 0001–0003; file `froms.py` (kemungkinan typo dari `forms.py`) |
| `report` | `api/` (urls, views), `views/` (view_1, view_2), templates `chart/` dan `report/` | Ada API di sini, bukan `api.py` di root |
| `users` | models, forms, auth_utils, decorators, views, urls, templates `auth/` dan `users/` | Autentikasi kustom, belum Allauth |

Tidak ada folder `locale/`. Tidak ada `api.py` di root, dan tidak ada Django REST Framework
yang terlihat dari pohon.

## 4. Layout dan navigasi (dari template)

### 4.1 Versi frontend
- **Bootstrap 4** (`data-toggle`, `ml-auto`, `dropdown-item`). Spesifikasi mewajibkan
  **Bootstrap 5** (`data-bs-*`, `me-auto`, `ms-auto`). Ini perlu keputusan (§6).
- Ikon memakai **Font Awesome 4**, DataTables 4, jQuery.
- Semua path static sesuai pohon: `main/css/…`, `main/js/…`, `main/font-awesome/…`,
  `main/notif/…`.

### 4.2 Temuan pada layout.html dan home.html
1. `<html lang="en">` tetap English. Seharusnya mengikuti bahasa aktif (Tetun default).
2. Judul halaman `CSMA - {{ title }}` belum diterjemahkan.
3. Kelas pesan `alert-{{ message.tags }}`: tag `error` menghasilkan `alert-error`, yang
   tidak ada di Bootstrap. Perlu dipetakan ke `danger`.
4. Teks hardcoded di footer ("Developed by: INFO19", "SI-ECSMA") dan di home
   ("BEMVINDU MAI", "SISTEMA INFORMASAUN ECSMA", "Eskola Colégio São Miguel Arcanjo").
5. **home.html memiliki tag penutup salah**: `<h3 align="center">BEMVINDU MAI<h3>` dan
   `<h3 align="center">SISTEMA INFORMASAUN ECSMA<h3>`. Penutupnya harus `</h3>`.
6. `table-responsive.css` dan `dataTables.bootstrap4.min.css` dimuat di `<body>`. Ini
   berfungsi, tetapi sebaiknya dipindah ke `<head>`.
7. Favicon memanggil `main/images/favicon.ico`, sedangkan pohon hanya punya
   `main/images/favicon.png`. Kemungkinan 404.
8. Gambar `main/images/csma.jpg` dipakai di home, tetapi **tidak ada** di pohon
   (yang ada: `logo1.png`, `logo2.png`, `logo3.png`, `favicon.png`, `error_*.jpg`).

### 4.3 Temuan pada navbar.html dan adm.html
9. **Template yang dipanggil tetapi tidak ada**: `main/diretor.html` (grup `dir`),
   `main/fund.html` (grup `fund`), `main/xefe.html` (grup `chefe`). Pohon hanya punya
   `adm.html`, `staff.html`, `funsionario.html`, dan `prezident.html`. Dengan `DEBUG=True`,
   Django akan error untuk peran tersebut. Dengan `DEBUG=False`, navbar akan kosong.
10. `prezident.html` dan `funsionario.html` ada, tetapi tidak dipanggil dari navbar.
11. Peran ditentukan dari `user.groups.all.0.name`, yaitu **grup pertama saja**. Pengguna
    dengan lebih dari satu grup akan dinilai berdasarkan urutan grup.
12. Toggler navbar memakai `data-target="#navbarToggle"`. Div `collapse` dengan id itu
    hanya ada di `adm.html` dan template peran lain, sehingga pengguna anonim tidak
    punya menu yang bisa dibuka.
13. Notifikasi JS untuk `estudante` dan `docente` dimuat di layout, tetapi grup itu
    tidak muncul di navbar (navbar memakai `admin`, `staff`, `dir`, `fund`, `chefe`).
    Perlu dicocokkan dengan data grup yang sebenarnya.
14. Teks menu campur bahasa: "VARANDA", "PERFIL ESCOLA", "DISCIPLINAS", "PROFESSORES",
    "UTILISADORES", "Konta", "Troka Senha", "Sair". Semuanya perlu `{% translate %}`.
15. Nama URL yang dipakai (belum bisa diverifikasi tanpa `urls.py`): `home`, `per-es-dash`,
    `disc-dash`, `professor-dash`, `avalia-dash`, `avalia-al-dash`, `u-list`,
    `user-account`, `user-change-password`, `logout`.

## 5. Data sensitif (jangan di-commit)

Repo `Odoly23/SMEC` bersifat **publik**. Berkas berikut tidak boleh masuk repo:

| Berkas/folder | Alasan |
|---------------|--------|
| `db.sqlite3`, `db_sjdf.sql`, `sjdf.sql` | Dump database berisi data pengguna |
| `media/` (termasuk `media/funsionario_data/`) | Foto pribadi; nama folder memuat nomor identitas seperti `S12345`, `F12345`. Ini data pribadi |
| `__pycache__/`, `*.pyc` | Artefak build, sudah dicakup `.gitignore` |
| `.env` | Kredensial (sudah dicakup `.gitignore`) |

Catatan: `.gitignore` di repo sudah mengabaikan `.env`, `*.sql`, `db.sqlite3`, `media/`,
dan `__pycache__/`.

## 6. Ketidaksesuaian dengan spesifikasi

| Topik | Spesifikasi | Proyek yang diunggah |
|-------|-------------|----------------------|
| Domain | Pemantauan energi, IoT, AI | Sistem sekolah |
| Frontend | Bootstrap 5 | Bootstrap 4 |
| Peran | administrator, manager, technician, operator | admin, staff, dir, fund, chefe, estudante, docente |
| i18n | Django i18n, `locale/` | Teks hardcoded, belum ada `locale/` |
| API | DRF + Simple JWT | Ada `report/api/`, belum jelas memakai DRF |
| Autentikasi | Django Allauth | `users/` kustom |

## 7. Yang diperlukan untuk melanjutkan Phase 1

1. **Keputusan target**: (a) proyek sekolah ini sebagai basis dan modul energi ditambahkan,
   (b) proyek energi baru (repo contoh saat ini diganti), atau (c) dua proyek dipisah.
2. **Keputusan Bootstrap**: tetap Bootstrap 4, atau migrasi ke Bootstrap 5 sesuai spesifikasi.
3. **Berkas yang dibutuhkan** (teks, tanpa database dan media):
   - `sjdf/settings.py`, `sjdf/urls.py`
   - `main/views.py`, `users/urls.py`, `users/models.py`, `users/views.py`
   - `funsionario/models.py`, `kolokasaun/models.py`, `config/models.py`, `custom/models.py`, `colocar/models.py`
   - `report/api/urls.py`, `report/api/views.py`
   - `requirements.txt` (atau hasil `pip freeze`)
   - Template yang hilang: `diretor.html`, `fund.html`, `xefe.html`, atau konfirmasi tidak dipakai.
4. **Persetujuan struktur**: mengadopsi susunan aplikasi di §3 ke repo, termasuk nama
   aplikasi `colocar`, `config`, `custom`, `funsionario`, `kolokasaun`, `main`, `report`,
   `users`, dan `sjdf`. Ini perubahan struktur, sehingga memerlukan persetujuan sesuai
   spesifikasi bagian 2.

## 8. Catatan tentang repo contoh

Berkas di `smec/`, `core/`, `accounts/`, `templates/`, dan `static/` pada commit
sebelumnya adalah **contoh**. Berkas itu tidak mewakili proyek Anda dan dapat diganti.
