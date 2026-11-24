# Web SmartCut — AI YouTube Video Clipper (v0.5.0-50percent)

Web SmartCut adalah aplikasi berbasis web (*Software as a Service*) yang berfungsi untuk memotong video YouTube berdurasi panjang menjadi klip video pendek berformat vertikal 9:16 (MP4) secara otomatis berdasarkan analisis momen paling ramai penonton (*YouTube Most Replayed Heatmap*), dilengkapi dengan sistem manajemen pengguna berbasis **Role-Based Access Control (RBAC)** dan **Panel Administrator**.

- **Pengembang:** Muhammad Rizky Wicaksono
- **NIM:** 11241062
- **Program Studi:** Informatika
- **Mata Kuliah:** Implementasi dan Pengujian Perangkat Lunak (IPPL)
- **Dosen Pengampu:** Fajri Azhar, S.Kom., M.Cs.
- **Versi Rilis Saat Ini:** `v0.5.0-50percent` (Milestone 50% — **10 dari 17 Use Case / 58.82%**)

---

## Ringkasan Ketercapaian Use Case (Milestone 50%)

| Kode UC | Nama Use Case | Modul | Status |
| :---: | :--- | :---: | :---: |
| **UC-01** | Mendaftar Akun Pengguna Baru | Autentikasi | ✅ Selesai |
| **UC-02** | Melakukan Login & Otorisasi JWT (Role Payload) | Autentikasi & RBAC | ✅ Selesai |
| **UC-03** | Memasukkan & Memvalidasi Tautan YouTube | Pemrosesan Video | ✅ Selesai |
| **UC-04** | Menghasilkan Klip Vertikal 9:16 Otomatis (FFmpeg) | Pemrosesan Video | ✅ Selesai |
| **UC-05** | Melihat Riwayat & Mengunduh Klip Video MP4 | Manajemen Klip | ✅ Selesai |
| **UC-06** | Simulasi Pembayaran & Upgrade Akun Premium | Transaksi | ✅ Selesai |
| **UC-09** | **Melihat Dashboard Statistik Sistem Admin** | **Admin Panel (RBAC)** | ✅ **Selesai (Baru di v0.5.0)** |
| **UC-10** | **Melihat Daftar Pengguna Terpaginasi & Pencarian** | **Admin Panel (RBAC)** | ✅ **Selesai (Baru di v0.5.0)** |
| **UC-11** | **Mengubah Status Akun Pengguna (Free $\leftrightarrow$ Premium)** | **Admin Panel (RBAC)** | ✅ **Selesai (Baru di v0.5.0)** |
| **UC-12** | **Menonaktifkan / Banned Akun Pengguna Bermasalah** | **Admin Panel (RBAC)** | ✅ **Selesai (Baru di v0.5.0)** |

---

## Tech Stack & Arsitektur Sistem

- **Frontend:** React 18, Vite, Tailwind CSS, Lucide Icons
- **Backend API:** Python (Uvicorn ASGI), SQLAlchemy ORM, SQLite Database (`smartcut.db`)
- **Keamanan & Otorisasi:** Password Hashing Bcrypt, JSON Web Token (JWT 24 Jam), Role-Based Access Control (`user` & `admin`)
- **Engine Pemrosesan Video:** `yt-dlp` (ekstraktor stream YouTube), `FFmpeg` via `imageio-ffmpeg` (pemotong rasio 9:16 vertikal & AAC audio processing)
- **Pengujian (Testing):** Python `unittest` (9 skenario pengujian otomatis) & Postman API Collection v2.1

---

## Struktur Kode & Standar Penamaan Variabel (Clean Code)

Proyek ini disusun dengan prinsip Clean Code agar mudah dibaca oleh manusia dan mudah dipelihara (*maintainable*):

```text
WebSmartCut/
├── backend/
│   ├── main.py              # Layanan utama REST API, middleware RBAC, & worker video
│   ├── database.py          # Konfigurasi koneksi SQLAlchemy & sesi database
│   ├── models.py            # Definisi 5 tabel database sesuai ERD (SDD) + kolom RBAC
│   ├── schemas.py           # Skema validasi struktur data request/response
│   ├── test_unit.py         # Suite pengujian unit otomatis (9 Unit Tests)
│   └── requirements.txt     # Daftar pustaka dependensi Python
├── frontend/
│   ├── src/
│   │   ├── App.jsx          # Komponen Login, Register, Dashboard Clipper, & Panel Admin
│   │   └── main.jsx         # Titik masuk aplikasi React
│   ├── index.html           # Template utama HTML & konfigurasi font
│   └── package.json         # Daftar dependensi Node.js
├── SPEC_MILESTONE_50.md     # Dokumen spesifikasi teknis Milestone 50% (Admin & RBAC)
├── TICKETS_MILESTONE_50.md  # Rincian pembagian tiket pekerjaan (TASK-01 s.d. TASK-05)
├── postman_collection.json  # Koleksi endpoint REST API (User & Admin Module)
├── start_smartcut.bat       # Skrip eksekusi cepat 1-klik untuk Windows
└── README.md                # Dokumentasi instalasi, struktur kode, & pengujian
```

### Konvensi Penamaan Variabel & Fungsi:
1. **Backend Python (`snake_case` kontekstual Bahasa Indonesia):**
   - Fungsi utama & video: `buka_koneksi_db()`, `enkripsi_sandi()`, `cek_kecocokan_sandi()`, `buat_token_sesi()`, `validasi_tautan_youtube()`, `ambil_info_video_youtube()`, `hitung_segmen_ramai()`, `potong_video_vertikal()`.
   - Fungsi RBAC & Admin: `migrasi_kolom_pengguna_baru()`, `seed_akun_admin_awal()`, `cek_hak_akses_admin()`, `ambil_statistik_admin()`, `ambil_daftar_pengguna_admin()`, `perbarui_status_pengguna()`, `perbarui_kuota_pengguna()`, `hapus_data_pengguna()`.
   - Konstanta konfigurasi menggunakan huruf kapital penuh: `VERSI_APLIKASI`, `LOKASI_DB`, `FOLDER_KLIP`, `DURASI_SESI_JAM`.
2. **Frontend React (`camelCase` kontekstual Bahasa Indonesia):**
   - State aplikasi & admin: `tokenSesi`, `dataPengguna`, `tautanYoutube`, `infoVideo`, `sedangMemproses`, `klipAktif`, `daftarRiwayat`, `bukaPanelAdmin`, `statistikAdmin`, `daftarPenggunaAdmin`, `kataKunciPengguna`, `filterStatusAkun`.
   - Fungsi penangan aksi (*event handler*): `muatProfilPengguna()`, `muatRiwayatKlip()`, `muatStatistikAdmin()`, `muatDaftarPenggunaAdmin()`, `ubahStatusLanggananPengguna()`, `ubahStatusAktifPengguna()`, `tambahKuotaPengguna()`, `hapusAkunPengguna()`.

---

## Prasyarat Sistem (Prerequisites)

Sebelum memulai instalasi, pastikan perangkat komputer Anda telah terpasang perangkat lunak berikut:

1. **Git** (`git --version`) — https://git-scm.com/
2. **Python (Versi 3.10 atau lebih baru) & pip** (`python --version`)
3. **Node.js (Versi 18 atau lebih baru) & npm** (`node -v` dan `npm -v`) — https://nodejs.org/

---

## Panduan Instalasi & Menjalankan Aplikasi

### Langkah 1: Clone Repositori

```bash
git clone https://github.com/HyWicakkkkk/WebSmartCut.git
cd WebSmartCut
```

### Langkah 2: Konfigurasi & Menjalankan Backend (Server API)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

- Server backend aktif di: `http://127.0.0.1:8000`
- Dokumentasi Swagger API dapat diakses di: `http://127.0.0.1:8000/docs`
- Saat server dinyalakan, sistem otomatis memigrasikan skema tabel `users` dan melakukan *auto-seeding* akun Administrator bawaan:
  - **Email Admin Default:** `admin@smartcut.com`
  - **Password Admin Default:** `admin123`
  - **Role:** `admin` (`Premium`, Kuota `999`)

### Langkah 3: Konfigurasi & Menjalankan Frontend (Antarmuka Web)

Buka terminal kedua:

```powershell
cd frontend
npm install
npm run dev
```

- Buka browser dan akses: `http://localhost:5173`

### Opsi Alternatif: Cara Cepat 1-Klik (Khusus Windows)

Jalankan berkas `start_smartcut.bat` dari direktori utama proyek.

---

## Pengujian Unit (Unit Testing) & Pengujian API (Postman)

### 1. Menjalankan Unit Testing Otomatis (`backend/test_unit.py`)
Proyek ini dilengkapi dengan **9 pengujian unit otomatis** yang menguji:
1. `test_enkripsi_dan_verifikasi_sandi` — Hashing & verifikasi kata sandi Bcrypt/PBKDF2
2. `test_pembuatan_dan_pembacaan_token_jwt` — Pembuatan & validasi signature JWT
3. `test_validasi_tautan_youtube_resmi_dan_pendek` — Validasi Regex URL YouTube
4. `test_format_waktu_menit_dan_jam` — Pemformatan detik ke `MM:SS` dan `HH:MM:SS`
5. `test_perhitungan_rentang_segmen_klip` — Algoritma rentang durasi segmen 30–60 detik
6. `test_hak_akses_admin_berhasil` — Otorisasi token `admin` pada endpoint `GET /api/admin/stats` (HTTP 200)
7. `test_hak_akses_bukan_admin_ditolak` — Proteksi RBAC menolak user biasa dari endpoint admin (HTTP 403)
8. `test_login_user_dinonaktifkan_ditolak` — Penolakan login bagi akun dengan `is_active = 0` / Banned (HTTP 403)
9. `test_perubahan_status_akun_ke_premium` — Perubahan status akun Free $\rightarrow$ Premium, penambahan kuota klip, dan proteksi penghapusan akun admin utama

Cara menjalankan unit test secara non-interaktif:
```powershell
cd backend
.\.venv\Scripts\python.exe test_unit.py -v
```

### 2. Pengujian Endpoint via Postman (`postman_collection.json`)
1. Buka aplikasi **Postman**, klik tombol **Import**, lalu pilih berkas `postman_collection.json`.
2. Koleksi terdiri atas endpoint pengguna dan folder khusus **`Module Admin (RBAC)`**:
   - `POST /api/auth/register` — Registrasi pengguna baru
   - `POST /api/auth/login` — Login pengguna / administrator
   - `GET /api/auth/me` — Informasi profil, role, & sisa kuota
   - `POST /api/videos/validate-url` — Validasi URL YouTube
   - `POST /api/videos/create-clip` — Pembuatan klip vertikal 9:16
   - `GET /api/videos/my-clips` — Riwayat klip pengguna
   - `POST /api/transactions/simulate-upgrade` — Simulasi upgrade ke Premium
   - **`GET /api/admin/stats`** — Dashboard statistik sistem (Admin Only — **UC-09**)
   - **`GET /api/admin/users`** — Daftar pengguna terpaginasi & pencarian `q`, `role`, `status` (Admin Only — **UC-10**)
   - **`PATCH /api/admin/users/{user_id}/status`** — Ubah status Free/Premium (**UC-11**) atau Aktif/Banned (**UC-12**)
   - **`PATCH /api/admin/users/{user_id}/quota`** — Tambah (`tambah_kuota`) atau atur ulang kuota klip
   - **`DELETE /api/admin/users/{user_id}`** — Hapus akun pengguna (dengan proteksi akun admin utama)

---

## Panduan Skenario Pengujian Panel Admin di Web (`http://localhost:5173`)

1. **Login sebagai Administrator:**
   - Masuk menggunakan email `admin@smartcut.com` dan password `admin123`.
2. **Beralih ke Panel Admin (1 Klik):**
   - Klik tombol **`Panel Admin`** di bagian kanan atas header atau klik tab **`Admin`** pada bagian atas Sidebar kiri.
3. **Memantau Statistik Sistem (UC-09):**
   - Periksa 4 kartu metrik utama: **Total Pengguna** (Aktif vs Banned), **Klip Dihasilkan**, **Pengguna Premium**, dan **Estimasi Pendapatan (Rp)**.
4. **Mencari & Memfilter Pengguna (UC-10):**
   - Ketikkan nama atau email pengguna pada kolom pencarian *"Cari nama atau email..."* atau pilih filter *Akun Free / Akun Premium*.
5. **Mengubah Status Langganan & Kuota (UC-11):**
   - Klik tombol **`Jadikan Premium`** / **`Jadikan Free`** atau klik **`+5 Kuota`** pada baris pengguna, lalu amati perubahan langsung pada tabel dan kartu statistik.
6. **Menonaktifkan / Banned Akun Pengguna (UC-12):**
   - Klik tombol **`Banned`** pada salah satu pengguna biasa hingga statusnya berubah menjadi **Banned**. Coba login menggunakan akun tersebut untuk memverifikasi penolakan akses (`403 Forbidden`).

---

## Riwayat Versi (Changelog)

- **v0.5.0-50percent**: Implementasi penuh **Milestone 50% (10 dari 17 Use Case / 58.82%)** mencakup Modul Admin Panel & Role-Based Access Control (RBAC), migrasi otomatis kolom `role` dan `is_active`, auto-seeding akun `admin@smartcut.com`, 5 endpoint `/api/admin/*`, UI Panel Admin di React, penambahan 4 unit test RBAC di `test_unit.py`, serta pembaruan koleksi Postman.
- **v0.4.1-uts**: Penambahan unit testing (`test_unit.py`), koleksi pengujian Postman (`postman_collection.json`), refaktor penamaan variabel clean code, dan penyempurnaan dokumentasi.
- **v0.4.0-uts**: Implementasi prototipe UTS (7 dari 17 Use Case: Register, Login JWT, Validasi URL, Deteksi Most Replayed Heatmap, Crop 9:16 FFmpeg, Riwayat & Unduh MP4, Simulasi Upgrade Premium).
