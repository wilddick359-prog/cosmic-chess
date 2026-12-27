# -*- coding: utf-8 -*-
# Останавливает локальный WSGI-сервер (порт 8800), запущенный _run_pa_local.py
import subprocess
import sys

PS = r"""
$procs = Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
    Where-Object { $_.CommandLine -like '*_run_pa_local.py*' }
if (-not $procs) { 'not running'; exit 0 }
foreach ($p in $procs) {
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    'stopped ' + $p.ProcessId
}
"""
r = subprocess.run(['powershell', '-NoProfile', '-Command', PS],
                   capture_output=True, text=True)
sys.stdout.write(r.stdout)
if r.stderr.strip():
    sys.stderr.write(r.stderr[:500])
