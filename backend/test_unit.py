import json
import unittest
from main import (
    app,
    buka_koneksi_db,
    enkripsi_sandi,
    cek_kecocokan_sandi,
    buat_token_sesi,
    verifikasi_token_sesi,
    validasi_tautan_youtube,
    format_waktu,
    hitung_segmen_ramai,
    cek_hak_akses_admin,
    ambil_statistik_admin,
    perbarui_status_pengguna,
    perbarui_kuota_pengguna,
    hapus_data_pengguna,
    ambil_daftar_transaksi_admin,
    ambil_daftar_klip_admin,
    ambil_pengaturan_sistem,
    perbarui_pengaturan_sistem,
    hitung_signature_midtrans,
    ambil_info_penyimpanan_server,
    bersihkan_file_klip_lama,
)


async def panggil_endpoint_uji(metode: str, jalur: str, muatan_body: dict = None, token_jwt: str = None):
    daftar_header = [(b"content-type", b"application/json")]
    if token_jwt:
        daftar_header.append((b"authorization", f"Bearer {token_jwt}".encode("utf-8")))

    cakupan = {
        "type": "http",
        "method": metode.upper(),
        "path": jalur,
        "query_string": b"",
        "headers": daftar_header,
    }
    body_mentah = json.dumps(muatan_body).encode("utf-8") if muatan_body is not None else b""
    sudah_dikirim = False

    async def terima_pesan():
        nonlocal sudah_dikirim
        if not sudah_dikirim:
            sudah_dikirim = True
            return {"type": "http.request", "body": body_mentah, "more_body": False}
        return {"type": "http.request", "body": b"", "more_body": False}

    kode_status = 500
    isi_respon = b""

    async def kirim_pesan(pesan):
        nonlocal kode_status, isi_respon
        if pesan["type"] == "http.response.start":
            kode_status = pesan["status"]
        elif pesan["type"] == "http.response.body":
            isi_respon += pesan.get("body", b"")

    await app(cakupan, terima_pesan, kirim_pesan)
    return kode_status, json.loads(isi_respon.decode("utf-8") or "{}")


def jalankan_korutin(korutin):
    try:
        while True:
            korutin.send(None)
    except StopIteration as selesai:
        return selesai.value
    finally:
        korutin.close()


class PengujianUnitSmartCut(unittest.TestCase):
    SANDI_HASH_UJI = None

    def setUp(self):
        if PengujianUnitSmartCut.SANDI_HASH_UJI is None:
            PengujianUnitSmartCut.SANDI_HASH_UJI = enkripsi_sandi("password123")
        sandi_hash = PengujianUnitSmartCut.SANDI_HASH_UJI
        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute("DELETE FROM users WHERE email IN ('user_biasa_uji@itk.ac.id', 'user_banned_uji@itk.ac.id')")
        kursor.execute(
            """
            INSERT INTO users (nama, email, password_hash, role, account_status, is_active, is_verified, sisa_kuota)
            VALUES (?, ?, ?, 'user', 'Free', 1, 1, 2)
            """,
            ("Mahasiswa Uji Biasa", "user_biasa_uji@itk.ac.id", sandi_hash),
        )
        self.id_user_biasa = kursor.lastrowid

        kursor.execute(
            """
            INSERT INTO users (nama, email, password_hash, role, account_status, is_active, is_verified, sisa_kuota)
            VALUES (?, ?, ?, 'user', 'Free', 0, 1, 2)
            """,
            ("Mahasiswa Uji Banned", "user_banned_uji@itk.ac.id", sandi_hash),
        )
        self.id_user_banned = kursor.lastrowid

        kursor.execute("SELECT user_id FROM users WHERE email = 'admin@smartcut.com'")
        self.id_admin = kursor.fetchone()["user_id"]
        koneksi.commit()
        koneksi.close()

    def tearDown(self):
        koneksi = buka_koneksi_db()
        koneksi.execute("DELETE FROM users WHERE email IN ('user_biasa_uji@itk.ac.id', 'user_banned_uji@itk.ac.id')")
        koneksi.commit()
        koneksi.close()

    def test_enkripsi_dan_verifikasi_sandi(self):
        sandi_asli = "Rahasia12345"
        hasil_hash = enkripsi_sandi(sandi_asli)
        self.assertNotEqual(sandi_asli, hasil_hash)
        self.assertTrue(cek_kecocokan_sandi(sandi_asli, hasil_hash))
        self.assertFalse(cek_kecocokan_sandi("SandiSalah99", hasil_hash))

    def test_pembuatan_dan_pembacaan_token_jwt(self):
        token = buat_token_sesi(id_pengguna=7, email_pengguna="uji@itk.ac.id", status_akun="Free")
        muatan = verifikasi_token_sesi(token)
        self.assertEqual(muatan["sub"], "7")
        self.assertEqual(muatan["email"], "uji@itk.ac.id")
        self.assertEqual(muatan["role"], "Free")

    def test_validasi_tautan_youtube_resmi_dan_pendek(self):
        valid_1, id_1 = validasi_tautan_youtube("https://www.youtube.com/watch?v=qxABp0pjntU")
        self.assertTrue(valid_1)
        self.assertEqual(id_1, "qxABp0pjntU")

        valid_2, id_2 = validasi_tautan_youtube("https://youtu.be/K-iDtHzEzu8")
        self.assertTrue(valid_2)
        self.assertEqual(id_2, "K-iDtHzEzu8")

        valid_3, id_3 = validasi_tautan_youtube("https://example.com/video.mp4")
        self.assertFalse(valid_3)
        self.assertEqual(id_3, "")

    def test_format_waktu_menit_dan_jam(self):
        self.assertEqual(format_waktu(45), "00:45")
        self.assertEqual(format_waktu(125), "02:05")
        self.assertEqual(format_waktu(3661), "01:01:01")

    def test_perhitungan_rentang_segmen_klip(self):
        hasil = hitung_segmen_ramai(
            kode_video="dQw4w9WgXcQ",
            durasi_total=600,
            judul_video="Video Uji Coba",
            terjemahkan_id=False,
        )
        self.assertGreaterEqual(hasil["clip_duration"], 30)
        self.assertLessEqual(hasil["clip_duration"], 60)
        self.assertGreaterEqual(hasil["start_sec"], 0)
        self.assertLessEqual(hasil["end_sec"], 600)

    def test_hak_akses_admin_berhasil(self):
        token_admin = buat_token_sesi(
            id_pengguna=self.id_admin,
            email_pengguna="admin@smartcut.com",
            status_akun="Premium",
            peran_pengguna="admin",
        )
        data_admin, galat = cek_hak_akses_admin({"authorization": f"Bearer {token_admin}"})
        self.assertIsNone(galat)
        self.assertEqual(data_admin["role"], "admin")

        kode_status, respon_stats = jalankan_korutin(
            panggil_endpoint_uji("GET", "/api/admin/stats", token_jwt=token_admin)
        )
        self.assertEqual(kode_status, 200)
        self.assertIn("total_pengguna", respon_stats)
        self.assertGreaterEqual(respon_stats["total_pengguna"], 1)

    def test_hak_akses_bukan_admin_ditolak(self):
        token_biasa = buat_token_sesi(
            id_pengguna=self.id_user_biasa,
            email_pengguna="user_biasa_uji@itk.ac.id",
            status_akun="Free",
            peran_pengguna="user",
        )
        data_admin, galat = cek_hak_akses_admin({"authorization": f"Bearer {token_biasa}"})
        self.assertIsNone(data_admin)
        self.assertEqual(galat[0], 403)

        kode_status, respon_tolak = jalankan_korutin(
            panggil_endpoint_uji("GET", "/api/admin/stats", token_jwt=token_biasa)
        )
        self.assertEqual(kode_status, 403)
        self.assertIn("Akses ditolak", respon_tolak["detail"])

    def test_login_user_dinonaktifkan_ditolak(self):
        kode_status, respon_login = jalankan_korutin(
            panggil_endpoint_uji(
                "POST",
                "/api/auth/login",
                {"email": "user_banned_uji@itk.ac.id", "password": "password123"},
            )
        )
        self.assertEqual(kode_status, 403)
        self.assertIn("dinonaktifkan", respon_login["detail"])

    def test_perubahan_status_akun_ke_premium(self):
        data_baru, galat = perbarui_status_pengguna(
            id_target=self.id_user_biasa,
            status_akun_baru="Premium",
            status_aktif_baru=1,
        )
        self.assertIsNone(galat)
        self.assertEqual(data_baru["account_status"], "Premium")
        self.assertEqual(data_baru["sisa_kuota"], 999)

        data_kuota, galat_kuota = perbarui_kuota_pengguna(
            id_target=self.id_user_biasa,
            atur_kuota_langsung=15,
        )
        self.assertIsNone(galat_kuota)
        self.assertEqual(data_kuota["sisa_kuota"], 15)

        _, galat_hapus_admin = hapus_data_pengguna(id_target=self.id_admin)
        self.assertIsNotNone(galat_hapus_admin)
        self.assertEqual(galat_hapus_admin[0], 400)

    def test_transaksi_admin_midtrans_dan_filter(self):
        token_admin = buat_token_sesi(
            id_pengguna=self.id_admin,
            email_pengguna="admin@smartcut.com",
            status_akun="Premium",
            peran_pengguna="admin",
        )
        kode_status, respon_tx = jalankan_korutin(
            panggil_endpoint_uji("GET", "/api/admin/transactions", token_jwt=token_admin)
        )
        self.assertEqual(kode_status, 200)
        self.assertIsInstance(respon_tx, list)

        daftar_tx = ambil_daftar_transaksi_admin(batas=10, posisi=0)
        self.assertIsInstance(daftar_tx, list)

    def test_audit_klip_admin(self):
        token_admin = buat_token_sesi(
            id_pengguna=self.id_admin,
            email_pengguna="admin@smartcut.com",
            status_akun="Premium",
            peran_pengguna="admin",
        )
        kode_status, respon_klip = jalankan_korutin(
            panggil_endpoint_uji("GET", "/api/admin/clips", token_jwt=token_admin)
        )
        self.assertEqual(kode_status, 200)
        self.assertIsInstance(respon_klip, list)

        daftar_klip = ambil_daftar_klip_admin(batas=10, posisi=0)
        self.assertIsInstance(daftar_klip, list)

    def test_pengaturan_sistem_harga_dan_kuota(self):
        token_admin = buat_token_sesi(
            id_pengguna=self.id_admin,
            email_pengguna="admin@smartcut.com",
            status_akun="Premium",
            peran_pengguna="admin",
        )
        kode_status, cfg = jalankan_korutin(
            panggil_endpoint_uji("GET", "/api/admin/config/settings", token_jwt=token_admin)
        )
        self.assertEqual(kode_status, 200)
        self.assertIn("premium_price_idr", cfg)
        self.assertIn("free_quota_limit", cfg)

        kode_update, res_update = jalankan_korutin(
            panggil_endpoint_uji(
                "POST",
                "/api/admin/config/settings",
                muatan_body={"premium_price_idr": 45000},
                token_jwt=token_admin,
            )
        )
        self.assertEqual(kode_update, 200)
        self.assertEqual(res_update["data"]["premium_price_idr"], 45000)

        # Kembalikan pengaturan semula
        perbarui_pengaturan_sistem(premium_price=39000, free_quota=2)

    def test_integrasi_midtrans_snap_dan_webhook(self):
        token_biasa = buat_token_sesi(
            id_pengguna=self.id_user_biasa,
            email_pengguna="user_biasa_uji@itk.ac.id",
            status_akun="Free",
            peran_pengguna="user",
        )
        # 1. Buat Snap Token Midtrans Sandbox (status awal: pending)
        kode_snap, res_snap = jalankan_korutin(
            panggil_endpoint_uji(
                "POST",
                "/api/transactions/create-snap",
                muatan_body={"payment_type": "QRIS"},
                token_jwt=token_biasa,
            )
        )
        self.assertEqual(kode_snap, 200)
        self.assertIn("snap_token", res_snap)
        self.assertIn("order_id", res_snap)
        self.assertEqual(res_snap["payment_status"], "pending")

        order_id = res_snap["order_id"]
        nominal_str = f"{int(res_snap['amount'])}.00"
        sig_valid = hitung_signature_midtrans(order_id, "200", nominal_str)

        # 2. Uji webhook dengan signature palsu (harus ditolak 403)
        kode_wh_gagal, _ = jalankan_korutin(
            panggil_endpoint_uji(
                "POST",
                "/api/transactions/midtrans-webhook",
                muatan_body={
                    "order_id": order_id,
                    "transaction_status": "settlement",
                    "status_code": "200",
                    "signature_key": "signature_palsu_tidak_valid",
                },
            )
        )
        self.assertEqual(kode_wh_gagal, 403)

        # 3. Uji webhook dengan signature SHA-512 valid (harus 200 & upgrade ke Premium)
        kode_wh_sukses, res_wh = jalankan_korutin(
            panggil_endpoint_uji(
                "POST",
                "/api/transactions/midtrans-webhook",
                muatan_body={
                    "order_id": order_id,
                    "transaction_status": "settlement",
                    "payment_type": "QRIS (Midtrans Sandbox)",
                    "status_code": "200",
                    "signature_key": sig_valid,
                },
            )
        )
        self.assertEqual(kode_wh_sukses, 200)
        self.assertEqual(res_wh["payment_status"], "success")
        self.assertEqual(res_wh["user"]["account_status"], "Premium")
        self.assertEqual(res_wh["user"]["sisa_kuota"], 999)

        # Bersihkan transaksi uji
        koneksi = buka_koneksi_db()
        koneksi.execute("DELETE FROM transactions WHERE order_id = ?", (order_id,))
        koneksi.commit()
        koneksi.close()

    def test_manajemen_penyimpanan_server_dan_purge(self):
        token_admin = buat_token_sesi(
            id_pengguna=self.id_admin,
            email_pengguna="admin@smartcut.com",
            status_akun="Premium",
            peran_pengguna="admin",
        )
        # 1. Uji pemanggilan info penyimpanan server
        kode_info, res_info = jalankan_korutin(
            panggil_endpoint_uji("GET", "/api/admin/storage/info", token_jwt=token_admin)
        )
        self.assertEqual(kode_info, 200)
        self.assertIn("clips_size_formatted", res_info)
        self.assertIn("temp_size_formatted", res_info)
        self.assertIn("disk_free_formatted", res_info)

        # 2. Uji fungsi internal langsung
        data_info_internal = ambil_info_penyimpanan_server()
        self.assertIsInstance(data_info_internal, dict)

        # 3. Uji endpoint pembersihan storage (purge)
        kode_purge, res_purge = jalankan_korutin(
            panggil_endpoint_uji(
                "POST",
                "/api/admin/storage/purge",
                muatan_body={"days_old": 60, "clean_temp": True},
                token_jwt=token_admin,
            )
        )
        self.assertEqual(kode_purge, 200)
        self.assertTrue(res_purge["data"]["success"])
        self.assertEqual(res_purge["data"]["retention_days_limit"], 60)

        # 4. Uji fungsi internal pembersihan langsung
        hasil_bersih = bersihkan_file_klip_lama(batas_hari=999, bersihkan_temp=False)
        self.assertTrue(hasil_bersih["success"])

    def test_auto_flagging_konten_dan_storage_purge_negatif(self):
        from main import evaluasi_auto_flag_konten

        f_aman, r_aman = evaluasi_auto_flag_konten("Podcast Produktivitas Mahasiswa", "Tips belajar efektif.")
        self.assertEqual((f_aman, r_aman), (0, None))

        f_age, r_age = evaluasi_auto_flag_konten("Trailer Film", "", age_limit=18)
        self.assertEqual(f_age, 1)
        self.assertIn("18+", r_age)

        f_judol, r_judol = evaluasi_auto_flag_konten("Berita Terbaru", "Promosi situs slot gacor maxwin dan judol.")
        self.assertEqual(f_judol, 1)
        self.assertIn("Judi Online", r_judol)

        f_sara, r_sara = evaluasi_auto_flag_konten("Edukasi Anti Ujaran Kebencian", "Cegah radikalisme.")
        self.assertEqual(f_sara, 1)
        self.assertIn("SARA", r_sara)

        token_admin = buat_token_sesi(
            id_pengguna=self.id_admin,
            email_pengguna="admin@smartcut.com",
            status_akun="Premium",
            peran_pengguna="admin",
        )
        kode_neg, _ = jalankan_korutin(
            panggil_endpoint_uji(
                "POST",
                "/api/admin/storage/purge",
                muatan_body={"days_old": -3},
                token_jwt=token_admin,
            )
        )
        self.assertEqual(kode_neg, 400)


if __name__ == "__main__":
    unittest.main()
