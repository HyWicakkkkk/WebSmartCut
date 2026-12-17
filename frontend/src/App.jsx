import React, { useState, useEffect } from 'react';
import {
  Scissors,
  LayoutDashboard,
  Film,
  Users,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Download,
  Trash2,
  Search,
  PanelLeftClose,
  PanelLeftOpen,
  ChevronDown,
  LogOut,
  ExternalLink,
  Play,
  Pause,
  Sparkles,
  Clock,
  ArrowUpRight,
  ArrowDownRight,
  SlidersHorizontal,
  X,
  Shield,
  Wallet,
  Captions,
  Plus,
  RefreshCw,
  Copy,
  Layers,
  HardDrive,
  Video
} from 'lucide-react';

const ALAMAT_SERVER = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');

function ambilDeviceIdSmartCut() {
  try {
    let id = localStorage.getItem('smartcut_device_id');
    if (!id) {
      id = (crypto?.randomUUID ? crypto.randomUUID() : `dev-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`);
      localStorage.setItem('smartcut_device_id', id);
    }
    return id;
  } catch {
    return '';
  }
}

function Sparkline({ data = [30, 35, 32, 40, 38, 45, 42, 50, 48, 55], good = true }) {
  const min = Math.min(...data);
  const max = Math.max(...data);
  const points = data.map((v, i) => {
    const x = (i / (data.length - 1)) * 100;
    const y = 28 - ((v - min) / (max - min || 1)) * 22;
    return `${x},${y}`;
  });
  const line = points.join(' ');
  const area = `0,30 ${line} 100,30`;

  return (
    <svg viewBox="0 0 100 30" preserveAspectRatio="none" className="h-7 w-full" aria-hidden="true">
      <polygon points={area} className={good ? 'fill-[#004D3E]/10' : 'fill-rose-500/10'} />
      <polyline
        points={line}
        fill="none"
        strokeWidth="1.5"
        vectorEffect="non-scaling-stroke"
        strokeLinejoin="round"
        className={good ? 'stroke-[#004D3E]' : 'stroke-rose-500'}
      />
    </svg>
  );
}

export default function App() {
  const [tokenSesi, setTokenSesi] = useState(localStorage.getItem('smartcut_token') || '');
  const [dataPengguna, setDataPengguna] = useState(null);
  const [modeAkses, setModeAkses] = useState('login');

  const [namaLengkap, setNamaLengkap] = useState('');
  const [alamatEmail, setAlamatEmail] = useState('');
  const [kataSandi, setKataSandi] = useState('');
  const [sedangMemuatAkses, setSedangMemuatAkses] = useState(false);
  const [pesanAkses, setPesanAkses] = useState({ tipe: '', teks: '' });
  const [emailVerifikasiOtp, setEmailVerifikasiOtp] = useState('');
  const [kodeOtpInput, setKodeOtpInput] = useState('');
  const [hitungMundurOtp, setHitungMundurOtp] = useState(0);
  const [sedangKirimUlangOtp, setSedangKirimUlangOtp] = useState(false);
  const [emailBelumVerifikasiLogin, setEmailBelumVerifikasiLogin] = useState('');

  // Navigasi Tab Utama (ala v0)
  const [tabAktif, setTabAktif] = useState('studio'); // 'overview' | 'studio' | 'clips' | 'users'
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // State Clipper Studio
  const [tautanYoutube, setTautanYoutube] = useState('');
  const [sedangCekTautan, setSedangCekTautan] = useState(false);
  const [infoVideo, setInfoVideo] = useState(null);
  const [pesanGalatTautan, setPesanGalatTautan] = useState('');
  const [pakaiSubtitle, setPakaiSubtitle] = useState(false);
  const [terjemahIndonesia, setTerjemahIndonesia] = useState(false);
  const [gayaSubtitle, setGayaSubtitle] = useState('bold'); // 'clean' | 'bold' | 'karaoke'
  const [waktuMulai, setWaktuMulai] = useState(0);
  const [waktuSelesai, setWaktuSelesai] = useState(90);

  // State Pemrosesan Klip & Riwayat
  const [sedangMemproses, setSedangMemproses] = useState(false);
  const [klipAktif, setKlipAktif] = useState(null);
  const [daftarRiwayat, setDaftarRiwayat] = useState([]);
  const [sedangMemutar, setSedangMemutar] = useState(false);

  // State Modal Upgrade & Notifikasi
  const [tampilModalUpgrade, setTampilModalUpgrade] = useState(false);
  const [sedangUpgrade, setSedangUpgrade] = useState(false);
  const [notifikasiSingkat, setNotifikasiSingkat] = useState('');

  // State Admin Panel
  const [statistikAdmin, setStatistikAdmin] = useState({
    total_pengguna: 0,
    total_klip_dibuat: 0,
    pengguna_premium: 0,
    pengguna_free: 0,
    pengguna_aktif: 0,
    pengguna_banned: 0,
    total_transaksi_berhasil: 0,
    estimasi_pendapatan_idr: 0,
  });
  const [daftarPenggunaAdmin, setDaftarPenggunaAdmin] = useState([]);
  const [daftarTransaksiAdmin, setDaftarTransaksiAdmin] = useState([]);
  const [daftarKlipAdmin, setDaftarKlipAdmin] = useState([]);
  const [pengaturanSistem, setPengaturanSistem] = useState({ free_quota_limit: 2, premium_price_idr: 39000 });
  const [hargaPremiumBaru, setHargaPremiumBaru] = useState(39000);
  const [sedangSimpanHarga, setSedangSimpanHarga] = useState(false);
  const [kataKunciPengguna, setKataKunciPengguna] = useState('');
  const [filterRolePengguna, setFilterRolePengguna] = useState('');
  const [filterStatusAkun, setFilterStatusAkun] = useState('');
  const [filterStatusTransaksi, setFilterStatusTransaksi] = useState('');
  const [filterStatusKlipAdmin, setFilterStatusKlipAdmin] = useState('');
  const [sedangMemuatAdmin, setSedangMemuatAdmin] = useState(false);
  const [idAksiPengguna, setIdAksiPengguna] = useState(null);

  // State Kebijakan Kuota Terpusat (Revisi Asdos & UC-17)
  const [kuotaGlobalFree, setKuotaGlobalFree] = useState(2);
  const [sedangSimpanKuotaGlobal, setSedangSimpanKuotaGlobal] = useState(false);
  const [tampilModalKonfirmasiKuota, setTampilModalKonfirmasiKuota] = useState(false);

  // State Manajemen Penyimpanan Server (UC-15)
  const [infoStorageAdmin, setInfoStorageAdmin] = useState(null);
  const [sedangMemuatStorage, setSedangMemuatStorage] = useState(false);
  const [sedangBersihkanStorage, setSedangBersihkanStorage] = useState(false);
  const [batasHariPembersihan, setBatasHariPembersihan] = useState(30);
  const [bersihkanTempJuga, setBersihkanTempJuga] = useState(true);
  const [tampilModalKonfirmasiStorage, setTampilModalKonfirmasiStorage] = useState(false);

  // State Midtrans Snap Sandbox
  const [dataSnapMidtrans, setDataSnapMidtrans] = useState(null);
  const [metodeBayarSnap, setMetodeBayarSnap] = useState('QRIS');

  const tampilkanNotifikasi = (teks) => {
    setNotifikasiSingkat(teks);
    setTimeout(() => setNotifikasiSingkat(''), 3500);
  };

  const muatKonfigurasiPembayaran = async () => {
    try {
      const res = await fetch(`${ALAMAT_SERVER}/api/payment/config`);
      if (res.ok) {
        const data = await res.json();
        setPengaturanSistem((prev) => ({
          ...prev,
          premium_price_idr: data.premium_price_idr || prev.premium_price_idr,
          free_quota_limit: data.free_quota_limit ?? prev.free_quota_limit,
          client_key: data.client_key,
          mode: data.mode,
        }));
      }
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    if (tokenSesi) {
      muatProfilPengguna();
      muatRiwayatKlip();
      muatKonfigurasiPembayaran();
    }
  }, [tokenSesi]);

  useEffect(() => {
    if (tokenSesi && dataPengguna?.role === 'admin') {
      if (tabAktif === 'users' || tabAktif === 'overview') {
        muatStatistikAdmin();
        muatDaftarPenggunaAdmin(kataKunciPengguna, filterRolePengguna, filterStatusAkun);
        muatKuotaGlobalAdmin();
        muatPengaturanSistem();
      }
      if (tabAktif === 'transactions') {
        muatTransaksiAdmin(filterStatusTransaksi);
      }
      if (tabAktif === 'all_clips') {
        muatKlipAdmin(filterStatusKlipAdmin);
      }
      if (tabAktif === 'storage' || tabAktif === 'overview') {
        muatInfoStorageAdmin();
      }
    }
  }, [tokenSesi, dataPengguna?.role, tabAktif, kataKunciPengguna, filterRolePengguna, filterStatusAkun, filterStatusTransaksi, filterStatusKlipAdmin]);

  // Polling status video processing
  useEffect(() => {
    if (!klipAktif || klipAktif.status_process !== 'Processing') return;

    const pewaktu = setInterval(async () => {
      try {
        const respon = await fetch(`${ALAMAT_SERVER}/api/videos/${klipAktif.clip_id}`, {
          headers: { Authorization: `Bearer ${tokenSesi}` },
        });
        if (respon.ok) {
          const hasil = await respon.json();
          setKlipAktif(hasil);
          if (hasil.status_process !== 'Processing') {
            setSedangMemproses(false);
            muatProfilPengguna();
            muatRiwayatKlip();
            if (hasil.status_process === 'Completed') {
              tampilkanNotifikasi('Klip video 90 detik berhasil diproses & siap diunduh!');
            } else if (hasil.status_process === 'Failed') {
              const logGagal = (hasil.logs || []).find((l) => l.status === 'Failed' && l.error_message);
              const detailGagal = logGagal ? logGagal.error_message.slice(0, 140) : 'Gagal memproses klip video.';
              setPesanGalatTautan(detailGagal);
              tampilkanNotifikasi(detailGagal);
            }
          }
        }
      } catch (galat) {
        console.error(galat);
      }
    }, 1500);

    return () => clearInterval(pewaktu);
  }, [klipAktif, tokenSesi]);

  const muatProfilPengguna = async () => {
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/auth/me`, {
        headers: { Authorization: `Bearer ${tokenSesi}` },
      });
      if (respon.ok) {
        const hasil = await respon.json();
        setDataPengguna(hasil);
      } else {
        keluarAkun();
      }
    } catch (galat) {
      console.error(galat);
    }
  };

  const muatRiwayatKlip = async () => {
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/videos/my-clips`, {
        headers: { Authorization: `Bearer ${tokenSesi}` },
      });
      if (respon.ok) {
        const hasil = await respon.json();
        setDaftarRiwayat(hasil);
        if (!klipAktif && hasil.length > 0) {
          setKlipAktif(hasil[0]);
        }
      }
    } catch (galat) {
      console.error(galat);
    }
  };

  const muatTransaksiAdmin = async (status = '') => {
    try {
      const param = new URLSearchParams();
      if (status) param.set('status', status);
      const res = await fetch(`${ALAMAT_SERVER}/api/admin/transactions?${param.toString()}`, {
        headers: { Authorization: `Bearer ${tokenSesi}` },
      });
      if (res.ok) {
        const data = await res.json();
        setDaftarTransaksiAdmin(Array.isArray(data) ? data : []);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const muatKlipAdmin = async (status = '') => {
    try {
      const param = new URLSearchParams();
      if (status) param.set('status', status);
      const res = await fetch(`${ALAMAT_SERVER}/api/admin/clips?${param.toString()}`, {
        headers: { Authorization: `Bearer ${tokenSesi}` },
      });
      if (res.ok) {
        const data = await res.json();
        setDaftarKlipAdmin(Array.isArray(data) ? data : []);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const muatPengaturanSistem = async () => {
    try {
      const res = await fetch(`${ALAMAT_SERVER}/api/admin/config/settings`, {
        headers: { Authorization: `Bearer ${tokenSesi}` },
      });
      if (res.ok) {
        const data = await res.json();
        setPengaturanSistem(data);
        if (data.premium_price_idr) setHargaPremiumBaru(data.premium_price_idr);
        if (data.free_quota_limit) setKuotaGlobalFree(data.free_quota_limit);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const muatInfoStorageAdmin = async () => {
    setSedangMemuatStorage(true);
    try {
      const res = await fetch(`${ALAMAT_SERVER}/api/admin/storage/info`, {
        headers: { Authorization: `Bearer ${tokenSesi}` },
      });
      if (res.ok) {
        const data = await res.json();
        setInfoStorageAdmin(data);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setSedangMemuatStorage(false);
    }
  };

  const eksekusiBersihkanStorage = async () => {
    setSedangBersihkanStorage(true);
    try {
      const res = await fetch(`${ALAMAT_SERVER}/api/admin/storage/purge`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${tokenSesi}`,
        },
        body: JSON.stringify({
          days_old: parseInt(batasHariPembersihan) || 0,
          clean_temp: bersihkanTempJuga,
        }),
      });
      const data = await res.json();
      if (res.ok) {
        setTampilModalKonfirmasiStorage(false);
        tampilkanNotifikasi(data.message || 'Penyimpanan server berhasil dibersihkan');
        muatInfoStorageAdmin();
        muatKlipAdmin(filterStatusKlipAdmin);
      } else {
        tampilkanNotifikasi(data.detail || 'Gagal membersihkan penyimpanan server');
      }
    } catch (e) {
      console.error(e);
      tampilkanNotifikasi('Terjadi kesalahan jaringan');
    } finally {
      setSedangBersihkanStorage(false);
    }
  };

  const simpanHargaPremium = async () => {
    const hargaAngka = Number(hargaPremiumBaru);
    if (hargaPremiumBaru === '' || Number.isNaN(hargaAngka) || !Number.isInteger(hargaAngka) || hargaAngka < 1000) {
      tampilkanNotifikasi('Nominal harga tidak valid (minimal Rp 1.000)');
      return;
    }
    setSedangSimpanHarga(true);
    try {
      const res = await fetch(`${ALAMAT_SERVER}/api/admin/config/settings`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${tokenSesi}`,
        },
        body: JSON.stringify({ premium_price_idr: hargaAngka }),
      });
      const data = await res.json();
      if (res.ok) {
        tampilkanNotifikasi(`Harga Premium berhasil diubah menjadi Rp ${hargaAngka.toLocaleString('id-ID')}`);
        muatPengaturanSistem();
      } else {
        tampilkanNotifikasi(data.detail || 'Gagal menyimpan harga');
      }
    } catch (e) {
      tampilkanNotifikasi('Terjadi kesalahan jaringan');
    } finally {
      setSedangSimpanHarga(false);
    }
  };

  const muatStatistikAdmin = async () => {
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/admin/stats`, {
        headers: { Authorization: `Bearer ${tokenSesi}` },
      });
      if (respon.ok) {
        const hasil = await respon.json();
        setStatistikAdmin(hasil);
      }
    } catch (galat) {
      console.error(galat);
    }
  };

  const muatKuotaGlobalAdmin = async () => {
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/admin/config/free-quota`, {
        headers: { Authorization: `Bearer ${tokenSesi}` },
      });
      if (respon.ok) {
        const hasil = await respon.json();
        if (hasil.free_quota_limit !== undefined) {
          setKuotaGlobalFree(hasil.free_quota_limit);
        }
      }
    } catch (galat) {
      console.error(galat);
    }
  };

  const eksekusiTerapkanKuotaGlobal = async () => {
    const kuotaAngka = Number(kuotaGlobalFree);
    if (kuotaGlobalFree === '' || Number.isNaN(kuotaAngka) || !Number.isInteger(kuotaAngka) || kuotaAngka < 0) {
      setTampilModalKonfirmasiKuota(false);
      tampilkanNotifikasi('Nilai kuota harus berupa angka bulat positif.');
      return;
    }
    setSedangSimpanKuotaGlobal(true);
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/admin/config/free-quota`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${tokenSesi}`,
        },
        body: JSON.stringify({ free_quota_limit: kuotaAngka }),
      });
      const hasil = await respon.json();
      if (respon.ok) {
        tampilkanNotifikasi(hasil.message || `Batas kuota berhasil diatur menjadi ${kuotaAngka} klip.`);
        setTampilModalKonfirmasiKuota(false);
        muatDaftarPenggunaAdmin(kataKunciPengguna, filterRolePengguna, filterStatusAkun);
        muatStatistikAdmin();
        muatProfilPengguna();
      } else {
        tampilkanNotifikasi(hasil.detail || 'Gagal mengubah kuota global.');
      }
    } catch (galat) {
      console.error(galat);
      tampilkanNotifikasi('Terjadi kesalahan jaringan.');
    } finally {
      setSedangSimpanKuotaGlobal(false);
    }
  };

  const muatDaftarPenggunaAdmin = async (kataKunci = '', roleFilter = '', statusFilter = '') => {
    setSedangMemuatAdmin(true);
    try {
      const parameter = new URLSearchParams();
      if (kataKunci.trim()) parameter.set('q', kataKunci.trim());
      if (roleFilter) parameter.set('role', roleFilter);
      if (statusFilter) parameter.set('status', statusFilter);
      parameter.set('limit', '100');

      const respon = await fetch(`${ALAMAT_SERVER}/api/admin/users?${parameter.toString()}`, {
        headers: { Authorization: `Bearer ${tokenSesi}` },
      });
      if (respon.ok) {
        const hasil = await respon.json();
        setDaftarPenggunaAdmin(Array.isArray(hasil) ? hasil : []);
      }
    } catch (galat) {
      console.error(galat);
    } finally {
      setSedangMemuatAdmin(false);
    }
  };

  const ubahStatusLanggananPengguna = async (itemPengguna) => {
    const statusBaru = itemPengguna.account_status === 'Premium' ? 'Free' : 'Premium';
    setIdAksiPengguna(itemPengguna.user_id);
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/admin/users/${itemPengguna.user_id}/status`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${tokenSesi}`,
        },
        body: JSON.stringify({ account_status: statusBaru }),
      });
      const hasil = await respon.json();
      if (respon.ok) {
        tampilkanNotifikasi(`Status akun ${itemPengguna.nama} diubah ke ${statusBaru}.`);
        muatStatistikAdmin();
        muatDaftarPenggunaAdmin(kataKunciPengguna, filterRolePengguna, filterStatusAkun);
        if (itemPengguna.user_id === dataPengguna?.user_id) {
          muatProfilPengguna();
        }
      } else {
        tampilkanNotifikasi(hasil.detail || 'Gagal mengubah status akun.');
      }
    } catch (galat) {
      tampilkanNotifikasi('Gagal menghubungi server.');
    } finally {
      setIdAksiPengguna(null);
    }
  };

  const ubahStatusAktifPengguna = async (itemPengguna) => {
    const aktifBaru = Number(itemPengguna.is_active) === 1 ? 0 : 1;
    setIdAksiPengguna(itemPengguna.user_id);
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/admin/users/${itemPengguna.user_id}/status`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${tokenSesi}`,
        },
        body: JSON.stringify({ is_active: aktifBaru }),
      });
      const hasil = await respon.json();
      if (respon.ok) {
        tampilkanNotifikasi(
          aktifBaru === 1
            ? `Akun ${itemPengguna.nama} diaktifkan kembali.`
            : `Akun ${itemPengguna.nama} dinonaktifkan (Banned).`
        );
        muatStatistikAdmin();
        muatDaftarPenggunaAdmin(kataKunciPengguna, filterRolePengguna, filterStatusAkun);
      } else {
        tampilkanNotifikasi(hasil.detail || 'Gagal memperbarui status akses akun.');
      }
    } catch (galat) {
      tampilkanNotifikasi('Gagal menghubungi server.');
    } finally {
      setIdAksiPengguna(null);
    }
  };

  const hapusAkunPengguna = async (itemPengguna) => {
    if (!window.confirm(`Hapus permanen akun "${itemPengguna.nama}" (${itemPengguna.email})?`)) {
      return;
    }
    setIdAksiPengguna(itemPengguna.user_id);
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/admin/users/${itemPengguna.user_id}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${tokenSesi}` },
      });
      const hasil = await respon.json();
      if (respon.ok) {
        tampilkanNotifikasi(hasil.message || 'Akun pengguna berhasil dihapus.');
        muatStatistikAdmin();
        muatDaftarPenggunaAdmin(kataKunciPengguna, filterRolePengguna, filterStatusAkun);
      } else {
        tampilkanNotifikasi(hasil.detail || 'Gagal menghapus pengguna.');
      }
    } catch (galat) {
      tampilkanNotifikasi('Gagal menghubungi server.');
    } finally {
      setIdAksiPengguna(null);
    }
  };

  useEffect(() => {
    if (hitungMundurOtp <= 0) return undefined;
    const timerOtp = setInterval(() => {
      setHitungMundurOtp((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timerOtp);
  }, [hitungMundurOtp]);

  const kirimFormAkses = async (e) => {
    e.preventDefault();
    setSedangMemuatAkses(true);
    setPesanAkses({ tipe: '', teks: '' });
    setEmailBelumVerifikasiLogin('');

    const jalurEndpoint = modeAkses === 'register' ? '/api/auth/register' : '/api/auth/login';
    const muatanKirim =
      modeAkses === 'register'
        ? { nama: namaLengkap, email: alamatEmail, password: kataSandi }
        : { email: alamatEmail, password: kataSandi };

    try {
      const respon = await fetch(`${ALAMAT_SERVER}${jalurEndpoint}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Device-Id': ambilDeviceIdSmartCut(),
        },
        body: JSON.stringify(muatanKirim),
      });
      const hasil = await respon.json();

      if (!respon.ok) {
        setPesanAkses({ tipe: 'error', teks: hasil.detail || 'Terjadi kesalahan.' });
        if (hasil.requires_verification) {
          const targetEmail = (hasil.email || alamatEmail || '').trim().toLowerCase();
          if (modeAkses === 'register') {
            setEmailVerifikasiOtp(targetEmail);
            setKodeOtpInput('');
            setModeAkses('verify-otp');
          } else {
            setEmailBelumVerifikasiLogin(targetEmail);
          }
        }
      } else if (hasil.requires_verification || !hasil.access_token) {
        const targetEmail = (hasil.email || alamatEmail || '').trim().toLowerCase();
        setEmailVerifikasiOtp(targetEmail);
        setKodeOtpInput('');
        setHitungMundurOtp(Number(hasil.cooldown_seconds) || 60);
        setModeAkses('verify-otp');
        setPesanAkses({
          tipe: 'success',
          teks: hasil.message || 'Kode OTP 6 digit telah dikirim ke email Anda (berlaku 5 menit).',
        });
      } else {
        localStorage.setItem('smartcut_token', hasil.access_token);
        setTokenSesi(hasil.access_token);
        setDataPengguna(hasil.user);
      }
    } catch (galat) {
      setPesanAkses({
        tipe: 'error',
        teks: 'Tidak dapat terhubung ke server backend (port 8000).',
      });
    } finally {
      setSedangMemuatAkses(false);
    }
  };

  const kirimVerifikasiOtp = async (e) => {
    e.preventDefault();
    const kodeBersih = kodeOtpInput.replace(/\D/g, '').slice(0, 6);
    if (kodeBersih.length !== 6) {
      setPesanAkses({ tipe: 'error', teks: 'Masukkan kode OTP 6 digit angka secara lengkap.' });
      return;
    }
    setSedangMemuatAkses(true);
    setPesanAkses({ tipe: '', teks: '' });
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/auth/verify-otp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: emailVerifikasiOtp, otp: kodeBersih }),
      });
      const hasil = await respon.json();
      if (!respon.ok) {
        setPesanAkses({ tipe: 'error', teks: hasil.detail || 'Gagal memverifikasi kode OTP.' });
      } else {
        localStorage.setItem('smartcut_token', hasil.access_token);
        setTokenSesi(hasil.access_token);
        setDataPengguna(hasil.user);
        setKodeOtpInput('');
        setEmailVerifikasiOtp('');
      }
    } catch (galat) {
      setPesanAkses({ tipe: 'error', teks: 'Tidak dapat terhubung ke server backend (port 8000).' });
    } finally {
      setSedangMemuatAkses(false);
    }
  };

  const kirimUlangKodeOtp = async (emailTargetOverride = '') => {
    const emailTujuan = (emailTargetOverride || emailVerifikasiOtp || alamatEmail || '').trim().toLowerCase();
    if (!emailTujuan) {
      setPesanAkses({ tipe: 'error', teks: 'Alamat email verifikasi tidak ditemukan.' });
      return;
    }
    setSedangKirimUlangOtp(true);
    setPesanAkses({ tipe: '', teks: '' });
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/auth/resend-otp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: emailTujuan }),
      });
      const hasil = await respon.json();
      if (respon.status === 429) {
        if (hasil.retry_after_seconds) {
          setHitungMundurOtp(Number(hasil.retry_after_seconds));
        }
        setPesanAkses({ tipe: 'error', teks: hasil.detail || 'Tunggu sebentar sebelum mengirim ulang OTP.' });
      } else if (!respon.ok) {
        setPesanAkses({ tipe: 'error', teks: hasil.detail || 'Gagal mengirim ulang kode OTP.' });
      } else {
        setHitungMundurOtp(Number(hasil.cooldown_seconds) || 60);
        setPesanAkses({
          tipe: 'success',
          teks: hasil.message || 'Kode OTP 6 digit baru telah dikirim ke email Anda.',
        });
      }
    } catch (galat) {
      setPesanAkses({ tipe: 'error', teks: 'Gagal menghubungi server saat mengirim ulang OTP.' });
    } finally {
      setSedangKirimUlangOtp(false);
    }
  };

  const bukaHalamanVerifikasiDariLogin = async () => {
    const targetEmail = (emailBelumVerifikasiLogin || alamatEmail || '').trim().toLowerCase();
    if (!targetEmail) return;
    setEmailVerifikasiOtp(targetEmail);
    setKodeOtpInput('');
    setEmailBelumVerifikasiLogin('');
    setModeAkses('verify-otp');
    await kirimUlangKodeOtp(targetEmail);
  };

  const keluarAkun = () => {
    localStorage.removeItem('smartcut_token');
    setTokenSesi('');
    setDataPengguna(null);
    setInfoVideo(null);
    setKlipAktif(null);
    setDaftarRiwayat([]);
    setTabAktif('studio');
  };

  const periksaTautanYoutube = async (nilaiInput) => {
    setTautanYoutube(nilaiInput);
    setPesanGalatTautan('');
    if (!nilaiInput.trim()) {
      setInfoVideo(null);
      return;
    }

    setSedangCekTautan(true);
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/videos/validate-url`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${tokenSesi}`,
        },
        body: JSON.stringify({ youtube_url: nilaiInput }),
      });
      const hasil = await respon.json();
      if (!respon.ok) {
        setInfoVideo(null);
        setPesanGalatTautan(hasil.detail || 'URL YouTube tidak valid.');
      } else {
        setInfoVideo(hasil);
        setPesanGalatTautan('');
      }
    } catch (galat) {
      setPesanGalatTautan('Gagal memeriksa URL YouTube.');
    } finally {
      setSedangCekTautan(false);
    }
  };

  const mulaiPotongKlip = async () => {
    if (!tautanYoutube.trim()) {
      setPesanGalatTautan('Masukkan tautan URL YouTube terlebih dahulu.');
      return;
    }

    if (dataPengguna?.account_status === 'Free' && dataPengguna?.sisa_kuota <= 0) {
      setTampilModalUpgrade(true);
      return;
    }

    setSedangMemproses(true);
    setPesanGalatTautan('');
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/videos/create-clip`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${tokenSesi}`,
        },
        body: JSON.stringify({
          youtube_url: tautanYoutube,
          add_subtitle: dataPengguna?.account_status !== 'Free' && pakaiSubtitle,
          translate_id: dataPengguna?.account_status !== 'Free' && pakaiSubtitle && terjemahIndonesia,
          aspect_ratio: '9:16',
          subtitle_style: gayaSubtitle,
        }),
      });
      const hasil = await respon.json();
      if (respon.status === 402) {
        setSedangMemproses(false);
        setTampilModalUpgrade(true);
        return;
      }
      if (!respon.ok) {
        setSedangMemproses(false);
        setPesanGalatTautan(hasil.detail || 'Gagal memproses video.');
        return;
      }

      setKlipAktif(hasil);
      muatProfilPengguna();
      muatRiwayatKlip();
      tampilkanNotifikasi('Pemrosesan klip video telah dimulai...');
    } catch (galat) {
      setSedangMemproses(false);
      setPesanGalatTautan('Gagal menghubungi server backend.');
    }
  };

  const prosesUpgradePremium = async (metodeOverride) => {
    const metodeTarget = typeof metodeOverride === 'string' ? metodeOverride : metodeBayarSnap;
    setSedangUpgrade(true);
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/transactions/create-snap`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${tokenSesi}`,
        },
        body: JSON.stringify({ payment_type: metodeTarget }),
      });
      const hasil = await respon.json();
      if (respon.ok) {
        const validQr = metodeTarget === 'QRIS' && hasil.is_official_qr && hasil.qr_image_url;
        const validVa = metodeTarget !== 'QRIS' && hasil.is_official_va && hasil.va_number;
        if (!validQr && !validVa) {
          tampilkanNotifikasi(
            hasil.midtrans_error
              ? `Gagal terhubung ke Midtrans: ${hasil.midtrans_error}`
              : 'Gagal membuat kode pembayaran Midtrans. Pastikan koneksi internet server aktif.'
          );
          return;
        }
        setDataSnapMidtrans(hasil);
      } else {
        tampilkanNotifikasi(hasil.detail || 'Gagal membuat transaksi Midtrans');
      }
    } catch (galat) {
      console.error(galat);
      tampilkanNotifikasi('Gagal menghubungi gateway pembayaran');
    } finally {
      setSedangUpgrade(false);
    }
  };

  const gantiTabPembayaranModal = (metodeBaru) => {
    if (metodeBaru === metodeBayarSnap || sedangUpgrade) return;
    setMetodeBayarSnap(metodeBaru);
    if (metodeBaru === 'QRIS' && !dataSnapMidtrans?.qr_image_url) {
      prosesUpgradePremium('QRIS');
    } else if (metodeBaru !== 'QRIS' && !dataSnapMidtrans?.va_number) {
      prosesUpgradePremium('BCA Virtual Account');
    }
  };

  const cekStatusMidtrans = async (orderId, senyap = false) => {
    if (!orderId) return;
    if (!senyap) setSedangUpgrade(true);
    try {
      const respon = await fetch(`${ALAMAT_SERVER}/api/transactions/check-status`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${tokenSesi}`,
        },
        body: JSON.stringify({ order_id: orderId }),
      });
      const hasil = await respon.json();
      if (respon.ok) {
        if (hasil.payment_status === 'success' || hasil.payment_status === 'settlement') {
          setDataSnapMidtrans(null);
          setTampilModalUpgrade(false);
          muatProfilPengguna();
          if (dataPengguna?.role === 'admin') {
            muatTransaksiAdmin(filterStatusTransaksi);
            muatStatistikAdmin();
          }
          tampilkanNotifikasi(`Pembayaran berhasil diverifikasi! Akun aktif Premium (${hasil.order_id})`);
        } else if (!senyap) {
          tampilkanNotifikasi('Pembayaran belum diterima. Silakan selesaikan pembayaran terlebih dahulu.');
        }
      } else if (!senyap) {
        tampilkanNotifikasi(hasil.detail || 'Gagal mengecek status pembayaran');
      }
    } catch (galat) {
      if (!senyap) {
        console.error(galat);
        tampilkanNotifikasi('Gagal menghubungi server pembayaran');
      }
    } finally {
      if (!senyap) setSedangUpgrade(false);
    }
  };

  useEffect(() => {
    if (!tampilModalUpgrade || !dataSnapMidtrans?.order_id) return undefined;
    const intervalCek = setInterval(() => {
      cekStatusMidtrans(dataSnapMidtrans.order_id, true);
    }, 5000);
    return () => clearInterval(intervalCek);
  }, [tampilModalUpgrade, dataSnapMidtrans?.order_id]);

  const unduhGambarQr = async (orderId, imageUrl) => {
    if (!imageUrl) {
      tampilkanNotifikasi('Gambar QR belum tersedia');
      return;
    }
    const urlProxy = `${ALAMAT_SERVER}/api/transactions/qr-image?url=${encodeURIComponent(imageUrl)}&order_id=${encodeURIComponent(orderId || 'SmartCut')}`;
    try {
      const res = await fetch(urlProxy);
      if (res.ok) {
        const blob = await res.blob();
        const blobUrl = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = blobUrl;
        a.download = `QRIS-${orderId || 'SmartCut'}.png`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(blobUrl);
        tampilkanNotifikasi('QR Code QRIS berhasil diunduh (PNG)');
        return;
      }
    } catch (err) {
      console.error('Gagal mengunduh gambar QR:', err);
    }
    window.open(imageUrl, '_blank', 'noopener,noreferrer');
  };

  const formatDetik = (detik) => {
    const menit = Math.floor(detik / 60);
    const sisa = Math.floor(detik % 60);
    return `${String(menit).padStart(2, '0')}:${String(sisa).padStart(2, '0')}`;
  };

  const initials = (nama = 'User') =>
    nama
      .split(' ')
      .map((p) => p[0])
      .join('')
      .toUpperCase()
      .slice(0, 2);

  // =========================================================================
  // TAMPILAN LOGIN & REGISTER (CLEAN & MODERN VERCEL / LINEAR STYLE)
  // =========================================================================
  if (!tokenSesi || !dataPengguna) {
    return (
      <div className="min-h-screen bg-[#fafafa] flex flex-col justify-center items-center p-4">
        <div className="w-full max-w-sm">
          {/* Header Logo */}
          <div className="text-center mb-6">
            <div className="inline-flex items-center justify-center size-10 rounded-xl bg-[#004D3E] text-white shadow-sm mb-3">
              <Scissors className="size-5" />
            </div>
            <h1 className="font-heading text-xl font-bold tracking-tight text-zinc-900">
              SmartCut Studio
            </h1>
            <p className="text-xs text-zinc-500 mt-1">
              AI YouTube Video Clipper & Automated Shorts Studio
            </p>
          </div>

          {/* Card Form */}
          <div className="bg-white rounded-xl border border-zinc-200/80 p-6 shadow-sm">
            {modeAkses !== 'verify-otp' && (
              <div className="flex border-b border-zinc-100 mb-5">
                <button
                  type="button"
                  onClick={() => {
                    setModeAkses('login');
                    setPesanAkses({ tipe: '', teks: '' });
                    setEmailBelumVerifikasiLogin('');
                  }}
                  className={`flex-1 pb-2.5 text-xs font-semibold text-center transition-colors border-b-2 ${
                    modeAkses === 'login'
                      ? 'border-[#004D3E] text-[#004D3E]'
                      : 'border-transparent text-zinc-400 hover:text-zinc-700'
                  }`}
                >
                  Masuk
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setModeAkses('register');
                    setPesanAkses({ tipe: '', teks: '' });
                    setEmailBelumVerifikasiLogin('');
                  }}
                  className={`flex-1 pb-2.5 text-xs font-semibold text-center transition-colors border-b-2 ${
                    modeAkses === 'register'
                      ? 'border-[#004D3E] text-[#004D3E]'
                      : 'border-transparent text-zinc-400 hover:text-zinc-700'
                  }`}
                >
                  Daftar Akun
                </button>
              </div>
            )}

            {pesanAkses.teks && (
              <div
                className={`p-3 rounded-lg text-xs mb-4 space-y-2 ${
                  pesanAkses.tipe === 'error'
                    ? 'bg-rose-50 border border-rose-200 text-rose-700'
                    : 'bg-emerald-50 border border-emerald-200 text-emerald-800'
                }`}
              >
                <div className="flex items-start gap-2">
                  <AlertCircle className="size-4 shrink-0 mt-0.5" />
                  <span>{pesanAkses.teks}</span>
                </div>
                {modeAkses === 'login' && emailBelumVerifikasiLogin && (
                  <div className="pt-1 flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        setEmailVerifikasiOtp(emailBelumVerifikasiLogin);
                        setKodeOtpInput('');
                        setEmailBelumVerifikasiLogin('');
                        setPesanAkses({ tipe: '', teks: '' });
                        setModeAkses('verify-otp');
                      }}
                      className="px-2.5 py-1.5 rounded-md bg-[#004D3E] text-white text-[11px] font-semibold hover:bg-[#00382d] transition cursor-pointer"
                    >
                      Masukkan Kode OTP
                    </button>
                    <button
                      type="button"
                      onClick={bukaHalamanVerifikasiDariLogin}
                      disabled={sedangKirimUlangOtp}
                      className="px-2.5 py-1.5 rounded-md border border-rose-300 bg-white text-rose-700 text-[11px] font-semibold hover:bg-rose-100/50 transition cursor-pointer disabled:opacity-50"
                    >
                      Kirim Ulang OTP
                    </button>
                  </div>
                )}
              </div>
            )}

            {modeAkses === 'verify-otp' ? (
              <form onSubmit={kirimVerifikasiOtp} className="space-y-4">
                <div>
                  <h2 className="text-sm font-bold text-zinc-900">Verifikasi OTP 6 Digit</h2>
                  <p className="text-[11px] text-zinc-500 mt-1 leading-relaxed">
                    Masukkan kode 6 digit yang telah dikirimkan ke{' '}
                    <span className="font-semibold text-zinc-800">{emailVerifikasiOtp}</span>. Kode berlaku selama 5 menit (maksimal 5 percobaan).
                  </p>
                </div>

                <div>
                  <label className="block text-[11px] font-medium text-zinc-700 mb-1.5">
                    Kode Verifikasi OTP
                  </label>
                  <input
                    type="text"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    maxLength={6}
                    required
                    value={kodeOtpInput}
                    onChange={(e) => setKodeOtpInput(e.target.value.replace(/\D/g, '').slice(0, 6))}
                    placeholder="000000"
                    className="w-full px-3 py-2.5 text-center text-lg font-mono font-bold tracking-[0.4em] rounded-lg border border-zinc-200 bg-zinc-50/50 focus:bg-white focus:border-[#004D3E] focus:outline-none transition"
                  />
                </div>

                <button
                  type="submit"
                  disabled={sedangMemuatAkses || kodeOtpInput.length !== 6}
                  className="w-full py-2.5 rounded-lg bg-[#004D3E] hover:bg-[#00382d] text-white text-xs font-semibold shadow-xs transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
                >
                  {sedangMemuatAkses ? (
                    <>
                      <Loader2 className="size-3.5 animate-spin" />
                      <span>Memverifikasi...</span>
                    </>
                  ) : (
                    <span>Verifikasi OTP</span>
                  )}
                </button>

                <div className="pt-2 border-t border-zinc-100 flex items-center justify-between gap-2 text-[11px]">
                  <button
                    type="button"
                    onClick={() => kirimUlangKodeOtp()}
                    disabled={hitungMundurOtp > 0 || sedangKirimUlangOtp}
                    className="font-semibold text-[#004D3E] hover:underline disabled:text-zinc-400 disabled:no-underline cursor-pointer disabled:cursor-not-allowed"
                  >
                    {sedangKirimUlangOtp
                      ? 'Mengirim OTP...'
                      : hitungMundurOtp > 0
                      ? `Kirim Ulang OTP (${hitungMundurOtp}d)`
                      : 'Kirim Ulang OTP'}
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setModeAkses('login');
                      setKodeOtpInput('');
                      setPesanAkses({ tipe: '', teks: '' });
                    }}
                    className="text-zinc-500 hover:text-zinc-800 cursor-pointer"
                  >
                    Kembali ke Masuk
                  </button>
                </div>
              </form>
            ) : (
              <form onSubmit={kirimFormAkses} className="space-y-3.5">
                {modeAkses === 'register' && (
                  <div>
                    <label className="block text-[11px] font-medium text-zinc-700 mb-1">
                      Nama Lengkap
                    </label>
                    <input
                      type="text"
                      required
                      value={namaLengkap}
                      onChange={(e) => setNamaLengkap(e.target.value)}
                      placeholder="Contoh: Muhammad Rizky"
                      className="w-full px-3 py-2 text-xs rounded-lg border border-zinc-200 bg-zinc-50/50 focus:bg-white focus:border-[#004D3E] focus:outline-none transition"
                    />
                  </div>
                )}

                <div>
                  <label className="block text-[11px] font-medium text-zinc-700 mb-1">
                    Alamat Email
                  </label>
                  <input
                    type="email"
                    required
                    value={alamatEmail}
                    onChange={(e) => setAlamatEmail(e.target.value)}
                    placeholder="nama@gmail.com"
                    className="w-full px-3 py-2 text-xs rounded-lg border border-zinc-200 bg-zinc-50/50 focus:bg-white focus:border-[#004D3E] focus:outline-none transition"
                  />
                </div>

                <div>
                  <label className="block text-[11px] font-medium text-zinc-700 mb-1">
                    Kata Sandi
                  </label>
                  <input
                    type="password"
                    required
                    value={kataSandi}
                    onChange={(e) => setKataSandi(e.target.value)}
                    placeholder="Minimal 8 karakter"
                    className="w-full px-3 py-2 text-xs rounded-lg border border-zinc-200 bg-zinc-50/50 focus:bg-white focus:border-[#004D3E] focus:outline-none transition"
                  />
                </div>

                <button
                  type="submit"
                  disabled={sedangMemuatAkses}
                  className="w-full mt-2 py-2.5 rounded-lg bg-[#004D3E] hover:bg-[#00382d] text-white text-xs font-semibold shadow-xs transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
                >
                  {sedangMemuatAkses ? (
                    <>
                      <Loader2 className="size-3.5 animate-spin" />
                      <span>Memproses...</span>
                    </>
                  ) : (
                    <span>{modeAkses === 'login' ? 'Masuk ke Studio' : 'Daftar Sekarang'}</span>
                  )}
                </button>
              </form>
            )}
          </div>
        </div>
      </div>
    );
  }

  const apakahAdmin = dataPengguna.role === 'admin';
  const apakahFree = dataPengguna.account_status === 'Free';

  // =========================================================================
  // TAMPILAN UTAMA APLIKASI (APP SHELL ALA V0)
  // =========================================================================
  return (
    <div className="flex h-screen overflow-hidden bg-[#fafafa] text-zinc-900">
      {/* Toast Notification Banner */}
      {notifikasiSingkat && (
        <div className="fixed top-4 right-4 z-50 bg-zinc-900 text-white px-4 py-2.5 rounded-lg shadow-lg border border-zinc-800 flex items-center gap-2.5 text-xs animate-in fade-in slide-in-from-top-2">
          <CheckCircle2 className="size-4 text-emerald-400 shrink-0" />
          <span>{notifikasiSingkat}</span>
        </div>
      )}

      {/* MOBILE OVERLAY */}
      {mobileMenuOpen && (
        <div
          onClick={() => setMobileMenuOpen(false)}
          className="fixed inset-0 z-30 bg-zinc-950/40 md:hidden"
        />
      )}

      {/* SIDEBAR NAVIGATION (ALA V0) */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex flex-col border-r border-zinc-200/80 bg-white transition-[width,transform] duration-200 ease-out md:static md:translate-x-0 ${
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'
        } ${sidebarCollapsed ? 'md:w-16' : 'md:w-60'} w-60`}
      >
        {/* Brand Header */}
        <div className={`flex h-14 items-center border-b border-zinc-200/80 ${sidebarCollapsed ? 'justify-center px-0' : 'gap-2.5 px-3.5'}`}>
          <div className="flex size-7 shrink-0 items-center justify-center rounded-md bg-[#004D3E] text-white shadow-xs">
            <Scissors className="size-3.5" />
          </div>
          {!sidebarCollapsed && (
            <div className="min-w-0 flex-1">
              <p className="font-heading text-sm font-bold tracking-tight text-zinc-900">
                SmartCut
              </p>
              <p className="truncate text-[10px] text-zinc-400 font-medium">
                AI Video Studio · {apakahAdmin ? 'Admin' : apakahFree ? 'Free Tier' : 'Premium'}
              </p>
            </div>
          )}
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            className="md:hidden p-1 text-zinc-400 hover:text-zinc-700"
          >
            <X className="size-4" />
          </button>
        </div>

        {/* Navigation Sections */}
        <nav className="flex-1 overflow-y-auto px-2 py-3.5 space-y-4">
          {/* Section: WORKSPACE */}
          <div>
            {!sidebarCollapsed && (
              <p className="px-2 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                Workspace
              </p>
            )}
            <ul className="space-y-0.5">
              <li>
                <button
                  type="button"
                  onClick={() => {
                    setTabAktif('studio');
                    setMobileMenuOpen(false);
                  }}
                  className={`w-full flex items-center ${sidebarCollapsed ? 'justify-center px-0 py-2.5' : 'gap-2.5 px-2.5 py-2'} rounded-md text-[13px] font-medium transition-colors ${
                    tabAktif === 'studio'
                      ? 'bg-zinc-100 text-zinc-900 font-semibold'
                      : 'text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900'
                  }`}
                  title="Clipper Studio"
                >
                  <Scissors className={`size-4 shrink-0 ${tabAktif === 'studio' ? 'text-[#004D3E]' : 'text-zinc-500'}`} />
                  {!sidebarCollapsed && <span>Clipper Studio</span>}
                </button>
              </li>

              <li>
                <button
                  type="button"
                  onClick={() => {
                    setTabAktif('clips');
                    setMobileMenuOpen(false);
                  }}
                  className={`w-full flex items-center ${sidebarCollapsed ? 'justify-center px-0 py-2.5' : 'justify-between gap-2.5 px-2.5 py-2'} rounded-md text-[13px] font-medium transition-colors ${
                    tabAktif === 'clips'
                      ? 'bg-zinc-100 text-zinc-900 font-semibold'
                      : 'text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900'
                  }`}
                  title="Clip Library"
                >
                  <div className={`flex items-center ${sidebarCollapsed ? 'justify-center' : 'gap-2.5 min-w-0'}`}>
                    <Film className={`size-4 shrink-0 ${tabAktif === 'clips' ? 'text-[#004D3E]' : 'text-zinc-500'}`} />
                    {!sidebarCollapsed && <span className="truncate">Clip Library</span>}
                  </div>
                  {!sidebarCollapsed && daftarRiwayat.length > 0 && (
                    <span className="rounded border border-zinc-200 bg-zinc-50 px-1.5 font-mono text-[10px] tabular-nums text-zinc-500">
                      {daftarRiwayat.length}
                    </span>
                  )}
                </button>
              </li>

              {apakahAdmin && (
              <li>
                <button
                  type="button"
                  onClick={() => {
                    setTabAktif('overview');
                    setMobileMenuOpen(false);
                  }}
                  className={`w-full flex items-center ${sidebarCollapsed ? 'justify-center px-0 py-2.5' : 'gap-2.5 px-2.5 py-2'} rounded-md text-[13px] font-medium transition-colors ${
                    tabAktif === 'overview'
                      ? 'bg-zinc-100 text-zinc-900 font-semibold'
                      : 'text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900'
                  }`}
                  title="Overview Analytics"
                >
                  <LayoutDashboard className={`size-4 shrink-0 ${tabAktif === 'overview' ? 'text-[#004D3E]' : 'text-zinc-500'}`} />
                  {!sidebarCollapsed && <span>Overview</span>}
                </button>
              </li>
              )}
            </ul>
          </div>

          {/* Section: ADMIN (Jika akun admin) */}
          {apakahAdmin && (
            <div>
              {!sidebarCollapsed && (
                <p className="px-2 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                  Admin Panel
                </p>
              )}
              <ul className="space-y-0.5">
                <li>
                  <button
                    type="button"
                    onClick={() => {
                      setTabAktif('users');
                      setMobileMenuOpen(false);
                    }}
                    className={`w-full flex items-center ${sidebarCollapsed ? 'justify-center px-0 py-2.5' : 'justify-between gap-2.5 px-2.5 py-2'} rounded-md text-[13px] font-medium transition-colors ${
                      tabAktif === 'users'
                        ? 'bg-zinc-100 text-zinc-900 font-semibold'
                        : 'text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900'
                    }`}
                    title="User Management"
                  >
                    <div className={`flex items-center ${sidebarCollapsed ? 'justify-center' : 'gap-2.5 min-w-0'}`}>
                      <Users className={`size-4 shrink-0 ${tabAktif === 'users' ? 'text-[#004D3E]' : 'text-zinc-500'}`} />
                      {!sidebarCollapsed && <span className="truncate">User Management</span>}
                    </div>
                    {!sidebarCollapsed && daftarPenggunaAdmin.length > 0 && (
                      <span className="rounded border border-zinc-200 bg-zinc-50 px-1.5 font-mono text-[10px] tabular-nums text-zinc-500">
                        {daftarPenggunaAdmin.length}
                      </span>
                    )}
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => {
                      setTabAktif('transactions');
                      setMobileMenuOpen(false);
                    }}
                    className={`w-full flex items-center ${sidebarCollapsed ? 'justify-center px-0 py-2.5' : 'justify-between gap-2.5 px-2.5 py-2'} rounded-md text-[13px] font-medium transition-colors ${
                      tabAktif === 'transactions'
                        ? 'bg-zinc-100 text-zinc-900 font-semibold'
                        : 'text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900'
                    }`}
                    title="Transaksi Pembayaran (UC-13)"
                  >
                    <div className={`flex items-center ${sidebarCollapsed ? 'justify-center' : 'gap-2.5 min-w-0'}`}>
                      <Wallet className={`size-4 shrink-0 ${tabAktif === 'transactions' ? 'text-[#004D3E]' : 'text-zinc-500'}`} />
                      {!sidebarCollapsed && <span className="truncate">Transaksi Midtrans</span>}
                    </div>
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => {
                      setTabAktif('all_clips');
                      setMobileMenuOpen(false);
                    }}
                    className={`w-full flex items-center ${sidebarCollapsed ? 'justify-center px-0 py-2.5' : 'justify-between gap-2.5 px-2.5 py-2'} rounded-md text-[13px] font-medium transition-colors ${
                      tabAktif === 'all_clips'
                        ? 'bg-zinc-100 text-zinc-900 font-semibold'
                        : 'text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900'
                    }`}
                    title="Audit Klip Pengguna (UC-14)"
                  >
                    <div className={`flex items-center ${sidebarCollapsed ? 'justify-center' : 'gap-2.5 min-w-0'}`}>
                      <Layers className={`size-4 shrink-0 ${tabAktif === 'all_clips' ? 'text-[#004D3E]' : 'text-zinc-500'}`} />
                      {!sidebarCollapsed && <span className="truncate">Audit Klip User</span>}
                    </div>
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => {
                      setTabAktif('storage');
                      setMobileMenuOpen(false);
                    }}
                    className={`w-full flex items-center ${sidebarCollapsed ? 'justify-center px-0 py-2.5' : 'justify-between gap-2.5 px-2.5 py-2'} rounded-md text-[13px] font-medium transition-colors ${
                      tabAktif === 'storage'
                        ? 'bg-zinc-100 text-zinc-900 font-semibold'
                        : 'text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900'
                    }`}
                    title="Penyimpanan Server (UC-15)"
                  >
                    <div className={`flex items-center ${sidebarCollapsed ? 'justify-center' : 'gap-2.5 min-w-0'}`}>
                      <HardDrive className={`size-4 shrink-0 ${tabAktif === 'storage' ? 'text-[#004D3E]' : 'text-zinc-500'}`} />
                      {!sidebarCollapsed && <span className="truncate">Penyimpanan Server</span>}
                    </div>
                  </button>
                </li>
              </ul>
            </div>
          )}
        </nav>

        {/* Quota Progress Card (Khusus Free Tier) */}
        {!sidebarCollapsed && apakahFree && !apakahAdmin && (
          <div className="border-t border-zinc-200/80 p-3">
            <div className="rounded-lg border border-zinc-200 bg-zinc-50/70 p-3">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-zinc-700">Sisa Kuota Klip</span>
                <span className="font-mono text-zinc-500 font-semibold">
                  {dataPengguna.sisa_kuota} klip
                </span>
              </div>
              <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-zinc-200">
                <div
                  className="h-full rounded-full bg-[#004D3E]"
                  style={{
                    width: `${Math.min(100, (Number(dataPengguna.sisa_kuota) / Math.max(1, kuotaGlobalFree)) * 100)}%`,
                  }}
                />
              </div>
              <button
                type="button"
                onClick={() => setTampilModalUpgrade(true)}
                className="mt-2.5 w-full py-1 text-center rounded text-[11px] font-semibold text-[#004D3E] hover:bg-emerald-50 transition"
              >
                Upgrade ke Premium →
              </button>
              <p className="mt-1.5 text-[10px] leading-tight text-zinc-400">
                Akun Free berlaku 24 jam · Maks. video sumber 10 menit.
              </p>
            </div>
          </div>
        )}

        {/* User Profile Bar at Bottom */}
        <div className={`border-t border-zinc-200/80 ${sidebarCollapsed ? 'flex flex-col items-center gap-2 py-3 px-1' : 'flex items-center gap-2 p-2.5'}`}>
          {sidebarCollapsed ? (
            <>
              <button
                type="button"
                onClick={() => setSidebarCollapsed(false)}
                className="hidden md:flex size-8 shrink-0 items-center justify-center rounded-md text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700 transition"
                title="Perluas Sidebar"
              >
                <PanelLeftOpen className="size-4" />
              </button>
              <div
                className="flex size-8 shrink-0 items-center justify-center rounded-full bg-zinc-900 text-xs font-semibold text-white shadow-xs cursor-default"
                title={`${dataPengguna.nama} (${dataPengguna.email})`}
              >
                {initials(dataPengguna.nama)}
              </div>
              <button
                type="button"
                onClick={keluarAkun}
                title="Logout"
                className="size-8 shrink-0 flex items-center justify-center rounded-md text-zinc-400 hover:text-rose-600 hover:bg-rose-50 transition cursor-pointer"
              >
                <LogOut className="size-3.5" />
              </button>
            </>
          ) : (
            <>
              <div className="flex size-7 shrink-0 items-center justify-center rounded-full bg-zinc-900 text-[11px] font-semibold text-white">
                {initials(dataPengguna.nama)}
              </div>
              <div className="min-w-0 flex-1 leading-tight">
                <p className="truncate text-xs font-semibold text-zinc-900">{dataPengguna.nama}</p>
                <p className="truncate text-[10px] text-zinc-400 font-mono">{dataPengguna.email}</p>
              </div>
              <button
                type="button"
                onClick={keluarAkun}
                title="Logout"
                className="p-1.5 rounded text-zinc-400 hover:text-rose-600 hover:bg-rose-50 transition cursor-pointer"
              >
                <LogOut className="size-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setSidebarCollapsed(true)}
                className="hidden md:flex size-7 shrink-0 items-center justify-center rounded-md text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700 transition"
                title="Ciutkan Sidebar"
              >
                <PanelLeftClose className="size-3.5" />
              </button>
            </>
          )}
        </div>
      </aside>

      {/* MAIN CONTENT AREA */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Topbar Header */}
        <header className="flex h-14 items-center justify-between gap-3 border-b border-zinc-200/80 bg-white px-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="md:hidden p-1.5 rounded text-zinc-500 hover:bg-zinc-100"
            >
              <Scissors className="size-4" />
            </button>
            {sidebarCollapsed && (
              <button
                type="button"
                onClick={() => setSidebarCollapsed(false)}
                className="hidden md:flex p-1.5 rounded-md text-zinc-500 hover:bg-zinc-100 hover:text-zinc-800 transition"
                title="Perluas Sidebar"
              >
                <PanelLeftOpen className="size-4" />
              </button>
            )}
            <div className="flex items-center gap-1.5 text-xs text-zinc-500">
              <span className="font-medium text-zinc-400">SmartCut</span>
              <span>/</span>
              <span className="font-semibold text-zinc-900 capitalize">
                {tabAktif === 'studio'
                  ? 'Clipper Studio'
                  : tabAktif === 'clips'
                  ? 'Clip Library'
                  : tabAktif === 'users'
                  ? 'User Management'
                  : tabAktif === 'transactions'
                  ? 'Riwayat Transaksi (UC-13)'
                  : tabAktif === 'all_clips'
                  ? 'Audit Klip Pengguna (UC-14)'
                  : tabAktif === 'storage'
                  ? 'Penyimpanan Server (UC-15)'
                  : 'Overview'}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {/* Status Akun Pill */}
            <div className="hidden sm:flex items-center gap-2 rounded-full border border-zinc-200/80 bg-zinc-50 px-3 py-1 text-xs">
              <span className="text-zinc-500 text-[11px]">Akun:</span>
              <span className="font-semibold text-zinc-800 text-[11px]">
                {apakahAdmin ? 'Admin (Akses Penuh)' : apakahFree ? `Free (${dataPengguna.sisa_kuota} klip)` : 'Premium'}
              </span>
              {apakahFree && !apakahAdmin && (
                <button
                  type="button"
                  onClick={() => setTampilModalUpgrade(true)}
                  className="rounded-full bg-[#004D3E] px-2 py-0.5 text-[10px] font-semibold text-white hover:bg-[#00382d] transition"
                >
                  Upgrade
                </button>
              )}
            </div>

            {/* Quick Action: New Clip */}
            <button
              type="button"
              onClick={() => setTabAktif('studio')}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#004D3E] hover:bg-[#00382d] px-3 py-1.5 text-xs font-semibold text-white shadow-xs transition"
            >
              <Plus className="size-3.5" />
              <span>Klip Baru</span>
            </button>
          </div>
        </header>

        {/* CONTENT VIEWPORT */}
        <main className="flex-1 overflow-y-auto p-4 sm:p-6 bg-[#fafafa]">
          {/* ========================================================================= */}
          {/* TAB 1: CLIPPER STUDIO                                                     */}
          {/* ========================================================================= */}
          {tabAktif === 'studio' && (
            <div className="max-w-6xl mx-auto space-y-5">
              {/* Top Banner / URL Input */}
              <div className="rounded-xl border border-zinc-200/80 bg-white p-4 sm:p-5 shadow-xs">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-3">
                  <div>
                    <h2 className="font-heading text-base font-bold text-zinc-900">
                      Studio Pemotong Klip Video
                    </h2>
                    <p className="text-xs text-zinc-500 mt-0.5">
                      Tempel tautan video YouTube untuk diproses secara otomatis dengan AI dan subtitle.
                    </p>
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row items-center gap-2.5">
                  <div className="relative flex-1 w-full">
                    <input
                      type="text"
                      value={tautanYoutube}
                      onChange={(e) => periksaTautanYoutube(e.target.value)}
                      placeholder="https://www.youtube.com/watch?v=..."
                      className="w-full pl-3.5 pr-10 py-2.5 rounded-lg border border-zinc-200 bg-zinc-50/50 text-xs text-zinc-900 placeholder:text-zinc-400 focus:bg-white focus:border-[#004D3E] focus:outline-none transition font-mono"
                    />
                    {sedangCekTautan && (
                      <Loader2 className="absolute right-3 top-3 size-4 animate-spin text-zinc-400" />
                    )}
                  </div>

                  <button
                    type="button"
                    onClick={mulaiPotongKlip}
                    disabled={sedangMemproses || !tautanYoutube.trim()}
                    className="w-full sm:w-auto px-5 py-2.5 rounded-lg bg-[#004D3E] hover:bg-[#00382d] text-white text-xs font-semibold shadow-xs transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
                  >
                    {sedangMemproses ? (
                      <>
                        <Loader2 className="size-4 animate-spin" />
                        <span>Memproses Klip...</span>
                      </>
                    ) : (
                      <>
                        <Sparkles className="size-4" />
                        <span>Hasilkan Klip Video</span>
                      </>
                    )}
                  </button>
                </div>

                {pesanGalatTautan && (
                  <p className="text-xs text-rose-600 mt-2 flex items-center gap-1.5 font-medium">
                    <AlertCircle className="size-3.5" />
                    <span>{pesanGalatTautan}</span>
                  </p>
                )}

                {/* Info Metadata Video yang terdeteksi */}
                {infoVideo && (
                  <div className="mt-3.5 p-3 rounded-lg border border-zinc-100 bg-zinc-50/80 flex items-center gap-3 animate-in fade-in">
                    <div className="size-10 rounded-md bg-zinc-200 overflow-hidden shrink-0">
                      {infoVideo.thumbnail_url || infoVideo.thumbnail ? (
                        <img
                          src={infoVideo.thumbnail_url || infoVideo.thumbnail}
                          alt="Thumbnail"
                          className="size-full object-cover"
                        />
                      ) : (
                        <Video className="size-full p-2.5 text-zinc-400" />
                      )}
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-semibold text-zinc-800 truncate">
                        {infoVideo.video_title || infoVideo.title}
                      </p>
                      <p className="text-[11px] text-zinc-500 font-mono mt-0.5">
                        Durasi: {infoVideo.duration_formatted || `${infoVideo.duration_seconds || infoVideo.duration || 0}s`} · YouTube Terverifikasi
                      </p>
                    </div>
                  </div>
                )}
              </div>

              {/* Grid: Preview Stage (Kiri) & Output Options (Kanan) */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
                {/* PREVIEW STAGE (KIRI - 2 Kolom) */}
                <div className="lg:col-span-2 space-y-4">
                  <div className="rounded-xl border border-zinc-200/80 bg-white overflow-hidden shadow-xs">
                    <div className="flex items-center justify-between border-b border-zinc-100 px-4 py-2.5 bg-zinc-50/50">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-semibold text-zinc-800">Preview Studio</span>
                        <span className="rounded border border-zinc-200 bg-white px-1.5 py-0.5 text-[10px] font-mono text-zinc-500">
                          9:16 · 1080×1920 ({klipAktif?.status_process === 'Completed' && klipAktif?.duration_seconds ? `${klipAktif.duration_seconds}s` : 'Dinamis 40–90s'})
                        </span>
                      </div>
                      <span className="text-[11px] font-mono text-zinc-400">
                        {klipAktif ? klipAktif.status_process : 'Standby'}
                      </span>
                    </div>

                    {/* Video Player Display */}
                    <div className="relative aspect-video w-full bg-zinc-950 flex items-center justify-center overflow-hidden">
                      {klipAktif?.status_process === 'Completed' && (klipAktif.download_url || klipAktif.video_url) ? (
                        <video
                          key={`${klipAktif.clip_id}-${klipAktif.has_subtitle}-${klipAktif.subtitle_lang}`}
                          src={`${ALAMAT_SERVER}${klipAktif.download_url || klipAktif.video_url}?token=${encodeURIComponent(tokenSesi)}`}
                          controls
                          className="size-full object-contain"
                          autoPlay={false}
                        />
                      ) : sedangMemproses ? (
                        <div className="text-center p-6 space-y-3">
                          <Loader2 className="size-8 text-[#004D3E] animate-spin mx-auto" />
                          <p className="text-xs font-semibold text-white">Sedang Memproses Video (40–90 Detik · 1 Topik Utuh)...</p>
                          <p className="text-[11px] text-zinc-400 max-w-xs">
                            {pakaiSubtitle && dataPengguna?.account_status !== 'Free'
                              ? terjemahIndonesia
                                ? 'AI sedang mendeteksi akhir topik utuh (40–90 detik), melacak pembicara aktif 9:16, serta menerjemahkan & membakar subtitle Bahasa Indonesia.'
                                : 'AI sedang mendeteksi akhir topik utuh (40–90 detik), melacak pembicara aktif 9:16, dan menempelkan subtitle otomatis.'
                              : 'AI sedang mendeteksi batas akhir 1 topik utuh (40–90 detik) dan menyesuaikan kamera Portrait 9:16 mengikuti pembicara aktif.'}
                          </p>
                        </div>
                      ) : infoVideo?.video_id ? (
                        <iframe
                          src={`https://www.youtube.com/embed/${infoVideo.video_id}`}
                          title="YouTube Player"
                          className="size-full border-0"
                          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                          allowFullScreen
                        />
                      ) : (
                        <div className="text-center p-8 text-zinc-500 space-y-2">
                          <Film className="size-10 mx-auto text-zinc-700" />
                          <p className="text-xs">Masukkan tautan YouTube di atas untuk melihat preview</p>
                        </div>
                      )}
                    </div>

                    {/* Subtitle Preview Bar */}
                    {pakaiSubtitle && (
                      <div className="p-3 bg-zinc-900 border-t border-zinc-800 text-center">
                        <p
                          className={`text-xs inline-block px-3 py-1 rounded ${
                            gayaSubtitle === 'clean'
                              ? 'bg-zinc-800 text-white font-medium'
                              : gayaSubtitle === 'karaoke'
                              ? 'bg-zinc-950 text-emerald-400 font-bold uppercase tracking-wider'
                              : 'bg-zinc-950 text-amber-300 font-black uppercase tracking-wider'
                          }`}
                        >
                          "SmartCut AI secara instan memotong klip terbaik untuk konten Anda"
                        </p>
                      </div>
                    )}
                  </div>

                  {/* Hasil Klip Terakhir & Download Card */}
                  {klipAktif?.status_process === 'Completed' && (
                    <div className="p-4 rounded-xl border border-emerald-200 bg-emerald-50/60 flex items-center justify-between gap-3 animate-in fade-in">
                      <div className="flex items-center gap-3">
                        <div className="size-8 rounded-lg bg-[#004D3E] text-white flex items-center justify-center shrink-0">
                          <CheckCircle2 className="size-4" />
                        </div>
                        <div>
                          <p className="text-xs font-bold text-zinc-900">Klip Video Siap Digunakan!</p>
                          <p className="text-[11px] text-zinc-600">
                            Durasi: {klipAktif.duration_seconds || 60} detik ({klipAktif.segment_timestamp || 'Portrait 9:16'}) · Resolusi Full HD
                          </p>
                        </div>
                      </div>

                      <a
                        href={`${ALAMAT_SERVER}/api/videos/download/${klipAktif.clip_id}?token=${encodeURIComponent(tokenSesi)}`}
                        download
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#004D3E] hover:bg-[#00382d] text-white text-xs font-semibold shadow-xs transition"
                      >
                        <Download className="size-3.5" />
                        <span>Unduh MP4</span>
                      </a>
                    </div>
                  )}
                </div>

                {/* OUTPUT OPTIONS (KANAN - 1 Kolom) */}
                <div className="space-y-4">
                  <div className="rounded-xl border border-zinc-200/80 bg-white p-4 shadow-xs space-y-4">
                    <h3 className="font-heading text-xs font-bold uppercase tracking-wider text-zinc-400">
                      Pengaturan Format Output
                    </h3>

                    {/* Aspek Rasio Terkunci Portrait 9:16 */}
                    <div>
                      <label className="block text-xs font-medium text-zinc-700 mb-1.5">
                        Aspek Rasio Video
                      </label>
                      <div className="p-2.5 rounded-lg border border-[#004D3E] bg-[#004D3E]/5 text-[#004D3E] flex items-center justify-between">
                        <div>
                          <p className="text-xs font-bold">Portrait 9:16 (Shorts / TikTok / Reels)</p>
                          <p className="text-[10px] text-zinc-500 mt-0.5">Format vertikal otomatis · Durasi dinamis (40–90 detik / 1 topik utuh)</p>
                        </div>
                        <span className="rounded bg-[#004D3E] px-1.5 py-0.5 text-[9px] font-bold uppercase text-white">
                          Aktif
                        </span>
                      </div>
                    </div>

                    {/* Toggles Subtitle & Terjemahan */}
                    <div className="space-y-3 pt-2 border-t border-zinc-100">
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="text-xs font-medium text-zinc-800">
                            Auto Subtitle
                            {apakahFree && (
                              <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[9px] font-bold uppercase text-amber-800">
                                Khusus Premium
                              </span>
                            )}
                          </p>
                          <p className="text-[10px] text-zinc-400">Deteksi suara ke teks otomatis</p>
                        </div>
                        <button
                          type="button"
                          role="switch"
                          aria-checked={pakaiSubtitle}
                          onClick={() => {
                            setPakaiSubtitle((prev) => {
                              const nilaiBaru = !prev;
                              if (!nilaiBaru) setTerjemahIndonesia(false);
                              return nilaiBaru;
                            });
                          }}
                          disabled={apakahFree}
                          aria-disabled={apakahFree}
                          className={`relative h-5 w-9 rounded-full transition-colors disabled:opacity-40 disabled:cursor-not-allowed ${
                            pakaiSubtitle ? 'bg-[#004D3E]' : 'bg-zinc-200'
                          }`}
                        >
                          <span
                            className={`absolute left-0.5 top-0.5 size-4 rounded-full bg-white shadow-xs transition-transform ${
                              pakaiSubtitle ? 'translate-x-4' : ''
                            }`}
                          />
                        </button>
                      </div>

                      <div className="flex items-center justify-between">
                        <div>
                          <p className="text-xs font-medium text-zinc-800">
                            Terjemah Bahasa Indonesia
                            {apakahFree && (
                              <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[9px] font-bold uppercase text-amber-800">
                                Khusus Premium
                              </span>
                            )}
                          </p>
                          <p className="text-[10px] text-zinc-400">Terjemahkan teks subtitle ke Bahasa Indonesia</p>
                        </div>
                        <button
                          type="button"
                          role="switch"
                          aria-checked={terjemahIndonesia}
                          onClick={() => setTerjemahIndonesia((prev) => !prev)}
                          disabled={apakahFree || !pakaiSubtitle}
                          aria-disabled={apakahFree || !pakaiSubtitle}
                          className={`relative h-5 w-9 rounded-full transition-colors disabled:opacity-40 disabled:cursor-not-allowed ${
                            terjemahIndonesia ? 'bg-[#004D3E]' : 'bg-zinc-200'
                          }`}
                        >
                          <span
                            className={`absolute left-0.5 top-0.5 size-4 rounded-full bg-white shadow-xs transition-transform ${
                              terjemahIndonesia ? 'translate-x-4' : ''
                            }`}
                          />
                        </button>
                      </div>
                    </div>

                    {/* Gaya Teks Subtitle */}
                    {pakaiSubtitle && (
                      <div className="pt-2 border-t border-zinc-100">
                        <label className="block text-xs font-medium text-zinc-700 mb-1.5">
                          Gaya Subtitle
                        </label>
                        <div className="grid grid-cols-3 gap-1.5">
                          {['clean', 'bold', 'karaoke'].map((gaya) => (
                            <button
                              key={gaya}
                              type="button"
                              onClick={() => setGayaSubtitle(gaya)}
                              className={`py-1.5 px-2 rounded text-center capitalize text-xs transition ${
                                gayaSubtitle === gaya
                                  ? 'bg-zinc-900 text-white font-semibold shadow-xs'
                                  : 'bg-zinc-100 text-zinc-600 hover:bg-zinc-200/70'
                              }`}
                            >
                              {gaya}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ========================================================================= */}
          {/* TAB 2: OVERVIEW ANALYTICS (ALA V0)                                        */}
          {/* ========================================================================= */}
          {tabAktif === 'overview' && apakahAdmin && (
            <div className="max-w-6xl mx-auto space-y-6">
              <div>
                <h2 className="font-heading text-lg font-bold text-zinc-900">Workspace Overview</h2>
                <p className="text-xs text-zinc-500 mt-0.5">
                  Ringkasan metrik pipeline video, total klip, dan performa akun SmartCut.
                </p>
              </div>

              {/* Grid 4 Kartu Metrik dengan Sparklines */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {/* Metrik 1: Total Pengguna */}
                <div className="rounded-xl border border-zinc-200/80 bg-white p-4 shadow-xs space-y-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-zinc-500">Total Pengguna</span>
                    <span className="inline-flex items-center gap-0.5 text-emerald-600 font-semibold text-[11px]">
                      <ArrowUpRight className="size-3" /> +12.5%
                    </span>
                  </div>
                  <p className="font-heading text-2xl font-bold tracking-tight text-zinc-900">
                    {statistikAdmin.total_pengguna || 4}
                  </p>
                  <Sparkline data={[2, 3, 3, 4, 4, 4, 4]} good={true} />
                  <p className="text-[10px] text-zinc-400">Pengguna terdaftar di sistem</p>
                </div>

                {/* Metrik 2: Klip Dihasilkan */}
                <div className="rounded-xl border border-zinc-200/80 bg-white p-4 shadow-xs space-y-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-zinc-500">Klip Dihasilkan</span>
                    <span className="inline-flex items-center gap-0.5 text-emerald-600 font-semibold text-[11px]">
                      <ArrowUpRight className="size-3" /> +24%
                    </span>
                  </div>
                  <p className="font-heading text-2xl font-bold tracking-tight text-zinc-900">
                    {statistikAdmin.total_klip_dibuat || daftarRiwayat.length || 12}
                  </p>
                  <Sparkline data={[5, 7, 8, 10, 9, 11, 12]} good={true} />
                  <p className="text-[10px] text-zinc-400">Total klip video ter-render</p>
                </div>

                {/* Metrik 3: Pengguna Premium */}
                <div className="rounded-xl border border-zinc-200/80 bg-white p-4 shadow-xs space-y-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-zinc-500">Pelanggan Premium</span>
                    <span className="inline-flex items-center gap-0.5 text-emerald-600 font-semibold text-[11px]">
                      <ArrowUpRight className="size-3" /> Aktif
                    </span>
                  </div>
                  <p className="font-heading text-2xl font-bold tracking-tight text-zinc-900">
                    {statistikAdmin.pengguna_premium || 2}
                  </p>
                  <Sparkline data={[1, 1, 2, 2, 2, 2, 2]} good={true} />
                  <p className="text-[10px] text-zinc-400">User dengan akses tanpa batas</p>
                </div>

                {/* Metrik 4: Estimasi Omzet */}
                <div className="rounded-xl border border-zinc-200/80 bg-white p-4 shadow-xs space-y-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-zinc-500">Estimasi Omzet</span>
                    <span className="inline-flex items-center gap-0.5 text-emerald-600 font-semibold text-[11px]">
                      <ArrowUpRight className="size-3" /> IDR
                    </span>
                  </div>
                  <p className="font-heading text-2xl font-bold tracking-tight text-[#004D3E]">
                    Rp {Number(statistikAdmin.estimasi_pendapatan_idr || 117000).toLocaleString('id-ID')}
                  </p>
                  <Sparkline data={[39000, 78000, 78000, 117000, 117000]} good={true} />
                  <p className="text-[10px] text-zinc-400">Pendapatan langganan premium</p>
                </div>
              </div>

              {/* Klip Terbaru di Overview */}
              <div className="rounded-xl border border-zinc-200/80 bg-white p-5 shadow-xs">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="font-heading text-sm font-bold text-zinc-900">Riwayat Klip Terbaru</h3>
                  <button
                    type="button"
                    onClick={() => setTabAktif('clips')}
                    className="text-xs text-[#004D3E] font-semibold hover:underline"
                  >
                    Lihat Semua Klip →
                  </button>
                </div>

                {daftarRiwayat.length === 0 ? (
                  <p className="text-xs text-zinc-400 py-6 text-center">Belum ada klip yang dibuat.</p>
                ) : (
                  <div className="divide-y divide-zinc-100">
                    {daftarRiwayat.slice(0, 4).map((klip) => (
                      <div key={klip.clip_id} className="py-3 flex items-center justify-between gap-3">
                        <div className="flex items-center gap-3 min-w-0">
                          <div className="size-9 rounded-md bg-zinc-100 flex items-center justify-center shrink-0">
                            <Film className="size-4 text-zinc-600" />
                          </div>
                          <div className="min-w-0">
                            <p className="text-xs font-semibold text-zinc-900 truncate">
                              {klip.video_title || klip.title || `Klip Video #${klip.clip_id}`}
                            </p>
                            <p className="text-[11px] text-zinc-400 font-mono mt-0.5">
                              {klip.segment_timestamp || `${klip.duration_seconds || 90} detik`} · {klip.created_at || 'Baru saja'}
                            </p>
                          </div>
                        </div>

                        <a
                          href={`${ALAMAT_SERVER}/api/videos/download/${klip.clip_id}?token=${encodeURIComponent(tokenSesi)}`}
                          download
                          className="p-1.5 rounded-lg border border-zinc-200 hover:bg-zinc-50 text-zinc-600 transition"
                          title="Unduh Klip"
                        >
                          <Download className="size-3.5" />
                        </a>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ========================================================================= */}
          {/* TAB 3: CLIP LIBRARY                                                       */}
          {/* ========================================================================= */}
          {tabAktif === 'clips' && (
            <div className="max-w-6xl mx-auto space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h2 className="font-heading text-lg font-bold text-zinc-900">Clip Library</h2>
                  <p className="text-xs text-zinc-500 mt-0.5">
                    Daftar seluruh klip video yang pernah diproses dan siap untuk diunduh.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={muatRiwayatKlip}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-zinc-200 bg-white hover:bg-zinc-50 text-xs font-medium text-zinc-700 shadow-xs transition"
                >
                  <RefreshCw className="size-3.5" />
                  <span>Segarkan</span>
                </button>
              </div>

              {daftarRiwayat.length === 0 ? (
                <div className="rounded-xl border border-dashed border-zinc-200 bg-white p-12 text-center space-y-3">
                  <Film className="size-10 mx-auto text-zinc-400" />
                  <p className="text-sm font-semibold text-zinc-800">Pustaka Klip Masih Kosong</p>
                  <p className="text-xs text-zinc-400 max-w-sm mx-auto">
                    Anda belum membuat klip video. Buka Clipper Studio untuk mulai memotong video YouTube pertama Anda!
                  </p>
                  <button
                    type="button"
                    onClick={() => setTabAktif('studio')}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#004D3E] text-white text-xs font-semibold shadow-xs transition"
                  >
                    <Plus className="size-3.5" />
                    <span>Buat Klip Sekarang</span>
                  </button>
                </div>
              ) : (
                <div className="rounded-xl border border-zinc-200/80 bg-white overflow-hidden shadow-xs">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-zinc-200 bg-zinc-50/80 text-[11px] font-semibold text-zinc-500 uppercase tracking-wider">
                        <th className="px-4 py-3">Judul Klip</th>
                        <th className="px-3 py-3">Durasi</th>
                        <th className="px-3 py-3">Status</th>
                        <th className="px-3 py-3">Waktu Pembuatan</th>
                        <th className="px-4 py-3 text-right">Aksi</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-zinc-100">
                      {daftarRiwayat.map((klip) => (
                        <tr key={klip.clip_id} className="hover:bg-zinc-50/80 transition-colors">
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-3">
                              <div className="size-8 rounded bg-zinc-100 flex items-center justify-center shrink-0">
                                <Film className="size-4 text-zinc-500" />
                              </div>
                              <div className="min-w-0">
                                <p className="font-semibold text-zinc-900 truncate">
                                  {klip.video_title || klip.title || `Klip Video #${klip.clip_id}`}
                                </p>
                                <p className="text-[11px] text-zinc-400 font-mono">
                                  ID: {klip.clip_id}
                                </p>
                              </div>
                            </div>
                          </td>
                          <td className="px-3 py-3 font-mono text-zinc-600">
                            {klip.segment_timestamp || `${klip.duration_seconds || 90}s`}
                          </td>
                          <td className="px-3 py-3">
                            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                              Ready
                            </span>
                          </td>
                          <td className="px-3 py-3 text-zinc-500">
                            {klip.created_at || 'Tersedia'}
                          </td>
                          <td className="px-4 py-3 text-right">
                            <div className="inline-flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() => {
                                  setKlipAktif(klip);
                                  setTabAktif('studio');
                                }}
                                className="px-2.5 py-1 rounded border border-zinc-200 hover:bg-zinc-100 text-zinc-700 font-medium text-[11px] transition"
                              >
                                Preview
                              </button>
                              <a
                                href={`${ALAMAT_SERVER}/api/videos/download/${klip.clip_id}?token=${encodeURIComponent(tokenSesi)}`}
                                download
                                className="p-1 rounded bg-[#004D3E] hover:bg-[#00382d] text-white transition"
                                title="Unduh Video MP4"
                              >
                                <Download className="size-3.5" />
                              </a>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* ========================================================================= */}
          {/* TAB 4: USER MANAGEMENT ADMIN (ALA V0 + REVISI ASDOS)                      */}
          {/* ========================================================================= */}
          {tabAktif === 'users' && apakahAdmin && (
            <div className="max-w-6xl mx-auto space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h2 className="font-heading text-lg font-bold text-zinc-900">User Management</h2>
                  <p className="text-xs text-zinc-500 mt-0.5">
                    Kelola otorisasi akun pengguna, filter role, dan tetapkan batas kuota gratis terpusat.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => muatDaftarPenggunaAdmin(kataKunciPengguna, filterRolePengguna, filterStatusAkun)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-zinc-200 bg-white hover:bg-zinc-50 text-xs font-medium text-zinc-700 shadow-xs transition"
                >
                  <RefreshCw className="size-3.5" />
                  <span>Segarkan Data</span>
                </button>
              </div>

              {/* PENGATURAN KEBIJAKAN TERPUSAT (UC-16 & UC-17) */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {/* CARD KEBIJAKAN KUOTA TERPUSAT (REVISI ASDOS & UC-17) */}
                <div className="rounded-xl border border-emerald-200/80 bg-emerald-50/50 p-4 shadow-xs flex flex-col justify-between gap-3">
                  <div className="flex items-start gap-3">
                    <div className="size-8 rounded-lg bg-[#004D3E] text-white flex items-center justify-center shrink-0 mt-0.5">
                      <SlidersHorizontal className="size-4" />
                    </div>
                    <div>
                      <h4 className="text-xs font-bold text-[#004D3E]">
                        Batas Kuota Pengguna Gratis (UC-17)
                      </h4>
                      <p className="text-[11px] text-zinc-600 mt-0.5">
                        Tentukan kuota klip default untuk semua akun Free. Perubahan diterapkan serentak.
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-2 border-t border-emerald-200/50">
                    <div className="flex items-center bg-white border border-emerald-200 rounded-lg px-2.5 py-1 shadow-2xs">
                      <span className="text-xs font-medium text-zinc-500 mr-2">Kuota:</span>
                      <input
                        type="number"
                        min="0"
                        max="100"
                        value={kuotaGlobalFree}
                        onChange={(e) => setKuotaGlobalFree(Math.max(0, parseInt(e.target.value) || 0))}
                        className="w-12 text-center font-bold text-xs text-[#004D3E] outline-none"
                      />
                      <span className="text-[11px] text-zinc-400 ml-1">klip</span>
                    </div>

                    <button
                      type="button"
                      disabled={sedangSimpanKuotaGlobal}
                      onClick={() => setTampilModalKonfirmasiKuota(true)}
                      className="bg-[#004D3E] hover:bg-[#00382d] text-white font-semibold text-xs px-3 py-1.5 rounded-lg shadow-xs transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                    >
                      <CheckCircle2 className="size-3.5" />
                      <span>Terapkan ke Semua Free</span>
                    </button>
                  </div>
                </div>

                {/* CARD PENGATURAN HARGA LANGGANAN DINAMIS (UC-16) */}
                <div className="rounded-xl border border-amber-200/80 bg-amber-50/40 p-4 shadow-xs flex flex-col justify-between gap-3">
                  <div className="flex items-start gap-3">
                    <div className="size-8 rounded-lg bg-amber-700 text-white flex items-center justify-center shrink-0 mt-0.5">
                      <Wallet className="size-4" />
                    </div>
                    <div>
                      <h4 className="text-xs font-bold text-amber-900">
                        Harga Paket Langganan Premium (UC-16)
                      </h4>
                      <p className="text-[11px] text-zinc-600 mt-0.5">
                        Nominal tagihan transaksi Midtrans saat upgrade akun pengguna.
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-2 border-t border-amber-200/50">
                    <div className="flex items-center bg-white border border-amber-300 rounded-lg px-2.5 py-1 shadow-2xs">
                      <span className="text-xs font-medium text-zinc-500 mr-1.5">Rp</span>
                      <input
                        type="number"
                        min="1000"
                        step="1000"
                        value={hargaPremiumBaru}
                        onChange={(e) => setHargaPremiumBaru(e.target.value)}
                        className="w-24 font-bold text-xs text-amber-900 outline-none"
                      />
                      <span className="text-[11px] text-zinc-400 ml-1">/ bln</span>
                    </div>

                    <button
                      type="button"
                      disabled={sedangSimpanHarga}
                      onClick={simpanHargaPremium}
                      className="bg-amber-700 hover:bg-amber-800 text-white font-semibold text-xs px-3 py-1.5 rounded-lg shadow-xs transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                    >
                      {sedangSimpanHarga ? (
                        <>
                          <Loader2 className="size-3.5 animate-spin" />
                          <span>Menyimpan...</span>
                        </>
                      ) : (
                        <>
                          <CheckCircle2 className="size-3.5" />
                          <span>Simpan Harga</span>
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </div>

              {/* FILTER & PENCARIAN USER */}
              <div className="flex flex-wrap items-center justify-between gap-2.5">
                <div className="relative flex-1 min-w-[200px] max-w-sm">
                  <Search className="absolute left-3 top-2.5 size-3.5 text-zinc-400" />
                  <input
                    type="text"
                    value={kataKunciPengguna}
                    onChange={(e) => setKataKunciPengguna(e.target.value)}
                    placeholder="Cari nama atau email..."
                    className="w-full pl-9 pr-3 py-1.5 rounded-lg border border-zinc-200 bg-white text-xs placeholder:text-zinc-400 focus:border-[#004D3E] focus:outline-none transition"
                  />
                </div>

                <div className="flex items-center gap-2">
                  <select
                    value={filterRolePengguna}
                    onChange={(e) => setFilterRolePengguna(e.target.value)}
                    className="rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs text-zinc-700 outline-none"
                  >
                    <option value="">Semua Role</option>
                    <option value="user">User</option>
                    <option value="admin">Admin</option>
                  </select>

                  <select
                    value={filterStatusAkun}
                    onChange={(e) => setFilterStatusAkun(e.target.value)}
                    className="rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs text-zinc-700 outline-none"
                  >
                    <option value="">Semua Status</option>
                    <option value="Free">Free</option>
                    <option value="Premium">Premium</option>
                  </select>
                </div>
              </div>

              {/* TABEL PENGGUNA TERDAFTAR (ALA V0 USERS TABLE) */}
              <div className="rounded-xl border border-zinc-200/80 bg-white overflow-hidden shadow-xs">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-zinc-200 bg-zinc-50/80 text-[11px] font-semibold text-zinc-500 uppercase tracking-wider">
                      <th className="px-4 py-3">Pengguna</th>
                      <th className="px-3 py-3">Plan</th>
                      <th className="px-3 py-3">Role</th>
                      <th className="px-3 py-3 text-right">Klip Dibuat</th>
                      <th className="px-3 py-3">Sisa Kuota</th>
                      <th className="px-3 py-3">Status Akses</th>
                      <th className="px-4 py-3 text-right">Aksi Cepat</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {daftarPenggunaAdmin.length === 0 ? (
                      <tr>
                        <td colSpan={7} className="py-8 text-center text-zinc-400 text-xs">
                          {sedangMemuatAdmin ? 'Memuat data pengguna...' : 'Tidak ada pengguna ditemukan.'}
                        </td>
                      </tr>
                    ) : (
                      daftarPenggunaAdmin.map((item) => {
                        const apakahAdminUtama = item.email.toLowerCase() === 'admin@smartcut.com';
                        const apakahAkunAdmin = item.role === 'admin' || apakahAdminUtama;
                        const apakahAktif = Number(item.is_active) === 1;
                        const sedangDiproses = idAksiPengguna === item.user_id;

                        return (
                          <tr key={item.user_id} className="hover:bg-zinc-50/80 transition-colors">
                            {/* User Avatar & Name */}
                            <td className="px-4 py-3">
                              <div className="flex items-center gap-3">
                                <div className="size-7 rounded-full border border-zinc-200 bg-zinc-100 flex items-center justify-center font-bold text-[10px] text-zinc-700 shrink-0">
                                  {initials(item.nama)}
                                </div>
                                <div className="min-w-0">
                                  <p className="font-semibold text-zinc-900 truncate">{item.nama}</p>
                                  <p className="text-[11px] text-zinc-400 font-mono truncate">{item.email}</p>
                                </div>
                              </div>
                            </td>

                            {/* Plan Badge */}
                            <td className="px-3 py-3">
                              {apakahAkunAdmin ? (
                                <span className="text-zinc-400 font-bold text-xs">—</span>
                              ) : (
                                <span
                                  className={`inline-flex px-2 py-0.5 rounded text-[10px] font-semibold border ${
                                    item.account_status === 'Premium'
                                      ? 'bg-amber-50 text-amber-800 border-amber-200'
                                      : 'bg-zinc-50 text-zinc-700 border-zinc-200'
                                  }`}
                                >
                                  {item.account_status}
                                </span>
                              )}
                            </td>

                            {/* Role Badge */}
                            <td className="px-3 py-3">
                              <span
                                className={`inline-flex px-2 py-0.5 rounded text-[10px] font-semibold ${
                                  apakahAkunAdmin
                                    ? 'bg-[#004D3E] text-white'
                                    : 'bg-zinc-100 text-zinc-600'
                                }`}
                              >
                                {apakahAkunAdmin ? 'Admin' : 'User'}
                              </span>
                            </td>

                            {/* Clips Count */}
                            <td className="px-3 py-3 text-right font-mono text-xs tabular-nums text-zinc-700">
                              {item.jumlah_klip || 0}
                            </td>

                            {/* Sisa Kuota Bar */}
                            <td className="px-3 py-3">
                              {apakahAkunAdmin ? (
                                <span className="font-semibold text-zinc-500 text-xs">Akses Penuh</span>
                              ) : (
                                <div className="flex items-center gap-2">
                                  <div className="h-1.5 w-16 overflow-hidden rounded-full bg-zinc-200">
                                    <div
                                      className="h-full rounded-full bg-[#004D3E]"
                                      style={{
                                        width: `${Math.min(100, (Number(item.sisa_kuota) / Math.max(1, kuotaGlobalFree)) * 100)}%`,
                                      }}
                                    />
                                  </div>
                                  <span className="font-mono text-[11px] text-zinc-600 font-medium">
                                    {item.sisa_kuota} klip
                                  </span>
                                </div>
                              )}
                            </td>

                            {/* Status Akses */}
                            <td className="px-3 py-3">
                              <span
                                className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                                  apakahAktif
                                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                    : 'bg-rose-50 text-rose-700 border border-rose-200'
                                }`}
                              >
                                {apakahAktif ? 'Aktif' : 'Banned'}
                              </span>
                            </td>

                            {/* Aksi Cepat */}
                            <td className="px-4 py-3 text-right">
                              {apakahAkunAdmin ? (
                                <span className="text-[11px] font-medium text-zinc-400 italic">
                                  Akun Sistem
                                </span>
                              ) : (
                                <div className="inline-flex items-center justify-end gap-1.5">
                                  <button
                                    type="button"
                                    disabled={sedangDiproses}
                                    onClick={() => ubahStatusLanggananPengguna(item)}
                                    className="px-2 py-1 rounded bg-zinc-100 hover:bg-zinc-200 text-zinc-700 font-semibold text-[10px] transition cursor-pointer disabled:opacity-50"
                                    title="Toggle Free / Premium"
                                  >
                                    {item.account_status === 'Premium' ? 'Set Free' : 'Set Premium'}
                                  </button>

                                  <button
                                    type="button"
                                    disabled={sedangDiproses}
                                    onClick={() => ubahStatusAktifPengguna(item)}
                                    className={`px-2 py-1 rounded font-semibold text-[10px] transition cursor-pointer disabled:opacity-50 ${
                                      apakahAktif
                                        ? 'bg-rose-50 hover:bg-rose-100 text-rose-700'
                                        : 'bg-emerald-50 hover:bg-emerald-100 text-emerald-700'
                                    }`}
                                    title={apakahAktif ? 'Nonaktifkan Akun' : 'Buka Blokir'}
                                  >
                                    {apakahAktif ? 'Ban' : 'Aktif'}
                                  </button>

                                  <button
                                    type="button"
                                    disabled={sedangDiproses}
                                    onClick={() => hapusAkunPengguna(item)}
                                    className="p-1 rounded bg-rose-50 hover:bg-rose-100 text-rose-600 transition cursor-pointer disabled:opacity-50"
                                    title="Hapus Akun"
                                  >
                                    <Trash2 className="size-3" />
                                  </button>
                                </div>
                              )}
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* ========================================================================= */}
          {/* TAB ADMIN: RIWAYAT TRANSAKSI MIDTRANS (UC-13)                            */}
          {/* ========================================================================= */}
          {tabAktif === 'transactions' && apakahAdmin && (
            <div className="max-w-6xl mx-auto space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h2 className="font-heading text-lg font-bold text-zinc-900">Riwayat Transaksi Midtrans</h2>
                  <p className="text-xs text-zinc-500 mt-0.5">
                    Monitoring transaksi pembayaran langganan pengguna melalui Midtrans payment gateway (UC-13).
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => muatTransaksiAdmin(filterStatusTransaksi)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-zinc-200 bg-white hover:bg-zinc-50 text-xs font-medium text-zinc-700 shadow-xs transition cursor-pointer"
                >
                  <RefreshCw className="size-3.5" />
                  <span>Segarkan Transaksi</span>
                </button>
              </div>

              {/* STATISTIK RINGKAS TRANSAKSI */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="p-3.5 rounded-xl border border-zinc-200/80 bg-white shadow-xs">
                  <div className="flex items-center justify-between text-zinc-400 mb-1">
                    <span className="text-[11px] font-medium text-zinc-500">Total Transaksi</span>
                    <Wallet className="size-4 text-zinc-400" />
                  </div>
                  <p className="font-heading text-xl font-bold text-zinc-900">{daftarTransaksiAdmin.length}</p>
                </div>

                <div className="p-3.5 rounded-xl border border-emerald-200/80 bg-emerald-50/40 shadow-xs">
                  <div className="flex items-center justify-between text-emerald-600 mb-1">
                    <span className="text-[11px] font-medium text-emerald-700">Transaksi Sukses</span>
                    <CheckCircle2 className="size-4 text-emerald-600" />
                  </div>
                  <p className="font-heading text-xl font-bold text-[#004D3E]">
                    {daftarTransaksiAdmin.filter((t) => t.payment_status === 'success').length}
                  </p>
                </div>

                <div className="p-3.5 rounded-xl border border-zinc-200/80 bg-white shadow-xs">
                  <div className="flex items-center justify-between text-zinc-400 mb-1">
                    <span className="text-[11px] font-medium text-zinc-500">Total Pendapatan Sukses</span>
                    <Sparkles className="size-4 text-amber-500" />
                  </div>
                  <p className="font-heading text-xl font-bold text-zinc-900">
                    Rp{' '}
                    {daftarTransaksiAdmin
                      .filter((t) => t.payment_status === 'success')
                      .reduce((acc, t) => acc + (t.amount || 0), 0)
                      .toLocaleString('id-ID')}
                  </p>
                </div>
              </div>

              {/* FILTER STATUS TRANSAKSI */}
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-1.5">
                  <span className="text-xs text-zinc-500 font-medium">Filter Status:</span>
                  {['', 'success', 'pending', 'failed'].map((st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={() => setFilterStatusTransaksi(st)}
                      className={`px-2.5 py-1 rounded-lg text-xs font-medium transition cursor-pointer ${
                        filterStatusTransaksi === st
                          ? 'bg-[#004D3E] text-white'
                          : 'bg-zinc-100 hover:bg-zinc-200 text-zinc-600'
                      }`}
                    >
                      {st === '' ? 'Semua' : st === 'success' ? 'Sukses' : st === 'pending' ? 'Pending' : 'Gagal'}
                    </button>
                  ))}
                </div>
                <span className="text-[11px] text-zinc-400">
                  Menampilkan {daftarTransaksiAdmin.length} rekaman
                </span>
              </div>

              {/* TABEL TRANSAKSI */}
              <div className="rounded-xl border border-zinc-200/80 bg-white shadow-xs overflow-hidden">
                <table className="w-full text-left text-xs">
                  <thead className="bg-zinc-50 border-b border-zinc-200/80 text-zinc-500 uppercase tracking-wider text-[10px] font-bold">
                    <tr>
                      <th className="px-4 py-3">Order ID / Tanggal</th>
                      <th className="px-4 py-3">Pengguna</th>
                      <th className="px-4 py-3">Nominal Tagihan</th>
                      <th className="px-4 py-3">Metode Bayar</th>
                      <th className="px-4 py-3">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-200/60">
                    {daftarTransaksiAdmin.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="py-12 text-center text-zinc-400">
                          Tidak ada data transaksi pembayaran yang ditemukan.
                        </td>
                      </tr>
                    ) : (
                      daftarTransaksiAdmin.map((tr) => (
                        <tr key={tr.transaction_id || tr.order_id} className="hover:bg-zinc-50/70 transition">
                          <td className="px-4 py-3">
                            <span className="font-mono font-semibold text-zinc-900 block">{tr.order_id}</span>
                            <span className="text-[10px] text-zinc-400">{tr.created_at || '-'}</span>
                          </td>
                          <td className="px-4 py-3">
                            <span className="font-medium text-zinc-900 block">{tr.nama_pengguna || `User #${tr.user_id}`}</span>
                            <span className="text-[11px] text-zinc-500">{tr.email_pengguna || '-'}</span>
                          </td>
                          <td className="px-4 py-3 font-semibold text-zinc-900">
                            Rp {(tr.amount || 0).toLocaleString('id-ID')}
                          </td>
                          <td className="px-4 py-3">
                            <span className="px-2 py-0.5 rounded bg-zinc-100 text-zinc-700 font-mono text-[10px] font-medium uppercase">
                              {tr.payment_type || 'Midtrans Snap'}
                            </span>
                          </td>
                          <td className="px-4 py-3">
                            {tr.payment_status === 'success' ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">
                                <CheckCircle2 className="size-3" />
                                <span>Sukses</span>
                              </span>
                            ) : tr.payment_status === 'pending' ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800">
                                <Clock className="size-3" />
                                <span>Pending</span>
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-800">
                                <AlertCircle className="size-3" />
                                <span>Gagal</span>
                              </span>
                            )}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* ========================================================================= */}
          {/* TAB ADMIN: AUDIT LOG KLIP VIDEO USER (UC-14)                              */}
          {/* ========================================================================= */}
          {tabAktif === 'all_clips' && apakahAdmin && (
            <div className="max-w-6xl mx-auto space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h2 className="font-heading text-lg font-bold text-zinc-900">Audit Log Pembuatan Klip Pengguna</h2>
                  <p className="text-xs text-zinc-500 mt-0.5">
                    Pemantauan status pemrosesan video, log eksekusi FFmpeg, dan metadata klip seluruh pengguna (UC-14).
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => muatKlipAdmin(filterStatusKlipAdmin)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-zinc-200 bg-white hover:bg-zinc-50 text-xs font-medium text-zinc-700 shadow-xs transition cursor-pointer"
                >
                  <RefreshCw className="size-3.5" />
                  <span>Segarkan Klip</span>
                </button>
              </div>

              {/* STATISTIK RINGKAS AUDIT KLIP */}
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                <div className="p-3.5 rounded-xl border border-zinc-200/80 bg-white shadow-xs">
                  <div className="flex items-center justify-between text-zinc-400 mb-1">
                    <span className="text-[11px] font-medium text-zinc-500">Total Klip Diproses</span>
                    <Film className="size-4 text-zinc-400" />
                  </div>
                  <p className="font-heading text-xl font-bold text-zinc-900">{daftarKlipAdmin.length}</p>
                </div>

                <div className="p-3.5 rounded-xl border border-rose-200/80 bg-rose-50/50 shadow-xs">
                  <div className="flex items-center justify-between text-rose-600 mb-1">
                    <span className="text-[11px] font-semibold text-rose-700">Prioritas Audit (Flagged)</span>
                    <AlertCircle className="size-4 text-rose-600" />
                  </div>
                  <p className="font-heading text-xl font-bold text-rose-700">
                    {daftarKlipAdmin.filter((c) => Number(c.is_flagged) === 1).length}
                  </p>
                </div>

                <div className="p-3.5 rounded-xl border border-emerald-200/80 bg-emerald-50/40 shadow-xs">
                  <div className="flex items-center justify-between text-emerald-600 mb-1">
                    <span className="text-[11px] font-medium text-emerald-700">Klip Selesai (Completed)</span>
                    <CheckCircle2 className="size-4 text-emerald-600" />
                  </div>
                  <p className="font-heading text-xl font-bold text-[#004D3E]">
                    {daftarKlipAdmin.filter((c) => c.status_process === 'Completed').length}
                  </p>
                </div>

                <div className="p-3.5 rounded-xl border border-zinc-200/80 bg-white shadow-xs">
                  <div className="flex items-center justify-between text-zinc-400 mb-1">
                    <span className="text-[11px] font-medium text-zinc-500">Rata-Rata Waktu Render</span>
                    <Clock className="size-4 text-zinc-400" />
                  </div>
                  <p className="font-heading text-xl font-bold text-zinc-900">
                    {(() => {
                      const validTimes = daftarKlipAdmin
                        .filter((c) => c.execution_time_ms && c.execution_time_ms > 0)
                        .map((c) => c.execution_time_ms);
                      if (validTimes.length === 0) return '0 ms';
                      const avg = Math.round(validTimes.reduce((a, b) => a + b, 0) / validTimes.length);
                      return `${avg.toLocaleString('id-ID')} ms`;
                    })()}
                  </p>
                </div>
              </div>

              {/* FILTER STATUS KLIP */}
              <div className="flex items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-xs text-zinc-500 font-medium">Filter Status:</span>
                  {['', 'Flagged', 'Completed', 'Processing', 'Failed'].map((st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={() => setFilterStatusKlipAdmin(st)}
                      className={`px-2.5 py-1 rounded-lg text-xs font-medium transition cursor-pointer ${
                        filterStatusKlipAdmin === st
                          ? st === 'Flagged'
                            ? 'bg-rose-600 text-white'
                            : 'bg-[#004D3E] text-white'
                          : st === 'Flagged'
                          ? 'bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200'
                          : 'bg-zinc-100 hover:bg-zinc-200 text-zinc-600'
                      }`}
                    >
                      {st === '' ? 'Semua' : st}
                    </button>
                  ))}
                </div>
                <span className="text-[11px] text-zinc-400">
                  Menampilkan {daftarKlipAdmin.length} klip (Flagged diprioritaskan di atas)
                </span>
              </div>

              {/* TABEL AUDIT KLIP */}
              <div className="rounded-xl border border-zinc-200/80 bg-white shadow-xs overflow-hidden">
                <table className="w-full text-left text-xs">
                  <thead className="bg-zinc-50 border-b border-zinc-200/80 text-zinc-500 uppercase tracking-wider text-[10px] font-bold">
                    <tr>
                      <th className="px-4 py-3">ID / Judul Video</th>
                      <th className="px-4 py-3">Pengguna</th>
                      <th className="px-4 py-3">Segmen & Fitur</th>
                      <th className="px-4 py-3">Waktu Render</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Aksi</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-200/60">
                    {daftarKlipAdmin.length === 0 ? (
                      <tr>
                        <td colSpan={6} className="py-12 text-center text-zinc-400">
                          Tidak ada rekaman klip video yang ditemukan.
                        </td>
                      </tr>
                    ) : (
                      [...daftarKlipAdmin]
                        .sort((a, b) => Number(b.is_flagged || 0) - Number(a.is_flagged || 0) || b.clip_id - a.clip_id)
                        .map((klip) => {
                          const apakahFlagged = Number(klip.is_flagged) === 1;
                          return (
                        <tr
                          key={klip.clip_id}
                          className={`transition ${apakahFlagged ? 'bg-rose-50/60 hover:bg-rose-50' : 'hover:bg-zinc-50/70'}`}
                        >
                          <td className="px-4 py-3 max-w-[240px]">
                            <div className="flex items-center gap-1.5 mb-0.5">
                              <span className="font-mono text-[10px] text-zinc-400">#{klip.clip_id}</span>
                              {apakahFlagged && (
                                <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-rose-600 text-white text-[9px] font-bold uppercase tracking-wide">
                                  <AlertCircle className="size-2.5" />
                                  <span>Flagged</span>
                                </span>
                              )}
                            </div>
                            <span className="font-semibold text-zinc-900 truncate block" title={klip.video_title}>
                              {klip.video_title || 'Video YouTube'}
                            </span>
                            {apakahFlagged && klip.flag_reason && (
                              <span className="mt-1 inline-block rounded border border-amber-300 bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-900">
                                Alasan: {klip.flag_reason}
                              </span>
                            )}
                            {klip.youtube_url && (
                              <div className="mt-0.5">
                                <a
                                  href={klip.youtube_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1 text-[10px] text-[#004D3E] hover:underline"
                                >
                                  <span>Lihat Sumber</span>
                                  <ExternalLink className="size-2.5" />
                                </a>
                              </div>
                            )}
                          </td>
                          <td className="px-4 py-3">
                            <span className="font-medium text-zinc-900 block">{klip.nama_pengguna || `User #${klip.user_id}`}</span>
                            <span className="text-[11px] text-zinc-500">{klip.email_pengguna || '-'}</span>
                          </td>
                          <td className="px-4 py-3">
                            <span className="font-mono text-[11px] text-zinc-700 block">{klip.segment_timestamp || '-'}</span>
                            <div className="flex items-center gap-1 mt-1">
                              {klip.has_subtitle ? (
                                <span className="px-1.5 py-0.2 rounded bg-indigo-50 text-indigo-700 text-[9px] font-bold">
                                  {klip.subtitle_lang === 'id' ? '[ID] Sub' : '[SUB]'}
                                </span>
                              ) : null}
                              {klip.has_watermark ? (
                                <span className="px-1.5 py-0.2 rounded bg-amber-50 text-amber-700 text-[9px] font-bold">
                                  WM
                                </span>
                              ) : null}
                            </div>
                          </td>
                          <td className="px-4 py-3 font-mono text-zinc-600">
                            {klip.execution_time_ms ? `${klip.execution_time_ms.toLocaleString('id-ID')} ms` : '-'}
                          </td>
                          <td className="px-4 py-3">
                            {klip.status_process === 'Completed' ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">
                                <CheckCircle2 className="size-3" />
                                <span>Completed</span>
                              </span>
                            ) : klip.status_process === 'Processing' ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-sky-100 text-sky-800">
                                <Loader2 className="size-3 animate-spin" />
                                <span>Processing</span>
                              </span>
                            ) : klip.status_process === 'Archived' ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-zinc-100 text-zinc-600">
                                <span>Archived</span>
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-800">
                                <AlertCircle className="size-3" />
                                <span>Failed</span>
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-3 text-right">
                            <div className="inline-flex items-center justify-end gap-1.5">
                              {apakahFlagged && klip.role_pengguna !== 'admin' && (
                                <button
                                  type="button"
                                  onClick={() => {
                                    setKataKunciPengguna(klip.email_pengguna || klip.nama_pengguna || '');
                                    setTabAktif('users');
                                  }}
                                  className="inline-flex items-center gap-1 px-2 py-1 rounded bg-rose-600 hover:bg-rose-700 text-white text-[11px] font-semibold transition cursor-pointer"
                                  title="Tinjau pengguna untuk eksekusi Ban (UC-12)"
                                >
                                  <Shield className="size-3" />
                                  <span>{Number(klip.is_active_pengguna) === 0 ? 'Sudah Banned' : 'Tinjau / Ban'}</span>
                                </button>
                              )}
                              {klip.file_path && klip.status_process === 'Completed' ? (
                                <a
                                  href={`${ALAMAT_SERVER}/api/videos/download/${klip.clip_id}?token=${encodeURIComponent(tokenSesi)}`}
                                  download
                                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-zinc-100 hover:bg-zinc-200 text-zinc-700 text-xs font-medium transition cursor-pointer"
                                >
                                  <Download className="size-3" />
                                  <span>Unduh</span>
                                </a>
                              ) : (
                                !apakahFlagged && <span className="text-zinc-300 text-xs">-</span>
                              )}
                            </div>
                          </td>
                        </tr>
                          );
                        })
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* ========================================================================= */}
          {/* TAB ADMIN: MANAJEMEN PENYIMPANAN SERVER (UC-15)                           */}
          {/* ========================================================================= */}
          {tabAktif === 'storage' && apakahAdmin && (
            <div className="max-w-6xl mx-auto space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h2 className="font-heading text-lg font-bold text-zinc-900">Manajemen Penyimpanan Server</h2>
                  <p className="text-xs text-zinc-500 mt-0.5">
                    Pemantauan kapasitas disk, direktori file klip video MP4, dan pembersihan file lama otomatis (UC-15).
                  </p>
                </div>
                <button
                  type="button"
                  onClick={muatInfoStorageAdmin}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-zinc-200 bg-white hover:bg-zinc-50 text-xs font-medium text-zinc-700 shadow-xs transition cursor-pointer"
                >
                  <RefreshCw className={`size-3.5 ${sedangMemuatStorage ? 'animate-spin' : ''}`} />
                  <span>Segarkan Metrik Storage</span>
                </button>
              </div>

              {/* STATISTIK RINGKAS PENYIMPANAN */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="p-3.5 rounded-xl border border-zinc-200/80 bg-white shadow-xs">
                  <div className="flex items-center justify-between text-zinc-400 mb-1">
                    <span className="text-[11px] font-medium text-zinc-500">Total Ukuran Klip Video</span>
                    <Film className="size-4 text-[#004D3E]" />
                  </div>
                  <p className="font-heading text-xl font-bold text-zinc-900">
                    {infoStorageAdmin?.clips_size_formatted || '0 B'}
                  </p>
                  <p className="text-[11px] text-zinc-400 mt-0.5">
                    {infoStorageAdmin?.clips_count || 0} berkas MP4 tersimpan
                  </p>
                </div>

                <div className="p-3.5 rounded-xl border border-zinc-200/80 bg-white shadow-xs">
                  <div className="flex items-center justify-between text-zinc-400 mb-1">
                    <span className="text-[11px] font-medium text-zinc-500">Berkas Sementara (Temp)</span>
                    <HardDrive className="size-4 text-amber-500" />
                  </div>
                  <p className="font-heading text-xl font-bold text-zinc-900">
                    {infoStorageAdmin?.temp_size_formatted || '0 B'}
                  </p>
                  <p className="text-[11px] text-zinc-400 mt-0.5">
                    {infoStorageAdmin?.temp_count || 0} berkas chunk / audio
                  </p>
                </div>

                <div className="p-3.5 rounded-xl border border-emerald-200/80 bg-emerald-50/40 shadow-xs">
                  <div className="flex items-center justify-between text-emerald-600 mb-1">
                    <span className="text-[11px] font-medium text-emerald-700">Ruang Disk Bebas</span>
                    <CheckCircle2 className="size-4 text-emerald-600" />
                  </div>
                  <p className="font-heading text-xl font-bold text-[#004D3E]">
                    {infoStorageAdmin?.disk_free_formatted || 'Tersedia'}
                  </p>
                  <p className="text-[11px] text-emerald-700 mt-0.5">
                    Kapasitas server dalam kondisi aman
                  </p>
                </div>
              </div>

              {/* PANEL AKSI PEMBERSIHAN FILE LAMA (UC-15 PURGE POLICY) */}
              <div className="rounded-xl border border-rose-200/80 bg-rose-50/30 p-5 shadow-xs">
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  <div className="flex items-start gap-3">
                    <div className="size-9 rounded-lg bg-rose-600 text-white flex items-center justify-center shrink-0 mt-0.5 shadow-2xs">
                      <Trash2 className="size-4.5" />
                    </div>
                    <div>
                      <h4 className="text-sm font-bold text-zinc-900">
                        Pembersihan File Klip Kedaluwarsa (UC-15)
                      </h4>
                      <p className="text-xs text-zinc-600 mt-0.5 max-w-xl">
                        Hapus berkas fisik video MP4 lama di server yang telah melewati batas usia retensi untuk mencegah kepenuhan disk penyimpanan. Catatan di database akan diarsipkan secara aman.
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2.5 shrink-0 self-end lg:self-auto">
                    <div className="flex items-center gap-1.5 bg-white border border-zinc-200 rounded-lg px-2.5 py-1.5 shadow-2xs text-xs">
                      <span className="text-zinc-500 font-medium">Batas Usia:</span>
                      <select
                        value={batasHariPembersihan}
                        onChange={(e) => setBatasHariPembersihan(parseInt(e.target.value) || 0)}
                        className="font-bold text-zinc-900 outline-none bg-transparent cursor-pointer"
                      >
                        <option value={30}>Lebih dari 30 Hari (Default)</option>
                        <option value={14}>Lebih dari 14 Hari</option>
                        <option value={7}>Lebih dari 7 Hari</option>
                        <option value={0}>Semua Berkas Klip & Temp</option>
                      </select>
                    </div>

                    <label className="flex items-center gap-1.5 text-xs text-zinc-600 cursor-pointer select-none bg-white border border-zinc-200 rounded-lg px-2.5 py-1.5">
                      <input
                        type="checkbox"
                        checked={bersihkanTempJuga}
                        onChange={(e) => setBersihkanTempJuga(e.target.checked)}
                        className="rounded text-[#004D3E] focus:ring-[#004D3E]"
                      />
                      <span>Bersihkan Temp</span>
                    </label>

                    <button
                      type="button"
                      disabled={sedangBersihkanStorage}
                      onClick={() => setTampilModalKonfirmasiStorage(true)}
                      className="bg-rose-600 hover:bg-rose-700 text-white font-semibold text-xs px-3.5 py-2 rounded-lg shadow-xs transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                    >
                      <Trash2 className="size-3.5" />
                      <span>Jalankan Pembersihan</span>
                    </button>
                  </div>
                </div>
              </div>

              {/* TABEL DIREKTORI PENYIMPANAN */}
              <div className="rounded-xl border border-zinc-200/80 bg-white shadow-xs overflow-hidden">
                <div className="px-4 py-3 bg-zinc-50 border-b border-zinc-200/80 flex items-center justify-between">
                  <h3 className="font-heading text-xs font-bold text-zinc-900 uppercase tracking-wider">
                    Rincian Partisi & Direktori Server
                  </h3>
                  <span className="text-[11px] text-zinc-400">Pembaruan Real-time</span>
                </div>
                <table className="w-full text-left text-xs">
                  <thead className="bg-zinc-50/50 border-b border-zinc-200/60 text-zinc-500 uppercase tracking-wider text-[10px] font-bold">
                    <tr>
                      <th className="px-4 py-2.5">Nama Direktori</th>
                      <th className="px-4 py-2.5">Jalur Fisik</th>
                      <th className="px-4 py-2.5">Jumlah Berkas</th>
                      <th className="px-4 py-2.5">Total Ruang</th>
                      <th className="px-4 py-2.5 text-right">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-200/60">
                    <tr className="hover:bg-zinc-50/70 transition">
                      <td className="px-4 py-3 font-semibold text-zinc-900">
                        <div className="flex items-center gap-2">
                          <Film className="size-3.5 text-[#004D3E]" />
                          <span>storage/clips/</span>
                        </div>
                      </td>
                      <td className="px-4 py-3 font-mono text-[11px] text-zinc-500 truncate max-w-[250px]">
                        {infoStorageAdmin?.clips_dir || 'backend/storage/clips'}
                      </td>
                      <td className="px-4 py-3 font-mono font-medium text-zinc-700">
                        {infoStorageAdmin?.clips_count || 0} berkas
                      </td>
                      <td className="px-4 py-3 font-semibold text-zinc-900">
                        {infoStorageAdmin?.clips_size_formatted || '0 B'}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">
                          Aktif
                        </span>
                      </td>
                    </tr>
                    <tr className="hover:bg-zinc-50/70 transition">
                      <td className="px-4 py-3 font-semibold text-zinc-900">
                        <div className="flex items-center gap-2">
                          <HardDrive className="size-3.5 text-amber-500" />
                          <span>storage/temp/</span>
                        </div>
                      </td>
                      <td className="px-4 py-3 font-mono text-[11px] text-zinc-500 truncate max-w-[250px]">
                        backend/storage/temp
                      </td>
                      <td className="px-4 py-3 font-mono font-medium text-zinc-700">
                        {infoStorageAdmin?.temp_count || 0} berkas
                      </td>
                      <td className="px-4 py-3 font-semibold text-zinc-900">
                        {infoStorageAdmin?.temp_size_formatted || '0 B'}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-sky-100 text-sky-800">
                          Temporary
                        </span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </main>
      </div>

      {/* ========================================================================= */}
      {/* MODAL KONFIRMASI PEMBERSIHAN STORAGE (UC-15 DIALOG)                      */}
      {/* ========================================================================= */}
      {tampilModalKonfirmasiStorage && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-sm w-full p-6 shadow-2xl relative text-center border border-zinc-200 animate-in fade-in zoom-in-95">
            <button
              type="button"
              disabled={sedangBersihkanStorage}
              onClick={() => setTampilModalKonfirmasiStorage(false)}
              className="absolute right-3.5 top-3.5 text-zinc-400 hover:text-zinc-700 p-1 rounded-md transition cursor-pointer"
            >
              <X className="size-4" />
            </button>

            <div className="mx-auto size-11 rounded-xl bg-rose-50 text-rose-600 flex items-center justify-center mb-3">
              <Trash2 className="size-5" />
            </div>

            <h3 className="font-heading text-base font-bold text-zinc-900">
              Konfirmasi Pembersihan Storage
            </h3>
            <p className="text-xs text-zinc-500 mt-1">
              Yakin ingin membersihkan file klip video di server dengan kriteria:{' '}
              <strong className="text-rose-600">
                {batasHariPembersihan === 0 ? 'Semua Berkas Klip' : `Lebih dari ${batasHariPembersihan} Hari`}
              </strong>
              ?
            </p>

            <div className="bg-zinc-50 border border-zinc-200 rounded-lg p-3 my-4 text-left text-xs space-y-1">
              <div className="flex justify-between text-zinc-600">
                <span>Direktori Target:</span>
                <span className="font-mono text-zinc-900">storage/clips</span>
              </div>
              <div className="flex justify-between text-zinc-600">
                <span>Pembersihan Temp:</span>
                <span className="font-semibold text-zinc-900">{bersihkanTempJuga ? 'Ya' : 'Tidak'}</span>
              </div>
            </div>

            <div className="flex items-center gap-2 pt-1">
              <button
                type="button"
                disabled={sedangBersihkanStorage}
                onClick={() => setTampilModalKonfirmasiStorage(false)}
                className="w-1/2 py-2 rounded-lg border border-zinc-200 hover:bg-zinc-50 text-zinc-700 font-semibold text-xs transition cursor-pointer disabled:opacity-50"
              >
                Batal
              </button>
              <button
                type="button"
                disabled={sedangBersihkanStorage}
                onClick={eksekusiBersihkanStorage}
                className="w-1/2 py-2 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-semibold text-xs transition cursor-pointer flex items-center justify-center gap-1.5 shadow-xs disabled:opacity-50"
              >
                {sedangBersihkanStorage ? (
                  <>
                    <Loader2 className="size-3.5 animate-spin" />
                    <span>Membersihkan...</span>
                  </>
                ) : (
                  <span>Bersihkan</span>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* MODAL KONFIRMASI KUOTA TERPUSAT (CUSTOM CENTER DIALOG)                    */}
      {/* ========================================================================= */}
      {tampilModalKonfirmasiKuota && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-sm w-full p-6 shadow-2xl relative text-center border border-zinc-200 animate-in fade-in zoom-in-95">
            <button
              type="button"
              disabled={sedangSimpanKuotaGlobal}
              onClick={() => setTampilModalKonfirmasiKuota(false)}
              className="absolute right-3.5 top-3.5 text-zinc-400 hover:text-zinc-700 p-1 rounded-md transition cursor-pointer"
            >
              <X className="size-4" />
            </button>

            <div className="mx-auto size-11 rounded-xl bg-emerald-50 text-[#004D3E] flex items-center justify-center mb-3">
              <SlidersHorizontal className="size-5" />
            </div>

            <h3 className="font-heading text-base font-bold text-zinc-900">
              Konfirmasi Kuota Terpusat
            </h3>
            <p className="text-xs text-zinc-500 mt-1">
              Terapkan batas kuota baru ke <strong className="text-[#004D3E]">seluruh pengguna Free</strong>?
            </p>

            <div className="bg-zinc-50 border border-zinc-200 rounded-lg p-3 my-4 flex items-center justify-between text-left">
              <div>
                <p className="text-[10px] font-bold text-zinc-400 uppercase tracking-wider">Kuota Baru Free Tier</p>
                <p className="text-[11px] text-zinc-600 mt-0.5">Berlaku untuk semua akun Free</p>
              </div>
              <span className="bg-[#004D3E] text-white px-2.5 py-1 rounded-md font-bold font-mono text-sm">
                {Math.max(0, parseInt(kuotaGlobalFree) || 0)} klip
              </span>
            </div>

            <div className="flex items-center gap-2 pt-1">
              <button
                type="button"
                disabled={sedangSimpanKuotaGlobal}
                onClick={() => setTampilModalKonfirmasiKuota(false)}
                className="w-1/2 py-2 rounded-lg border border-zinc-200 hover:bg-zinc-50 text-zinc-700 font-semibold text-xs transition cursor-pointer disabled:opacity-50"
              >
                Batal
              </button>
              <button
                type="button"
                disabled={sedangSimpanKuotaGlobal}
                onClick={eksekusiTerapkanKuotaGlobal}
                className="w-1/2 py-2 rounded-lg bg-[#004D3E] hover:bg-[#00382d] text-white font-semibold text-xs transition cursor-pointer flex items-center justify-center gap-1.5 shadow-xs disabled:opacity-50"
              >
                {sedangSimpanKuotaGlobal ? (
                  <>
                    <Loader2 className="size-3.5 animate-spin" />
                    <span>Menyimpan...</span>
                  </>
                ) : (
                  <span>Terapkan</span>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* MODAL UPGRADE PREMIUM (MIDTRANS SNAP SANDBOX GATEWAY)                     */}
      {/* ========================================================================= */}
      {tampilModalUpgrade && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-md w-full p-6 shadow-2xl border border-zinc-200 relative animate-in fade-in zoom-in-95">
            <button
              type="button"
              disabled={sedangUpgrade}
              onClick={() => {
                setDataSnapMidtrans(null);
                setTampilModalUpgrade(false);
              }}
              className="absolute right-3.5 top-3.5 text-zinc-400 hover:text-zinc-700 p-1 rounded-md transition cursor-pointer"
            >
              <X className="size-4" />
            </button>

            {!dataSnapMidtrans ? (
              <>
                <div className="flex items-center gap-2.5 mb-3">
                  <div className="size-10 rounded-xl bg-amber-50 text-amber-700 flex items-center justify-center shrink-0">
                    <Sparkles className="size-5" />
                  </div>
                  <div>
                    <span className="inline-block px-2 py-0.5 rounded bg-emerald-50 text-[#004D3E] text-[10px] font-bold uppercase tracking-wider">
                      Midtrans Payment Gateway
                    </span>
                    <h3 className="font-heading text-base font-bold text-zinc-900">
                      Upgrade ke SmartCut Premium
                    </h3>
                  </div>
                </div>

                <p className="text-xs text-zinc-500">
                  Dapatkan akses pembuatan klip video tanpa batas dan fitur pro melalui gateway pembayaran Midtrans.
                </p>

                <div className="my-4 p-3.5 rounded-lg bg-zinc-50 border border-zinc-200/80 space-y-2 text-xs">
                  <div className="flex justify-between font-bold text-zinc-900 pb-2 border-b border-zinc-200">
                    <span>Paket Berlangganan (1 Bulan)</span>
                    <span className="text-[#004D3E]">
                      Rp {(pengaturanSistem?.premium_price_idr || 39000).toLocaleString("id-ID")} / bln
                    </span>
                  </div>
                  <p className="text-zinc-600 flex items-center gap-1.5 pt-1">
                    <CheckCircle2 className="size-3.5 text-emerald-600 shrink-0" />
                    <span>Pembuatan klip tanpa batasan kuota (999 klip)</span>
                  </p>
                  <p className="text-zinc-600 flex items-center gap-1.5">
                    <CheckCircle2 className="size-3.5 text-emerald-600 shrink-0" />
                    <span>Hasil video Full HD jernih tanpa watermark</span>
                  </p>
                  <p className="text-zinc-600 flex items-center gap-1.5">
                    <CheckCircle2 className="size-3.5 text-emerald-600 shrink-0" />
                    <span>Auto Subtitle & Terjemahan Bahasa Indonesia</span>
                  </p>
                </div>

                <div className="mb-4">
                  <label className="block text-[11px] font-semibold text-zinc-700 mb-1.5">
                    Pilih Metode Pembayaran:
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    {['QRIS', 'BCA Virtual Account'].map((metode) => (
                      <button
                        key={metode}
                        type="button"
                        onClick={() => setMetodeBayarSnap(metode)}
                        className={`px-3 py-2 rounded-lg border text-xs font-semibold text-left transition cursor-pointer flex items-center justify-between ${
                          metodeBayarSnap === metode
                            ? 'border-[#004D3E] bg-emerald-50/60 text-[#004D3E]'
                            : 'border-zinc-200 bg-white text-zinc-700 hover:bg-zinc-50'
                        }`}
                      >
                        <span>{metode}</span>
                        {metodeBayarSnap === metode && <CheckCircle2 className="size-3.5 text-[#004D3E]" />}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setTampilModalUpgrade(false)}
                    className="flex-1 py-2 rounded-lg border border-zinc-200 hover:bg-zinc-50 text-zinc-700 text-xs font-semibold cursor-pointer"
                  >
                    Nanti Dulu
                  </button>
                  <button
                    type="button"
                    onClick={() => prosesUpgradePremium(metodeBayarSnap)}
                    disabled={sedangUpgrade}
                    className="flex-1 py-2 rounded-lg bg-[#004D3E] hover:bg-[#00382d] text-white text-xs font-semibold cursor-pointer shadow-xs flex items-center justify-center gap-1.5 disabled:opacity-50"
                  >
                    {sedangUpgrade ? (
                      <>
                        <Loader2 className="size-3.5 animate-spin" />
                        <span>Memproses...</span>
                      </>
                    ) : (
                      <>
                        <Wallet className="size-3.5" />
                        <span>Lanjutkan Pembayaran</span>
                      </>
                    )}
                  </button>
                </div>
              </>
            ) : (
              <div className="space-y-4">
                <div className="border-b border-zinc-200 pb-3 pr-6">
                  <div className="flex items-center justify-between">
                    <span className="px-2 py-0.5 rounded bg-emerald-50 text-[#004D3E] text-[10px] font-bold uppercase tracking-wider">
                      Midtrans Payment
                    </span>
                    <span className="font-mono text-[11px] text-zinc-500">{dataSnapMidtrans.order_id}</span>
                  </div>
                  <div className="mt-2 flex items-baseline justify-between">
                    <span className="text-xs text-zinc-500">Total Tagihan</span>
                    <span className="font-heading text-lg font-bold text-[#004D3E]">
                      Rp {(dataSnapMidtrans.amount || 39000).toLocaleString("id-ID")}
                    </span>
                  </div>
                </div>

                <div className="flex rounded-lg bg-zinc-100 p-1 text-xs font-semibold">
                  <button
                    type="button"
                    disabled={sedangUpgrade}
                    onClick={() => gantiTabPembayaranModal('QRIS')}
                    className={`flex-1 py-1.5 rounded-md transition cursor-pointer disabled:opacity-60 ${
                      metodeBayarSnap === 'QRIS' ? 'bg-white text-zinc-900 shadow-2xs' : 'text-zinc-600'
                    }`}
                  >
                    QRIS (GoPay / ShopeePay)
                  </button>
                  <button
                    type="button"
                    disabled={sedangUpgrade}
                    onClick={() => gantiTabPembayaranModal('BCA Virtual Account')}
                    className={`flex-1 py-1.5 rounded-md transition cursor-pointer disabled:opacity-60 ${
                      metodeBayarSnap !== 'QRIS' ? 'bg-white text-zinc-900 shadow-2xs' : 'text-zinc-600'
                    }`}
                  >
                    BCA Virtual Account
                  </button>
                </div>

                {metodeBayarSnap === 'QRIS' ? (
                  <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-4 space-y-3 text-center">
                    <div>
                      <p className="text-xs font-bold text-zinc-800">SMARTCUT PREMIUM</p>
                      <p className="text-[10px] text-zinc-500 font-mono">Order ID: {dataSnapMidtrans.order_id}</p>
                    </div>

                    <div className="mx-auto size-44 bg-white p-2 rounded-lg border border-zinc-200 flex items-center justify-center relative shadow-2xs">
                      {sedangUpgrade && !dataSnapMidtrans.qr_image_url ? (
                        <Loader2 className="size-6 animate-spin text-[#004D3E]" />
                      ) : (
                        <img
                          src={dataSnapMidtrans.qr_image_url}
                          alt={`QRIS ${dataSnapMidtrans.order_id}`}
                          className="w-full h-full object-contain"
                        />
                      )}
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          if (!dataSnapMidtrans.qr_image_url) return;
                          navigator.clipboard?.writeText(dataSnapMidtrans.qr_image_url);
                          tampilkanNotifikasi('URL QRIS berhasil disalin');
                        }}
                        className="flex-1 py-1.5 px-2 rounded-lg border border-zinc-200 bg-white hover:bg-zinc-50 text-zinc-700 text-[11px] font-medium flex items-center justify-center gap-1.5 cursor-pointer shadow-2xs transition"
                        title="Salin URL Gambar QR Code"
                      >
                        <Copy className="size-3.5 text-zinc-500" />
                        <span>Salin URL QR</span>
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          unduhGambarQr(
                            dataSnapMidtrans.order_id,
                            dataSnapMidtrans.qr_image_url
                          )
                        }
                        className="flex-1 py-1.5 px-2 rounded-lg border border-zinc-200 bg-white hover:bg-zinc-50 text-zinc-700 text-[11px] font-medium flex items-center justify-center gap-1.5 cursor-pointer shadow-2xs transition"
                        title="Unduh berkas gambar QRIS (.png)"
                      >
                        <Download className="size-3.5 text-zinc-500" />
                        <span>Download QR</span>
                      </button>
                    </div>

                    <p className="text-[11px] text-zinc-500 leading-relaxed">
                      Pindai kode QRIS di atas melalui aplikasi pembayaran Anda. Status langganan akan aktif otomatis setelah pembayaran berhasil.
                    </p>
                  </div>
                ) : (
                  <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-4 space-y-2.5 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="text-zinc-500">Bank Tujuan</span>
                      <span className="font-bold text-zinc-900">BCA Virtual Account</span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-white border border-zinc-200 flex items-center justify-between">
                      <div>
                        <span className="text-[10px] text-zinc-400 block">Nomor Virtual Account</span>
                        <span className="font-mono text-sm font-bold text-zinc-900 tracking-wider">
                          {dataSnapMidtrans.va_number || 'Memuat nomor VA...'}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          if (!dataSnapMidtrans.va_number) return;
                          navigator.clipboard?.writeText(dataSnapMidtrans.va_number);
                          tampilkanNotifikasi('Nomor Virtual Account disalin');
                        }}
                        className="px-2 py-1 rounded bg-zinc-100 hover:bg-zinc-200 text-zinc-700 text-[11px] font-medium flex items-center gap-1 cursor-pointer"
                      >
                        <Copy className="size-3" />
                        <span>Salin</span>
                      </button>
                    </div>
                    <p className="text-[11px] text-zinc-500 leading-relaxed">
                      Selesaikan pembayaran ke nomor Virtual Account di atas. Status langganan akan aktif otomatis setelah pembayaran diterima.
                    </p>
                  </div>
                )}

                <div className="pt-1">
                  <button
                    type="button"
                    disabled={sedangUpgrade}
                    onClick={() => cekStatusMidtrans(dataSnapMidtrans.order_id, false)}
                    className="w-full py-2.5 rounded-lg bg-[#004D3E] hover:bg-[#00382d] text-white text-xs font-semibold cursor-pointer shadow-xs flex items-center justify-center gap-1.5 disabled:opacity-50 transition"
                  >
                    <RefreshCw className={`size-3.5 ${sedangUpgrade ? 'animate-spin' : ''}`} />
                    <span>{sedangUpgrade ? 'Memeriksa Status Pembayaran...' : 'Cek Status Pembayaran'}</span>
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
