# DOKUMEN PENGUJIAN WHITE BOX (WHITE BOX TESTING)
## Sistem Informasi Web SmartCut

- **Tanggal Pengujian:** 5 Desember 2026
- **Metode Pengujian:** *Basis Path Testing* (McCabe Control Flow Graph, Cyclomatic Complexity, Independent Path, & Branch/Statement Analysis)
- **Objek Kode Sumber:** [backend/main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py) dan [frontend/src/App.jsx](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/frontend/src/App.jsx)
- **Rumus Kompleksitas Siklomatis (*Cyclomatic Complexity*):**

$$V(G) = E - N + 2 = P + 1$$

dengan $E$ = jumlah busur (*edges*), $N$ = jumlah simpul (*nodes*), dan $P$ = jumlah simpul keputusan biner (*predicate nodes*).

---

## 1. Modul WB-01: Pipeline Pemotongan Klip & Hak Akses `User Free` vs `User Premium`
**Lokasi Kode:** `POST /api/videos/create-clip` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1648-L1722)) dan `proses_klip_latar_belakang()` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L579-L663))  
**Keterkaitan Dokumen:** UC-03, UC-04, UC-07, UC-08, FR-06, FR-07, FR-08, FR-09

### 1.1 Pemetaan Simpul (*Node Mapping*)
- `N1`: Menerima request pembuatan klip dan menjalankan `cek_otorisasi_pengguna()`
- `N2` (*Predikat 1*): Apakah otorisasi gagal (`galat_auth == True`)?
- `N3`: Kembalikan respons `HTTP 401 / 403`
- `N4` (*Predikat 2*): Apakah `validasi_tautan_youtube()` bernilai `False`?
- `N5`: Kembalikan respons `HTTP 400` (*"Hanya mendukung URL YouTube"*)
- `N6` (*Predikat 3*): Apakah `apakah_free AND sisa_kuota <= 0`?
- `N7`: Kembalikan respons `HTTP 402` (*"Kuota gratis Anda habis..."*)
- `N8` (*Predikat 4*): Apakah `apakah_free == True` (`User Free`)?
- `N9`: Eksekusi `UPDATE users SET sisa_kuota = sisa_kuota - 1` dan tandai `has_watermark = 1`
- `N10`: Simpan baris awal `Processing` dan jalankan worker `potong_video_vertikal(...)`
- `N11` (*Predikat 5*): Apakah render FFmpeg `berhasil == True`?
- `N12A`: Simpan status `Completed`, `has_watermark`, `has_subtitle`, dan `subtitle_lang`
- `N12B`: Simpan status `Failed` ke `video_clips` dan `process_logs`
- `N13`: Akhir eksekusi alur (*End*)

### 1.2 Control Flow Graph (CFG) WB-01
```mermaid
flowchart TD
    N1["N1: Terima Request create-clip"] --> N2{"N2: galat_auth?"}
    N2 -- "Ya" --> N3["N3: Return 401/403"]
    N3 --> N13(["N13: Selesai"])
    N2 -- "Tidak" --> N4{"N4: URL YouTube Tidak Valid?"}
    N4 -- "Ya" --> N5["N5: Return 400"]
    N5 --> N13
    N4 -- "Tidak" --> N6{"N6: User Free & Kuota <= 0?"}
    N6 -- "Ya" --> N7["N7: Return 402 Upgrade"]
    N7 --> N13
    N6 -- "Tidak" --> N8{"N8: apakah_free == True?"}
    N8 -- "Ya" --> N9["N9: Kurangi Kuota -1 & Watermark=1"]
    N9 --> N10["N10: Eksekusi Worker FFmpeg"]
    N8 -- "Tidak (Premium)" --> N10
    N10 --> N11{"N11: Render FFmpeg Berhasil?"}
    N11 -- "Ya" --> N12A["N12A: Update Status Completed"]
    N12A --> N13
    N11 -- "Tidak" --> N12B["N12B: Update Status Failed"]
    N12B --> N13
```

### 1.3 Perhitungan Cyclomatic Complexity
- Jumlah Simpul ($N$) = $14$
- Jumlah Busur ($E$) = $18$
- Jumlah Simpul Predikat ($P$) = $5$ (`N2`, `N4`, `N6`, `N8`, `N11`)

$$V(G) = E - N + 2 = 18 - 14 + 2 = 6$$

$$V(G) = P + 1 = 5 + 1 = 6$$

### 1.4 Jalur Independen (*Independent Paths*) & Hasil Uji Jalur WB-01

| ID Jalur | Rute Jalur Independen | Kondisi Uji | Ekspektasi Sesuai Dokumen | Hasil Aktual pada Kode | Status |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **WB-01-P1** | `N1 -> N2 -> N3 -> N13` | Tanpa Bearer Token / Akun `Banned` | Ditolak `401` / `403` | Ditolak `401` / `403` | **PASS** |
| **WB-01-P2** | `N1 -> N2 -> N4 -> N5 -> N13` | URL bukan domain YouTube | Ditolak `400` | Ditolak `400` | **PASS** |
| **WB-01-P3** | `N1 -> N2 -> N4 -> N6 -> N7 -> N13` | `User Free` dengan `sisa_kuota == 0` | Ditolak `402` (minta Upgrade Premium) | Ditolak `402` | **PASS** |
| **WB-01-P4** | `N1 -> N2 -> N4 -> N6 -> N8 -> N10 -> N11 -> N12A -> N13` | `User Premium` memotong klip dengan `add_subtitle=True`, `translate_id=True` | Tanpa watermark (`0`), `has_subtitle=1`, `subtitle_lang='id'` | Sesuai (`has_watermark=0`, `has_subtitle=1`, `subtitle_lang='id'`) | **PASS** |
| **WB-01-P5** | `N1 -> N2 -> N4 -> N6 -> N8 -> N9 -> N10 -> N11 -> N12A -> N13` | `User Free` mengirim `add_subtitle=True`, `translate_id=True` | `has_watermark=1`, **namun `has_subtitle` wajib `0` dan `subtitle_lang='orig'`** (fitur eksklusif Premium pada FR-09, UC-07, UC-08) | **CACAT STRUKTURAL:** Pada `N10` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1714-L1715)), argumen `opsi_subtitle` & `opsi_terjemah` dikirim ke thread tanpa dicek `not apakah_free`, sehingga `N12A` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L646-L647)) tetap merender *hardsub* dan menyimpan `has_subtitle=1` bagi `User Free` | **FAIL** |
| **WB-01-P6** | `N1 -> N2 -> N4 -> N6 -> N8 -> N9 -> N10 -> N11 -> N12B -> N13` | `User Free` mengalami gagal render FFmpeg (`berhasil == False`) | Status `Failed` dan **kuota pengguna tidak berkurang** (UC-04 Exc. 2.3/2.4) | **CACAT STRUKTURAL:** Kuota telanjur dikurangi di `N9` sebelum `N10`, dan simpul `N12B` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L651-L660)) tidak mengembalikan `sisa_kuota + 1` | **FAIL** |

---

## 2. Modul WB-02: Validasi Keamanan Pembayaran & Webhook Midtrans
**Lokasi Kode:** `selesaikan_pembayaran_midtrans()` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1260-L1319)) & Endpoint Transaksi ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1888-L2001))  
**Keterkaitan Dokumen:** UC-06, FR-10, FR-11, NFR-03

### 2.1 Control Flow Graph (CFG) WB-02
```mermaid
flowchart TD
    N1["N1: Cari order_id di Tabel transactions"] --> N2{"N2: Transaksi Tidak Ditemukan?"}
    N2 -- "Ya" --> N3["N3: Return 404"]
    N3 --> N12(["N12: Selesai"])
    N2 -- "Tidak" --> N4["N4: Hitung signature_valid SHA-512"]
    N4 --> N5{"N5: signature_key Ada & Tidak Cocok?"}
    N5 -- "Ya" --> N6["N6: Return 403 Signature Invalid"]
    N6 --> N12
    N5 -- "Tidak" --> N7{"N7: Status capture / settlement / success?"}
    N7 -- "Ya" --> N8["N8: Update Transaksi success & Upgrade User ke Premium (Kuota 999)"]
    N8 --> N12
    N7 -- "Tidak" --> N9{"N9: Status pending?"}
    N9 -- "Ya" --> N10A["N10A: Update Transaksi pending (Akun Tetap Free)"]
    N10A --> N12
    N9 -- "Tidak" --> N10B["N10B: Update Transaksi failed (Akun Tetap Free)"]
    N10B --> N12
```

### 2.2 Perhitungan Cyclomatic Complexity
- Jumlah Simpul ($N$) = $12$
- Jumlah Busur ($E$) = $15$
- Jumlah Simpul Predikat ($P$) = $4$ (`N2`, `N5`, `N7`, `N9`)

$$V(G) = E - N + 2 = 15 - 12 + 2 = 5$$

$$V(G) = P + 1 = 4 + 1 = 5$$

### 2.3 Jalur Independen & Hasil Uji Jalur WB-02

| ID Jalur | Rute Jalur Independen | Kondisi Uji | Ekspektasi Sesuai Dokumen | Hasil Aktual pada Kode | Status |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **WB-02-P1** | `N1 -> N2 -> N3 -> N12` | `order_id` tidak terdaftar | Return `404 Not Found` | Return `404` | **PASS** |
| **WB-02-P2** | `N1 -> N2 -> N4 -> N5 -> N6 -> N12` | `signature_key` diisi string palsu | Return `403 Forbidden`, akun tetap `Free` | Return `403`, akun tetap `Free` | **PASS** |
| **WB-02-P3** | `N1 -> N2 -> N4 -> N5 -> N7 -> N8 -> N12` | Webhook valid SHA-512 dengan `settlement` | Transaksi `success`, akun naik ke `Premium` (`sisa_kuota = 999`) | Akun naik ke `Premium`, `sisa_kuota = 999` | **PASS** |
| **WB-02-P4** | `N1 -> N2 -> N4 -> N5 -> N7 -> N9 -> N10A -> N12` | Status transaksi `pending` | Transaksi `pending`, akun tetap `Free` | Akun tetap `Free` | **PASS** |
| **WB-02-P5** | `N1 -> N2 -> N4 -> N5 -> N7 -> N9 -> N10B -> N12` | Status transaksi `expire` / `cancel` / `deny` | Transaksi `failed`, akun tetap `Free` | Akun tetap `Free` | **PASS** |
| **WB-02-Audit** | Kondisional Simpul `N5`: `if signature_key and signature_key != signature_valid:` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1279)) | Webhook dikirim **tanpa** atribut `signature_key` (`None`), atau dipanggil via `/api/transactions/simulate-upgrade` | Wajib ditolak `403` sesuai `NFR-03` (wajib membandingkan `Signature Key`) | **CELAH LOGIKA KEAMANAN:** Karena menggunakan operator `if signature_key and ...`, ketika `signature_key` dikosongkan (`None` atau `""`), predikat `N5` bernilai `False` dan meloloskan perubahan status menjadi `Premium` tanpa tanda tangan SHA-512! | **FAIL** |

---

## 3. Modul WB-03: Middleware Autentikasi JWT & Otorisasi Role Admin
**Lokasi Kode:** `cek_otorisasi_pengguna()` & `cek_hak_akses_admin()` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L747-L777))  
**Keterkaitan Dokumen:** UC-02, UC-09 s.d. UC-17, FR-02, FR-12

### 3.1 Control Flow Graph (CFG) WB-03
```mermaid
flowchart TD
    N1["N1: Baca Header Authorization"] --> N2{"N2: Tanpa Prefix Bearer?"}
    N2 -- "Ya" --> N3["N3: Return 401 Token Tidak Ditemukan"]
    N3 --> N12(["N12: Selesai"])
    N2 -- "Tidak" --> N4{"N4: Dekode/Signature/Exp JWT Gagal?"}
    N4 -- "Ya" --> N5["N5: Return 401 Token Invalid/Expired"]
    N5 --> N12
    N4 -- "Tidak" --> N6{"N6: User Tidak Ditemukan di DB?"}
    N6 -- "Ya" --> N7["N7: Return 401 User Tidak Ditemukan"]
    N7 --> N12
    N6 -- "Tidak" --> N8{"N8: is_active == 0 atau Banned?"}
    N8 -- "Ya" --> N9["N9: Return 403 Akun Dinonaktifkan"]
    N9 --> N12
    N8 -- "Tidak" --> N10{"N10: role != admin?"}
    N10 -- "Ya" --> N11A["N11A: Return 403 Khusus Admin"]
    N11A --> N12
    N10 -- "Tidak" --> N11B["N11B: Akses Admin Diizinkan"]
    N11B --> N12
```

### 3.2 Perhitungan Cyclomatic Complexity
- Jumlah Simpul ($N$) = $13$
- Jumlah Busur ($E$) = $17$
- Jumlah Simpul Predikat ($P$) = $5$ (`N2`, `N4`, `N6`, `N8`, `N10`)

$$V(G) = E - N + 2 = 17 - 13 + 2 = 6$$

$$V(G) = P + 1 = 5 + 1 = 6$$

### 3.3 Jalur Independen & Hasil Uji Jalur WB-03

| ID Jalur | Rute Jalur Independen | Kondisi Uji | Hasil Aktual | Status |
| :---: | :--- | :--- | :--- | :---: |
| **WB-03-P1** | `N1 -> N2 -> N3 -> N12` | Request tanpa header `Authorization` | `HTTP 401` | **PASS** |
| **WB-03-P2** | `N1 -> N2 -> N4 -> N5 -> N12` | Token JWT dimodifikasi / kedaluwarsa (`exp < now`) | `HTTP 401` | **PASS** |
| **WB-03-P3** | `N1 -> N2 -> N4 -> N6 -> N7 -> N12` | Token milik `user_id` yang sudah dihapus dari DB | `HTTP 401` | **PASS** |
| **WB-03-P4** | `N1 -> N2 -> N4 -> N6 -> N8 -> N9 -> N12` | Token milik akun yang baru saja di-*Ban* (`is_active = 0`) | `HTTP 403` (*force block* aktif seketika) | **PASS** |
| **WB-03-P5** | `N1 -> N2 -> N4 -> N6 -> N8 -> N10 -> N11A -> N12` | `User Free` atau `User Premium` mengakses `/api/admin/*` | `HTTP 403` | **PASS** |
| **WB-03-P6** | `N1 -> N2 -> N4 -> N6 -> N8 -> N10 -> N11B -> N12` | `Admin` mengakses `/api/admin/*` | `HTTP 200` (Diizinkan) | **PASS** |

---

## 4. Modul WB-04: Manajemen Status Pengguna & Proteksi Akun Admin
**Lokasi Kode:** `perbarui_status_pengguna()` ([main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L875-L945))  
**Keterkaitan Dokumen:** UC-11, UC-12, FR-12

### 4.1 Control Flow Graph (CFG) WB-04
```mermaid
flowchart TD
    N1["N1: Query Target user_id di DB"] --> N2{"N2: User Tidak Ada?"}
    N2 -- "Ya" --> N3["N3: Return 404"]
    N3 --> N12(["N12: Selesai"])
    N2 -- "Tidak" --> N4{"N4: Ubah Paket pada Akun Admin?"}
    N4 -- "Ya" --> N5["N5: Return 400 Admin Tidak Dapat Diubah"]
    N5 --> N12
    N4 -- "Tidak" --> N6{"N6: Nilai Paket Bukan Free/Premium?"}
    N6 -- "Ya" --> N7["N7: Return 400 Status Invalid"]
    N7 --> N12
    N6 -- "Tidak" --> N8{"N8: Nonaktifkan Admin Utama?"}
    N8 -- "Ya" --> N9["N9: Return 400 Proteksi Admin Utama"]
    N9 --> N12
    N8 -- "Tidak" --> N10["N10: Update account_status, is_active, & sisa_kuota"]
    N10 --> N12
```

### 4.2 Perhitungan Cyclomatic Complexity
- Jumlah Simpul ($N$) = $11$, Jumlah Busur ($E$) = $14$, Jumlah Predikat ($P$) = $4$

$$V(G) = 14 - 11 + 2 = 5 \quad \text{dan} \quad P + 1 = 4 + 1 = 5$$

### 4.3 Jalur Independen & Hasil Uji Jalur WB-04

| ID Jalur | Rute Jalur Independen | Kondisi Uji | Hasil Aktual | Status |
| :---: | :--- | :--- | :--- | :---: |
| **WB-04-P1** | `N1 -> N2 -> N3 -> N12` | `id_target = 999999` (tidak ada) | `HTTP 404` | **PASS** |
| **WB-04-P2** | `N1 -> N2 -> N4 -> N5 -> N12` | Ubah `account_status` milik akun ber-`role='admin'` | `HTTP 400` | **PASS** |
| **WB-04-P3** | `N1 -> N2 -> N4 -> N6 -> N7 -> N12` | Kirim `account_status = 'VIP'` | `HTTP 400` | **PASS** |
| **WB-04-P4** | `N1 -> N2 -> N4 -> N6 -> N8 -> N9 -> N12` | Kirim `is_active = 0` untuk `admin@smartcut.com` | `HTTP 400` | **PASS** |
| **WB-04-P5** | `N1 -> N2 -> N4 -> N6 -> N8 -> N10 -> N12` | Ubah `User Free` ke `Premium` atau `Ban` user biasa | `HTTP 200`, data & kuota terbarui | **PASS** |

*Catatan Inspeksi Baris 907–908:* Saat menurunkan user dari `Premium` (`kuota = 999`) kembali ke `Free`, kode menulis `kuota_akhir = 2` secara *hardcode* alih-alih membaca `ambil_kuota_global_free()` dari `system_configs` apabila Admin sebelumnya telah mengubah kuota global Free (misal menjadi `5` pada `UC-17`).

---

## 5. Modul WB-05: Pembersihan Penyimpanan Server (`bersihkan_file_klip_lama`) & Validasi Konfigurasi (`UC-15`, `UC-16`, `UC-17`)
**Lokasi Kode:** [main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1028-L1053) dan [main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py#L1411-L1491)

### 5.1 Control Flow Graph (CFG) `bersihkan_file_klip_lama()`
```mermaid
flowchart TD
    N1["N1: Hitung detik_batas = batas_hari * 86400"] --> N2{"N2: Loop Berkas di FOLDER_KLIP?"}
    N2 -- "Ada Berkas" --> N3{"N3: usia_detik >= detik_batas ATAU batas_hari == 0?"}
    N3 -- "Ya" --> N4["N4: Hapus File Fisik & UPDATE status_process='Archived'"]
    N4 --> N2
    N3 -- "Tidak" --> N2
    N2 -- "Selesai Loop" --> N5{"N5: bersihkan_temp == True?"}
    N5 -- "Ya" --> N6["N6: Hapus Seluruh Berkas di FOLDER_SEMENTARA"]
    N6 --> N7(["N7: Commit DB & Return Laporan Purge"])
    N5 -- "Tidak" --> N7
```

### 5.2 Perhitungan Cyclomatic Complexity
- Jumlah Simpul ($N$) = $7$, Jumlah Busur ($E$) = $9$, Jumlah Predikat ($P$) = $3$ (`N2`, `N3`, `N5`)

$$V(G) = 9 - 7 + 2 = 4 \quad \text{dan} \quad P + 1 = 3 + 1 = 4$$

### 5.3 Hasil Uji Jalur WB-05 & Inspeksi Kode Konfigurasi (`UC-16` & `UC-17`)

| ID Jalur / Fungsi | Kondisi Uji | Ekspektasi Sesuai Dokumen | Hasil Aktual pada Kode | Status |
| :---: | :--- | :--- | :--- | :---: |
| **WB-05-P1** | Folder klip kosong, `bersihkan_temp=False` | Tidak ada file dihapus, namun sesuai UC-15 Exc. 2.1 wajib memberi pesan *"Tidak ada file klip video lama yang perlu dihapus"* | Mengembalikan `deleted_clips_count=0`, namun pesan respons tetap *"Pembersihan penyimpanan server berhasil (0 berkas klip dihapus...)"* | **FAIL** |
| **WB-05-P2** | File klip berumur 10 hari (`< 30 hari`), `batas_hari=30` | File tidak dihapus | File aman tidak terhapus | **PASS** |
| **WB-05-P3** | File klip berumur 35 hari (`>= 30 hari`), `batas_hari=30` | File fisik terhapus & status DB menjadi `'Archived'` | File fisik terhapus; namun di `App.jsx` baris 2528 status `'Archived'` jatuh ke cabang `else` sehingga ditampilkan sebagai badge merah `'Failed'` | **FAIL (UI)** |
| **WB-05-P4** | `bersihkan_temp=True` dengan berkas di `storage/temp/` | Berkas sementara terhapus & `freed_bytes` bertambah | Berkas temp terhapus akurat | **PASS** |
| **WB-05-Cfg** | `perbarui_pengaturan_sistem(premium_price=-25000)` & `atur_kuota_global_pengguna_free(-5)` | Memiliki cabang predikat penolakan `HTTP 400` bila input negatif/bukan bilangan bulat (UC-16 Exc. 3.1 & UC-17 Exc. 2.1) | **TIDAK ADA SIMPUL PREDIKAT VALIDASI:** Kode langsung mengeksekusi `max(1000, int(...))` dan `max(0, int(...))` tanpa mengembalikan error validasi | **FAIL** |

---

## 6. Rekapitulasi Cakupan Pengujian White Box

| Modul | Fungsi Target | $V(G)$ | Total Jalur Diuji | Jalur Sesuai (`PASS`) | Temuan Cacat Logika (`FAIL`) |
| :---: | :--- | :---: | :---: | :---: | :---: |
| **WB-01** | `create-clip` & `proses_klip_latar_belakang` | 6 | 6 | 4 | 2 (`User Free` tembus fitur subtitle; kuota tidak kembali saat `Failed`) |
| **WB-02** | `selesaikan_pembayaran_midtrans` | 5 | 6 | 5 | 1 (`signature_key` kosong/None lolos verifikasi SHA-512) |
| **WB-03** | `cek_otorisasi_pengguna` & `cek_hak_akses_admin` | 6 | 6 | 6 | 0 |
| **WB-04** | `perbarui_status_pengguna` | 5 | 5 | 5 | 0 (1 catatan minor hardcode kuota `2`) |
| **WB-05** | `bersihkan_file_klip_lama` & `perbarui_pengaturan_sistem` | 4 | 5 | 2 | 3 (pesan 0 file purge, badge `Archived` jadi `Failed`, ketiadaan predikat penolakan input negatif) |
| **Total** | **5 Modul Inti** | **26** | **28** | **22** | **6 Temuan Struktural** |
