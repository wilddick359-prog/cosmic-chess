# -*- coding: utf-8 -*-
# Статический сервер для тест-страниц _test_*.html.
# Встроенный браузер Koda открывает только http/https — file:// не работает,
# поэтому тесты нужно подавать по HTTP. Запуск: python serve_tests.py [порт]
# (или двойной клик по serve_tests.bat). Порт по умолчанию 8799.
import functools
import http.server
import os
import socket
import socketserver
import sys

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8799
ROOT = os.path.dirname(os.path.abspath(__file__))

# Автозапуск (pythonw без консоли): stdout=None — пишем лог в файл.
if sys.stdout is None:
    sys.stdout = open(os.path.join(ROOT, 'serve_tests.log'), 'a', encoding='utf-8')
    sys.stderr = sys.stdout

# Порт занят — значит сервер уже работает, молча выходим.
_probe = socket.socket()
_probe.settimeout(1)
try:
    _probe.connect(('127.0.0.1', PORT))
    print('Порт %d уже занят — сервер тестов запущен ранее.' % PORT)
    sys.exit(0)
except (ConnectionRefusedError, OSError):
    pass
finally:
    _probe.close()

handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
socketserver.TCPServer.allow_reuse_address = True

with socketserver.ThreadingTCPServer(('127.0.0.1', PORT), handler) as httpd:
    tests = sorted(f for f in os.listdir(ROOT)
                   if f.startswith('_test_') and f.endswith('.html'))
    print('Тест-сервер: http://127.0.0.1:%d/' % PORT)
    if tests:
        print('Доступные тесты:')
        for t in tests:
            # ?cb=N — сброс кэша стилей/скриптов при повторном открытии
            print('  http://127.0.0.1:%d/%s?cb=1' % (PORT, t))
    else:
        print('Тест-страниц _test_*.html не найдено.')
    print('Ctrl+C — остановить.')
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass