# DATABASE_SCHEMA — SMEC

> **Status: sesuai implementasi (Phase 22).** Nama tabel mengikuti konvensi Django `<app>_<model>`
> (tanpa garis bawah di dalam nama model, misalnya `reports_exportjob`). `models.py` adalah sumber utama.
> Test `main/test_docs.py` memeriksa bahwa setiap tabel dan kolom yang tertulis di sini ada di model.

Database: MySQL 8.x dengan `utf8mb4` dan collation `utf8mb4_unicode_ci`.
Semua timestamp disimpan dalam UTC (`USE_TZ = True`) dan ditampilkan dalam `Asia/Dili`.
Nilai uang disimpan sebagai `DECIMAL` dalam USD.

Konvensi umum (berlaku untuk semua tabel):
- Primary key: `id` (BigAutoField)
- `created_at`, `updated_at` (timestamp)
- Penghapusan data penting memakai status, bukan `DELETE`, kecuali data sementara.
- Tidak ada teks antarmuka yang disimpan di database kecuali data yang diinput pengguna.
  Pesan sistem memakai kunci terjemahan.

## 1. Pengguna dan peran (`users`)

### `users_user` (custom user, turunan `AbstractUser`)

Pengaturan notifikasi (email, Telegram) ada di `notifications_notificationpreference`, bukan di sini.
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| username, email, password, first_name, last_name, is_active, is_staff, last_login | sesuai `AbstractUser` | |
| role | VARCHAR(20) | `administrator`, `manager`, `technician`, `operator` |
| preferred_language | VARCHAR(10), nullable | `tet`, `id`, `en`, `pt`; kosong = ikut cookie/default |

Tabel Allauth (`account_*`, `socialaccount_*`) dikelola oleh Allauth.

## 2. Lokasi dan gedung (`locations`)

### `locations_location`
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| name | VARCHAR(150) | |
| address | VARCHAR(255) | |
| timezone | VARCHAR(64) | Default `Asia/Dili` |
| is_active | BOOLEAN | |

### `locations_building`
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| location_id | FK → locations_location | |
| name | VARCHAR(150) | |
| code | VARCHAR(40), UNIQUE per lokasi | |

## 3. Mesin (`machines`)

### `machines_machine`
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| building_id | FK → locations_building | |
| name | VARCHAR(150) | |
| machine_type | VARCHAR(60) | |
| rated_power_kw | DECIMAL(10,2) | Daya terpasang |
| status | VARCHAR(20) | `running`, `idle`, `stopped`, `maintenance`, `fault` |
| installed_at | DATE, nullable | |

Relasi: `machines_machine` ↔ `users_user` (teknisi penanggung jawab) melalui
`machines_machine_technicians` (many-to-many).

## 4. Perangkat IoT dan sensor (`iot`)

### `iot_device`
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| machine_id | FK → machines_machine, NULL | Boleh kosong sebelum dipasang |
| serial_number | VARCHAR(100), UNIQUE | |
| device_type | VARCHAR(40) | Meter energi, gateway, simulator, dll. |
| protocol | VARCHAR(20) | Misalnya `http`, `mqtt`, `modbus` (diputuskan di Phase 10) |
| api_key_hash | VARCHAR(128) | Hanya hash; kunci asli tidak pernah disimpan |
| status | VARCHAR(20) | `online`, `offline`, `disabled` |
| last_seen_at | DATETIME, NULL | |

### `iot_sensor`
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| device_id | FK → iot_device | |
| sensor_type | VARCHAR(40) | `voltage`, `current`, `power`, `energy`, `temperature`, dll. |
| unit | VARCHAR(20) | `V`, `A`, `kW`, `kWh`, `°C` |
| calibration_offset | DECIMAL(12,4) | Default 0 |
| is_active | BOOLEAN | |

UNIQUE (`device_id`, `sensor_type`).

## 5. Data pengukuran (`monitoring`)

### `monitoring_reading`
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| sensor_id | FK → iot_sensor | |
| measured_at | DATETIME(6) | Waktu pengukuran di perangkat (UTC) |
| received_at | DATETIME(6) | Waktu server menerima |
| value | DECIMAL(16,4) | |
| quality | VARCHAR(10) | `good`, `suspect`, `bad` |

- Indeks: (`sensor_id`, `measured_at`). Tabel ini akan tumbuh besar; kebijakan
  retensi dan agregasi per jam/hari ditentukan di Phase 15.
- UNIQUE (`sensor_id`, `measured_at`) untuk mencegah duplikasi saat perangkat mengirim ulang.

### `monitoring_energysummary`
Agregasi per mesin per periode (dihitung di Phase 15 agar dashboard cepat).

| Kolom | Tipe | Keterangan |
|-------|------|------------|
| machine_id | FK → machines_machine | |
| period_type | VARCHAR(10) | `hour`, `day`, `month` |
| period_start | DATETIME | |
| energy_kwh | DECIMAL(14,4) | Konsumsi dalam periode |
| cumulative_kwh | DECIMAL(16,4) | Nilai kumulatif meter pada akhir periode |
| cost_usd | DECIMAL(14,4) | Tarif diambil dari konfigurasi |

UNIQUE (`machine_id`, `period_type`, `period_start`).

## 6. AI: anomali dan prediksi (`ai`)

### `ai_anomaly`
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| sensor_id | FK → iot_sensor, NULL | |
| machine_id | FK → machines_machine, NULL | |
| detected_at | DATETIME | |
| score | DECIMAL(8,4) | |
| reason_key | VARCHAR(80) | Kunci terjemahan untuk penjelasan |
| status | VARCHAR(20) | `open`, `acknowledged`, `resolved`, `false_positive` |

### `ai_forecast`
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| machine_id | FK → machines_machine | |
| target_start | DATETIME | |
| target_end | DATETIME | |
| predicted_kwh | DECIMAL(14,4) | |
| model_version | VARCHAR(40) | |
| created_at | DATETIME | |

## 7. Notifikasi (`notifications`)

### `notifications_notification`
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| recipient_id | FK → users_user | |
| channel | VARCHAR(20) | `in_app`, `email`, `telegram` |
| title_key | VARCHAR(80) | Kunci terjemahan |
| message_params | JSON | Parameter untuk pesan terjemahan |
| language | VARCHAR(10) | Bahasa saat dikirim |
| sent_at | DATETIME, NULL | |
| read_at | DATETIME, NULL | |
| status | VARCHAR(20) | `pending`, `sent`, `failed` |
| attempts | SMALLINT | Jumlah percobaan kirim (email dan Telegram) |
| last_error | VARCHAR(255) | Galat terakhir; tidak pernah berisi token bot |

### `notifications_notificationpreference`
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| user_id | FK → users_user, UNIQUE | |
| email_enabled | BOOLEAN | Default false |
| telegram_enabled | BOOLEAN | Default false |
| telegram_chat_id | VARCHAR(20) | Angka, boleh negatif (grup) |

## 8. Pemeliharaan dan kontrol (`maintenance`, `control`)

### `maintenance_workorder`
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| machine_id | FK → machines_machine | |
| assigned_to_id | FK → users_user, NULL | Teknisi |
| created_by_id | FK → users_user | |
| title | VARCHAR(150) | |
| description | TEXT | |
| priority | VARCHAR(10) | `low`, `medium`, `high`, `critical` |
| status | VARCHAR(20) | `open`, `in_progress`, `done`, `cancelled` |
| scheduled_at | DATETIME, NULL | |
| completed_at | DATETIME, NULL | |
| created_at, updated_at | DATETIME | |

### `control_controlcommand`
Perintah kontrol hanya untuk simulasi dan peralatan yang diotorisasi.

| Kolom | Tipe | Keterangan |
|-------|------|------------|
| device_id | FK → iot_device | |
| requested_by_id | FK → users_user | |
| command | VARCHAR(40) | Daftar perintah yang diizinkan, ditentukan di Phase 18 |
| payload | JSON | |
| status | VARCHAR(20) | `requested`, `approved`, `sent`, `acknowledged`, `failed`, `rejected` |
| machine_id | FK → machines_machine | Mesin saat diminta |
| reason | VARCHAR(255) | Alasan permintaan |
| result_code | VARCHAR(20) | `ok`, `not_allowed`, `disabled`, `wrong_state`, `rejected` |
| requested_at | DATETIME | |
| decided_by_id | FK → users_user, NULL | Penyetuju (berbeda dari pengaju) |
| decided_at | DATETIME, NULL | |
| executed_at | DATETIME, NULL | |

Tambahan di `iot_device`: `control_allowed` (BOOLEAN, default false). Hanya administrator yang bisa mengubahnya.

## 9. Laporan (`reports`)

### `reports_exportjob`
| Kolom | Tipe | Keterangan |
|-------|------|------------|
| requested_by_id | FK → users_user | |
| report_type | VARCHAR(40) | |
| file_format | VARCHAR(10) | `pdf`, `xlsx` |
| language | VARCHAR(10) | Bahasa laporan |
| parameters | JSON | Rentang tanggal, lokasi, filter |
| status | VARCHAR(20) | `queued`, `running`, `done`, `failed` |
| file_path | VARCHAR(255), NULL | Lokasi file yang dihasilkan, relatif terhadap `REPORTS_ROOT`. Kosong setelah dihapus. |
| error_message | VARCHAR(255) | Nama jenis galat saja; detail ada di log |
| created_at | DATETIME | |
| finished_at | DATETIME, NULL | |

## Hubungan utama

```
locations_location 1─n locations_building 1─n machines_machine
machines_machine 1─n iot_device (nullable) 1─n iot_sensor 1─n monitoring_reading
machines_machine 1─n monitoring_energysummary
machines_machine 1─n ai_anomaly, ai_forecast
machines_machine 1─n maintenance_workorder
users_user 1─n notifications_notification, maintenance_workorder, control_controlcommand
```

## Keputusan yang sudah dibuat dan yang masih terbuka

1. **Partisi `monitoring_reading` berdasarkan bulan: tidak dipakai.** Pembacaan mentah dihapus sesuai `READING_RETENTION_DAYS` oleh `purge_readings` (Phase 15). Total per jam tetap disimpan di `monitoring_energysummary`.
2. **Tarif listrik: masih global** (`ENERGY_TARIFF_USD_PER_KWH`). Tarif per lokasi belum dibuat.
3. **Kunci API perangkat: per perangkat** (Phase 10). Gateway yang melayani banyak perangkat belum punya kunci sendiri.
