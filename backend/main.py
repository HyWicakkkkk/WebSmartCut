import os
import re
import json
import time
import uuid
import glob
import secrets
import smtplib
import traceback
import hmac
from email.message import EmailMessage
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
from viral_engine import (
    DURASI_KLIP_WAJIB,
    DURASI_MAKS_DENGAN_GRACE,
    _parse_caption_json3,
    _parse_caption_vtt,
    pilih_segmen_viral,
    susun_cue_subtitle_klip,
    terjemahkan_teks_ke_indonesia,
)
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

POLA_EMAIL = re.compile(
    r"^[a-zA-Z0-9](?:[a-zA-Z0-9._%+-]{0,62}[a-zA-Z0-9])?@"
    r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$"
)
DURASI_BERLAKU_OTP_DETIK = 300  # 5 menit
BATAS_MAKS_PERCOBAAN_OTP = 5
JEDA_KIRIM_ULANG_OTP_DETIK = 60
DURASI_HIDUP_AKUN_FREE_DETIK = int(os.getenv("FREE_ACCOUNT_TTL_HOURS", "24")) * 3600
BATAS_AKUN_FREE_PER_24J = 2
BATAS_DURASI_SUMBER_FREE_DETIK = 600  # 10 menit untuk akun Free; Premium bebas
DOMAIN_EMAIL_DISPOSABLE = {
    "mailinator.com",
    "tempmail.com",
    "temp-mail.org",
    "10minutemail.com",
    "guerrillamail.com",
    "yopmail.com",
    "trashmail.com",
    "dispostable.com",
    "sharklasers.com",
    "getnada.com",
    "fakeinbox.com",
    "maildrop.cc",
}


def normalisasi_email_kanonik(email: str) -> str:
    teks = (email or "").strip().lower()
    if "@" not in teks:
        return teks
    lokal, domain = teks.rsplit("@", 1)
    if "+" in lokal:
        lokal = lokal.split("+", 1)[0]
    if domain in ("gmail.com", "googlemail.com"):
        lokal = lokal.replace(".", "")
        domain = "gmail.com"
    return f"{lokal}@{domain}"


def apakah_email_disposable(email: str) -> bool:
    teks = (email or "").strip().lower()
    if "@" not in teks:
        return False
    domain = teks.rsplit("@", 1)[1]
    return domain in DOMAIN_EMAIL_DISPOSABLE


def validasi_format_email_ketat(email: str) -> bool:
    teks = (email or "").strip()
    if not teks or len(teks) > 254 or ".." in teks or "@" not in teks:
        return False
    if not POLA_EMAIL.match(teks):
        return False
    domain = teks.rsplit("@", 1)[1]
    tld = domain.rsplit(".", 1)[-1]
    return len(tld) >= 2 and tld.isalpha()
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
    if "is_verified" not in daftar_kolom:
        kursor.execute("ALTER TABLE users ADD COLUMN is_verified INTEGER NOT NULL DEFAULT 0")
        # Pertahankan akun lama yang sudah ada sebelum fitur OTP agar database lama tetap kompatibel
        kursor.execute("UPDATE users SET is_verified = 1")
    if "otp_code" not in daftar_kolom:
        kursor.execute("ALTER TABLE users ADD COLUMN otp_code VARCHAR(255)")
    if "otp_expires_at" not in daftar_kolom:
        kursor.execute("ALTER TABLE users ADD COLUMN otp_expires_at INTEGER DEFAULT 0")
    if "otp_attempts" not in daftar_kolom:
        kursor.execute("ALTER TABLE users ADD COLUMN otp_attempts INTEGER NOT NULL DEFAULT 0")
    if "otp_sent_at" not in daftar_kolom:
        kursor.execute("ALTER TABLE users ADD COLUMN otp_sent_at INTEGER DEFAULT 0")
    if "canonical_email" not in daftar_kolom:
        kursor.execute("ALTER TABLE users ADD COLUMN canonical_email VARCHAR(150)")
    if "created_epoch" not in daftar_kolom:
        kursor.execute("ALTER TABLE users ADD COLUMN created_epoch INTEGER DEFAULT 0")
        kursor.execute("UPDATE users SET created_epoch = ? WHERE created_epoch IS NULL OR created_epoch = 0", (int(time.time()),))


def migrasi_kolom_klip_baru(kursor):
    kursor.execute("PRAGMA table_info(video_clips)")
    daftar_kolom = {baris["name"] for baris in kursor.fetchall()}
    if "is_flagged" not in daftar_kolom:
        kursor.execute("ALTER TABLE video_clips ADD COLUMN is_flagged INTEGER NOT NULL DEFAULT 0")
    if "flag_reason" not in daftar_kolom:
        kursor.execute("ALTER TABLE video_clips ADD COLUMN flag_reason VARCHAR(255)")


KATEGORI_BLOCKLIST_KONTEN = (
    (
        "Konten 18+",
        re.compile(
            r"(?:\b(?:porn|porno|pornografi|bokep|nsfw|hentai|onlyfans|xnxx|xvideos|jav|seks bebas)\b|18\+)",
            re.IGNORECASE,
        ),
    ),
    (
        "Indikasi Judi Online",
        re.compile(
            r"\b(?:judi\s*online|judol|slot\s*gacor|situs\s*slot|rtp\s*slot|maxwin|depo\s*slot|bandar\s*judi|bandar\s*togel|togel\s*online|scatter\s*hitam)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Indikasi SARA/Kebencian",
        re.compile(
            r"\b(?:ujaran\s*kebencian|hate\s*speech|terorisme|radikalisme|supremasi\s*ras|pembantaian\s*etnis|genosida)\b",
            re.IGNORECASE,
        ),
    ),
)


def evaluasi_auto_flag_konten(judul_video: str, teks_transkrip: str = "", age_limit: int = 0) -> tuple[int, str | None]:
    """
    Penyaringan awal otomatis (Auto-Flagging) tanpa auto-ban akun (hak Ban tetap 100% di tangan Admin UC-12).
    """
    alasan = []
    if int(age_limit or 0) >= 18:
        alasan.append("Konten 18+ (Age-Restricted)")

    gabungan_teks = f"{judul_video or ''} {teks_transkrip or ''}"
    for label_kategori, pola_regex in KATEGORI_BLOCKLIST_KONTEN:
        if pola_regex.search(gabungan_teks) and label_kategori not in alasan:
            if not (label_kategori == "Konten 18+" and any("Konten 18+" in a for a in alasan)):
                alasan.append(label_kategori)

    if alasan:
        return 1, ", ".join(alasan)[:250]
    return 0, None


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
        is_verified INTEGER NOT NULL DEFAULT 0,
        otp_code VARCHAR(255),
        otp_expires_at INTEGER DEFAULT 0,
        otp_attempts INTEGER NOT NULL DEFAULT 0,
        otp_sent_at INTEGER DEFAULT 0,
        canonical_email VARCHAR(150),
        created_epoch INTEGER DEFAULT 0,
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
        segment_timestamp VARCHAR(50) DEFAULT '00:00 - 01:00 (Dinamis 40-90 Detik)',
        has_watermark INTEGER DEFAULT 1,
        has_subtitle INTEGER DEFAULT 0,
        subtitle_lang VARCHAR(10) DEFAULT 'orig',
        is_flagged INTEGER NOT NULL DEFAULT 0,
        flag_reason VARCHAR(255),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id)
    )
    """)

    migrasi_kolom_klip_baru(kursor)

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
    kursor.execute("""
    CREATE TABLE IF NOT EXISTS registration_guards (
        guard_key VARCHAR(180) PRIMARY KEY,
        register_count INTEGER NOT NULL DEFAULT 0,
        window_start INTEGER NOT NULL DEFAULT 0,
        last_attempt_at INTEGER NOT NULL DEFAULT 0
    )
    """)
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


def bersihkan_data_pengguna_publik(baris_atau_dict) -> dict:
    if not baris_atau_dict:
        return {}
    data = dict(baris_atau_dict)
    for kolom_rahasia in ("password_hash", "otp_code", "otp_expires_at", "otp_attempts", "otp_sent_at"):
        data.pop(kolom_rahasia, None)
    data["is_verified"] = bool(int(data.get("is_verified", 0)))
    return data


def buat_kode_otp_6_digit() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_kode_otp(email: str, kode_otp: str) -> str:
    pesan = f"{email.strip().lower()}:{kode_otp.strip()}".encode("utf-8")
    return hmac.new(KUNCI_RAHASIA_JWT.encode("utf-8"), pesan, hashlib.sha256).hexdigest()


def verifikasi_hash_otp(email: str, kode_otp_input: str, hash_tersimpan: str) -> bool:
    if not hash_tersimpan or not kode_otp_input:
        return False
    hash_uji = hash_kode_otp(email, kode_otp_input)
    return hmac.compare_digest(hash_uji, hash_tersimpan)


def kirim_email_otp_smtp(email_tujuan: str, nama_penerima: str, kode_otp: str) -> bool:
    """
    Kirim OTP 6 digit melalui SMTP asli jika SMTP_HOST/SMTP_USER/SMTP_PASS tersedia di .env.
    Jika belum dikonfigurasi (atau koneksi SMTP gagal), cetak OTP di log terminal backend saja
    dan JANGAN PERNAH mengembalikannya di respons API.
    """
    muat_berkas_env()
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port_str = os.getenv("SMTP_PORT", "587").strip()
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASS", "").strip()
    smtp_from = os.getenv("SMTP_FROM", "").strip() or smtp_user

    try:
        smtp_port = int(smtp_port_str or "587")
    except ValueError:
        smtp_port = 587

    if smtp_host and smtp_user and smtp_pass:
        try:
            pesan_email = EmailMessage()
            pesan_email["Subject"] = f"[{kode_otp}] Kode Verifikasi Akun Web SmartCut"
            pesan_email["From"] = smtp_from
            pesan_email["To"] = email_tujuan
            pesan_email.set_content(
                f"Halo {nama_penerima},\n\n"
                f"Kode verifikasi OTP 6 digit untuk akun Web SmartCut Anda adalah:\n\n"
                f"    {kode_otp}\n\n"
                f"Kode ini berlaku selama 5 menit dan bersifat rahasia. "
                f"Abaikan pesan ini apabila Anda tidak merasa mendaftar di Web SmartCut.\n\n"
                f"Salam,\nTim Web SmartCut"
            )

            if smtp_port == 465:
                with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=12) as server:
                    server.login(smtp_user, smtp_pass)
                    server.send_message(pesan_email)
            else:
                with smtplib.SMTP(smtp_host, smtp_port, timeout=12) as server:
                    server.ehlo()
                    server.starttls()
                    server.ehlo()
                    server.login(smtp_user, smtp_pass)
                    server.send_message(pesan_email)

            print(f"[SmartCut SMTP] Kode OTP berhasil dikirim ke {email_tujuan} via {smtp_host}:{smtp_port}", flush=True)
            return True
        except Exception as galat_smtp:
            print(
                f"[SmartCut SMTP WARN] Gagal mengirim email SMTP ke {email_tujuan} ({galat_smtp}). "
                f"Menggunakan fallback log terminal.",
                flush=True,
            )

    print(
        "\n"
        "============================================================\n"
        "[SMARTCUT OTP TERMINAL LOG - FALLBACK MODE]\n"
        f"Penerima : {nama_penerima} <{email_tujuan}>\n"
        f"Kode OTP : {kode_otp} (Berlaku 5 menit / maks 5 percobaan)\n"
        "============================================================\n",
        flush=True,
    )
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
            INSERT INTO users (nama, email, password_hash, role, account_status, is_active, is_verified, sisa_kuota)
            VALUES (?, ?, ?, 'admin', 'Premium', 1, 1, 999)
            """,
            ("Administrator SmartCut", email_admin, sandi_admin_hash),
        )
    else:
        kursor.execute(
            "UPDATE users SET role = 'admin', account_status = 'Premium', is_active = 1, is_verified = 1 WHERE email = ?",
            (email_admin,),
        )
    koneksi.commit()
    koneksi.close()


seed_akun_admin_awal()


def _hapus_user_beserta_aset(kursor, user_id: int):
    kursor.execute("SELECT file_path FROM video_clips WHERE user_id = ?", (int(user_id),))
    for baris_klip in kursor.fetchall():
        jalur_rel = baris_klip["file_path"]
        if jalur_rel:
            _hapus_aman_windows(os.path.join(FOLDER_KLIP, jalur_rel))
    kursor.execute(
        "DELETE FROM process_logs WHERE clip_id IN (SELECT clip_id FROM video_clips WHERE user_id = ?)",
        (int(user_id),),
    )
    kursor.execute("DELETE FROM video_clips WHERE user_id = ?", (int(user_id),))
    kursor.execute("DELETE FROM transactions WHERE user_id = ?", (int(user_id),))
    kursor.execute("DELETE FROM users WHERE user_id = ?", (int(user_id),))


def apakah_akun_free_kedaluwarsa(data_pengguna: dict, sekarang: int = None) -> bool:
    if not data_pengguna:
        return False
    if data_pengguna.get("role") == "admin" or data_pengguna.get("account_status") != "Free":
        return False
    waktu_kini = int(sekarang or time.time())
    epoch_buat = int(data_pengguna.get("created_epoch") or 0)
    if epoch_buat > 0:
        return (waktu_kini - epoch_buat) >= DURASI_HIDUP_AKUN_FREE_DETIK
    return False


def bersihkan_akun_free_kedaluwarsa(sekarang: int = None) -> dict:
    """
    Revisi Dosen: Menghapus otomatis akun Free yang berusia >= 24 jam (beserta klip MP4 miliknya)
    serta akun belum terverifikasi OTP yang menggantung > 1 jam agar tidak membebani server.
    """
    waktu_kini = int(sekarang or time.time())
    batas_free = waktu_kini - DURASI_HIDUP_AKUN_FREE_DETIK
    batas_unverified = waktu_kini - 3600

    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    kursor.execute(
        """
        SELECT user_id, email
        FROM users
        WHERE role != 'admin'
          AND (
            (account_status = 'Free' AND created_epoch > 0 AND created_epoch <= ?)
            OR (is_verified = 0 AND created_epoch > 0 AND created_epoch <= ?)
          )
        """,
        (batas_free, batas_unverified),
    )
    daftar_kedaluwarsa = kursor.fetchall()
    jumlah_dihapus = 0
    for baris in daftar_kedaluwarsa:
        _hapus_user_beserta_aset(kursor, baris["user_id"])
        jumlah_dihapus += 1

    # Bersihkan guard registrasi yang jendelanya sudah lewat > 24 jam
    kursor.execute("DELETE FROM registration_guards WHERE window_start <= ?", (batas_free,))
    koneksi.commit()
    koneksi.close()
    return {"deleted_free_accounts": jumlah_dihapus, "checked_at": waktu_kini}


def _mulai_scheduler_pembersihan_akun_free():
    def _loop_pembersih():
        while True:
            time.sleep(900)  # Cek tiap 15 menit
            try:
                bersihkan_akun_free_kedaluwarsa()
            except Exception:
                pass

    t = threading.Thread(target=_loop_pembersih, daemon=True)
    t.start()


bersihkan_akun_free_kedaluwarsa()
_mulai_scheduler_pembersihan_akun_free()


def ambil_identitas_klien_registrasi(scope: dict, kamus_header: dict) -> tuple[str, str]:
    ip_klien = (
        kamus_header.get("cf-connecting-ip")
        or (kamus_header.get("x-forwarded-for") or "").split(",")[0].strip()
        or kamus_header.get("x-real-ip")
        or ""
    )
    if not ip_klien and scope.get("client"):
        ip_klien = str(scope["client"][0] or "").strip()
    device_id = (kamus_header.get("x-device-id") or "").strip()[:80]
    return ip_klien, device_id


def cek_dan_catat_anti_ternak_akun(
    email_input: str,
    client_ip: str = "",
    device_id: str = "",
    catat_sukses: bool = False,
) -> tuple[bool, int, str]:
    if apakah_email_disposable(email_input):
        return False, 400, "Domain email sementara/disposable tidak diizinkan."

    email_kanonik = normalisasi_email_kanonik(email_input)
    sekarang = int(time.time())
    jendela_24j = DURASI_HIDUP_AKUN_FREE_DETIK

    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()

    kursor.execute(
        "SELECT user_id FROM users WHERE canonical_email = ? AND email != ?",
        (email_kanonik, email_input),
    )
    if kursor.fetchone():
        koneksi.close()
        return False, 400, "Alias dari alamat email ini sudah terdaftar. Gunakan akun yang sudah ada."

    kunci_cek = []
    if client_ip and client_ip not in ("127.0.0.1", "::1", "testclient"):
        kunci_cek.append((f"ip:{client_ip}", BATAS_AKUN_FREE_PER_24J, "Batas pembuatan akun gratis dari jaringan Anda tercapai (maks 2 akun per 24 jam)."))
    if device_id:
        kunci_cek.append((f"fp:{device_id}", BATAS_AKUN_FREE_PER_24J, "Batas pembuatan akun gratis pada perangkat ini tercapai (maks 2 akun per 24 jam) untuk mencegah ternak akun."))
    if email_kanonik:
        kunci_cek.append((f"canon:{email_kanonik}", 1, "Alamat email ini baru saja digunakan untuk akun gratis dalam 24 jam terakhir. Silakan tunggu atau upgrade Premium."))

    for key_g, batas_g, pesan_g in kunci_cek:
        kursor.execute("SELECT register_count, window_start FROM registration_guards WHERE guard_key = ?", (key_g,))
        row_g = kursor.fetchone()
        if row_g and (sekarang - int(row_g["window_start"] or 0)) < jendela_24j:
            if int(row_g["register_count"] or 0) >= batas_g:
                koneksi.close()
                return False, 429, pesan_g

    if catat_sukses:
        for key_g, _, _ in kunci_cek:
            kursor.execute("SELECT register_count, window_start FROM registration_guards WHERE guard_key = ?", (key_g,))
            row_g = kursor.fetchone()
            if not row_g or (sekarang - int(row_g["window_start"] or 0)) >= jendela_24j:
                kursor.execute(
                    """
                    INSERT INTO registration_guards (guard_key, register_count, window_start, last_attempt_at)
                    VALUES (?, 1, ?, ?)
                    ON CONFLICT(guard_key) DO UPDATE SET register_count = 1, window_start = ?, last_attempt_at = ?
                    """,
                    (key_g, sekarang, sekarang, sekarang, sekarang),
                )
            else:
                kursor.execute(
                    "UPDATE registration_guards SET register_count = register_count + 1, last_attempt_at = ? WHERE guard_key = ?",
                    (sekarang, key_g),
                )
        koneksi.commit()

    koneksi.close()
    return True, 200, ""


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
    return pilih_segmen_viral(
        kode_video=kode_video,
        durasi_total=durasi_total,
        judul_video=judul_video,
        terjemahkan_id=terjemahkan_id,
        path_ffmpeg=PATH_FFMPEG,
        format_waktu_fn=format_waktu,
    )


def _format_waktu_srt(detik: float) -> str:
    d_aman = max(0.0, float(detik))
    jam = int(d_aman // 3600)
    menit = int((d_aman % 3600) // 60)
    dtk = int(d_aman % 60)
    ms = int(round((d_aman - int(d_aman)) * 1000))
    if ms >= 1000:
        ms = 999
    return f"{jam:02d}:{menit:02d}:{dtk:02d},{ms:03d}"


def _format_waktu_ass(detik: float) -> str:
    d_aman = max(0.0, float(detik))
    jam = int(d_aman // 3600)
    menit = int((d_aman % 3600) // 60)
    dtk = int(d_aman % 60)
    cs = int(round((d_aman - int(d_aman)) * 100))
    if cs >= 100:
        cs = 99
    return f"{jam}:{menit:02d}:{dtk:02d}.{cs:02d}"


def _escape_jalur_subtitle_ffmpeg(jalur: str) -> str:
    """Escape backslash dan titik dua drive Windows (mis. D:\\ atau C:\\) untuk filter subtitles/ass FFmpeg."""
    return jalur.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def _escape_teks_ass(teks: str) -> str:
    bersih = (
        (teks or "")
        .replace("[ID] ", "")
        .replace("[SUB] ", "")
        .replace("\\", "")
        .replace("{", "(")
        .replace("}", ")")
        .replace("\r", " ")
        .replace("\n", " ")
    )
    return re.sub(r"\s+", " ", bersih).strip()


def _buat_cue_cadangan_dari_teks(
    teks_cadangan: str,
    durasi_potong: int,
    terjemahkan_id: bool,
) -> list[dict]:
    teks_awal = _escape_teks_ass(teks_cadangan)
    if not teks_awal:
        teks_awal = "Cuplikan pembahasan utama video SmartCut"
    if terjemahkan_id:
        teks_awal = _escape_teks_ass(terjemahkan_teks_ke_indonesia(teks_awal)) or teks_awal

    daftar_kata = teks_awal.split()
    ukuran_potong = 8
    kelompok = [
        " ".join(daftar_kata[i : i + ukuran_potong])
        for i in range(0, len(daftar_kata), ukuran_potong)
        if daftar_kata[i : i + ukuran_potong]
    ]
    if not kelompok:
        kelompok = [teks_awal]

    durasi_per_cue = min(5.0, max(2.2, durasi_potong / float(len(kelompok))))
    cues = []
    for idx, kalimat_pendek in enumerate(kelompok):
        t_s = round(idx * durasi_per_cue, 2)
        if t_s >= durasi_potong - 0.4:
            break
        t_e = round(min(float(durasi_potong), t_s + durasi_per_cue - 0.06), 2)
        cues.append({"start": t_s, "end": max(t_s + 0.5, t_e), "text": kalimat_pendek})
    return cues


def _ekstrak_cue_cadangan_ytdlp(
    tautan_youtube: str,
    folder_kerja: str,
    job_id: str,
    mulai_klip: float,
    durasi_potong: int,
    terjemahkan_id: bool,
) -> list[dict]:
    """Cadangan pengambilan subtitle via downloader penuh yt-dlp bila timedtext tahap 1 kosong."""
    awalan = os.path.join(folder_kerja, f"subdl_{job_id}")
    pola_hapus = f"{awalan}*"
    try:
        opsi_sub = {
            "skip_download": True,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "sublangs": ["id", "id-ID", "en", "en-US", "en.*"],
            "subtitlesformat": "json3/vtt/best",
            "outtmpl": awalan,
            "quiet": True,
            "no_warnings": True,
            "socket_timeout": 12,
        }
        with yt_dlp.YoutubeDL(opsi_sub) as ydl:
            ydl.download([tautan_youtube])

        berkas_ditemukan = sorted(glob.glob(pola_hapus))
        # Prioritaskan berkas .id. bila diminta terjemahan Bahasa Indonesia
        if terjemahkan_id:
            berkas_ditemukan.sort(key=lambda p: (0 if ".id" in os.path.basename(p).lower() else 1, p))

        for jalur_sub in berkas_ditemukan:
            with open(jalur_sub, "r", encoding="utf-8", errors="ignore") as f_sub:
                isi = f_sub.read()
            nama_bawah = os.path.basename(jalur_sub).lower()
            kode_bhs = "id" if (".id." in nama_bawah or ".id-" in nama_bawah) else "orig"
            cues_raw = _parse_caption_json3(isi) if jalur_sub.endswith(".json3") else _parse_caption_vtt(isi)
            if cues_raw:
                cues_klip = susun_cue_subtitle_klip(
                    daftar_cue_mentah=cues_raw,
                    mulai_klip=mulai_klip,
                    durasi_klip=durasi_potong,
                    terjemahkan_id=terjemahkan_id,
                    kode_bahasa_sumber=kode_bhs,
                )
                if cues_klip:
                    return cues_klip
    except Exception:
        pass
    finally:
        for b_tmp in glob.glob(pola_hapus):
            try:
                os.remove(b_tmp)
            except Exception:
                pass
    return []


def _buat_berkas_subtitle_klip(
    folder_kerja: str,
    job_id: str,
    subtitle_cues: list[dict],
    teks_cadangan: str,
    terjemahkan_id: bool,
    durasi_potong: int,
    gaya_subtitle: str = "bold",
) -> tuple[str, list[str]]:
    """
    Menghasilkan berkas .srt dan .ass non-kosong di folder_kerja untuk hardsub FFmpeg 1080x1920.
    Mengembalikan (nama_berkas_ass_relatif, daftar_berkas_sementara).
    """
    os.makedirs(folder_kerja, exist_ok=True)
    daftar_cue = [c for c in (subtitle_cues or []) if _escape_teks_ass(c.get("text", ""))]
    if not daftar_cue:
        daftar_cue = _buat_cue_cadangan_dari_teks(teks_cadangan, durasi_potong, terjemahkan_id)

    nama_srt = f"sub_{job_id}.srt"
    nama_ass = f"sub_{job_id}.ass"
    jalur_srt = os.path.join(folder_kerja, nama_srt)
    jalur_ass = os.path.join(folder_kerja, nama_ass)

    # Tulis berkas .srt standar
    blok_srt = []
    for nomor, cue in enumerate(daftar_cue, start=1):
        teks_bersih = _escape_teks_ass(cue["text"])
        blok_srt.append(
            f"{nomor}\n{_format_waktu_srt(cue['start'])} --> {_format_waktu_srt(cue['end'])}\n{teks_bersih}\n"
        )
    with open(jalur_srt, "w", encoding="utf-8-sig") as f_srt:
        f_srt.write("\n".join(blok_srt))

    # Konfigurasi gaya ASS (BGR hex &H00BBGGRR) di area aman atas bottom gradient (MarginV=190)
    gaya = (gaya_subtitle or "bold").lower()
    if gaya == "clean":
        warna_utama = "&H00FFFFFF"
        warna_kedua = "&H00FFFFFF"
        ukuran_huruf = 52
        tebal_outline = 3
    elif gaya == "karaoke":
        warna_utama = "&H0098FF38"
        warna_kedua = "&H00FFFFFF"
        ukuran_huruf = 56
        tebal_outline = 4
    else:
        warna_utama = "&H0000FFFF"
        warna_kedua = "&H00FFFFFF"
        ukuran_huruf = 56
        tebal_outline = 4

    kepala_ass = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {LEBAR_PORTRAIT}\n"
        f"PlayResY: {TINGGI_PORTRAIT}\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,Arial,{ukuran_huruf},{warna_utama},{warna_kedua},&H00000000,&H80000000,"
        f"-1,0,0,0,100,100,0,0,1,{tebal_outline},2,2,75,75,190,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )

    baris_dialog = []
    for cue in daftar_cue:
        teks_bersih = _escape_teks_ass(cue["text"])
        if not teks_bersih:
            continue
        mulai_s = float(cue["start"])
        akhir_s = max(mulai_s + 0.35, float(cue["end"]))
        if gaya == "karaoke":
            kata_k = teks_bersih.split()
            dur_cs = max(20, int(round((akhir_s - mulai_s) * 100)))
            per_kata = max(8, dur_cs // max(1, len(kata_k)))
            teks_ass = " ".join(f"{{\\kf{per_kata}}}{k}" for k in kata_k)
        else:
            teks_ass = teks_bersih
        baris_dialog.append(
            f"Dialogue: 0,{_format_waktu_ass(mulai_s)},{_format_waktu_ass(akhir_s)},Default,,0,0,0,,{teks_ass}"
        )

    with open(jalur_ass, "w", encoding="utf-8-sig") as f_ass:
        f_ass.write(kepala_ass + "\n".join(baris_dialog) + "\n")

    if not os.path.exists(jalur_ass) or os.path.getsize(jalur_ass) < 80 or not baris_dialog:
        raise RuntimeError("Berkas subtitle .ass gagal dibuat atau kosong.")

    return nama_ass, [jalur_srt, jalur_ass]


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
    tambah_subtitle: bool = False,
    terjemahkan_id: bool = False,
    teks_subtitle: str = "",
    durasi_potong: int = DURASI_KLIP_WAJIB,
    nama_berkas_ass: str = "",
) -> list[str]:
    # 1. Pasang subtle dark gradient 15% bawah terlebih dahulu
    daftar_overlay = _susun_filter_bottom_gradient_portrait()

    # 2. Pasang watermark anti-crop khusus akun Free (User Premium tetap bersih tanpa watermark)
    if pakai_watermark:
        opsi_font = "fontfile='C\\:/Windows/Fonts/arialbd.ttf':" if os.path.exists(r"C:\Windows\Fonts\arialbd.ttf") else ""
        fase = "mod(floor(t/6),3)"
        ekspresi_x = f"if(eq({fase},0),w*0.15,if(eq({fase},1),w*0.50,w*0.18))"
        ekspresi_y = f"if(eq({fase},0),h*0.28,if(eq({fase},1),h*0.48,h*0.64))"
        daftar_overlay.append(
            f"drawtext={opsi_font}text='SmartCut (Free)':fontcolor=white@0.32:fontsize=48:"
            f"shadowcolor=black@0.4:shadowx=2:shadowy=2:x='{ekspresi_x}':y='{ekspresi_y}'"
        )

    # 3. Burn-in hardsub (.ass) di tahap paling akhir (menggunakan nama relatif di cwd FOLDER_SEMENTARA)
    if tambah_subtitle and nama_berkas_ass:
        nama_aman = _escape_jalur_subtitle_ffmpeg(nama_berkas_ass)
        daftar_overlay.append(f"ass='{nama_aman}'")

    return daftar_overlay


FORMAT_YTDLP_ANTI_GAGAL = (
    "bestvideo[height<=1080][vcodec^=avc1][ext=mp4]+bestaudio[ext=m4a]/"
    "bestvideo[height<=720][vcodec^=avc1]+bestaudio/"
    "best[height<=1080][vcodec^=avc1][ext=mp4]/"
    "18/best[ext=mp4]/best"
)


def _file_valid(jalur: str, min_bytes: int = 1024) -> bool:
    try:
        return bool(jalur and os.path.exists(jalur) and os.path.getsize(jalur) > min_bytes)
    except OSError:
        return False


def _hapus_aman_windows(jalur: str):
    if not jalur:
        return
    for jeda in (0.0, 0.15):
        if jeda > 0:
            time.sleep(jeda)
        try:
            if os.path.exists(jalur):
                os.remove(jalur)
            return
        except (PermissionError, OSError, Exception):
            continue


def _ekstrak_segmen_landscape_90s(
    tautan_youtube: str,
    lokasi_mentah: str,
    waktu_mulai_presisi: float,
    durasi_potong: float,
    job_id: str,
    durasi_sumber_perkiraan: int = 0,
) -> tuple[bool, str]:
    waktu_mulai_str = f"{waktu_mulai_presisi:.2f}"
    perlu_tpad = 0 < durasi_sumber_perkiraan < (durasi_potong + 2)
    bagian_tpad = f",tpad=stop_mode=clone:stop_duration={durasi_potong:.2f}" if perlu_tpad else ""
    filter_v_mentah = f"scale='trunc(min(1280,iw)/2)*2':-2:flags=bilinear,setsar=1{bagian_tpad},format=yuv420p"
    filter_a_mentah = f"apad=whole_dur={durasi_potong:.2f},afade=t=out:st={max(0.5, durasi_potong - 0.35):.2f}:d=0.35"
    catatan_galat = []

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

    # STRATEGI 1: yt-dlp download_ranges dengan format berjenjang + retry otomatis 2x (total 3 percobaan)
    for percobaan in range(3):
        pola_unduh_basis = os.path.join(FOLDER_SEMENTARA, f"dl_{job_id}_r{percobaan}")
        try:
            opsi_rentang = {
                "format": FORMAT_YTDLP_ANTI_GAGAL,
                "outtmpl": f"{pola_unduh_basis}.%(ext)s",
                "quiet": True,
                "no_warnings": True,
                "socket_timeout": 20,
                "retries": 3,
                "fragment_retries": 3,
                "ffmpeg_location": PATH_FFMPEG,
                "download_ranges": yt_dlp.utils.download_range_func(
                    None, [(waktu_mulai_presisi, waktu_mulai_presisi + float(durasi_potong) + 2.0)]
                ),
            }
            with yt_dlp.YoutubeDL(opsi_rentang) as pengekstrak:
                pengekstrak.download([tautan_youtube])

            kandidat_unduh = [
                p for p in glob.glob(f"{pola_unduh_basis}.*")
                if not p.endswith(".part") and _file_valid(p, min_bytes=0)
            ]
            if kandidat_unduh:
                berkas_unduh = max(kandidat_unduh, key=os.path.getsize)
                perintah_norm = [
                    PATH_FFMPEG,
                    "-y",
                    "-i",
                    berkas_unduh,
                    "-t",
                    f"{durasi_potong:.2f}",
                    "-map",
                    "0:v:0",
                    "-map",
                    "0:a:0?",
                    "-r",
                    "25",
                    "-vf",
                    filter_v_mentah,
                    "-af",
                    filter_a_mentah,
                    "-c:v",
                    "libx264",
                    "-preset",
                    "superfast",
                    "-profile:v",
                    "main",
                    "-level",
                    "4.0",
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
                hasil_norm = subprocess.run(perintah_norm, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240)
                if hasil_norm.returncode == 0 and _file_valid(lokasi_mentah, min_bytes=4096):
                    return True, f"OK (download_ranges try={percobaan + 1})"
                err_norm = (hasil_norm.stderr or b"").decode("utf-8", errors="ignore")[-200:]
                catatan_galat.append(f"norm_r{percobaan} rc={hasil_norm.returncode}: {err_norm}")
            else:
                catatan_galat.append(f"download_ranges_r{percobaan}: file kosong")
        except Exception as e1:
            teks_e1 = str(e1)
            catatan_galat.append(f"dl_r{percobaan}: {teks_e1[:140]}")
            if any(kata in teks_e1.lower() for kata in ("private video", "video unavailable", "this video has been removed")):
                break
        finally:
            for p_sisa in glob.glob(f"{pola_unduh_basis}*"):
                _hapus_aman_windows(p_sisa)
        if percobaan < 2:
            time.sleep(1.5 * (percobaan + 1))

    # STRATEGI 2: Direct stream seek FFmpeg dengan fallback format berjenjang + retry 2x
    for fmt_kandidat in (FORMAT_YTDLP_ANTI_GAGAL, "18/best[ext=mp4]/best"):
        for percobaan_s in range(2):
            try:
                opsi_stream = {
                    "format": fmt_kandidat,
                    "quiet": True,
                    "no_warnings": True,
                    "socket_timeout": 20,
                    "retries": 2,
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
                            f"{durasi_potong:.2f}",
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
                        hasil = subprocess.run(perintah, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240)
                        if hasil.returncode == 0 and _file_valid(lokasi_mentah, min_bytes=4096):
                            return True, "OK (direct dual stream)"
                        catatan_galat.append(
                            f"dual_s{percobaan_s} rc={hasil.returncode}: {(hasil.stderr or b'').decode('utf-8', errors='ignore')[-150:]}"
                        )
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
                            f"{durasi_potong:.2f}",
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
                        hasil = subprocess.run(perintah, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240)
                        if hasil.returncode == 0 and _file_valid(lokasi_mentah, min_bytes=4096):
                            return True, "OK (direct single stream)"
                        catatan_galat.append(
                            f"single_s{percobaan_s} rc={hasil.returncode}: {(hasil.stderr or b'').decode('utf-8', errors='ignore')[-150:]}"
                        )
            except Exception as e2:
                catatan_galat.append(f"stream_s{percobaan_s}: {str(e2)[:140]}")
            if percobaan_s == 0:
                time.sleep(1.5)

    # STRATEGI 3 (Darurat Unduh Penuh Progresif lalu Trim Lokal): jika range/seek HTTP ditolak CDN
    pola_penuh = os.path.join(FOLDER_SEMENTARA, f"full_{job_id}")
    try:
        opsi_penuh = {
            "format": "best[height<=720][ext=mp4]/18/best[ext=mp4]/best",
            "outtmpl": f"{pola_penuh}.%(ext)s",
            "quiet": True,
            "no_warnings": True,
            "socket_timeout": 25,
            "retries": 2,
            "ffmpeg_location": PATH_FFMPEG,
        }
        with yt_dlp.YoutubeDL(opsi_penuh) as pengekstrak:
            pengekstrak.download([tautan_youtube])
        kandidat_penuh = [
            p for p in glob.glob(f"{pola_penuh}.*")
            if not p.endswith(".part") and _file_valid(p, min_bytes=0)
        ]
        if kandidat_penuh:
            berkas_penuh = max(kandidat_penuh, key=os.path.getsize)
            perintah_potong_lokal = [
                PATH_FFMPEG,
                "-y",
                "-ss",
                waktu_mulai_str,
                "-i",
                berkas_penuh,
                "-t",
                f"{durasi_potong:.2f}",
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
            hasil_lokal = subprocess.run(perintah_potong_lokal, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240)
            if hasil_lokal.returncode == 0 and _file_valid(lokasi_mentah, min_bytes=4096):
                return True, "OK (full progressive download + local trim)"
    except Exception as e3:
        catatan_galat.append(f"full_dl: {str(e3)[:140]}")
    finally:
        for p_sisa in glob.glob(f"{pola_penuh}*"):
            _hapus_aman_windows(p_sisa)

    ringkasan_err = " | ".join(catatan_galat)[-450:] or "Tidak ada format stream YouTube yang dapat diakses."
    return False, ringkasan_err


def _render_darurat_minimal_ffmpeg(
    berkas_input: str,
    lokasi_keluaran: str,
    durasi_potong: float,
) -> tuple[bool, str]:
    """
    Lapis 2 (Darurat): Perintah FFmpeg paling minimal & aman tanpa filter kompleks
    (trim + center-crop 9:16 + scale 1080:1920 + audio AAC + micro fade-out)
    agar user tetap menerima klip MP4 valid dalam kondisi apa pun.
    """
    vf_minimal = (
        "crop='trunc(min(iw,ih*9/16)/2)*2':'trunc(min(ih,iw*16/9)/2)*2',"
        f"scale={LEBAR_PORTRAIT}:{TINGGI_PORTRAIT}:flags=fast_bilinear,setsar=1,format=yuv420p"
    )
    af_minimal = f"afade=t=out:st={max(0.5, durasi_potong - 0.35):.2f}:d=0.35"
    perintah_darurat = [
        PATH_FFMPEG,
        "-y",
        "-i",
        os.path.abspath(berkas_input),
        "-t",
        f"{durasi_potong:.2f}",
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-vf",
        vf_minimal,
        "-af",
        af_minimal,
        "-c:v",
        "libx264",
        "-preset",
        "superfast",
        "-profile:v",
        "main",
        "-level",
        "4.0",
        "-crf",
        "24",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        os.path.abspath(lokasi_keluaran),
    ]
    hasil = subprocess.run(perintah_darurat, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
    if hasil.returncode == 0 and _file_valid(lokasi_keluaran, min_bytes=4096):
        return True, "Sukses Render Darurat Minimal 9:16 (1080x1920)"
    err_msg = (hasil.stderr or b"").decode("utf-8", errors="ignore")[-240:]
    return False, f"Render darurat gagal (rc={hasil.returncode}): {err_msg}"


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
    subtitle_cues: list | None = None,
    gaya_subtitle: str = "bold",
    job_id: str = "",
    durasi_sumber_perkiraan: int = 0,
) -> tuple[bool, str]:
    durasi_potong = max(15.0, min(float(DURASI_MAKS_DENGAN_GRACE) + 0.5, float(durasi_potong or DURASI_KLIP_WAJIB)))
    durasi_bulat = int(round(durasi_potong))
    waktu_mulai_presisi = max(0.0, float(detik_mulai))
    kode_job = job_id or f"{kode_video}_{uuid.uuid4().hex[:10]}"
    folder_kerja = os.path.abspath(FOLDER_SEMENTARA)
    os.makedirs(folder_kerja, exist_ok=True)

    berkas_landscape = os.path.join(folder_kerja, f"landscape_{kode_job}.mp4")
    nama_vf_center = f"vf_center_{kode_job}.txt"
    jalur_vf_center = os.path.join(folder_kerja, nama_vf_center)
    berkas_sementara_lain = [berkas_landscape, jalur_vf_center]

    try:
        ekstrak_ok, detail_ekstrak = _ekstrak_segmen_landscape_90s(
            tautan_youtube=tautan_youtube,
            lokasi_mentah=berkas_landscape,
            waktu_mulai_presisi=waktu_mulai_presisi,
            durasi_potong=durasi_potong,
            job_id=kode_job,
            durasi_sumber_perkiraan=durasi_sumber_perkiraan,
        )
        if not ekstrak_ok or not _file_valid(berkas_landscape, min_bytes=0):
            pesan_gagal = f"Video YouTube tidak dapat diunduh: {detail_ekstrak}"
            print(f"[SmartCut ERROR] {pesan_gagal}", flush=True)
            return False, pesan_gagal

        # Isolasi Tahap Opsional: Auto Subtitle / Terjemahan tidak boleh menggagalkan seluruh job
        nama_berkas_ass = ""
        tambah_subtitle_efektif = bool(tambah_subtitle)
        if tambah_subtitle_efektif:
            try:
                cues_aktif = list(subtitle_cues or [])
                if not cues_aktif:
                    cues_aktif = _ekstrak_cue_cadangan_ytdlp(
                        tautan_youtube=tautan_youtube,
                        folder_kerja=folder_kerja,
                        job_id=kode_job,
                        mulai_klip=waktu_mulai_presisi,
                        durasi_potong=durasi_potong,
                        terjemahkan_id=terjemahkan_id,
                    )
                nama_berkas_ass, berkas_sub_dibuat = _buat_berkas_subtitle_klip(
                    folder_kerja=folder_kerja,
                    job_id=kode_job,
                    subtitle_cues=cues_aktif,
                    teks_cadangan=teks_subtitle,
                    terjemahkan_id=terjemahkan_id,
                    durasi_potong=durasi_bulat,
                    gaya_subtitle=gaya_subtitle,
                )
                berkas_sementara_lain.extend(berkas_sub_dibuat)
            except Exception as galat_sub:
                print(
                    f"[SmartCut WARN] Pembuatan Auto Subtitle/Terjemahan gagal ({galat_sub}); "
                    f"melanjutkan render video tanpa subtitle.",
                    flush=True,
                )
                tambah_subtitle_efektif = False
                nama_berkas_ass = ""

        daftar_overlay = _susun_filter_overlay_portrait(
            pakai_watermark=pakai_watermark,
            tambah_subtitle=tambah_subtitle_efektif,
            terjemahkan_id=terjemahkan_id,
            teks_subtitle=teks_subtitle,
            durasi_potong=durasi_bulat,
            nama_berkas_ass=nama_berkas_ass,
        )
        filter_overlay_str = ",".join(daftar_overlay)

        # LAPIS 1A (Utama): Active Speaker Tracking (OpenCV/MediaPipe) + Gradient + Watermark + Subtitle
        catatan_ai = ""
        try:
            tracker_siap, _ = cek_ketersediaan_tracker()
            if tracker_siap:
                berhasil_ai, pesan_ai = reframe_portrait_active_speaker(
                    jalur_input_mp4=berkas_landscape,
                    jalur_output_mp4=os.path.abspath(lokasi_keluaran),
                    path_ffmpeg=PATH_FFMPEG,
                    durasi_detik=durasi_potong,
                    filter_overlay_tambahan=filter_overlay_str,
                    folder_model=FOLDER_MODEL_AI,
                    dir_kerja=folder_kerja,
                    job_id=kode_job,
                )
                if berhasil_ai and _file_valid(lokasi_keluaran, min_bytes=10000):
                    return True, pesan_ai
                catatan_ai = pesan_ai
                print(f"[SmartCut WARN] Active Speaker fallback ke Center Crop: {pesan_ai}", flush=True)
        except Exception as galat_ai:
            catatan_ai = f"Tracker exception: {str(galat_ai)[:120]}"
            print(f"[SmartCut WARN] Active Speaker crash/timeout, fallback ke Center Crop: {galat_ai}", flush=True)

        # LAPIS 1B (Fallback Center-Crop Penuh): Center-Crop 9:16 genap + Gradient + Watermark + Subtitle
        try:
            daftar_filter_center = (
                [
                    "crop='trunc(min(iw,ih*9/16)/2)*2':'trunc(min(ih,iw*16/9)/2)*2'",
                    f"scale={LEBAR_PORTRAIT}:{TINGGI_PORTRAIT}:flags=fast_bilinear",
                    "setsar=1",
                ]
                + daftar_overlay
                + ["format=yuv420p"]
            )

            with open(jalur_vf_center, "w", encoding="utf-8") as f_vfc:
                f_vfc.write(",".join(daftar_filter_center))

            perintah_center = [
                PATH_FFMPEG,
                "-y",
                "-i",
                os.path.abspath(berkas_landscape),
                "-t",
                f"{durasi_potong:.2f}",
                "-map",
                "0:v:0",
                "-map",
                "0:a:0?",
                "-filter_script:v",
                nama_vf_center,
                "-c:v",
                "libx264",
                "-preset",
                "superfast",
                "-profile:v",
                "main",
                "-level",
                "4.0",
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
                "-movflags",
                "+faststart",
                os.path.abspath(lokasi_keluaran),
            ]
            hasil_center = subprocess.run(
                perintah_center,
                cwd=folder_kerja,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=360,
            )
            if hasil_center.returncode == 0 and _file_valid(lokasi_keluaran, min_bytes=10000):
                return True, "Sukses memotong segmen Portrait 9:16 (1080x1920 · Center-Crop Fallback)"
        except Exception as galat_lapis1b:
            print(f"[SmartCut WARN] Lapis 1B Center-Crop gagal ({galat_lapis1b}), beralih ke Lapis 2 Darurat.", flush=True)

        # LAPIS 2 (Darurat Minimal Anti-Gagal): Trim + Center-Crop 9:16 + Scale 1080x1920 + Audio AAC murni
        print("[SmartCut WARN] Menjalankan FFmpeg Lapis 2 (Render Darurat Minimal)...", flush=True)
        ok_darurat, pesan_darurat = _render_darurat_minimal_ffmpeg(
            berkas_input=berkas_landscape,
            lokasi_keluaran=lokasi_keluaran,
            durasi_potong=durasi_potong,
        )
        if ok_darurat:
            return True, pesan_darurat
        return False, f"{pesan_darurat} | AI: {catatan_ai[:100]}"
    except Exception as galat:
        # Coba Lapis 2 Darurat sekali lagi jika berkas_landscape sudah sempat terunduh
        if _file_valid(berkas_landscape, min_bytes=4096):
            try:
                ok_d, msg_d = _render_darurat_minimal_ffmpeg(berkas_landscape, lokasi_keluaran, durasi_potong)
                if ok_d:
                    return True, msg_d
            except Exception:
                pass
        jejak = traceback.format_exc()[-260:]
        pesan_exc = f"Exception render Portrait 9:16: {str(galat)[:160]} | {jejak}"
        print(f"[SmartCut EXCEPTION] {pesan_exc}", flush=True)
        return False, pesan_exc
    finally:
        for b_hapus in berkas_sementara_lain:
            _hapus_aman_windows(b_hapus)
        for sisa_glob in glob.glob(os.path.join(folder_kerja, f"*{kode_job}*")):
            _hapus_aman_windows(sisa_glob)


def proses_klip_latar_belakang(
    id_klip: int,
    kode_video: str,
    tautan_youtube: str,
    judul_video: str,
    durasi_detik: int,
    apakah_akun_free: bool,
    tambah_subtitle: bool,
    terjemahkan_id: bool,
    gaya_subtitle: str = "bold",
):
    # FR-09, UC-07, UC-08: subtitle hanya untuk Premium; terjemahan wajib bergantung pada subtitle.
    tambah_subtitle = bool(tambah_subtitle) and not apakah_akun_free
    terjemahkan_id = bool(terjemahkan_id) and tambah_subtitle
    kode_job = f"{id_klip}_{uuid.uuid4().hex[:10]}"
    koneksi = buka_koneksi_db()
    kursor = koneksi.cursor()
    try:
        waktu_mulai_1 = time.time()
        try:
            data_segmen = hitung_segmen_ramai(
                kode_video=kode_video,
                durasi_total=durasi_detik,
                judul_video=judul_video,
                terjemahkan_id=terjemahkan_id,
            )
        except Exception as galat_segmen:
            # Isolasi tahap analisis: jika heatmap/transkrip/SponsorBlock error, gunakan segmen aman 20% durasi
            print(f"[SmartCut WARN] Analisis segmen gagal ({galat_segmen}), pakai fallback 20% durasi.", flush=True)
            dur_aman = max(60, int(durasi_detik or 180))
            dur_klip_aman = min(60, max(35, dur_aman))
            mulai_aman = max(0, min(max(0, dur_aman - dur_klip_aman), int(dur_aman * 0.20)))
            selesai_aman = mulai_aman + dur_klip_aman
            data_segmen = {
                "start_sec": mulai_aman,
                "exact_start_sec": float(mulai_aman),
                "end_sec": selesai_aman,
                "clip_duration": dur_klip_aman,
                "exact_clip_duration": float(dur_klip_aman),
                "source_duration": dur_aman,
                "timestamp_str": f"{format_waktu(mulai_aman)} - {format_waktu(selesai_aman)} ({dur_klip_aman} Detik)",
                "transcript": f"Cuplikan utama pada video \"{judul_video}\".",
                "subtitle_cues": [],
                "viral_score": 0.65,
                "signal_source": "Safe 20% Duration Fallback",
            }
        time.sleep(0.2)
        durasi_ms_1 = int((time.time() - waktu_mulai_1) * 1000)
        sinyal_label = data_segmen.get("signal_source", "Heatmap + Viral Transcript")
        skor_label = data_segmen.get("viral_score", 0.85)
        jml_cue = len(data_segmen.get("subtitle_cues") or [])
        info_sub_log = f" | SubCue:{jml_cue}" if tambah_subtitle else ""

        # Evaluasi Auto-Flagging (age_limit yt-dlp + keyword blocklist judul & transkrip) tanpa auto-ban
        status_flag, alasan_flag = evaluasi_auto_flag_konten(
            judul_video=judul_video,
            teks_transkrip=data_segmen.get("transcript", ""),
            age_limit=int(data_segmen.get("age_limit") or 0),
        )
        if status_flag:
            kursor.execute(
                "UPDATE video_clips SET is_flagged = 1, flag_reason = ? WHERE clip_id = ?",
                (alasan_flag, id_klip),
            )

        kursor.execute(
            "INSERT INTO process_logs (clip_id, process_type, status, execution_time_ms) VALUES (?, ?, ?, ?)",
            (
                id_klip,
                f"1. Deteksi Segmen Viral Dinamis [{sinyal_label} | Skor {skor_label}{info_sub_log}] ({data_segmen['timestamp_str']})",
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
            durasi_potong=data_segmen.get("exact_clip_duration", data_segmen.get("clip_duration", DURASI_KLIP_WAJIB)),
            pakai_watermark=apakah_akun_free,
            tambah_subtitle=tambah_subtitle,
            terjemahkan_id=terjemahkan_id,
            teks_subtitle=data_segmen.get("transcript", ""),
            subtitle_cues=data_segmen.get("subtitle_cues") or [],
            gaya_subtitle=gaya_subtitle,
            job_id=kode_job,
            durasi_sumber_perkiraan=int(data_segmen.get("source_duration") or durasi_detik or 0),
        )
        durasi_ms_2 = int((time.time() - waktu_mulai_2) * 1000)

        if berhasil:
            kursor.execute(
                "INSERT INTO process_logs (clip_id, process_type, status, execution_time_ms) VALUES (?, ?, ?, ?)",
                (id_klip, "2. Ekstraksi Segmen Landscape 90s & Sinkronisasi Audio (yt-dlp)", "Success", durasi_ms_2 // 2),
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
                    has_watermark = ?, has_subtitle = ?, subtitle_lang = ?,
                    is_flagged = MAX(COALESCE(is_flagged, 0), ?),
                    flag_reason = COALESCE(?, flag_reason)
                WHERE clip_id = ?
                """,
                (
                    nama_berkas,
                    data_segmen["transcript"],
                    data_segmen["timestamp_str"],
                    1 if apakah_akun_free else 0,
                    1 if tambah_subtitle else 0,
                    "id" if terjemahkan_id else "orig",
                    status_flag,
                    alasan_flag,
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
        detail_tb = f"{str(galat_latar)[:220]} | {traceback.format_exc()[-260:]}"
        print(f"[SmartCut WORKER EXCEPTION] clip_id={id_klip}: {detail_tb}", flush=True)
        try:
            kursor.execute("UPDATE video_clips SET status_process = 'Failed' WHERE clip_id = ?", (id_klip,))
            kursor.execute(
                "INSERT INTO process_logs (clip_id, process_type, status, error_message, execution_time_ms) VALUES (?, ?, ?, ?, ?)",
                (id_klip, "Ekstraksi & Render FFMPEG", "Failed", detail_tb, 0),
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
    cocok_dur = re.search(r"\((\d+)\s*Detik\)", str(objek_klip.get("segment_timestamp") or ""))
    objek_klip["duration_seconds"] = int(cocok_dur.group(1)) if cocok_dur else DURASI_KLIP_WAJIB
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
    if apakah_akun_free_kedaluwarsa(data_pengguna):
        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        _hapus_user_beserta_aset(kursor, data_pengguna["user_id"])
        koneksi.commit()
        koneksi.close()
        return None, (
            403,
            {"detail": "Akun Free Anda telah kedaluwarsa (batas 24 jam) dan otomatis dihapus sistem."},
        )
    if int(data_pengguna.get("is_active", 1)) == 0 or data_pengguna.get("account_status") == "Banned":
        return None, (403, {"detail": "Akun Anda telah dinonaktifkan oleh administrator"})
    if int(data_pengguna.get("is_verified", 1)) == 0:
        return None, (
            403,
            {
                "detail": "Email akun Anda belum diverifikasi. Silakan selesaikan verifikasi OTP 6 digit terlebih dahulu.",
                "requires_verification": True,
                "email": data_pengguna.get("email", ""),
            },
        )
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
    koneksi.close()

    pengaturan_saat_ini = ambil_pengaturan_sistem()
    harga_premium_aktif = int(pengaturan_saat_ini.get("premium_price_idr", 39000))
    estimasi_pendapatan_idr = max(nominal_transaksi, premium_berbayar * harga_premium_aktif)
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
    if filter_status == "Flagged":
        klausa.append("COALESCE(vc.is_flagged, 0) = 1")
    elif filter_status:
        klausa.append("vc.status_process = ?")
        param.append(filter_status)
    where_str = f"WHERE {' AND '.join(klausa)}" if klausa else ""
    kueri = f"""
        SELECT vc.clip_id, vc.user_id, vc.youtube_url, vc.video_title, vc.thumbnail_url,
               vc.file_path, vc.status_process, vc.segment_timestamp, vc.has_watermark,
               vc.has_subtitle, vc.subtitle_lang,
               COALESCE(vc.is_flagged, 0) AS is_flagged, vc.flag_reason, vc.created_at,
               u.nama AS nama_pengguna, u.email AS email_pengguna,
               COALESCE(u.is_active, 1) AS is_active_pengguna, COALESCE(u.role, 'user') AS role_pengguna,
               (SELECT execution_time_ms FROM process_logs pl WHERE pl.clip_id = vc.clip_id ORDER BY pl.log_id DESC LIMIT 1) AS execution_time_ms
        FROM video_clips vc
        LEFT JOIN users u ON u.user_id = vc.user_id
        {where_str}
        ORDER BY COALESCE(vc.is_flagged, 0) DESC, vc.clip_id DESC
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
        if not validasi_format_email_ketat(email_input):
            await kirim_respon_json(send, 400, {"detail": "Format alamat email tidak valid."})
            return
        if len(sandi_input) < 8:
            await kirim_respon_json(send, 400, {"detail": "Password minimal 8 karakter."})
            return

        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute("SELECT user_id, is_verified FROM users WHERE email = ?", (email_input,))
        baris_lama = kursor.fetchone()
        if baris_lama:
            belum_verif = int(baris_lama["is_verified"] or 0) == 0
            koneksi.close()
            if belum_verif:
                await kirim_respon_json(
                    send,
                    400,
                    {
                        "detail": "Email sudah terdaftar namun belum diverifikasi. Silakan masukkan atau kirim ulang kode OTP.",
                        "requires_verification": True,
                        "email": email_input,
                    },
                )
            else:
                await kirim_respon_json(send, 400, {"detail": "Email sudah digunakan"})
            return

        sekarang = int(time.time())
        ip_klien, device_id = ambil_identitas_klien_registrasi(scope, kamus_header)
        boleh_daftar, kode_tolak, pesan_tolak = cek_dan_catat_anti_ternak_akun(
            email_input=email_input,
            client_ip=ip_klien,
            device_id=device_id,
            catat_sukses=False,
        )
        if not boleh_daftar:
            koneksi.close()
            await kirim_respon_json(send, kode_tolak, {"detail": pesan_tolak})
            return

        kode_otp_baru = buat_kode_otp_6_digit()
        hash_otp_baru = hash_kode_otp(email_input, kode_otp_baru)
        waktu_kedaluwarsa = sekarang + DURASI_BERLAKU_OTP_DETIK
        email_kanonik = normalisasi_email_kanonik(email_input)

        sandi_terenkripsi = enkripsi_sandi(sandi_input)
        kuota_awal_free = ambil_kuota_global_free()
        kursor.execute(
            """
            INSERT INTO users (
                nama, email, password_hash, role, account_status, is_active,
                is_verified, otp_code, otp_expires_at, otp_attempts, otp_sent_at,
                canonical_email, created_epoch, sisa_kuota
            )
            VALUES (?, ?, ?, 'user', 'Free', 1, 0, ?, ?, 0, ?, ?, ?, ?)
            """,
            (
                nama_input,
                email_input,
                sandi_terenkripsi,
                hash_otp_baru,
                waktu_kedaluwarsa,
                sekarang,
                email_kanonik,
                sekarang,
                kuota_awal_free,
            ),
        )
        koneksi.commit()
        id_baru = kursor.lastrowid
        kursor.execute("SELECT * FROM users WHERE user_id = ?", (id_baru,))
        data_publik = bersihkan_data_pengguna_publik(kursor.fetchone())
        koneksi.close()

        cek_dan_catat_anti_ternak_akun(
            email_input=email_input,
            client_ip=ip_klien,
            device_id=device_id,
            catat_sukses=True,
        )

        kirim_email_otp_smtp(email_input, nama_input, kode_otp_baru)

        await kirim_respon_json(
            send,
            201,
            {
                "message": "Pendaftaran berhasil! Kode verifikasi OTP 6 digit telah dikirim ke email Anda (berlaku 5 menit).",
                "requires_verification": True,
                "email": email_input,
                "expires_in_seconds": DURASI_BERLAKU_OTP_DETIK,
                "cooldown_seconds": JEDA_KIRIM_ULANG_OTP_DETIK,
                "user": data_publik,
            },
        )
        return

    if metode_http == "POST" and jalur_url == "/api/auth/verify-otp":
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        email_input = (muatan.get("email") or "").lower().strip()
        kode_otp_input = str(muatan.get("otp") or muatan.get("otp_code") or "").strip()

        if not validasi_format_email_ketat(email_input):
            await kirim_respon_json(send, 400, {"detail": "Format alamat email tidak valid."})
            return
        if not re.match(r"^\d{6}$", kode_otp_input):
            await kirim_respon_json(send, 400, {"detail": "Kode OTP wajib berupa 6 digit angka."})
            return

        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute("SELECT * FROM users WHERE email = ?", (email_input,))
        baris_pengguna = kursor.fetchone()
        if not baris_pengguna:
            koneksi.close()
            await kirim_respon_json(send, 404, {"detail": "Akun dengan email tersebut tidak ditemukan."})
            return

        data_pengguna = dict(baris_pengguna)
        if int(data_pengguna.get("is_active", 1)) == 0 or data_pengguna.get("account_status") == "Banned":
            koneksi.close()
            await kirim_respon_json(send, 403, {"detail": "Akun Anda telah dinonaktifkan oleh administrator"})
            return

        if int(data_pengguna.get("is_verified", 0)) == 1:
            koneksi.close()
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
                    "message": "Akun sudah terverifikasi sebelumnya.",
                    "access_token": token_akses,
                    "token_type": "bearer",
                    "expires_in_hours": DURASI_SESI_JAM,
                    "user": bersihkan_data_pengguna_publik(data_pengguna),
                },
            )
            return

        percobaan_saat_ini = int(data_pengguna.get("otp_attempts") or 0)
        hash_tersimpan = data_pengguna.get("otp_code") or ""
        batas_waktu = int(data_pengguna.get("otp_expires_at") or 0)
        sekarang = int(time.time())

        if not hash_tersimpan or percobaan_saat_ini >= BATAS_MAKS_PERCOBAAN_OTP:
            koneksi.close()
            await kirim_respon_json(
                send,
                400,
                {"detail": "Kode OTP sudah hangus karena melebihi batas 5 kali percobaan. Silakan kirim ulang OTP baru."},
            )
            return

        if sekarang > batas_waktu:
            kursor.execute(
                "UPDATE users SET otp_code = NULL, otp_expires_at = 0, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
                (data_pengguna["user_id"],),
            )
            koneksi.commit()
            koneksi.close()
            await kirim_respon_json(
                send,
                400,
                {"detail": "Kode OTP telah kedaluwarsa (lebih dari 5 menit). Silakan kirim ulang OTP baru."},
            )
            return

        if not verifikasi_hash_otp(email_input, kode_otp_input, hash_tersimpan):
            percobaan_baru = percobaan_saat_ini + 1
            if percobaan_baru >= BATAS_MAKS_PERCOBAAN_OTP:
                kursor.execute(
                    """
                    UPDATE users
                    SET otp_attempts = ?, otp_code = NULL, otp_expires_at = 0, updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = ?
                    """,
                    (percobaan_baru, data_pengguna["user_id"]),
                )
                koneksi.commit()
                koneksi.close()
                await kirim_respon_json(
                    send,
                    400,
                    {"detail": "Kode OTP salah 5 kali dan telah hangus. Silakan klik Kirim Ulang OTP."},
                )
                return

            kursor.execute(
                "UPDATE users SET otp_attempts = ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
                (percobaan_baru, data_pengguna["user_id"]),
            )
            koneksi.commit()
            koneksi.close()
            sisa_coba = BATAS_MAKS_PERCOBAAN_OTP - percobaan_baru
            await kirim_respon_json(
                send,
                400,
                {"detail": f"Kode OTP tidak sesuai. Sisa kesempatan mencoba: {sisa_coba} kali."},
            )
            return

        kursor.execute(
            """
            UPDATE users
            SET is_verified = 1, otp_code = NULL, otp_expires_at = 0, otp_attempts = 0, updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
            """,
            (data_pengguna["user_id"],),
        )
        koneksi.commit()
        kursor.execute("SELECT * FROM users WHERE user_id = ?", (data_pengguna["user_id"],))
        data_terverifikasi = bersihkan_data_pengguna_publik(kursor.fetchone())
        koneksi.close()

        token_akses = buat_token_sesi(
            data_terverifikasi["user_id"],
            data_terverifikasi["email"],
            data_terverifikasi["account_status"],
            data_terverifikasi.get("role", "user"),
        )
        await kirim_respon_json(
            send,
            200,
            {
                "message": "Verifikasi OTP berhasil! Akun Anda kini aktif.",
                "access_token": token_akses,
                "token_type": "bearer",
                "expires_in_hours": DURASI_SESI_JAM,
                "user": data_terverifikasi,
            },
        )
        return

    if metode_http == "POST" and jalur_url == "/api/auth/resend-otp":
        mentah = await baca_isi_request(receive)
        muatan = json.loads(mentah.decode("utf-8") or "{}")
        email_input = (muatan.get("email") or "").lower().strip()

        if not validasi_format_email_ketat(email_input):
            await kirim_respon_json(send, 400, {"detail": "Format alamat email tidak valid."})
            return

        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()
        kursor.execute("SELECT * FROM users WHERE email = ?", (email_input,))
        baris_pengguna = kursor.fetchone()
        if not baris_pengguna:
            koneksi.close()
            await kirim_respon_json(send, 404, {"detail": "Akun dengan email tersebut tidak ditemukan."})
            return

        data_pengguna = dict(baris_pengguna)
        if int(data_pengguna.get("is_verified", 0)) == 1:
            koneksi.close()
            await kirim_respon_json(send, 400, {"detail": "Email sudah terverifikasi. Silakan langsung masuk."})
            return

        sekarang = int(time.time())
        terakhir_kirim = int(data_pengguna.get("otp_sent_at") or 0)
        selisih_detik = sekarang - terakhir_kirim
        if selisih_detik < JEDA_KIRIM_ULANG_OTP_DETIK:
            sisa_tunggu = JEDA_KIRIM_ULANG_OTP_DETIK - selisih_detik
            koneksi.close()
            await kirim_respon_json(
                send,
                429,
                {
                    "detail": f"Mohon tunggu {sisa_tunggu} detik sebelum meminta kode OTP baru.",
                    "retry_after_seconds": sisa_tunggu,
                },
            )
            return

        kode_otp_baru = buat_kode_otp_6_digit()
        hash_otp_baru = hash_kode_otp(email_input, kode_otp_baru)
        waktu_kedaluwarsa = sekarang + DURASI_BERLAKU_OTP_DETIK

        kursor.execute(
            """
            UPDATE users
            SET otp_code = ?, otp_expires_at = ?, otp_attempts = 0, otp_sent_at = ?, updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
            """,
            (hash_otp_baru, waktu_kedaluwarsa, sekarang, data_pengguna["user_id"]),
        )
        koneksi.commit()
        koneksi.close()

        kirim_email_otp_smtp(email_input, data_pengguna.get("nama") or "Pengguna", kode_otp_baru)

        await kirim_respon_json(
            send,
            200,
            {
                "message": "Kode OTP 6 digit baru telah dikirim ke email Anda (berlaku 5 menit).",
                "email": email_input,
                "expires_in_seconds": DURASI_BERLAKU_OTP_DETIK,
                "cooldown_seconds": JEDA_KIRIM_ULANG_OTP_DETIK,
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
        if apakah_akun_free_kedaluwarsa(data_pengguna):
            koneksi_exp = buka_koneksi_db()
            kursor_exp = koneksi_exp.cursor()
            _hapus_user_beserta_aset(kursor_exp, data_pengguna["user_id"])
            koneksi_exp.commit()
            koneksi_exp.close()
            await kirim_respon_json(
                send,
                403,
                {"detail": "Akun Free Anda telah kedaluwarsa (batas 24 jam) dan otomatis dihapus sistem."},
            )
            return
        if int(data_pengguna.get("is_active", 1)) == 0 or data_pengguna["account_status"] == "Banned":
            await kirim_respon_json(send, 403, {"detail": "Akun Anda telah dinonaktifkan oleh administrator"})
            return

        if int(data_pengguna.get("is_verified", 1)) == 0:
            await kirim_respon_json(
                send,
                403,
                {
                    "detail": "Akun Anda belum diverifikasi. Silakan masukkan kode OTP 6 digit yang dikirim ke email Anda.",
                    "requires_verification": True,
                    "email": data_pengguna["email"],
                },
            )
            return

        data_publik = bersihkan_data_pengguna_publik(data_pengguna)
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
                "user": data_publik,
            },
        )
        return

    if metode_http == "GET" and jalur_url == "/api/auth/me":
        data_pengguna, galat_auth = cek_otorisasi_pengguna(kamus_header)
        if galat_auth:
            await kirim_respon_json(send, galat_auth[0], galat_auth[1])
            return
        await kirim_respon_json(send, 200, bersihkan_data_pengguna_publik(data_pengguna))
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
        gaya_sub_input = str(muatan.get("subtitle_style") or "bold").strip().lower()
        if gaya_sub_input not in ("clean", "bold", "karaoke"):
            gaya_sub_input = "bold"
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
        durasi_sumber_detik = int(info_video.get("duration_seconds") or 0)
        if apakah_free and durasi_sumber_detik > BATAS_DURASI_SUMBER_FREE_DETIK:
            menit_sumber = max(1, round(durasi_sumber_detik / 60))
            await kirim_respon_json(
                send,
                403,
                {
                    "detail": (
                        f"Akun Free dibatasi untuk video sumber maksimal 10 menit "
                        f"(video ini sekitar {menit_sumber} menit). Silakan Upgrade ke Premium untuk durasi bebas."
                    )
                },
            )
            return

        koneksi = buka_koneksi_db()
        kursor = koneksi.cursor()

        if apakah_free:
            kursor.execute(
                "UPDATE users SET sisa_kuota = MAX(0, sisa_kuota - 1) WHERE user_id = ?",
                (data_pengguna["user_id"],),
            )

        flag_awal, alasan_flag_awal = evaluasi_auto_flag_konten(info_video["video_title"])
        kursor.execute(
            """
            INSERT INTO video_clips (
                user_id, youtube_url, video_title, thumbnail_url, status_process,
                segment_timestamp, has_watermark, has_subtitle, subtitle_lang, is_flagged, flag_reason
            )
            VALUES (?, ?, ?, ?, 'Processing', '00:00 - 01:00 (Dinamis 40-90 Detik)', ?, ?, ?, ?, ?)
            """,
            (
                data_pengguna["user_id"],
                info_video["youtube_url"],
                info_video["video_title"],
                info_video["thumbnail_url"],
                1 if apakah_free else 0,
                1 if (not apakah_free and opsi_subtitle) else 0,
                "id" if (not apakah_free and opsi_terjemah) else "orig",
                flag_awal,
                alasan_flag_awal,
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
                gaya_sub_input,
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
        days_old_raw = muatan.get("days_old", 30)
        if isinstance(days_old_raw, bool) or (isinstance(days_old_raw, float) and not days_old_raw.is_integer()):
            await kirim_respon_json(send, 400, {"detail": "Parameter days_old harus berupa angka bulat non-negatif."})
            return
        try:
            batas_hari = int(days_old_raw)
        except (TypeError, ValueError):
            await kirim_respon_json(send, 400, {"detail": "Parameter days_old harus berupa angka bulat non-negatif."})
            return
        if batas_hari < 0:
            await kirim_respon_json(send, 400, {"detail": "Parameter days_old tidak boleh bernilai negatif."})
            return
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
