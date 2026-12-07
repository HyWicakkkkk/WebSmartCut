import re
import html
import json
import subprocess
import urllib.request
import urllib.parse
import yt_dlp

DURASI_MIN_KLIP = 40
DURASI_MAX_KLIP = 90
GRACE_PENUTUP_DETIK = 8.0
DURASI_MAKS_DENGAN_GRACE = int(DURASI_MAX_KLIP + GRACE_PENUTUP_DETIK)  # 98 detik maks
DURASI_MIN_MUNDUR_UTUH = 35.0
PADDING_EKOR_AUDIO = 0.40
DURASI_KLIP_WAJIB = DURASI_MAX_KLIP

STOPWORDS_TOPIK = {
    "yang", "dan", "di", "ke", "dari", "pada", "untuk", "dengan", "ini", "itu",
    "juga", "atau", "karena", "jadi", "kalau", "tapi", "tetapi", "adalah", "akan",
    "bisa", "ada", "tidak", "enggak", "gak", "nggak", "ya", "nih", "sih", "aja",
    "lagi", "udah", "sudah", "belum", "masih", "kita", "kami", "aku", "saya",
    "kamu", "anda", "mereka", "dia", "nya", "hal", "orang", "kalau", "sama",
    "the", "and", "that", "this", "with", "for", "you", "are", "was", "have",
    "from", "they", "what", "when", "where", "how", "not", "but", "just",
}

PENANDA_GESER_TOPIK = {
    "sekarang", "berikutnya", "selanjutnya", "lanjut", "pertanyaan", "gimana",
    "bagaimana", "lalu", "terus", "ngomong", "bicara", "bahas", "topik",
    "oke", "baiklah", "nah", "kalau", "next", "moving", "question", "another",
}

KATA_HOOK = {
    "kenapa", "mengapa", "bagaimana", "rahasia", "ternyata", "fakta", "kesalahan",
    "penting", "cara", "jangan", "bayangkan", "tahukah", "masalah", "bahaya",
    "strategi", "bukti", "alasan", "wajib", "stop", "satu", "tiga",
    "why", "how", "secret", "mistake", "truth", "important", "never", "most",
    "imagine", "problem", "reason", "fact", "proven", "warning", "trick",
}

KATA_INSIGHT_RANGKUMAN = {
    "karena", "jadi", "intinya", "artinya", "kesimpulannya", "kesimpulan",
    "solusinya", "solusi", "kuncinya", "kunci", "pertama", "kedua", "ketiga",
    "contohnya", "misalnya", "dampaknya", "hasilnya", "prinsipnya", "singkatnya",
    "because", "therefore", "means", "summary", "conclusion", "solution",
    "key", "first", "second", "third", "example", "impact", "result", "point",
}

KATA_SAMPAH_PROMO = {
    "subscribe", "like dan share", "jangan lupa like", "klik tombol lonceng",
    "sponsor", "endorse", "link di deskripsi", "check out the link",
}

KATA_PEMBUKA_GAGASAN = {
    "jadi", "nah", "kenapa", "mengapa", "intinya", "contohnya", "misalnya",
    "pertama", "kedua", "ketiga", "sekarang", "sebenarnya", "ternyata", "fakta",
    "menurut", "kalau", "bayangkan", "pertanyaannya", "masalahnya", "kuncinya",
    "gini", "begini", "so", "now", "first", "actually", "here", "why", "how",
}

KATA_PENUTUP_GAGASAN = {
    "intinya", "artinya", "kesimpulannya", "makanya", "itulah", "akhirnya",
    "penting", "berhasil", "selesai", "jawabannya", "solusinya", "prinsipnya",
    "therefore", "summary", "conclusion", "matter", "matters", "important",
}

KATA_SAMBUNG_MENGGANTUNG = {
    "dan", "yang", "atau", "tapi", "tetapi", "sedangkan", "lalu", "terus",
    "karena", "sebab", "untuk", "dengan", "di", "ke", "dari", "pada", "adalah",
    "yaitu", "yakni", "bahwa", "supaya", "agar", "padahal", "soalnya", "itu",
    "and", "or", "but", "because", "so", "for", "with", "to", "from", "of", "the",
}

POLA_TAG_NOISE = re.compile(r"\[[^\]]*\]|\([^\)]*musik[^\)]*\)|<[^>]+>", re.IGNORECASE)


def _bersihkan_teks_caption(teks: str) -> str:
    if not teks:
        return ""
    teks = html.unescape(teks)
    teks = POLA_TAG_NOISE.sub(" ", teks)
    teks = re.sub(r"\s+", " ", teks).strip()
    return teks


def _unduh_teks_url(url: str, pengekstrak=None, batas_detik: int = 8) -> str:
    if pengekstrak is not None:
        try:
            with pengekstrak.urlopen(url) as respon_ydl:
                return respon_ydl.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
    permintaan = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
    )
    with urllib.request.urlopen(permintaan, timeout=batas_detik) as respon:
        return respon.read().decode("utf-8", errors="ignore")


def _parse_caption_json3(isi_teks: str) -> list[dict]:
    daftar_cue = []
    data = json.loads(isi_teks)
    for ev in data.get("events", []):
        segs = ev.get("segs")
        if not segs:
            continue
        gabung = _bersihkan_teks_caption("".join(s.get("utf8", "") for s in segs))
        if not gabung:
            continue
        mulai_ms = float(ev.get("tStartMs", 0))
        dur_ms = float(ev.get("dDurationMs", 2500))
        mulai = max(0.0, mulai_ms / 1000.0)
        selesai = mulai + max(0.4, min(12.0, dur_ms / 1000.0))
        daftar_cue.append({"start": mulai, "end": selesai, "text": gabung})
    return daftar_cue


def _konversi_timestamp_vtt(ts: str) -> float:
    ts = ts.strip().replace(",", ".")
    bagian = ts.split(":")
    if len(bagian) == 3:
        return int(bagian[0]) * 3600 + int(bagian[1]) * 60 + float(bagian[2])
    if len(bagian) == 2:
        return int(bagian[0]) * 60 + float(bagian[1])
    return 0.0


def _parse_caption_vtt(isi_teks: str) -> list[dict]:
    daftar_cue = []
    blok_list = re.split(r"\n\s*\n", isi_teks.replace("\r\n", "\n"))
    for blok in blok_list:
        baris = [b.strip() for b in blok.split("\n") if b.strip()]
        indeks_waktu = -1
        for i, b in enumerate(baris):
            if "-->" in b:
                indeks_waktu = i
                break
        if indeks_waktu == -1 or indeks_waktu + 1 >= len(baris):
            continue
        rentang = baris[indeks_waktu].split("-->")
        mulai = _konversi_timestamp_vtt(rentang[0])
        selesai = _konversi_timestamp_vtt(rentang[1].split()[0])
        teks_gabung = _bersihkan_teks_caption(" ".join(baris[indeks_waktu + 1 :]))
        if teks_gabung and selesai > mulai:
            if daftar_cue and teks_gabung == daftar_cue[-1]["text"]:
                daftar_cue[-1]["end"] = max(daftar_cue[-1]["end"], selesai)
            else:
                daftar_cue.append({"start": mulai, "end": selesai, "text": teks_gabung})
    return daftar_cue


def _ambil_cue_transkrip_youtube(
    info_ekstrak: dict,
    pengekstrak=None,
    minta_indonesia: bool = False,
) -> tuple[list[dict], str]:
    bhs_asli = (info_ekstrak.get("language") or "").strip()
    kode_dasar_asli = bhs_asli.split("-")[0].lower() if bhs_asli else ""
    sub_manual = info_ekstrak.get("subtitles") or {}
    sub_otomatis = info_ekstrak.get("automatic_captions") or {}

    def _coba_ambil(kamus_sub: dict, daftar_kode: list[str]) -> tuple[list[dict], str]:
        if not isinstance(kamus_sub, dict) or not kamus_sub:
            return [], ""
        for kode_bhs in daftar_kode:
            if kode_bhs not in kamus_sub:
                continue
            daftar_format = kamus_sub.get(kode_bhs) or []
            for ext_pilihan in ("json3", "vtt"):
                for item_fmt in daftar_format:
                    if item_fmt.get("ext") == ext_pilihan and item_fmt.get("url"):
                        try:
                            mentah = _unduh_teks_url(item_fmt["url"], pengekstrak=pengekstrak)
                            cues = (
                                _parse_caption_json3(mentah)
                                if ext_pilihan == "json3"
                                else _parse_caption_vtt(mentah)
                            )
                            if len(cues) >= 3:
                                return cues, kode_bhs.lower()
                        except Exception:
                            continue
        return [], ""

    if minta_indonesia:
        # Prioritaskan track Bahasa Indonesia (manual lalu otomatis)
        for sumber in (sub_manual, sub_otomatis):
            cues_id, kode_id = _coba_ambil(sumber, ["id", "id-ID", "ind"])
            if cues_id:
                return cues_id, kode_id

    # Ambil bahasa asli video terlebih dahulu agar transkrip akurat
    kandidat_asli = []
    if bhs_asli:
        kandidat_asli.extend([bhs_asli, f"{bhs_asli}-orig"])
    if kode_dasar_asli and kode_dasar_asli not in kandidat_asli:
        kandidat_asli.extend([kode_dasar_asli, f"{kode_dasar_asli}-orig"])
    for b_umum in ("id", "id-ID", "en", "en-US", "en-orig"):
        if b_umum not in kandidat_asli:
            kandidat_asli.append(b_umum)

    for sumber in (sub_manual, sub_otomatis):
        semua_kunci = list(kandidat_asli)
        if isinstance(sumber, dict):
            for k_lain in sumber.keys():
                if k_lain not in semua_kunci:
                    semua_kunci.append(k_lain)
        cues_ok, kode_ok = _coba_ambil(sumber, semua_kunci[:8])
        if cues_ok:
            return cues_ok, kode_ok

    return [], ""


def terjemahkan_teks_ke_indonesia(teks: str, batas_detik: int = 7) -> str:
    teks_bersih = (teks or "").strip()
    if not teks_bersih:
        return ""
    try:
        q_aman = urllib.parse.quote(teks_bersih)
        url_tr = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=id&dt=t&q={q_aman}"
        permintaan = urllib.request.Request(
            url_tr,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        )
        with urllib.request.urlopen(permintaan, timeout=batas_detik) as respon:
            data = json.loads(respon.read().decode("utf-8", errors="ignore"))
            if isinstance(data, list) and data and isinstance(data[0], list):
                hasil = "".join(seg[0] for seg in data[0] if isinstance(seg, list) and seg and seg[0])
                if hasil.strip():
                    return hasil.strip()
    except Exception:
        pass
    return teks_bersih


def susun_cue_subtitle_klip(
    daftar_cue_mentah: list[dict],
    mulai_klip: float,
    durasi_klip: int = DURASI_KLIP_WAJIB,
    terjemahkan_id: bool = False,
    kode_bahasa_sumber: str = "",
) -> list[dict]:
    """
    Potong, rapikan durasi, pecah kalimat panjang menjadi cue pendek (maks ~9 kata)
    selaras rentang 0..durasi_klip detik, dan terjemahkan ke Bahasa Indonesia bila diminta.
    """
    selesai_klip = mulai_klip + float(durasi_klip)
    potongan_awal = []
    for cue in daftar_cue_mentah or []:
        c_s = float(cue.get("start", 0.0))
        c_e = float(cue.get("end", c_s + 2.0))
        teks = _bersihkan_teks_caption(cue.get("text", ""))
        if not teks or c_e <= (mulai_klip + 0.05) or c_s >= (selesai_klip - 0.05):
            continue
        rel_s = max(0.0, c_s - mulai_klip)
        rel_e = min(float(durasi_klip), c_e - mulai_klip)
        if rel_e - rel_s < 0.25:
            rel_e = min(float(durasi_klip), rel_s + 1.2)
        if potongan_awal and teks.lower() == potongan_awal[-1]["text"].lower():
            potongan_awal[-1]["end"] = max(potongan_awal[-1]["end"], rel_e)
        else:
            potongan_awal.append({"start": round(rel_s, 2), "end": round(rel_e, 2), "text": teks})

    if not potongan_awal:
        return []

    # Terjemahkan ke Bahasa Indonesia per batch bila bahasa sumber bukan Indonesia
    sudah_id = kode_bahasa_sumber.startswith("id") or kode_bahasa_sumber.startswith("ind")
    if terjemahkan_id and not sudah_id:
        ukuran_batch = 12
        pemisah = "\n|||\n"
        for idx_b in range(0, len(potongan_awal), ukuran_batch):
            sub_batch = potongan_awal[idx_b : idx_b + ukuran_batch]
            gabung_asal = pemisah.join(item["text"] for item in sub_batch)
            hasil_batch = terjemahkan_teks_ke_indonesia(gabung_asal)
            pecahan = [b.strip() for b in re.split(r"\s*\|\|\|\s*", hasil_batch)]
            if len(pecahan) == len(sub_batch):
                for item_c, teks_id in zip(sub_batch, pecahan):
                    if teks_id:
                        item_c["text"] = teks_id
            else:
                for item_c in sub_batch:
                    item_c["text"] = terjemahkan_teks_ke_indonesia(item_c["text"], batas_detik=4)

    # Pecah cue yang terlalu panjang menjadi segmen proporsional (~8 kata) & cegah tumpang tindih
    cue_rapi = []
    for idx, item in enumerate(potongan_awal):
        batas_berikut = potongan_awal[idx + 1]["start"] if (idx + 1) < len(potongan_awal) else float(durasi_klip)
        akhir_aman = min(float(durasi_klip), item["end"], max(item["start"] + 0.45, batas_berikut - 0.04))
        kata_list = item["text"].split()
        if len(kata_list) <= 10:
            cue_rapi.append({"start": round(item["start"], 2), "end": round(akhir_aman, 2), "text": item["text"]})
        else:
            jml_pecah = max(2, (len(kata_list) + 8) // 9)
            per_bagian = max(1, (len(kata_list) + jml_pecah - 1) // jml_pecah)
            total_dur = max(0.6, akhir_aman - item["start"])
            for p_i in range(jml_pecah):
                sub_kata = kata_list[p_i * per_bagian : (p_i + 1) * per_bagian]
                if not sub_kata:
                    continue
                s_sub = item["start"] + (p_i / float(jml_pecah)) * total_dur
                e_sub = item["start"] + ((p_i + 1) / float(jml_pecah)) * total_dur
                cue_rapi.append(
                    {"start": round(s_sub, 2), "end": round(max(s_sub + 0.35, e_sub - 0.02), 2), "text": " ".join(sub_kata)}
                )

    return cue_rapi


def susun_kalimat_utuh(daftar_cue: list[dict]) -> list[dict]:
    """
    Menggabungkan cue mentah menjadi unit kalimat/gagasan utuh berdasarkan tanda baca
    akhir (. ? !) atau jeda alami antar-ucapan (>= 0.65 detik) agar pemotongan tidak
    memutus kalimat di tengah jalan.
    """
    if not daftar_cue:
        return []

    terurut = sorted(daftar_cue, key=lambda c: c["start"])
    kalimat_list = []
    mulai_aktif = terurut[0]["start"]
    selesai_aktif = min(terurut[0]["end"], mulai_aktif + 5.0)
    kumpulan_teks = [terurut[0]["text"]]

    for i in range(1, len(terurut)):
        cue = terurut[i]
        jeda = cue["start"] - selesai_aktif
        selesai_cue_wajar = min(cue["end"], cue["start"] + 5.0)
        if i < len(terurut) - 1:
            selesai_cue_wajar = min(selesai_cue_wajar, terurut[i + 1]["start"] + 0.2)

        teks_sebelumnya = kumpulan_teks[-1]
        kata_awal_cue = (re.findall(r"[a-zA-Z0-9]+", cue["text"].lower()) or [""])[0]
        durasi_berjalan = selesai_aktif - mulai_aktif
        akhir_tanda_baca = teks_sebelumnya.endswith((".", "?", "!"))
        batas_wacana_id = durasi_berjalan >= 5.5 and kata_awal_cue in KATA_PEMBUKA_GAGASAN
        batas_klausa_alami = durasi_berjalan >= 7.5 and (
            teks_sebelumnya.endswith((",", ";", ":")) or jeda >= 0.30
        )

        if akhir_tanda_baca or jeda >= 0.55 or batas_wacana_id or batas_klausa_alami or durasi_berjalan >= 11.5:
            teks_utuh = " ".join(kumpulan_teks).strip()
            if teks_utuh:
                kalimat_list.append(
                    {
                        "start": mulai_aktif,
                        "end": max(mulai_aktif + 0.5, selesai_aktif),
                        "text": teks_utuh,
                        "pause_after": max(0.0, jeda),
                    }
                )
            mulai_aktif = cue["start"]
            kumpulan_teks = [cue["text"]]
        else:
            if cue["text"] != kumpulan_teks[-1]:
                kumpulan_teks.append(cue["text"])
        selesai_aktif = max(mulai_aktif + 0.5, selesai_cue_wajar)

    if kumpulan_teks:
        teks_utuh = " ".join(kumpulan_teks).strip()
        if teks_utuh:
            kalimat_list.append(
                {
                    "start": mulai_aktif,
                    "end": max(mulai_aktif + 0.5, selesai_aktif),
                    "text": teks_utuh,
                    "pause_after": 1.0,
                }
            )
    return kalimat_list


def _skor_heatmap_jendela(daftar_heatmap: list[dict], mulai: float, selesai: float) -> float:
    if not daftar_heatmap:
        return 0.0
    total_bobot = 0.0
    akumulasi = 0.0
    puncak_lokal = 0.0
    puncak_di_zona_inti = False

    for item in daftar_heatmap:
        hm_awal = float(item.get("start_time", 0.0))
        hm_akhir = float(item.get("end_time", hm_awal + 5.0))
        nilai = max(0.0, min(1.0, float(item.get("value", 0.0))))
        irisan = min(selesai, hm_akhir) - max(mulai, hm_awal)
        if irisan > 0:
            akumulasi += nilai * irisan
            total_bobot += irisan
            if nilai > puncak_lokal:
                puncak_lokal = nilai
                tengah_hm = (hm_awal + hm_akhir) / 2.0
                puncak_di_zona_inti = (mulai + 3.0) <= tengah_hm <= (selesai - 5.0)

    if total_bobot <= 0:
        return 0.0
    rata_rata = akumulasi / total_bobot
    bonus_posisi = 0.08 if puncak_di_zona_inti else 0.0
    return min(1.0, 0.50 * puncak_lokal + 0.42 * rata_rata + bonus_posisi)


def _skor_transkrip_viral_jendela(kalimat_list: list[dict], mulai: float, selesai: float) -> float:
    if not kalimat_list:
        return 0.0

    kalimat_dalam = [k for k in kalimat_list if k["end"] > mulai + 0.3 and k["start"] < selesai - 0.3]
    if not kalimat_dalam:
        return 0.0

    teks_pembuka = " ".join(
        k["text"].lower() for k in kalimat_dalam if k["start"] <= mulai + 10.0
    )
    teks_penuh = " ".join(k["text"].lower() for k in kalimat_dalam)
    daftar_kata = re.findall(r"[a-zA-Z0-9]+", teks_penuh)
    jumlah_kata = len(daftar_kata)
    if jumlah_kata < 12:
        return 0.1

    # 1. Kekuatan Hook di 10 detik awal
    skor_hook = 0.0
    for kata in KATA_HOOK:
        if kata in teks_pembuka:
            skor_hook += 0.22
    if "?" in teks_pembuka or "!" in teks_pembuka:
        skor_hook += 0.20
    if re.search(r"\b\d+\b", teks_pembuka):
        skor_hook += 0.15
    skor_hook = min(1.0, skor_hook)

    # 2. Kepadatan Insight & Nilai Rangkuman
    hitung_insight = sum(1 for kata in KATA_INSIGHT_RANGKUMAN if kata in teks_penuh)
    skor_insight_kata = min(1.0, hitung_insight * 0.18)
    kata_per_detik = jumlah_kata / float(max(1.0, selesai - mulai))
    # Kecepatan bicara informatif ideal: 2.0 - 3.8 kata/detik
    if 1.8 <= kata_per_detik <= 4.0:
        skor_kepadatan = 1.0
    elif kata_per_detik < 1.8:
        skor_kepadatan = max(0.2, kata_per_detik / 1.8)
    else:
        skor_kepadatan = max(0.4, 1.0 - ((kata_per_detik - 4.0) * 0.15))

    rasio_unik = len(set(daftar_kata)) / float(jumlah_kata)
    skor_rangkuman = 0.45 * skor_insight_kata + 0.35 * skor_kepadatan + 0.20 * min(1.0, rasio_unik * 1.4)

    # 3. Alur Hulu-ke-Hilir & Koherensi Topik
    kata_pembuka_list = re.findall(r"[a-zA-Z0-9]+", kalimat_dalam[0]["text"].lower())
    kata_penutup_list = re.findall(r"[a-zA-Z0-9]+", kalimat_dalam[-1]["text"].lower())
    kata_pertama = kata_pembuka_list[0] if kata_pembuka_list else ""
    kata_terakhir = kata_penutup_list[-1] if kata_penutup_list else ""
    teks_penutup = " ".join(k["text"].lower() for k in kalimat_dalam if k["end"] >= selesai - 10.0)

    bonus_hulu = 0.22 if kata_pertama in KATA_PEMBUKA_GAGASAN else 0.0
    penalti_hulu = 0.28 if kata_pertama in KATA_SAMBUNG_MENGGANTUNG else 0.0
    bonus_hilir = 0.22 if any(k in teks_penutup for k in KATA_PENUTUP_GAGASAN) else 0.0
    penalti_hilir = 0.24 if kata_terakhir in KATA_SAMBUNG_MENGGANTUNG else 0.0

    jeda_maks = 0.0
    for idx in range(1, len(kalimat_dalam)):
        jeda_antar = kalimat_dalam[idx]["start"] - kalimat_dalam[idx - 1]["end"]
        if jeda_antar > jeda_maks:
            jeda_maks = jeda_antar
    penalti_jeda = 0.35 if jeda_maks > 4.0 else (0.15 if jeda_maks > 2.5 else 0.0)
    penalti_promo = 0.40 if any(p in teks_penuh for p in KATA_SAMPAH_PROMO) else 0.0
    skor_koherensi = max(
        0.0,
        min(1.0, 0.75 + bonus_hulu + bonus_hilir - penalti_hulu - penalti_hilir - penalti_jeda - penalti_promo),
    )

    return min(1.0, 0.32 * skor_hook + 0.36 * skor_rangkuman + 0.32 * skor_koherensi)


def _pindai_puncak_energi_audio(path_ffmpeg: str, url_audio: str, durasi_total: int) -> float | None:
    """
    Fallback otomatis berbasis puncak energi audio (RMS mean_volume) menggunakan FFmpeg
    apabila video tidak memiliki heatmap Most Replayed maupun subtitle/transkrip.
    """
    if not path_ffmpeg or not url_audio or durasi_total <= DURASI_KLIP_WAJIB:
        return None

    batas_awal = max(5, int(durasi_total * 0.10))
    batas_akhir = max(batas_awal + 1, min(durasi_total - DURASI_KLIP_WAJIB, int(durasi_total * 0.80)))
    jumlah_sampel = 5
    langkah = max(1, (batas_akhir - batas_awal) // jumlah_sampel)
    titik_uji = [batas_awal + i * langkah for i in range(jumlah_sampel) if batas_awal + i * langkah <= durasi_total - DURASI_KLIP_WAJIB]

    terbaik_detik = None
    volume_tertinggi = -999.0

    for detik_uji in titik_uji[:5]:
        try:
            perintah = [
                path_ffmpeg,
                "-ss", str(detik_uji),
                "-t", "12",
                "-i", url_audio,
                "-vn",
                "-af", "volumedetect",
                "-f", "null",
                "-",
            ]
            hasil = subprocess.run(perintah, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=6)
            log_err = hasil.stderr.decode("utf-8", errors="ignore")
            cocok_mean = re.search(r"mean_volume:\s*([-\d\.]+)\s*dB", log_err)
            if cocok_mean:
                nilai_db = float(cocok_mean.group(1))
                if nilai_db > volume_tertinggi:
                    volume_tertinggi = nilai_db
                    terbaik_detik = float(detik_uji)
        except Exception:
            continue
    return terbaik_detik


def _skor_kerapian_batas_kalimat(kalimat_list: list[dict], mulai: float, selesai: float) -> float:
    """
    Menilai seberapa utuh jendela 40 detik dimulai tepat pada awal kalimat dan berakhir
    tepat setelah akhir kalimat (tanpa memotong gagasan di tengah jalan).
    """
    if not kalimat_list:
        return 0.5

    skor_awal = 0.3
    skor_akhir = 0.3
    kalimat_utuh_penuh = 0

    for k in kalimat_list:
        # Awal klip berimpit dengan awal kalimat
        if abs(k["start"] - mulai) <= 0.6:
            skor_awal = 1.0
        elif k["start"] < mulai - 0.4 and k["end"] > mulai + 0.4:
            # Memotong di tengah kalimat pembuka
            skor_awal = 0.0

        # Akhir klip tepat setelah kalimat selesai (dalam 3.5 detik terakhir jendela 40s)
        if (selesai - 3.5) <= k["end"] <= (selesai + 0.35):
            bonus_jeda = 0.15 if k.get("pause_after", 0.0) >= 0.55 else 0.0
            skor_akhir = max(skor_akhir, min(1.0, 0.85 + bonus_jeda))
        elif k["start"] < (selesai - 0.5) and k["end"] > (selesai + 0.6):
            # Memotong kalimat yang sedang berjalan di detik ke-40
            skor_akhir = min(skor_akhir, 0.1)

        if k["start"] >= (mulai - 0.3) and k["end"] <= (selesai + 0.35):
            kalimat_utuh_penuh += 1

    bonus_utuh = min(0.2, kalimat_utuh_penuh * 0.04)
    return min(1.0, 0.45 * skor_awal + 0.45 * skor_akhir + bonus_utuh)


KATA_CHAPTER_IKLAN = ("iklan", "sponsor", "endorse", "promo", "ads", "advert", "paid partnership")
FRASA_CTA_ENDORSE = (
    "disponsori", "kode promo", "voucher", "link di deskripsi", "cek deskripsi", "sponsored by",
    "use code", "promo code", "kode diskon", "link deskripsi", "brought to you by", "diskon spesial",
)
DURASI_MIN_SETELAH_ENDORSE = 35.0


def ambil_interval_terlarang_endorse(kode_video: str, chapters: list, kalimat_list: list[dict]) -> list[tuple[float, float]]:
    """Gabungkan interval endorse/sponsor dari SponsorBlock, chapters yt-dlp, dan kepadatan frasa CTA transkrip."""
    interval = []

    # 1. SponsorBlock (timeout 3s, abaikan jika error/404)
    try:
        kategori = urllib.parse.quote('["sponsor","selfpromo"]')
        url_sb = f"https://sponsor.ajay.app/api/skipSegments?videoID={kode_video}&categories={kategori}"
        for item in json.loads(_unduh_teks_url(url_sb, batas_detik=3)):
            s, e = item.get("segment", [None, None])[:2]
            if s is not None and e is not None and e > s:
                interval.append((float(s), float(e)))
    except Exception:
        pass

    # 2. Chapters YouTube yang judulnya bernuansa iklan/sponsor
    for ch in chapters or []:
        judul = str(ch.get("title") or "").lower()
        if any(k in judul for k in KATA_CHAPTER_IKLAN):
            s, e = ch.get("start_time"), ch.get("end_time")
            if s is not None and e is not None and e > s:
                interval.append((float(s), float(e)))

    # 3. Transkrip: klaster kalimat dengan >= 2 frasa CTA (hindari false positive 1 frasa)
    klaster = None
    for k in kalimat_list or []:
        jumlah = sum(1 for f in FRASA_CTA_ENDORSE if f in k["text"].lower())
        if jumlah == 0:
            continue
        if klaster and k["start"] - klaster[1] <= 20.0:
            klaster = [klaster[0], k["end"], klaster[2] + jumlah]
        else:
            if klaster and klaster[2] >= 2:
                interval.append((klaster[0], klaster[1] + 3.0))
            klaster = [k["start"], k["end"], jumlah]
    if klaster and klaster[2] >= 2:
        interval.append((klaster[0], klaster[1] + 3.0))

    interval.sort()
    gabungan = []
    for s, e in interval:
        if gabungan and s <= gabungan[-1][1]:
            gabungan[-1] = (gabungan[-1][0], max(gabungan[-1][1], e))
        else:
            gabungan.append((s, e))
    return gabungan


def _batas_akhir_bebas_endorse(mulai: float, interval: list, durasi_maks: float):
    """Kembalikan batas akhir maksimum klip bebas endorse, atau None jika kandidat tidak layak."""
    akhir_maks = mulai + durasi_maks
    for s, e in interval:
        if e <= mulai or s >= akhir_maks:
            continue
        if s <= mulai or (s - mulai) < DURASI_MIN_SETELAH_ENDORSE:
            return None
        return s
    return akhir_maks


def _ekstrak_kata_konten(teks: str) -> set[str]:
    kata = re.findall(r"[a-zA-Z0-9]{4,}", (teks or "").lower())
    return {k for k in kata if k not in STOPWORDS_TOPIK}


def cari_akhir_topik_pertama(
    kalimat_list: list[dict],
    mulai: float,
    durasi_total: int,
    durasi_min: int = DURASI_MIN_KLIP,
    durasi_max: int = DURASI_MAX_KLIP,
    batas_keras_maks: float | None = None,
) -> tuple[float, str]:
    """
    Mendeteksi titik akhir (hilir) yang tuntas:
    - Grace window +8 detik (maks 98s) khusus merampungkan kalimat terakhir yang sedang berjalan.
    - Prioritas akhir kalimat bertanda baca final (.!?), frasa kesimpulan, atau jeda >= 0.4s.
    - Mundur ke akhir kalimat utuh sebelumnya (>= 35s) bila batas atas jatuh di tengah kalimat.
    - Tambah audio tail +0.4s setelah kata terakhir agar penutup tidak tercekik.
    """
    batas_normal = min(float(durasi_total), mulai + float(durasi_max))
    batas_grace = min(float(durasi_total), mulai + float(durasi_max) + GRACE_PENUTUP_DETIK)
    if batas_keras_maks is not None:
        batas_normal = min(batas_normal, batas_keras_maks)
        batas_grace = min(batas_grace, batas_keras_maks)

    if not kalimat_list:
        return round(batas_normal, 2), "Fixed Max Window (No Transcript)"

    kalimat_dalam = [
        k for k in kalimat_list
        if k["end"] > (mulai + 0.5) and k["start"] < (batas_normal - 0.1)
    ]
    if not kalimat_dalam:
        return round(batas_normal, 2), "Fixed Max Window"

    kosa_inti = set()
    for idx_k, k in enumerate(kalimat_dalam):
        if k["start"] <= (mulai + 30.0) or idx_k < 4:
            kosa_inti.update(_ekstrak_kata_konten(k["text"]))

    kandidat_akhir = []
    kandidat_utuh_mundur = []

    for idx, k in enumerate(kalimat_dalam):
        durasi_k = k["end"] - mulai
        # Izinkan kalimat yang dimulai sebelum 90s selesai utuh di dalam grace window (+8s -> maks 98s)
        if durasi_k < DURASI_MIN_MUNDUR_UTUH or k["end"] > (batas_grace - 0.05):
            continue

        idx_penuh = next((j for j, item in enumerate(kalimat_list) if item is k), -1)
        k_berikut = (
            kalimat_list[idx_penuh + 1]
            if (idx_penuh != -1 and (idx_penuh + 1) < len(kalimat_list))
            else None
        )
        jeda_sesudah = (k_berikut["start"] - k["end"]) if k_berikut else max(1.0, k.get("pause_after", 1.0))

        teks_strip = k["text"].rstrip()
        teks_k_low = teks_strip.lower()
        kata_k = re.findall(r"[a-zA-Z0-9]+", teks_k_low)
        kata_akhir = kata_k[-1] if kata_k else ""

        tanda_baca_final = teks_strip.endswith((".", "!", "?"))
        punya_frasa_penutup = any(p in teks_k_low for p in KATA_PENUTUP_GAGASAN)
        jeda_hening_jelas = jeda_sesudah >= 0.40
        menggantung = kata_akhir in KATA_SAMBUNG_MENGGANTUNG

        # Hitung ekor audio +0.40s setelah kata terakhir tanpa menabrak awal kalimat berikutnya
        if k_berikut is not None:
            ekor_aman = min(PADDING_EKOR_AUDIO, max(0.12, jeda_sesudah - 0.05)) if jeda_sesudah > 0.12 else 0.08
            akhir_aman = min(batas_grace, k["end"] + ekor_aman, k_berikut["start"] - 0.03)
        else:
            akhir_aman = min(batas_grace, k["end"] + PADDING_EKOR_AUDIO)
        akhir_aman = max(mulai + DURASI_MIN_MUNDUR_UTUH, akhir_aman)

        apakah_kalimat_tuntas = (tanda_baca_final or jeda_hening_jelas or punya_frasa_penutup) and not menggantung
        if apakah_kalimat_tuntas:
            kandidat_utuh_mundur.append((akhir_aman, tanda_baca_final, jeda_sesudah, punya_frasa_penutup))

        # Evaluasi topic-shift utama pada rentang >= durasi_min (atau grace window kalimat berjalan)
        if durasi_k < (durasi_min - 1.5):
            continue

        skor_tutup = 0.0
        if tanda_baca_final:
            skor_tutup += 0.30
        if punya_frasa_penutup:
            skor_tutup += 0.32
        if jeda_hening_jelas:
            skor_tutup += 0.20
        if menggantung:
            skor_tutup -= 0.45

        skor_shift = 0.0
        if jeda_sesudah >= 1.2:
            skor_shift += 0.45
        elif jeda_sesudah >= 0.70:
            skor_shift += 0.28
        elif jeda_sesudah >= 0.40:
            skor_shift += 0.16

        if k_berikut is not None:
            teks_next_low = k_berikut["text"].lower()
            kata_next = re.findall(r"[a-zA-Z0-9]+", teks_next_low)
            kata_awal_next = kata_next[0] if kata_next else ""
            if "?" in teks_next_low or kata_awal_next in PENANDA_GESER_TOPIK:
                skor_shift += 0.34
            kosa_next = _ekstrak_kata_konten(teks_next_low)
            if len(kosa_inti) >= 5 and len(kosa_next) >= 3:
                sim = len(kosa_inti & kosa_next) / float(len(kosa_next))
                if sim <= 0.12:
                    skor_shift += 0.24

        skor_batas = skor_tutup + skor_shift
        dalam_grace = k["end"] > batas_normal
        kandidat_akhir.append((skor_batas, apakah_kalimat_tuntas, akhir_aman, dalam_grace))

    # 1. Berhenti lebih awal pada batas pergantian topik / kesimpulan yang tuntas
    kandidat_kuat = [it for it in kandidat_akhir if it[0] >= 0.62 and it[1] and not it[3]]
    if kandidat_kuat:
        terbaik = max(kandidat_kuat[:4], key=lambda it: it[0])
        return round(terbaik[2], 2), "Dynamic Topic-Shift Boundary"

    # 2. Jika kalimat terakhir dekat 90s menyeberang ke grace window (+8s) dan tuntas, selesaikan kalimatnya
    kandidat_grace_utuh = [it for it in kandidat_akhir if it[3] and it[1]]
    if kandidat_grace_utuh:
        # Ambil kalimat utuh pertama di grace window agar argumen selesai tanpa menyeret kalimat baru lagi
        return round(kandidat_grace_utuh[0][2], 2), "Grace Window Complete Sentence (+8s)"

    # 3. Mundurkan ke akhir kalimat utuh sebelumnya (>= 35s) daripada memotong di tengah kalimat/kata
    if kandidat_utuh_mundur:
        akhir_mundur = max(kandidat_utuh_mundur, key=lambda it: it[0])
        return round(akhir_mundur[0], 2), "Clean Sentence-End Rollback"

    if kandidat_akhir:
        kalimat_terakhir = max(kandidat_akhir, key=lambda it: it[2])
        return round(kalimat_terakhir[2], 2), "Sentence Boundary Fallback"

    return round(batas_normal, 2), "Max Window Fallback"


def pilih_segmen_viral(
    kode_video: str,
    durasi_total: int,
    judul_video: str,
    terjemahkan_id: bool,
    path_ffmpeg: str = "",
    format_waktu_fn=None,
) -> dict:
    durasi_maks = DURASI_MAX_KLIP
    durasi_min = DURASI_MIN_KLIP
    daftar_heatmap = []
    cues_mentah = []
    kode_bahasa_sub = ""
    kalimat_list = []
    chapters_video = []
    batas_usia_video = 0
    url_audio_fallback = ""

    try:
        opsi_info = {"quiet": True, "no_warnings": True, "skip_download": True, "socket_timeout": 12}
        with yt_dlp.YoutubeDL(opsi_info) as pengekstrak:
            info_ekstrak = pengekstrak.extract_info(f"https://www.youtube.com/watch?v={kode_video}", download=False)
            if info_ekstrak:
                durasi_meta = int(float(info_ekstrak.get("duration") or 0))
                if durasi_meta > 0:
                    durasi_total = durasi_meta
                batas_usia_video = int(float(info_ekstrak.get("age_limit") or 0))
                hm = info_ekstrak.get("heatmap")
                if isinstance(hm, list) and len(hm) > 0:
                    daftar_heatmap = hm
                chapters_video = info_ekstrak.get("chapters") or []
                cues_mentah, kode_bahasa_sub = _ambil_cue_transkrip_youtube(
                    info_ekstrak,
                    pengekstrak=pengekstrak,
                    minta_indonesia=terjemahkan_id,
                )
                if cues_mentah:
                    kalimat_list = susun_kalimat_utuh(cues_mentah)
                if not daftar_heatmap and not kalimat_list:
                    for fmt in info_ekstrak.get("formats") or []:
                        if fmt.get("acodec") != "none" and fmt.get("vcodec") == "none" and fmt.get("url"):
                            url_audio_fallback = fmt["url"]
                            break
    except Exception:
        pass

    try:
        interval_terlarang = ambil_interval_terlarang_endorse(kode_video, chapters_video, kalimat_list)
    except Exception:
        interval_terlarang = []

    # Jika durasi sumber <= 40 detik, gunakan durasi minimal 40 detik (atau durasi sumber)
    if durasi_total <= durasi_min:
        mulai_presisi = 0.0
        selesai_presisi = float(durasi_min)
        durasi_aktual = float(durasi_min)
        detik_mulai = 0
        detik_selesai = durasi_min
        sinyal_utama = f"Short Source ({durasi_min}s)"
        skor_akhir = 0.75
    else:
        durasi_evaluasi_awal = min(65, durasi_total)
        batas_maks_mulai = max(0.0, float(durasi_total - durasi_min))
        kandidat_set = set()
        for k in kalimat_list:
            if 0.0 <= k["start"] <= batas_maks_mulai:
                kandidat_set.add(round(max(0.0, k["start"] - 0.15), 2))

        if daftar_heatmap:
            hm_terurut = sorted(daftar_heatmap, key=lambda x: float(x.get("value", 0.0)), reverse=True)
            for puncak in hm_terurut[:6]:
                t_awal = float(puncak.get("start_time", 0.0))
                for geser in (-18.0, -10.0, -5.0, 0.0, 5.0):
                    kand = max(0.0, min(batas_maks_mulai, t_awal + geser))
                    kandidat_set.add(round(kand, 2))

        if not kandidat_set:
            langkah_grid = max(5.0, batas_maks_mulai / 24.0) if batas_maks_mulai > 0 else 5.0
            posisi = min(10.0, batas_maks_mulai)
            while posisi <= batas_maks_mulai:
                kandidat_set.add(round(posisi, 2))
                posisi += langkah_grid
            kandidat_set.add(0.0)

        punya_heatmap = len(daftar_heatmap) > 0
        punya_transkrip = len(kalimat_list) > 0
        alasan_batas = "Dynamic Topic Window"

        if punya_heatmap or punya_transkrip:
            terbaik_mulai = 0.0
            skor_tertinggi = -1.0

            for m_uji in sorted(kandidat_set):
                if _batas_akhir_bebas_endorse(m_uji, interval_terlarang, durasi_maks) is None:
                    continue  # overlap endorse/sponsor -> pindah ke kandidat bersih berikutnya
                s_uji = min(float(durasi_total), m_uji + durasi_evaluasi_awal)
                skor_hm = _skor_heatmap_jendela(daftar_heatmap, m_uji, s_uji) if punya_heatmap else 0.0
                skor_tr = _skor_transkrip_viral_jendela(kalimat_list, m_uji, s_uji) if punya_transkrip else 0.0
                skor_batas = _skor_kerapian_batas_kalimat(kalimat_list, m_uji, s_uji) if punya_transkrip else 0.5

                penalti_tepi = 0.0
                if durasi_total > 240:
                    if m_uji < durasi_total * 0.03 or s_uji > durasi_total * 0.96:
                        penalti_tepi = 0.10

                if punya_heatmap and punya_transkrip:
                    skor_total = (0.48 * skor_hm) + (0.32 * skor_tr) + (0.20 * skor_batas) - penalti_tepi
                elif punya_heatmap:
                    skor_total = skor_hm - penalti_tepi
                else:
                    skor_total = (0.72 * skor_tr) + (0.28 * skor_batas) - penalti_tepi

                if skor_total > skor_tertinggi:
                    skor_tertinggi = skor_total
                    terbaik_mulai = m_uji

            # Snap titik mulai ke awal kalimat utuh sekitar puncak viral
            if punya_transkrip:
                jendela_halus = [
                    max(0.0, min(batas_maks_mulai, k["start"] - 0.15))
                    for k in kalimat_list
                    if abs(k["start"] - terbaik_mulai) <= 10.0 and (k["start"] - 0.15) <= batas_maks_mulai
                ]
                for m_snap in jendela_halus:
                    if _batas_akhir_bebas_endorse(m_snap, interval_terlarang, durasi_maks) is None:
                        continue
                    s_snap = min(float(durasi_total), m_snap + durasi_evaluasi_awal)
                    skor_hm = _skor_heatmap_jendela(daftar_heatmap, m_snap, s_snap) if punya_heatmap else 0.0
                    skor_tr = _skor_transkrip_viral_jendela(kalimat_list, m_snap, s_snap)
                    skor_batas = _skor_kerapian_batas_kalimat(kalimat_list, m_snap, s_snap)
                    skor_gab = (
                        (0.42 * skor_hm + 0.30 * skor_tr + 0.28 * skor_batas)
                        if punya_heatmap
                        else (0.65 * skor_tr + 0.35 * skor_batas)
                    )
                    if skor_gab >= skor_tertinggi - 0.03 and skor_batas > _skor_kerapian_batas_kalimat(
                        kalimat_list, terbaik_mulai, min(float(durasi_total), terbaik_mulai + durasi_evaluasi_awal)
                    ):
                        terbaik_mulai = m_snap
                        skor_tertinggi = max(skor_tertinggi, skor_gab)

            if skor_tertinggi < 0 or _batas_akhir_bebas_endorse(terbaik_mulai, interval_terlarang, durasi_maks) is None:
                posisi_bersih = 0.0
                while posisi_bersih <= batas_maks_mulai:
                    if _batas_akhir_bebas_endorse(posisi_bersih, interval_terlarang, durasi_maks) is not None:
                        terbaik_mulai = posisi_bersih
                        break
                    posisi_bersih += 5.0
            mulai_presisi = round(max(0.0, min(batas_maks_mulai, terbaik_mulai)), 2)
            batas_endorse_awal = _batas_akhir_bebas_endorse(
                mulai_presisi, interval_terlarang, durasi_maks + GRACE_PENUTUP_DETIK
            )
            # Deteksi akhir topik pertama secara dinamis (termasuk grace window +8s maks 98s & rollback >=35s)
            selesai_presisi, alasan_batas = cari_akhir_topik_pertama(
                kalimat_list=kalimat_list,
                mulai=mulai_presisi,
                durasi_total=durasi_total,
                durasi_min=durasi_min,
                durasi_max=durasi_maks,
                batas_keras_maks=batas_endorse_awal,
            )
            skor_akhir = round(max(0.1, min(0.99, skor_tertinggi)), 2)
            if punya_heatmap and punya_transkrip:
                sinyal_utama = f"Heatmap + Viral Transcript ({alasan_batas})"
            elif punya_heatmap:
                sinyal_utama = "YouTube Most Replayed Heatmap"
            else:
                sinyal_utama = f"Viral Transcript ({alasan_batas})"
        else:
            detik_audio = _pindai_puncak_energi_audio(path_ffmpeg, url_audio_fallback, durasi_total)
            if detik_audio is not None:
                mulai_presisi = round(max(0.0, min(batas_maks_mulai, detik_audio)), 2)
                sinyal_utama = "Audio Energy Peak Fallback"
                skor_akhir = 0.72
            else:
                # Fallback aman di sekitar 20% durasi video
                mulai_presisi = float(min(int(batas_maks_mulai), max(0, int(durasi_total * 0.20))))
                sinyal_utama = "Safe 20% Duration Fallback"
                skor_akhir = 0.65
            selesai_presisi = round(min(float(durasi_total), mulai_presisi + 60.0), 2)

        # Hard-stop: potong di akhir kalimat sebelum interval endorse pertama (+0.4s tail aman)
        lantai_durasi = DURASI_MIN_MUNDUR_UTUH
        batas_maks_final = float(DURASI_MAKS_DENGAN_GRACE)
        batas_endorse = _batas_akhir_bebas_endorse(mulai_presisi, interval_terlarang, batas_maks_final)
        if batas_endorse is not None and selesai_presisi > batas_endorse:
            akhir_kalimat = [
                k["end"] for k in kalimat_list
                if mulai_presisi + DURASI_MIN_SETELAH_ENDORSE <= k["end"] <= batas_endorse
            ]
            selesai_presisi = (
                min(max(akhir_kalimat) + PADDING_EKOR_AUDIO, batas_endorse - 0.03)
                if akhir_kalimat
                else batas_endorse - 0.1
            )
            sinyal_utama += " + Anti-Endorse Hard-Stop"
        durasi_aktual = round(max(lantai_durasi, min(batas_maks_final, selesai_presisi - mulai_presisi)), 2)
        detik_mulai = int(round(mulai_presisi))
        detik_selesai = detik_mulai + int(round(durasi_aktual))

    durasi_bulat = int(round(durasi_aktual))
    fmt_fn = format_waktu_fn or (lambda d: f"{int(d)//60:02d}:{int(d)%60:02d}")
    label_rentang = f"{fmt_fn(detik_mulai)} - {fmt_fn(detik_selesai)} ({durasi_bulat} Detik)"

    subtitle_cues = susun_cue_subtitle_klip(
        daftar_cue_mentah=cues_mentah,
        mulai_klip=mulai_presisi,
        durasi_klip=durasi_aktual,
        terjemahkan_id=terjemahkan_id,
        kode_bahasa_sumber=kode_bahasa_sub,
    )

    if subtitle_cues:
        ringkasan_teks = " ".join(c["text"] for c in subtitle_cues).strip()
    else:
        kalimat_terpilih = [
            k["text"]
            for k in kalimat_list
            if k["end"] > mulai_presisi and k["start"] < (mulai_presisi + durasi_aktual - 0.4)
        ]
        if kalimat_terpilih:
            teks_inti = " ".join(kalimat_terpilih).strip()
            ringkasan_teks = terjemahkan_teks_ke_indonesia(teks_inti) if terjemahkan_id else teks_inti
        elif terjemahkan_id:
            ringkasan_teks = (
                f"Segmen diambil pada rentang {fmt_fn(detik_mulai)} - {fmt_fn(detik_selesai)} "
                f"({durasi_bulat} detik, sumber: {sinyal_utama}) pada video \"{judul_video}\"."
            )
        else:
            ringkasan_teks = (
                f"Potongan klip diambil dari menit {fmt_fn(detik_mulai)} sampai {fmt_fn(detik_selesai)} "
                f"({durasi_bulat} detik, sumber: {sinyal_utama}) pada video \"{judul_video}\"."
            )

    return {
        "start_sec": detik_mulai,
        "exact_start_sec": mulai_presisi,
        "end_sec": detik_selesai,
        "clip_duration": durasi_bulat,
        "exact_clip_duration": durasi_aktual,
        "source_duration": durasi_total,
        "timestamp_str": label_rentang,
        "transcript": ringkasan_teks,
        "subtitle_cues": subtitle_cues,
        "subtitle_source_lang": kode_bahasa_sub,
        "age_limit": batas_usia_video,
        "viral_score": skor_akhir,
        "signal_source": sinyal_utama,
    }


pilih_segmen_viral_40_detik = pilih_segmen_viral
