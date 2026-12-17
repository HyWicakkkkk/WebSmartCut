@echo off
title SmartCut Server Launcher
echo ============================================================
echo   SMARTCUT - MENJALANKAN BACKEND & CLOUDFLARE TUNNEL
echo ============================================================
echo.

echo [1/2] Menyalakan Backend Python (Port 8000)...
start "SmartCut Backend (Port 8000)" cmd /k "cd /d C:\Users\ASUS\.gemini\antigravity\scratch\web-smartcut\backend && .venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000"

timeout /t 2 /nobreak >nul

echo [2/2] Menyalakan Cloudflare Tunnel (HTTPS Publik)...
start "SmartCut Cloudflare Tunnel" cmd /k "cloudflared tunnel --url http://127.0.0.1:8000"

echo.
echo SELESAI! Dua jendela terminal sudah dibuka.
echo - Biarkan kedua jendela tersebut tetap terbuka selama web dipakai.
echo - Jika URL .trycloudflare.com berubah, update VITE_API_URL di Vercel lalu Redeploy.
echo - Akses web di: https://web-smart-cut.vercel.app
echo.
pause
