# DOKUMEN PENGUJIAN BLACK BOX (BLACK BOX TESTING)
## Sistem Informasi Web SmartCut

- **Tanggal Pengujian:** 5 Desember 2026
- **Metode Pengujian:**
  1. *Equivalence Partitioning* (EP)
  2. *Boundary Value Analysis* (BVA)
  3. *Decision Table Testing* (Khusus Hak Akses `User Free` vs `User Premium` vs `Admin`)
  4. *Use Case / Functional UI-API Integration Testing*
- **Dokumen Acuan:** SRS v1.0, SDD, Use Case Diagram (`USECASE BENAR MENURUTKU.drawio.pdf`), & Use Case Description Revisi Final (UC-01 s.d. UC-17)
- **Prinsip Pengujian:** Pengujian dilakukan dari perspektif eksternal (masukan -> keluaran antarmuka web dan endpoint HTTP) **tanpa memperbaiki kode terlebih dahulu** apabila ditemukan ketidaksesuaian terhadap dokumen spesifikasi.

---

## 1. Pengujian Equivalence Partitioning (EP)

Pengujian ini membagi domain input ke dalam kelas partisi **Valid** dan **Tidak Valid** untuk memastikan setiap kelas ditangani sesuai aturan bisnis SRS dan Use Case Description.

| ID EP | Modul / Fitur | Kelas Partisi Input | Contoh Data Uji | Keluaran yang Diharapkan | Keluaran Aktual | Status |
| :---: | :--- | :--- | :--- | :--- | :--- | :---: |
| **EP-01** | Registrasi Nama (UC-01) | Valid: Teks alfabet tidak kosong | `"Nur Fajri Azhar"` | Diterima (`201 Created`) | Diterima (`201 Created`) | **PASS** |
| **EP-02** | Registrasi Nama (UC-01) | Tidak Valid: Kosong / hanya spasi | `"   "` | Ditolak (`400 Bad Request`) | **Tetap diterima (`201 Created`)** dengan `nama=""` | **FAIL** |
| **EP-03** | Format Email (FR-01, UC-01) | Valid: Pola `akun@domain.tld` | `"fajri@itk.ac.id"` | Diterima | Diterima | **PASS** |
| **EP-04** | Format Email (FR-01, UC-01) | Tidak Valid: Tanpa `@` atau domain | `"fajri.itk.ac.id"` | Ditolak (`400` Format tidak valid) | Ditolak (`400`) | **PASS** |
| **EP-05** | URL Video (FR-03, UC-03) | Valid: Domain `youtube.com/watch?v=` | `"https://www.youtube.com/watch?v=dQw4w9WgXcQ"` | Diterima (`200`), tampil judul & thumbnail di UI | API menerima (`200`), namun **UI gagal menampilkan judul & thumbnail** (beda key JSON) | **FAIL** |
| **EP-06** | URL Video (FR-03, UC-03) | Valid: Domain pendek `youtu.be/` & `/shorts/` | `"https://youtu.be/dQw4w9WgXcQ"` | Diterima (`200`) | API menerima (`200`) | **PASS** |
| **EP-07** | URL Video (FR-03, UC-03) | Tidak Valid: Domain pihak ketiga lain | `"https://instagram.com/reel/abc123"` | Ditolak (`400` Hanya URL YouTube) | Ditolak (`400`) dan muncul pesan merah di UI | **PASS** |
| **EP-08** | Metode Bayar Midtrans (FR-10, UC-06) | Valid: `QRIS` | Pilih tab `QRIS` | Tampil gambar QRIS resmi Midtrans + tombol Salin URL QR & Download QR | Tampil gambar QRIS resmi `api.sandbox.midtrans.com` | **PASS** |
| **EP-09** | Metode Bayar Midtrans (UC-06) | Valid: `BCA Virtual Account` | Pilih tab `BCA Virtual Account` | Tampil nomor BCA VA resmi Midtrans + tombol Salin | Tampil nomor BCA VA 23 digit resmi Midtrans | **PASS** |
| **EP-10** | Filter Status Transaksi Admin (UC-13) | Valid: `Semua`, `Sukses`, `Pending`, `Gagal` | Klik tombol filter `Sukses` | Hanya menampilkan baris dengan `payment_status = 'success'` | Menyaring baris secara akurat | **PASS** |

---

## 2. Pengujian Boundary Value Analysis (BVA)

Pengujian ini memeriksa nilai tepat di batas minimum, tepat pada batas, dan tepat di atas/bawah batas yang ditetapkan pada dokumen SRS.

| ID BVA | Parameter & Acuan Dokumen | Batas Spesifikasi | Nilai Uji | Ekspektasi Sistem | Hasil Aktual Sistem | Status |
| :---: | :--- | :--- | :---: | :--- | :--- | :---: |
| **BVA-01** | Panjang Password (FR-01, UC-01) | Minimal 8 karakter | `7` karakter (`"Abcdef1"`) | Ditolak (`400` minimal 8 karakter) | Ditolak (`400`) | **PASS** |
| **BVA-02** | Panjang Password (FR-01, UC-01) | Minimal 8 karakter | `8` karakter (`"Abcdef12"`) | Diterima (`201 Created`) | Diterima (`201 Created`) | **PASS** |
| **BVA-03** | Panjang Password (FR-01, UC-01) | Minimal 8 karakter | `9` karakter (`"Abcdef123"`) | Diterima (`201 Created`) | Diterima (`201 Created`) | **PASS** |
| **BVA-04** | Sisa Kuota `User Free` (FR-07, UC-04) | Maks 2 klip (`sisa_kuota > 0`) | `sisa_kuota = 2` -> potong klip | Diizinkan (`202`), sisa menjadi `1` | Diizinkan (`202`), sisa menjadi `1` | **PASS** |
| **BVA-05** | Sisa Kuota `User Free` (FR-07, UC-04) | Maks 2 klip (`sisa_kuota > 0`) | `sisa_kuota = 1` -> potong klip | Diizinkan (`202`), sisa menjadi `0` | Diizinkan (`202`), sisa menjadi `0` | **PASS** |
| **BVA-06** | Sisa Kuota `User Free` (FR-07, UC-04) | Habis (`sisa_kuota == 0`) | `sisa_kuota = 0` -> potong klip | Ditolak (`402`), buka modal Upgrade Premium | Ditolak (`402`), modal Upgrade terbuka | **PASS** |
| **BVA-07** | Durasi Segmen Klip AI (FR-05, UC-04) | $30 \le \text{durasi} \le 60$ detik | Video durasi `600` detik | Durasi hasil segmen di antara 30–60 detik | Menghasilkan `32` s.d. `45` detik (di dalam rentang) | **PASS** |
| **BVA-08** | Umur File Purge Server (FR-13, UC-15) | Hapus file $\ge 30$ hari | File umur `29` hari (`batas=30`) | File **tidak** dihapus | File tetap aman di `storage/clips/` | **PASS** |
| **BVA-09** | Umur File Purge Server (FR-13, UC-15) | Hapus file $\ge 30$ hari | File umur `30` / `31` hari (`batas=30`) | File **dihapus** dari disk | File fisik terhapus dari disk | **PASS** |
| **BVA-10** | Harga Paket Premium (UC-16) | Angka positif $\ge \text{Rp } 1.000$ | `0` atau `-25000` | Ditolak (`400` Nominal harga tidak valid) | **Tidak ditolak**; disimpan sebagai `1000` (`HTTP 200`) | **FAIL** |
| **BVA-11** | Harga Paket Premium (UC-16) | Angka positif $\ge \text{Rp } 1.000$ | `1000` dan `39000` | Diterima (`200 OK`) | Diterima (`200 OK`) | **PASS** |
| **BVA-12** | Batas Kuota Gratis (UC-17) | Bilangan bulat non-negatif ($\ge 0$) | `-1` dan `-5` | Ditolak (`400` Nilai kuota harus bulat positif) | **Tidak ditolak**; diubah menjadi `0` (`HTTP 200`) | **FAIL** |

---

## 3. Decision Table Testing: Matriks Keputusan `User Free` vs `User Premium` vs `Admin`

Tabel keputusan ini menguji aturan bisnis paling krusial dalam dokumen **SRS Bab 1.3**, **FR-07 s.d. FR-12**, dan **Use Case Diagram (`USECASE BENAR MENURUTKU.drawio.pdf`)** mengenai perbedaan hak akses antara Pengguna Biasa (`User Free`), Pengguna Berbayar (`User Premium`), Pengguna Terblokir (`Banned`), dan `Admin`.

| Kondisi / Aksi | Aturan R1 | Aturan R2 | Aturan R3 | Aturan R4 | Aturan R5 | Aturan R6 | Aturan R7 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Kondisi 1: Role & Paket Aktor** | `User Free` | `User Free` | `User Free` | `User Premium` | `User Premium` | `User Banned` | `Admin` |
| **Kondisi 2: Sisa Kuota Klip** | $> 0$ | $= 0$ | $> 0$ | $999$ (Unlimited) | $999$ (Unlimited) | $> 0$ | Penuh |
| **Kondisi 3: Opsi Auto Subtitle (UC-07)** | Tidak Aktif | Tidak Aktif | **Dicoba Aktif** | **Aktif** | **Tidak Aktif** | - | - |
| **Kondisi 4: Opsi Terjemah ID (UC-08)** | Tidak Aktif | Tidak Aktif | **Dicoba Aktif** | **Aktif** | **Dicoba Aktif** | - | - |
| **Ekspektasi 1: Pemotongan Klip (UC-04)** | Diizinkan | Ditolak + Modal Upgrade | Diizinkan (hanya potong biasa) | Diizinkan | Diizinkan | Ditolak Login/API `403` | Diizinkan |
| **Ekspektasi 2: Watermark Video (FR-08)** | **Ya (`WM=1`)** | - | **Ya (`WM=1`)** | **Tidak (`WM=0`)** | **Tidak (`WM=0`)** | - | Tidak |
| **Ekspektasi 3: Render Subtitle & Terjemahan (FR-09)** | Tidak | - | **DILARANG (`Sub=0, orig`)** | **Diizinkan (`Sub=1, id`)** | **Diabaikan (`Sub=0, orig`)** | - | Diizinkan |
| **Ekspektasi 4: Akses Statistik Bisnis/Omzet (UC-09)** | **Dilarang** | **Dilarang** | **Dilarang** | **Dilarang** | **Dilarang** | **Dilarang** | **Diizinkan** |
| **Hasil Aktual Sistem Saat Ini** | Sesuai (kecuali lihat tab Overview) | Sesuai (`402` + Modal) | **GAGAL:** UI mengizinkan toggle & FFmpeg tetap merender subtitle bagi `User Free`! | Sesuai (`WM=0, Sub=1, id`), namun tab Overview tampil | **GAGAL:** `subtitle_lang` tetap jadi `'id'` walau Auto Subtitle mati! | Sesuai (`403`) | Sesuai |
| **Status Aturan Keputusan** | **FAIL (R1-UI)** | **PASS** | **FAIL (Kritis)** | **PASS (Core)** | **FAIL** | **PASS** | **PASS** |

---

## 4. Pengujian Fungsional Antarmuka & Integrasi End-to-End (UI <-> Backend)

Selain pengujian logika bisnis di atas, pengujian Black Box pada antarmuka [frontend/src/App.jsx](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/frontend/src/App.jsx) terhadap respons [backend/main.py](file:///C:/Users/ASUS/.gemini/antigravity/scratch/web-smartcut/backend/main.py) menemukan ketidaksinkronan kontrak data (*API contract mismatch*) berikut:

| ID BB-UI | Halaman / Komponen UI | Aksi Pengguna | Ekspektasi Fungsional | Temuan Aktual pada Layar | Status |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **BB-UI-01** | Clipper Studio — Input URL YouTube (`UC-03`) | Menempelkan URL YouTube valid | Kotak informasi menampilkan gambar thumbnail asli & judul video YouTube | Judul kosong & gambar memakai ikon placeholder karena `App.jsx` membaca `infoVideo.title` & `infoVideo.thumbnail`, sedangkan backend mengirim `video_title` & `thumbnail_url` | **FAIL** |
| **BB-UI-02** | Clipper Studio — Panel Pengaturan Output (`UC-07`, `UC-08`) | Login sebagai `User Free` lalu melihat panel kanan Studio | Switch **Auto Subtitle** & **Terjemah Bahasa Indonesia** terkunci / berlabel khusus Premium | Kedua switch terbuka bebas bagi `User Free`, bahkan `Auto Subtitle` bernilai aktif (`true`) sejak awal halaman dimuat | **FAIL** |
| **BB-UI-03** | Clipper Studio — Pemutar Video Hasil (`UC-04`) | Menunggu proses klip selesai (`Completed`) | Pemutar `<video>` memutar klip hasil potongan | Pemutar `<video>` tidak muncul karena `App.jsx` baris 1478 memeriksa `klipAktif.video_url`, padahal backend mengirim `klipAktif.download_url` | **FAIL** |
| **BB-UI-04** | Clipper Studio & Clip Library — Tombol **Unduh MP4** (`UC-05`) | Menekan tombol **Unduh MP4** pada klip `Completed` | Browser mengunduh berkas `.mp4` | Browser menerima JSON error `404` karena tautan `<a href>` mengarah ke `/api/videos/{id}/download` (terbalik dari rute backend `/api/videos/download/{id}`) | **FAIL** |
| **BB-UI-05** | Sidebar Menu `Overview` (`UC-09`) | Login sebagai `User Free` atau `User Premium` lalu klik tab `Overview` | Pengguna biasa hanya melihat statistik klip pribadinya atau tidak melihat omzet sistem | Tab `Overview` menampilkan kartu metrik Admin: **Total Pengguna (`4`)**, **Pelanggan Premium (`2`)**, dan **Estimasi Omzet (`Rp 117.000`)** kepada pengguna biasa | **FAIL** |
| **BB-UI-06** | Modal Pembayaran Midtrans (`UC-06`) | Klik **Upgrade** -> **Lanjutkan Pembayaran** (QRIS & BCA VA) | Tampil QRIS resmi Midtrans + tombol Salin URL QR & Download QR, atau BCA VA resmi, tanpa tombol simulasi lokal | QRIS resmi & BCA VA resmi tampil bersih, dapat dipindai di simulator Midtrans, dan status terverifikasi otomatis | **PASS** |
| **BB-UI-07** | Admin — Tabel Audit Klip (`UC-14` & `UC-15`) | Admin menekan tombol **Unduh** atau melihat klip yang sudah di-*purge* (`Archived`) | Tombol Unduh mengunduh `.mp4`; klip yang sudah di-*purge* berlabel `Archived` | Tombol Unduh mengarah ke `/api/clips/{id}/download` (`404`), dan klip berstatus `Archived` tampil dengan badge merah `Failed` | **FAIL** |
| **BB-UI-08** | Clipper Studio — Pilihan Rasio `Landscape 16:9` & `Gaya Subtitle` | Memilih `Landscape 16:9` atau mengganti gaya `clean`/`bold`/`karaoke` | Jika ditampilkan di UI, hasil video mengikuti pilihan pengguna (atau opsi disembunyikan sesuai batasan SRS 2.4 yaitu khusus vertikal 9:16) | Backend mengabaikan field `aspect_ratio` dan `subtitle_style` (selalu merender `480x854` vertikal 9:16 dengan warna teks kuning tunggal) | **FAIL** |

---

## 5. Daftar Rekapitulasi Temuan Ketidaksesuaian (*Master Defect Log*)

Seluruh temuan di bawah ini **belum diperbaiki pada kode sumber** sesuai instruksi, sehingga siap diverifikasi terlebih dahulu sebelum masuk ke tahap perbaikan kode (*bug fixing*):

| Kode Defect | Tingkat Keparahan | Aktor Terdampak | Acuan Dokumen | Ringkasan Ketidaksesuaian (*Defect Summary*) | Lokasi Berkas & Baris |
| :---: | :---: | :---: | :---: | :--- | :--- |
| **DEF-01** | **Kritis** | `User Free` vs `User Premium` | SRS 1.3, FR-09, UC-07, UC-08 | `User Free` dapat mengakses toggle **Auto Subtitle** & **Terjemah Bahasa Indonesia** di UI, serta backend FFmpeg tetap merender *hardsub* dan menyimpan `has_subtitle=1`, `subtitle_lang='id'` bagi `User Free`. | `frontend/src/App.jsx` (1597–1638) & `backend/main.py` (1714–1715, 618–647) |
| **DEF-02** | **Kritis** | `User Free`, `User Premium` | UC-04, UC-05 | Tombol **Unduh MP4** di Studio, Overview, dan Clip Library mengarah ke `/api/videos/{id}/download` (`404`), serta pemutar `<video>` membaca `video_url` alih-alih `download_url`. | `frontend/src/App.jsx` (1478, 1543, 1779, 1886) |
| **DEF-03** | **Kritis** | Keamanan / `User Free` | NFR-03, UC-06 | Endpoint lama `/api/transactions/simulate-upgrade` & `/api/transactions/verify-payment` masih aktif tanpa validasi pembayaran Midtrans, serta `selesaikan_pembayaran_midtrans` meloloskan webhook bila `signature_key` bernilai `None`/kosong. | `backend/main.py` (1279, 1888, 1989) |
| **DEF-04** | **Mayor** | `User Free`, `User Premium` | SRS 6.9, UC-09 | Menu `Overview` yang menampilkan metrik internal bisnis Admin (Total Pengguna, Pelanggan Premium, Estimasi Omzet Rp 117.000) ikut tampil pada akun `User Free` dan `User Premium`. | `frontend/src/App.jsx` (1030, 1673–1744) |
| **DEF-05** | **Mayor** | `User Premium` | UC-08 Precond. & Exc. 1.1 | Opsi **Terjemah Bahasa Indonesia** dapat diaktifkan baik di UI maupun backend meskipun opsi **Auto Subtitle** (`UC-07`) dalam keadaan mati (`false`). | `frontend/src/App.jsx` (1618) & `backend/main.py` (597, 647) |
| **DEF-06** | **Mayor** | `User Free` | UC-04 Exc. 2.3/2.4 | Apabila proses ekstraksi `yt-dlp` atau render FFmpeg gagal (`Failed`), `sisa_kuota` milik `User Free` yang sudah terpotong di awal tidak dikembalikan (*refund*). | `backend/main.py` (1679, 651–660) |
| **DEF-07** | **Mayor** | Semua Pengguna | UC-05 Flow 2.1 | Endpoint `GET /api/videos/download/{clip_id}` tidak memeriksa autentikasi/kepemilikan klip, sehingga file klip dapat diunduh siapa saja yang menebak angka `clip_id`. | `backend/main.py` (1741–1804) |
| **DEF-08** | **Sedang** | `Admin` | UC-14, UC-15 | Pada tabel Audit Klip Admin, tombol **Unduh** memakai rute `/api/clips/{id}/download` (`404`), dan klip yang telah dibersihkan (`Archived`) ditampilkan sebagai badge merah `Failed`. | `frontend/src/App.jsx` (2528, 2537) |
| **DEF-09** | **Sedang** | `Admin` | UC-16 Exc. 3.1, UC-17 Exc. 2.1 | Input harga langganan negatif/di bawah Rp 1.000 dan batas kuota gratis negatif tidak ditolak dengan `HTTP 400`, melainkan di-*clamp* diam-diam dengan `HTTP 200`. | `backend/main.py` (1033, 1045, 1476) |
| **DEF-10** | **Sedang** | `User Free`, `User Premium` | UC-03 | Kotak pratinjau metadata YouTube membaca `infoVideo.title` & `infoVideo.thumbnail` sedangkan backend mengirim `video_title` & `thumbnail_url`, serta judul klip di Clip Library membaca `klip.title` alih-alih `klip.video_title`. | `frontend/src/App.jsx` (1443, 1450, 1770, 1854) |
| **DEF-11** | **Minor** | `User Free` | UC-01 Exc. 3.1 | Registrasi via API dengan `nama` kosong/spasi (`"   "`) tetap diterima `HTTP 201` tanpa validasi penolakan kolom kosong di backend. | `backend/main.py` (1535–1544) |
| **DEF-12** | **Minor** | `Admin` & Studio UI | SRS 2.4, UC-15 Exc. 2.1 | Pembersihan storage ketika 0 file memenuhi kriteria belum mengembalikan pesan khusus sesuai Exception 2.1, serta tombol `Landscape 16:9` di UI tidak selaras dengan batasan SRS 2.4 (khusus vertikal 9:16). | `backend/main.py` (2242) & `frontend/src/App.jsx` (1580) |
