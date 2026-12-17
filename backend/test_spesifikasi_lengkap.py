import os
import json
import time
import unittest
from unittest.mock import patch
from main import (
    app,
    FOLDER_KLIP,
    buka_koneksi_db,
    enkripsi_sandi,
    cek_kecocokan_sandi,
    buat_token_sesi,
    verifikasi_token_sesi,
    validasi_tautan_youtube,
    format_waktu,
    hitung_segmen_ramai,
    proses_klip_latar_belakang,
    perbarui_status_pengguna,
    perbarui_kuota_pengguna,
    hapus_data_pengguna,
    ambil_pengaturan_sistem,
    perbarui_pengaturan_sistem,
    hitung_signature_midtrans,
    bersihkan_file_klip_lama,
)


async def panggil_api(
    metode: str,
    jalur: str,
    query_string: str = "",
    muatan_body: dict = None,
    token_jwt: str = None,
    extra_headers: dict = None,
):
    daftar_header = [(b"content-type", b"application/json")]
    if token_jwt:
        daftar_header.append((b"authorization", f"Bearer {token_jwt}".encode("utf-8")))
    if extra_headers:
        for k_h, v_h in extra_headers.items():
            daftar_header.append((k_h.lower().encode("utf-8"), str(v_h).encode("utf-8")))

    cakupan = {
        "type": "http",
        "method": metode.upper(),
        "path": jalur,
        "query_string": query_string.encode("utf-8"),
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
    try:
        data_json = json.loads(isi_respon.decode("utf-8") or "{}")
    except Exception:
        data_json = {"_raw_bytes_len": len(isi_respon)}
    return kode_status, data_json


def jalankan(korutin):
    try:
        while True:
            korutin.send(None)
    except StopIteration as selesai:
        return selesai.value
    finally:
        korutin.close()


class PengujianSpesifikasiDokumenSmartCut(unittest.TestCase):
    """
    Rangkaian Pengujian Unit, White Box, dan Black Box API berdasarkan:
    - SRS Web SmartCut v1.0 (FR-01 s.d. FR-13, NFR-01 s.d. NFR-06, Bab 1.3 & Bab 6)
    - SDD Web SmartCut (Proses 1.0 s.d. 5.0)
    - Use Case Diagram & Use Case Description Revisi Final (UC-01 s.d. UC-17)
    Catatan: Kode utama aplikasi TIDAK diubah sesuai instruksi audit pengujian.
    """

    HASH_UJI = None
    DAFTAR_EMAIL_UJI = (
        "uji_spec_free@itk.ac.id",
        "uji_spec_habis@itk.ac.id",
        "uji_spec_premium@itk.ac.id",
        "uji_spec_banned@itk.ac.id",
        "uji_reg_baru@itk.ac.id",
        "uji_reg_tanpa_nama@itk.ac.id",
    )

    def setUp(self):
        if PengujianSpesifikasiDokumenSmartCut.HASH_UJI is None:
            PengujianSpesifikasiDokumenSmartCut.HASH_UJI = enkripsi_sandi("PasswordUji123")
        h = PengujianSpesifikasiDokumenSmartCut.HASH_UJI

        self.pengaturan_awal = ambil_pengaturan_sistem()
        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()

        tanda = ",".join("?" for _ in self.DAFTAR_EMAIL_UJI)
        kursor.execute(
            f"DELETE FROM process_logs WHERE clip_id IN (SELECT clip_id FROM video_clips WHERE user_id IN (SELECT user_id FROM users WHERE email IN ({tanda})))",
            self.DAFTAR_EMAIL_UJI,
        )
        kursor.execute(
            f"DELETE FROM video_clips WHERE user_id IN (SELECT user_id FROM users WHERE email IN ({tanda}))",
            self.DAFTAR_EMAIL_UJI,
        )
        kursor.execute(
            f"DELETE FROM transactions WHERE user_id IN (SELECT user_id FROM users WHERE email IN ({tanda}))",
            self.DAFTAR_EMAIL_UJI,
        )
        kursor.execute(f"DELETE FROM users WHERE email IN ({tanda})", self.DAFTAR_EMAIL_UJI)
        kursor.execute(
            "DELETE FROM registration_guards WHERE guard_key LIKE 'canon:uji_%' OR guard_key LIKE 'canon:ternak%' OR guard_key LIKE 'fp:dev-uji-%' OR guard_key LIKE 'ip:203.0.113.%'"
        )
        kursor.execute(
            "DELETE FROM users WHERE email IN ('ternak1@gmail.com', 't.e.r.n.a.k.1+alias@gmail.com', 'ternak2@yahoo.com', 'ternak3@yahoo.com', 'free_tua_uji@itk.ac.id')"
        )

        # 1. User Free normal (kuota = 2)
        kursor.execute(
            "INSERT INTO users (nama, email, password_hash, role, account_status, is_active, is_verified, sisa_kuota) VALUES (?, ?, ?, 'user', 'Free', 1, 1, 2)",
            ("User Free Uji", "uji_spec_free@itk.ac.id", h),
        )
        self.id_free = kursor.lastrowid

        # 2. User Free kuota habis (kuota = 0)
        kursor.execute(
            "INSERT INTO users (nama, email, password_hash, role, account_status, is_active, is_verified, sisa_kuota) VALUES (?, ?, ?, 'user', 'Free', 1, 1, 0)",
            ("User Free Habis", "uji_spec_habis@itk.ac.id", h),
        )
        self.id_free_habis = kursor.lastrowid

        # 3. User Premium (kuota = 999)
        kursor.execute(
            "INSERT INTO users (nama, email, password_hash, role, account_status, is_active, is_verified, sisa_kuota) VALUES (?, ?, ?, 'user', 'Premium', 1, 1, 999)",
            ("User Premium Uji", "uji_spec_premium@itk.ac.id", h),
        )
        self.id_premium = kursor.lastrowid

        # 4. User Banned (is_active = 0)
        kursor.execute(
            "INSERT INTO users (nama, email, password_hash, role, account_status, is_active, is_verified, sisa_kuota) VALUES (?, ?, ?, 'user', 'Free', 0, 1, 2)",
            ("User Banned Uji", "uji_spec_banned@itk.ac.id", h),
        )
        self.id_banned = kursor.lastrowid

        kursor.execute("SELECT user_id FROM users WHERE email = 'admin@smartcut.com'")
        self.id_admin = kursor.fetchone()["user_id"]

        koneksi.commit()
        koneksi.close()

        self.token_free = buat_token_sesi(self.id_free, "uji_spec_free@itk.ac.id", "Free", "user")
        self.token_free_habis = buat_token_sesi(self.id_free_habis, "uji_spec_habis@itk.ac.id", "Free", "user")
        self.token_premium = buat_token_sesi(self.id_premium, "uji_spec_premium@itk.ac.id", "Premium", "user")
        self.token_admin = buat_token_sesi(self.id_admin, "admin@smartcut.com", "Premium", "admin")
        self.berkas_sementara_uji = []

    def tearDown(self):
        for jalur in self.berkas_sementara_uji:
            if os.path.exists(jalur):
                try:
                    os.remove(jalur)
                except Exception:
                    pass

        perbarui_pengaturan_sistem(
            free_quota=self.pengaturan_awal["free_quota_limit"],
            premium_price=self.pengaturan_awal["premium_price_idr"],
        )
        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        tanda = ",".join("?" for _ in self.DAFTAR_EMAIL_UJI)
        kursor.execute(
            f"DELETE FROM process_logs WHERE clip_id IN (SELECT clip_id FROM video_clips WHERE user_id IN (SELECT user_id FROM users WHERE email IN ({tanda})))",
            self.DAFTAR_EMAIL_UJI,
        )
        kursor.execute(
            f"DELETE FROM video_clips WHERE user_id IN (SELECT user_id FROM users WHERE email IN ({tanda}))",
            self.DAFTAR_EMAIL_UJI,
        )
        kursor.execute(
            f"DELETE FROM transactions WHERE user_id IN (SELECT user_id FROM users WHERE email IN ({tanda}))",
            self.DAFTAR_EMAIL_UJI,
        )
        kursor.execute(f"DELETE FROM users WHERE email IN ({tanda})", self.DAFTAR_EMAIL_UJI)
        kursor.execute(
            "DELETE FROM registration_guards WHERE guard_key LIKE 'canon:uji_%' OR guard_key LIKE 'canon:ternak%' OR guard_key LIKE 'fp:dev-uji-%' OR guard_key LIKE 'ip:203.0.113.%'"
        )
        kursor.execute(
            "DELETE FROM users WHERE email IN ('ternak1@gmail.com', 't.e.r.n.a.k.1+alias@gmail.com', 'ternak2@yahoo.com', 'ternak3@yahoo.com', 'free_tua_uji@itk.ac.id')"
        )
        koneksi.commit()
        koneksi.close()

    # =========================================================================
    # UC-01 & FR-01: REGISTRASI AKUN PENGGUNA BARU
    # =========================================================================
    def test_uc01_registrasi_valid_otomatis_user_free(self):
        kode, res = jalankan(
            panggil_api(
                "POST",
                "/api/auth/register",
                muatan_body={
                    "nama": "Mahasiswa Baru",
                    "email": "uji_reg_baru@itk.ac.id",
                    "password": "Password1234",
                },
            )
        )
        self.assertEqual(kode, 201)
        self.assertEqual(res["user"]["account_status"], "Free")
        self.assertEqual(res["user"]["role"], "user")
        self.assertEqual(res["user"]["is_active"], 1)

    def test_uc01_registrasi_email_duplikat_dan_sandi_pendek_ditolak(self):
        kode_dup, _ = jalankan(
            panggil_api(
                "POST",
                "/api/auth/register",
                muatan_body={
                    "nama": "Duplikat",
                    "email": "uji_spec_free@itk.ac.id",
                    "password": "Password1234",
                },
            )
        )
        self.assertEqual(kode_dup, 400)

        kode_pendek, _ = jalankan(
            panggil_api(
                "POST",
                "/api/auth/register",
                muatan_body={
                    "nama": "Sandi Pendek",
                    "email": "uji_reg_baru@itk.ac.id",
                    "password": "1234567",  # BVA: 7 karakter (< 8)
                },
            )
        )
        self.assertEqual(kode_pendek, 400)

    def test_uc01_registrasi_nama_kosong_wajib_ditolak_sesuai_dokumen(self):
        """UC-01 Exception 3.1: Jika ada kolom kosong (termasuk nama), sistem wajib menolak pendaftaran."""
        kode, _ = jalankan(
            panggil_api(
                "POST",
                "/api/auth/register",
                muatan_body={
                    "nama": "   ",
                    "email": "uji_reg_tanpa_nama@itk.ac.id",
                    "password": "Password1234",
                },
            )
        )
        self.assertEqual(kode, 400, "Registrasi dengan kolom nama kosong seharusnya ditolak HTTP 400 sesuai UC-01")

    # =========================================================================
    # UC-02 & FR-02: LOGIN & OTENTIKASI JWT
    # =========================================================================
    def test_uc02_login_valid_salah_sandi_dan_akun_banned(self):
        kode_ok, res_ok = jalankan(
            panggil_api(
                "POST",
                "/api/auth/login",
                muatan_body={"email": "uji_spec_free@itk.ac.id", "password": "PasswordUji123"},
            )
        )
        self.assertEqual(kode_ok, 200)
        self.assertIn("access_token", res_ok)
        klaim = verifikasi_token_sesi(res_ok["access_token"])
        self.assertEqual(klaim["exp"] - klaim["iat"], 24 * 3600)

        kode_salah, _ = jalankan(
            panggil_api(
                "POST",
                "/api/auth/login",
                muatan_body={"email": "uji_spec_free@itk.ac.id", "password": "SalahPassword"},
            )
        )
        self.assertEqual(kode_salah, 401)

        kode_ban, _ = jalankan(
            panggil_api(
                "POST",
                "/api/auth/login",
                muatan_body={"email": "uji_spec_banned@itk.ac.id", "password": "PasswordUji123"},
            )
        )
        self.assertEqual(kode_ban, 403)

    # =========================================================================
    # UC-03 & FR-03: VALIDASI URL YOUTUBE
    # =========================================================================
    def test_uc03_validasi_regex_url_youtube_dan_non_youtube(self):
        self.assertEqual(validasi_tautan_youtube("https://www.youtube.com/watch?v=dQw4w9WgXcQ"), (True, "dQw4w9WgXcQ"))
        self.assertEqual(validasi_tautan_youtube("https://youtu.be/dQw4w9WgXcQ"), (True, "dQw4w9WgXcQ"))
        self.assertEqual(validasi_tautan_youtube("https://www.youtube.com/shorts/dQw4w9WgXcQ"), (True, "dQw4w9WgXcQ"))
        self.assertEqual(validasi_tautan_youtube("https://tiktok.com/@user/video/123456"), (False, ""))

        kode_api, _ = jalankan(
            panggil_api(
                "POST",
                "/api/videos/validate-url",
                muatan_body={"youtube_url": "https://vimeo.com/123456"},
                token_jwt=self.token_free,
            )
        )
        self.assertEqual(kode_api, 400)

    # =========================================================================
    # UC-04, UC-07, UC-08 & FR-07, FR-08, FR-09: HAK AKSES USER FREE VS PREMIUM
    # =========================================================================
    def test_uc04_user_free_kuota_habis_ditolak_402_upgrade(self):
        """FR-07 & UC-04 Exception 2.1: User Free dengan sisa_kuota == 0 wajib ditolak (402)."""
        kode, res = jalankan(
            panggil_api(
                "POST",
                "/api/videos/create-clip",
                muatan_body={"youtube_url": "https://youtu.be/dQw4w9WgXcQ"},
                token_jwt=self.token_free_habis,
            )
        )
        self.assertEqual(kode, 402)
        self.assertIn("Upgrade", res.get("detail", ""))

    def test_uc04_user_free_wajib_pakai_watermark_dan_kuota_berkurang(self):
        """FR-08 & UC-04: Klip User Free wajib memiliki has_watermark=1 dan sisa_kuota berkurang 1."""
        info_palsu = {
            "valid": True,
            "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "video_id": "dQw4w9WgXcQ",
            "video_title": "Video Uji Free",
            "duration_seconds": 180,
            "thumbnail_url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        }
        with patch("main.ambil_info_video_youtube", return_value=info_palsu), patch("threading.Thread") as mock_thread:
            kode, res = jalankan(
                panggil_api(
                    "POST",
                    "/api/videos/create-clip",
                    muatan_body={"youtube_url": "https://youtu.be/dQw4w9WgXcQ", "add_subtitle": False},
                    token_jwt=self.token_free,
                )
            )
            self.assertEqual(kode, 202)
            self.assertEqual(res["has_watermark"], 1)
            mock_thread.assert_called_once()

        koneksi = buka_koneksi_db()
        sisa = koneksi.execute("SELECT sisa_kuota FROM users WHERE user_id = ?", (self.id_free,)).fetchone()["sisa_kuota"]
        koneksi.close()
        self.assertEqual(sisa, 1)

    def test_uc07_uc08_user_free_dilarang_mendapat_subtitle_dan_terjemahan(self):
        """
        SRS Bab 1.3, FR-09, UC-07 & UC-08:
        Fitur Auto Subtitle (UC-07) & Terjemah Bahasa Indonesia (UC-08) HANYA untuk User Premium!
        Jika User Free mengirim add_subtitle=True & translate_id=True, hasil akhir klip di DB
        dan parameter FFmpeg TIDAK BOLEH menyertakan subtitle/terjemahan.
        """
        info_palsu = {
            "valid": True,
            "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "video_id": "dQw4w9WgXcQ",
            "video_title": "Video Uji Hak Akses Subtitle",
            "duration_seconds": 180,
            "thumbnail_url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        }
        segmen_palsu = {
            "start_sec": 30,
            "end_sec": 65,
            "clip_duration": 35,
            "timestamp_str": "00:30 - 01:05 (35 Detik)",
            "transcript": "Transkrip uji",
        }

        argumen_thread = {}

        def tangkap_thread(target=None, args=(), daemon=None):
            argumen_thread["target"] = target
            argumen_thread["args"] = args

            class DummyThread:
                def start(self_inner):
                    pass

            return DummyThread()

        with patch("main.ambil_info_video_youtube", return_value=info_palsu), patch(
            "threading.Thread", side_effect=tangkap_thread
        ):
            kode, _ = jalankan(
                panggil_api(
                    "POST",
                    "/api/videos/create-clip",
                    muatan_body={
                        "youtube_url": "https://youtu.be/dQw4w9WgXcQ",
                        "add_subtitle": True,
                        "translate_id": True,
                    },
                    token_jwt=self.token_free,
                )
            )
            self.assertEqual(kode, 202)

        def mock_potong_sukses(*args, **kwargs):
            lokasi_keluaran = kwargs.get("lokasi_keluaran") or args[2]
            with open(lokasi_keluaran, "wb") as f:
                f.write(b"0" * 25000)
            self.berkas_sementara_uji.append(lokasi_keluaran)
            return True, "Sukses mock"

        with patch("main.hitung_segmen_ramai", return_value=segmen_palsu), patch(
            "main.potong_video_vertikal", side_effect=mock_potong_sukses
        ) as mock_ffmpeg:
            argumen_thread["target"](*argumen_thread["args"])

            # Cek argumen FFmpeg: tambah_subtitle wajib False untuk User Free
            _, kwargs_ff = mock_ffmpeg.call_args
            self.assertFalse(
                kwargs_ff.get("tambah_subtitle"),
                "PELANGGARAN DOKUMEN SRS FR-09 & UC-07: User Free berhasil merender hardsub Auto Subtitle!",
            )

        id_klip = argumen_thread["args"][0]
        koneksi = buka_koneksi_db()
        baris_klip = koneksi.execute("SELECT * FROM video_clips WHERE clip_id = ?", (id_klip,)).fetchone()
        koneksi.close()
        self.assertEqual(baris_klip["has_subtitle"], 0, "User Free seharusnya has_subtitle=0")
        self.assertEqual(baris_klip["subtitle_lang"], "orig", "User Free seharusnya subtitle_lang='orig'")

    def test_uc04_uc07_uc08_user_premium_bebas_watermark_dan_bisa_subtitle_id(self):
        """SRS Bab 1.3, FR-08, FR-09, UC-07, UC-08: User Premium bebas watermark + dapat Auto Subtitle ID."""
        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute(
            "INSERT INTO video_clips (user_id, youtube_url, video_title, status_process, has_watermark, has_subtitle, subtitle_lang) VALUES (?, ?, ?, 'Processing', 0, 1, 'id')",
            (self.id_premium, "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "Video Premium"),
        )
        id_klip = kursor.lastrowid
        koneksi.commit()
        koneksi.close()

        segmen_palsu = {
            "start_sec": 30,
            "end_sec": 65,
            "clip_duration": 35,
            "timestamp_str": "00:30 - 01:05 (35 Detik)",
            "transcript": "Transkrip Bahasa Indonesia",
        }

        def mock_potong_sukses(*args, **kwargs):
            lokasi_keluaran = kwargs.get("lokasi_keluaran")
            with open(lokasi_keluaran, "wb") as f:
                f.write(b"0" * 25000)
            self.berkas_sementara_uji.append(lokasi_keluaran)
            return True, "Sukses mock"

        with patch("main.hitung_segmen_ramai", return_value=segmen_palsu), patch(
            "main.potong_video_vertikal", side_effect=mock_potong_sukses
        ) as mock_ffmpeg:
            proses_klip_latar_belakang(
                id_klip=id_klip,
                kode_video="dQw4w9WgXcQ",
                tautan_youtube="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                judul_video="Video Premium",
                durasi_detik=180,
                apakah_akun_free=False,
                tambah_subtitle=True,
                terjemahkan_id=True,
            )
            _, kwargs_ff = mock_ffmpeg.call_args
            self.assertFalse(kwargs_ff["pakai_watermark"])
            self.assertTrue(kwargs_ff["tambah_subtitle"])
            self.assertTrue(kwargs_ff["terjemahkan_id"])

        koneksi = buka_koneksi_db()
        baris = koneksi.execute("SELECT * FROM video_clips WHERE clip_id = ?", (id_klip,)).fetchone()
        koneksi.close()
        self.assertEqual(baris["status_process"], "Completed")
        self.assertEqual(baris["has_watermark"], 0)
        self.assertEqual(baris["has_subtitle"], 1)
        self.assertEqual(baris["subtitle_lang"], "id")

    def test_uc08_terjemah_tanpa_auto_subtitle_wajib_diabaikan(self):
        """UC-08 Precondition & Exception 1.1: Jika Auto Subtitle (UC-07) tidak aktif, terjemahan tidak dijalankan."""
        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute(
            "INSERT INTO video_clips (user_id, youtube_url, video_title, status_process, has_watermark, has_subtitle, subtitle_lang) VALUES (?, ?, ?, 'Processing', 0, 0, 'orig')",
            (self.id_premium, "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "Video Premium Tanpa Sub"),
        )
        id_klip = kursor.lastrowid
        koneksi.commit()
        koneksi.close()

        segmen_palsu = {
            "start_sec": 30,
            "end_sec": 65,
            "clip_duration": 35,
            "timestamp_str": "00:30 - 01:05 (35 Detik)",
            "transcript": "Transkrip",
        }

        def mock_potong_sukses(*args, **kwargs):
            lokasi_keluaran = kwargs.get("lokasi_keluaran")
            with open(lokasi_keluaran, "wb") as f:
                f.write(b"0" * 25000)
            self.berkas_sementara_uji.append(lokasi_keluaran)
            return True, "Sukses mock"

        with patch("main.hitung_segmen_ramai", return_value=segmen_palsu), patch(
            "main.potong_video_vertikal", side_effect=mock_potong_sukses
        ):
            proses_klip_latar_belakang(
                id_klip=id_klip,
                kode_video="dQw4w9WgXcQ",
                tautan_youtube="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                judul_video="Video Premium Tanpa Sub",
                durasi_detik=180,
                apakah_akun_free=False,
                tambah_subtitle=False,
                terjemahkan_id=True,
            )

        koneksi = buka_koneksi_db()
        baris = koneksi.execute("SELECT * FROM video_clips WHERE clip_id = ?", (id_klip,)).fetchone()
        koneksi.close()
        self.assertEqual(
            baris["subtitle_lang"],
            "orig",
            "PELANGGARAN UC-08 Exception 1.1: subtitle_lang berubah menjadi 'id' padahal Auto Subtitle tidak aktif!",
        )

    def test_uc04_gagal_render_ffmpeg_tidak_boleh_mengurangi_kuota_user_free(self):
        """UC-04 Exception 2.3/2.4: Jika render gagal (Failed), sistem tidak mengurangi kuota pengguna."""
        info_palsu = {
            "valid": True,
            "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "video_id": "dQw4w9WgXcQ",
            "video_title": "Video Gagal Render",
            "duration_seconds": 180,
            "thumbnail_url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        }
        segmen_palsu = {
            "start_sec": 30,
            "end_sec": 65,
            "clip_duration": 35,
            "timestamp_str": "00:30 - 01:05 (35 Detik)",
            "transcript": "Transkrip",
        }
        argumen_thread = {}

        def tangkap_thread(target=None, args=(), daemon=None):
            argumen_thread["target"] = target
            argumen_thread["args"] = args

            class DummyThread:
                def start(self_inner):
                    pass

            return DummyThread()

        with patch("main.ambil_info_video_youtube", return_value=info_palsu), patch(
            "threading.Thread", side_effect=tangkap_thread
        ):
            jalankan(
                panggil_api(
                    "POST",
                    "/api/videos/create-clip",
                    muatan_body={"youtube_url": "https://youtu.be/dQw4w9WgXcQ"},
                    token_jwt=self.token_free,
                )
            )

        with patch("main.hitung_segmen_ramai", return_value=segmen_palsu), patch(
            "main.potong_video_vertikal", return_value=(False, "Simulasi FFmpeg terputus")
        ):
            argumen_thread["target"](*argumen_thread["args"])

        koneksi = buka_koneksi_db()
        sisa = koneksi.execute("SELECT sisa_kuota FROM users WHERE user_id = ?", (self.id_free,)).fetchone()["sisa_kuota"]
        koneksi.close()
        self.assertEqual(
            sisa,
            2,
            "PELANGGARAN UC-04 Exception 2.3/2.4: Kuota User Free tetap berkurang meskipun proses FFmpeg Failed!",
        )

    # =========================================================================
    # UC-05: MENGUNDUH FILE KLIP VIDEO (MP4)
    # =========================================================================
    def test_uc05_unduh_klip_tersedia_dan_klip_terhapus_404(self):
        nama_file = "uji_unduh_spec.mp4"
        jalur_fisik = os.path.join(FOLDER_KLIP, nama_file)
        with open(jalur_fisik, "wb") as f:
            f.write(b"DATA_MP4_UJI_COBA_12345")
        self.berkas_sementara_uji.append(jalur_fisik)

        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute(
            "INSERT INTO video_clips (user_id, youtube_url, video_title, file_path, status_process) VALUES (?, ?, ?, ?, 'Completed')",
            (self.id_free, "https://youtu.be/dQw4w9WgXcQ", "Klip Uji Unduh", nama_file),
        )
        id_klip = kursor.lastrowid
        koneksi.commit()
        koneksi.close()

        kode_ok, _ = jalankan(panggil_api("GET", f"/api/videos/download/{id_klip}", token_jwt=self.token_free))
        self.assertEqual(kode_ok, 200)

        os.remove(jalur_fisik)
        kode_404, res_404 = jalankan(panggil_api("GET", f"/api/videos/download/{id_klip}", token_jwt=self.token_free))
        self.assertEqual(kode_404, 404)
        self.assertIn("tidak tersedia", res_404.get("detail", ""))

    def test_uc05_verifikasi_kepemilikan_klip_saat_unduh(self):
        """UC-05 Flow 2.1: Sistem memverifikasi kepemilikan klip sebelum mengirimkan aliran file video."""
        nama_file = "uji_kepemilikan_spec.mp4"
        jalur_fisik = os.path.join(FOLDER_KLIP, nama_file)
        with open(jalur_fisik, "wb") as f:
            f.write(b"DATA_MP4_RAHASIA_USER_LAIN")
        self.berkas_sementara_uji.append(jalur_fisik)

        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute(
            "INSERT INTO video_clips (user_id, youtube_url, video_title, file_path, status_process) VALUES (?, ?, ?, ?, 'Completed')",
            (self.id_premium, "https://youtu.be/dQw4w9WgXcQ", "Klip Milik Premium", nama_file),
        )
        id_klip_premium = kursor.lastrowid
        koneksi.commit()
        koneksi.close()

        # Diakses tanpa login sama sekali
        kode_anon, _ = jalankan(panggil_api("GET", f"/api/videos/download/{id_klip_premium}"))
        self.assertIn(
            kode_anon,
            (401, 403),
            "PELANGGARAN UC-05 Flow 2.1: Endpoint download tidak memeriksa autentikasi/kepemilikan klip!",
        )

    # =========================================================================
    # UC-06, FR-10, FR-11, NFR-03: TRANSAKSI UPGRADE PREMIUM & KEAMANAN WEBHOOK
    # =========================================================================
    def test_uc06_nfr03_webhook_midtrans_sha512_valid_dan_tolak_manipulasi(self):
        with patch("main.apakah_kunci_midtrans_asli", return_value=False):
            kode_snap, res_snap = jalankan(
                panggil_api(
                    "POST",
                    "/api/transactions/create-snap",
                    muatan_body={"payment_type": "QRIS"},
                    token_jwt=self.token_free,
                )
            )
        self.assertEqual(kode_snap, 200)
        order_id = res_snap["order_id"]
        gross_str = f"{int(res_snap['amount'])}.00"
        sig_asli = hitung_signature_midtrans(order_id, "200", gross_str)

        # Signature palsu wajib 403 Forbidden
        kode_palsu, _ = jalankan(
            panggil_api(
                "POST",
                "/api/transactions/midtrans-webhook",
                muatan_body={
                    "order_id": order_id,
                    "transaction_status": "settlement",
                    "status_code": "200",
                    "signature_key": "palsu_123",
                },
            )
        )
        self.assertEqual(kode_palsu, 403)

        # Signature asli wajib 200 OK & upgrade ke Premium
        kode_asli, res_asli = jalankan(
            panggil_api(
                "POST",
                "/api/transactions/midtrans-webhook",
                muatan_body={
                    "order_id": order_id,
                    "transaction_status": "settlement",
                    "status_code": "200",
                    "signature_key": sig_asli,
                },
            )
        )
        self.assertEqual(kode_asli, 200)
        self.assertEqual(res_asli["user"]["account_status"], "Premium")
        self.assertEqual(res_asli["user"]["sisa_kuota"], 999)

    def test_nfr03_celah_bypass_upgrade_tanpa_signature_midtrans(self):
        """
        NFR-03 & UC-06: Upgrade status akun menjadi Premium wajib melalui validasi pembayaran Midtrans
        untuk mencegah manipulasi status pembayaran oleh pengguna/peretas.
        """
        kode_bypass, res_bypass = jalankan(
            panggil_api(
                "POST",
                "/api/transactions/simulate-upgrade",
                token_jwt=self.token_free,
            )
        )
        koneksi = buka_koneksi_db()
        status_akun = koneksi.execute(
            "SELECT account_status FROM users WHERE user_id = ?", (self.id_free,)
        ).fetchone()["account_status"]
        koneksi.close()
        self.assertNotEqual(
            status_akun,
            "Premium",
            f"PELANGGARAN NFR-03: User Free dapat meng-upgrade dirinya sendiri ke Premium tanpa bayar via /api/transactions/simulate-upgrade (HTTP {kode_bypass})!",
        )

    # =========================================================================
    # UC-09 s.d. UC-15: FITUR PANEL ADMINISTRATOR
    # =========================================================================
    def test_uc09_uc10_uc11_uc12_manajemen_admin_dan_proteksi_role(self):
        # Non-admin ditolak 403
        kode_tolak, _ = jalankan(panggil_api("GET", "/api/admin/stats", token_jwt=self.token_free))
        self.assertEqual(kode_tolak, 403)
        kode_tolak_prem, _ = jalankan(panggil_api("GET", "/api/admin/stats", token_jwt=self.token_premium))
        self.assertEqual(kode_tolak_prem, 403)

        # UC-09 Stats
        kode_stat, res_stat = jalankan(panggil_api("GET", "/api/admin/stats", token_jwt=self.token_admin))
        self.assertEqual(kode_stat, 200)
        self.assertIn("estimasi_pendapatan_idr", res_stat)

        # UC-10 Search & Filter Users
        kode_cari, res_cari = jalankan(
            panggil_api("GET", "/api/admin/users", query_string="q=uji_spec_free&status=Free", token_jwt=self.token_admin)
        )
        self.assertEqual(kode_cari, 200)
        self.assertGreaterEqual(len(res_cari), 1)

        # UC-11 Set Premium & Set Free
        kode_up, res_up = jalankan(
            panggil_api(
                "PATCH",
                f"/api/admin/users/{self.id_free}/status",
                muatan_body={"account_status": "Premium"},
                token_jwt=self.token_admin,
            )
        )
        self.assertEqual(kode_up, 200)
        self.assertEqual(res_up["user"]["sisa_kuota"], 999)

        # UC-12 Ban User & Proteksi Admin Utama
        kode_ban_admin, _ = jalankan(
            panggil_api(
                "PATCH",
                f"/api/admin/users/{self.id_admin}/status",
                muatan_body={"is_active": 0},
                token_jwt=self.token_admin,
            )
        )
        self.assertEqual(kode_ban_admin, 400)

    def test_uc13_uc14_uc15_transaksi_audit_dan_purge_storage(self):
        kode_tx, _ = jalankan(panggil_api("GET", "/api/admin/transactions", query_string="status=pending", token_jwt=self.token_admin))
        self.assertEqual(kode_tx, 200)

        kode_klip, _ = jalankan(panggil_api("GET", "/api/admin/clips", query_string="status=Completed", token_jwt=self.token_admin))
        self.assertEqual(kode_klip, 200)

        # Buat file klip palsu berumur 35 hari (> 30 hari) untuk diuji purge UC-15
        file_tua = os.path.join(FOLDER_KLIP, "uji_klip_tua_35hari.mp4")
        with open(file_tua, "wb") as f:
            f.write(b"X" * 4096)
        self.berkas_sementara_uji.append(file_tua)
        waktu_35_hari_lalu = time.time() - (35 * 86400)
        os.utime(file_tua, (waktu_35_hari_lalu, waktu_35_hari_lalu))

        kode_purge, res_purge = jalankan(
            panggil_api(
                "POST",
                "/api/admin/storage/purge",
                muatan_body={"days_old": 30, "clean_temp": False},
                token_jwt=self.token_admin,
            )
        )
        self.assertEqual(kode_purge, 200)
        self.assertGreaterEqual(res_purge["data"]["deleted_clips_count"], 1)
        self.assertFalse(os.path.exists(file_tua))

    # =========================================================================
    # UC-16 & UC-17: VALIDASI BATAS HARGA LANGGANAN & KUOTA GRATIS
    # =========================================================================
    def test_uc16_harga_langganan_negatif_atau_nol_wajib_ditolak_400(self):
        """UC-16 Exception 3.1: Jika input bernilai negatif/nol (< Rp 1.000), sistem menolak penyimpanan (400)."""
        kode, _ = jalankan(
            panggil_api(
                "POST",
                "/api/admin/config/settings",
                muatan_body={"premium_price_idr": -25000},
                token_jwt=self.token_admin,
            )
        )
        self.assertEqual(
            kode,
            400,
            "PELANGGARAN UC-16 Exception 3.1: Input harga negatif tidak ditolak dengan pesan error melainkan disimpan diam-diam!",
        )

    def test_uc17_kuota_gratis_negatif_wajib_ditolak_400(self):
        """UC-17 Exception 2.1: Jika nilai kuota bernilai negatif, sistem menolak perubahan (400)."""
        kode, _ = jalankan(
            panggil_api(
                "POST",
                "/api/admin/config/free-quota",
                muatan_body={"free_quota_limit": -5},
                token_jwt=self.token_admin,
            )
        )
        self.assertEqual(
            kode,
            400,
            "PELANGGARAN UC-17 Exception 2.1: Input kuota negatif tidak ditolak melainkan di-clamp ke 0 dengan HTTP 200!",
        )

    def test_uc01_verifikasi_otp_6_digit_dan_blokir_login(self):
        """UC-01 & UC-02: Akun baru wajib verifikasi OTP 6 digit sebelum bisa login."""
        with patch("main.buat_kode_otp_6_digit", return_value="654321"), patch(
            "main.kirim_email_otp_smtp", return_value=True
        ):
            kode_reg, res_reg = jalankan(
                panggil_api(
                    "POST",
                    "/api/auth/register",
                    muatan_body={
                        "nama": "Pengguna OTP",
                        "email": "uji_reg_baru@itk.ac.id",
                        "password": "Password1234",
                    },
                )
            )
        self.assertEqual(kode_reg, 201)
        self.assertTrue(res_reg.get("requires_verification"))

        kode_blok, res_blok = jalankan(
            panggil_api(
                "POST",
                "/api/auth/login",
                muatan_body={"email": "uji_reg_baru@itk.ac.id", "password": "Password1234"},
            )
        )
        self.assertEqual(kode_blok, 403)
        self.assertTrue(res_blok.get("requires_verification"))

        kode_verif, res_verif = jalankan(
            panggil_api(
                "POST",
                "/api/auth/verify-otp",
                muatan_body={"email": "uji_reg_baru@itk.ac.id", "otp": "654321"},
            )
        )
        self.assertEqual(kode_verif, 200)
        self.assertIn("access_token", res_verif)

    def test_uc14_uc12_auto_flagging_prioritas_audit_admin(self):
        """UC-14 & UC-12: Klip terindikasi pelanggaran otomatis ditandai Flagged di posisi teratas tanpa auto-ban."""
        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute(
            """
            INSERT INTO video_clips (user_id, youtube_url, video_title, status_process, is_flagged, flag_reason)
            VALUES (?, 'https://youtu.be/dQw4w9WgXcQ', 'Video Aman Biasa', 'Completed', 0, NULL)
            """,
            (self.id_free,),
        )
        kursor.execute(
            """
            INSERT INTO video_clips (user_id, youtube_url, video_title, status_process, is_flagged, flag_reason)
            VALUES (?, 'https://youtu.be/dQw4w9WgXcQ', 'Bahaya Judi Online dan Slot Gacor', 'Completed', 1, 'Indikasi Judi Online')
            """,
            (self.id_free,),
        )
        koneksi.commit()
        koneksi.close()

        kode, daftar = jalankan(
            panggil_api("GET", "/api/admin/clips", query_string="limit=20", token_jwt=self.token_admin)
        )
        self.assertEqual(kode, 200)
        self.assertGreaterEqual(len(daftar), 2)
        self.assertEqual(daftar[0]["is_flagged"], 1)
        self.assertIn("Judi Online", daftar[0]["flag_reason"])

        kode_f, daftar_f = jalankan(
            panggil_api("GET", "/api/admin/clips", query_string="status=Flagged", token_jwt=self.token_admin)
        )
        self.assertEqual(kode_f, 200)
        self.assertTrue(all(item["is_flagged"] == 1 for item in daftar_f))

    def test_revisi_dosen_akun_free_hapus_24_jam_dan_anti_ternak(self):
        """Revisi Dosen: Akun Free > 24 jam otomatis terhapus & blokir ternak akun (disposable, alias Gmail, limit perangkat)."""
        from main import bersihkan_akun_free_kedaluwarsa

        # 1. Uji hapus otomatis akun Free berusia >= 24 jam (Premium & Admin tetap aman)
        sekarang = int(time.time())
        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute(
            """
            INSERT INTO users (nama, email, password_hash, role, account_status, is_active, is_verified, created_epoch, sisa_kuota)
            VALUES ('Free Tua', 'free_tua_uji@itk.ac.id', ?, 'user', 'Free', 1, 1, ?, 2)
            """,
            (PengujianSpesifikasiDokumenSmartCut.HASH_UJI, sekarang - 90000),
        )
        koneksi.commit()
        koneksi.close()

        hasil_bersih = bersihkan_akun_free_kedaluwarsa(sekarang=sekarang)
        self.assertGreaterEqual(hasil_bersih["deleted_free_accounts"], 1)

        koneksi = buka_koneksi_db()
        masih_ada_free = koneksi.execute("SELECT 1 FROM users WHERE email = 'free_tua_uji@itk.ac.id'").fetchone()
        masih_ada_premium = koneksi.execute("SELECT 1 FROM users WHERE email = 'uji_spec_premium@itk.ac.id'").fetchone()
        masih_ada_admin = koneksi.execute("SELECT 1 FROM users WHERE email = 'admin@smartcut.com'").fetchone()
        koneksi.close()
        self.assertIsNone(masih_ada_free)
        self.assertIsNotNone(masih_ada_premium)
        self.assertIsNotNone(masih_ada_admin)

        # 2. Tolak email disposable / temp-mail
        kode_disp, _ = jalankan(
            panggil_api(
                "POST",
                "/api/auth/register",
                muatan_body={"nama": "Spam", "email": "spammer@mailinator.com", "password": "Password1234"},
            )
        )
        self.assertEqual(kode_disp, 400)

        # 3. Tolak alias Gmail (dot & +tag) dan batas maks 2 akun per perangkat/IP dalam 24 jam
        header_dev = {"X-Device-Id": "dev-uji-anti-ternak", "X-Forwarded-For": "203.0.113.55"}
        with patch("main.kirim_email_otp_smtp", return_value=True):
            k1, _ = jalankan(
                panggil_api(
                    "POST",
                    "/api/auth/register",
                    muatan_body={"nama": "Akun 1", "email": "ternak1@gmail.com", "password": "Password1234"},
                    extra_headers=header_dev,
                )
            )
            self.assertEqual(k1, 201)

            k_alias, _ = jalankan(
                panggil_api(
                    "POST",
                    "/api/auth/register",
                    muatan_body={"nama": "Akun Alias", "email": "t.e.r.n.a.k.1+alias@gmail.com", "password": "Password1234"},
                    extra_headers=header_dev,
                )
            )
            self.assertEqual(k_alias, 400)

            k2, _ = jalankan(
                panggil_api(
                    "POST",
                    "/api/auth/register",
                    muatan_body={"nama": "Akun 2", "email": "ternak2@yahoo.com", "password": "Password1234"},
                    extra_headers=header_dev,
                )
            )
            self.assertEqual(k2, 201)

            k3, _ = jalankan(
                panggil_api(
                    "POST",
                    "/api/auth/register",
                    muatan_body={"nama": "Akun 3 Ternak", "email": "ternak3@yahoo.com", "password": "Password1234"},
                    extra_headers=header_dev,
                )
            )
            self.assertEqual(k3, 429)

    def test_revisi_dosen_batas_durasi_free_10_menit_vs_premium_bebas(self):
        """Revisi Dosen: Akun Free dibatasi video sumber maks 10 menit (600 detik), Premium bebas durasi."""
        info_panjang = {
            "youtube_url": "https://youtu.be/dQw4w9WgXcQ",
            "video_id": "dQw4w9WgXcQ",
            "video_title": "Podcast Panjang 45 Menit",
            "thumbnail_url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
            "duration_seconds": 2700,
        }
        with patch("main.ambil_info_video_youtube", return_value=info_panjang):
            kode_free, res_free = jalankan(
                panggil_api(
                    "POST",
                    "/api/videos/create-clip",
                    muatan_body={"youtube_url": "https://youtu.be/dQw4w9WgXcQ"},
                    token_jwt=self.token_free,
                )
            )
            self.assertEqual(kode_free, 403)
            self.assertIn("10 menit", res_free["detail"])

            koneksi = buka_koneksi_db()
            sisa_free = koneksi.execute("SELECT sisa_kuota FROM users WHERE user_id = ?", (self.id_free,)).fetchone()["sisa_kuota"]
            koneksi.close()
            self.assertEqual(sisa_free, 2)

            with patch("threading.Thread"):
                kode_prem, _ = jalankan(
                    panggil_api(
                        "POST",
                        "/api/videos/create-clip",
                        muatan_body={"youtube_url": "https://youtu.be/dQw4w9WgXcQ"},
                        token_jwt=self.token_premium,
                    )
                )
            self.assertEqual(kode_prem, 202)


if __name__ == "__main__":
    unittest.main(verbosity=2)
