#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Загрузка «Космических Шахмат» на PythonAnywhere через официальный REST API.

Что делает скрипт:
  1) проверяет токен и находит хост аккаунта (www или eu);
  2) загружает файлы игры в /home/<username>/cosmic-chess;
  3) создаёт веб-приложение <username>.pythonanywhere.com (если его ещё нет)
     и прописывает source directory + версию Python;
  4) записывает WSGI-файл (содержимое pa_wsgi_config.py);
  5) делает Reload и проверяет сайт через /api/ping.

Токен: PythonAnywhere → Account → API Token → Create new API token.
Скрипт берёт его из (в порядке приоритета):
  * переменной окружения PA_TOKEN;
  * файла pa_token.txt рядом со скриптом (одна строка — сам токен);
  * интерактивного ввода.
Имя пользователя — из PA_USERNAME, pa_username.txt или спросит интерактивно.

Запуск:
    python upload_pa.py            — залить всё, настроить и перезагрузить
    python upload_pa.py check      — только проверить токен и показать веб-приложения
    python upload_pa.py files      — только залить файлы (без веб-приложения)
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

# Windows-консоль (cp1251) не умеет печатать «→» — переводим вывод в UTF-8
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

ROOT = os.path.dirname(os.path.abspath(__file__))
TOKEN_FILE = os.path.join(ROOT, 'pa_token.txt')
USER_FILE = os.path.join(ROOT, 'pa_username.txt')
CONFIG_FILE = os.path.join(ROOT, 'pa_wsgi_config.py')

FILES = ['net_server.py', 'pa_wsgi.py',
         'index.html', 'style.css', 'engine.js', 'game.js',
         'game_full.html',
         'manifest.json', 'icon-192.png', 'icon-512.png', 'icon-1024.png',
         '.well-known/assetlinks.json', 'privacy.html']

HOSTS = ['www.pythonanywhere.com', 'eu.pythonanywhere.com']

PASS = 0
FAIL = 0


def ok(name):
    global PASS
    PASS += 1
    print('  OK    ' + name)


def fail(name, info=''):
    global FAIL
    FAIL += 1
    print('  FAIL  ' + name + (('  ' + str(info)[:300]) if info else ''))


# ---------------------------------------------------------------- HTTP
def http(method, url, headers=None, body=None, timeout=60):
    req = urllib.request.Request(url, data=body, headers=headers or {},
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return 0, str(e).encode('utf-8', 'replace')


class Api:
    def __init__(self, username, token, host):
        self.username = username
        self.token = token
        self.host = host
        self.base = 'https://%s/api/v0/user/%s' % (host, username)

    def request(self, method, path, json_body=None, raw=None, content_type=None,
                timeout=60):
        url = self.base + path
        headers = {'Authorization': 'Token ' + self.token}
        body = None
        if json_body is not None:
            body = json.dumps(json_body).encode('utf-8')
            headers['Content-Type'] = 'application/json'
        elif raw is not None:
            body = raw
            headers['Content-Type'] = content_type
        status, data = http(method, url, headers, body, timeout)
        parsed = None
        if data:
            try:
                parsed = json.loads(data.decode('utf-8'))
            except Exception:
                parsed = None
        return status, parsed, data

    def text(self, data):
        return (data or b'').decode('utf-8', 'replace')[:300]


# ---------------------------------------------------------- учётные данные
def read_secret(env_name, file_path):
    """Значение из переменной окружения или файла (без интерактивного ввода —
    скрипт должен работать и из автоматического запуска)."""
    v = (os.environ.get(env_name) or '').strip()
    if v:
        return v
    if os.path.isfile(file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            v = f.read().strip()
        if v:
            return v
    return None


def token_help():
    print()
    print('Нужен токен PythonAnywhere (бесплатно):')
    print('  1) Войдите: https://www.pythonanywhere.com/')
    print('  2) Account → API Token → Create new API token')
    print('  3) Положите токен в файл pa_token.txt рядом со скриптом')
    print('     (или задайте переменную окружения PA_TOKEN)')
    print('  4) Имя пользователя — в pa_username.txt (или PA_USERNAME)')
    print()


def detect_host(username, token):
    """Найти хост аккаунта (www или eu) запросом /cpu/."""
    # Заголовок Authorization должен быть ASCII — иначе urllib упадёт
    try:
        token.encode('ascii')
    except UnicodeEncodeError:
        return (None, 'Токен содержит не-ASCII символы — похоже, в pa_token.txt '
                      'не сам токен. Вставьте строку из Account → API Token '
                      '(латиница и цифры).')
    for host in HOSTS:
        api = Api(username, token, host)
        status, parsed, data = api.request('GET', '/cpu/', timeout=30)
        if status == 200:
            return api
        if status == 401:
            return ('auth', 'Токен не подошёл (401): ' + api.text(data))
    return (None, 'Не удалось подключиться ни к www, ни к eu. '
                  'Проверьте интернет и имя пользователя.')


# -------------------------------------------------------------- загрузка
def upload_file(api, remote_path, data):
    """POST /files/path<path> — multipart с полем content."""
    boundary = '----KodaPA' + uuid.uuid4().hex
    filename = os.path.basename(remote_path)
    head = ('--%s\r\n'
            'Content-Disposition: form-data; name="content"; filename="%s"\r\n'
            'Content-Type: application/octet-stream\r\n\r\n'
            % (boundary, filename)).encode('utf-8')
    tail = ('\r\n--%s--\r\n' % boundary).encode('utf-8')
    path = urllib.parse.quote(remote_path, safe='/')
    return api.request('POST', '/files/path' + path,
                       raw=head + data + tail,
                       content_type='multipart/form-data; boundary=' + boundary,
                       timeout=120)


def upload_all(api):
    app_dir = '/home/%s/cosmic-chess' % api.username
    print('Загружаю файлы в %s ...' % app_dir)
    all_ok = True
    for name in FILES:
        local = os.path.join(ROOT, name)
        if not os.path.isfile(local):
            fail(name, 'нет файла локально')
            all_ok = False
            continue
        with open(local, 'rb') as f:
            data = f.read()
        status, parsed, body = upload_file(api, app_dir + '/' + name, data)
        if status in (200, 201):
            ok('%s (%d байт)' % (name, len(data)))
        else:
            fail('%s -> HTTP %s' % (name, status), api.text(body))
            all_ok = False
    return all_ok, app_dir


# ---------------------------------------------------------- веб-приложение
def norm_python(v):
    """'3.13' -> 'python313', 'python313' -> 'python313'."""
    s = str(v).strip().lower()
    if s.startswith('python'):
        return s
    return 'python' + s.replace('.', '')


def pick_python(api):
    """Выбрать самую свежую доступную версию Python 3 (не ниже 3.10)."""
    status, parsed, body = api.request('GET', '/default_python3_version/')
    versions = []
    if status == 200 and isinstance(parsed, dict):
        versions = parsed.get('available_python3_versions') or []
        if not versions and parsed.get('default_python3_version'):
            versions = [parsed['default_python3_version']]
    cand = []
    for v in versions:
        s = str(v).strip()
        digits = s.lower().replace('python', '').replace('.', '')
        if digits.isdigit() and len(digits) >= 2:
            cand.append((int(digits), norm_python(s)))
    if not cand:
        return 'python310'
    cand.sort()
    # на всякий случай не берём версии старше 3.10
    good = [c for c in cand if c[0] >= 310] or cand
    return good[-1][1]


def list_webapps(api):
    status, parsed, body = api.request('GET', '/webapps/')
    if status != 200:
        return None, 'HTTP %s: %s' % (status, api.text(body))
    domains = []
    if isinstance(parsed, list):
        for item in parsed:
            if isinstance(item, str):
                domains.append(item)
            elif isinstance(item, dict):
                d = item.get('domain_name') or item.get('domain')
                if d:
                    domains.append(d)
    return domains, None


def ensure_webapp(api, python_version):
    domain = '%s.pythonanywhere.com' % api.username
    domains, err = list_webapps(api)
    if domains is None:
        fail('список веб-приложений', err)
        return None
    print('Веб-приложения аккаунта: %s' % (', '.join(domains) or 'нет'))

    if domain not in domains:
        print('Создаю веб-приложение %s (manual configuration, %s)...'
              % (domain, python_version))
        # API ждёт form-encoded (JSON-тело даёт missing_domain_name_error)
        status, parsed, body = api.request(
            'POST', '/webapps/',
            raw=urllib.parse.urlencode({'domain_name': domain,
                                        'python_version': python_version}).encode(),
            content_type='application/x-www-form-urlencoded')
        if status in (200, 201):
            ok('веб-приложение создано')
        elif status == 409 or 'already' in api.text(body).lower():
            ok('веб-приложение уже существует')
        else:
            fail('создание веб-приложения -> HTTP %s' % status, api.text(body))
            return None
    else:
        ok('веб-приложение уже существует')

    # source directory (form-encoded). Версию Python PATCH не принимает в
    # формате "python313" — она уже выставлена при создании веб-приложения.
    app_dir = '/home/%s/cosmic-chess' % api.username
    status, parsed, body = api.request(
        'PATCH', '/webapps/%s/' % domain,
        raw=urllib.parse.urlencode({'source_directory': app_dir}).encode(),
        content_type='application/x-www-form-urlencoded')
    if status not in (200, 204):
        fail('настройка веб-приложения -> HTTP %s' % status, api.text(body))
    else:
        ok('конфигурация: source_directory=%s' % app_dir)
    return domain


def write_wsgi(api, domain):
    """Записать WSGI-файл через Files API (он лежит в /var/www).

    ВАЖНО: PythonAnywhere называет активный WSGI-файл в нижнем регистре —
    /var/www/boris1985_pythonanywhere_com_wsgi.py, даже если в адресе сайта
    имя с большой буквы. Файл с большой буквы хостинг не читает."""
    with open(CONFIG_FILE, 'rb') as f:
        content = f.read()
    remote = '/var/www/%s_wsgi.py' % domain.lower().replace('.', '_')
    status, parsed, body = upload_file(api, remote, content)
    if status in (200, 201):
        ok('WSGI-файл записан: %s' % remote)
        # Убираем возможный дубль с заглавной буквой (от прошлых запусков)
        wrong = '/var/www/%s_wsgi.py' % domain.replace('.', '_')
        if wrong != remote:
            api.request('DELETE', '/files/path' + wrong)
        return True
    fail('WSGI-файл через API -> HTTP %s' % status, api.text(body))
    print()
    print('  Автоматически записать %s не удалось.' % remote)
    print('  Сделайте вручную (1 минута):')
    print('    Web → %s → WSGI configuration file → Edit' % domain)
    print('    удалите всё содержимое и вставьте содержимое файла pa_wsgi_config.py')
    print('    → Save → зелёная кнопка Reload.')
    print()
    return False


def reload_app(api, domain):
    status, parsed, body = api.request('POST', '/webapps/%s/reload/' % domain)
    if status in (200, 204):
        ok('Reload отправлен')
        return True
    fail('Reload -> HTTP %s' % status, api.text(body))
    return False


def verify(domain, timeout=90):
    """Подождать, пока сайт оживёт, и проверить /api/ping и главную."""
    url = 'https://%s' % domain
    print('Проверяю %s ...' % url)
    t0 = time.time()
    last = ''
    while time.time() - t0 < timeout:
        status, data = http('GET', url + '/api/ping', timeout=20)
        text = data.decode('utf-8', 'replace')
        if status == 200:
            try:
                d = json.loads(text)
            except Exception:
                d = None
            if isinstance(d, dict) and d.get('ok'):
                ok('/api/ping -> 200, serverIp=%r' % d.get('serverIp'))
                if d.get('serverIp') is not None:
                    fail('serverIp должен быть null на хостинге', d.get('serverIp'))
                st2, body2 = http('GET', url + '/', timeout=20)
                html = body2.decode('utf-8', 'replace')
                if st2 == 200 and ('КОСМИЧЕСКИЕ ШАХМАТЫ' in html or 'Cosmic' in html):
                    ok('главная страница отдаёт игру')
                else:
                    fail('главная страница -> HTTP %s' % st2, html[:120])
                return True
        last = 'HTTP %s %s' % (status, text[:120])
        time.sleep(3)
    fail('сайт не ответил за %d сек' % timeout, last)
    return False


# ------------------------------------------------------------------ main
def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    mode = args[0].lower() if args else 'deploy'

    username = read_secret('PA_USERNAME', USER_FILE)
    token = read_secret('PA_TOKEN', TOKEN_FILE)
    if not username or not token:
        token_help()
        return 1

    api = detect_host(username, token)
    if isinstance(api, tuple):
        kind, msg = api
        print('ОШИБКА: ' + msg)
        return 1
    print('Аккаунт: %s @ %s' % (username, api.host))

    status, cpu, _ = api.request('GET', '/cpu/')
    if status == 200 and isinstance(cpu, dict):
        print('CPU сегодня: %.1f / %s сек'
              % (float(cpu.get('daily_cpu_total_usage_seconds') or 0),
                 cpu.get('daily_cpu_limit_seconds')))

    if mode == 'check':
        domains, err = list_webapps(api)
        print('Веб-приложения: %s' % (domains if domains is not None else err))
        print('Python 3: %s' % pick_python(api))
        return 0

    all_ok, app_dir = upload_all(api)
    if mode == 'files' or not all_ok:
        return 0 if all_ok else 2

    pyver = pick_python(api)
    domain = ensure_webapp(api, pyver)
    if not domain:
        return 2

    wsgi_ok = write_wsgi(api, domain)
    reload_app(api, domain)

    print()
    if not wsgi_ok:
        print('Файлы загружены, но WSGI-файл нужно вставить вручную (см. выше),')
        print('после этого нажмите Reload. Сайт: https://%s/' % domain)
        return 3

    good = verify(domain)
    print()
    print('ИТОГ: %d OK, %d FAIL' % (PASS, FAIL))
    if good:
        print('САЙТ РАБОТАЕТ: https://%s/' % domain)
        return 0
    print('Сайт пока не отвечает. Web → Error log на PythonAnywhere покажет причину.')
    return 2


if __name__ == '__main__':
    sys.exit(main())