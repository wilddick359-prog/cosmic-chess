# -*- coding: utf-8 -*-
"""E2E-тест: «Начать Игру!!!» + полностью собранная пачка (Богов + Карма + Смертные)
на обеих сторонах → вызов дуэли → запуск трёхуровневой игры.

Сценарий пользователя:
  1) Каждая сторона собирает «пачку»: лобби Богов (24 слота) + команда Смертных
     (144) + команда Фантомных Миров/Карма (96), команды привязаны к лобби.
  2) Стороны жмут «Начать Игру!!!» (/api/lobby/start) — лобби Богов укомплектовывается.
  3) Хозяин вызывает гостя → дуэль → игра на трёх уровнях запускается.
Порядок запросов подобран так, чтобы длинные опросы возвращались сразу.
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

def do_link(kind, team, lobby_code, lobby_token):
    r1 = api('/api/%s/link' % kind, {'code': team['code'], 'token': team['token'], 'target': lobby_code})
    if not r1.get('ok'):
        return r1
    return api('/api/%s/link/respond' % kind,
               {'code': lobby_code, 'token': lobby_token, 'request': team['code'], 'accept': True})

def assemble_pack(side, camp):
    """Собирает «пачку» стороны: лобби Богов + команда Смертных + команда Кармы,
    привязывает команды к лобби, наполняет ботами, жмёт «Начать Игру!!!»."""
    lobby = api('/api/lobby/create', {'name': 'Лобби' + side})
    mortal = api('/api/mortal/create', {'name': 'Смертные' + side, 'camp': camp})
    phantom = api('/api/phantom/create', {'name': 'Карма' + side, 'camp': camp})
    pack = {'lobby': lobby, 'mortal': mortal, 'phantom': phantom}
    pack['link_m'] = do_link('mortal', mortal, lobby['code'], lobby['token'])
    pack['link_p'] = do_link('phantom', phantom, lobby['code'], lobby['token'])
    # Наполняем команды ботами (чтобы пачка была собрана целиком)
    pack['mortal_bots'] = api('/api/mortal/bots', {'code': mortal['code'], 'token': mortal['token']})
    pack['phantom_bots'] = api('/api/phantom/bots', {'code': phantom['code'], 'token': phantom['token']})
    # «Начать Игру!!!» — укомплектовать лобби Богов ботами
    pack['start'] = api('/api/lobby/start', {'code': lobby['code'], 'token': lobby['token']})
    return pack

# ---- 1. Собираем пачки обеих сторон ----
host = assemble_pack('Х', 'b')   # чёрный лагерь
guest = assemble_pack('Г', 'w')  # белый лагерь
check('пачки созданы (лобби+команды)',
      bool(host['lobby'].get('code') and guest['lobby'].get('code')
           and host['mortal'].get('code') and host['phantom'].get('code')
           and guest['mortal'].get('code') and guest['phantom'].get('code')))
check('привязка команд к лобби хозяина',
      host['link_m'].get('ok') and host['link_p'].get('ok'))
check('привязка команд к лобби гостя',
      guest['link_m'].get('ok') and guest['link_p'].get('ok'))
check('команда Смертных хозяина набрана ботами (144)',
      host['mortal_bots'].get('ok') and host['mortal_bots'].get('ready'),
      'filled=' + str(host['mortal_bots'].get('filled')))
check('команда Кармы хозяина набрана ботами (96)',
      host['phantom_bots'].get('ok') and host['phantom_bots'].get('ready'),
      'filled=' + str(host['phantom_bots'].get('filled')))
check('команда Смертных гостя набрана ботами (144)',
      guest['mortal_bots'].get('ok') and guest['mortal_bots'].get('ready'),
      'filled=' + str(guest['mortal_bots'].get('filled')))
check('команда Кармы гостя набрана ботами (96)',
      guest['phantom_bots'].get('ok') and guest['phantom_bots'].get('ready'),
      'filled=' + str(guest['phantom_bots'].get('filled')))

# ---- 2. «Начать Игру!!!» на обеих сторонах ----
check('«Начать Игру!!!» хозяин → готово', host['start'].get('ok') and host['start'].get('ready'),
      str(host['start'].get('error')))
check('«Начать Игру!!!» гость → готово', guest['start'].get('ok') and guest['start'].get('ready'),
      str(guest['start'].get('error')))

# Лобби должны числиться готовыми в списке
lst = api('/api/lobbies')
hl = [l for l in (lst.get('lobbies') or []) if l['code'] == host['lobby']['code']]
gl = [l for l in (lst.get('lobbies') or []) if l['code'] == guest['lobby']['code']]
check('лобби хозяина в списке: ready + обе ссылки',
      hl and hl[0].get('ready') and hl[0].get('mortalLink') and hl[0].get('phantomLink'),
      json.dumps({k: hl[0].get(k) for k in ('ready',)} if hl else {}))
check('лобби гостя в списке: ready + обе ссылки',
      gl and gl[0].get('ready') and gl[0].get('mortalLink') and gl[0].get('phantomLink'))

# ---- 3. Вызов дуэли («Начать Игру» в сетевой игре = готовность; старт = дуэль) ----
ch = api('/api/challenge', {'code': host['lobby']['code'], 'token': host['lobby']['token'],
                            'target': guest['lobby']['code']})
check('дуэль создана', ch.get('ok') and ch.get('duel'), str(ch.get('error')))
duel_id = ch.get('duel')
if not duel_id:
    print('ИТОГ: FAIL (дуэль не создана)')
    sys.exit(1)

# ---- 4. Симулятор (хозяин, слот 0) опрашивает: все 4 команды + ростеры ----
poll = api('/api/duel/poll?duel=%s&role=host&token=%s&code=%s&slot=0&v=-1'
           % (duel_id, host['lobby']['token'], host['lobby']['code']))
slots = poll.get('slots') or {}
links = slots.get('links') or {}
check('дуэль: 4 привязанные команды (Богов+Карма+Смертные с обеих сторон)',
      links == {'hostMortal': host['mortal']['code'], 'hostPhantom': host['phantom']['code'],
                'guestMortal': guest['mortal']['code'], 'guestPhantom': guest['phantom']['code']},
      json.dumps(links))
check('ростер Смертных хозяина: 24 короля', len(slots.get('hostMortal') or []) == 24)
check('ростер Кармы хозяина: 96 слотов', len(slots.get('hostPhantom') or []) == 96)
check('ростер Смертных гостя: 24 короля', len(slots.get('guestMortal') or []) == 24)
check('ростер Кармы гостя: 96 слотов', len(slots.get('guestPhantom') or []) == 96)

# ---- 5. Снимок трёх уровней пушнит симулятор → игроки получают ----
snap = {'v': 2, 'gods': [], 'phantoms': [], 'mortal': None}
pu = api('/api/duel/push', {'duel': duel_id, 'code': host['lobby']['code'],
                            'token': host['lobby']['token'], 'state': snap})
check('push снимка v2 принят', pu.get('ok'))

p1 = api('/api/duel/poll?duel=%s&role=player&token=%s&code=%s&slot=0&v=0'
         % (duel_id, host['mortal']['token'], host['mortal']['code']))
check('Смертные хозяина → side=host + снимок',
      p1.get('ok') and p1.get('side') == 'host' and p1.get('state') == snap, str(p1.get('error')))
p2 = api('/api/duel/poll?duel=%s&role=player&token=%s&code=%s&slot=0&v=0'
         % (duel_id, guest['phantom']['token'], guest['phantom']['code']))
check('Карма гостя → side=guest + снимок',
      p2.get('ok') and p2.get('side') == 'guest' and p2.get('state') == snap, str(p2.get('error')))
p3 = api('/api/duel/poll?duel=%s&role=player&token=%s&code=%s&slot=0&v=0'
         % (duel_id, guest['lobby']['token'], guest['lobby']['code']))
check('создатель лобби гостя (slot 0) → side=guest + снимок',
      p3.get('ok') and p3.get('side') == 'guest' and p3.get('state') == snap, str(p3.get('error')))

print()
print('ИТОГ:', 'ALL PASS' if ok else 'ЕСТЬ ОШИБКИ')
sys.exit(0 if ok else 1)