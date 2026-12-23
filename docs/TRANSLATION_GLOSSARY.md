# TRANSLATION_GLOSSARY — SMEC

Glosarium terminologi untuk seluruh antarmuka SMEC.

**Penting:**
- Kolom **Tetun INL** adalah usulan dari pengembang, **belum divalidasi** oleh penutur asli
  atau oleh Instituto Nacional de Linguística (INL). Dokumen ini **tidak** menyatakan
  sertifikasi INL.
- Entri yang ditandai **⚠** harus ditinjau penutur asli Tetun sebelum rilis.
- Istilah teknis yang sudah umum dibiarkan dalam bentuk aslinya (misalnya `kWh`, `PDF`,
  `Excel`, `Sensor`, `Dashboard`, `Telegram`, `WebSocket`).
- Bahasa sumber untuk identifier pesan adalah **English**.

| Tetun INL | Bahasa Indonesia | English | Português |
|-----------|------------------|---------|-----------|
| Painel ⚠ | Dasbor | Dashboard | Painel |
| Enerjia ⚠ | Energi | Energy | Energia |
| Eletrisidade ⚠ | Listrik | Electricity | Eletricidade |
| Monitorizasaun ⚠ | Pemantauan | Monitoring | Monitorização |
| Kontrolu ⚠ | Kontrol | Control | Controlo |
| Makina ⚠ | Mesin | Machine | Máquina |
| Aparellu ⚠ | Perangkat | Device | Dispositivo |
| Sensor | Sensor | Sensor | Sensor |
| Lokalizasaun ⚠ | Lokasi | Location | Localização |
| Prédiu ⚠ | Gedung | Building | Edifício |
| Uza-na'in ⚠ | Pengguna | User | Utilizador |
| Papél ⚠ | Peran | Role | Função |
| Administradór ⚠ | Administrator | Administrator | Administrador |
| Jerente ⚠ | Manajer | Manager | Gestor |
| Teknisiu ⚠ | Teknisi | Technician | Técnico |
| Operadór ⚠ | Operator | Operator | Operador |
| Tama sistema ⚠ | Masuk | Log in | Iniciar sessão |
| Sai sistema ⚠ | Keluar | Log out | Terminar sessão |
| Rejistu ⚠ | Daftar | Register | Registar |
| Pasaword ⚠ | Kata sandi | Password | Palavra-passe |
| Verifikasaun email ⚠ | Verifikasi email | Email verification | Verificação de email |
| Reset pasaword ⚠ | Atur ulang kata sandi | Reset password | Redefinir palavra-passe |
| Konfigurasaun ⚠ | Pengaturan | Settings | Definições |
| Lian ⚠ | Bahasa | Language | Idioma |
| Notifikasaun ⚠ | Notifikasi | Notification | Notificação |
| Alerta ⚠ | Peringatan | Alert | Alerta |
| Anomalia ⚠ | Anomali | Anomaly | Anomalia |
| Previsaun ⚠ | Prediksi | Forecast | Previsão |
| Manutensaun ⚠ | Pemeliharaan | Maintenance | Manutenção |
| Relatóriu ⚠ | Laporan | Report | Relatório |
| Esporta ⚠ | Ekspor | Export | Exportar |
| PDF | PDF | PDF | PDF |
| Excel | Excel | Excel | Excel |
| Salva ⚠ | Simpan | Save | Guardar |
| Hasai ⚠ | Hapus | Delete | Eliminar |
| Edita ⚠ | Ubah | Edit | Editar |
| Kansela ⚠ | Batal | Cancel | Cancelar |
| Buka ⚠ | Cari | Search | Pesquisar |
| Filtru ⚠ | Saring | Filter | Filtrar |
| Estadu ⚠ | Status | Status | Estado |
| kWh | kWh | kWh | kWh |
| Konsumu ⚠ | Konsumsi | Consumption | Consumo |
| Leitura sensor ⚠ | Pembacaan sensor | Sensor reading | Leitura do sensor |
| Zona oras ⚠ | Zona waktu | Time zone | Fuso horário |
| Xave API aparellu ⚠ | Kunci API perangkat | Device API key | Chave de API do dispositivo |
| Permisaun ⚠ | Izin | Permission | Permissão |
| La autorizadu ⚠ | Tidak diizinkan | Unauthorized | Não autorizado |
| Ordem servisu ⚠ | Perintah kerja | Work order | Ordem de trabalho |
| Notifikasaun Telegram ⚠ | Notifikasi Telegram | Telegram notification | Notificação do Telegram |
| Tempu real ⚠ | Waktu nyata | Real-time | Tempo real |
| Rezumu ⚠ | Ikhtisar | Overview | Visão geral |
| Bemvindu ⚠ | Selamat datang | Welcome | Bem-vindo(a) |
| Hili lian ⚠ | Pilih bahasa | Select language | Selecionar idioma |
| Taka ⚠ | Tutup | Close | Fechar |
| Varanda ⚠ | Beranda | Home | Início |
| Troka pasaword ⚠ | Ubah kata sandi | Change password | Alterar palavra-passe |
| Salva ⚠ | Simpan | Save | Guardar |
| Prinsipál ⚠ | Utama | Main | Principal |
| Logu SMEC ⚠ | Logo SMEC | SMEC logo | Logótipo SMEC |

## Aturan penerjemahan

1. Gunakan istilah yang sama di seluruh modul. Jangan mencampur sinonim dalam satu bahasa.
2. Dalam kalimat Tetun, hindari kata Indonesia, Inggris, atau Portugis yang sebenarnya
   punya padanan Tetun, kecuali istilah teknis yang sudah umum.
3. Jangan menerjemahkan nama field, nama tabel, nama endpoint API, atau kode error mesin.
4. Pesan dengan variabel memakai `blocktranslate` (template) atau `gettext` dengan
   placeholder bernama, bukan penggabungan string.
5. Bentuk jamak mengikuti aturan plural masing-masing bahasa dan ditinjau secara terpisah.

## Istilah yang perlu ditinjau penutur asli

- `Painel` dan `Dasbor`: pilih satu untuk antarmuka Tetun.
- `Makina` atau `Mákina`: ejaan sesuai INL.
- `Uza-na'in` untuk "pengguna": konfirmasi bentuk yang dipakai dalam dokumen resmi.
- `Lian` untuk "bahasa": konfirmasi dengan INL.
- `Tama sistema` / `Sai sistema`: konfirmasi frasa resmi untuk log in / log out.
- Semua entri Tetun yang ditandai ⚠.

## Status

- Versi: 0.1 (draf awal, belum ditinjau)
- Sumber: disusun oleh pengembang; belum divalidasi penutur asli atau INL.
