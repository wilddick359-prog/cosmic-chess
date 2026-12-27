# -*- coding: utf-8 -*-
"""Создаёт два лобби и дуэль между ними (для браузерной проверки короткого опроса)."""
import json
import sys
import urllib.request

BASE = 'http://127.0.0.1:8800'


def api(path, body=None, timeout=10):
    data = json.dumps(body).encode('utf-8') if body is not None else None
    req = urllib.request.Request(BASE + path, data=data,
                                 headers={'Content-Type': 'application/json'} if body else {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


mode = sys.argv[1] if len(sys.argv) > 1 else 'setup'

if mode == 'setup':
    x = api('/api/lobby/create', {'name': 'ЛоббиИкс'})
    api('/api/lobby/start', {'code': x['code'], 'token': x['token']})
    y = api('/api/lobby/create', {'name': 'ЛоббиИгрек'})
    api('/api/lobby/start', {'code': y['code'], 'token': y['token']})
    d = api('/api/challenge', {'code': x['code'], 'token': x['token'], 'target': y['code']})
    print(json.dumps({'code_x': x['code'], 'code_y': y['code'],
                      'duel': d.get('duel'), 'ok': d.get('ok')}, ensure_ascii=False))
elif mode == 'push':
    code_y, duel, token_y = sys.argv[2], sys.argv[3], sys.argv[4]
    snap = {'god': {'board': None, 'turn': 'b', 'history': [], 'gameOver': False},
            'logs': [{'message': 'Тест снимка', 'kind': 'log-rank', 'time': 0}],
            'moveCount': 42, 'godTurnCount': 7, 'godCaptureWindow': {'b': 0, 'w': 0},
            'winner': None, 'phase': 'player'}
    r = api('/api/duel/push', {'duel': duel, 'code': code_y, 'token': token_y, 'state': snap})
    print(json.dumps(r, ensure_ascii=False))
elif mode == 'token':
    # выдать токен хозяина лобби (для теста)
    code = sys.argv[2]
    lst = api('/api/lobbies')
    for l in lst['lobbies']:
        if l['code'] == code:
            print(json.dumps({'code': l['code'], 'host': l['host'], 'humans': l['humans'],
                              'bots': l['bots'], 'duel': l['duel']}, ensure_ascii=False))
