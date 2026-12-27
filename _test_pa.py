# -*- coding: utf-8 -*-
"""Проверка WSGI-адаптера pa_wsgi.py на однопоточном сервере (как 1 worker на PythonAnywhere)."""
import json
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

PORT = 8800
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


def raw_get(path):
    """GET без нормализации пути (для проверки обхода каталогов)."""
    import http.client
    c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=10)
    c.request('GET', path)
    r = c.getresponse()
    body = r.read()
    c.close()
    return r.status, r.getheader('Content-Type'), body


server_code = (
    "from wsgiref.simple_server import make_server\n"
    "import pa_wsgi\n"
    "srv = make_server('127.0.0.1', %d, pa_wsgi.application)\n"
    "srv.serve_forever()\n" % PORT
)
proc = subprocess.Popen([sys.executable, '-c', server_code], cwd='.',
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)

try:
    # Ждём старт
    ready = False
    for _ in range(50):
        time.sleep(0.2)
        try:
            st, d = api('/api/ping', timeout=3)
            ready = st == 200
            if ready:
                break
        except Exception:
            pass
    check('сервер WSGI поднялся', ready)
    if not ready:
        raise SystemExit(1)

    # ---------- 1. Статика ----------
    st, d = api('/api/ping')
    check('/api/ping -> 200, ok', st == 200 and d.get('ok') is True, d)
    check('serverIp скрыт на хостинге', d.get('serverIp') is None, d)

    req = urllib.request.Request(BASE + '/')
    with urllib.request.urlopen(req, timeout=10) as r:
        html = r.read().decode('utf-8')
        ctype = r.headers.get('Content-Type')
    check('/ -> 200 text/html', r.status == 200 and 'text/html' in (ctype or ''), ctype)
    check('/ содержит игру', 'КОСМИЧЕСКИЕ ШАХМАТЫ' in html)

    with urllib.request.urlopen(BASE + '/game.js', timeout=10) as r:
        js = r.read().decode('utf-8')
        ctype = r.headers.get('Content-Type')
    check('/game.js -> javascript', 'javascript' in (ctype or '') and 'CosmicChess' in js, ctype)

    with urllib.request.urlopen(BASE + '/style.css', timeout=10) as r:
        css = r.read()
    check('/style.css -> css', len(css) > 1000)

    with urllib.request.urlopen(BASE + '/game_full.html', timeout=10) as r:
        full = r.read()
    check('/game_full.html отдаётся', len(full) > 50000)

    st, ct, body = raw_get('/net_server.py')
    check('исходники не отдаются как статика', st == 404, st)
    st, ct, body = raw_get('/pa_wsgi.py')
    check('pa_wsgi.py не отдаётся', st == 404, st)
    st, ct, body = raw_get('/..%2f..%2fWindows/win.ini')
    check('обход каталогов заблокирован', st in (403, 404), st)

    # ---------- 2. Лобби ----------
    st, a = api('/api/lobby/create', {'name': 'ХозяинТест'})
    check('создать лобби', st == 200 and a.get('ok') and a.get('code'), a)
    code_a, tok_a = a['code'], a['token']

    st, d = api('/api/lobbies')
    check('лобби в списке (1 человек)', st == 200 and len(d['lobbies']) == 1 and d['lobbies'][0]['humans'] == 1, d)
    # Запомнили код старого лобби (если есть) — это может быть «зависший»
    # лобби от предыдущего прогона теста, которое удалим в начале чистки.
    stale_codes = [l['code'] for l in d.get('lobbies', []) if l.get('bots')]

    st, b = api('/api/lobby/join', {'code': code_a, 'name': 'Гость'})
    check('вход второго игрока', st == 200 and b.get('ok'), b)
    tok_b, slot_b = b['token'], b['slot']

    st, d = api('/api/lobbies')
    mine = [l for l in d['lobbies'] if l['code'] == code_a]
    check('в лобби 2 человека', bool(mine) and mine[0]['humans'] == 2, mine)

    st, d = api('/api/lobby/bots', {'code': code_a, 'token': tok_a})
    check('боты заполняют лобби', st == 200 and d.get('ready') is True, d)

    # ---------- 3. Дуэль: короткий опрос ----------
    st, a2 = api('/api/lobby/create', {'name': 'Второй'})
    code_b2, tok_b2 = a2['code'], a2['token']
    st, d = api('/api/lobby/start', {'code': code_b2, 'token': tok_b2})
    check('второе лобби собрано ботами', st == 200 and d.get('ready') is True, d)

    st, d = api('/api/challenge', {'code': code_a, 'token': tok_a, 'target': code_b2})
    check('вызов в бой', st == 200 and d.get('ok') and d.get('duel'), d)
    duel = d['duel']

    t0 = time.time()
    q = urllib.parse.urlencode({'duel': duel, 'role': 'host', 'token': tok_a,
                                'code': code_a, 'slot': 0, 'v': -1})
    st, d = api('/api/duel/poll?' + q, timeout=5)
    dt_host = time.time() - t0
    check('host poll: короткий (ответ сразу)', dt_host < 1.0, '%.2f сек' % dt_host)
    check('host poll: shortPoll=true', st == 200 and d.get('shortPoll') is True, d)

    t0 = time.time()
    q = urllib.parse.urlencode({'duel': duel, 'role': 'player', 'token': tok_b,
                                'code': code_a, 'slot': slot_b, 'v': -1})
    st, d = api('/api/duel/poll?' + q, timeout=5)
    dt_pl = time.time() - t0
    check('player poll: короткий (ответ сразу)', dt_pl < 1.0, '%.2f сек' % dt_pl)
    check('player poll: shortPoll=true, side=host', st == 200 and d.get('shortPoll') is True and d.get('side') == 'host', d)

    # push снимка хостом -> игрок получает state
    st, d = api('/api/duel/push', {'duel': duel, 'code': code_a, 'token': tok_a,
                                   'state': {'moveCount': 1, 'test': True}})
    check('duel/push', st == 200 and d.get('ok') and d.get('version') == 1, d)
    q = urllib.parse.urlencode({'duel': duel, 'role': 'player', 'token': tok_b,
                                'code': code_a, 'slot': slot_b, 'v': -1})
    st, d = api('/api/duel/poll?' + q, timeout=5)
    check('игрок получил снимок', st == 200 and d.get('version') == 1 and (d.get('state') or {}).get('moveCount') == 1, d)

    # intent от игрока -> хост получает
    st, d = api('/api/duel/intent', {'duel': duel, 'token': tok_b, 'code': code_a,
                                     'slot': slot_b, 'intent': {'type': 'move'}})
    check('duel/intent', st == 200 and d.get('ok'), d)
    q = urllib.parse.urlencode({'duel': duel, 'role': 'host', 'token': tok_a,
                                'code': code_a, 'slot': 0, 'v': 1})
    st, d = api('/api/duel/poll?' + q, timeout=5)
    check('хост получил намерение', st == 200 and len(d.get('intents') or []) == 1, d)

    # ---------- 4. Выход и удаление пустых лобби ----------
    api('/api/lobby/leave', {'code': code_a, 'token': tok_a, 'slot': 0})
    api('/api/lobby/leave', {'code': code_a, 'token': tok_b, 'slot': slot_b})
    api('/api/lobby/leave', {'code': code_b2, 'token': tok_b2, 'slot': 0})
    st, d = api('/api/lobbies')
    check('лобби удалены после выхода всех', st == 200 and d['lobbies'] == [], d)
    # ---------- 5. POST-only /api/lobby/list ----------
    st, d = api('/api/lobby/list', {})
    check('/api/lobby/list (POST)', st == 200 and d.get('ok') is True, d)

    # ---------- 6. Неизвестный путь ----------
    st, d = api('/api/nope')
    check('/api/nope -> 404', st == 404, st)

    print()
    print('RESULT: %d PASS, %d FAIL' % (PASS, FAIL))
finally:
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
    err = proc.stderr.read().decode('utf-8', 'ignore') if proc.stderr else ''
    lines = [l for l in err.splitlines() if 'Traceback' in l or 'Error' in l]
    if lines:
        print('STDERR:', lines[:10])
