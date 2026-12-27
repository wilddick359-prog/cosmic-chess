@echo off
chcp 65001 >nul
cd /d "%~dp0"
"C:\Users\Admin\AppData\Local\Python\pythoncore-3.14-64\python.exe" deploy.py %*
echo.
pause
