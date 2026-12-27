# -*- coding: utf-8 -*-
"""E2E-тест дуэли лагерёв (серверная часть):
два лобби Богов + привязанные команды Смертных/Фантомных с обеих сторон.
Порядок подобран так, чтобы все длинные опросы возвращались сразу:
перед опросом host кладём намерение, перед опросом player — пушим снимок.
"""
import json, sys, urllib.request, urllib.error

B = 'http://127.0.0.1:8765'
ok = True

def api(path, data=None, timeout=15):
    try:
        if data is None:
            r = urllib.request.urlopen(B + path, timeout=timeout)
        else:
            req = urllib.request.Request(B + path, data=json.dumps(data).encode(),
                                         headers={'Content-Type': 'application/json'})
            r = urllib.request.urlopen(req, timeout=timeout)
        return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:
            return {'ok': False, 'error': 'HTTP ' + str(e.code)}

def check(name, cond, info=''):
    global ok
    print(('  PASS ' if cond else '  FAIL ') + name + (('  [' + info + ']') if info else ''))
    if not cond:
        ok = False

# ---- 1. Два лобби Богов ----
host = api('/api/lobby/create', {'name': 'Хозяин'})
guest = api('/api/lobby/create', {'name': 'Гость'})
hcode, htok = host['code'], host['token']
gcode, gtok = guest['code'], guest['token']
check('лобби созданы', bool(hcode and gcode))

hj = api('/api/lobby/join', {'code': hcode, 'name': 'ИгрокХ'})
check('игрок вошёл в лобби хозяина', hj.get('ok') and hj.get('slot') == 1,
      'slot=' + str(hj.get('slot')))

api('/api/lobby/bots', {'code': hcode, 'token': htok})
api('/api/lobby/bots', {'code': gcode, 'token': gtok})

# ---- 2. Команды обеих сторон ----
hm = api('/api/mortal/create', {'name': 'СмертныеЧ', 'camp': 'b'})
hp = api('/api/phantom/create', {'name': 'ФантомыЧ', 'camp': 'b'})
gm = api('/api/mortal/create', {'name': 'СмертныеБ', 'camp': 'w'})
gp = api('/api/phantom/create', {'name': 'ФантомыБ', 'camp': 'w'})
check('команды созданы', all(x.get('ok') for x in (hm, hp, gm, gp)))

def do_link(kind, team, lobby_code, lobby_token):
    r1 = api('/api/%s/link' % kind, {'code': team['code'], 'token': team['token'], 'target': lobby_code})
    if not r1.get('ok'):
        return r1
    return api('/api/%s/link/respond' % kind,
               {'code': lobby_code, 'token': lobby_token, 'request': team['code'], 'accept': True})

check('привязка: СмертныеЧ → лобби хозяина', do_link('mortal', hm, hcode, htok).get('ok'))
check('привязка: ФантомыЧ → лобби хозяина', do_link('phantom', hp, hcode, htok).get('ok'))
check('привязка: СмертныеБ → лобби гостя', do_link('mortal', gm, gcode, gtok).get('ok'))
check('привязка: ФантомыБ → лобби гостя', do_link('phantom', gp, gcode, gtok).get('ok'))

# ---- 3. Вызов дуэли ----
ch = api('/api/challenge', {'code': hcode, 'token': htok, 'target': gcode})
check('дуэль создана', ch.get('ok') and ch.get('duel'), str(ch.get('error')))
duel_id = ch.get('duel')
if not duel_id:
    print('ИТОГ: FAIL (дуэль не создана)')
    sys.exit(1)

# ---- 4. Намерение mortal от хозяина-команды → опрос host вернётся сразу ----
r1 = api('/api/duel/intent', {'duel': duel_id, 'token': hm['token'], 'code': hm['code'],
                              'slot': 0, 'intent': {'level': 'mortal', 'fromRow': 60, 'fromCol': 30,
                                                    'toRow': 61, 'toCol': 30}})
check('намерение: СмертныеЧ (host) принято', r1.get('ok'))
poll = api('/api/duel/poll?duel=%s&role=host&token=%s&code=%s&slot=0&v=-1' % (duel_id, htok, hcode))
slots = poll.get('slots') or {}
check('опрос host: links содержат 4 команды',
      (slots.get('links') or {}) == {'hostMortal': hm['code'], 'hostPhantom': hp['code'],
                                     'guestMortal': gm['code'], 'guestPhantom': gp['code']},
      json.dumps(slots.get('links')))
check('опрос host: ростер hostMortal (24 короля)', len(slots.get('hostMortal') or []) == 24)
check('опрос host: ростер hostPhantom (96 слотов)', len(slots.get('hostPhantom') or []) == 96)
check('опрос host: ростер guestMortal (24 короля)', len(slots.get('guestMortal') or []) == 24)
check('опрос host: ростер guestPhantom (96 слотов)', len(slots.get('guestPhantom') or []) == 96)
ints = poll.get('intents') or []
check('mortal-намерение доставлено: side=host, slot=0 (сырой слот)',
      len(ints) == 1 and ints[0]['side'] == 'host' and ints[0]['slot'] == 0
      and ints[0]['intent'].get('level') == 'mortal',
      json.dumps(ints)[:120])

# ---- 5. Намерение phantom от гостя-команды → второй опрос host ----
# Капитан — слот 0 (его токен авторизует только слот 0 — слот 3 пуст)
r2 = api('/api/duel/intent', {'duel': duel_id, 'token': gp['token'], 'code': gp['code'],
                              'slot': 0, 'intent': {'level': 'phantom', 'fromRow': 0, 'fromCol': 0,
                                                    'toRow': 1, 'toCol': 0}})
check('намерение: ФантомыБ (guest) принято', r2.get('ok'))
poll2 = api('/api/duel/poll?duel=%s&role=host&token=%s&code=%s&slot=0&v=-1' % (duel_id, htok, hcode))
ints2 = poll2.get('intents') or []
check('phantom-намерение доставлено: side=guest, slot=0 (сырой слот)',
      len(ints2) == 1 and ints2[0]['side'] == 'guest' and ints2[0]['slot'] == 0
      and ints2[0]['intent'].get('level') == 'phantom',
      json.dumps(ints2)[:120])

# ---- 6. Чужой токен → отказ ----
r3 = api('/api/duel/intent', {'duel': duel_id, 'token': 'WRONG', 'code': hm['code'],
                              'slot': 0, 'intent': {'level': 'god', 'fromRow': 0, 'fromCol': 0,
                                                    'toRow': 1, 'toCol': 0}})
check('намерение: чужой токен → 403', not r3.get('ok'))

# ---- 7. Пуш снимка → опросы игроков вернутся сразу ----
snap = {'v': 2, 'gods': [], 'phantoms': [], 'mortal': None}
pu = api('/api/duel/push', {'duel': duel_id, 'code': hcode, 'token': htok, 'state': snap})
check('push снимка v2 принят', pu.get('ok'))

p1 = api('/api/duel/poll?duel=%s&role=player&token=%s&code=%s&slot=0&v=0' % (duel_id, hm['token'], hm['code']))
check('опрос: СмертныеЧ (host) → side=host + снимок', p1.get('ok') and p1.get('side') == 'host' and p1.get('state') == snap,
      str(p1.get('error')))
p2 = api('/api/duel/poll?duel=%s&role=player&token=%s&code=%s&slot=0&v=0' % (duel_id, gp['token'], gp['code']))
check('опрос: ФантомыБ (guest) → side=guest + снимок', p2.get('ok') and p2.get('side') == 'guest' and p2.get('state') == snap,
      str(p2.get('error')))
p3 = api('/api/duel/poll?duel=%s&role=player&token=%s&code=%s&slot=1&v=0' % (duel_id, hj['token'], hcode))
check('опрос: игрок лобби (host) → side=host', p3.get('ok') and p3.get('side') == 'host', str(p3.get('error')))
p4 = api('/api/duel/poll?duel=%s&role=player&token=WRONG&code=%s&slot=0&v=0' % (duel_id, hm['code']))
check('опрос: чужой токен → отказ', not p4.get('ok'))

# ---- 8. Дуэль видна в списках команд ----
ml = api('/api/mortal/list', {'token': hm['token']})
mine = [t for t in (ml.get('teams') or []) if t['code'] == hm['code']]
check('/api/mortal/list: duel виден команде Смертных', mine and mine[0].get('duel') == duel_id)
pl = api('/api/phantom/list', {'token': gp['token']})
minep = [t for t in (pl.get('teams') or []) if t['code'] == gp['code']]
check('/api/phantom/list: duel виден команде Фантомных', minep and minep[0].get('duel') == duel_id)

print()
print('ИТОГ:', 'ALL PASS' if ok else 'ЕСТЬ ОШИБКИ')
sys.exit(0 if ok else 1)