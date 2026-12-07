import os
import math
import uuid
import traceback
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
    cx = float(landmarks_norm[HIDUNG_TENGAH].x) if len(landmarks_norm) > HIDUNG_TENGAH else (min_x + max_x) * 0.5
    cy = (min_y + max_y) * 0.5
    mar = hitung_mouth_aspect_ratio(landmarks_norm)
    # ROI bibir ter-normalisasi untuk analisis energi gerak piksel
    mx1 = max(0.0, min(1.0, float(landmarks_norm[SUDUT_MULUT_KIRI].x) - lebar * 0.08))
    mx2 = max(0.0, min(1.0, float(landmarks_norm[SUDUT_MULUT_KANAN].x) + lebar * 0.08))
    my1 = max(0.0, min(1.0, float(landmarks_norm[BIBIR_ATAS_TENGAH].y) - tinggi * 0.06))
    my2 = max(0.0, min(1.0, float(landmarks_norm[BIBIR_BAWAH_TENGAH].y) + tinggi * 0.08))
    return {
        "cx": min(1.0, max(0.0, cx)),
        "cy": min(1.0, max(0.0, cy)),
        "min_y": min_y,
        "max_y": max_y,
        "area": lebar * tinggi,
        "mar": mar,
        "mouth_box": (min(mx1, mx2), min(my1, my2), max(mx1, mx2), max(my1, my2)),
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
        self._hitung_kosong_mesh = 0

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

    def _hitung_gerak_roi_mulut(self, abu, kotak_norm: tuple[float, float, float, float]) -> float:
        if self._abu_sebelumnya is None or self._abu_sebelumnya.shape != abu.shape:
            return 0.0
        cv2 = self._cv2
        h_u, w_u = abu.shape[:2]
        x1 = max(0, min(w_u - 2, int(kotak_norm[0] * w_u)))
        y1 = max(0, min(h_u - 2, int(kotak_norm[1] * h_u)))
        x2 = max(x1 + 2, min(w_u, int(kotak_norm[2] * w_u)))
        y2 = max(y1 + 2, min(h_u, int(kotak_norm[3] * h_u)))
        beda = cv2.absdiff(abu[y1:y2, x1:x2], self._abu_sebelumnya[y1:y2, x1:x2])
        # Redam noise kompresi video kecil (< 8 level) agar hanya gerak bibir nyata yang dihitung
        _, masker = cv2.threshold(beda, 8, 255, cv2.THRESH_TOZERO)
        return float(masker.mean()) / 255.0

    def deteksi(self, frame_bgr) -> list[dict]:
        cv2 = self._cv2
        tinggi, lebar = frame_bgr.shape[:2]
        lebar_kecil = 426
        skala = lebar_kecil / float(max(lebar, 1))
        if skala < 1.0:
            tinggi_kecil = max(160, int(round(tinggi * skala)))
            frame_uji = cv2.resize(frame_bgr, (lebar_kecil, tinggi_kecil), interpolation=cv2.INTER_AREA)
        else:
            frame_uji = frame_bgr

        abu = cv2.cvtColor(frame_uji, cv2.COLOR_BGR2GRAY)
        daftar_wajah = []

        if self.mode == "mediapipe_face_mesh" and self._face_mesh is not None:
            frame_rgb = cv2.cvtColor(frame_uji, cv2.COLOR_BGR2RGB)
            hasil = self._face_mesh.process(frame_rgb)
            if hasil and hasil.multi_face_landmarks:
                self._hitung_kosong_mesh = 0
                for wajah_lm in hasil.multi_face_landmarks:
                    info = _ekstrak_info_wajah_dari_landmark(wajah_lm.landmark)
                    info["mouth_motion"] = self._hitung_gerak_roi_mulut(abu, info["mouth_box"])
                    daftar_wajah.append(info)
            elif self._face_det is not None:
                self._hitung_kosong_mesh += 1
                if self._hitung_kosong_mesh % 3 == 1:
                    hasil_det = self._face_det.process(frame_rgb)
                    if hasil_det and hasil_det.detections:
                        for det in hasil_det.detections:
                            kotak = det.location_data.relative_bounding_box
                            cx = min(1.0, max(0.0, kotak.xmin + kotak.width * 0.5))
                            cy = min(1.0, max(0.0, kotak.ymin + kotak.height * 0.5))
                            luas = max(0.005, kotak.width * kotak.height)
                            kotak_m = (
                                max(0.0, kotak.xmin + kotak.width * 0.22),
                                max(0.0, kotak.ymin + kotak.height * 0.60),
                                min(1.0, kotak.xmin + kotak.width * 0.78),
                                min(1.0, kotak.ymin + kotak.height * 0.94),
                            )
                            gerak_m = self._hitung_gerak_roi_mulut(abu, kotak_m)
                            daftar_wajah.append(
                                {
                                    "cx": cx,
                                    "cy": cy,
                                    "min_y": max(0.0, float(kotak.ymin)),
                                    "max_y": min(1.0, float(kotak.ymin + kotak.height)),
                                    "area": luas,
                                    "mar": 0.0,
                                    "mouth_motion": gerak_m,
                                }
                            )
            self._abu_sebelumnya = abu
            return daftar_wajah

        if self.mode == "mediapipe_face_landmarker" and self._landmarker_tasks is not None:
            frame_rgb = cv2.cvtColor(frame_uji, cv2.COLOR_BGR2RGB)
            mp_img = self._mp_ref.Image(image_format=self._mp_ref.ImageFormat.SRGB, data=frame_rgb)
            hasil = self._landmarker_tasks.detect(mp_img)
            if hasil and hasil.face_landmarks:
                for wajah_lm in hasil.face_landmarks:
                    info = _ekstrak_info_wajah_dari_landmark(wajah_lm)
                    info["mouth_motion"] = self._hitung_gerak_roi_mulut(abu, info["mouth_box"])
                    daftar_wajah.append(info)
            self._abu_sebelumnya = abu
            return daftar_wajah

        # Cadangan OpenCV Haar Cascade + energi gerak area mulut
        if self._haar is not None:
            h_u, w_u = abu.shape[:2]
            kotak_list = self._haar.detectMultiScale(abu, scaleFactor=1.15, minNeighbors=5, minSize=(30, 30))
            for (x, y, w, h) in kotak_list:
                kotak_m = (
                    (x + w * 0.22) / float(w_u),
                    (y + h * 0.60) / float(h_u),
                    (x + w * 0.78) / float(w_u),
                    (y + h * 0.92) / float(h_u),
                )
                gerak_mulut = self._hitung_gerak_roi_mulut(abu, kotak_m)
                daftar_wajah.append(
                    {
                        "cx": (x + w * 0.5) / float(w_u),
                        "cy": (y + h * 0.5) / float(h_u),
                        "min_y": max(0.0, y / float(h_u)),
                        "max_y": min(1.0, (y + h) / float(h_u)),
                        "area": (w * h) / float(max(1, w_u * h_u)),
                        "mar": 0.0,
                        "mouth_motion": gerak_mulut,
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
                    "ema_mar": det["mar"],
                    "aktivitas": deque(maxlen=self._panjang_jendela),
                    "last_step": indeks_langkah,
                }
                # Tanpa bias statis MAR: hanya hitung gerak piksel awal saat track baru muncul
                aktivitas_mulut = 1.8 * float(det.get("mouth_motion", 0.0))
            else:
                tr_lama = self._tracks[id_cocok]
                delta_mar = abs(det["mar"] - tr_lama["last_mar"])
                deviasi_baseline = abs(det["mar"] - tr_lama["ema_mar"])
                gerak_roi = float(det.get("mouth_motion", 0.0))
                aktivitas_mulut = (3.2 * delta_mar) + (2.6 * deviasi_baseline) + (2.2 * gerak_roi)
                tr_lama["cx"] = 0.65 * det["cx"] + 0.35 * tr_lama["cx"]
                tr_lama["cy"] = 0.65 * det["cy"] + 0.35 * tr_lama["cy"]
                tr_lama["area"] = 0.6 * det["area"] + 0.4 * tr_lama["area"]
                tr_lama["ema_mar"] = 0.88 * tr_lama["ema_mar"] + 0.12 * det["mar"]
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

        # 4. Kasus 2+ Wajah (Podcast / Dialog): evaluasi skor gerak bicara murni + histeresis
        skor_per_track = {}
        for tid in deteksi_terpetakan:
            tr = self._tracks[tid]
            rata_aktivitas = sum(tr["aktivitas"]) / float(max(1, len(tr["aktivitas"])))
            skor_per_track[tid] = rata_aktivitas

        kandidat_terbaik = max(deteksi_terpetakan, key=lambda tid: skor_per_track[tid])
        skor_terbaik = skor_per_track[kandidat_terbaik]
        ambang_bicara = 0.014

        if self._id_aktif not in deteksi_terpetakan:
            self._id_aktif = kandidat_terbaik
            self._langkah_sejak_ganti = 0
        elif kandidat_terbaik != self._id_aktif and self._langkah_sejak_ganti >= self._langkah_tahan_min:
            skor_aktif = skor_per_track.get(self._id_aktif, 0.0)
            # Pindah kamera hanya bila pembicara baru jelas sedang aktif berbicara melebihi margin histeresis
            if skor_terbaik >= ambang_bicara and skor_terbaik > (skor_aktif * 1.28 + 0.005):
                self._id_aktif = kandidat_terbaik
                self._langkah_sejak_ganti = 0

        self._target_terakhir = self._tracks[self._id_aktif]["cx"]
        return self._target_terakhir


def haluskan_lintasan_kamera(
    target_per_frame: list[float],
    fps: float,
    ambang_deadzone: float = 0.045,
) -> list[float]:
    """
    Terapkan anchor deadzone (default 4.5% lebar frame) + critically-damped panning
    agar kamera terkunci tenang saat pembicara hanya menggerakkan kepala sedikit,
    namun tetap mulus saat berpindah pembicara.
    """
    if not target_per_frame:
        return []

    fps_aman = max(15.0, float(fps))
    dt = 1.0 / fps_aman

    # Pra-penghalusan jendela geser kecil untuk meredam noise deteksi antar-frame
    radius = max(2, int(round(fps_aman * 0.22)))
    n = len(target_per_frame)
    target_rata = []
    for i in range(n):
        kiri = max(0, i - radius)
        kanan = min(n, i + radius + 1)
        segmen = target_per_frame[kiri:kanan]
        target_rata.append(sum(segmen) / float(len(segmen)))

    jangkar = target_rata[0]
    posisi = jangkar
    kecepatan = 0.0
    sedang_geser = False
    omega = 4.2  # Konstanta kekakuan pegas teredam kritis (~0.85s pan halus)
    kecepatan_maks = 0.55  # Maksimum 55% lebar frame per detik
    deadzone = max(0.0, float(ambang_deadzone))

    lintasan_halus = []
    for t_raw in target_rata:
        # Kunci jangkar saat kamera diam selama pergeseran wajah < deadzone (4.5% lebar frame)
        if not sedang_geser:
            if abs(t_raw - jangkar) >= deadzone:
                sedang_geser = True
                jangkar = t_raw
        else:
            jangkar = t_raw

        selisih_ke_jangkar = jangkar - posisi
        if abs(selisih_ke_jangkar) < 0.002 and abs(kecepatan) < 0.01:
            posisi = jangkar
            kecepatan = 0.0
            sedang_geser = False
        else:
            percepatan = (omega * omega * selisih_ke_jangkar) - (2.0 * omega * kecepatan)
            kecepatan += percepatan * dt
            kecepatan = max(-kecepatan_maks, min(kecepatan_maks, kecepatan))
            posisi += kecepatan * dt
            posisi = max(0.0, min(1.0, posisi))

        lintasan_halus.append(posisi)

    return lintasan_halus


def hitung_jendela_vertikal_aman(
    lebar_src: int,
    tinggi_src: int,
    catatan_batas_vertikal: list[tuple[float, float]],
    potong_atas_default: float = 0.06,
    potong_bawah_default: float = 0.14,
) -> tuple[int, int, int]:
    """
    Hitung (lebar_crop, tinggi_crop, y_awal) rasio 9:16 dengan membuang area hardsub bawaan
    di bawah (~14%) dan margin atas (~6%), sambil menjamin kepala & dagu pembicara tetap aman.
    """
    rasio_src = lebar_src / float(max(1, tinggi_src))
    if rasio_src < RASIO_PORTRAIT:
        lebar_crop = lebar_src - (lebar_src % 2)
        tinggi_crop = int(round(lebar_crop / RASIO_PORTRAIT))
        tinggi_crop -= tinggi_crop % 2
        y_awal = max(0, (tinggi_src - tinggi_crop) // 2)
        y_awal -= y_awal % 2
        return lebar_crop, tinggi_crop, y_awal

    batas_atas = max(0.0, float(potong_atas_default))
    batas_bawah = min(1.0, 1.0 - max(0.0, float(potong_bawah_default)))

    if catatan_batas_vertikal:
        daftar_kepala = sorted(item[0] for item in catatan_batas_vertikal)
        daftar_dagu = sorted(item[1] for item in catatan_batas_vertikal)
        idx_p10 = max(0, int(len(daftar_kepala) * 0.10))
        idx_p90 = min(len(daftar_dagu) - 1, int(len(daftar_dagu) * 0.90))
        kepala_aman = daftar_kepala[idx_p10]
        dagu_aman = daftar_dagu[idx_p90]

        # Jika posisi kepala/rambut terlalu tinggi atau dagu terlalu rendah, longgarkan margin
        if kepala_aman < batas_atas:
            batas_atas = max(0.0, kepala_aman)
        if dagu_aman > batas_bawah:
            batas_bawah = min(1.0, dagu_aman)

    # Pastikan tinggi bersih minimal 76% tinggi sumber agar detail tetap tajam saat di-scale
    if (batas_bawah - batas_atas) < 0.76:
        kekurangan = 0.76 - (batas_bawah - batas_atas)
        batas_atas = max(0.0, batas_atas - kekurangan * 0.5)
        batas_bawah = min(1.0, batas_atas + 0.76)

    y_awal = int(round(batas_atas * tinggi_src))
    y_awal -= y_awal % 2
    tinggi_crop = int(round((batas_bawah - batas_atas) * tinggi_src))
    tinggi_crop = min(tinggi_src - y_awal, max(160, tinggi_crop))
    tinggi_crop -= tinggi_crop % 2

    lebar_crop = int(round(tinggi_crop * RASIO_PORTRAIT))
    lebar_crop = min(lebar_src, max(90, lebar_crop))
    lebar_crop -= lebar_crop % 2
    return lebar_crop, tinggi_crop, y_awal


def _bangun_ekspresi_crop_x(
    lintasan_cx: list[float],
    fps: float,
    lebar_src: int,
    lebar_crop: float,
    durasi_detik: int,
    interval_sampel: float = 0.5,
) -> str:
    """Bangun ekspresi FFmpeg crop x(t) piecewise-linear terkompresi agar ringan pada klip 90 detik."""
    maks_x = max(0.0, float(lebar_src) - lebar_crop)
    if maks_x <= 1.0 or not lintasan_cx:
        return f"{maks_x * 0.5:.1f}"

    def cx_ke_x(cx_norm: float) -> float:
        return max(0.0, min(maks_x, (cx_norm * lebar_src) - (lebar_crop * 0.5)))

    langkah = max(1, int(round(fps * interval_sampel)))
    titik_mentah = []
    for idx in range(0, len(lintasan_cx), langkah):
        titik_mentah.append((idx / fps, cx_ke_x(lintasan_cx[idx])))
    waktu_akhir = max(float(durasi_detik), (len(lintasan_cx) - 1) / fps)
    if not titik_mentah or titik_mentah[-1][0] < waktu_akhir - 0.05:
        titik_mentah.append((waktu_akhir, cx_ke_x(lintasan_cx[-1])))

    if len(titik_mentah) == 1:
        return f"{titik_mentah[0][1]:.1f}"

    # Gabungkan segmen statis berurutan (akibat deadzone) agar ekspresi sangat ringkas
    segmen_kompak = []
    for i in range(len(titik_mentah) - 1):
        t0, x0 = titik_mentah[i]
        t1, x1 = titik_mentah[i + 1]
        statis = abs(x1 - x0) < 1.5
        if statis and segmen_kompak and segmen_kompak[-1][4]:
            prev_t0, _, prev_x0, _, _ = segmen_kompak[-1]
            if abs(x0 - prev_x0) < 1.5:
                segmen_kompak[-1] = (prev_t0, t1, prev_x0, prev_x0, True)
                continue
        segmen_kompak.append((t0, t1, x0, x0 if statis else x1, statis))

    if len(segmen_kompak) == 1 and segmen_kompak[0][4]:
        return f"{segmen_kompak[0][2]:.1f}"

    suku = []
    for t0, t1, x0, x1, statis in segmen_kompak:
        dt = max(0.01, t1 - t0)
        dx = x1 - x0
        if statis or abs(dx) < 1.5:
            seg = f"{x0:.1f}"
        else:
            seg = f"({x0:.1f}+({dx:.2f})*(t-{t0:.2f})/{dt:.2f})"
        suku.append(f"(gte(t,{t0:.2f})*lt(t,{t1:.2f})*{seg})")

    t_akhir = segmen_kompak[-1][1]
    x_akhir = segmen_kompak[-1][3]
    suku.append(f"(gte(t,{t_akhir:.2f})*{x_akhir:.1f})")
    return "+".join(suku)


def reframe_portrait_active_speaker(
    jalur_input_mp4: str,
    jalur_output_mp4: str,
    path_ffmpeg: str,
    durasi_detik: float | int = 90,
    filter_overlay_tambahan: str = "",
    folder_model: str = "",
    dir_kerja: str = "",
    job_id: str = "",
) -> tuple[bool, str]:
    """
    Konversi video landscape ke Portrait 9:16 (1080x1920) dengan Active Speaker Tracking
    (OpenCV + MediaPipe Face Mesh MAR) sambil mempertahankan sinkronisasi audio asli 100%
    dan mengeksekusi burn-in subtitle (.ass) di tahap akhir.
    """
    try:
        import cv2
    except ImportError as galat:
        return False, f"Pustaka OpenCV belum tersedia: {galat}"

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

    # Pindai ~3.0 fps pada frame 426px agar sangat cepat dan hemat memori untuk klip 90 detik
    langkah_deteksi = max(1, int(round(fps / 3.0)))
    detektor = _DetektorWajahMediaPipe(folder_model=folder_model or os.path.dirname(jalur_output_mp4))
    pelacak = PelacakPembicaraAktif(fps_analisis=fps / float(langkah_deteksi))

    target_mentah_per_frame = []
    catatan_batas_vertikal = []
    target_aktif = 0.5
    target_sebelumnya = 0.5
    indeks_frame = 0
    indeks_analisis = 0
    maks_frame = int(round(fps * durasi_detik)) + int(round(fps * 0.5))

    try:
        while indeks_frame < maks_frame:
            berhasil_baca, frame = cap.read()
            if not berhasil_baca or frame is None:
                break
            if indeks_frame % langkah_deteksi == 0:
                target_sebelumnya = target_aktif
                daftar_wajah = detektor.deteksi(frame)
                target_aktif = pelacak.perbarui(daftar_wajah, indeks_analisis)
                for w in daftar_wajah:
                    if "min_y" in w and "max_y" in w:
                        t_wajah = max(0.02, w["max_y"] - w["min_y"])
                        atas_kepala = max(0.0, w["min_y"] - (t_wajah * 0.32))
                        bawah_dagu = min(1.0, w["max_y"] + (t_wajah * 0.10))
                        catatan_batas_vertikal.append((atas_kepala, bawah_dagu))
                indeks_analisis += 1

            # Interpolasi linier antar-sampel deteksi sebelum masuk ke spring-damper
            fraksi = (indeks_frame % langkah_deteksi) / float(max(1, langkah_deteksi))
            nilai_interp = target_sebelumnya + (target_aktif - target_sebelumnya) * fraksi
            target_mentah_per_frame.append(nilai_interp)
            indeks_frame += 1
        mode_detektor = detektor.mode
    except Exception as galat_scan:
        return False, f" Kegagalan scan MediaPipe/OpenCV: {str(galat_scan)[:180]} | {traceback.format_exc()[-200:]}"
    finally:
        detektor.tutup()
        cap.release()

    if not target_mentah_per_frame:
        return False, "Tidak ada frame yang dapat dibaca dari video sumber."

    lintasan_cx = haluskan_lintasan_kamera(target_mentah_per_frame, fps=fps, ambang_deadzone=0.045)

    lebar_crop, tinggi_crop, y_awal = hitung_jendela_vertikal_aman(
        lebar_src=lebar_src,
        tinggi_src=tinggi_src,
        catatan_batas_vertikal=catatan_batas_vertikal,
        potong_atas_default=0.06,
        potong_bawah_default=0.14,
    )
    ekspresi_x = _bangun_ekspresi_crop_x(
        lintasan_cx=lintasan_cx,
        fps=fps,
        lebar_src=lebar_src,
        lebar_crop=float(lebar_crop),
        durasi_detik=durasi_detik,
    )

    daftar_filter = [
        f"crop=w={lebar_crop}:h={tinggi_crop}:x='{ekspresi_x}':y={y_awal}",
        f"scale={LEBAR_PORTRAIT}:{TINGGI_PORTRAIT}:flags=fast_bilinear",
        "setsar=1",
    ]
    if filter_overlay_tambahan:
        daftar_filter.append(filter_overlay_tambahan)
    daftar_filter.append("format=yuv420p")

    folder_eksekusi = os.path.abspath(dir_kerja or os.path.dirname(jalur_input_mp4))
    os.makedirs(folder_eksekusi, exist_ok=True)
    kode_unik = job_id or uuid.uuid4().hex[:8]
    nama_berkas_vf = f"vf_reframe_{kode_unik}.txt"
    jalur_berkas_vf = os.path.join(folder_eksekusi, nama_berkas_vf)

    try:
        with open(jalur_berkas_vf, "w", encoding="utf-8") as berkas_vf:
            berkas_vf.write(",".join(daftar_filter))

        perintah_ffmpeg = [
            path_ffmpeg,
            "-y",
            "-i",
            os.path.abspath(jalur_input_mp4),
            "-t",
            f"{float(durasi_detik):.2f}",
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-filter_script:v",
            nama_berkas_vf,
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
            os.path.abspath(jalur_output_mp4),
        ]

        hasil = subprocess.run(
            perintah_ffmpeg,
            cwd=folder_eksekusi,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=360,
        )
        if hasil.returncode == 0 and os.path.exists(jalur_output_mp4) and os.path.getsize(jalur_output_mp4) > 20000:
            return True, f"Active Speaker Reframing 9:16 (1080x1920) sukses [{mode_detektor}]"

        pesan_err = (hasil.stderr or b"").decode("utf-8", errors="ignore")[-320:]
        return False, f"Gagal merender Active Speaker 1080x1920 (rc={hasil.returncode}): {pesan_err}"
    finally:
        if os.path.exists(jalur_berkas_vf):
            try:
                os.remove(jalur_berkas_vf)
            except Exception:
                pass
