# -*- coding: utf-8 -*-
# Проверка: могут ли подключаться второй игрок к трём хостам:
#   1) хост Уровня Богов (лобби 24 слота, /api/lobby/join)
#   2) хост команды Смертных (144 слота, /api/mortal/join)
#   3) хост команды Кармы (96 слотов, /api/phantom/join)
# Плюс кейсы «хост уже набрал ботов» (боты уступают место людям).
import json, sys, urllib.request, urllib.error

B = 'http://127.0.0.1:8765'
P = F = 0

def api(path, data=None, timeout=15):
    try:
        if data is None:
            r = urllib.request.urlopen(B + path, timeout=timeout)
        else:
            req = urllib.request.Request(B + path, data=json.dumps(data).encode(),
                                         headers={'Content-Type': 'application/json'})
            r = urllib.request.urlopen(req, timeout=timeout)
        return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {'ok': False}

def check(name, cond, info=''):
    global P, F
    if cond: P += 1; print('  PASS ' + name)
    else: F += 1; print('  FAIL ' + name + (('  [' + str(info)[:160] + ']') if info else ''))

# ================= 1. Хост Богов =================
print('=== 1. Лобби Богов (хост) ===')
st, host = api('/api/lobby/create', {'name': 'ХостБогов'})
check('создание лобби Богов', st == 200 and host.get('ok') and host.get('code'), host)
hcode, htok = host['code'], host['token']
check('создатель = слот 0 (хост)', host.get('slot') == 0, host.get('slot'))

st, g1 = api('/api/lobby/join', {'code': hcode, 'name': 'Гость1'})
check('гость входит в лобби Богов по коду', st == 200 and g1.get('ok') and g1.get('slot') == 1, g1)
st, g2 = api('/api/lobby/join', {'code': hcode, 'name': 'Гость2'})
check('второй гость → слот 2', st == 200 and g2.get('ok') and g2.get('slot') == 2, g2)

# хост набирает ботов → лобби готово; новый игрок может занять слот бота
st, bots = api('/api/lobby/bots', {'code': hcode, 'token': htok})
check('«набрать ботов» в лобби Богов', st == 200 and bots.get('ok'), bots)
st, g3 = api('/api/lobby/join', {'code': hcode, 'name': 'Гость3послеБотов'})
check('игрок входит после набора ботов (бот уступает)', st == 200 and g3.get('ok'), g3)

st, lst = api('/api/lobbies')
mine = [l for l in (lst.get('lobbies') or []) if l['code'] == hcode]
check('лобби в списке: 4 человека', mine and mine[0].get('humans') == 4,
      mine[0].get('humans') if mine else None)

st, bad = api('/api/lobby/join', {'code': 'ZZZZ', 'name': 'X'})
check('неизвестный код лобби → 404', st == 404, st)

# ================= 2. Хост команды Смертных =================
print('=== 2. Команда Смертных (хост) ===')
st, m = api('/api/mortal/create', {'name': 'ХостСмертных', 'camp': 'b'})
check('создание команды Смертных', st == 200 and m.get('ok') and m.get('code'), m)
mcode, mtok = m['code'], m['token']
check('создатель = капитан (слот 0)', m.get('slot') == 0, m.get('slot'))
check('лагерь b сохранён', m.get('camp') == 'b', m.get('camp'))

st, mm1 = api('/api/mortal/join', {'code': mcode, 'name': 'СмертныйГость1'})
check('игрок входит в команду Смертных по коду', st == 200 and mm1.get('ok') and mm1.get('slot') == 1, mm1)
st, mm2 = api('/api/mortal/join', {'code': mcode, 'name': 'СмертныйГость2'})
check('второй игрок → слот 2', st == 200 and mm2.get('ok') and mm2.get('slot') == 2, mm2)

# капитан набирает ботов (144) → игрок может занять слот бота
st, mbots = api('/api/mortal/bots', {'code': mcode, 'token': mtok})
check('команда Смертных набрана ботами (144)', st == 200 and mbots.get('ok') and mbots.get('ready'), mbots)
st, mm3 = api('/api/mortal/join', {'code': mcode, 'name': 'ГостьПослеБотов'})
check('игрок входит после набора ботов (бот уступает)', st == 200 and mm3.get('ok'), mm3)

st, ml = api('/api/mortal/list', {'token': mtok})
mine = [t for t in (ml.get('teams') or []) if t['code'] == mcode]
check('команда в списке: 4 человека', mine and mine[0].get('humans') == 4,
      mine[0].get('humans') if mine else None)

st, mbad = api('/api/mortal/join', {'code': 'ZZZZ', 'name': 'X'})
check('неизвестный код команды Смертных → 404', st == 404, st)

# ================= 3. Хост команды Кармы =================
print('=== 3. Команда Кармы (хост) ===')
st, p = api('/api/phantom/create', {'name': 'ХостКармы', 'camp': 'w'})
check('создание команды Кармы', st == 200 and p.get('ok') and p.get('code'), p)
pcode, ptok = p['code'], p['token']
check('создатель = капитан (слот 0)', p.get('slot') == 0, p.get('slot'))

st, pp1 = api('/api/phantom/join', {'code': pcode, 'name': 'КармаГость1'})
check('игрок входит в команду Кармы по коду', st == 200 and pp1.get('ok') and pp1.get('slot') == 1, pp1)

# капитан набирает ботов (96) → игрок может занять слот бота
st, pbots = api('/api/phantom/bots', {'code': pcode, 'token': ptok})
check('команда Кармы набрана ботами (96)', st == 200 and pbots.get('ok') and pbots.get('ready'), pbots)
st, pp2 = api('/api/phantom/join', {'code': pcode, 'name': 'ГостьПослеБотов'})
check('игрок входит после набора ботов (бот уступает)', st == 200 and pp2.get('ok'), pp2)

st, pl = api('/api/phantom/list', {'token': ptok})
mine = [t for t in (pl.get('teams') or []) if t['code'] == pcode]
check('команда в списке: 3 человека', mine and mine[0].get('humans') == 3,
      mine[0].get('humans') if mine else None)

st, pbad = api('/api/phantom/join', {'code': 'ZZZZ', 'name': 'X'})
check('неизвестный код команды Кармы → 404', st == 404, st)

# ================= 4. Возврат игрока по токену =================
print('=== 4. Возврат по токену ===')
st, back = api('/api/mortal/join', {'code': mcode, 'name': 'СмертныйГость1', 'token': mm1['token']})
check('возврат игрока Смертных по токену → тот же слот',
      st == 200 and back.get('ok') and back.get('slot') == mm1['slot'], back)
st, back2 = api('/api/phantom/join', {'code': pcode, 'name': 'КармаГость1', 'token': pp1['token']})
check('возврат игрока Кармы по токену → тот же слот',
      st == 200 and back2.get('ok') and back2.get('slot') == pp1['slot'], back2)

print()
print('ИТОГ: %d PASS, %d FAIL' % (P, F))
sys.exit(0 if F == 0 else 1)