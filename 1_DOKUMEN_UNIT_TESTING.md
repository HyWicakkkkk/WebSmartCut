# DOKUMEN LAPORAN PENGUJIAN UNIT (UNIT TESTING)
## Sistem Informasi Web SmartCut

- **Tanggal Pengujian:** 5 Desember 2026
- **Penyusun / Basis Dokumen Acuan:**
  1. *Software Requirements Specification (SRS) For Web SmartCut Version 1.0* (FR-01 s.d. FR-13, NFR-01 s.d. NFR-06, Bab 1.3 & Bab 6.1–6.17)
  2. *Software Design Document (SDD) For Web SmartCut* (Proses 1.0 s.d. 5.0)
  3. *Use Case Diagram (`USECASE BENAR MENURUTKU.drawio.pdf`)* & *Use Case Description Revisi Final* (UC-01 s.d. UC-17)
- **Framework Pengujian:** Python `unittest` & `unittest.mock`
- **Berkas Skrip Uji:**
  - `backend/test_unit.py` (14 kasus uji fungsi dasar internal)
  - `backend/test_spesifikasi_lengkap.py` (19 kasus uji kepatuhan spesifikasi dokumen & hak akses aktor)
- **Prinsip Audit:** Kode sumber aplikasi (`backend/main.py` dan `frontend/src/App.jsx`) **tidak diubah** selama pengujian agar setiap ketidaksesuaian terhadap dokumen kesepakatan terekam secara objektif.

---

## 1. Ringkasan Eksekutif Hasil Unit Testing

| Rangkaian Skrip Uji | Jumlah Unit Test | Lulus (`PASS`) | Gagal (`FAIL`) | Waktu Eksekusi | Persentase Lulus |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `backend/test_unit.py` (Fungsi Dasar) | 14 | 14 | 0 | 7,640 detik | 100,00% |
| `backend/test_spesifikasi_lengkap.py` (Audit Spesifikasi SRS/UC) | 19 | 11 | 8 | 8,110 detik | 57,89% |
| **Total Keseluruhan Unit Testing** | **33** | **25** | **8** | **15,750 detik** | **75,76%** |

---

## 2. Daftar Lengkap 33 Kasus Uji Unit dan Hasil Eksekusi

### Bagian A: Pengujian Unit Fungsi Internal Dasar (`backend/test_unit.py`)

| Kode UT | Nama Metode Uji | Unit / Fungsi yang Diuji | Acuan Dokumen | Hasil Ekspektasi | Hasil Aktual | Status |
| :---: | :--- | :--- | :---: | :--- | :--- | :---: |
| UT-01 | `test_enkripsi_dan_verifikasi_sandi` | `enkripsi_sandi()`, `cek_kecocokan_sandi()` | FR-02, UC-01, UC-02 | Hash `bcrypt` berawalan `$2b$`, cocok untuk sandi benar, tolak sandi salah | Sesuai ekspektasi (`True` / `False` akurat) | **PASS** |
| UT-02 | `test_pembuatan_dan_pembacaan_token_jwt` | `buat_token_sesi()`, `verifikasi_token_sesi()` | FR-02, UC-02 | Klaim `sub`, `email`, `role`, `account_status`, dan signature HS256 valid | Klaim terdekripsi akurat | **PASS** |
| UT-03 | `test_login_user_dinonaktifkan_ditolak` | `POST /api/auth/login` | UC-02, UC-12 | Akun `is_active = 0` ditolak login dengan `HTTP 403` | Mengembalikan `HTTP 403 Forbidden` | **PASS** |
| UT-04 | `test_validasi_tautan_youtube_resmi_dan_pendek` | `validasi_tautan_youtube()` | FR-03, UC-03 | Menerima `youtube.com/watch?v=` dan `youtu.be/`, menolak domain lain | Ekstraksi ID 11 karakter tepat | **PASS** |
| UT-05 | `test_format_waktu_menit_dan_jam` | `format_waktu()` | UC-04 | Detik `45` -> `00:45`, `125` -> `02:05`, `3661` -> `01:01:01` | String waktu sesuai | **PASS** |
| UT-06 | `test_perhitungan_rentang_segmen_klip` | `hitung_segmen_ramai()` | FR-05, UC-04 | Durasi segmen berada pada rentang $30 \le d \le 60$ detik | Menghasilkan durasi dalam batas 30–60 detik | **PASS** |
| UT-07 | `test_hak_akses_admin_berhasil` | `cek_hak_akses_admin()`, `GET /api/admin/stats` | FR-12, UC-09 | Token `role='admin'` diizinkan mengakses statistik (`HTTP 200`) | Mengembalikan payload statistik `HTTP 200` | **PASS** |
| UT-08 | `test_hak_akses_bukan_admin_ditolak` | `cek_hak_akses_admin()` | FR-12, UC-09..UC-17 | Token `role='user'` ditolak mengakses `/api/admin/*` (`HTTP 403`) | Mengembalikan `HTTP 403 Forbidden` | **PASS** |
| UT-09 | `test_perubahan_status_akun_ke_premium` | `perbarui_status_pengguna()`, `hapus_data_pengguna()` | UC-11, UC-12 | Set Premium mengubah kuota ke `999`; hapus admin utama ditolak `HTTP 400` | Kuota berubah ke `999`; proteksi admin aktif | **PASS** |
| UT-10 | `test_transaksi_admin_midtrans_dan_filter` | `ambil_daftar_transaksi_admin()` | UC-13 | Mengembalikan daftar transaksi beserta filter status pembayaran | Mengembalikan array transaksi `HTTP 200` | **PASS** |
| UT-11 | `test_audit_klip_admin` | `ambil_daftar_klip_admin()` | UC-14 | Mengembalikan daftar klip pengguna beserta `execution_time_ms` | Mengembalikan array klip & durasi render | **PASS** |
| UT-12 | `test_pengaturan_sistem_harga_dan_kuota` | `ambil_pengaturan_sistem()`, `perbarui_pengaturan_sistem()` | UC-16, UC-17 | Nilai positif `premium_price_idr` tersimpan di `system_configs` | Nilai harga Rp 45.000 berhasil diperbarui | **PASS** |
| UT-13 | `test_integrasi_midtrans_snap_dan_webhook` | `buat_transaksi_midtrans_snap()`, `hitung_signature_midtrans()`, `selesaikan_pembayaran_midtrans()` | FR-10, FR-11, NFR-03, UC-06 | Signature SHA-512 palsu ditolak `HTTP 403`; signature valid mengaktifkan `Premium` (`kuota=999`) | `403` pada signature palsu; `200` & `Premium` pada signature valid | **PASS** |
| UT-14 | `test_manajemen_penyimpanan_server_dan_purge` | `ambil_info_penyimpanan_server()`, `bersihkan_file_klip_lama()` | FR-13, UC-15 | Menghitung kapasitas direktori `storage/clips` & menjalankan fungsi purge | Mengembalikan metrik byte disk & hasil purge | **PASS** |

---

### Bagian B: Pengujian Unit Kepatuhan Spesifikasi Dokumen & Hak Akses (`backend/test_spesifikasi_lengkap.py`)

| Kode UT | Nama Metode Uji | Aktor Diuji | Acuan Dokumen | Hasil Ekspektasi (Sesuai Dokumen) | Hasil Aktual pada Kode | Status |
| :---: | :--- | :---: | :---: | :--- | :--- | :---: |
| UT-15 | `test_uc01_registrasi_valid_otomatis_user_free` | `User Free` | FR-01, UC-01 | Akun baru berstatus `Free`, `role='user'`, `is_active=1`, kuota awal sesuai konfigurasi | `HTTP 201`, status `Free`, `is_active=1` | **PASS** |
| UT-16 | `test_uc01_registrasi_email_duplikat_dan_sandi_pendek_ditolak` | `User Free` | FR-01, UC-01 | Email duplikat & password 7 karakter (`< 8`) ditolak `HTTP 400` | Keduanya ditolak `HTTP 400` | **PASS** |
| UT-17 | `test_uc01_registrasi_nama_kosong_wajib_ditolak_sesuai_dokumen` | `User Free` | UC-01 Exc. 3.1 | Input `nama` kosong (`"   "`) wajib ditolak dengan `HTTP 400` | Sistem tetap menerima registrasi dengan `HTTP 201 Created` (`nama=""`) | **FAIL** |
| UT-18 | `test_uc02_login_valid_salah_sandi_dan_akun_banned` | Semua Aktor | FR-02, UC-02 | Login valid menerbitkan JWT 24 jam (`86400s`), sandi salah `401`, akun banned `403` | Durasi token `86400s`, `401`, dan `403` sesuai | **PASS** |
| UT-19 | `test_uc03_validasi_regex_url_youtube_dan_non_youtube` | `User Free`, `User Premium` | FR-03, UC-03 | Menerima URL `youtube.com`/`youtu.be`, menolak `tiktok.com` & `vimeo.com` (`400`) | Validasi regex & endpoint menolak non-YouTube | **PASS** |
| UT-20 | `test_uc04_user_free_kuota_habis_ditolak_402_upgrade` | `User Free` | FR-07, UC-04 Exc. 2.1 | `User Free` dengan `sisa_kuota == 0` ditolak (`HTTP 402`) dengan pesan Upgrade Premium | Ditolak `HTTP 402` beserta instruksi Upgrade | **PASS** |
| UT-21 | `test_uc04_user_free_wajib_pakai_watermark_dan_kuota_berkurang` | `User Free` | FR-07, FR-08, UC-04 | Klip `User Free` wajib `has_watermark = 1` dan `sisa_kuota` berkurang dari `2` ke `1` | `has_watermark = 1` dan `sisa_kuota = 1` | **PASS** |
| UT-22 | `test_uc07_uc08_user_free_dilarang_mendapat_subtitle_dan_terjemahan` | `User Free` | SRS 1.3, FR-09, UC-07, UC-08 | `User Free` **dilarang** menggunakan Auto Subtitle & Terjemahan (`tambah_subtitle=False`, `has_subtitle=0`, `subtitle_lang='orig'`) | `proses_klip_latar_belakang()` tetap mengeksekusi FFmpeg dengan `tambah_subtitle=True` dan menimpa DB menjadi `has_subtitle=1`, `subtitle_lang='id'` untuk `User Free` | **FAIL** |
| UT-23 | `test_uc04_uc07_uc08_user_premium_bebas_watermark_dan_bisa_subtitle_id` | `User Premium` | SRS 1.3, FR-08, FR-09, UC-07, UC-08 | `User Premium` bebas watermark (`has_watermark=0`), dapat Auto Subtitle (`has_subtitle=1`) & Terjemahan (`subtitle_lang='id'`) | `pakai_watermark=False`, `has_subtitle=1`, `subtitle_lang='id'` | **PASS** |
| UT-24 | `test_uc08_terjemah_tanpa_auto_subtitle_wajib_diabaikan` | `User Premium` | UC-08 Precond. & Exc. 1.1 | Jika `add_subtitle=False` namun `translate_id=True`, terjemahan tidak dijalankan (`subtitle_lang='orig'`) | `subtitle_lang` tetap berubah menjadi `'id'` meskipun `has_subtitle=0` | **FAIL** |
| UT-25 | `test_uc04_gagal_render_ffmpeg_tidak_boleh_mengurangi_kuota_user_free` | `User Free` | UC-04 Exc. 2.3/2.4 | Jika proses FFmpeg gagal (`Failed`), kuota `User Free` tidak berkurang (tetap `2`) | Kuota dikurangi di awal sebelum render dan tidak dikembalikan saat `Failed` (`sisa_kuota` menjadi `1`) | **FAIL** |
| UT-26 | `test_uc05_unduh_klip_tersedia_dan_klip_terhapus_404` | `User Free`, `User Premium` | UC-05 & Exc. 2.1 | File fisik tersedia -> `HTTP 200`; file fisik sudah terhapus -> `HTTP 404` dengan pesan tidak tersedia | `HTTP 200` saat ada, `HTTP 404` saat file terhapus | **PASS** |
| UT-27 | `test_uc05_verifikasi_kepemilikan_klip_saat_unduh` | Anonim / User Lain | UC-05 Flow 2.1 | Sistem memverifikasi autentikasi & kepemilikan klip sebelum mengunduh (`401`/`403`) | Endpoint `/api/videos/download/{id}` mengembalikan `HTTP 200` tanpa cek login atau kepemilikan | **FAIL** |
| UT-28 | `test_uc06_nfr03_webhook_midtrans_sha512_valid_dan_tolak_manipulasi` | `User Free`, `Midtrans` | FR-10, FR-11, NFR-03, UC-06 | Webhook signature palsu ditolak `403`, signature SHA-512 asli diterima `200` & akun jadi `Premium` | Tervalidasi sesuai rumus SHA-512 Midtrans | **PASS** |
| UT-29 | `test_nfr03_celah_bypass_upgrade_tanpa_signature_midtrans` | `User Free` | NFR-03, UC-06 | Pengguna biasa tidak dapat mengubah statusnya menjadi `Premium` tanpa pembayaran tervalidasi Midtrans | Endpoint `/api/transactions/simulate-upgrade` masih terbuka dan langsung mengubah `User Free` menjadi `Premium` (`HTTP 200`) tanpa bayar | **FAIL** |
| UT-30 | `test_uc09_uc10_uc11_uc12_manajemen_admin_dan_proteksi_role` | `Admin`, `User` | UC-09, UC-10, UC-11, UC-12 | `User Free` & `User Premium` ditolak `403` di panel Admin; Admin bisa cari user, set Premium, dan dicegah mem-ban dirinya sendiri (`400`) | Seluruh otorisasi Admin & proteksi akun utama berjalan tepat | **PASS** |
| UT-31 | `test_uc13_uc14_uc15_transaksi_audit_dan_purge_storage` | `Admin` | FR-13, UC-13, UC-14, UC-15 | Filter transaksi & klip `200`; file klip berumur 35 hari (`> 30 hari`) terhapus fisik dari disk saat purge | File berumur 35 hari berhasil terhapus dari `storage/clips/` | **PASS** |
| UT-32 | `test_uc16_harga_langganan_negatif_atau_nol_wajib_ditolak_400` | `Admin` | SRS 6.16, UC-16 Exc. 3.1 | Input harga negatif (`-25000`) wajib ditolak dengan pesan error (`HTTP 400`) | Backend tidak menolak melainkan diam-diam melakukan `max(1000, ...)` dan membalas `HTTP 200` | **FAIL** |
| UT-33 | `test_uc17_kuota_gratis_negatif_wajib_ditolak_400` | `Admin` | SRS 6.17, UC-17 Exc. 2.1 | Input kuota negatif (`-5`) wajib ditolak dengan pesan error (`HTTP 400`) | Backend tidak menolak melainkan diam-diam melakukan `max(0, ...)` dan membalas `HTTP 200` | **FAIL** |

---

## 3. Analisis Akar Masalah pada 8 Unit Test yang Gagal (`FAIL`)

Sesuai kesepakatan pengujian, kedelapan temuan berikut **belum diubah pada kode sumber** dan didokumentasikan sebagai temuan pengujian resmi:

1. **UT-22 (`User Free` tetap mendapatkan fitur eksklusif `User Premium` Auto Subtitle & Terjemahan):**
   - Pada [main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1694-L1716), saat `INSERT` awal memang tertulis `1 if (not apakah_free and opsi_subtitle) else 0`. Namun ketika membuat *background thread* `proses_klip_latar_belakang` pada baris 1714–1715, variabel mentah `opsi_subtitle` dan `opsi_terjemah` dikirim tanpa difilter `not apakah_free`. Akibatnya, FFmpeg tetap menyematkan *hardsub* kuning pada video `User Free` dan query `UPDATE` pada baris 646–647 menimpa database menjadi `has_subtitle = 1` serta `subtitle_lang = 'id'`.
2. **UT-24 (Opsi Terjemahan berjalan tanpa mengaktifkan Auto Subtitle):**
   - Pada [main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L597-L648), `terjemahkan_id` tidak disyaratkan bergantung pada `tambah_subtitle == True`, melanggar Precondition dan Exception 1.1 pada `UC-08`.
3. **UT-25 (Kuota `User Free` hangus meskipun proses render FFmpeg gagal):**
   - Pada [main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1677-L1681), `sisa_kuota` dikurangi sebelum thread FFmpeg dimulai, dan pada blok `else` ketika render gagal ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L651-L660)) tidak terdapat query pengembalian (`sisa_kuota + 1`), melanggar Exception 2.3/2.4 pada `UC-04`.
4. **UT-29 (Endpoint bypass upgrade tanpa validasi pembayaran Midtrans):**
   - Endpoint `POST /api/transactions/simulate-upgrade` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1989-L2001)) dan `POST /api/transactions/verify-payment` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1888-L1910)) masih aktif tanpa pengecekan `signature_key` SHA-512 Midtrans, melanggar `NFR-03`.
5. **UT-27 (Tidak ada pemeriksaan kepemilikan/autentikasi pada endpoint unduh klip):**
   - Endpoint `GET /api/videos/download/{clip_id}` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1741-L1804)) langsung mengirimkan berkas `.mp4` berdasarkan angka `clip_id` tanpa memverifikasi kepemilikan klip (`UC-05` langkah 2.1).
6. **UT-17 (Kolom `nama` kosong diterima saat registrasi):**
   - Endpoint `POST /api/auth/register` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1535-L1544)) hanya memvalidasi format `email` dan panjang `password >= 8`, tanpa menolak `if not nama_input` (`UC-01` Exception 3.1).
7. **UT-32 (Input harga langganan negatif/nol tidak ditolak error):**
   - Fungsi `perbarui_pengaturan_sistem()` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1044-L1050)) menggunakan `max(1000, int(premium_price))` alih-alih mengembalikan `HTTP 400` dengan pesan *"Nominal harga tidak valid"* (`UC-16` Exception 3.1).
8. **UT-33 (Input batas kuota gratis negatif tidak ditolak error):**
   - Fungsi `atur_kuota_global_pengguna_free()` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1475-L1477)) menggunakan `max(0, int(kuota_baru))` alih-alih mengembalikan `HTTP 400` dengan pesan *"Nilai kuota harus berupa angka bulat positif"* (`UC-17` Exception 2.1).

---

## 4. Log Eksekusi Asli Python `unittest` Runner

### 4.1 Log `backend/test_unit.py`
```text
test_audit_klip_admin (__main__.PengujianUnitSmartCut.test_audit_klip_admin) ... ok
test_enkripsi_dan_verifikasi_sandi (__main__.PengujianUnitSmartCut.test_enkripsi_dan_verifikasi_sandi) ... ok
test_format_waktu_menit_dan_jam (__main__.PengujianUnitSmartCut.test_format_waktu_menit_dan_jam) ... ok
test_hak_akses_admin_berhasil (__main__.PengujianUnitSmartCut.test_hak_akses_admin_berhasil) ... ok
test_hak_akses_bukan_admin_ditolak (__main__.PengujianUnitSmartCut.test_hak_akses_bukan_admin_ditolak) ... ok
test_integrasi_midtrans_snap_dan_webhook (__main__.PengujianUnitSmartCut.test_integrasi_midtrans_snap_dan_webhook) ... ok
test_login_user_dinonaktifkan_ditolak (__main__.PengujianUnitSmartCut.test_login_user_dinonaktifkan_ditolak) ... ok
test_manajemen_penyimpanan_server_dan_purge (__main__.PengujianUnitSmartCut.test_manajemen_penyimpanan_server_dan_purge) ... ok
test_pembuatan_dan_pembacaan_token_jwt (__main__.PengujianUnitSmartCut.test_pembuatan_dan_pembacaan_token_jwt) ... ok
test_pengaturan_sistem_harga_dan_kuota (__main__.PengujianUnitSmartCut.test_pengaturan_sistem_harga_dan_kuota) ... ok
test_perhitungan_rentang_segmen_klip (__main__.PengujianUnitSmartCut.test_perhitungan_rentang_segmen_klip) ... ok
test_perubahan_status_akun_ke_premium (__main__.PengujianUnitSmartCut.test_perubahan_status_akun_ke_premium) ... ok
test_transaksi_admin_midtrans_dan_filter (__main__.PengujianUnitSmartCut.test_transaksi_admin_midtrans_dan_filter) ... ok
test_validasi_tautan_youtube_resmi_dan_pendek (__main__.PengujianUnitSmartCut.test_validasi_tautan_youtube_resmi_dan_pendek) ... ok

----------------------------------------------------------------------
Ran 14 tests in 7.640s

OK
```

### 4.2 Log `backend/test_spesifikasi_lengkap.py`
```text
test_nfr03_celah_bypass_upgrade_tanpa_signature_midtrans ... FAIL
test_uc01_registrasi_email_duplikat_dan_sandi_pendek_ditolak ... ok
test_uc01_registrasi_nama_kosong_wajib_ditolak_sesuai_dokumen ... FAIL
test_uc01_registrasi_valid_otomatis_user_free ... ok
test_uc02_login_valid_salah_sandi_dan_akun_banned ... ok
test_uc03_validasi_regex_url_youtube_dan_non_youtube ... ok
test_uc04_gagal_render_ffmpeg_tidak_boleh_mengurangi_kuota_user_free ... FAIL
test_uc04_uc07_uc08_user_premium_bebas_watermark_dan_bisa_subtitle_id ... ok
test_uc04_user_free_kuota_habis_ditolak_402_upgrade ... ok
test_uc04_user_free_wajib_pakai_watermark_dan_kuota_berkurang ... ok
test_uc05_unduh_klip_tersedia_dan_klip_terhapus_404 ... ok
test_uc05_verifikasi_kepemilikan_klip_saat_unduh ... FAIL
test_uc06_nfr03_webhook_midtrans_sha512_valid_dan_tolak_manipulasi ... ok
test_uc07_uc08_user_free_dilarang_mendapat_subtitle_dan_terjemahan ... FAIL
test_uc08_terjemah_tanpa_auto_subtitle_wajib_diabaikan ... FAIL
test_uc09_uc10_uc11_uc12_manajemen_admin_dan_proteksi_role ... ok
test_uc13_uc14_uc15_transaksi_audit_dan_purge_storage ... ok
test_uc16_harga_langganan_negatif_atau_nol_wajib_ditolak_400 ... FAIL
test_uc17_kuota_gratis_negatif_wajib_ditolak_400 ... FAIL

----------------------------------------------------------------------
Ran 19 tests in 8.110s

FAILED (failures=8)
```
