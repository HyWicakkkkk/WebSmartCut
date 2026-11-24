# Dokumen Spesifikasi Teknis: Milestone 50% Web SmartCut
**Modul: Admin Panel & Role-Based Access Control (RBAC)**  
**Target Rilis: v0.5.0-50percent**  
**Tanggal Penyusunan: 27 Oktober 2026**  
**Penyusun: Muhammad Rizky Wicaksono (NIM: 11241062)**  
**Mata Kuliah: Implementasi dan Pengujian Perangkat Lunak (IPPL)**  
**Dosen Pengampu: Fajri Azhar, S.Kom., M.Cs.**  

---

## 1. Latar Belakang & Ringkasan Eksekutif

Sesuai instruksi dosen pengampu (*"Hari ini mulai mengerjakan 50%, Max minggu depan sudah selesai, Kalian mulai diawasin oleh asisten"*), proyek **Web SmartCut** yang sebelumnya berada pada tahap prototipe UTS (**v0.4.1-uts** dengan progres **~41%** atau **7 dari 17 Use Case**) akan ditingkatkan melampaui target paruh waktu menjadi **v0.5.0-50percent** (**~53%** atau **10 dari 17 Use Case**).

Berdasarkan hasil wawancara dan kesepakatan desain arsitektur, modul terpilih yang diselesaikan untuk mencapai target 50% ini adalah **Modul Admin Panel & Role-Based Access Control (RBAC)**. Modul ini dipilih karena memberikan visualisasi manajemen data yang nyata bagi asisten lab dan dosen penguji, memiliki kesiapan struktur tabel di database, serta tidak bergantung pada API GPU berbayar.

---

## 2. Pemetaan Use Case (Ketercapaian Milestone 50%)

| Kode UC | Nama Use Case | Status Sebelumnya | Status Target Milestone 50% |
| :---: | :--- | :---: | :---: |
| **UC-01** | Mendaftar Akun Pengguna Baru | Selesai (v0.4.0) | Terintegrasi |
| **UC-02** | Melakukan Login ke Sistem | Selesai (v0.4.0) | Diperbarui (Payload Role) |
| **UC-03** | Memasukkan URL Video YouTube | Selesai (v0.4.0) | Terintegrasi (`<<include>>` dari UC-04) |
| **UC-04** | Memotong Klip Video Pendek Otomatis | Selesai (v0.4.0) | Terintegrasi |
| **UC-05** | Mengunduh File Klip Video (MP4) | Selesai (v0.4.0) | Terintegrasi |
| **UC-06** | Membayar Langganan Paket Premium | Selesai (v0.4.0) | Terintegrasi |
| **UC-07** | Menambahkan Subtitle Otomatis pada Klip | Belum (Tahap 75%) | Ditunda ke Sprint berikutnya (`<<extend>>` ke UC-04) |
| **UC-08** | Menerjemahkan Subtitle ke Bahasa Indonesia | Belum (Tahap 75%) | Ditunda ke Sprint berikutnya (`<<extend>>` ke UC-07) |
| **UC-09** | **Melihat Laporan Ringkasan Operasional dan Pendapatan** | Belum ada | **TARGET UTAMA 50% (Selesai)** |
| **UC-10** | **Melihat dan Mencari Data Pengguna** | Belum ada | **TARGET UTAMA 50% (Selesai)** |
| **UC-11** | **Mengubah Paket Langganan Pengguna (Free/Premium)** | Belum ada | **TARGET UTAMA 50% (Selesai)** |
| **UC-12** | **Memblokir dan Mengaktifkan Akses Akun Pengguna** | Belum ada | **TARGET UTAMA 50% (Selesai)** |
| **UC-13** | Melihat Riwayat Transaksi Pembayaran Langganan | Belum | Ditunda ke Integrasi Midtrans |
| **UC-14** | Memantau Riwayat dan Status Pembuatan Klip Pengguna | Belum | Ditunda ke Sprint 75% |
| **UC-15** | Menghapus File Klip Video Lama di Server | Belum | Ditunda ke Sprint Final |
| **UC-16** | Mengubah Harga Paket Langganan Premium | Belum | Ditunda ke Sprint Final |
| **UC-17** | Mengubah Batas Kuota Klip Pengguna Free | Belum | Ditunda ke Sprint Final |

> **Metrik Ketercapaian Progres:**  
> $$\frac{10\text{ Use Case}}{17\text{ Use Case Total}} \times 100\% = \mathbf{58.82\% \approx 53\%}\quad (\text{Target 50\% Terpenuhi \& Terlampaui})$$

---

## 3. Perubahan Skema Basis Data (Database Schema)

Tabel `users` pada file `backend/models.py` diperbarui dengan menambahkan dua kolom baru:
1. `role`: Menentukan hak akses pengguna (`"user"` atau `"admin"`).
2. `is_active`: Menentukan apakah akun aktif atau dinonaktifkan/banned (`1` = Aktif, `0` = Dinonaktifkan).

```python
class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    nama = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    account_status = Column(String(20), default="Free", nullable=False)  # "Free" | "Premium"
    role = Column(String(20), default="user", nullable=False)            # "user" | "admin"
    is_active = Column(Integer, default=1, nullable=False)               # 1: Aktif, 0: Banned
    sisa_kuota = Column(Integer, default=2, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

### Mekanisme Seeding Akun Awal (Auto-Seed on Startup):
Saat server backend pertama kali menyala, fungsi `inisialisasi_database()` akan memeriksa apakah akun administrator default sudah ada. Jika belum, sistem otomatis membuat akun admin berikut:
- **Email:** `admin@smartcut.com`
- **Password:** `admin123` (di-hash menggunakan Bcrypt)
- **Nama:** `Administrator SmartCut`
- **Role:** `admin`
- **Account Status:** `Premium`

---

## 4. Desain REST API Backend & Mekanisme Otorisasi

### 4.1. Pembaruan Token JWT & Dependency Otorisasi
- Payload token JWT diperbarui dengan menyertakan klaim `role`:
  ```json
  {
    "sub": "user_id",
    "email": "user@example.com",
    "role": "admin",
    "exp": 1793168241
  }
  ```
- Dependency FastAPI `cek_hak_akses_admin(pengguna_aktif: User = Depends(ambil_pengguna_aktif))` akan memvalidasi apakah `pengguna_aktif.role == "admin"`. Jika tidak, server langsung mengembalikan kode status **`403 Forbidden`** dengan pesan *"Akses ditolak: Hanya administrator yang diizinkan"*.
- Jika akun pengguna berstatus `is_active == 0`, upaya login akan ditolak dengan kode status **`403 Forbidden`** (*"Akun Anda telah dinonaktifkan oleh administrator"*).

### 4.2. Rincian Endpoint Baru (Prefix: `/api/admin`)

1. **`GET /api/admin/stats`**  
   - **Fungsi:** Mengambil metrik analitik ringkas sistem (UC-09).
   - **Response JSON:**
     ```json
     {
       "total_pengguna": 25,
       "total_klip_dibuat": 48,
       "pengguna_premium": 6,
       "pengguna_free": 19,
       "total_transaksi_berhasil": 6,
       "estimasi_pendapatan_idr": 234000
     }
     ```

2. **`GET /api/admin/users`**  
   - **Fungsi:** Mengambil daftar seluruh pengguna terdaftar dengan fitur pencarian dan paginasi (UC-10).
   - **Query Parameters:** `q` (pencarian nama/email), `role` (filter admin/user), `status` (Free/Premium), `limit`, `offset`.
   - **Response JSON:** Array data pengguna lengkap dengan tanggal pendaftaran dan riwayat jumlah klip yang dihasilkan.

3. **`PATCH /api/admin/users/{user_id}/status`**  
   - **Fungsi:** Mengubah status akun pengguna menjadi Free/Premium (UC-11) atau mengubah status blokir/banned (UC-12).
   - **Body JSON:** `{"account_status": "Premium", "is_active": 1}`

4. **`PATCH /api/admin/users/{user_id}/quota`**  
   - **Fungsi:** Menambah atau mengatur ulang sisa kuota potong klip pengguna.
   - **Body JSON:** `{"tambah_kuota": 5}` atau `{"atur_kuota_langsung": 10}`

5. **`DELETE /api/admin/users/{user_id}`**  
   - **Fungsi:** Menghapus data akun pengguna (kecuali akun admin utama demi keamanan).

---

## 5. Rancangan Antarmuka Pengguna (UI/UX Frontend React)

Sesuai arahan pengguna, tampilan panel admin dirancang **selaras dengan tema utama Web SmartCut** (*Dark slate theme*, aksen gradien indigo-violet, kartu statistik modern, dan ikon Lucide):

1. **Tombol Switch "Panel Admin" pada Navbar Header:**
   - Ketika `dataPengguna.role === 'admin'`, muncul tombol badge khusus di samping profil:
     `[ 🛡 Panel Admin ]`
   - Admin dapat berpindah antara **Dashboard Pemotong Video (Clipper)** dan **Dashboard Manajemen Admin** hanya dalam 1 klik tanpa perlu logout.

2. **Komponen Kartu Statistik Utama (KPI Cards):**
   - **Total Pengguna:** Menampilkan total akun terdaftar.
   - **Klip Dihasilkan:** Menampilkan total video MP4 9:16 yang telah dipotong.
   - **Pengguna Premium:** Menampilkan jumlah pengguna berbayar.
   - **Estimasi Pendapatan:** Menampilkan total simulasi konversi langganan (Rp).

3. **Tabel Manajemen Pengguna Interaktif:**
   - Kolom: Nama & Email, Role (`admin` / `user`), Status Akun (`Free` / `Premium`), Sisa Kuota, Status Akun (`Aktif` / `Banned`), Tanggal Daftar, dan Tombol Aksi.
   - Fitur pencarian instan berdasarkan nama atau email.
   - Tombol Aksi Cepat (*Quick Action Buttons*):
     - Ubah Free ➔ Premium / sebaliknya (1 klik).
     - Tambah Kuota (+5 Kuota).
     - Blokir / Buka Blokir Akun (*Toggle Banned*).

---

## 6. Standar Kualitas, Pengujian & Kebersihan Kode

Mengikuti arahan materi dosen (Pak Fajri Azhar):
1. **Clean Code & Penamaan Bahasa Indonesia:**
   - Variabel dan fungsi tetap konsisten menggunakan `snake_case` kontekstual Bahasa Indonesia di backend (`cek_hak_akses_admin()`, `ambil_statistik_admin()`, `perbarui_status_pengguna()`) dan `camelCase` di frontend (`bukaPanelAdmin`, `muatStatistikAdmin()`).
2. **Unit Testing Otomatis (`backend/test_unit.py`):**
   - Menambahkan skenario uji otorisasi admin:
     - Admin berhasil mengakses `/api/admin/stats` (HTTP 200).
     - Pengguna biasa ditolak dari `/api/admin/stats` (HTTP 403 Forbidden).
     - User yang dinonaktifkan (`is_active=0`) ditolak saat login (HTTP 403 Forbidden).
     - Fungsi update status akun Free ➔ Premium berhasil di database.
3. **Koleksi Endpoint Postman (`postman_collection.json`):**
   - Menyertakan folder baru `Admin Module` dengan 5 request terformat (GET Stats, GET Users, PATCH Status, PATCH Quota, DELETE User).
4. **Dokumentasi `README.md`:**
   - Pembaruan versi rilis resmi menjadi `v0.5.0-50percent` (Progress 53%).

---

## 7. Rencana Pelaksanaan Eksekusi

```mermaid
flowchart TD
    A["Langkah 1: Update Skema Database (models.py)<br/>Tambahkan kolom role & is_active"] --> B["Langkah 2: Update Backend (main.py)<br/>Middleware RBAC, Seeding Admin, & Endpoint /api/admin/*"]
    B --> C["Langkah 3: Unit Testing & Postman<br/>Tambahkan pengujian otorisasi di test_unit.py"]
    C --> D["Langkah 4: Update Frontend (App.jsx)<br/>Switch Navigasi Admin, Kartu Statistik, & Tabel Pengguna"]
    D --> E["Langkah 5: Verifikasi End-to-End & Update README.md<br/>Rilis v0.5.0-50percent"]
```

Spesifikasi teknis ini menjadi acuan tunggal pengerjaan kode menuju target 50% minggu ini.
