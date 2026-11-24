# Daftar Tiket Pekerjaan (Implementation Tickets) — Milestone 50% Web SmartCut
**Modul: Admin Panel & Role-Based Access Control (RBAC)**  
**Target Versi: v0.5.0-50percent (10 dari 17 Use Case / ~53%)**  
**Acuan Spesifikasi:** [`SPEC_MILESTONE_50.md`](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/SPEC_MILESTONE_50.md)

---

## Ringkasan Alur Pengerjaan Tiket

```mermaid
flowchart LR
    T1["TASK-01<br/>Database Schema &<br/>Admin Seeding"] --> T2["TASK-02<br/>Backend RBAC &<br/>Admin Endpoints"]
    T2 --> T3["TASK-03<br/>Unit Testing &<br/>Postman Collection"]
    T2 --> T4["TASK-04<br/>Frontend React UI<br/>Panel Admin"]
    T3 --> T5["TASK-05<br/>E2E Verification &<br/>README v0.5.0"]
    T4 --> T5
```

---

### [TASK-01] Pembaruan Skema Basis Data & Auto-Seeding Akun Admin
- **Tujuan:** Menyiapkan struktur tabel pengguna untuk membedakan hak akses dan status blokir, serta memastikan akun administrator bawaan selalu tersedia saat server dinyalakan.
- **Berkas yang Dimodifikasi:**
  - `backend/models.py`
  - `backend/database.py` (atau `main.py` saat startup)
- **Rincian Pekerjaan:**
  1. Tambahkan kolom `role = Column(String(20), default="user", nullable=False)` pada kelas model `User`.
  2. Tambahkan kolom `is_active = Column(Integer, default=1, nullable=False)` pada kelas model `User`.
  3. Buat skrip migrasi ringan/helper untuk memperbarui tabel SQLite `smartcut.db` tanpa menghilangkan data akun yang sudah ada.
  4. Tambahkan logika auto-seeding pada *event startup* backend: jika akun dengan email `admin@smartcut.com` belum ada, otomatis buat akun admin default dengan password `admin123` (di-hash Bcrypt), role `admin`, dan status `Premium`.
- **Kriteria Penerimaan (Acceptance Criteria):**
  - [x] Tabel `users` memiliki kolom `role` dan `is_active`.
  - [x] Server dapat di-*restart* tanpa error database.
  - [x] Akun `admin@smartcut.com` dapat login dan mengembalikan `role: "admin"`.

---

### [TASK-02] Backend REST API Admin & Middleware Otorisasi (RBAC)
- **Tujuan:** Menyediakan layanan endpoint data analitik dan manajemen pengguna yang aman dan hanya bisa diakses oleh akun ber-role admin (UC-09, UC-10, UC-11, UC-12).
- **Berkas yang Dimodifikasi:**
  - `backend/main.py`
  - `backend/schemas.py`
- **Rincian Pekerjaan:**
  1. Perbarui fungsi `buat_token_sesi()` agar menyertakan klaim `"role"` di dalam payload JWT.
  2. Buat dependency FastAPI `cek_hak_akses_admin()` yang memverifikasi bahwa pengguna yang sedang login memiliki `role == "admin"`. Jika bukan admin, kembalikan HTTP `403 Forbidden`.
  3. Validasi saat login: jika akun pengguna memiliki `is_active == 0`, tolak login dengan pesan `"Akun Anda telah dinonaktifkan oleh administrator"`.
  4. Implementasikan endpoint:
     - `GET /api/admin/stats`: Menghitung total user, total klip video, user premium vs free, dan estimasi omzet.
     - `GET /api/admin/users`: Mengambil daftar pengguna dengan filter pencarian (`q`), role, dan limit.
     - `PATCH /api/admin/users/{user_id}/status`: Mengubah `account_status` (`Free`/`Premium`) atau `is_active` (`1`/`0`).
     - `PATCH /api/admin/users/{user_id}/quota`: Menambah kuota pemotongan klip pengguna.
     - `DELETE /api/admin/users/{user_id}`: Menghapus akun user (proteksi: akun admin utama tidak boleh dihapus).
- **Kriteria Penerimaan (Acceptance Criteria):**
  - [x] Pengguna biasa mendapat respons `403 Forbidden` saat mencoba mengakses endpoint `/api/admin/*`.
  - [x] Akun admin sukses mengakses seluruh endpoint admin dengan status `200 OK`.
  - [x] Perubahan status atau kuota melalui API langsung tersimpan di database.

---

### [TASK-03] Pengujian Unit Otomatis (Unit Testing) & Koleksi Postman
- **Tujuan:** Memastikan keandalan kode sesuai panduan dosen (Pak Fajri Azhar) bahwa setiap penambahan fitur wajib memiliki unit test dan koleksi pengujian API di Postman.
- **Berkas yang Dimodifikasi:**
  - `backend/test_unit.py`
  - `postman_collection.json`
- **Rincian Pekerjaan:**
  1. Tambahkan fungsi pengujian unit baru di `test_unit.py`:
     - `test_hak_akses_admin_berhasil()`: Memastikan token admin diizinkan mengakses resource admin.
     - `test_hak_akses_bukan_admin_ditolak()`: Memastikan user biasa mendapat HTTP 403 Forbidden.
     - `test_login_user_dinonaktifkan_ditolak()`: Memastikan user dengan `is_active=0` ditolak login.
     - `test_perubahan_status_akun_ke_premium()`: Memastikan perubahan status tersimpan di database.
  2. Perbarui `postman_collection.json` dengan menambahkan folder **`Module Admin (RBAC)`** yang berisi request siap pakai untuk 5 endpoint admin baru.
- **Kriteria Penerimaan (Acceptance Criteria):**
  - [x] Seluruh unit test di `test_unit.py` lolos 100% (`OK`).
  - [x] Berkas `postman_collection.json` valid dan dapat diimpor tanpa kendala ke Postman.

---

### [TASK-04] Antarmuka Pengguna (UI/UX Frontend React) Panel Admin
- **Tujuan:** Menyediakan antarmuka visual yang modern, interaktif, dan mudah digunakan bagi admin untuk memantau metrik sistem dan mengelola pengguna.
- **Berkas yang Dimodifikasi:**
  - `frontend/src/App.jsx`
- **Rincian Pekerjaan:**
  1. **Navigasi Header (Switch Mode):**
     - Jika `dataPengguna?.role === 'admin'`, tampilkan tombol switch elegan di navbar: `[ 🛡 Panel Admin ]` / `[ 🎬 Pemotong Video ]`.
  2. **Dashboard Statistik (KPI Cards):**
     - Buat 4 kartu statistik selaras dengan tema gelap (`slate-900` & aksen `indigo-violet`): Total Pengguna, Klip Dihasilkan, Pengguna Premium, Estimasi Pendapatan.
  3. **Tabel Manajemen Pengguna Interaktif:**
     - Menampilkan tabel pengguna lengkap dengan kolom: Identitas (Nama/Email), Role, Status Akun, Sisa Kuota, Status Login (Aktif/Banned), dan Tombol Aksi.
     - Kotak pencarian instan berdasarkan nama atau email.
     - Tombol aksi cepat: Ubah status Free/Premium, Tambah Kuota (+5), dan Blokir/Buka Blokir akun (*Toggle Banned*).
  4. **Penanganan Feedback & Notifikasi:**
     - Menampilkan notifikasi *toast* saat aksi admin berhasil dieksekusi.
- **Kriteria Penerimaan (Acceptance Criteria):**
  - [x] Pengguna biasa tidak melihat tombol "Panel Admin".
  - [x] Admin dapat berpindah antara dashboard pemotong video dan panel admin dengan 1 klik tanpa logout.
  - [x] Tabel pengguna merespons pencarian dan tombol aksi secara instan.

---

### [TASK-05] Verifikasi End-to-End, Pembaruan Dokumentasi & Rilis v0.5.0
- **Tujuan:** Menuntaskan seluruh integrasi sistem, memastikan tidak ada regresi pada fitur video clipper sebelumnya, dan memperbarui dokumentasi proyek.
- **Berkas yang Dimodifikasi:**
  - `README.md`
- **Rincian Pekerjaan:**
  1. Jalankan pengujian end-to-end lengkap dari registrasi user, login admin, pengecekan statistik, hingga simulasi pemotongan video.
  2. Perbarui `README.md` ke versi **`v0.5.0-50percent`** dengan mendokumentasikan progres 53% (10 Use Case), endpoint admin, dan panduan pengujiannya.
- **Kriteria Penerimaan (Acceptance Criteria):**
  - [x] Dokumentasi `README.md` mencerminkan fitur baru secara rinci.
  - [x] Sistem siap dipresentasikan dan diuji oleh asisten laboratorium / dosen penguji.
