# -*- coding: utf-8 -*-
"""Сквозная проверка архива pa_upload.zip в раскладке PythonAnywhere.

Симулируем хостинг полностью:
  * распаковываем pa_upload.zip в чистую «рабочую папку» (/home/<user>/cosmic-chess);
  * кладём WSGI-файл (как pa_wsgi_config.py) в отдельный «/var/www»;
  * поднимаем однопоточный WSGI-сервер (1 web-worker, как на free-тарифе);
  * прогоняем основной сценарий: лобби → боты → вызов → короткий опрос →
    снимок → намерение → выход.

Запуск:  python _test_pa_e2e.py
"""
import io
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
ZIP_NAME = os.path.join(ROOT, 'pa_upload.zip')
WORK = os.path.join(ROOT, '_pa_e2e')
APPDIR = os.path.join(WORK, 'cosmic-chess')   # «рабочая папка» на хостинге
VARWWW = os.path.join(WORK, 'varwww')         # «/var/www» с WSGI-файлом
PORT = 8802
BASE = 'http://127.0.0.1:%d' % PORT

PASS = 0
FAIL = 0


def check(name, cond, info=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print('  PASS  ' + name)
    else:
        FAIL += 1
        print('  FAIL  ' + name + ('  ' + str(info)[:200] if info else ''))


def api(path, body=None, timeout=10):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(BASE + path, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode('utf-8')
            try:
                return r.status, json.loads(raw)
            except Exception:
                return r.status, raw
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'ignore')
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw


# ---------------------------------------------------------------- подготовка
if not os.path.isfile(ZIP_NAME):
    raise SystemExit('Нет %s — сначала выполните: python deploy_pa.py' % ZIP_NAME)

shutil.rmtree(WORK, ignore_errors=True)
os.makedirs(APPDIR)
os.makedirs(VARWWW)
with zipfile.ZipFile(ZIP_NAME) as z:
    z.extractall(APPDIR)

# WSGI-файл так же, как его вставляет пользователь в веб-интерфейсе PA
with io.open(os.path.join(VARWWW, 'cosmic_chess_wsgi.py'), 'w', encoding='utf-8') as f:
    f.write(
        '# -*- coding: utf-8 -*-\n'
        'import sys\n'
        "path = r'%s'\n" % APPDIR.replace('\\', '\\\\') + '\n'
        'if path not in sys.path:\n'
        '    sys.path.append(path)\n'
        'from pa_wsgi import application\n'
    )

server_code = (
    'import sys\n'
    "sys.path.insert(0, r'%s')\n" % VARWWW.replace('\\', '\\\\') + '\n'
    'from wsgiref.simple_server import make_server\n'
    'from cosmic_chess_wsgi import application\n'
    "make_server('127.0.0.1', %d, application).serve_forever()\n" % PORT
)
proc = subprocess.Popen([sys.executable, '-c', server_code], cwd=WORK,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)

try:
    ready = False
    for _ in range(60):
        time.sleep(0.2)
        try:
            st, _d = api('/api/ping', timeout=3)
            ready = st == 200
            if ready:
                break
        except Exception:
            pass
    check('сайт поднялся из архива (WSGI из /var/www)', ready)
    if not ready:
        raise SystemExit(1)

    # ---------------------------------------------------------- статика
    with urllib.request.urlopen(BASE + '/', timeout=10) as r:
        html = r.read().decode('utf-8')
        ctype = r.headers.get('Content-Type')
    check('/ -> 200 text/html', r.status == 200 and 'text/html' in (ctype or ''), ctype)
    check('/ отдаёт игру', 'КОСМИЧЕСКИЕ ШАХМАТЫ' in html)

    with urllib.request.urlopen(BASE + '/game.js?v=33', timeout=10) as r:
        js = r.read().decode('utf-8')
        check('/game.js?v=33 (кеш-бастинг из index.html)', 'CosmicChess' in js or 'NetClient' in js)

    with urllib.request.urlopen(BASE + '/style.css?v=33', timeout=10) as r:
        check('/style.css?v=33', len(r.read()) > 1000)

    with urllib.request.urlopen(BASE + '/game_full.html', timeout=10) as r:
        check('/game_full.html (однофайловая версия)', len(r.read()) > 50000)

    # исходники и архив наружу не отдаём
    for hidden in ('/net_server.py', '/pa_wsgi.py', '/pa_upload.zip', '/server.log'):
        try:
            st, _ = api(hidden)
        except urllib.error.HTTPError as e:
            st = e.code
        check('скрыт %s' % hidden, st == 404, st)

    # ------------------------------------------------------------- лобби
    st, a = api('/api/lobby/create', {'name': 'Хозяин'})
    check('создать лобби', st == 200 and a.get('ok') and a.get('code'), a)
    code_a, tok_a = a['code'], a['token']

    st, b = api('/api/lobby/join', {'code': code_a, 'name': 'Гость'})
    check('войти вторым игроком', st == 200 and b.get('ok'), b)
    tok_b, slot_b = b['token'], b['slot']

    st, d = api('/api/lobbies')
    mine = [l for l in d['lobbies'] if l['code'] == code_a]
    check('в лобби 2 живых игрока', bool(mine) and mine[0]['humans'] == 2, mine)
    check('serverIp скрыт на хостинге', d.get('serverIp') is None, d)

    st, d = api('/api/lobby/bots', {'code': code_a, 'token': tok_a})
    check('лобби добито ботами (ready)', st == 200 and d.get('ready') is True, d)

    st, a2 = api('/api/lobby/create', {'name': 'Второе'})
    code_b, tok_b2 = a2['code'], a2['token']
    st, d = api('/api/lobby/start', {'code': code_b, 'token': tok_b2})
    check('второе лобби собрано', st == 200 and d.get('ready') is True, d)

    # ------------------------------------------------------------- дуэль
    st, d = api('/api/challenge', {'code': code_a, 'token': tok_a, 'target': code_b})
    check('вызов в бой', st == 200 and d.get('ok') and d.get('duel'), d)
    duel = d['duel']

    t0 = time.time()
    q = urllib.parse.urlencode({'duel': duel, 'role': 'host', 'token': tok_a,
                                'code': code_a, 'slot': 0, 'v': -1})
    st, d = api('/api/duel/poll?' + q, timeout=6)
    check('host-опрос короткий (<1 c, 1 worker не блокируется)',
          time.time() - t0 < 1.0, '%.2f c' % (time.time() - t0))
    check('shortPoll=true (клиент сам выдерживает паузу)',
          st == 200 and d.get('shortPoll') is True, d)

    q = urllib.parse.urlencode({'duel': duel, 'role': 'player', 'token': tok_b,
                                'code': code_a, 'slot': slot_b, 'v': -1})
    st, d = api('/api/duel/poll?' + q, timeout=6)
    check('player-опрос короткий, side=host',
          st == 200 and d.get('shortPoll') is True and d.get('side') == 'host', d)

    st, d = api('/api/duel/push', {'duel': duel, 'code': code_a, 'token': tok_a,
                                   'state': {'moveCount': 7}})
    check('хост отправил снимок', st == 200 and d.get('version') == 1, d)

    q = urllib.parse.urlencode({'duel': duel, 'role': 'player', 'token': tok_b,
                                'code': code_a, 'slot': slot_b, 'v': -1})
    st, d = api('/api/duel/poll?' + q, timeout=6)
    check('игрок получил снимок',
          st == 200 and d.get('version') == 1 and (d.get('state') or {}).get('moveCount') == 7, d)

    st, d = api('/api/duel/intent', {'duel': duel, 'token': tok_b, 'code': code_a,
                                     'slot': slot_b, 'intent': {'type': 'move'}})
    check('игрок отправил намерение', st == 200 and d.get('ok'), d)

    q = urllib.parse.urlencode({'duel': duel, 'role': 'host', 'token': tok_a,
                                'code': code_a, 'slot': 0, 'v': 1})
    st, d = api('/api/duel/poll?' + q, timeout=6)
    check('хост получил намерение', st == 200 and len(d.get('intents') or []) == 1, d)

    # параллельные запросы: 1 worker должен их переваривать
    t0 = time.time()
    errs = []
    threads = []

    def hit(i):
        try:
            s, _ = api('/api/ping', timeout=10)
            if s != 200:
                errs.append(s)
        except Exception as e:
            errs.append(str(e)[:60])

    for i in range(6):
        t = __import__('threading').Thread(target=hit, args=(i,))
        threads.append(t)
        t.start()
    for t in threads:
        t.join()
    check('6 одновременных запросов прошли', not errs, errs)

    # ------------------------------------------------------------- выход
    api('/api/lobby/leave', {'code': code_a, 'token': tok_a, 'slot': 0})
    api('/api/lobby/leave', {'code': code_a, 'token': tok_b, 'slot': slot_b})
    api('/api/lobby/leave', {'code': code_b, 'token': tok_b2, 'slot': 0})
    st, d = api('/api/lobbies')
    check('пустые лобби удалены', st == 200 and d['lobbies'] == [], d)

    print()
    print('RESULT: %d PASS, %d FAIL' % (PASS, FAIL))
finally:
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
    err = proc.stderr.read().decode('utf-8', 'ignore') if proc.stderr else ''
    bad = [l for l in err.splitlines() if 'Traceback' in l or 'Error' in l]
    if bad:
        print('STDERR:', bad[:10])