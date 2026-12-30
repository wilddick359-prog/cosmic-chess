# -*- coding: utf-8 -*-
"""
WSGI-адаптер «Космических Шахмат» для PythonAnywhere (и любого WSGI-хостинга).

PythonAnywhere запускает сайт через WSGI (mod_wsgi), а не через собственный
HTTP-сервер из net_server.py. Этот файл принимает запросы от WSGI и передаёт
их тому же коду net_server.Handler (все маршруты /api/*), а статику
(index.html, game.js, ...) отдаёт напрямую из папки проекта.

Особенности бесплатного тарифа PythonAnywhere (1 web-worker):
  - длинный опрос дуэли (10 сек) отключён: SHORT_POLL = True — сервер отвечает
    сразу, а клиент сам выдерживает паузу между опросами (флаг shortPoll);
  - состояние (лобби, дуэли) хранится в памяти процесса — как и у обычного
    сервера; при перезагрузке сайта оно сбрасывается.
"""
import io
import os
import sys
import threading
import time
import traceback
from http import HTTPStatus
from urllib.parse import unquote

# Каталог с исходниками игры. На PythonAnywhere WSGI-файл лежит в /var/www/,
# а исходники — в рабочей папке (/home/<user>/...), поэтому добавляем свой
# каталог в sys.path: тогда net_server.py находится независимо от того,
# как именно вызвали import (из /var/www или из папки проекта).
APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

# Прячем LAN-подсказку «другие устройства в этой же Wi-Fi сети»
os.environ.setdefault('COSMIC_HOSTED', '1')

import net_server as ns  # noqa: E402

ns.SHORT_POLL = True
ns.LAN_IP = None

_cleanup_started = False
_cleanup_guard = threading.Lock()


def _ensure_cleanup():
    """Фоновый поток очистки (ROOM_TTL) — один раз на процесс."""
    global _cleanup_started
    if _cleanup_started:
        return
    with _cleanup_guard:
        if _cleanup_started:
            return
        _cleanup_started = True
        threading.Thread(target=ns.cleanup_loop, daemon=True).start()


# Какие файлы можно отдавать как статику (остальное — 404)
MIME = {
    '.html': 'text/html; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.gif': 'image/gif',
    '.svg': 'image/svg+xml',
    '.ico': 'image/x-icon',
}


class _Headers:
    """Мини-замена http.client.HTTPMessage для net_server.Handler."""

    def __init__(self, environ):
        self._env = environ

    def get(self, name, default=None):
        key = name.upper().replace('-', '_')
        if key == 'CONTENT_LENGTH':
            v = self._env.get('CONTENT_LENGTH')
            return v if v not in (None, '') else default
        if key == 'CONTENT_TYPE':
            return self._env.get('CONTENT_TYPE') or default
        return self._env.get('HTTP_' + key, default)


class _WSGIRequest(ns.Handler):
    """Тот же Handler, что и в net_server.py, но без сокета: запрос приходит
    из WSGI, а ответ складывается в память (статус + заголовки + тело)."""

    def __init__(self, environ, body):
        # BaseHTTPRequestHandler.__init__ не вызываем — он читает сокет
        self.environ = environ
        self.command = (environ.get('REQUEST_METHOD') or 'GET').upper()
        path = environ.get('PATH_INFO') or '/'
        qs = environ.get('QUERY_STRING') or ''
        self.path = path + ('?' + qs if qs else '')
        self.request_version = environ.get('SERVER_PROTOCOL') or 'HTTP/1.1'
        self.client_address = (environ.get('REMOTE_ADDR') or '127.0.0.1', 0)
        self.directory = ns.ROOT
        self.headers = _Headers(environ)
        self.rfile = io.BytesIO(body)
        self.wfile = io.BytesIO()
        self._status = 200
        self._headers = []

    # --- перехват ответа (BaseHTTPRequestHandler пишет в сокет) ---
    def send_response(self, code, message=None):
        self._status = code

    def send_response_only(self, code, message=None):
        self._status = code

    def send_header(self, keyword, value):
        # Hop-by-hop заголовки WSGI-сервер выставляет сам (wsgiref на них ругается)
        if keyword.lower() in ('connection', 'keep-alive', 'transfer-encoding'):
            return
        self._headers.append((keyword, value))

    def end_headers(self):
        pass

    def address_string(self):
        return self.client_address[0]

    def log_date_time_string(self):
        return time.strftime('%d/%b/%Y %H:%M:%S')

    def log_message(self, fmt, *args):
        # На PythonAnywhere свои access/error-логи — свой файл не пишем
        pass


def _api_response(environ, body):
    """Выполнить /api/*-запрос тем же кодом, что и в net_server.py."""
    req = _WSGIRequest(environ, body)
    try:
        if req.command == 'GET':
            req.do_GET()
        elif req.command == 'POST':
            req.do_POST()
        elif req.command == 'OPTIONS':
            req.do_OPTIONS()
        else:
            return (405,
                    [('Content-Type', 'application/json; charset=utf-8')],
                    b'{"ok": false, "error": "method not allowed"}')
    except Exception:
        traceback.print_exc()
        return (500,
                [('Content-Type', 'application/json; charset=utf-8')],
                b'{"ok": false, "error": "internal error"}')
    return req._status, req._headers, req.wfile.getvalue()


def _static_response(path):
    """Отдать статику из папки проекта (только безопасные расширения)."""
    rel = unquote(path or '/')
    if rel in ('', '/'):
        rel = '/index.html'
    root = os.path.realpath(ns.ROOT)
    full = os.path.realpath(os.path.join(root, rel.lstrip('/')))
    if not (full == root or full.startswith(root + os.sep)):
        return 403, [('Content-Type', 'text/plain; charset=utf-8')], b'forbidden'
    if os.path.isdir(full):
        full = os.path.join(full, 'index.html')
    ext = os.path.splitext(full)[1].lower()
    if ext not in MIME or not os.path.isfile(full):
        return 404, [('Content-Type', 'text/plain; charset=utf-8')], b'not found'
    with open(full, 'rb') as f:
        data = f.read()
    headers = [('Content-Type', MIME[ext]),
               ('Content-Length', str(len(data))),
               ('Cache-Control', 'no-cache')]
    return 200, headers, data


def _assetlinks_response():
    """Отдать /.well-known/assetlinks.json — файл проверки домена для TWA
    (Google Play / Trusted Web Activity). Файл лежит в корне проекта."""
    full = os.path.join(ns.ROOT, '.well-known', 'assetlinks.json')
    if not os.path.isfile(full):
        return 404, [('Content-Type', 'text/plain; charset=utf-8')], b'not found'
    with open(full, 'rb') as f:
        data = f.read()
    return 200, [('Content-Type', 'application/json; charset=utf-8'),
                 ('Content-Length', str(len(data))),
                 ('Cache-Control', 'no-cache')], data


def application(environ, start_response):
    """Точка входа WSGI (PythonAnywhere: from pa_wsgi import application)."""
    _ensure_cleanup()
    path = environ.get('PATH_INFO') or '/'
    method = (environ.get('REQUEST_METHOD') or 'GET').upper()

    if path == '/.well-known/assetlinks.json':
        status, headers, data = _assetlinks_response()
        start_response('%d %s' % (status, HTTPStatus(status).phrase), headers)
        return [data]

    if path.startswith('/api/'):
        try:
            length = int(environ.get('CONTENT_LENGTH') or 0)
        except ValueError:
            length = 0
        body = environ['wsgi.input'].read(length) if length > 0 else b''
        status, headers, data = _api_response(environ, body)
    else:
        status, headers, data = _static_response(path)

    try:
        phrase = HTTPStatus(status).phrase
    except ValueError:
        phrase = 'OK'
    start_response('%d %s' % (status, phrase), headers)
    if method == 'HEAD':
        return [b'']
    return [data]
