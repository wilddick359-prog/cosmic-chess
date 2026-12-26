# -*- coding: utf-8 -*-
# Тест сетевых эндпоинтов команды Фантомных Миров (96 слотов за сторону).
import json
import sys
import urllib.request

BASE = 'http://127.0.0.1:8765'

def api(path, body=None):
    data = json.dumps(body).encode('utf-8') if body is not None else None
    req = urllib.request.Request(BASE + path, data=data,
                                 headers={'Content-Type': 'application/json'} if data else {},
                                 method='POST' if data else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode('utf-8'))

P = F = 0
def check(name, cond, info=''):
    global P, F
    if cond: P += 1; print('  PASS ' + name)
    else: F += 1; print('  FAIL ' + name + ('  ' + str(info)[:200] if info else ''))

# 1) list empty / works
st, d = api('/api/phantom/list')
check('list GET works', st == 200 and d.get('ok') is True)

# 2) create white team
st, d = api('/api/phantom/create', {'name': 'Тестер', 'camp': 'w'})
check('create ok', st == 200 and d.get('ok') is True, d)
code = d.get('code'); tok = d.get('token')
check('create slot 0', d.get('slot') == 0)
check('create camp w', d.get('camp') == 'w')
check('create code 4 chars', isinstance(code, str) and len(code) == 4)

# 3) list shows team with 96 slots
st, d = api('/api/phantom/list')
teams = d.get('teams', [])
mine = next((t for t in teams if t['code'] == code), None)
check('list has team', mine is not None)
check('96 slots', mine and len(mine['slots']) == 96, len(mine['slots']) if mine else None)
check('camp w', mine and mine['camp'] == 'w')
check('humans 1', mine and mine['humans'] == 1)
check('slot 0 human', mine and mine['slots'][0]['kind'] == 'human')
check('slot 1 empty', mine and mine['slots'][1]['kind'] == 'empty')
# slot mapping: slot 16 = game 2, piece R; slot 15 = game 1, piece P
s16 = mine['slots'][16] if mine else {}
s15 = mine['slots'][15] if mine else {}
check('slot 16 game 2 R', s16.get('game') == 2 and s16.get('piece') == 'R', s16)
check('slot 15 game 1 P', s15.get('game') == 1 and s15.get('piece') == 'P', s15)
check('slot 0 piece R', mine and mine['slots'][0]['piece'] == 'R', mine['slots'][0] if mine else None)
check('slot 4 piece K', mine and mine['slots'][4]['piece'] == 'K')

# 4) join second human
st, d2 = api('/api/phantom/join', {'code': code, 'name': 'Второй'})
check('join ok', st == 200 and d2.get('ok') is True, d2)
check('join slot 1', d2.get('slot') == 1)
tok2 = d2.get('token')
st, d = api('/api/phantom/list')
mine = next((t for t in d['teams'] if t['code'] == code), None)
check('humans 2 after join', mine and mine['humans'] == 2)
check('slot 1 human', mine and mine['slots'][1]['kind'] == 'human')

# 5) bots fill empty slots
st, d = api('/api/phantom/bots', {'code': code, 'token': tok})
check('bots ok', st == 200 and d.get('ok') is True, d)
check('bots ready 96', d.get('ready') is True and d.get('filled') == 96, d)
st, d = api('/api/phantom/list')
mine = next((t for t in d['teams'] if t['code'] == code), None)
check('bots 94', mine and mine['bots'] == 94, mine.get('bots') if mine else None)

# 6) human joins over a bot slot
st, d3 = api('/api/phantom/join', {'code': code, 'name': 'Третий'})
check('join over bot ok', st == 200 and d3.get('ok') is True, d3)
st, d = api('/api/phantom/list')
mine = next((t for t in d['teams'] if t['code'] == code), None)
check('humans 3, bots 93', mine and mine['humans'] == 3 and mine['bots'] == 93,
      (mine.get('humans'), mine.get('bots')) if mine else None)

# 7) leave: slot freed
st, d = api('/api/phantom/leave', {'code': code, 'token': d3.get('token'), 'slot': d3.get('slot')})
check('leave ok', st == 200 and d.get('ok') is True)
st, d = api('/api/phantom/list')
mine = next((t for t in d['teams'] if t['code'] == code), None)
check('humans 2 after leave', mine and mine['humans'] == 2)

# 8) wrong token on bots -> 403
st, d = api('/api/phantom/bots', {'code': code, 'token': 'bad'})
check('bots wrong token 403', st == 403)

# 9) join unknown team -> 404
st, d = api('/api/phantom/join', {'code': 'ZZZZ', 'name': 'X'})
check('join unknown 404', st == 404)

# 10) create black team
st, d = api('/api/phantom/create', {'name': 'Чёрный', 'camp': 'b'})
check('create black ok', st == 200 and d.get('camp') == 'b')
code_b = d.get('code')
st, d = api('/api/phantom/list')
check('two teams in list', len([t for t in d['teams'] if t['code'] in (code, code_b)]) == 2)
tb = next(t for t in d['teams'] if t['code'] == code_b)
check('black team names', tb['slots'][1]['name'].startswith('Чёрные'), tb['slots'][1]['name'])
check('black slot1 is N', tb['slots'][1]['piece'] == 'N' and tb['slots'][1]['game'] == 1, tb['slots'][1])

# 11) GET list with token heartbeat works
st, d = api('/api/phantom/list?token=' + tok)
check('GET list with token', st == 200 and d.get('ok') is True)

print()
print('ИТОГ: %d PASS, %d FAIL' % (P, F))
sys.exit(0 if F == 0 else 1)
