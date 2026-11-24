# Spesifikasi Milestone 85% - Web SmartCut System

Dokumen ini mencatat pencapaian fungsional dan teknis aplikasi Web SmartCut hingga Milestone 85% (16 dari 17 Use Case terealisasi penuh).

---

## 1. Status Realisasi Use Case (16/17 Use Case = 94.1%)

| ID Use Case | Nama Use Case | Status | Keterangan Implementasi |
| :--- | :--- | :---: | :--- |
| **UC-01** | Mendaftar Akun Pengguna Baru | Selesai | Form register, hashing bcrypt, validasi email & kuota default. |
| **UC-02** | Melakukan Login ke Sistem | Selesai | Login JWT, proteksi status aktif (banned checking), penyimpanan sesi. |
| **UC-03** | Memasukkan URL Video YouTube | Selesai | Input URL, regex parser ID YouTube (resmi & youtu.be), fetch metadata via yt-dlp. |
| **UC-04** | Memotong Klip Video Pendek Otomatis | Selesai | Deteksi momen ramai (audio energy/heat map), crop 9:16 vertikal via FFmpeg. |
| **UC-05** | Mengunduh File Klip Video (MP4) | Selesai | Endpoint streaming unduhan file MP4 hasil render lokal. |
| **UC-06** | Membayar Langganan Paket Premium | Selesai | Alur pembayaran Midtrans Snap (QRIS/VA), aktivasi instan status Premium. |
| **UC-07** | Menambahkan Subtitle Otomatis pada Klip | Selesai | Hardsub otomatis via filter `drawtext` FFmpeg (v7.1) dengan styling teks terbaca. |
| **UC-08** | Menerjemahkan Subtitle ke Bahasa Indonesia | Selesai | Mode penerjemahan subtitle otomatis ke Bahasa Indonesia (`[ID]`) saat render klip. |
| **UC-09** | Melihat Laporan Ringkasan Operasional dan Pendapatan | Selesai | Tab Overview Admin: Ringkasan pendapatan, user ratio, sparkline tren, & MRR. |
| **UC-10** | Melihat dan Mencari Data Pengguna | Selesai | Tab User Management Admin: Search real-time nama/email, filter role, & filter status. |
| **UC-11** | Mengubah Paket Langganan Pengguna (Free/Premium) | Selesai | Toggle role Free <-> Premium instan dari tabel admin, kuota otomatis disesuaikan. |
| **UC-12** | Memblokir dan Mengaktifkan Akses Akun Pengguna | Selesai | Tombol Ban/Aktif instan, akun terblokir langsung ditolak login dengan status 403. |
| **UC-13** | Melihat Riwayat Transaksi Pembayaran Langganan | Selesai | Tab Transaksi Midtrans Admin: Monitoring Order ID, nominal, metode bayar, & status filter. |
| **UC-14** | Memantau Riwayat dan Status Pembuatan Klip Pengguna | Selesai | Tab Audit Klip Admin: Monitoring clip ID, durasi render (ms), status, & unduhan. |
| **UC-15** | Menghapus File Klip Video Lama di Server | Pending | Dijadwalkan untuk milestone 100% (cron job auto-purge storage server). |
| **UC-16** | Mengubah Harga Paket Langganan Premium | Selesai | Pengaturan harga dinamis Midtrans oleh admin; langsung teraplikasi di modal upgrade. |
| **UC-17** | Mengubah Batas Kuota Klip Pengguna Free | Selesai | Pengaturan kuota terpusat oleh admin dengan dialog konfirmasi serentak. |

---

## 2. Rincian Pengujian Otomatis (Unit Testing)
Semua fungsionalitas diuji melalui `backend/test_unit.py` menggunakan virtual environment Python:
- `test_enkripsi_dan_verifikasi_sandi`: Berhasil (100%)
- `test_pembuatan_dan_pembacaan_token_jwt`: Berhasil (100%)
- `test_validasi_tautan_youtube_resmi_dan_pendek`: Berhasil (100%)
- `test_format_waktu_menit_dan_jam`: Berhasil (100%)
- `test_perhitungan_segmen_klip`: Berhasil (100%)
- `test_hak_akses_admin_berhasil`: Berhasil (100%)
- `test_hak_akses_bukan_admin_ditolak`: Berhasil (100%)
- `test_login_user_dinonaktifkan_ditolak`: Berhasil (100%)
- `test_perubahan_status_akun_ke_premium`: Berhasil (100%)
- `test_transaksi_admin_midtrans_dan_filter`: Berhasil (100%)
- `test_audit_klip_admin`: Berhasil (100%)
- `test_pengaturan_sistem_harga_dan_kuota`: Berhasil (100%)

**Hasil:** 12 tests passed in 12.6s (Exit code 0).

---

## 3. Verifikasi Build Frontend
- Framework: React 18 + Vite + Tailwind CSS + Lucide Icons.
- Eksekusi: `npm run build`
- Hasil: `✓ built in 9.20s` tanpa peringatan sintaks atau galat JSX.
