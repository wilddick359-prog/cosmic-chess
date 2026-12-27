@echo off
REM ============================================================
REM  Постоянный туннель для Космических Шахмат (Tailscale Funnel)
REM  1) поднимает игровой сервер net_server.py (порт 8765), если не запущен
REM  2) включает фоновый Funnel на 8765 -> постоянный URL *.ts.net
REM  Запускается автоматически при входе в Windows (start_tunnel.vbs)
REM ============================================================
cd /d "%~dp0"
set TS="C:\Program Files\Tailscale\tailscale.exe"

REM 1) Игровой сервер: запустить, если не отвечает
curl -s -o nul --max-time 3 http://127.0.0.1:8765/api/ping || (
  start "" /min pythonw net_server.py
  timeout /t 3 /nobreak >nul
)

REM 2) Фоновый Funnel (идемпотентно: если уже работает — команда просто подтвердит)
%TS% funnel --bg 8765 >nul 2>&1