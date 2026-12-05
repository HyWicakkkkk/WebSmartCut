import os
import math
import subprocess
from collections import deque

LEBAR_PORTRAIT = 1080
TINGGI_PORTRAIT = 1920
RASIO_PORTRAIT = LEBAR_PORTRAIT / float(TINGGI_PORTRAIT)  # 9:16 = 0.5625

# Indeks landmark bibir pada MediaPipe Face Mesh (468 titik)
BIBIR_ATAS_TENGAH = 13
BIBIR_BAWAH_TENGAH = 14
BIBIR_ATAS_KIRI = 82
BIBIR_BAWAH_KIRI = 87
BIBIR_ATAS_KANAN = 312
BIBIR_BAWAH_KANAN = 317
SUDUT_MULUT_KIRI = 78
SUDUT_MULUT_KANAN = 308
HIDUNG_TENGAH = 1

URL_MODEL_FACE_LANDMARKER = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/1/face_landmarker.task"
)


def cek_ketersediaan_tracker() -> tuple[bool, str]:
    try:
        import cv2  # noqa: F401
        import numpy as np  # noqa: F401
    except ImportError as galat:
        return False, f"OpenCV/NumPy belum terpasang ({galat})"

    try:
        import mediapipe as mp  # noqa: F401
        return True, "OpenCV + MediaPipe Face Mesh siap"
    except ImportError:
        return True, "OpenCV siap (fallback Haar Cascade tanpa MediaPipe)"


def _jarak_2d(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def hitung_mouth_aspect_ratio(landmarks_norm) -> float:
    """Hitung Mouth Aspect Ratio (MAR) dari landmark wajah ter-normalisasi."""
    try:
        p_atas_t = (landmarks_norm[BIBIR_ATAS_TENGAH].x, landmarks_norm[BIBIR_ATAS_TENGAH].y)
        p_bawah_t = (landmarks_norm[BIBIR_BAWAH_TENGAH].x, landmarks_norm[BIBIR_BAWAH_TENGAH].y)
        p_atas_ki = (landmarks_norm[BIBIR_ATAS_KIRI].x, landmarks_norm[BIBIR_ATAS_KIRI].y)
        p_bawah_ki = (landmarks_norm[BIBIR_BAWAH_KIRI].x, landmarks_norm[BIBIR_BAWAH_KIRI].y)
        p_atas_ka = (landmarks_norm[BIBIR_ATAS_KANAN].x, landmarks_norm[BIBIR_ATAS_KANAN].y)
        p_bawah_ka = (landmarks_norm[BIBIR_BAWAH_KANAN].x, landmarks_norm[BIBIR_BAWAH_KANAN].y)
        p_kiri = (landmarks_norm[SUDUT_MULUT_KIRI].x, landmarks_norm[SUDUT_MULUT_KIRI].y)
        p_kanan = (landmarks_norm[SUDUT_MULUT_KANAN].x, landmarks_norm[SUDUT_MULUT_KANAN].y)

        vertikal = (
            _jarak_2d(p_atas_t, p_bawah_t)
            + _jarak_2d(p_atas_ki, p_bawah_ki)
            + _jarak_2d(p_atas_ka, p_bawah_ka)
        ) / 3.0
        horizontal = max(_jarak_2d(p_kiri, p_kanan), 1e-4)
        return float(vertikal / horizontal)
    except Exception:
        return 0.0


def _ekstrak_info_wajah_dari_landmark(landmarks_norm) -> dict:
    xs = [pt.x for pt in landmarks_norm]
    ys = [pt.y for pt in landmarks_norm]
    min_x, max_x = max(0.0, min(xs)), min(1.0, max(xs))
    min_y, max_y = max(0.0, min(ys)), min(1.0, max(ys))
    lebar = max(0.01, max_x - min_x)
    tinggi = max(0.01, max_y - min_y)
    # Gunakan titik hidung/tengah wajah agar framing horizontal lebih presisi
    cx = float(landmarks_norm[HIDUNG_TENGAH].x) if len(landmarks_norm) > HIDUNG_TENGAH else (min_x + max_x) * 0.5
    cy = (min_y + max_y) * 0.5
    mar = hitung_mouth_aspect_ratio(landmarks_norm)
    return {
        "cx": min(1.0, max(0.0, cx)),
        "cy": min(1.0, max(0.0, cy)),
        "area": lebar * tinggi,
        "mar": mar,
    }


class _DetektorWajahMediaPipe:
    """Pembungkus deteksi wajah & aktivitas mulut berbasis MediaPipe + fallback OpenCV."""

    def __init__(self, folder_model: str):
        import cv2

        self._cv2 = cv2
        self.mode = "opencv_haar"
        self._face_mesh = None
        self._face_det = None
        self._landmarker_tasks = None
        self._haar = None
        self._abu_sebelumnya = None

        try:
            import mediapipe as mp

            if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_mesh"):
                self._face_mesh = mp.solutions.face_mesh.FaceMesh(
                    static_image_mode=False,
                    max_num_faces=4,
                    refine_landmarks=True,
                    min_detection_confidence=0.45,
                    min_tracking_confidence=0.45,
                )
                if hasattr(mp.solutions, "face_detection"):
                    self._face_det = mp.solutions.face_detection.FaceDetection(
                        model_selection=1,
                        min_detection_confidence=0.5,
                    )
                self.mode = "mediapipe_face_mesh"
                return

            # Dukungan MediaPipe Tasks API (versi >= 0.10.30 tanpa mp.solutions)
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision as mp_vision
            import urllib.request

            os.makedirs(folder_model, exist_ok=True)
            jalur_task = os.path.join(folder_model, "face_landmarker.task")
            if not os.path.exists(jalur_task):
                urllib.request.urlretrieve(URL_MODEL_FACE_LANDMARKER, jalur_task)

            opsi = mp_vision.FaceLandmarkerOptions(
                base_options=mp_python.BaseOptions(model_asset_path=jalur_task),
                running_mode=mp_vision.RunningMode.IMAGE,
                num_faces=4,
                min_face_detection_confidence=0.45,
                min_face_presence_confidence=0.45,
            )
            self._landmarker_tasks = mp_vision.FaceLandmarker.create_from_options(opsi)
            self._mp_ref = mp
            self.mode = "mediapipe_face_landmarker"
            return
        except Exception:
            pass

        jalur_haar = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        self._haar = cv2.CascadeClassifier(jalur_haar)

    def deteksi(self, frame_bgr) -> list[dict]:
        cv2 = self._cv2
        tinggi, lebar = frame_bgr.shape[:2]
        lebar_kecil = 640
        skala = lebar_kecil / float(max(lebar, 1))
        if skala < 1.0:
            tinggi_kecil = max(180, int(round(tinggi * skala)))
            frame_uji = cv2.resize(frame_bgr, (lebar_kecil, tinggi_kecil), interpolation=cv2.INTER_AREA)
        else:
            frame_uji = frame_bgr

        daftar_wajah = []

        if self.mode == "mediapipe_face_mesh" and self._face_mesh is not None:
            frame_rgb = cv2.cvtColor(frame_uji, cv2.COLOR_BGR2RGB)
            hasil = self._face_mesh.process(frame_rgb)
            if hasil and hasil.multi_face_landmarks:
                for wajah_lm in hasil.multi_face_landmarks:
                    daftar_wajah.append(_ekstrak_info_wajah_dari_landmark(wajah_lm.landmark))
            elif self._face_det is not None:
                # Cadangan jarak jauh (wide shot podcast) via MediaPipe FaceDetection
                hasil_det = self._face_det.process(frame_rgb)
                if hasil_det and hasil_det.detections:
                    for det in hasil_det.detections:
                        kotak = det.location_data.relative_bounding_box
                        cx = min(1.0, max(0.0, kotak.xmin + kotak.width * 0.5))
                        cy = min(1.0, max(0.0, kotak.ymin + kotak.height * 0.5))
                        luas = max(0.005, kotak.width * kotak.height)
                        daftar_wajah.append({"cx": cx, "cy": cy, "area": luas, "mar": 0.0})
            return daftar_wajah

        if self.mode == "mediapipe_face_landmarker" and self._landmarker_tasks is not None:
            frame_rgb = cv2.cvtColor(frame_uji, cv2.COLOR_BGR2RGB)
            mp_img = self._mp_ref.Image(image_format=self._mp_ref.ImageFormat.SRGB, data=frame_rgb)
            hasil = self._landmarker_tasks.detect(mp_img)
            if hasil and hasil.face_landmarks:
                for wajah_lm in hasil.face_landmarks:
                    daftar_wajah.append(_ekstrak_info_wajah_dari_landmark(wajah_lm))
            return daftar_wajah

        # Cadangan OpenCV Haar Cascade + energi gerak area mulut
        if self._haar is not None:
            abu = cv2.cvtColor(frame_uji, cv2.COLOR_BGR2GRAY)
            h_u, w_u = abu.shape[:2]
            kotak_list = self._haar.detectMultiScale(abu, scaleFactor=1.15, minNeighbors=5, minSize=(36, 36))
            for (x, y, w, h) in kotak_list:
                gerak_mulut = 0.0
                if self._abu_sebelumnya is not None and self._abu_sebelumnya.shape == abu.shape:
                    y_m1 = min(h_u, y + int(h * 0.60))
                    y_m2 = min(h_u, y + int(h * 0.92))
                    x_m1 = min(w_u, x + int(w * 0.22))
                    x_m2 = min(w_u, x + int(w * 0.78))
                    if y_m2 > y_m1 and x_m2 > x_m1:
                        beda = cv2.absdiff(abu[y_m1:y_m2, x_m1:x_m2], self._abu_sebelumnya[y_m1:y_m2, x_m1:x_m2])
                        gerak_mulut = float(beda.mean()) / 255.0
                daftar_wajah.append(
                    {
                        "cx": (x + w * 0.5) / float(w_u),
                        "cy": (y + h * 0.5) / float(h_u),
                        "area": (w * h) / float(max(1, w_u * h_u)),
                        "mar": gerak_mulut,
                    }
                )
            self._abu_sebelumnya = abu
        return daftar_wajah

    def tutup(self):
        try:
            if self._face_mesh is not None:
                self._face_mesh.close()
            if self._face_det is not None:
                self._face_det.close()
            if self._landmarker_tasks is not None:
                self._landmarker_tasks.close()
        except Exception:
            pass


class PelacakPembicaraAktif:
    """
    Melacak multi-wajah (kasus podcast 2+ orang, monolog 1 orang, maupun 0 wajah)
    menggunakan aktivitas pergerakan mulut (MAR) + jendela waktu smoothing (histeresis)
    agar kamera tidak berpindah-pindah secara liar.
    """

    def __init__(self, fps_analisis: float = 12.5):
        self.fps_analisis = max(4.0, float(fps_analisis))
        panjang_jendela = max(6, int(round(self.fps_analisis * 1.2)))
        self._panjang_jendela = panjang_jendela
        self._langkah_tahan_min = max(5, int(round(self.fps_analisis * 1.25)))
        self._langkah_tahan_tanpa_wajah = max(3, int(round(self.fps_analisis * 0.65)))
        self._tracks = {}
        self._id_berikutnya = 1
        self._id_aktif = None
        self._langkah_sejak_ganti = 999
        self._langkah_tanpa_wajah = 0
        self._target_terakhir = 0.5

    def perbarui(self, daftar_wajah: list[dict], indeks_langkah: int) -> float:
        self._langkah_sejak_ganti += 1

        # 1. Kasus 0 Wajah: tahan sebentar posisi terakhir lalu kembali halus ke center (0.5)
        if not daftar_wajah:
            self._langkah_tanpa_wajah += 1
            if self._langkah_tanpa_wajah <= self._langkah_tahan_tanpa_wajah:
                return self._target_terakhir
            self._id_aktif = None
            self._target_terakhir = 0.5
            return 0.5

        self._langkah_tanpa_wajah = 0

        # 2. Cocokkan deteksi wajah ke slot track berdasarkan kedekatan posisi horizontal
        track_terpakai = set()
        deteksi_terpetakan = []

        for det in sorted(daftar_wajah, key=lambda d: d["area"], reverse=True):
            id_cocok = None
            jarak_terdekat = 0.18
            for tid, tr in self._tracks.items():
                if tid in track_terpakai or (indeks_langkah - tr["last_step"]) > int(self.fps_analisis * 1.5):
                    continue
                jarak = abs(det["cx"] - tr["cx"]) + 0.35 * abs(det["cy"] - tr["cy"])
                if jarak < jarak_terdekat:
                    jarak_terdekat = jarak
                    id_cocok = tid

            if id_cocok is None:
                id_cocok = self._id_berikutnya
                self._id_berikutnya += 1
                self._tracks[id_cocok] = {
                    "cx": det["cx"],
                    "cy": det["cy"],
                    "area": det["area"],
                    "last_mar": det["mar"],
                    "aktivitas": deque(maxlen=self._panjang_jendela),
                    "last_step": indeks_langkah,
                }
                aktivitas_mulut = max(0.0, det["mar"] - 0.04) * 0.65
            else:
                tr_lama = self._tracks[id_cocok]
                delta_mar = abs(det["mar"] - tr_lama["last_mar"])
                aktivitas_mulut = (2.8 * delta_mar) + (0.65 * max(0.0, det["mar"] - 0.04))
                tr_lama["cx"] = 0.65 * det["cx"] + 0.35 * tr_lama["cx"]
                tr_lama["cy"] = 0.65 * det["cy"] + 0.35 * tr_lama["cy"]
                tr_lama["area"] = 0.6 * det["area"] + 0.4 * tr_lama["area"]
                tr_lama["last_mar"] = det["mar"]
                tr_lama["last_step"] = indeks_langkah

            self._tracks[id_cocok]["aktivitas"].append(aktivitas_mulut)
            track_terpakai.add(id_cocok)
            deteksi_terpetakan.append(id_cocok)

        # Bersihkan track usang
        batas_usang = int(self.fps_analisis * 2.5)
        for tid in [k for k, v in self._tracks.items() if (indeks_langkah - v["last_step"]) > batas_usang]:
            self._tracks.pop(tid, None)

        # 3. Kasus 1 Wajah: langsung fokus ke wajah tunggal tersebut
        if len(deteksi_terpetakan) == 1:
            tid_tunggal = deteksi_terpetakan[0]
            if self._id_aktif != tid_tunggal:
                self._id_aktif = tid_tunggal
                self._langkah_sejak_ganti = 0
            self._target_terakhir = self._tracks[tid_tunggal]["cx"]
            return self._target_terakhir

        # 4. Kasus 2+ Wajah (Podcast / Dialog): evaluasi skor bicara per wajah + histeresis
        skor_per_track = {}
        luas_maks = max(self._tracks[tid]["area"] for tid in deteksi_terpetakan) or 0.01
        for tid in deteksi_terpetakan:
            tr = self._tracks[tid]
            rata_aktivitas = sum(tr["aktivitas"]) / float(max(1, len(tr["aktivitas"])))
            bobot_ukuran = 0.85 + 0.15 * min(1.0, tr["area"] / luas_maks)
            skor_per_track[tid] = rata_aktivitas * bobot_ukuran

        kandidat_terbaik = max(deteksi_terpetakan, key=lambda tid: skor_per_track[tid])
        skor_terbaik = skor_per_track[kandidat_terbaik]
        ambang_bicara = 0.016

        if self._id_aktif not in deteksi_terpetakan:
            self._id_aktif = kandidat_terbaik
            self._langkah_sejak_ganti = 0
        elif kandidat_terbaik != self._id_aktif and self._langkah_sejak_ganti >= self._langkah_tahan_min:
            skor_aktif = skor_per_track.get(self._id_aktif, 0.0)
            # Pindah kamera hanya bila pembicara baru jelas sedang aktif berbicara melebihi margin histeresis
            if skor_terbaik >= ambang_bicara and skor_terbaik > (skor_aktif * 1.35 + 0.006):
                self._id_aktif = kandidat_terbaik
                self._langkah_sejak_ganti = 0

        self._target_terakhir = self._tracks[self._id_aktif]["cx"]
        return self._target_terakhir


def haluskan_lintasan_kamera(target_per_frame: list[float], fps: float) -> list[float]:
    """
    Terapkan deadzone + critically-damped panning + pembatas kecepatan geser maksimum
    agar pergerakan crop 9:16 mulus seperti juru kamera manusia dan bebas getaran (jitter).
    """
    if not target_per_frame:
        return []

    fps_aman = max(15.0, float(fps))
    dt = 1.0 / fps_aman

    # Pra-penghalusan jendela geser kecil untuk meredam noise deteksi antar-frame
    radius = max(2, int(round(fps_aman * 0.20)))
    n = len(target_per_frame)
    target_rata = []
    for i in range(n):
        kiri = max(0, i - radius)
        kanan = min(n, i + radius + 1)
        segmen = target_per_frame[kiri:kanan]
        target_rata.append(sum(segmen) / float(len(segmen)))

    posisi = target_rata[0]
    kecepatan = 0.0
    omega = 4.2  # Konstanta kekakuan pegas teredam kritis (smooth ~0.8-1.0s pan)
    kecepatan_maks = 0.55  # Maksimum 55% lebar frame per detik
    deadzone = 0.016  # Abaikan goyangan kepala mikro < 1.6% lebar frame

    lintasan_halus = []
    for t_raw in target_rata:
        selisih = t_raw - posisi
        sasaran = posisi if abs(selisih) < deadzone else t_raw

        # Persamaan pegas teredam kritis (critically damped spring-damper)
        percepatan = (omega * omega * (sasaran - posisi)) - (2.0 * omega * kecepatan)
        kecepatan += percepatan * dt
        kecepatan = max(-kecepatan_maks, min(kecepatan_maks, kecepatan))
        posisi += kecepatan * dt
        posisi = max(0.0, min(1.0, posisi))
        lintasan_halus.append(posisi)

    return lintasan_halus


def reframe_portrait_active_speaker(
    jalur_input_mp4: str,
    jalur_output_mp4: str,
    path_ffmpeg: str,
    durasi_detik: int = 40,
    filter_overlay_tambahan: str = "",
    folder_model: str = "",
) -> tuple[bool, str]:
    """
    Konversi video landscape ke Portrait 9:16 (1080x1920) dengan Active Speaker Tracking
    (OpenCV + MediaPipe Face Mesh MAR) sambil mempertahankan sinkronisasi audio asli 100%.
    """
    try:
        import cv2
        import numpy as np
    except ImportError as galat:
        return False, f"Pustaka OpenCV/NumPy belum tersedia: {galat}"

    cap = cv2.VideoCapture(jalur_input_mp4)
    if not cap.isOpened():
        return False, "Gagal membuka berkas video sumber dengan OpenCV."

    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 1.0 or fps > 120.0:
        fps = 25.0
    lebar_src = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    tinggi_src = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if lebar_src <= 0 or tinggi_src <= 0:
        cap.release()
        return False, "Dimensi video sumber tidak valid."

    langkah_deteksi = max(1, int(round(fps / 12.5)))
    detektor = _DetektorWajahMediaPipe(folder_model=folder_model or os.path.dirname(jalur_output_mp4))
    pelacak = PelacakPembicaraAktif(fps_analisis=fps / float(langkah_deteksi))

    # TAHAP 1: Pindai wajah & pergerakan bibir (MAR) sepanjang klip 40 detik
    target_mentah_per_frame = []
    target_aktif = 0.5
    indeks_frame = 0
    indeks_analisis = 0
    maks_frame = int(round(fps * durasi_detik)) + int(round(fps * 0.5))

    while indeks_frame < maks_frame:
        berhasil_baca, frame = cap.read()
        if not berhasil_baca or frame is None:
            break
        if indeks_frame % langkah_deteksi == 0:
            daftar_wajah = detektor.deteksi(frame)
            target_aktif = pelacak.perbarui(daftar_wajah, indeks_analisis)
            indeks_analisis += 1
        target_mentah_per_frame.append(target_aktif)
        indeks_frame += 1

    mode_detektor = detektor.mode
    detektor.tutup()
    cap.release()

    if not target_mentah_per_frame:
        return False, "Tidak ada frame yang dapat dibaca dari video sumber."

    lintasan_cx = haluskan_lintasan_kamera(target_mentah_per_frame, fps=fps)

    # Hitung ukuran jendela crop 9:16 pada frame sumber
    rasio_src = lebar_src / float(tinggi_src)
    if rasio_src >= RASIO_PORTRAIT:
        tinggi_crop = float(tinggi_src)
        lebar_crop = tinggi_crop * RASIO_PORTRAIT
    else:
        lebar_crop = float(lebar_src)
        tinggi_crop = lebar_crop / RASIO_PORTRAIT

    y_awal = max(0.0, (tinggi_src - tinggi_crop) * 0.5)
    skala_x = LEBAR_PORTRAIT / lebar_crop
    skala_y = TINGGI_PORTRAIT / tinggi_crop

    # TAHAP 2: Render per-frame sub-pixel crop 1080x1920 + mux audio asli & subtitle via FFmpeg
    perintah_ffmpeg = [
        path_ffmpeg,
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{LEBAR_PORTRAIT}x{TINGGI_PORTRAIT}",
        "-r",
        f"{fps:.4f}",
        "-i",
        "pipe:0",
        "-i",
        jalur_input_mp4,
        "-t",
        str(durasi_detik),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0?",
    ]
    if filter_overlay_tambahan:
        perintah_ffmpeg.extend(["-vf", filter_overlay_tambahan])

    perintah_ffmpeg.extend(
        [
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
            "-movflags",
            "+faststart",
            jalur_output_mp4,
        ]
    )

    cap2 = cv2.VideoCapture(jalur_input_mp4)
    proses_enc = subprocess.Popen(
        perintah_ffmpeg,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    try:
        idx = 0
        frame_terakhir = None
        jumlah_target_frame = int(round(fps * durasi_detik))
        while idx < jumlah_target_frame:
            ok, frm = cap2.read()
            if not ok or frm is None:
                if frame_terakhir is None:
                    break
                frm = frame_terakhir.copy()
            else:
                frame_terakhir = frm

            cx_norm = lintasan_cx[min(idx, len(lintasan_cx) - 1)]
            pusat_x_piksel = cx_norm * lebar_src
            x_awal = max(0.0, min(float(lebar_src) - lebar_crop, pusat_x_piksel - (lebar_crop * 0.5)))

            # Sub-pixel crop + resize langsung ke 1080x1920 agar panning bebas efek tangga 1 piksel
            matriks = np.array(
                [
                    [skala_x, 0.0, -x_awal * skala_x],
                    [0.0, skala_y, -y_awal * skala_y],
                ],
                dtype=np.float32,
            )
            frame_portrait = cv2.warpAffine(
                frm,
                matriks,
                (LEBAR_PORTRAIT, TINGGI_PORTRAIT),
                flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_REPLICATE,
            )
            proses_enc.stdin.write(frame_portrait.tobytes())
            idx += 1
    except BrokenPipeError:
        pass
    finally:
        cap2.release()
        try:
            if proses_enc.stdin:
                proses_enc.stdin.close()
        except Exception:
            pass

    _, stderr_bytes = proses_enc.communicate(timeout=120)
    if proses_enc.returncode == 0 and os.path.exists(jalur_output_mp4) and os.path.getsize(jalur_output_mp4) > 20000:
        return True, f"Active Speaker Reframing 9:16 (1080x1920) sukses [{mode_detektor}]"

    pesan_err = (stderr_bytes or b"").decode("utf-8", errors="ignore")[-200:]
    return False, f"Gagal merender Active Speaker 1080x1920: {pesan_err}"
