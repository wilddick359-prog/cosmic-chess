# -*- coding: utf-8 -*-
"""Проверка upload_pa.py на локальном «моке» API PythonAnywhere.

Поднимаем wsgiref-сервер, изображающий https://www.pythonanywhere.com:
  * /api/v0/user/<u>/cpu/, /default_python3_version/, /webapps/,
  * POST /files/path<...> (multipart, поле content),
  * PATCH /webapps/<domain>/, POST /webapps/<domain>/reload/,
  * плюс сам «сайт»: /api/ping и /.
Затем вызываем upload_pa.main() с подменённым транспортом и проверяем,
что все файлы дошли, конфигурация выставлена и WSGI-файл записан.
"""
import io
import json
import os
import shutil
import sys
import threading
import urllib.parse
from wsgiref.simple_server import make_server

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import upload_pa  # noqa: E402

PORT = 8810
USER = 'testuser'
TOKEN = 'secret-token'
DOMAIN = USER + '.pythonanywhere.com'
FS = os.path.join(HERE, '_mock_pa_fs')
shutil.rmtree(FS, ignore_errors=True)
os.makedirs(FS)

state = {'webapps': [], 'source_directory': None, 'python_version': None,
         'reloaded': 0, 'created': 0}


def parse_multipart(ctype, body):
    boundary = ctype.split('boundary=')[1].strip().encode()
    parts = body.split(b'--' + boundary)
    for p in parts:
        if b'name="content"' in p:
            i = p.find(b'\r\n\r\n')
            data = p[i + 4:]
            if data.endswith(b'\r\n'):
                data = data[:-2]
            return data
    return b''


def app(environ, start_response):
    path = environ.get('PATH_INFO') or '/'
    method = environ.get('REQUEST_METHOD')
    auth = environ.get('HTTP_AUTHORIZATION', '')
    body = b''
    try:
        n = int(environ.get('CONTENT_LENGTH') or 0)
    except ValueError:
        n = 0
    if n:
        body = environ['wsgi.input'].read(n)

    def js(obj, status='200 OK'):
        data = json.dumps(obj).encode('utf-8')
        start_response(status, [('Content-Type', 'application/json'),
                                ('Content-Length', str(len(data)))])
        return [data]

    # ---- «сайт»
    if path == '/api/ping':
        return js({'ok': True, 'time': 1.0, 'serverIp': None, 'port': 8765})
    if path == '/':
        data = '<html><h1>КОСМИЧЕСКИЕ ШАХМАТЫ</h1></html>'.encode('utf-8')
        start_response('200 OK', [('Content-Type', 'text/html; charset=utf-8'),
                                  ('Content-Length', str(len(data)))])
        return [data]

    # ---- API
    if auth != 'Token ' + TOKEN:
        return js({'detail': 'Invalid token'}, '401 Unauthorized')
    prefix = '/api/v0/user/%s' % USER
    if not path.startswith(prefix):
        return js({'detail': 'not found'}, '404 Not Found')
    sub = path[len(prefix):]

    if sub == '/cpu/' and method == 'GET':
        return js({'daily_cpu_limit_seconds': 100,
                   'daily_cpu_total_usage_seconds': 1.5,
                   'next_reset_time': '2026-12-24T00:00:00'})
    if sub == '/default_python3_version/' and method == 'GET':
        return js({'default_python3_version': '3.13',
                   'available_python3_versions': ['3.10', '3.11', '3.12', '3.13']})
    if sub == '/webapps/' and method == 'GET':
        return js(state['webapps'])
    def parse_payload(environ, body):
        """Тело может быть JSON или form-encoded (как шлёт upload_pa.py)."""
        ctype = (environ.get('CONTENT_TYPE') or '').lower()
        text = body.decode('utf-8', 'replace')
        if 'json' in ctype:
            return json.loads(text or '{}')
        return {k: v[0] for k, v in urllib.parse.parse_qs(text).items()}

    if sub == '/webapps/' and method == 'POST':
        payload = parse_payload(environ, body)
        state['webapps'].append(payload.get('domain_name'))
        state['python_version'] = payload.get('python_version')
        state['created'] += 1
        return js({'domain_name': payload.get('domain_name')}, '201 Created')
    if sub.startswith('/webapps/') and sub.endswith('/reload/') and method == 'POST':
        state['reloaded'] += 1
        return js({})
    if sub.startswith('/webapps/') and method == 'PATCH':
        payload = parse_payload(environ, body)
        state['source_directory'] = payload.get('source_directory')
        if payload.get('python_version'):
            state['python_version'] = payload.get('python_version')
        return js({})
    if sub.startswith('/files/path'):
        remote = urllib.parse.unquote(sub[len('/files/path'):])
        data = parse_multipart(environ.get('CONTENT_TYPE', ''), body)
        local = os.path.join(FS, remote.lstrip('/').replace('/', os.sep))
        os.makedirs(os.path.dirname(local), exist_ok=True)
        existed = os.path.isfile(local)
        with open(local, 'wb') as f:
            f.write(data)
        return js({}, '200 OK' if existed else '201 Created')
    return js({'detail': 'not found', 'sub': sub}, '404 Not Found')


srv = make_server('127.0.0.1', PORT, app)
threading.Thread(target=srv.serve_forever, daemon=True).start()

# --- подменяем транспорт: https://<host>/... -> http://127.0.0.1:PORT/...
orig_http = upload_pa.http


def fake_http(method, url, headers=None, body=None, timeout=60):
    for host in list(upload_pa.HOSTS) + [DOMAIN]:
        url = url.replace('https://' + host, 'http://127.0.0.1:%d' % PORT)
    return orig_http(method, url, headers, body, timeout)


upload_pa.http = fake_http
os.environ['PA_USERNAME'] = USER
os.environ['PA_TOKEN'] = TOKEN

rc = upload_pa.main()

print()
print('--- проверки ---')
checks = []
checks.append(('код возврата 0', rc == 0, rc))
checks.append(('веб-приложение создано', state['created'] == 1, state['created']))
checks.append(('source_directory', state['source_directory'] ==
               '/home/%s/cosmic-chess' % USER, state['source_directory']))
checks.append(('python_version', state['python_version'] == 'python313',
               state['python_version']))
checks.append(('reload вызван', state['reloaded'] == 1, state['reloaded']))
for name in upload_pa.FILES:
    local = os.path.join(HERE, name)
    remote = os.path.join(FS, 'home', USER, 'cosmic-chess', name)
    same = os.path.isfile(remote) and \
        open(remote, 'rb').read() == open(local, 'rb').read()
    checks.append(('файл ' + name, same, ''))
wsgi_remote = os.path.join(FS, 'var', 'www', '%s_wsgi.py' % DOMAIN.replace('.', '_'))
checks.append(('WSGI-файл записан', os.path.isfile(wsgi_remote), wsgi_remote))

bad = 0
for name, cond, info in checks:
    print(('  PASS  ' if cond else '  FAIL  ') + name + ('' if cond else '  ' + str(info)))
    bad += 0 if cond else 1

srv.shutdown()
shutil.rmtree(FS, ignore_errors=True)
print()
print('RESULT: %d PASS, %d FAIL' % (len(checks) - bad, bad))
sys.exit(1 if bad else 0)