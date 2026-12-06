import os
import re
import json
import time
import uuid
import hmac
import base64
import hashlib
import sqlite3
import threading
import subprocess
import urllib.request
import urllib.parse
import urllib.error
import yt_dlp
import imageio_ffmpeg
from viral_engine import DURASI_KLIP_WAJIB, pilih_segmen_viral_40_detik
from speaker_tracker import (
    LEBAR_PORTRAIT,
    TINGGI_PORTRAIT,
    cek_ketersediaan_tracker,
    reframe_portrait_active_speaker,
)

VERSI_APLIKASI = "0.5.0-50percent"

FOLDER_UTAMA = os.path.dirname(os.path.abspath(__file__))
LOKASI_DB = os.path.join(FOLDER_UTAMA, "smartcut.db")
FOLDER_KLIP = os.path.join(FOLDER_UTAMA, "storage", "clips")
FOLDER_SEMENTARA = os.path.join(FOLDER_UTAMA, "storage", "temp")
FOLDER_MODEL_AI = os.path.join(FOLDER_UTAMA, "storage", "models")
os.makedirs(FOLDER_KLIP, exist_ok=True)
os.makedirs(FOLDER_SEMENTARA, exist_ok=True)
os.makedirs(FOLDER_MODEL_AI, exist_ok=True)

PATH_FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def muat_berkas_env():
    jalur_env = os.path.join(FOLDER_UTAMA, ".env")
    if os.path.exists(jalur_env):
        with open(jalur_env, "r", encoding="utf-8") as berkas:
            for baris in berkas:
                teks = baris.strip()
                if not teks or teks.startswith("#") or "=" not in teks:
                    continue
                kunci, nilai = teks.split("=", 1)
                kunci_bersih = kunci.strip()
                nilai_bersih = nilai.strip().strip('"').strip("'")
                if kunci_bersih:
                    os.environ[kunci_bersih] = nilai_bersih


muat_berkas_env()

def ambil_kunci_server_midtrans() -> str:
    muat_berkas_env()
    return os.getenv("MIDTRANS_SERVER_KEY", "SB-Mid-server-SmartCutSandbox2026").strip()

def ambil_kunci_client_midtrans() -> str:
    muat_berkas_env()
    return os.getenv("MIDTRANS_CLIENT_KEY", "SB-Mid-client-SmartCutSandbox2026").strip()

KUNCI_RAHASIA_JWT = os.getenv("JWT_SECRET_KEY", "smartcut-kunci-rahasia-11241062")
DURASI_SESI_JAM = 24

MIDTRANS_SNAP_API_URL = "https://app.sandbox.midtrans.com/snap/v1/transactions"

POLA_EMAIL = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
POLA_URL_YOUTUBE = re.compile(
    r"^(https?://)?(www\.|m\.|music\.)?(youtube\.com/(watch\?v=|shorts/|embed/)|youtu\.be/)([a-zA-Z0-9_-]{11})"
)


def buka_koneksi_db():
    koneksi = sqlite3.connect(LOKASI_DB, check_same_thread=False)
    koneksi.row_factory = sqlite3.Row
    return koneksi


def migrasi_kolom_pengguna_baru(kursor):
    kursor.execute("PRAGMA table_info(users)")
    daftar_kolom = {baris["name"] for baris in kursor.fetchall()}
    if "role" not in daftar_kolom:
        kursor.execute("ALTER TABLE users ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'user'")
    if "is_active" not in daftar_kolom:
        kursor.execute("ALTER TABLE users ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1")
        kursor.execute("UPDATE users SET is_active = 0 WHERE account_status = 'Banned'")


def siapkan_tabel_db():
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()

    kursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        nama VARCHAR(100) NOT NULL,
        email VARCHAR(100) UNIQUE NOT NULL,
        password_hash VARCHAR(255) NOT NULL,
        role VARCHAR(20) NOT NULL DEFAULT 'user',
        account_status VARCHAR(20) NOT NULL DEFAULT 'Free',
        is_active INTEGER NOT NULL DEFAULT 1,
        sisa_kuota INTEGER NOT NULL DEFAULT 2,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    migrasi_kolom_pengguna_baru(kursor)

    kursor.execute("""
    CREATE TABLE IF NOT EXISTS video_clips (
        clip_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        youtube_url TEXT NOT NULL,
        video_title VARCHAR(255) NOT NULL,
        thumbnail_url TEXT,
        file_path VARCHAR(255),
        transcript_text TEXT,
        status_process VARCHAR(20) NOT NULL DEFAULT 'Processing',
        segment_timestamp VARCHAR(50) DEFAULT '00:00 - 00:40 (40 Detik)',
        has_watermark INTEGER DEFAULT 1,
        has_subtitle INTEGER DEFAULT 0,
        subtitle_lang VARCHAR(10) DEFAULT 'orig',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id)
    )
    """)

    kursor.execute("""
    CREATE TABLE IF NOT EXISTS transactions (
        transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id VARCHAR(100) UNIQUE NOT NULL,
        user_id INTEGER NOT NULL,
        amount DECIMAL(10, 2) NOT NULL,
        payment_status VARCHAR(20) NOT NULL DEFAULT 'Pending',
        snap_token VARCHAR(255),
        payment_type VARCHAR(50) DEFAULT 'QRIS',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id)
    )
    """)

    kursor.execute("""
    CREATE TABLE IF NOT EXISTS process_logs (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        clip_id INTEGER NOT NULL,
        process_type VARCHAR(50) NOT NULL,
        status VARCHAR(20) NOT NULL DEFAULT 'Success',
        error_message TEXT,
        execution_time_ms INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (clip_id) REFERENCES video_clips(clip_id)
    )
    """)

    kursor.execute("""
    CREATE TABLE IF NOT EXISTS system_configs (
        config_id INTEGER PRIMARY KEY AUTOINCREMENT,
        updated_by INTEGER,
        config_key VARCHAR(50) UNIQUE NOT NULL,
        config_value TEXT NOT NULL,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    kursor.execute(
        "INSERT OR IGNORE INTO system_configs (config_key, config_value) VALUES ('free_quota_limit', '2')"
    )
    kursor.execute(
        "INSERT OR IGNORE INTO system_configs (config_key, config_value) VALUES ('premium_price_idr', '39000')"
    )
    koneksi.commit()
    koneksi.close()


siapkan_tabel_db()


def enkripsi_sandi(kata_sandi: str) -> str:
    try:
        import bcrypt
        return bcrypt.hashpw(kata_sandi.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    except Exception:
        garam = os.urandom(16).hex()
        hasil_hash = hashlib.pbkdf2_hmac("sha256", kata_sandi.encode("utf-8"), garam.encode("utf-8"), 100000)
        return f"$pbkdf2${garam}${hasil_hash.hex()}"


def cek_kecocokan_sandi(sandi_input: str, hash_tersimpan: str) -> bool:
    if hash_tersimpan.startswith("$pbkdf2$"):
        bagian = hash_tersimpan.split("$")
        if len(bagian) != 4:
            return False
        garam = bagian[2]
        target = bagian[3]
        uji_hash = hashlib.pbkdf2_hmac("sha256", sandi_input.encode("utf-8"), garam.encode("utf-8"), 100000)
        return hmac.compare_digest(uji_hash.hex(), target)
    try:
        import bcrypt
        return bcrypt.checkpw(sandi_input.encode("utf-8"), hash_tersimpan.encode("utf-8"))
    except Exception:
        return False


def seed_akun_admin_awal():
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    email_admin = "admin@smartcut.com"
    kursor.execute("SELECT user_id, role FROM users WHERE email = ?", (email_admin,))
    baris_admin = kursor.fetchone()
    if not baris_admin:
        sandi_admin_hash = enkripsi_sandi("admin123")
        kursor.execute(
            """
            INSERT INTO users (nama, email, password_hash, role, account_status, is_active, sisa_kuota)
            VALUES (?, ?, ?, 'admin', 'Premium', 1, 999)
            """,
            ("Administrator SmartCut", email_admin, sandi_admin_hash),
        )
    else:
        kursor.execute(
            "UPDATE users SET role = 'admin', account_status = 'Premium', is_active = 1 WHERE email = ?",
            (email_admin,),
        )
    koneksi.commit()
    koneksi.close()


seed_akun_admin_awal()


def _kodekan_b64(data_byte: bytes) -> str:
    return base64.urlsafe_b64encode(data_byte).rstrip(b"=").decode("utf-8")


def _uraikan_b64(teks_b64: str) -> bytes:
    ganjalan = "=" * ((4 - len(teks_b64) % 4) % 4)
    return base64.urlsafe_b64decode(teks_b64 + ganjalan)


def buat_token_sesi(id_pengguna: int, email_pengguna: str, status_akun: str, peran_pengguna: str = None) -> str:
    kepala_token = {"alg": "HS256", "typ": "JWT"}
    waktu_sekarang = int(time.time())
    isi_muatan = {
        "sub": str(id_pengguna),
        "email": email_pengguna,
        "role": peran_pengguna if peran_pengguna else status_akun,
        "account_status": status_akun,
        "iat": waktu_sekarang,
        "exp": waktu_sekarang + (DURASI_SESI_JAM * 3600),
    }
    bagian_satu = _kodekan_b64(json.dumps(kepala_token, separators=(",", ":")).encode("utf-8"))
    bagian_dua = _kodekan_b64(json.dumps(isi_muatan, separators=(",", ":")).encode("utf-8"))
    teks_tanda_tangan = f"{bagian_satu}.{bagian_dua}".encode("utf-8")
    tanda_tangan = hmac.new(KUNCI_RAHASIA_JWT.encode("utf-8"), teks_tanda_tangan, hashlib.sha256).digest()
    return f"{bagian_satu}.{bagian_dua}.{_kodekan_b64(tanda_tangan)}"


def verifikasi_token_sesi(string_token: str) -> dict:
    pecahan = string_token.split(".")
    if len(pecahan) != 3:
        raise ValueError("Format token tidak valid")
    teks_tanda_tangan = f"{pecahan[0]}.{pecahan[1]}".encode("utf-8")
    tanda_tangan_valid = _kodekan_b64(
        hmac.new(KUNCI_RAHASIA_JWT.encode("utf-8"), teks_tanda_tangan, hashlib.sha256).digest()
    )
    if not hmac.compare_digest(pecahan[2], tanda_tangan_valid):
        raise ValueError("Signature JWT tidak valid")
    isi_muatan = json.loads(_uraikan_b64(pecahan[1]).decode("utf-8"))
    if isi_muatan.get("exp", 0) < int(time.time()):
        raise ValueError("Sesi token JWT telah berakhir")
    return isi_muatan


def validasi_tautan_youtube(tautan: str) -> tuple[bool, str]:
    if not tautan:
        return False, ""
    cocok = POLA_URL_YOUTUBE.search(tautan.strip())
    if not cocok:
        return False, ""
    return True, cocok.group(5)


def format_waktu(total_detik: int) -> str:
    menit, detik = divmod(int(total_detik or 0), 60)
    jam, menit = divmod(menit, 60)
    if jam > 0:
        return f"{jam:02d}:{menit:02d}:{detik:02d}"
    return f"{menit:02d}:{detik:02d}"


def ambil_durasi_asli_youtube(kode_video: str) -> int:
    tautan_tonton = f"https://www.youtube.com/watch?v={kode_video}"
    try:
        permintaan = urllib.request.Request(
            tautan_tonton,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8",
            },
        )
        with urllib.request.urlopen(permintaan, timeout=6) as respon:
            halaman_html = respon.read().decode("utf-8", errors="ignore")
            cari_detik = re.search(r'"lengthSeconds"\s*:\s*"(\d+)"', halaman_html)
            if cari_detik:
                return int(cari_detik.group(1))
            cari_ms = re.search(r'"approxDurationMs"\s*:\s*"(\d+)"', halaman_html)
            if cari_ms:
                return int(cari_ms.group(1)) // 1000
    except Exception:
        pass
    return 0


def ambil_info_video_youtube(tautan: str) -> dict:
    apakah_valid, kode_video = validasi_tautan_youtube(tautan)
    if not apakah_valid:
        raise ValueError("Hanya mendukung URL YouTube (youtube.com atau youtu.be)")

    tautan_bersih = f"https://www.youtube.com/watch?v={kode_video}"
    gambar_standar = f"https://i.ytimg.com/vi/{kode_video}/hqdefault.jpg"

    judul_video = f"YouTube Video ({kode_video})"
    nama_kanal = "YouTube Creator"
    url_gambar = gambar_standar

    try:
        tautan_oembed = f"https://www.youtube.com/oembed?url={urllib.parse.quote(tautan_bersih)}&format=json"
        permintaan = urllib.request.Request(tautan_oembed, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(permintaan, timeout=5) as respon:
            if respon.status == 200:
                data_json = json.loads(respon.read().decode("utf-8"))
                judul_video = data_json.get("title") or judul_video
                nama_kanal = data_json.get("author_name") or nama_kanal
                url_gambar = data_json.get("thumbnail_url") or url_gambar
    except Exception:
        pass

    detik_asli = ambil_durasi_asli_youtube(kode_video)
    if detik_asli <= 0:
        detik_asli = 180

    return {
        "valid": True,
        "youtube_url": tautan_bersih,
        "video_id": kode_video,
        "video_title": judul_video,
        "channel_name": nama_kanal,
        "duration_seconds": detik_asli,
        "duration_formatted": format_waktu(detik_asli),
        "thumbnail_url": url_gambar,
    }


def hitung_segmen_ramai(kode_video: str, durasi_total: int, judul_video: str, terjemahkan_id: bool) -> dict:
    return pilih_segmen_viral_40_detik(
        kode_video=kode_video,
        durasi_total=durasi_total,
        judul_video=judul_video,
        terjemahkan_id=terjemahkan_id,
        path_ffmpeg=PATH_FFMPEG,
        format_waktu_fn=format_waktu,
    )


def _bersihkan_teks_drawtext(teks: str) -> str:
    return (
        teks.replace("[ID] ", "")
        .replace("\\", "")
        .replace("'", "")
        .replace('"', "")
        .replace(":", "-")
        .replace("%", "")
        .replace(",", " ")
        .replace(";", " ")
        .replace("\n", " ")
        .strip()
    )


def _susun_filter_bottom_gradient_portrait() -> list[str]:
    """
    Subtle dark gradient pada 15% bagian bawah frame 1080x1920 (y=1632..1920, tinggi 288px)
    menggunakan 8 pita alpha bertingkat agar cepat (SIMD drawbox), menyamarkan sisa teks
    bawaan di tepi bawah, dan meningkatkan kontras Auto Subtitle SmartCut.
    """
    tinggi_total_grad = int(round(TINGGI_PORTRAIT * 0.15))  # 288px pada 1920p
    y_mulai_grad = TINGGI_PORTRAIT - tinggi_total_grad  # 1632
    alpha_tingkat = (0.07, 0.15, 0.24, 0.35, 0.46, 0.57, 0.67, 0.76)
    tinggi_pita = tinggi_total_grad // len(alpha_tingkat)  # 36px
    pita_list = []
    for idx, nilai_alpha in enumerate(alpha_tingkat):
        y_pita = y_mulai_grad + (idx * tinggi_pita)
        h_pita = (TINGGI_PORTRAIT - y_pita) if idx == len(alpha_tingkat) - 1 else tinggi_pita
        pita_list.append(
            f"drawbox=x=0:y={y_pita}:w={LEBAR_PORTRAIT}:h={h_pita}:color=black@{nilai_alpha:.2f}:t=fill"
        )
    return pita_list


def _susun_filter_overlay_portrait(
    pakai_watermark: bool,
    tambah_subtitle: bool,
    terjemahkan_id: bool,
    teks_subtitle: str,
    durasi_potong: int = DURASI_KLIP_WAJIB,
) -> list[str]:
    # Selalu pasang subtle dark gradient 15% bawah terlebih dahulu
    daftar_overlay = _susun_filter_bottom_gradient_portrait()

    if pakai_watermark:
        daftar_overlay.append(f"drawbox=x=0:y=0:w={LEBAR_PORTRAIT}:h=96:color=indigo@0.85:t=fill")
        daftar_overlay.append("drawtext=text='Web SmartCut (Free)':fontcolor=white:fontsize=34:x=32:y=30")

    if tambah_subtitle and teks_subtitle:
        teks_bersih = _bersihkan_teks_drawtext(teks_subtitle)
        if teks_bersih:
            label_bahasa = "[ID] " if terjemahkan_id else "[SUB] "
            daftar_kata = teks_bersih.split()
            jumlah_segmen = min(4, max(1, (len(daftar_kata) + 8) // 9))
            daftar_overlay.append("drawbox=y=ih-260:color=black@0.55:width=iw:height=120:t=fill")
            ukuran_per_segmen = max(1, (len(daftar_kata) + jumlah_segmen - 1) // jumlah_segmen)
            durasi_per_segmen = durasi_potong / float(jumlah_segmen)

            for idx in range(jumlah_segmen):
                potongan_kata = daftar_kata[idx * ukuran_per_segmen : (idx + 1) * ukuran_per_segmen]
                if not potongan_kata:
                    continue
                baris_teks = f"{label_bahasa}{' '.join(potongan_kata)}"[:58]
                t_awal = idx * durasi_per_segmen
                t_akhir = durasi_potong if idx == jumlah_segmen - 1 else (idx + 1) * durasi_per_segmen
                daftar_overlay.append(
                    f"drawtext=text='{baris_teks}':fontcolor=yellow:fontsize=32:"
                    f"x=(w-text_w)/2:y=h-214:enable='between(t\\,{t_awal:.2f}\\,{t_akhir:.2f})'"
                )
    return daftar_overlay


def _ekstrak_segmen_landscape_40s(
    tautan_youtube: str,
    lokasi_mentah: str,
    waktu_mulai_presisi: float,
    durasi_potong: int,
) -> bool:
    waktu_mulai_str = f"{waktu_mulai_presisi:.2f}"
    # Skala maks lebar 1280px agar ekstraksi cepat dan tetap tajam untuk crop Portrait 9:16
    filter_v_mentah = "scale='min(1280,iw)':-2:flags=bilinear,setsar=1"
    filter_a_mentah = f"apad=whole_dur={durasi_potong},afade=t=out:st={durasi_potong - 0.35:.2f}:d=0.35"

    def _bangun_arg_header(fmt_dict: dict) -> list[str]:
        headers = fmt_dict.get("http_headers") or {}
        ua = headers.get("User-Agent")
        arg = []
        if ua:
            arg.extend(["-user_agent", ua])
        baris_hdr = "".join(f"{k}: {v}\r\n" for k, v in headers.items() if k.lower() != "user-agent")
        if baris_hdr:
            arg.extend(["-headers", baris_hdr])
        return arg

    try:
        opsi_stream = {
            "format": (
                "bestvideo[height<=720][ext=mp4]+bestaudio[format_note*=original][ext=m4a]/"
                "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/"
                "bestvideo[height<=720]+bestaudio/best"
            ),
            "quiet": True,
            "no_warnings": True,
            "socket_timeout": 15,
        }
        with yt_dlp.YoutubeDL(opsi_stream) as pengekstrak:
            info_stream = pengekstrak.extract_info(tautan_youtube, download=False)
            format_terpilih = info_stream.get("requested_formats")

            if format_terpilih and len(format_terpilih) >= 2:
                stream_video = format_terpilih[0].get("url")
                stream_audio = format_terpilih[1].get("url")
                hdr_v = _bangun_arg_header(format_terpilih[0])
                hdr_a = _bangun_arg_header(format_terpilih[1])
                perintah = [
                    PATH_FFMPEG,
                    "-y",
                    *hdr_v,
                    "-ss",
                    waktu_mulai_str,
                    "-i",
                    stream_video,
                    *hdr_a,
                    "-ss",
                    waktu_mulai_str,
                    "-i",
                    stream_audio,
                    "-t",
                    str(durasi_potong),
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
                    "-r",
                    "25",
                    "-vf",
                    filter_v_mentah,
                    "-af",
                    filter_a_mentah,
                    "-c:v",
                    "libx264",
                    "-preset",
                    "ultrafast",
                    "-crf",
                    "23",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "128k",
                    "-ac",
                    "2",
                    lokasi_mentah,
                ]
                hasil = subprocess.run(perintah, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
                if hasil.returncode == 0 and os.path.exists(lokasi_mentah) and os.path.getsize(lokasi_mentah) > 20000:
                    return True
            elif info_stream.get("url"):
                stream_tunggal = info_stream.get("url")
                hdr_t = _bangun_arg_header(info_stream)
                perintah = [
                    PATH_FFMPEG,
                    "-y",
                    *hdr_t,
                    "-ss",
                    waktu_mulai_str,
                    "-i",
                    stream_tunggal,
                    "-t",
                    str(durasi_potong),
                    "-r",
                    "25",
                    "-vf",
                    filter_v_mentah,
                    "-af",
                    filter_a_mentah,
                    "-c:v",
                    "libx264",
                    "-preset",
                    "ultrafast",
                    "-crf",
                    "23",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "128k",
                    "-ac",
                    "2",
                    lokasi_mentah,
                ]
                hasil = subprocess.run(perintah, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
                if hasil.returncode == 0 and os.path.exists(lokasi_mentah) and os.path.getsize(lokasi_mentah) > 20000:
                    return True
    except Exception:
        pass

    berkas_unduh = f"{lokasi_mentah}.dl.mp4"
    try:
        opsi_rentang = {
            "format": "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=480]+bestaudio/best",
            "merge_output_format": "mp4",
            "outtmpl": berkas_unduh,
            "quiet": True,
            "no_warnings": True,
            "ffmpeg_location": PATH_FFMPEG,
            "download_ranges": yt_dlp.utils.download_range_func(
                None, [(waktu_mulai_presisi, waktu_mulai_presisi + float(durasi_potong) + 1.0)]
            ),
        }
        with yt_dlp.YoutubeDL(opsi_rentang) as pengekstrak:
            pengekstrak.download([tautan_youtube])

        if os.path.exists(berkas_unduh) and os.path.getsize(berkas_unduh) > 10000:
            perintah_norm = [
                PATH_FFMPEG,
                "-y",
                "-i",
                berkas_unduh,
                "-t",
                str(durasi_potong),
                "-r",
                "25",
                "-vf",
                filter_v_mentah,
                "-af",
                filter_a_mentah,
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-ac",
                "2",
                lokasi_mentah,
            ]
            hasil_norm = subprocess.run(perintah_norm, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
            if hasil_norm.returncode == 0 and os.path.exists(lokasi_mentah) and os.path.getsize(lokasi_mentah) > 20000:
                return True
    except Exception:
        pass
    finally:
        if os.path.exists(berkas_unduh):
            try:
                os.remove(berkas_unduh)
            except Exception:
                pass
    return False


def potong_video_vertikal(
    kode_video: str,
    tautan_youtube: str,
    lokasi_keluaran: str,
    detik_mulai: float | int,
    durasi_potong: int,
    pakai_watermark: bool,
    tambah_subtitle: bool = False,
    terjemahkan_id: bool = False,
    teks_subtitle: str = "",
) -> tuple[bool, str]:
    # Kunci paksa durasi tepat 40 detik & format Portrait 9:16 Full HD (1080x1920)
    durasi_potong = DURASI_KLIP_WAJIB
    waktu_mulai_presisi = max(0.0, float(detik_mulai))
    berkas_landscape_40s = os.path.join(
        FOLDER_SEMENTARA, f"landscape40s_{kode_video}_{int(time.time() * 1000)}.mp4"
    )

    daftar_overlay = _susun_filter_overlay_portrait(
        pakai_watermark=pakai_watermark,
        tambah_subtitle=tambah_subtitle,
        terjemahkan_id=terjemahkan_id,
        teks_subtitle=teks_subtitle,
        durasi_potong=durasi_potong,
    )
    filter_overlay_str = ",".join(daftar_overlay)

    try:
        ekstrak_ok = _ekstrak_segmen_landscape_40s(
            tautan_youtube=tautan_youtube,
            lokasi_mentah=berkas_landscape_40s,
            waktu_mulai_presisi=waktu_mulai_presisi,
            durasi_potong=durasi_potong,
        )
        if not ekstrak_ok:
            return False, "Gagal mengekstrak segmen sumber 40 detik dari YouTube."

        tracker_siap, _ = cek_ketersediaan_tracker()
        if tracker_siap:
            berhasil_ai, pesan_ai = reframe_portrait_active_speaker(
                jalur_input_mp4=berkas_landscape_40s,
                jalur_output_mp4=lokasi_keluaran,
                path_ffmpeg=PATH_FFMPEG,
                durasi_detik=durasi_potong,
                filter_overlay_tambahan=filter_overlay_str,
                folder_model=FOLDER_MODEL_AI,
            )
            if berhasil_ai:
                return True, pesan_ai

        # Fallback aman: Safe-Area Center Crop 9:16 (buang 14% bawah & 6% atas bila landscape) -> 1080x1920
        daftar_filter_center = [
            "crop=w=iw:h='if(gte(iw/ih\\,1.0)\\,trunc(ih*0.80/2)*2\\,ih)':x=0:y='if(gte(iw/ih\\,1.0)\\,trunc(ih*0.06/2)*2\\,0)'",
            f"scale={LEBAR_PORTRAIT}:{TINGGI_PORTRAIT}:force_original_aspect_ratio=increase:flags=bicubic",
            f"crop={LEBAR_PORTRAIT}:{TINGGI_PORTRAIT}",
            "setsar=1",
        ] + daftar_overlay
        perintah_center = [
            PATH_FFMPEG,
            "-y",
            "-i",
            berkas_landscape_40s,
            "-t",
            str(durasi_potong),
            "-vf",
            ",".join(daftar_filter_center),
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            lokasi_keluaran,
        ]
        hasil_center = subprocess.run(perintah_center, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=100)
        if hasil_center.returncode == 0 and os.path.exists(lokasi_keluaran) and os.path.getsize(lokasi_keluaran) > 20000:
            return True, "Sukses memotong segmen Portrait 9:16 (1080x1920 · Center Crop Fallback)"
    except Exception as galat:
        return False, f"Gagal merender klip Portrait 9:16: {str(galat)[:200]}"
    finally:
        if os.path.exists(berkas_landscape_40s):
            try:
                os.remove(berkas_landscape_40s)
            except Exception:
                pass

    return False, "Gagal merender video dari YouTube."


def proses_klip_latar_belakang(
    id_klip: int,
    kode_video: str,
    tautan_youtube: str,
    judul_video: str,
    durasi_detik: int,
    apakah_akun_free: bool,
    tambah_subtitle: bool,
    terjemahkan_id: bool,
):
    # FR-09, UC-07, UC-08: subtitle hanya untuk Premium; terjemahan wajib bergantung pada subtitle.
    tambah_subtitle = bool(tambah_subtitle) and not apakah_akun_free
    terjemahkan_id = bool(terjemahkan_id) and tambah_subtitle
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    try:
        waktu_mulai_1 = time.time()
        data_segmen = hitung_segmen_ramai(
            kode_video=kode_video,
            durasi_total=durasi_detik,
            judul_video=judul_video,
            terjemahkan_id=terjemahkan_id,
        )
        time.sleep(0.4)
        durasi_ms_1 = int((time.time() - waktu_mulai_1) * 1000)
        sinyal_label = data_segmen.get("signal_source", "Heatmap + Viral Transcript")
        skor_label = data_segmen.get("viral_score", 0.85)
        kursor.execute(
            "INSERT INTO process_logs (clip_id, process_type, status, execution_time_ms) VALUES (?, ?, ?, ?)",
            (
                id_klip,
                f"1. Deteksi Segmen Viral 40s [{sinyal_label} | Skor {skor_label}] ({data_segmen['timestamp_str']})",
                "Success",
                durasi_ms_1,
            ),
        )
        koneksi.commit()

        waktu_mulai_2 = time.time()
        nama_berkas = f"smartcut_clip_{id_klip}_{kode_video}.mp4"
        lokasi_simpan = os.path.join(FOLDER_KLIP, nama_berkas)

        berhasil, pesan_status = potong_video_vertikal(
            kode_video=kode_video,
            tautan_youtube=tautan_youtube,
            lokasi_keluaran=lokasi_simpan,
            detik_mulai=data_segmen.get("exact_start_sec", data_segmen["start_sec"]),
            durasi_potong=DURASI_KLIP_WAJIB,
            pakai_watermark=apakah_akun_free,
            tambah_subtitle=tambah_subtitle,
            terjemahkan_id=terjemahkan_id,
            teks_subtitle=data_segmen.get("transcript", ""),
        )
        durasi_ms_2 = int((time.time() - waktu_mulai_2) * 1000)

        if berhasil:
            kursor.execute(
                "INSERT INTO process_logs (clip_id, process_type, status, execution_time_ms) VALUES (?, ?, ?, ?)",
                (id_klip, "2. Ekstraksi Segmen Landscape 40s & Sinkronisasi Audio (yt-dlp)", "Success", durasi_ms_2 // 2),
            )
            kursor.execute(
                "INSERT INTO process_logs (clip_id, process_type, status, execution_time_ms) VALUES (?, ?, ?, ?)",
                (
                    id_klip,
                    f"3. Auto-Reframing 9:16 (1080x1920) & Render MP4 [{pesan_status[:72]}]",
                    "Success",
                    durasi_ms_2 - (durasi_ms_2 // 2),
                ),
            )
            kursor.execute(
                """
                UPDATE video_clips
                SET file_path = ?, transcript_text = ?, segment_timestamp = ?,
                    status_process = 'Completed',
                    has_watermark = ?, has_subtitle = ?, subtitle_lang = ?
                WHERE clip_id = ?
                """,
                (
                    nama_berkas,
                    data_segmen["transcript"],
                    data_segmen["timestamp_str"],
                    1 if apakah_akun_free else 0,
                    1 if tambah_subtitle else 0,
                    "id" if terjemahkan_id else "orig",
                    id_klip,
                ),
            )
        else:
            kursor.execute(
                "UPDATE video_clips SET status_process = 'Failed' WHERE clip_id = ?",
                (id_klip,),
            )
            kursor.execute(
                "INSERT INTO process_logs (clip_id, process_type, status, error_message, execution_time_ms) VALUES (?, ?, ?, ?, ?)",
                (id_klip, "Ekstraksi & Render FFMPEG", "Failed", pesan_status, durasi_ms_2),
            )
            if apakah_akun_free:
                kursor.execute("SELECT user_id FROM video_clips WHERE clip_id = ?", (id_klip,))
                baris_pemilik = kursor.fetchone()
                if baris_pemilik:
                    kursor.execute(
                        "UPDATE users SET sisa_kuota = sisa_kuota + 1, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
                        (baris_pemilik["user_id"],),
                    )
        koneksi.commit()
    except Exception as galat_latar:
        try:
            kursor.execute("UPDATE video_clips SET status_process = 'Failed' WHERE clip_id = ?", (id_klip,))
            kursor.execute(
                "INSERT INTO process_logs (clip_id, process_type, status, error_message, execution_time_ms) VALUES (?, ?, ?, ?, ?)",
                (id_klip, "Ekstraksi & Render FFMPEG", "Failed", str(galat_latar)[:200], 0),
            )
            if apakah_akun_free:
                kursor.execute("SELECT user_id FROM video_clips WHERE clip_id = ?", (id_klip,))
                baris_pemilik = kursor.fetchone()
                if baris_pemilik:
                    kursor.execute(
                        "UPDATE users SET sisa_kuota = sisa_kuota + 1, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
                        (baris_pemilik["user_id"],),
                    )
            koneksi.commit()
        except Exception:
            pass
    finally:
        koneksi.close()


def susun_data_klip(koneksi, baris_klip) -> dict:
    kursor = koneksi.cursor()
    kursor.execute(
        "SELECT * FROM process_logs WHERE clip_id = ? ORDER BY log_id ASC",
        (baris_klip["clip_id"],),
    )
    daftar_log = [dict(baris) for baris in kursor.fetchall()]
    objek_klip = dict(baris_klip)
    objek_klip["aspect_ratio"] = "9:16"
    objek_klip["duration_seconds"] = DURASI_KLIP_WAJIB
    objek_klip["download_url"] = f"/api/videos/download/{objek_klip['clip_id']}" if objek_klip.get("file_path") else None
    objek_klip["logs"] = daftar_log
    return objek_klip


HALAMAN_SWAGGER = """<!DOCTYPE html>
<html>
<head>
  <title>Web SmartCut API</title>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="stylesheet" type="text/css" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css" >
</head>
<body>
<div id="swagger-ui"></div>
<script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"> </script>
<script>
window.onload = function() {
  SwaggerUIBundle({
    url: "/openapi.json",
    dom_id: '#swagger-ui',
  })
}
</script>
</body>
</html>"""

SPESIFIKASI_OPENAPI = {
    "openapi": "3.0.2",
    "info": {
        "title": "Web SmartCut API",
        "version": VERSI_APLIKASI,
        "description": "Dokumentasi Endpoint REST API Web SmartCut",
    },
    "paths": {
        "/api/auth/register": {"post": {"summary": "Registrasi Akun Pengguna Baru"}},
        "/api/auth/login": {"post": {"summary": "Login & Pembuatan Token Sesi JWT"}},
        "/api/auth/me": {"get": {"summary": "Informasi Profil & Sisa Kuota Pengguna"}},
        "/api/videos/validate-url": {"post": {"summary": "Validasi Tautan YouTube & Ekstraksi Metadata"}},
        "/api/videos/create-clip": {"post": {"summary": "Pemrosesan Klip Video Vertikal 9:16"}},
        "/api/videos/my-clips": {"get": {"summary": "Daftar Riwayat Klip Pengguna"}},
        "/api/videos/download/{clip_id}": {"get": {"summary": "Unduh Berkas Video MP4"}},
        "/api/admin/stats": {"get": {"summary": "Dashboard Statistik Sistem (Admin Only - UC-09)"}},
        "/api/admin/users": {"get": {"summary": "Daftar Pengguna Terpaginasi & Pencarian (Admin Only - UC-10)"}},
        "/api/admin/users/{user_id}/status": {"patch": {"summary": "Ubah Status Akun Free/Premium & Aktif/Banned (Admin Only - UC-11 & UC-12)"}},
        "/api/admin/users/{user_id}/quota": {"patch": {"summary": "Tambah atau Atur Ulang Kuota Klip Pengguna (Admin Only)"}},
        "/api/admin/users/{user_id}": {"delete": {"summary": "Hapus Akun Pengguna (Admin Only)"}},
    },
}


async def baca_isi_request(receive) -> bytes:
    isi_body = b""
    while True:
        pesan = await receive()
        isi_body += pesan.get("body", b"")
        if not pesan.get("more_body", False):
            break
    return isi_body


async def kirim_respon_json(send, kode_status: int, muatan_data):
    data_terkode = json.dumps(muatan_data, default=str).encode("utf-8")
    daftar_header = [
        (b"content-type", b"application/json; charset=utf-8"),
        (b"access-control-allow-origin", b"*"),
        (b"access-control-allow-methods", b"GET, POST, PUT, PATCH, DELETE, OPTIONS"),
        (b"access-control-allow-headers", b"*"),
    ]
    await send({"type": "http.response.start", "status": kode_status, "headers": daftar_header})
    await send({"type": "http.response.body", "body": data_terkode})


def cek_otorisasi_pengguna(kamus_header: dict):
    header_auth = kamus_header.get("authorization", "")
    if not header_auth.startswith("Bearer "):
        return None, (401, {"detail": "Token otentikasi tidak ditemukan."})
    string_token = header_auth.split(" ", 1)[1].strip()
    try:
        muatan = verifikasi_token_sesi(string_token)
        id_pengguna = int(muatan["sub"])
    except Exception as galat:
        return None, (401, {"detail": str(galat)})

    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    kursor.execute("SELECT * FROM users WHERE user_id = ?", (id_pengguna,))
    baris_pengguna = kursor.fetchone()
    koneksi.close()
    if not baris_pengguna:
        return None, (401, {"detail": "Pengguna tidak ditemukan."})
    data_pengguna = dict(baris_pengguna)
    if int(data_pengguna.get("is_active", 1)) == 0 or data_pengguna.get("account_status") == "Banned":
        return None, (403, {"detail": "Akun Anda telah dinonaktifkan oleh administrator"})
    return data_pengguna, None


def cek_hak_akses_admin(kamus_header: dict):
    data_pengguna, galat_auth = cek_otorisasi_pengguna(kamus_header)
    if galat_auth:
        return None, galat_auth
    if data_pengguna.get("role") != "admin":
        return None, (403, {"detail": "Akses ditolak: Hanya administrator yang diizinkan"})
    return data_pengguna, None


def ambil_statistik_admin() -> dict:
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()

    kursor.execute("SELECT COUNT(*) AS total FROM users")
    total_pengguna = int(kursor.fetchone()["total"])

    kursor.execute("SELECT COUNT(*) AS total FROM video_clips")
    total_klip_dibuat = int(kursor.fetchone()["total"])

    kursor.execute("SELECT COUNT(*) AS total FROM users WHERE account_status = 'Premium' AND role != 'admin'")
    pengguna_premium = int(kursor.fetchone()["total"])

    kursor.execute("SELECT COUNT(*) AS total FROM users WHERE account_status = 'Free' AND role != 'admin'")
    pengguna_free = int(kursor.fetchone()["total"])

    kursor.execute("SELECT COUNT(*) AS total FROM users WHERE is_active = 1")
    pengguna_aktif = int(kursor.fetchone()["total"])

    kursor.execute("SELECT COUNT(*) AS total FROM users WHERE is_active = 0")
    pengguna_banned = int(kursor.fetchone()["total"])

    kursor.execute("SELECT COUNT(*) AS total, COALESCE(SUM(amount), 0) AS nominal FROM transactions WHERE payment_status = 'Success'")
    baris_trx = kursor.fetchone()
    total_transaksi_berhasil = int(baris_trx["total"])
    nominal_transaksi = int(float(baris_trx["nominal"] or 0))

    kursor.execute("SELECT COUNT(*) AS total FROM users WHERE account_status = 'Premium' AND role != 'admin'")
    premium_berbayar = int(kursor.fetchone()["total"])
    estimasi_pendapatan_idr = max(nominal_transaksi, premium_berbayar * 39000)

    koneksi.close()
    return {
        "total_pengguna": total_pengguna,
        "total_klip_dibuat": total_klip_dibuat,
        "pengguna_premium": pengguna_premium,
        "pengguna_free": pengguna_free,
        "pengguna_aktif": pengguna_aktif,
        "pengguna_banned": pengguna_banned,
        "total_transaksi_berhasil": total_transaksi_berhasil,
        "estimasi_pendapatan_idr": estimasi_pendapatan_idr,
    }


def ambil_daftar_pengguna_admin(
    kata_kunci: str = "",
    filter_role: str = "",
    filter_status: str = "",
    batas: int = 50,
    posisi: int = 0,
) -> list:
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()

    daftar_syarat = []
    daftar_parameter = []

    if kata_kunci:
        pola_cari = f"%{kata_kunci.strip()}%"
        daftar_syarat.append("(u.nama LIKE ? OR u.email LIKE ?)")
        daftar_parameter.extend([pola_cari, pola_cari])

    if filter_role in ("admin", "user"):
        daftar_syarat.append("u.role = ?")
        daftar_parameter.append(filter_role)

    if filter_status in ("Free", "Premium"):
        daftar_syarat.append("u.account_status = ?")
        daftar_parameter.append(filter_status)

    klausa_where = f"WHERE {' AND '.join(daftar_syarat)}" if daftar_syarat else ""
    kueri = f"""
        SELECT
            u.user_id,
            u.nama,
            u.email,
            u.role,
            u.account_status,
            u.is_active,
            u.sisa_kuota,
            u.created_at,
            u.updated_at,
            (SELECT COUNT(*) FROM video_clips vc WHERE vc.user_id = u.user_id) AS jumlah_klip
        FROM users u
        {klausa_where}
        ORDER BY u.user_id ASC
        LIMIT ? OFFSET ?
    """
    daftar_parameter.extend([max(1, int(batas)), max(0, int(posisi))])
    kursor.execute(kueri, tuple(daftar_parameter))
    daftar_pengguna = [dict(baris) for baris in kursor.fetchall()]
    koneksi.close()
    return daftar_pengguna


def perbarui_status_pengguna(
    id_target: int,
    status_akun_baru: str = None,
    status_aktif_baru: int = None,
    peran_baru: str = None,
):
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    kursor.execute("SELECT * FROM users WHERE user_id = ?", (int(id_target),))
    baris_target = kursor.fetchone()
    if not baris_target:
        koneksi.close()
        return None, (404, {"detail": "Pengguna tidak ditemukan"})

    data_target = dict(baris_target)
    apakah_admin_utama = data_target["email"].lower() == "admin@smartcut.com"

    status_akun_akhir = data_target["account_status"]
    status_aktif_akhir = int(data_target.get("is_active", 1))
    peran_akhir = data_target.get("role", "user")
    kuota_akhir = int(data_target.get("sisa_kuota", 2))

    if status_akun_baru is not None:
        if peran_akhir == "admin" or apakah_admin_utama:
            koneksi.close()
            return None, (400, {"detail": "Status akun Administrator tidak dapat diubah (Admin memiliki hak akses sistem penuh)"})
        if status_akun_baru not in ("Free", "Premium"):
            koneksi.close()
            return None, (400, {"detail": "Status akun harus 'Free' atau 'Premium'"})
        status_akun_akhir = status_akun_baru
        if status_akun_akhir == "Premium" and kuota_akhir < 999:
            kuota_akhir = 999
        elif status_akun_akhir == "Free" and kuota_akhir > 10:
            kuota_akhir = 2

    if status_aktif_baru is not None:
        nilai_aktif = 1 if int(status_aktif_baru) else 0
        if apakah_admin_utama and nilai_aktif == 0:
            koneksi.close()
            return None, (400, {"detail": "Akun administrator utama tidak boleh dinonaktifkan"})
        status_aktif_akhir = nilai_aktif

    if peran_baru is not None:
        if peran_baru not in ("user", "admin"):
            koneksi.close()
            return None, (400, {"detail": "Role harus 'user' atau 'admin'"})
        if apakah_admin_utama and peran_baru != "admin":
            koneksi.close()
            return None, (400, {"detail": "Role administrator utama tidak boleh diubah"})
        peran_akhir = peran_baru

    kursor.execute(
        """
        UPDATE users
        SET account_status = ?, is_active = ?, role = ?, sisa_kuota = ?, updated_at = CURRENT_TIMESTAMP
        WHERE user_id = ?
        """,
        (status_akun_akhir, status_aktif_akhir, peran_akhir, kuota_akhir, int(id_target)),
    )
    koneksi.commit()
    kursor.execute(
        """
        SELECT user_id, nama, email, role, account_status, is_active, sisa_kuota, created_at, updated_at,
               (SELECT COUNT(*) FROM video_clips vc WHERE vc.user_id = users.user_id) AS jumlah_klip
        FROM users WHERE user_id = ?
        """,
        (int(id_target),),
    )
    data_terbaru = dict(kursor.fetchone())
    koneksi.close()
    return data_terbaru, None


def perbarui_kuota_pengguna(id_target: int, tambah_kuota: int = None, atur_kuota_langsung: int = None):
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    kursor.execute("SELECT * FROM users WHERE user_id = ?", (int(id_target),))
    baris_target = kursor.fetchone()
    if not baris_target:
        koneksi.close()
        return None, (404, {"detail": "Pengguna tidak ditemukan"})

    kuota_sekarang = int(baris_target["sisa_kuota"])
    if atur_kuota_langsung is not None:
        kuota_baru = max(0, int(atur_kuota_langsung))
    else:
        penambahan = int(tambah_kuota) if tambah_kuota is not None else 5
        kuota_baru = max(0, kuota_sekarang + penambahan)

    kursor.execute(
        "UPDATE users SET sisa_kuota = ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
        (kuota_baru, int(id_target)),
    )
    koneksi.commit()
    kursor.execute(
        """
        SELECT user_id, nama, email, role, account_status, is_active, sisa_kuota, created_at, updated_at,
               (SELECT COUNT(*) FROM video_clips vc WHERE vc.user_id = users.user_id) AS jumlah_klip
        FROM users WHERE user_id = ?
        """,
        (int(id_target),),
    )
    data_terbaru = dict(kursor.fetchone())
    koneksi.close()
    return data_terbaru, None


def hapus_data_pengguna(id_target: int, id_admin_eksekutor: int = None):
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    kursor.execute("SELECT * FROM users WHERE user_id = ?", (int(id_target),))
    baris_target = kursor.fetchone()
    if not baris_target:
        koneksi.close()
        return None, (404, {"detail": "Pengguna tidak ditemukan"})

    data_target = dict(baris_target)
    if data_target["email"].lower() == "admin@smartcut.com":
        koneksi.close()
        return None, (400, {"detail": "Akun administrator utama tidak boleh dihapus"})

    if id_admin_eksekutor is not None and int(id_target) == int(id_admin_eksekutor):
        koneksi.close()
        return None, (400, {"detail": "Anda tidak dapat menghapus akun yang sedang digunakan"})

    kcursor = kursor
    kursor.execute(
        "DELETE FROM process_logs WHERE clip_id IN (SELECT clip_id FROM video_clips WHERE user_id = ?)",
        (int(id_target),),
    )
    kursor.execute("DELETE FROM video_clips WHERE user_id = ?", (int(id_target),))
    kursor.execute("DELETE FROM transactions WHERE user_id = ?", (int(id_target),))
    kursor.execute("DELETE FROM users WHERE user_id = ?", (int(id_target),))
    koneksi.commit()
    koneksi.close()
    return {"message": f"Pengguna {data_target['email']} berhasil dihapus", "deleted_user_id": int(id_target)}, None


def ambil_pengaturan_sistem():
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    kursor.execute("SELECT config_key, config_value FROM system_configs")
    baris_semua = kursor.fetchall()
    koneksi.close()
    hasil = {}
    for b in baris_semua:
        hasil[b["config_key"]] = b["config_value"]
    return {
        "free_quota_limit": int(hasil.get("free_quota_limit", 2)),
        "premium_price_idr": int(float(hasil.get("premium_price_idr", 39000))),
    }


def perbarui_pengaturan_sistem(free_quota: int = None, premium_price: int = None):
    if free_quota is not None:
        if isinstance(free_quota, bool) or (isinstance(free_quota, float) and not free_quota.is_integer()):
            raise ValueError("Nilai kuota harus berupa angka bulat positif.")
        try:
            q_bersih = int(free_quota)
        except (TypeError, ValueError):
            raise ValueError("Nilai kuota harus berupa angka bulat positif.")
        if q_bersih < 0:
            raise ValueError("Nilai kuota harus berupa angka bulat positif.")
    if premium_price is not None:
        if isinstance(premium_price, bool):
            raise ValueError("Nominal harga tidak valid (minimal Rp 1.000).")
        try:
            p_bersih = int(premium_price)
        except (TypeError, ValueError):
            raise ValueError("Nominal harga tidak valid (minimal Rp 1.000).")
        if p_bersih < 1000:
            raise ValueError("Nominal harga tidak valid (minimal Rp 1.000).")

    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    if free_quota is not None:
        kursor.execute(
            "INSERT INTO system_configs (config_key, config_value) VALUES ('free_quota_limit', ?) "
            "ON CONFLICT(config_key) DO UPDATE SET config_value = ?, updated_at = CURRENT_TIMESTAMP",
            (str(q_bersih), str(q_bersih)),
        )
        kursor.execute(
            "UPDATE users SET sisa_kuota = ?, updated_at = CURRENT_TIMESTAMP WHERE account_status = 'Free'",
            (q_bersih,),
        )
    if premium_price is not None:
        kursor.execute(
            "INSERT INTO system_configs (config_key, config_value) VALUES ('premium_price_idr', ?) "
            "ON CONFLICT(config_key) DO UPDATE SET config_value = ?, updated_at = CURRENT_TIMESTAMP",
            (str(p_bersih), str(p_bersih)),
        )
    koneksi.commit()
    koneksi.close()
    return ambil_pengaturan_sistem()


def ambil_daftar_transaksi_admin(batas: int = 50, posisi: int = 0, filter_status: str = ""):
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    klausa = []
    param = []
    if filter_status:
        klausa.append("LOWER(t.payment_status) = LOWER(?)")
        param.append(filter_status)
    where_str = f"WHERE {' AND '.join(klausa)}" if klausa else ""
    kueri = f"""
        SELECT t.transaction_id, t.order_id, t.user_id, t.amount, LOWER(t.payment_status) AS payment_status,
               t.snap_token, t.payment_type, t.created_at,
               u.nama AS nama_pengguna, u.email AS email_pengguna
        FROM transactions t
        LEFT JOIN users u ON u.user_id = t.user_id
        {where_str}
        ORDER BY t.transaction_id DESC
        LIMIT ? OFFSET ?
    """
    param.extend([max(1, int(batas)), max(0, int(posisi))])
    kursor.execute(kueri, tuple(param))
    daftar = [dict(b) for b in kursor.fetchall()]
    koneksi.close()
    return daftar


def apakah_kunci_midtrans_asli() -> bool:
    kunci = ambil_kunci_server_midtrans()
    return (
        kunci.startswith("SB-Mid-server-")
        and kunci not in ("SB-Mid-server-SmartCutSandbox2026", "SB-Mid-server-XXXXXXXXXXXXXXXXXXXX")
        and len(kunci) > 20
    )


def buat_transaksi_midtrans_snap(data_pengguna: dict, metode_pembayaran: str = "QRIS"):
    server_key = ambil_kunci_server_midtrans()
    client_key = ambil_kunci_client_midtrans()
    pengaturan = ambil_pengaturan_sistem()
    nominal_tagihan = int(pengaturan.get("premium_price_idr", 39000))
    awalan_order = f"SMC-{data_pengguna['user_id']}-{int(time.time())}"
    kode_pesanan = f"{awalan_order}-{uuid.uuid4().hex[:4].upper()}"

    token_snap = f"snap-sb-{uuid.uuid4().hex[:16]}"
    redirect_url = f"https://app.sandbox.midtrans.com/snap/v2/vtweb/{token_snap}"
    mode_integrasi = "sandbox_simulator"
    nomor_va_simulasi = ""
    payload_qris = ""
    qr_image_url = ""
    is_official_qr = False
    is_official_va = False
    midtrans_error = None

    detail_pelanggan = {
        "first_name": data_pengguna.get("nama", "Pengguna SmartCut"),
        "email": data_pengguna.get("email", "user@smartcut.com"),
    }

    if apakah_kunci_midtrans_asli():
        kredensial_b64 = base64.b64encode(f"{server_key}:".encode("utf-8")).decode("utf-8")
        if metode_pembayaran.upper() == "QRIS":
            daftar_skema_qris = [
                {"payment_type": "qris", "qris": {"acquirer": "gopay"}},
                {"payment_type": "qris"},
                {"payment_type": "gopay"},
            ]
            for indeks, skema in enumerate(daftar_skema_qris):
                kandidat_order = kode_pesanan if indeks == 0 else f"{awalan_order}-{uuid.uuid4().hex[:4].upper()}"
                muatan_charge = {
                    **skema,
                    "transaction_details": {
                        "order_id": kandidat_order,
                        "gross_amount": nominal_tagihan,
                    },
                    "customer_details": detail_pelanggan,
                }
                try:
                    permintaan_charge = urllib.request.Request(
                        "https://api.sandbox.midtrans.com/v2/charge",
                        data=json.dumps(muatan_charge).encode("utf-8"),
                        headers={
                            "Accept": "application/json",
                            "Content-Type": "application/json",
                            "Authorization": f"Basic {kredensial_b64}",
                        },
                        method="POST",
                    )
                    with urllib.request.urlopen(permintaan_charge, timeout=12) as respon_charge:
                        data_charge = json.loads(respon_charge.read().decode("utf-8"))
                        status_kode = str(data_charge.get("status_code", ""))
                        if status_kode in ("200", "201", "202"):
                            url_ditemukan = ""
                            for aksi in data_charge.get("actions", []):
                                if aksi.get("name") in ("generate-qr-code", "generate-qr-code-v2") and aksi.get("url"):
                                    url_ditemukan = aksi["url"]
                                    break
                            if url_ditemukan:
                                kode_pesanan = kandidat_order
                                qr_image_url = url_ditemukan
                                payload_qris = data_charge.get("qr_string", "")
                                is_official_qr = True
                                mode_integrasi = "live_sandbox"
                                midtrans_error = None
                                break
                            midtrans_error = "Midtrans tidak mengembalikan URL QR Code pada actions"
                        else:
                            midtrans_error = data_charge.get("status_message", f"Midtrans status {status_kode}")
                            print(f"[MIDTRANS QRIS ATTEMPT {indeks + 1} REJECTED]: {data_charge}")
                except urllib.error.HTTPError as err_http:
                    isi_err = err_http.read().decode("utf-8", errors="ignore")
                    midtrans_error = f"HTTP {err_http.code}: {isi_err}"
                    print(f"[MIDTRANS QRIS HTTP ERROR]: {midtrans_error}")
                    if err_http.code in (401, 403):
                        break
                except Exception as galat_charge:
                    midtrans_error = str(galat_charge)
                    print(f"[MIDTRANS QRIS ERROR]: {galat_charge}")
                    break
        else:
            muatan_va = {
                "payment_type": "bank_transfer",
                "transaction_details": {
                    "order_id": kode_pesanan,
                    "gross_amount": nominal_tagihan,
                },
                "customer_details": detail_pelanggan,
                "bank_transfer": {"bank": "bca"},
            }
            try:
                permintaan_va = urllib.request.Request(
                    "https://api.sandbox.midtrans.com/v2/charge",
                    data=json.dumps(muatan_va).encode("utf-8"),
                    headers={
                        "Accept": "application/json",
                        "Content-Type": "application/json",
                        "Authorization": f"Basic {kredensial_b64}",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(permintaan_va, timeout=12) as respon_va:
                    data_va = json.loads(respon_va.read().decode("utf-8"))
                    status_kode = str(data_va.get("status_code", ""))
                    if status_kode in ("200", "201", "202"):
                        va_list = data_va.get("va_numbers", [])
                        if va_list and va_list[0].get("va_number"):
                            nomor_va_simulasi = va_list[0]["va_number"]
                            is_official_va = True
                            mode_integrasi = "live_sandbox"
                        elif data_va.get("permata_va_number"):
                            nomor_va_simulasi = data_va["permata_va_number"]
                            is_official_va = True
                            mode_integrasi = "live_sandbox"
                        else:
                            midtrans_error = "Midtrans tidak mengembalikan nomor Virtual Account"
                    else:
                        midtrans_error = data_va.get("status_message", f"Midtrans status {status_kode}")
                        print(f"[MIDTRANS VA REJECTED]: {data_va}")
            except urllib.error.HTTPError as err_http:
                isi_err = err_http.read().decode("utf-8", errors="ignore")
                midtrans_error = f"HTTP {err_http.code}: {isi_err}"
                print(f"[MIDTRANS VA HTTP ERROR]: {midtrans_error}")
            except Exception as galat_va:
                midtrans_error = str(galat_va)
                print(f"[MIDTRANS VA ERROR]: {galat_va}")

    label_metode = "QRIS (Midtrans)" if metode_pembayaran.upper() == "QRIS" else f"{metode_pembayaran} (Midtrans)"
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    kursor.execute(
        """
        INSERT INTO transactions (order_id, user_id, amount, payment_status, snap_token, payment_type)
        VALUES (?, ?, ?, 'pending', ?, ?)
        """,
        (kode_pesanan, data_pengguna["user_id"], nominal_tagihan, token_snap, label_metode),
    )
    id_transaksi = kursor.lastrowid
    koneksi.commit()
    koneksi.close()

    return {
        "transaction_id": id_transaksi,
        "order_id": kode_pesanan,
        "snap_token": token_snap,
        "redirect_url": redirect_url,
        "amount": nominal_tagihan,
        "payment_status": "pending",
        "payment_type": label_metode,
        "mode": mode_integrasi,
        "client_key": client_key,
        "va_number": nomor_va_simulasi,
        "qr_code_payload": payload_qris,
        "qr_image_url": qr_image_url,
        "is_official_qr": is_official_qr,
        "is_official_va": is_official_va,
        "midtrans_error": midtrans_error,
    }


def hitung_signature_midtrans(order_id: str, status_code: str, gross_amount: str) -> str:
    server_key = ambil_kunci_server_midtrans()
    bahan = f"{order_id}{status_code}{gross_amount}{server_key}"
    return hashlib.sha512(bahan.encode("utf-8")).hexdigest()


def selesaikan_pembayaran_midtrans(
    order_id: str,
    transaction_status: str = "settlement",
    payment_type: str = "QRIS (Midtrans Sandbox)",
    status_code: str = "200",
    signature_key: str = None,
    diverifikasi_midtrans: bool = False,
):
    # diverifikasi_midtrans=True hanya boleh diberikan oleh pemanggil internal yang sudah
    # memeriksa status transaksi langsung ke server Midtrans (server-to-server, Server Key).
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    kursor.execute("SELECT * FROM transactions WHERE order_id = ?", (order_id,))
    baris_tx = kursor.fetchone()
    if not baris_tx:
        koneksi.close()
        return None, (404, {"detail": "Order ID transaksi tidak ditemukan"})

    data_tx = dict(baris_tx)
    gross_str = f"{int(float(data_tx['amount']))}.00"
    signature_valid = hitung_signature_midtrans(order_id, str(status_code), gross_str)

    if not diverifikasi_midtrans:
        if not signature_key or not hmac.compare_digest(str(signature_key), signature_valid):
            koneksi.close()
            return None, (403, {"detail": "Signature key Midtrans tidak valid"})

    st_bersih = (transaction_status or "settlement").lower()
    if st_bersih in ("capture", "settlement", "success"):
        status_akhir = "success"
    elif st_bersih in ("pending",):
        status_akhir = "pending"
    else:
        status_akhir = "failed"

    metode_akhir = payment_type or data_tx.get("payment_type") or "QRIS (Midtrans Sandbox)"
    kursor.execute(
        "UPDATE transactions SET payment_status = ?, payment_type = ? WHERE order_id = ?",
        (status_akhir, metode_akhir, order_id),
    )

    if status_akhir == "success":
        kursor.execute(
            "UPDATE users SET account_status = 'Premium', sisa_kuota = 999, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
            (data_tx["user_id"],),
        )

    koneksi.commit()
    kursor.execute("SELECT * FROM users WHERE user_id = ?", (data_tx["user_id"],))
    baris_user = kursor.fetchone()
    pengguna_terbaru = dict(baris_user) if baris_user else {}
    if "password_hash" in pengguna_terbaru:
        del pengguna_terbaru["password_hash"]
    koneksi.close()

    return {
        "message": "Pembayaran Midtrans berhasil diverifikasi" if status_akhir == "success" else f"Status transaksi: {status_akhir}",
        "order_id": order_id,
        "payment_status": status_akhir,
        "payment_type": metode_akhir,
        "amount": int(float(data_tx["amount"])),
        "sha512_signature_verified": signature_valid[:32] + "...",
        "user": pengguna_terbaru,
    }, None


def ambil_daftar_klip_admin(batas: int = 50, posisi: int = 0, filter_status: str = ""):
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    klausa = []
    param = []
    if filter_status:
        klausa.append("vc.status_process = ?")
        param.append(filter_status)
    where_str = f"WHERE {' AND '.join(klausa)}" if klausa else ""
    kueri = f"""
        SELECT vc.clip_id, vc.user_id, vc.youtube_url, vc.video_title, vc.thumbnail_url,
               vc.file_path, vc.status_process, vc.segment_timestamp, vc.has_watermark,
               vc.has_subtitle, vc.subtitle_lang, vc.created_at,
               u.nama AS nama_pengguna, u.email AS email_pengguna,
               (SELECT execution_time_ms FROM process_logs pl WHERE pl.clip_id = vc.clip_id ORDER BY pl.log_id DESC LIMIT 1) AS execution_time_ms
        FROM video_clips vc
        LEFT JOIN users u ON u.user_id = vc.user_id
        {where_str}
        ORDER BY vc.clip_id DESC
        LIMIT ? OFFSET ?
    """
    param.extend([max(1, int(batas)), max(0, int(posisi))])
    kursor.execute(kueri, tuple(param))
    daftar = [dict(b) for b in kursor.fetchall()]
    koneksi.close()
    return daftar


def format_ukuran_byte(ukuran_byte: int) -> str:
    if ukuran_byte < 1024:
        return f"{ukuran_byte} B"
    elif ukuran_byte < 1024 * 1024:
        return f"{ukuran_byte / 1024:.1f} KB"
    elif ukuran_byte < 1024 * 1024 * 1024:
        return f"{ukuran_byte / (1024 * 1024):.2f} MB"
    else:
        return f"{ukuran_byte / (1024 * 1024 * 1024):.2f} GB"


def ambil_info_penyimpanan_server() -> dict:
    total_ukuran_klip = 0
    jumlah_berkas_klip = 0
    total_ukuran_temp = 0
    jumlah_berkas_temp = 0

    if os.path.exists(FOLDER_KLIP):
        for akar, _, berkas_list in os.walk(FOLDER_KLIP):
            for b in berkas_list:
                jalur = os.path.join(akar, b)
                if os.path.isfile(jalur):
                    total_ukuran_klip += os.path.getsize(jalur)
                    jumlah_berkas_klip += 1

    if os.path.exists(FOLDER_SEMENTARA):
        for akar, _, berkas_list in os.walk(FOLDER_SEMENTARA):
            for b in berkas_list:
                jalur = os.path.join(akar, b)
                if os.path.isfile(jalur):
                    total_ukuran_temp += os.path.getsize(jalur)
                    jumlah_berkas_temp += 1

    total_semua = total_ukuran_klip + total_ukuran_temp

    total_disk = 100 * 1024 * 1024 * 1024
    sisa_disk = 50 * 1024 * 1024 * 1024
    try:
        import shutil
        penggunaan_disk = shutil.disk_usage(FOLDER_UTAMA)
        total_disk = penggunaan_disk.total
        sisa_disk = penggunaan_disk.free
    except Exception:
        pass

    return {
        "clips_dir": FOLDER_KLIP,
        "clips_count": jumlah_berkas_klip,
        "clips_size_bytes": total_ukuran_klip,
        "clips_size_formatted": format_ukuran_byte(total_ukuran_klip),
        "temp_count": jumlah_berkas_temp,
        "temp_size_bytes": total_ukuran_temp,
        "temp_size_formatted": format_ukuran_byte(total_ukuran_temp),
        "total_app_storage_bytes": total_semua,
        "total_app_storage_formatted": format_ukuran_byte(total_semua),
        "disk_total_bytes": total_disk,
        "disk_free_bytes": sisa_disk,
        "disk_free_formatted": format_ukuran_byte(sisa_disk),
    }


def bersihkan_file_klip_lama(batas_hari: int = 30, bersihkan_temp: bool = True) -> dict:
    waktu_sekarang = time.time()
    detik_batas = batas_hari * 86400
    berkas_terhapus = []
    total_byte_dibebaskan = 0

    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()

    if os.path.exists(FOLDER_KLIP):
        for akar, _, berkas_list in os.walk(FOLDER_KLIP):
            for b in berkas_list:
                jalur_lengkap = os.path.join(akar, b)
                if not os.path.isfile(jalur_lengkap):
                    continue
                waktu_modifikasi = os.path.getmtime(jalur_lengkap)
                usia_detik = waktu_sekarang - waktu_modifikasi
                if usia_detik >= detik_batas or batas_hari == 0:
                    ukuran = os.path.getsize(jalur_lengkap)
                    try:
                        os.remove(jalur_lengkap)
                        total_byte_dibebaskan += ukuran
                        berkas_terhapus.append(b)
                        kursor.execute(
                            "UPDATE video_clips SET status_process = 'Archived' WHERE file_path LIKE ?",
                            (f"%{b}%",),
                        )
                    except Exception:
                        pass

    if bersihkan_temp and os.path.exists(FOLDER_SEMENTARA):
        for akar, _, berkas_list in os.walk(FOLDER_SEMENTARA):
            for b in berkas_list:
                jalur_lengkap = os.path.join(akar, b)
                if os.path.isfile(jalur_lengkap):
                    ukuran = os.path.getsize(jalur_lengkap)
                    try:
                        os.remove(jalur_lengkap)
                        total_byte_dibebaskan += ukuran
                    except Exception:
                        pass

    koneksi.commit()
    koneksi.close()

    return {
        "success": True,
        "retention_days_limit": batas_hari,
        "deleted_clips_count": len(berkas_terhapus),
        "freed_bytes": total_byte_dibebaskan,
        "freed_formatted": format_ukuran_byte(total_byte_dibebaskan),
        "deleted_files_sample": berkas_terhapus[:10],
    }


def ambil_kuota_global_free():
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    kursor.execute("SELECT config_value FROM system_configs WHERE config_key = 'free_quota_limit'")
    baris = kursor.fetchone()
    koneksi.close()
    return int(baris["config_value"]) if baris and baris["config_value"] else 2


def atur_kuota_global_pengguna_free(kuota_baru: int):
    if isinstance(kuota_baru, bool) or (isinstance(kuota_baru, float) and not kuota_baru.is_integer()):
        return None, (400, {"detail": "Nilai kuota harus berupa angka bulat positif."})
    try:
        kuota_bersih = int(kuota_baru)
    except (TypeError, ValueError):
        return None, (400, {"detail": "Nilai kuota harus berupa angka bulat positif."})
    if kuota_bersih < 0:
        return None, (400, {"detail": "Nilai kuota harus berupa angka bulat positif."})
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    kursor.execute(
        "INSERT INTO system_configs (config_key, config_value) VALUES ('free_quota_limit', ?) "
        "ON CONFLICT(config_key) DO UPDATE SET config_value = ?, updated_at = CURRENT_TIMESTAMP",
        (str(kuota_bersih), str(kuota_bersih)),
    )
    kursor.execute(
        "UPDATE users SET sisa_kuota = ?, updated_at = CURRENT_TIMESTAMP WHERE account_status = 'Free'",
        (kuota_bersih,),
    )
    jumlah_diupdate = kursor.rowcount
    koneksi.commit()
    koneksi.close()
    return {"kuota_baru": kuota_bersih, "jumlah_pengguna_terdampak": jumlah_diupdate}, None


async def app(scope, receive, send):
    if scope["type"] != "http":
        return

    metode_http = scope["method"].upper()
    jalur_url = scope["path"]
    kamus_header = {k.decode("latin1").lower(): v.decode("latin1") for k, v in scope.get("headers", [])}

    if metode_http == "OPTIONS":
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    (b"access-control-allow-origin", b"*"),
                    (b"access-control-allow-methods", b"GET, POST, PUT, PATCH, DELETE, OPTIONS"),
                    (b"access-control-allow-headers", b"*"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": b""})
        return

    if metode_http == "GET" and jalur_url == "/docs":
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", b"text/html; charset=utf-8")],
            }
        )
        await send({"type": "http.response.body", "body": HALAMAN_SWAGGER.encode("utf-8")})
        return

    if metode_http == "GET" and jalur_url == "/openapi.json":
        await kirim_respon_json(send, 200, SPESIFIKASI_OPENAPI)
        return

    if metode_http == "POST" and jalur_url == "/api/auth/register":
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        nama_input = (muatan.get("nama") or "").strip()
        email_input = (muatan.get("email") or "").lower().strip()
        sandi_input = muatan.get("password") or ""

        if not nama_input:
            await kirim_respon_json(send, 400, {"detail": "Nama lengkap wajib diisi."})
            return
        if not POLA_EMAIL.match(email_input):
            await kirim_respon_json(send, 400, {"detail": "Format email tidak valid."})
            return
        if len(sandi_input) < 8:
            await kirim_respon_json(send, 400, {"detail": "Password minimal 8 karakter."})
            return

        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute("SELECT user_id FROM users WHERE email = ?", (email_input,))
        if kursor.fetchone():
            koneksi.close()
            await kirim_respon_json(send, 400, {"detail": "Email sudah digunakan"})
            return

        sandi_terenkripsi = enkripsi_sandi(sandi_input)
        kuota_awal_free = ambil_kuota_global_free()
        kursor.execute(
            "INSERT INTO users (nama, email, password_hash, role, account_status, is_active, sisa_kuota) VALUES (?, ?, ?, 'user', 'Free', 1, ?)",
            (nama_input, email_input, sandi_terenkripsi, kuota_awal_free),
        )
        koneksi.commit()
        id_baru = kursor.lastrowid
        kursor.execute("SELECT * FROM users WHERE user_id = ?", (id_baru,))
        data_pengguna = dict(kursor.fetchone())
        koneksi.close()

        token_akses = buat_token_sesi(
            data_pengguna["user_id"],
            data_pengguna["email"],
            data_pengguna["account_status"],
            data_pengguna.get("role", "user"),
        )
        await kirim_respon_json(
            send,
            201,
            {
                "message": "Pendaftaran akun berhasil!",
                "access_token": token_akses,
                "token_type": "bearer",
                "expires_in_hours": 24,
                "user": data_pengguna,
            },
        )
        return

    if metode_http == "POST" and jalur_url == "/api/auth/login":
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        email_input = (muatan.get("email") or "").lower().strip()
        sandi_input = muatan.get("password") or ""

        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute("SELECT * FROM users WHERE email = ?", (email_input,))
        baris_pengguna = kursor.fetchone()
        koneksi.close()

        if not baris_pengguna or not cek_kecocokan_sandi(sandi_input, baris_pengguna["password_hash"]):
            await kirim_respon_json(send, 401, {"detail": "Email atau password salah"})
            return

        data_pengguna = dict(baris_pengguna)
        if int(data_pengguna.get("is_active", 1)) == 0 or data_pengguna["account_status"] == "Banned":
            await kirim_respon_json(send, 403, {"detail": "Akun Anda telah dinonaktifkan oleh administrator"})
            return

        token_akses = buat_token_sesi(
            data_pengguna["user_id"],
            data_pengguna["email"],
            data_pengguna["account_status"],
            data_pengguna.get("role", "user"),
        )
        await kirim_respon_json(
            send,
            200,
            {
                "message": "Login berhasil!",
                "access_token": token_akses,
                "token_type": "bearer",
                "expires_in_hours": 24,
                "user": data_pengguna,
            },
        )
        return

    if metode_http == "GET" and jalur_url == "/api/auth/me":
        data_pengguna, galat_auth = cek_otorisasi_pengguna(kamus_header)
        if galat_auth:
            await kirim_respon_json(send, galat_auth[0], galat_auth[1])
            return
        await kirim_respon_json(send, 200, data_pengguna)
        return

    if metode_http == "POST" and jalur_url == "/api/videos/validate-url":
        data_pengguna, galat_auth = cek_otorisasi_pengguna(kamus_header)
        if galat_auth:
            await kirim_respon_json(send, galat_auth[0], galat_auth[1])
            return
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        tautan_input = muatan.get("youtube_url") or ""
        try:
            info_video = ambil_info_video_youtube(tautan_input)
            await kirim_respon_json(send, 200, info_video)
        except ValueError as galat:
            await kirim_respon_json(send, 400, {"detail": str(galat)})
        return

    if metode_http == "POST" and jalur_url == "/api/videos/create-clip":
        data_pengguna, galat_auth = cek_otorisasi_pengguna(kamus_header)
        if galat_auth:
            await kirim_respon_json(send, galat_auth[0], galat_auth[1])
            return
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        tautan_input = muatan.get("youtube_url") or ""
        opsi_subtitle = bool(muatan.get("add_subtitle", False))
        opsi_terjemah = bool(muatan.get("translate_id", False))
        # Kunci paksa aspek rasio output selalu Portrait 9:16 (abaikan opsi landscape dari klien)
        rasio_output = "9:16"

        apakah_valid, kode_video = validasi_tautan_youtube(tautan_input)
        if not apakah_valid:
            await kirim_respon_json(send, 400, {"detail": "Hanya mendukung URL YouTube"})
            return

        apakah_free = data_pengguna["account_status"] == "Free"
        opsi_subtitle = opsi_subtitle and not apakah_free
        opsi_terjemah = opsi_terjemah and opsi_subtitle
        if apakah_free and int(data_pengguna["sisa_kuota"]) <= 0:
            await kirim_respon_json(
                send,
                402,
                {"detail": "Kuota gratis Anda habis (maks 2 video/bulan). Silakan Upgrade ke Premium!"},
            )
            return

        info_video = ambil_info_video_youtube(tautan_input)
        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()

        if apakah_free:
            kursor.execute(
                "UPDATE users SET sisa_kuota = MAX(0, sisa_kuota - 1) WHERE user_id = ?",
                (data_pengguna["user_id"],),
            )

        kursor.execute(
            """
            INSERT INTO video_clips (user_id, youtube_url, video_title, thumbnail_url, status_process, segment_timestamp, has_watermark, has_subtitle, subtitle_lang)
            VALUES (?, ?, ?, ?, 'Processing', '00:00 - 00:40 (40 Detik)', ?, ?, ?)
            """,
            (
                data_pengguna["user_id"],
                info_video["youtube_url"],
                info_video["video_title"],
                info_video["thumbnail_url"],
                1 if apakah_free else 0,
                1 if (not apakah_free and opsi_subtitle) else 0,
                "id" if (not apakah_free and opsi_terjemah) else "orig",
            ),
        )
        koneksi.commit()
        id_klip_baru = kursor.lastrowid
        kursor.execute("SELECT * FROM video_clips WHERE clip_id = ?", (id_klip_baru,))
        baris_klip = kursor.fetchone()
        data_klip = susun_data_klip(koneksi, baris_klip)
        data_klip["aspect_ratio"] = rasio_output
        koneksi.close()

        pekerja = threading.Thread(
            target=proses_klip_latar_belakang,
            args=(
                id_klip_baru,
                kode_video,
                info_video["youtube_url"],
                info_video["video_title"],
                info_video["duration_seconds"],
                apakah_free,
                opsi_subtitle,
                opsi_terjemah,
            ),
            daemon=True,
        )
        pekerja.start()

        await kirim_respon_json(send, 202, data_klip)
        return

    if metode_http == "GET" and jalur_url == "/api/videos/my-clips":
        data_pengguna, galat_auth = cek_otorisasi_pengguna(kamus_header)
        if galat_auth:
            await kirim_respon_json(send, galat_auth[0], galat_auth[1])
            return
        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute(
            "SELECT * FROM video_clips WHERE user_id = ? ORDER BY clip_id DESC",
            (data_pengguna["user_id"],),
        )
        daftar_baris = kursor.fetchall()
        daftar_hasil = [susun_data_klip(koneksi, baris) for baris in daftar_baris]
        koneksi.close()
        await kirim_respon_json(send, 200, daftar_hasil)
        return

    if metode_http == "GET" and jalur_url.startswith("/api/videos/download/"):
        param_dl = urllib.parse.parse_qs(scope.get("query_string", b"").decode("utf-8", errors="ignore"))
        token_dl = (param_dl.get("token") or [""])[0].strip()
        header_dl = dict(kamus_header)
        if not header_dl.get("authorization") and token_dl:
            header_dl["authorization"] = f"Bearer {token_dl}"
        data_pengguna, galat_auth = cek_otorisasi_pengguna(header_dl)
        if galat_auth:
            await kirim_respon_json(send, galat_auth[0], galat_auth[1])
            return

        teks_id_klip = jalur_url.rsplit("/", 1)[-1]
        if not teks_id_klip.isdigit():
            await kirim_respon_json(send, 400, {"detail": "ID Klip tidak valid"})
            return
        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute("SELECT * FROM video_clips WHERE clip_id = ?", (int(teks_id_klip),))
        baris_klip = kursor.fetchone()
        koneksi.close()

        if not baris_klip:
            await kirim_respon_json(send, 404, {"detail": "File sudah tidak tersedia, silakan proses ulang"})
            return

        if int(baris_klip["user_id"]) != int(data_pengguna["user_id"]) and data_pengguna.get("role") != "admin":
            await kirim_respon_json(send, 403, {"detail": "Akses ditolak: Anda bukan pemilik klip ini"})
            return

        if not baris_klip["file_path"]:
            await kirim_respon_json(send, 404, {"detail": "File sudah tidak tersedia, silakan proses ulang"})
            return

        lokasi_lengkap = os.path.join(FOLDER_KLIP, baris_klip["file_path"])
        if not os.path.exists(lokasi_lengkap):
            await kirim_respon_json(send, 404, {"detail": "File sudah tidak tersedia, silakan proses ulang"})
            return

        ukuran_berkas = os.path.getsize(lokasi_lengkap)
        header_rentang = kamus_header.get("range")

        if header_rentang and header_rentang.startswith("bytes="):
            nilai_rentang = header_rentang.replace("bytes=", "").split(",")[0].strip()
            awal_str, akhir_str = nilai_rentang.split("-")
            byte_awal = int(awal_str) if awal_str else 0
            byte_akhir = int(akhir_str) if akhir_str else ukuran_berkas - 1
            byte_akhir = min(byte_akhir, ukuran_berkas - 1)
            panjang_potongan = (byte_akhir - byte_awal) + 1

            with open(lokasi_lengkap, "rb") as berkas_video:
                berkas_video.seek(byte_awal)
                potongan_byte = berkas_video.read(panjang_potongan)

            daftar_header = [
                (b"content-type", b"video/mp4"),
                (b"accept-ranges", b"bytes"),
                (b"content-range", f"bytes {byte_awal}-{byte_akhir}/{ukuran_berkas}".encode("utf-8")),
                (b"content-length", str(len(potongan_byte)).encode("utf-8")),
                (b"cache-control", b"no-store, no-cache, must-revalidate"),
                (b"access-control-allow-origin", b"*"),
            ]
            await send({"type": "http.response.start", "status": 206, "headers": daftar_header})
            await send({"type": "http.response.body", "body": potongan_byte})
            return

        with open(lokasi_lengkap, "rb") as berkas_video:
            seluruh_byte = berkas_video.read()

        daftar_header = [
            (b"content-type", b"video/mp4"),
            (b"accept-ranges", b"bytes"),
            (b"content-length", str(len(seluruh_byte)).encode("utf-8")),
            (b"cache-control", b"no-store, no-cache, must-revalidate"),
            (
                b"content-disposition",
                f'attachment; filename="SmartCut_Clip_{teks_id_klip}.mp4"'.encode("utf-8"),
            ),
            (b"access-control-allow-origin", b"*"),
        ]
        await send({"type": "http.response.start", "status": 200, "headers": daftar_header})
        await send({"type": "http.response.body", "body": seluruh_byte})
        return

    if metode_http == "GET" and jalur_url.startswith("/api/videos/"):
        data_pengguna, galat_auth = cek_otorisasi_pengguna(kamus_header)
        if galat_auth:
            await kirim_respon_json(send, galat_auth[0], galat_auth[1])
            return
        teks_id_klip = jalur_url.rsplit("/", 1)[-1]
        if not teks_id_klip.isdigit():
            await kirim_respon_json(send, 404, {"detail": "Tidak ditemukan"})
            return
        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute(
            "SELECT * FROM video_clips WHERE clip_id = ? AND user_id = ?",
            (int(teks_id_klip), data_pengguna["user_id"]),
        )
        baris_klip = kursor.fetchone()
        if not baris_klip:
            koneksi.close()
            await kirim_respon_json(send, 404, {"detail": "Klip tidak ditemukan"})
            return
        data_klip = susun_data_klip(koneksi, baris_klip)
        koneksi.close()
        await kirim_respon_json(send, 200, data_klip)
        return

    if metode_http == "GET" and jalur_url == "/api/payment/config":
        pengaturan = ambil_pengaturan_sistem()
        await kirim_respon_json(
            send,
            200,
            {
                "client_key": ambil_kunci_client_midtrans(),
                "premium_price_idr": pengaturan.get("premium_price_idr", 39000),
                "free_quota_limit": pengaturan.get("free_quota_limit", 2),
                "is_sandbox": True,
                "mode": "live_sandbox" if apakah_kunci_midtrans_asli() else "sandbox_simulator",
            },
        )
        return

    if metode_http == "GET" and jalur_url == "/api/transactions/qr-image":
        param_qs = urllib.parse.parse_qs(scope.get("query_string", b"").decode("utf-8"))
        url_qr = (param_qs.get("url") or [""])[0].strip()
        kode_order = (param_qs.get("order_id") or ["SmartCut"])[0].strip()
        if not url_qr.startswith(("https://api.sandbox.midtrans.com/", "https://api.midtrans.com/")):
            await kirim_respon_json(send, 400, {"detail": "URL gambar QR tidak valid"})
            return
        try:
            permintaan_gbr = urllib.request.Request(
                url_qr,
                headers={"User-Agent": "SmartCut-Backend/1.0", "Accept": "image/png,image/*,*/*"},
                method="GET",
            )
            with urllib.request.urlopen(permintaan_gbr, timeout=12) as respon_gbr:
                byte_gbr = respon_gbr.read()
                tipe_konten = respon_gbr.headers.get("Content-Type", "image/png").encode("utf-8")
            nama_aman = re.sub(r"[^a-zA-Z0-9_-]", "_", kode_order)
            header_unduh = [
                (b"content-type", tipe_konten),
                (b"content-length", str(len(byte_gbr)).encode("utf-8")),
                (b"content-disposition", f'attachment; filename="QRIS-{nama_aman}.png"'.encode("utf-8")),
                (b"access-control-allow-origin", b"*"),
            ]
            await send({"type": "http.response.start", "status": 200, "headers": header_unduh})
            await send({"type": "http.response.body", "body": byte_gbr})
            return
        except Exception as galat_gbr:
            await kirim_respon_json(send, 502, {"detail": f"Gagal mengunduh gambar QR: {galat_gbr}"})
            return

    if metode_http == "POST" and jalur_url == "/api/transactions/create-snap":
        data_pengguna, galat_auth = cek_otorisasi_pengguna(kamus_header)
        if galat_auth:
            await kirim_respon_json(send, galat_auth[0], galat_auth[1])
            return
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        metode_pilihan = muatan.get("payment_type", "QRIS")
        hasil_snap = buat_transaksi_midtrans_snap(data_pengguna, metode_pembayaran=metode_pilihan)
        await kirim_respon_json(send, 200, hasil_snap)
        return

    if metode_http == "POST" and jalur_url in ("/api/transactions/verify-payment", "/api/transactions/simulate-upgrade"):
        # NFR-03: status Premium hanya boleh berubah lewat webhook bertanda tangan SHA-512 atau
        # pengecekan server-to-server ke Midtrans (/api/transactions/check-status).
        await kirim_respon_json(
            send,
            403,
            {"detail": "Endpoint dinonaktifkan. Upgrade Premium hanya valid melalui pembayaran Midtrans yang terverifikasi."},
        )
        return

    if metode_http == "POST" and jalur_url == "/api/transactions/check-status":
        data_pengguna, galat_auth = cek_otorisasi_pengguna(kamus_header)
        if galat_auth:
            await kirim_respon_json(send, galat_auth[0], galat_auth[1])
            return
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        kode_pesanan = (muatan.get("order_id") or "").strip()
        if not kode_pesanan:
            await kirim_respon_json(send, 400, {"detail": "order_id wajib diisi"})
            return
        if not apakah_kunci_midtrans_asli():
            await kirim_respon_json(send, 400, {"detail": "Server Key Midtrans Sandbox belum terpasang"})
            return
        server_key = ambil_kunci_server_midtrans()
        kredensial_b64 = base64.b64encode(f"{server_key}:".encode("utf-8")).decode("utf-8")
        try:
            permintaan_status = urllib.request.Request(
                f"https://api.sandbox.midtrans.com/v2/{urllib.parse.quote(kode_pesanan)}/status",
                headers={
                    "Accept": "application/json",
                    "Authorization": f"Basic {kredensial_b64}",
                },
                method="GET",
            )
            with urllib.request.urlopen(permintaan_status, timeout=10) as respon_status:
                data_status = json.loads(respon_status.read().decode("utf-8"))
            tx_status = str(data_status.get("transaction_status", "pending")).lower()
            if tx_status in ("settlement", "capture"):
                hasil_verif, galat_verif = selesaikan_pembayaran_midtrans(
                    order_id=kode_pesanan,
                    transaction_status="settlement",
                    payment_type=data_status.get("payment_type", "QRIS (Midtrans Sandbox)"),
                    diverifikasi_midtrans=True,
                )
                if galat_verif:
                    await kirim_respon_json(send, galat_verif[0], galat_verif[1])
                    return
                await kirim_respon_json(send, 200, hasil_verif)
                return
            await kirim_respon_json(
                send,
                200,
                {
                    "order_id": kode_pesanan,
                    "payment_status": tx_status,
                    "status_message": data_status.get("status_message", f"Status di Midtrans: {tx_status}"),
                },
            )
            return
        except urllib.error.HTTPError as err_http:
            isi_err = err_http.read().decode("utf-8", errors="ignore")
            await kirim_respon_json(send, 502, {"detail": f"Gagal cek status Midtrans ({err_http.code}): {isi_err}"})
            return
        except Exception as galat_cek:
            await kirim_respon_json(send, 502, {"detail": f"Gagal menghubungi server Midtrans: {galat_cek}"})
            return

    if metode_http == "POST" and jalur_url == "/api/transactions/midtrans-webhook":
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        kode_pesanan = (muatan.get("order_id") or "").strip()
        if not kode_pesanan:
            await kirim_respon_json(send, 400, {"detail": "Payload webhook tidak memiliki order_id"})
            return
        hasil_webhook, galat_wh = selesaikan_pembayaran_midtrans(
            order_id=kode_pesanan,
            transaction_status=muatan.get("transaction_status", "settlement"),
            payment_type=muatan.get("payment_type", "QRIS (Midtrans Webhook)"),
            status_code=str(muatan.get("status_code", "200")),
            signature_key=muatan.get("signature_key"),
        )
        if galat_wh:
            await kirim_respon_json(send, galat_wh[0], galat_wh[1])
            return
        await kirim_respon_json(send, 200, hasil_webhook)
        return

    if metode_http == "GET" and jalur_url == "/api/admin/stats":
        _, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        statistik = ambil_statistik_admin()
        await kirim_respon_json(send, 200, statistik)
        return

    if metode_http == "GET" and jalur_url == "/api/admin/users":
        _, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        string_kueri = scope.get("query_string", b"").decode("utf-8", errors="ignore")
        param_kueri = urllib.parse.parse_qs(string_kueri)
        kata_kunci = (param_kueri.get("q", [""])[0] or "").strip()
        filter_role = (param_kueri.get("role", [""])[0] or "").strip()
        filter_status = (param_kueri.get("status", [""])[0] or "").strip()
        try:
            batas = int(param_kueri.get("limit", ["50"])[0])
        except ValueError:
            batas = 50
        try:
            posisi = int(param_kueri.get("offset", ["0"])[0])
        except ValueError:
            posisi = 0

        daftar_pengguna = ambil_daftar_pengguna_admin(
            kata_kunci=kata_kunci,
            filter_role=filter_role,
            filter_status=filter_status,
            batas=batas,
            posisi=posisi,
        )
        await kirim_respon_json(send, 200, daftar_pengguna)
        return

    if metode_http == "PATCH" and jalur_url.startswith("/api/admin/users/") and jalur_url.endswith("/status"):
        _, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        potongan_jalur = jalur_url.strip("/").split("/")
        if len(potongan_jalur) != 5 or not potongan_jalur[3].isdigit():
            await kirim_respon_json(send, 400, {"detail": "ID pengguna tidak valid"})
            return
        id_target = int(potongan_jalur[3])
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        hasil_perbarui, galat_perbarui = perbarui_status_pengguna(
            id_target=id_target,
            status_akun_baru=muatan.get("account_status"),
            status_aktif_baru=muatan.get("is_active"),
            peran_baru=muatan.get("role"),
        )
        if galat_perbarui:
            await kirim_respon_json(send, galat_perbarui[0], galat_perbarui[1])
            return
        await kirim_respon_json(
            send,
            200,
            {
                "message": "Status pengguna berhasil diperbarui",
                "user": hasil_perbarui,
            },
        )
        return

    if metode_http == "PATCH" and jalur_url.startswith("/api/admin/users/") and jalur_url.endswith("/quota"):
        _, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        potongan_jalur = jalur_url.strip("/").split("/")
        if len(potongan_jalur) != 5 or not potongan_jalur[3].isdigit():
            await kirim_respon_json(send, 400, {"detail": "ID pengguna tidak valid"})
            return
        id_target = int(potongan_jalur[3])
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        hasil_perbarui, galat_perbarui = perbarui_kuota_pengguna(
            id_target=id_target,
            tambah_kuota=muatan.get("tambah_kuota"),
            atur_kuota_langsung=muatan.get("atur_kuota_langsung"),
        )
        if galat_perbarui:
            await kirim_respon_json(send, galat_perbarui[0], galat_perbarui[1])
            return
        await kirim_respon_json(
            send,
            200,
            {
                "message": "Kuota pengguna berhasil diperbarui",
                "user": hasil_perbarui,
            },
        )
        return

    if metode_http == "DELETE" and jalur_url.startswith("/api/admin/users/"):
        admin_aktif, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        potongan_jalur = jalur_url.strip("/").split("/")
        if len(potongan_jalur) != 4 or not potongan_jalur[3].isdigit():
            await kirim_respon_json(send, 400, {"detail": "ID pengguna tidak valid"})
            return
        id_target = int(potongan_jalur[3])
        hasil_hapus, galat_hapus = hapus_data_pengguna(
            id_target=id_target,
            id_admin_eksekutor=admin_aktif["user_id"],
        )
        if galat_hapus:
            await kirim_respon_json(send, galat_hapus[0], galat_hapus[1])
            return
        await kirim_respon_json(send, 200, hasil_hapus)
        return

    if metode_http == "GET" and jalur_url == "/api/admin/transactions":
        _, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        string_kueri = scope.get("query_string", b"").decode("utf-8", errors="ignore")
        param_kueri = urllib.parse.parse_qs(string_kueri)
        filter_status = (param_kueri.get("status", [""])[0] or "").strip()
        try:
            batas = int(param_kueri.get("limit", ["50"])[0])
        except ValueError:
            batas = 50
        try:
            posisi = int(param_kueri.get("offset", ["0"])[0])
        except ValueError:
            posisi = 0
        daftar = ambil_daftar_transaksi_admin(batas=batas, posisi=posisi, filter_status=filter_status)
        await kirim_respon_json(send, 200, daftar)
        return

    if metode_http == "GET" and jalur_url == "/api/admin/clips":
        _, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        string_kueri = scope.get("query_string", b"").decode("utf-8", errors="ignore")
        param_kueri = urllib.parse.parse_qs(string_kueri)
        filter_status = (param_kueri.get("status", [""])[0] or "").strip()
        try:
            batas = int(param_kueri.get("limit", ["50"])[0])
        except ValueError:
            batas = 50
        try:
            posisi = int(param_kueri.get("offset", ["0"])[0])
        except ValueError:
            posisi = 0
        daftar = ambil_daftar_klip_admin(batas=batas, posisi=posisi, filter_status=filter_status)
        await kirim_respon_json(send, 200, daftar)
        return

    if metode_http == "GET" and jalur_url == "/api/admin/config/settings":
        _, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        hasil = ambil_pengaturan_sistem()
        await kirim_respon_json(send, 200, hasil)
        return

    if metode_http == "POST" and jalur_url == "/api/admin/config/settings":
        _, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        try:
            hasil = perbarui_pengaturan_sistem(
                free_quota=muatan.get("free_quota_limit"),
                premium_price=muatan.get("premium_price_idr"),
            )
        except ValueError as galat_val:
            await kirim_respon_json(send, 400, {"detail": str(galat_val)})
            return
        await kirim_respon_json(send, 200, {"message": "Pengaturan sistem berhasil diperbarui", "data": hasil})
        return

    if metode_http == "GET" and jalur_url == "/api/admin/config/free-quota":
        _, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        kuota = ambil_kuota_global_free()
        await kirim_respon_json(send, 200, {"free_quota_limit": kuota})
        return

    if metode_http == "POST" and jalur_url == "/api/admin/config/free-quota":
        _, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        kuota_baru = muatan.get("free_quota_limit")
        if kuota_baru is None:
            await kirim_respon_json(send, 400, {"detail": "Nilai free_quota_limit wajib diisi."})
            return
        hasil, galat = atur_kuota_global_pengguna_free(kuota_baru)
        if galat:
            await kirim_respon_json(send, galat[0], galat[1])
            return
        await kirim_respon_json(
            send,
            200,
            {
                "message": f"Batas kuota berhasil diatur menjadi {hasil['kuota_baru']} klip untuk semua pengguna Free.",
                "data": hasil,
            },
        )
        return

    if metode_http == "GET" and jalur_url == "/api/admin/storage/info":
        _, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        info_storage = ambil_info_penyimpanan_server()
        await kirim_respon_json(send, 200, info_storage)
        return

    if metode_http == "POST" and jalur_url == "/api/admin/storage/purge":
        _, galat_admin = cek_hak_akses_admin(kamus_header)
        if galat_admin:
            await kirim_respon_json(send, galat_admin[0], galat_admin[1])
            return
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        batas_hari = int(muatan.get("days_old", 30))
        bersihkan_temp = bool(muatan.get("clean_temp", True))
        hasil_purge = bersihkan_file_klip_lama(batas_hari=batas_hari, bersihkan_temp=bersihkan_temp)
        await kirim_respon_json(
            send,
            200,
            {
                "message": f"Pembersihan penyimpanan server berhasil ({hasil_purge['deleted_clips_count']} berkas klip dihapus, {hasil_purge['freed_formatted']} dibebaskan).",
                "data": hasil_purge,
            },
        )
        return

    await kirim_respon_json(send, 404, {"detail": f"Endpoint {jalur_url} tidak ditemukan."})
