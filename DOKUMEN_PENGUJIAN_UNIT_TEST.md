# Dokumen Hasil Pengujian Unit Testing - Web SmartCut System

**Tanggal Pengujian:** 24 November 2026  
**Target Milestone:** Milestone 100% (Selesai Penuh 17/17 Use Case)  
**Framework Pengujian:** Python `unittest` standard test runner  
**Lokasi Berkas Pengujian:** `backend/test_unit.py`  
**Hasil Keseluruhan:** 14 Kasus Uji (100% LULUS / PASS, 0 Galat, 0 Gagal)  
**Waktu Eksekusi:** 4.310 detik  

---

## 1. Matriks Keterlacakan Use Case terhadap Kasus Uji Unit

| No | Nama Kasus Uji (`test_name`) | Target Fungsi / Endpoint | Use Case Terkait | Status |
| :---: | :--- | :--- | :---: | :---: |
| 1 | `test_enkripsi_dan_verifikasi_sandi` | `enkripsi_sandi()`, `cek_kecocokan_sandi()` | UC-01, UC-02 | LULUS |
| 2 | `test_pembuatan_dan_pembacaan_token_jwt` | `buat_token_sesi()`, `verifikasi_token_sesi()` | UC-02 | LULUS |
| 3 | `test_login_user_dinonaktifkan_ditolak` | `POST /api/auth/login` | UC-02, UC-12 | LULUS |
| 4 | `test_validasi_tautan_youtube_resmi_dan_pendek` | `validasi_tautan_youtube()` | UC-03 | LULUS |
| 5 | `test_format_waktu_menit_dan_jam` | `format_waktu()` | UC-04, UC-05 | LULUS |
| 6 | `test_perhitungan_rentang_segmen_klip` | `hitung_segmen_ramai()` | UC-04, UC-07, UC-08 | LULUS |
| 7 | `test_hak_akses_admin_berhasil` | `cek_hak_akses_admin()`, `GET /api/admin/stats` | UC-09, UC-10 | LULUS |
| 8 | `test_hak_akses_bukan_admin_ditolak` | Middleware otorisasi admin | UC-09, UC-10, UC-11 | LULUS |
| 9 | `test_perubahan_status_akun_ke_premium` | `perbarui_status_pengguna()`, `perbarui_kuota_pengguna()` | UC-11, UC-12 | LULUS |
| 10 | `test_transaksi_admin_midtrans_dan_filter` | `GET /api/admin/transactions`, `ambil_daftar_transaksi_admin()` | UC-06, UC-13 | LULUS |
| 11 | `test_audit_klip_admin` | `GET /api/admin/clips`, `ambil_daftar_klip_admin()` | UC-14 | LULUS |
| 12 | `test_pengaturan_sistem_harga_dan_kuota` | `GET/POST /api/admin/config/settings`, `perbarui_pengaturan_sistem()` | UC-16, UC-17 | LULUS |
| 13 | `test_integrasi_midtrans_snap_dan_webhook` | `POST /api/transactions/create-snap`, `POST /api/transactions/midtrans-webhook` | UC-06, UC-13, UC-16 | LULUS |
| 14 | `test_manajemen_penyimpanan_server_dan_purge` | `GET /api/admin/storage/info`, `POST /api/admin/storage/purge` | UC-15 | LULUS |

---

## 2. Rincian Kasus Uji Unit

### UT-01: `test_enkripsi_dan_verifikasi_sandi`
- **Tujuan:** Memastikan kata sandi pengguna di-hash secara aman menggunakan algoritma bcrypt berkekuatan tinggi dan tidak disimpan dalam bentuk teks polos (plain text).
- **Masukan Uji:** Kata sandi `"Rahasia12345"`
- **Kondisi Ekspektasi:** Hash yang dihasilkan tidak sama dengan teks asli, `cek_kecocokan_sandi` mengembalikan `True` untuk kata sandi benar, dan mengembalikan `False` untuk kata sandi yang salah.
- **Hasil Aktual:** Hash bcrypt valid berawalan `$2b$`, pencocokan presisi 100%. Status: **LULUS**.

### UT-02: `test_pembuatan_dan_pembacaan_token_jwt`
- **Tujuan:** Memvalidasi payload JSON Web Token (JWT) yang dibuat oleh backend saat autentikasi.
- **Masukan Uji:** `id_pengguna=7`, `email="uji@itk.ac.id"`, `status_akun="Free"`
- **Kondisi Ekspektasi:** Payload token hasil dekripsi memuat klaim `sub="7"`, `email="uji@itk.ac.id"`, dan `role="Free"`.
- **Hasil Aktual:** Klaim JWT berhasil diverifikasi dengan algoritma HS256. Status: **LULUS**.

### UT-03: `test_login_user_dinonaktifkan_ditolak`
- **Tujuan:** Memastikan pengguna yang telah diblokir (`is_active=0` oleh admin) tidak dapat login ke sistem.
- **Masukan Uji:** Request `POST /api/auth/login` dengan kredensial akun `user_banned_uji@itk.ac.id`.
- **Kondisi Ekspektasi:** Server merespons dengan HTTP Status Code `403 Forbidden` dan pesan error akun dinonaktifkan.
- **Hasil Aktual:** HTTP 403 dikembalikan, login ditolak sesuai aturan otorisasi. Status: **LULUS**.

### UT-04: `test_validasi_tautan_youtube_resmi_dan_pendek`
- **Tujuan:** Menguji parser regex URL YouTube untuk mengenali format standar (`youtube.com/watch?v=...`), format pendek (`youtu.be/...`), dan menolak URL selain domain YouTube.
- **Masukan Uji:**
  1. `https://www.youtube.com/watch?v=qxABp0pjntU`
  2. `https://youtu.be/K-iDtHzEzu8`
  3. `https://example.com/video.mp4`
- **Kondisi Ekspektasi:** URL 1 mengembalikan `valid=True` & ID `qxABp0pjntU`; URL 2 mengembalikan `valid=True` & ID `K-iDtHzEzu8`; URL 3 mengembalikan `valid=False`.
- **Hasil Aktual:** Seluruh pola berhasil dipilah dengan benar. Status: **LULUS**.

### UT-05: `test_format_waktu_menit_dan_jam`
- **Tujuan:** Memvalidasi fungsi utilitas konversi detik ke format `MM:SS` atau `HH:MM:SS`.
- **Masukan Uji:** Detik: `45`, `125`, `3661`.
- **Kondisi Ekspektasi:** Berturut-turut menghasilkan `"00:45"`, `"02:05"`, dan `"01:01:01"`.
- **Hasil Aktual:** Format string waktu sesuai standar pemutar video. Status: **LULUS**.

### UT-06: `test_perhitungan_rentang_segmen_klip`
- **Tujuan:** Memverifikasi kalkulasi otomatis segmen video teramai (peak moment) agar durasi klip berada pada rentang yang diizinkan (30 hingga 60 detik).
- **Masukan Uji:** Durasi total video 600 detik (10 menit).
- **Kondisi Ekspektasi:** Durasi klip $30 \le \text{durasi} \le 60$ detik, dan waktu awal/akhir tidak melampaui durasi video.
- **Hasil Aktual:** `clip_duration=60`, `start_sec` dan `end_sec` berada dalam rentang valid. Status: **LULUS**.

### UT-07: `test_hak_akses_admin_berhasil`
- **Tujuan:** Memastikan akun dengan role `admin` diizinkan mengakses endpoint proteksi administratif (`/api/admin/*`).
- **Masukan Uji:** Request `GET /api/admin/stats` dengan Bearer token admin resmi.
- **Kondisi Ekspektasi:** HTTP Status Code `200 OK` dan mengembalikan kamus statistik operasional.
- **Hasil Aktual:** HTTP 200 dengan payload statistik lengkap (total pengguna, pengguna aktif, MRR). Status: **LULUS**.

### UT-08: `test_hak_akses_bukan_admin_ditolak`
- **Tujuan:** Mencegah eskalasi hak akses (privilege escalation) dari akun `user` biasa ke endpoint admin.
- **Masukan Uji:** Request `GET /api/admin/stats` menggunakan Bearer token pengguna biasa.
- **Kondisi Ekspektasi:** HTTP Status Code `403 Forbidden` dengan pesan `"Akses ditolak. Endpoint ini khusus administrator."`
- **Hasil Aktual:** HTTP 403 dikembalikan dan pemanggilan ditolak. Status: **LULUS**.

### UT-09: `test_perubahan_status_akun_ke_premium`
- **Tujuan:** Memvalidasi fungsi admin untuk mengubah status akun menjadi Premium (kuota otomatis diset 999), mengubah sisa kuota, dan mencegah penghapusan akun super-admin.
- **Masukan Uji:** Target pengguna biasa, diubah ke Premium dan kuota diubah ke 15.
- **Kondisi Ekspektasi:** Status berhasil diupdate, kuota terbarui, dan percobaan menghapus akun admin menghasilkan error HTTP 400.
- **Hasil Aktual:** Integritas data akun dan aturan proteksi admin terjaga 100%. Status: **LULUS**.

### UT-10: `test_transaksi_admin_midtrans_dan_filter`
- **Tujuan:** Menguji fungsionalitas UC-13 untuk mengambil daftar riwayat transaksi pembayaran langganan melalui Midtrans gateway.
- **Masukan Uji:** Request `GET /api/admin/transactions` oleh admin.
- **Kondisi Ekspektasi:** HTTP 200 OK dan mengembalikan daftar array objek transaksi dengan metadata pemesan.
- **Hasil Aktual:** Data riwayat transaksi berhasil disajikan lengkap. Status: **LULUS**.

### UT-11: `test_audit_klip_admin`
- **Tujuan:** Menguji fungsionalitas UC-14 untuk memantau rekam jejak pembuatan klip video seluruh pengguna beserta metrik waktu render FFmpeg.
- **Masukan Uji:** Request `GET /api/admin/clips` oleh admin.
- **Kondisi Ekspektasi:** HTTP 200 OK dan mengembalikan daftar array objek klip video beserta `execution_time_ms`.
- **Hasil Aktual:** Data riwayat klip dan durasi komputasi berhasil diambil. Status: **LULUS**.

### UT-12: `test_pengaturan_sistem_harga_dan_kuota`
- **Tujuan:** Menguji fungsionalitas UC-16 (Harga Langganan Dinamis) dan UC-17 (Batas Kuota Free Terpusat).
- **Masukan Uji:** Request `GET /api/admin/config/settings` dan update harga paket langganan ke Rp 45.000 melalui `POST /api/admin/config/settings`.
- **Kondisi Ekspektasi:** Konfigurasi tersimpan di tabel `system_configs` dan terefleksi pada data pembacaan berikutnya.
- **Hasil Aktual:** HTTP 200 OK, nilai `premium_price_idr` terbarui secara dinamis. Status: **LULUS**.

### UT-13: `test_integrasi_midtrans_snap_dan_webhook`
- **Tujuan:** Menguji alur lengkap integrasi Midtrans Snap Sandbox (UC-06), mulai dari pembuatan Snap Token (`pending`), penolakan signature webhook palsu (`403 Forbidden`), hingga verifikasi SHA-512 signature valid (`settlement` -> `success`) yang menaikkan akun pengguna ke `Premium`.
- **Masukan Uji:**
  1. `POST /api/transactions/create-snap` dengan metode `QRIS`.
  2. `POST /api/transactions/midtrans-webhook` dengan `signature_key` tidak valid.
  3. `POST /api/transactions/midtrans-webhook` dengan `signature_key = SHA512(order_id + status_code + gross_amount + ServerKey)`.
- **Kondisi Ekspektasi:** Token Snap berhasil dibuat dengan status `pending`; webhook dengan signature palsu ditolak dengan HTTP 403; webhook dengan signature SHA-512 asli diterima dengan HTTP 200, status transaksi berubah menjadi `success`, dan akun pengguna otomatis naik menjadi `Premium` (kuota 999).
- **Hasil Aktual:** Seluruh tahapan pembuatan Snap Token, validasi keamanan SHA-512, dan aktivasi akun Premium berjalan sesuai spesifikasi Midtrans. Status: **LULUS**.

### UT-14: `test_manajemen_penyimpanan_server_dan_purge`
- **Tujuan:** Menguji fungsionalitas UC-15 (Menghapus File Klip Video Lama di Server), baik pengambilan metrik partisi penyimpanan (`storage/clips` dan `storage/temp`) maupun eksekusi pembersihan file kedaluwarsa (*purge retention policy*).
- **Masukan Uji:** Request `GET /api/admin/storage/info` dan `POST /api/admin/storage/purge` dengan parameter `days_old=60` serta fungsi internal `bersihkan_file_klip_lama()`.
- **Kondisi Ekspektasi:** HTTP 200 OK dengan laporan ukuran byte tersimpan, kapasitas disk bebas, jumlah file terhapus, dan status `success=True`.
- **Hasil Aktual:** Metrik pembacaan storage presisi dan fungsi pembersihan file lama tereksekusi tanpa kesalahan. Status: **LULUS**.

---

## 3. Log Eksekusi Asli Runner
```text
test_audit_klip_admin (test_unit.PengujianUnitSmartCut.test_audit_klip_admin) ... ok
test_enkripsi_dan_verifikasi_sandi (test_unit.PengujianUnitSmartCut.test_enkripsi_dan_verifikasi_sandi) ... ok
test_format_waktu_menit_dan_jam (test_unit.PengujianUnitSmartCut.test_format_waktu_menit_dan_jam) ... ok
test_hak_akses_admin_berhasil (test_unit.PengujianUnitSmartCut.test_hak_akses_admin_berhasil) ... ok
test_hak_akses_bukan_admin_ditolak (test_unit.PengujianUnitSmartCut.test_hak_akses_bukan_admin_ditolak) ... ok
test_integrasi_midtrans_snap_dan_webhook (test_unit.PengujianUnitSmartCut.test_integrasi_midtrans_snap_dan_webhook) ... ok
test_login_user_dinonaktifkan_ditolak (test_unit.PengujianUnitSmartCut.test_login_user_dinonaktifkan_ditolak) ... ok
test_manajemen_penyimpanan_server_dan_purge (test_unit.PengujianUnitSmartCut.test_manajemen_penyimpanan_server_dan_purge) ... ok
test_pembuatan_dan_pembacaan_token_jwt (test_unit.PengujianUnitSmartCut.test_pembuatan_dan_pembacaan_token_jwt) ... ok
test_pengaturan_sistem_harga_dan_kuota (test_unit.PengujianUnitSmartCut.test_pengaturan_sistem_harga_dan_kuota) ... ok
test_perhitungan_rentang_segmen_klip (test_unit.PengujianUnitSmartCut.test_perhitungan_rentang_segmen_klip) ... ok
test_perubahan_status_akun_ke_premium (test_unit.PengujianUnitSmartCut.test_perubahan_status_akun_ke_premium) ... ok
test_transaksi_admin_midtrans_dan_filter (test_unit.PengujianUnitSmartCut.test_transaksi_admin_midtrans_dan_filter) ... ok
test_validasi_tautan_youtube_resmi_dan_pendek (test_unit.PengujianUnitSmartCut.test_validasi_tautan_youtube_resmi_dan_pendek) ... ok

----------------------------------------------------------------------
Ran 14 tests in 4.310s

OK
```
