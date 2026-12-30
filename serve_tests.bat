@echo off
rem Тест-сервер для _test_*.html (порт 8799). Окно не закрывать, пока тесты нужны.
cd /d "%~dp0"
python serve_tests.py
pause