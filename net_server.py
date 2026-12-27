#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
КОСМИЧЕСКИЕ ШАХМАТЫ — сетевой сервер (только стандартная библиотека Python).

Запуск:   python net_server.py [порт]
Порт по умолчанию: 8765.

Модель (как в игре):
  - ЛОББИ на 24 слота: по 4 фигуры чёрного лагеря в каждой из 6 Игр на
    Уровне Богов (слот 0 — хозяин). Каждую фигуру ведёт живой человек;
    пустые слоты хозяин может набрать ботами.
  - Лобби готово, когда все 24 слота заняты (людьми или ботами).
  - Игрок из одного лобби может ВЫЗВАТЬ в бой лобби-оппонента из другого
    лобби (тоже собранного или с ботами).
  - Между двумя лобби создаётся ДУЭЛЬ: 6 досок Уровня Богов — чёрный лагерь
    одной стороны против белого лагеря другой. Хозяин вызывающего лобби —
    симулятор: он хранит доски, применяет намерения ходов всех живых
    игроков и рассылает снимки; каждый живой игрок шлёт намерение хода
    своей фигуры.

API:
  GET  /api/lobbies            — список активных лобби (+ LAN-адреса)
  POST /api/lobby/create       — создать лобби (слот 0)
  POST /api/lobby/join         — войти в лобби по коду
  POST /api/lobby/bots         — набрать ботов на пустые слоты
  POST /api/lobby/start        — «Начать Игру!!!»: лобби сразу с ботами
  POST /api/lobby/leave        — выйти
  POST /api/lobby/list         — то же, что GET /api/lobbies (для лобби-экрана)
  POST /api/challenge          — вызвать лобби-оппонента (от имени игрока)
  GET  /api/duel/poll          — длинный опрос: снимок + намерения хода
  POST /api/duel/push          — снимок состояния (только host-симулятор)
  POST /api/duel/intent       — намерение хода (любой участник)

Команда Смертных (144 слота, изолированно от лобби Богов):
  POST /api/mortal/create      — создать команду (лагерь w/b, слот 0 — капитан)
  POST /api/mortal/join        — войти в команду по коду (боты уступают людям)
  POST /api/mortal/bots        — набрать ботов на пустые слоты (только капитан)
  POST /api/mortal/leave       — выйти из команды
  GET|POST /api/mortal/list    — список команд (token — heartbeat своего слота)

Связь «команда Смертных ↔ лобби Богов» (Вариант 2 — только король-наместник):
  POST /api/mortal/link         — заявка капитана на подключение к лобби
  POST /api/mortal/link/cancel  — отозвать заявку
  POST /api/mortal/link/respond — хозяин лобби принимает/отклоняет заявку
  POST /api/mortal/link/unlink  — отключить (хозяин лобби или капитан команды)

Боевой вызов «лобби Богов ↔ команда Смертных» (приглашение в игру):
  POST /api/mortal/invite          — хозяин лобби приглашает привязанную команду
  POST /api/mortal/invite/cancel   — хозяин лобби отзывает приглашение
  POST /api/mortal/invite/respond  — капитан принимает/отклоняет вызов
  Принятый вызов создаёт дуэль: лобби Богов (чёрные) против 24 королей-
  наместников команды (белые). Гости-смертные ходят только королями (слоты
  кластера, i % 6 == 0); свита остаётся на доске Смертных и наблюдает.

Команда Фантомных Миров (96 слотов за сторону, изолированно):
  POST /api/phantom/create      — создать команду (лагерь w/b, слот 0 — капитан)
  POST /api/phantom/join        — войти в команду по коду (боты уступают людям)
  POST /api/phantom/bots        — набрать ботов на пустые слоты (только капитан)
  POST /api/phantom/leave       — выйти из команды
  GET|POST /api/phantom/list    — список команд (token — heartbeat своего слота)
  Одна сторона = 6 Фантомных игр × 16 фигур = 96 слотов. Слот i = фигура
  (i % 16) игры (i // 16 + 1): задний ряд R N B Q K B N R + 8 пешек.
"""
import json
import os
import random
import socket
import string
import sys
import threading
import time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

ROOT = os.path.dirname(os.path.abspath(__file__))
# Порт: аргумент командной строки → переменная окружения PORT → 8765.
# (На хостинге, например Hugging Face Spaces, порт передаётся аргументом/через PORT.)
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get('PORT') or 8765)

MAX_SLOTS = 24
# Имена слотов соответствуют NET_ROSTER клиента: по 4 фигуры чёрного
# лагеря в каждой из 6 Игр на Уровне Богов (слот 0 — хозяин).
_SLOT_TYPES = ['Ферзь', 'Ладья', 'Конь', 'Офицер']
DEFAULT_NAMES = ['Игра %d · %s' % (i // 4 + 1, _SLOT_TYPES[i % 4]) for i in range(MAX_SLOTS)]
BOT_NAMES = ['Бот', 'Робо-Конь', 'Космо-Бот', 'Нейро-Ферзь', 'ИИ-Офицер']

# ------------------------------------------------------------
# КОМАНДА Уровня Обычных Смертных: отдельная команда на 144 слота.
# Команда = ОДИН лагерь: 24 наместника-короля (кластера) × 6 фигур
# (K/Q/R/N/B/P) = 144 слота. Это НЕ игровые лобби Богов — 24-слотовые
# лобби и дуэли работают как прежде, код полностью изолирован от
# LOBBIES/DUELS. Слот 0 — капитан (создатель), он же король-наместник.
# Слот i = фигура (i % 6) кластера (i // 6) лагеря:
#   0=K(наместник) 1=Q 2=R 3=B 4=N 5=P.
# Лагерь задаётся при создании: белый = наместники V1..V24,
# чёрный = V25..V48 (показ с 1; внутри доски 0-based V0..V47). Чёрных — за
# чёрные слоты, белых — за белые: перемешивания нет.
# ------------------------------------------------------------
MORTAL_TEAM_SLOTS = 144
MORTAL_CLUSTER_PIECES = ['K', 'Q', 'R', 'N', 'B', 'P']
MORTAL_CLUSTER_NAMES = ['Король-наместник', 'Ферзь', 'Ладья', 'Офицер', 'Конь', 'Пешка']


def mortal_team_names(camp):
    """144 имени слотов команды одного лагеря (24 кластера × 6 фигур).
    camp: 'w' — белые (V1..V24), 'b' — чёрные (V25..V48).
    Нумерация наместников для показа — с 1 (внутри доски 0-based)."""
    base = 0 if camp == 'w' else 24
    camp_name = 'Белые' if camp == 'w' else 'Чёрные'
    return ['%s · V%d %s' % (camp_name, base + i // 6 + 1, MORTAL_CLUSTER_NAMES[i % 6])
            for i in range(MORTAL_TEAM_SLOTS)]


MORTAL_LOBBIES = {}   # code -> mortal team lobby (изолировано от LOBBIES)

# ------------------------------------------------------------
# Команда Фантомных Миров = ОДИН лагерь: 6 Фантомных игр × 16 фигур
# (стандартная шахматная партия) = 96 слотов. Слот 0 — капитан.
# Слот i: игра (i // 16 + 1), фигура (i % 16):
#   0..7 = задний ряд R N B Q K B N R, 8..15 = 8 пешек.
# ------------------------------------------------------------
PHANTOM_TEAM_SLOTS = 96
PHANTOM_TEAM_PIECES = ['R', 'N', 'B', 'Q', 'K', 'B', 'N', 'R'] + ['P'] * 8
PHANTOM_PIECE_NAMES = {
    'K': 'Король', 'Q': 'Ферзь', 'R': 'Ладья',
    'B': 'Офицер', 'N': 'Конь', 'P': 'Пешка',
}


def phantom_team_names(camp):
    """96 имён слотов команды Фантомных Миров одного лагеря.
    camp: 'w' — белые, 'b' — чёрные."""
    camp_name = 'Белые' if camp == 'w' else 'Чёрные'
    names = []
    for i in range(PHANTOM_TEAM_SLOTS):
        game = i // 16 + 1
        ptype = PHANTOM_TEAM_PIECES[i % 16]
        names.append('%s · Игра %d · %s' % (camp_name, game, PHANTOM_PIECE_NAMES[ptype]))
    return names


PHANTOM_LOBBIES = {}   # code -> phantom team lobby (изолировано от LOBBIES)

LOBBIES = {}     # code -> lobby
DUELS = {}       # duelId -> duel
LOCK = threading.Condition()
ONLINE_WINDOW = 20.0    # секунд: сколько «жив» игрок без опроса
POLL_TIMEOUT = 10.0     # секунд: длинный опрос
ROOM_TTL = 6 * 3600.0   # комната без активности удаляется через 6 часов

# Длинный опрос держит соединение до 10 секунд. На однопоточном хостинге
# (PythonAnywhere: 1 web-worker) это заблокировало бы все остальные запросы,
# поэтому WSGI-адаптер (pa_wsgi.py) включает SHORT_POLL: сервер отвечает
# сразу, а клиент сам выдерживает паузу между опросами (флаг shortPoll).
SHORT_POLL = False


def make_code():
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    while True:
        code = ''.join(random.choice(alphabet) for _ in range(4))
        if code not in LOBBIES and code not in MORTAL_LOBBIES and code not in PHANTOM_LOBBIES:
            return code


def make_id(prefix):
    return prefix + ''.join(random.choice(string.ascii_letters + string.digits) for _ in range(16))


def is_online(seen, now=None):
    now = now or time.time()
    return bool(seen) and (now - seen) < ONLINE_WINDOW


def remove_lobby_locked(code):
    """Удаляет лобби и все его дуэли. Вызывать только под захваченным LOCK."""
    if LOBBIES.pop(code, None) is None:
        return
    for d in [d for d, x in DUELS.items()
              if x['hostCode'] == code or x['guestCode'] == code]:
        DUELS.pop(d, None)
    # У оставшихся лобби убираем ссылки на удалённые дуэли
    for l in LOBBIES.values():
        if l.get('duel') and l['duel'] not in DUELS:
            l['duel'] = None


def purge_empty_lobbies():
    """Удаляет лобби, где не осталось ни одного живого игрока, — сразу же.
    Вызывать только под захваченным LOCK. Возвращает список удалённых кодов."""
    now = time.time()
    dead = [c for c, l in LOBBIES.items()
            if not any(s['kind'] == 'human' and is_online(s['seen'], now) for s in l['slots'])]
    for c in dead:
        remove_lobby_locked(c)
    return dead


def purge_dead_links():
    """Чистит ссылки «команда ↔ лобби Богов» на удалённые стороны.
    Вызывать только под захваченным LOCK:
      - лобби без команды: mortalLink/phantomLink, заявки и приглашения
        к удалённым командам;
      - команда без лобби: godLink, заявка и приглашение в удалённое лобби."""
    for l in LOBBIES.values():
        reqs = l.get('linkRequests')
        if reqs:
            l['linkRequests'] = [r for r in reqs if r['code'] in MORTAL_LOBBIES]
        preqs = l.get('phantomLinkRequests')
        if preqs:
            l['phantomLinkRequests'] = [r for r in preqs if r['code'] in PHANTOM_LOBBIES]
        ml = l.get('mortalLink')
        if ml and ml['code'] not in MORTAL_LOBBIES:
            l['mortalLink'] = None
        pl = l.get('phantomLink')
        if pl and pl['code'] not in PHANTOM_LOBBIES:
            l['phantomLink'] = None
        inv = l.get('mortalInvite')
        if inv and inv['code'] not in MORTAL_LOBBIES:
            l['mortalInvite'] = None
    for t in MORTAL_LOBBIES.values():
        gl = t.get('godLink')
        if gl and gl['code'] not in LOBBIES:
            t['godLink'] = None
        pt = t.get('pendingTo')
        if pt and pt not in LOBBIES:
            t['pendingTo'] = None
        gi = t.get('godInvite')
        if gi and gi['code'] not in LOBBIES:
            t['godInvite'] = None
    for t in PHANTOM_LOBBIES.values():
        gl = t.get('godLink')
        if gl and gl['code'] not in LOBBIES:
            t['godLink'] = None
        pt = t.get('pendingTo')
        if pt and pt not in LOBBIES:
            t['pendingTo'] = None


def remove_phantom_locked(code):
    """Удаляет команду Фантомных Миров и её ссылки на лобби. Вызывать
    только под захваченным LOCK."""
    PHANTOM_LOBBIES.pop(code, None)
    for l in LOBBIES.values():
        if l.get('phantomLink') and l['phantomLink']['code'] == code:
            l['phantomLink'] = None
        l['phantomLinkRequests'] = [r for r in l.get('phantomLinkRequests', [])
                                    if r['code'] != code]


def remove_mortal_locked(code):
    """Удаляет команду Смертных и всё её боковое: дуэли, где она гость,
    ссылки лобби на неё. Вызывать только под захваченным LOCK."""
    MORTAL_LOBBIES.pop(code, None)
    for d in [d for d, x in DUELS.items()
              if x.get('guestIsMortal') and x.get('guestCode') == code]:
        DUELS.pop(d, None)
    for l in LOBBIES.values():
        if l.get('duel') and l['duel'] not in DUELS:
            l['duel'] = None
        if l.get('mortalLink') and l['mortalLink']['code'] == code:
            l['mortalLink'] = None
        if l.get('mortalInvite') and l['mortalInvite']['code'] == code:
            l['mortalInvite'] = None


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return None


# На хостинге LAN-подсказка «другие устройства в этой же Wi-Fi сети»
# бессмысленна — прячем её. COSMIC_HOSTED выставляет WSGI-адаптер (pa_wsgi.py).
HOSTED = bool(os.environ.get('SPACE_ID') or os.environ.get('SPACE_HOST')
              or os.environ.get('COSMIC_HOSTED'))
LAN_IP = None if HOSTED else lan_ip()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def log_message(self, fmt, *args):
        try:
            # Через туннель запросы приходят с 127.0.0.1 — реальный IP клиента
            # виден в заголовке X-Forwarded-For (Cloudflare). Логируем его.
            addr = self.address_string()
            xff = self.headers.get('X-Forwarded-For', '')
            if xff:
                addr = xff.split(',')[0].strip() + ' (tunnel)'
            with open(os.path.join(ROOT, 'server.log'), 'a', encoding='utf-8') as f:
                f.write('%s - - [%s] %s\n' % (addr, self.log_date_time_string(), fmt % args))
        except Exception:
            pass

    def _json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        try:
            self.wfile.write(body)
        except ConnectionError:
            # Клиент отвалился до отправки ответа (BrokenPipe / ConnectionReset /
            # ConnectionAborted — WinError 10053 на Windows). Это не ошибка сервера.
            pass

    def _read_json(self):
        try:
            n = int(self.headers.get('Content-Length', '0') or '0')
            raw = self.rfile.read(n) if n > 0 else b''
            if not raw:
                return {}
            try:
                return json.loads(raw.decode('utf-8'))
            except UnicodeDecodeError:
                # Тolerant: даже если часть байтов повреждена, парсим ASCII-поля (code/token)
                return json.loads(raw.decode('utf-8', errors='replace'))
        except Exception:
            return {}

    # ---------------- GET ----------------
    def do_GET(self):
        u = urlparse(self.path)
        if u.path == '/api/lobbies':
            # token — «heartbeat»: опрос своего лобби обновляет присутствие игрока
            touch = (parse_qs(u.query).get('token') or [''])[0]
            return self._json({'ok': True, 'lobbies': self._lobbies_view(touch), 'serverIp': LAN_IP, 'port': PORT})
        if u.path == '/api/mortal/list':
            # GET-вариант списка команд Смертных (token — heartbeat слота)
            touch = (parse_qs(u.query).get('token') or [''])[0]
            return self._handle_mortal_list({'token': touch})
        if u.path == '/api/phantom/list':
            # GET-вариант списка команд Фантомных Миров (token — heartbeat)
            touch = (parse_qs(u.query).get('token') or [''])[0]
            return self._handle_phantom_list({'token': touch})
        if u.path == '/api/duel/poll':
            return self._handle_duel_poll(parse_qs(u.query))
        if u.path == '/api/ping':
            return self._json({'ok': True, 'time': time.time(), 'serverIp': LAN_IP, 'port': PORT})
        return super().do_GET()

    # ---------------- POST ----------------
    def do_POST(self):
        u = urlparse(self.path)
        data = self._read_json()
        if u.path == '/api/lobby/create':
            return self._handle_lobby_create(data)
        if u.path == '/api/lobby/join':
            return self._handle_lobby_join(data)
        if u.path == '/api/lobby/bots':
            return self._handle_lobby_bots(data)
        if u.path == '/api/lobby/start':
            return self._handle_lobby_start(data)
        if u.path == '/api/lobby/leave':
            return self._handle_lobby_leave(data)
        if u.path == '/api/lobby/list':
            return self._json({'ok': True, 'lobbies': self._lobbies_view(), 'serverIp': LAN_IP, 'port': PORT})
        # Команда Смертных (144 слота) — изолированные маршруты,
        # лобби Богов и дуэли не затрагиваются
        if u.path == '/api/mortal/create':
            return self._handle_mortal_create(data)
        if u.path == '/api/mortal/join':
            return self._handle_mortal_join(data)
        if u.path == '/api/mortal/leave':
            return self._handle_mortal_leave(data)
        if u.path == '/api/mortal/bots':
            return self._handle_mortal_bots(data)
        if u.path == '/api/mortal/link':
            return self._handle_mortal_link(data)
        if u.path == '/api/mortal/link/cancel':
            return self._handle_mortal_link_cancel(data)
        if u.path == '/api/mortal/link/respond':
            return self._handle_mortal_link_respond(data)
        if u.path == '/api/mortal/link/unlink':
            return self._handle_mortal_link_unlink(data)
        if u.path == '/api/mortal/invite':
            return self._handle_mortal_invite(data)
        if u.path == '/api/mortal/invite/cancel':
            return self._handle_mortal_invite_cancel(data)
        if u.path == '/api/mortal/invite/respond':
            return self._handle_mortal_invite_respond(data)
        if u.path == '/api/mortal/list':
            return self._handle_mortal_list(data)
        # Команда Фантомных Миров (96 слотов за сторону) — изолированные
        # маршруты, лобби Богов, Смертные и дуэли не затрагиваются
        if u.path == '/api/phantom/create':
            return self._handle_phantom_create(data)
        if u.path == '/api/phantom/join':
            return self._handle_phantom_join(data)
        if u.path == '/api/phantom/leave':
            return self._handle_phantom_leave(data)
        if u.path == '/api/phantom/bots':
            return self._handle_phantom_bots(data)
        if u.path == '/api/phantom/list':
            return self._handle_phantom_list(data)
        # Связь «команда Фантомных Миров ↔ лобби Богов» (зеркало связи Смертных)
        if u.path == '/api/phantom/link':
            return self._handle_phantom_link(data)
        if u.path == '/api/phantom/link/cancel':
            return self._handle_phantom_link_cancel(data)
        if u.path == '/api/phantom/link/respond':
            return self._handle_phantom_link_respond(data)
        if u.path == '/api/phantom/link/unlink':
            return self._handle_phantom_link_unlink(data)
        if u.path == '/api/challenge':
            return self._handle_challenge(data)
        if u.path == '/api/duel/poll':
            return self._handle_duel_poll(parse_qs(u.query))
        if u.path == '/api/duel/push':
            return self._handle_duel_push(data)
        if u.path == '/api/duel/intent':
            return self._handle_duel_intent(data)
        return self._json({'ok': False, 'error': 'not found'}, 404)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.send_header('Content-Length', '0')
        self.end_headers()

    # ---------------- Лобби ----------------
    def _touch_lobby_slot(self, lobby, slot, token, now):
        """Heartbeat игрока в его слоте лобби: обновляет присутствие.
        Если слот уже сброшен в «ожидание» (игрок отключался) —
        вернувшемуся игроку с тем же токеном возвращаем его слот."""
        s = lobby['slots'][slot]
        if s['kind'] == 'human' and s.get('token') == token:
            s['seen'] = now
            return True
        if s['kind'] == 'empty' and s.get('staleToken') == token:
            s['kind'] = 'human'
            s['token'] = token
            s['name'] = s.pop('staleName', None) or s['name']
            s['seen'] = now
            s.pop('staleToken', None)
            return True
        return False

    def _lobbies_view(self, touch_token=None):
        now = time.time()
        view = []
        with LOCK:
            # 1) Heartbeat: опрос со своим token продлевает присутствие слота
            #    (и возвращает слот, если он успел сброситься в «ожидание»)
            if touch_token:
                for l in LOBBIES.values():
                    for i in range(len(l['slots'])):
                        if self._touch_lobby_slot(l, i, touch_token, now):
                            break
            # 2) Отвалившиеся игроки — слот возвращается в «ожидание».
            #    Токен и имя запоминаем: вернувшийся игрок займёт свой слот.
            #    Хозяин — не особая причина закрыть лобби: пока есть другие
            #    живые игроки, лобби живёт (удаляется только когда вышли все).
            for l in LOBBIES.values():
                l['hostSeen'] = now
                for i, s in enumerate(l['slots']):
                    if s['kind'] == 'human' and not is_online(s['seen'], now):
                        s['staleToken'] = s.get('token')
                        s['staleName'] = s['name']
                        s['kind'] = 'empty'
                        s['token'] = None
                        s['name'] = DEFAULT_NAMES[i]
                        s['seen'] = 0.0
            # 3) Лобби, где не осталось ни одного живого игрока, удаляются сразу
            purge_empty_lobbies()
            # 3b) Чистим ссылки на удалённые команды/лобби (Обе стороны связи)
            purge_dead_links()
            # 4) Представление для списка лобби
            for code, l in LOBBIES.items():
                humans = sum(1 for s in l['slots'] if s['kind'] == 'human' and is_online(s['seen'], now))
                bots = sum(1 for s in l['slots'] if s['kind'] == 'bot')
                ready = all(s['kind'] != 'empty' for s in l['slots'])
                # Связь с командой Смертных: живые счётчики или None, если
                # команда удалена (purge_dead_links уже почистил лобби)
                ml = l.get('mortalLink')
                if ml:
                    t = MORTAL_LOBBIES.get(ml['code'])
                    if t:
                        ml = dict(ml)
                        ml['humans'] = sum(1 for s in t['slots'] if s['kind'] == 'human')
                        ml['bots'] = sum(1 for s in t['slots'] if s['kind'] == 'bot')
                # Связь с командой Фантомных Миров: живые счётчики или None
                pl = l.get('phantomLink')
                if pl:
                    pt = PHANTOM_LOBBIES.get(pl['code'])
                    if pt:
                        pl = dict(pl)
                        pl['humans'] = sum(1 for s in pt['slots'] if s['kind'] == 'human')
                        pl['bots'] = sum(1 for s in pt['slots'] if s['kind'] == 'bot')
                # Информация о своей дуэли: кто симулятор (hostCode) и гость-ли
                # смертная команда (нужно клиенту, чтобы построить доски с королями)
                duel_id = l.get('duel')
                duel_host = False
                duel_guest_mortal = False
                if duel_id:
                    d = DUELS.get(duel_id)
                    if d:
                        duel_host = d.get('hostCode') == code
                        duel_guest_mortal = bool(d.get('guestIsMortal'))
                view.append({
                    'code': code,
                    'host': l['hostName'],
                    'humans': humans,
                    'bots': bots,
                    'ready': ready,
                    'duel': duel_id,
                    'duelHost': duel_host,
                    'duelGuestIsMortal': duel_guest_mortal,
                    'mortalLink': ml,
                    'phantomLink': pl,
                    'mortalInvite': l.get('mortalInvite'),
                    'linkRequests': l.get('linkRequests', []),
                    'phantomLinkRequests': l.get('phantomLinkRequests', []),
                    'slots': [{'name': s['name'], 'kind': s['kind'],
                               'online': (s['kind'] == 'human' and is_online(s['seen'], now)) or
                                         (s['kind'] == 'bot')}
                              for s in l['slots']],
                })
        return view

    def _handle_lobby_create(self, data):
        with LOCK:
            code = make_code()
            hostName = str(data.get('name') or 'Хозяин')[:20]
            lobby = {
                'code': code,
                'hostToken': make_id('h'),
                'hostName': hostName,
                'hostSeen': time.time(),
                'slots': [],
                'duel': None,
                'created': time.time(),
            }
            for i in range(MAX_SLOTS):
                if i == 0:
                    lobby['slots'].append({'kind': 'human', 'token': lobby['hostToken'],
                                           'name': hostName, 'seen': time.time()})
                else:
                    lobby['slots'].append({'kind': 'empty', 'token': None,
                                           'name': DEFAULT_NAMES[i], 'seen': 0.0})
            LOBBIES[code] = lobby
            LOCK.notify_all()
            return self._json({'ok': True, 'code': code, 'token': lobby['hostToken'], 'slot': 0,
                               'serverIp': LAN_IP, 'port': PORT})

    def _handle_lobby_join(self, data):
        code = str(data.get('code', '')).upper().strip()
        name = str(data.get('name') or '')[:20]
        with LOCK:
            lobby = LOBBIES.get(code)
            if not lobby:
                return self._json({'ok': False, 'error': 'Лобби не найдено'}, 404)
            now = time.time()
            lobby['hostSeen'] = now
            slot = None
            # Сначала — пустые слоты
            for i in range(1, MAX_SLOTS):
                if lobby['slots'][i]['kind'] == 'empty':
                    slot = i
                    break
            # Затем — слоты с БОТАМИ: живой игрок может подключиться и
            # занять место бота (боты держат лобби готовым, но уступают людям)
            if slot is None:
                for i in range(1, MAX_SLOTS):
                    if lobby['slots'][i]['kind'] == 'bot':
                        slot = i
                        break
            # Затем — отвалившиеся люди
            if slot is None:
                for i in range(1, MAX_SLOTS):
                    s = lobby['slots'][i]
                    if s['kind'] == 'human' and not is_online(s['seen'], now):
                        slot = i
                        break
            if slot is None:
                return self._json({'ok': False, 'error': 'Лобби заполнено'}, 409)
            token = make_id('g')
            lobby['slots'][slot] = {'kind': 'human', 'token': token,
                                    'name': name or DEFAULT_NAMES[slot], 'seen': now}
            LOCK.notify_all()
            return self._json({'ok': True, 'token': token, 'slot': slot, 'code': code,
                               'serverIp': LAN_IP, 'port': PORT})

    def _handle_lobby_start(self, data):
        """«Начать Игру!!!» — мгновенное лобби, полностью укомплектованное
        ботами (хозяин + 23 ботов). Готово отвечать на вызовы сразу."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token', ''))
        with LOCK:
            lobby = LOBBIES.get(code)
            if not lobby or token != lobby['hostToken']:
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            now = time.time()
            lobby['hostSeen'] = now
            for i in range(MAX_SLOTS):
                if lobby['slots'][i]['kind'] == 'empty':
                    lobby['slots'][i] = {'kind': 'bot', 'token': None,
                                         'name': BOT_NAMES[i % len(BOT_NAMES)], 'seen': now}
            LOCK.notify_all()
            return self._json({'ok': True, 'ready': True})

    def _handle_lobby_bots(self, data):
        code = str(data.get('code', '')).upper()
        token = str(data.get('token', ''))
        with LOCK:
            lobby = LOBBIES.get(code)
            if not lobby or token != lobby['hostToken']:
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            lobby['hostSeen'] = time.time()
            filled = 0
            for i in range(MAX_SLOTS):
                s = lobby['slots'][i]
                if s['kind'] == 'empty':
                    lobby['slots'][i] = {'kind': 'bot', 'token': None,
                                         'name': BOT_NAMES[i % len(BOT_NAMES)], 'seen': time.time()}
                if lobby['slots'][i]['kind'] != 'empty':
                    filled += 1
            LOCK.notify_all()
            return self._json({'ok': True, 'ready': filled == MAX_SLOTS, 'filled': filled})

    def _handle_lobby_leave(self, data):
        code = str(data.get('code', '')).upper()
        token = str(data.get('token', ''))
        slot = data.get('slot')
        with LOCK:
            lobby = LOBBIES.get(code)
            if lobby and isinstance(slot, int) and 0 <= slot < MAX_SLOTS:
                s = lobby['slots'][slot]
                if s['token'] and s['token'] == token:
                    # Слот игрока сразу освобождается (включая хозяина)
                    lobby['slots'][slot] = {'kind': 'empty', 'token': None,
                                            'name': DEFAULT_NAMES[slot], 'seen': 0.0}
                    # Лобби живёт, пока в нём есть живые игроки;
                    # удаляется сразу, когда вышли все
                    purge_empty_lobbies()
                    purge_dead_links()
                    LOCK.notify_all()
            return self._json({'ok': True})

    # ---------------- Команда Смертных (144 слота) ----------------
    # Полностью изолированный блок: не трогает лобби Богов и дуэли.
    # Команда = ОДИН лагерь: 24 наместника-короля × 6 фигур = 144 слота.
    # Слот 0 — капитан (создатель), он же король-наместник первого
    # кластера. Белый лагерь — наместники V0..V23, чёрный — V24..V47
    # (нумерация как на доске 72x72). Чёрных — за чёрные слоты, белых —
    # за белые: перемешивания лагерей нет.

    def _mortal_view(self, lobby, touch_token=None, now=None):
        """Представление команды Смертных для клиента. touch_token —
        heartbeat: продлевает присутствие игрока (или возвращает ему слот,
        если он успел сброситься в «ожидание»)."""
        now = now or time.time()
        camp = lobby.get('camp', 'w')
        base = 0 if camp == 'w' else 24
        names = lobby.get('names') or mortal_team_names(camp)
        if touch_token:
            for i in range(MORTAL_TEAM_SLOTS):
                s = lobby['slots'][i]
                if s['kind'] == 'human' and s.get('token') == touch_token:
                    s['seen'] = now
                    break
                if s['kind'] == 'empty' and s.get('staleToken') == touch_token:
                    s['kind'] = 'human'
                    s['token'] = touch_token
                    s['name'] = s.pop('staleName', None) or s['name']
                    s['seen'] = now
                    s.pop('staleToken', None)
                    break
        # Отвалившиеся игроки — слот в «ожидание» (токен запоминаем)
        for i in range(MORTAL_TEAM_SLOTS):
            s = lobby['slots'][i]
            if s['kind'] == 'human' and not is_online(s['seen'], now):
                s['staleToken'] = s.get('token')
                s['staleName'] = s['name']
                s['kind'] = 'empty'
                s['token'] = None
                s['name'] = names[i]
                s['seen'] = 0.0
        humans = sum(1 for s in lobby['slots'] if s['kind'] == 'human')
        bots = sum(1 for s in lobby['slots'] if s['kind'] == 'bot')
        return {
            'code': lobby['code'],
            'captain': lobby['captainName'],
            'camp': camp,
            'humans': humans,
            'bots': bots,
            'godLink': lobby.get('godLink'),
            'pendingTo': lobby.get('pendingTo'),
            'godInvite': lobby.get('godInvite'),
            'duel': self._mortal_duel_of(lobby['code']),
            'slots': [
                {'name': s['name'], 'kind': s['kind'],
                 'cluster': base + i // 6,          # глобальный номер V0..V47
                 'piece': MORTAL_CLUSTER_PIECES[i % 6],
                 'online': (s['kind'] == 'human' and is_online(s['seen'], now))}
                for i, s in enumerate(lobby['slots'])
            ],
        }

    def _mortal_find_slot(self, lobby, token, now):
        """Найти слот игрока по токену (активный или «ожидание»)."""
        for i in range(MORTAL_TEAM_SLOTS):
            s = lobby['slots'][i]
            if (s['kind'] == 'human' and s.get('token') == token) or s.get('staleToken') == token:
                return i
        return None

    def _team_slot_auth(self, team, slot, token, now):
        """Авторизация игрока по слоту команды (Смертные/Фантомные Миры)
        в дуэли лагерёв: продлевает присутствие активного игрока или
        возвращает слот вернувшемуся (токен в «ожидании»)."""
        if not team or not isinstance(slot, int) or not (0 <= slot < len(team['slots'])):
            return False
        ms = team['slots'][slot]
        if ms['kind'] == 'human' and ms.get('token') == token:
            ms['seen'] = now
            return True
        if ms.get('staleToken') == token:
            ms['kind'] = 'human'
            ms['token'] = token
            ms['name'] = ms.pop('staleName', None) or ms['name']
            ms['seen'] = now
            ms.pop('staleToken', None)
            return True
        return False

    def _handle_mortal_create(self, data):
        with LOCK:
            code = make_code()
            captain = str(data.get('name') or 'Капитан')[:20]
            # Лагерь команды: 'w' — белые (V0..V23), 'b' — чёрные (V24..V47)
            camp = 'b' if str(data.get('camp') or 'w').lower() == 'b' else 'w'
            names = mortal_team_names(camp)
            now = time.time()
            lobby = {
                'code': code,
                'captainToken': make_id('m'),
                'captainName': captain,
                'camp': camp,
                'names': names,
                'created': now,
                'slots': [],
            }
            for i in range(MORTAL_TEAM_SLOTS):
                if i == 0:
                    lobby['slots'].append({'kind': 'human', 'token': lobby['captainToken'],
                                           'name': captain, 'seen': now})
                else:
                    lobby['slots'].append({'kind': 'empty', 'token': None,
                                           'name': names[i], 'seen': 0.0})
            MORTAL_LOBBIES[code] = lobby
            LOCK.notify_all()
            return self._json({'ok': True, 'code': code, 'token': lobby['captainToken'],
                               'slot': 0, 'camp': camp, 'serverIp': LAN_IP, 'port': PORT})

    def _handle_mortal_join(self, data):
        code = str(data.get('code', '')).upper().strip()
        name = str(data.get('name') or '')[:20]
        with LOCK:
            lobby = MORTAL_LOBBIES.get(code)
            if not lobby:
                return self._json({'ok': False, 'error': 'Команда не найдена'}, 404)
            now = time.time()
            # Вернувшийся игрок (токен в «ожидании») — возвращаем его слот
            token0 = str(data.get('token') or '')
            if token0:
                idx = self._mortal_find_slot(lobby, token0, now)
                if idx is not None:
                    s = lobby['slots'][idx]
                    s['kind'] = 'human'
                    s['token'] = token0
                    s['name'] = name or s.get('staleName') or s['name']
                    s['seen'] = now
                    s.pop('staleToken', None)
                    LOCK.notify_all()
                    return self._json({'ok': True, 'code': code, 'token': token0,
                                       'slot': idx, 'camp': lobby.get('camp', 'w'),
                                       'serverIp': LAN_IP, 'port': PORT})
            # Сначала пустые слоты, затем слоты с БОТАМИ: живой игрок может
            # занять место бота (боты держат команду собранной, но уступают
            # людям — как на Уровне Богов), затем слоты отвалившихся людей
            slot = None
            for i in range(1, MORTAL_TEAM_SLOTS):
                if lobby['slots'][i]['kind'] == 'empty':
                    slot = i
                    break
            if slot is None:
                for i in range(1, MORTAL_TEAM_SLOTS):
                    if lobby['slots'][i]['kind'] == 'bot':
                        slot = i
                        break
            if slot is None:
                for i in range(1, MORTAL_TEAM_SLOTS):
                    s = lobby['slots'][i]
                    if s['kind'] == 'human' and not is_online(s['seen'], now):
                        slot = i
                        break
            if slot is None:
                return self._json({'ok': False, 'error': 'Команда заполнена (144/144)'}, 409)
            token = make_id('t')
            names = lobby.get('names') or mortal_team_names(lobby.get('camp', 'w'))
            lobby['slots'][slot] = {'kind': 'human', 'token': token,
                                    'name': name or names[slot], 'seen': now}
            LOCK.notify_all()
            return self._json({'ok': True, 'code': code, 'token': token,
                               'slot': slot, 'camp': lobby.get('camp', 'w'),
                               'serverIp': LAN_IP, 'port': PORT})

    def _handle_mortal_leave(self, data):
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        slot = data.get('slot')
        with LOCK:
            lobby = MORTAL_LOBBIES.get(code)
            if lobby and isinstance(slot, int) and 0 <= slot < MORTAL_TEAM_SLOTS:
                s = lobby['slots'][slot]
                if s['token'] and s['token'] == token:
                    names = lobby.get('names') or mortal_team_names(lobby.get('camp', 'w'))
                    lobby['slots'][slot] = {'kind': 'empty', 'token': None,
                                            'name': names[slot], 'seen': 0.0}
                    LOCK.notify_all()
            return self._json({'ok': True})

    def _handle_mortal_bots(self, data):
        """«Добавить ботов в пустые слоты» — как на Уровне Богов, но только
        для команды Смертных. Доступ — только капитану (создателю). Боты
        держат команду собранной, но уступают место живым людям при входе."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        with LOCK:
            lobby = MORTAL_LOBBIES.get(code)
            if not lobby or token != lobby.get('captainToken'):
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            now = time.time()
            filled = 0
            for i in range(MORTAL_TEAM_SLOTS):
                s = lobby['slots'][i]
                if s['kind'] == 'empty':
                    lobby['slots'][i] = {'kind': 'bot', 'token': None,
                                         'name': BOT_NAMES[i % len(BOT_NAMES)], 'seen': now}
                if lobby['slots'][i]['kind'] != 'empty':
                    filled += 1
            LOCK.notify_all()
            return self._json({'ok': True, 'ready': filled == MORTAL_TEAM_SLOTS,
                               'filled': filled})

    # ---------------- Связь «команда Смертных ↔ лобби Богов» ----------------
    # Вариант 2 («только король»): команда привязывается К ОДНОМУ лобби.
    # 24 короля-наместника команды связываются 1:1 со 24 слотами-Богами
    # лобби через таблицу Бог↔Наместник (лагерь команды задаёт половину
    # таблицы: белые V0..V23 ↔ белые Боги, чёрные V24..V47 ↔ чёрные).
    # Пять фигур свиты кластера остаются на доске Смертных и в связку не
    # входят. Хост Смертных выбирает лобби и отправляет заявку; хозяин
    # лобби Богов принимает или отклоняет её. Ссылки хранятся на обеих
    # сторонах и чистятся при удалении лобби/команды (purge_dead_links).

    def _handle_mortal_link(self, data):
        """Заявка капитана команды Смертных на подключение к лобби Богов."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        target = str(data.get('target', '')).upper().strip()
        with LOCK:
            team = MORTAL_LOBBIES.get(code)
            if not team or token != team.get('captainToken'):
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            if team.get('godLink'):
                return self._json({'ok': False, 'error': 'Команда уже подключена к лобби'}, 409)
            if team.get('pendingTo'):
                return self._json({'ok': False, 'error': 'Заявка уже отправлена'}, 409)
            lobby = LOBBIES.get(target)
            if not lobby:
                return self._json({'ok': False, 'error': 'Лобби не найдено'}, 404)
            if lobby.get('mortalLink'):
                return self._json({'ok': False, 'error': 'Лобби уже подключено к команде'}, 409)
            reqs = lobby.setdefault('linkRequests', [])
            if any(r['code'] == code for r in reqs):
                return self._json({'ok': False, 'error': 'Заявка уже отправлена'}, 409)
            reqs.append({'code': code, 'captain': team['captainName'],
                         'camp': team.get('camp', 'w'), 'ts': time.time()})
            team['pendingTo'] = target
            LOCK.notify_all()
            return self._json({'ok': True})

    def _handle_mortal_link_cancel(self, data):
        """Капитан отзывает свою заявку (пока хозяин лобби не ответил)."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        with LOCK:
            team = MORTAL_LOBBIES.get(code)
            if not team or token != team.get('captainToken'):
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            target = team.get('pendingTo')
            if target:
                lobby = LOBBIES.get(target)
                if lobby:
                    lobby['linkRequests'] = [r for r in lobby.get('linkRequests', [])
                                             if r['code'] != code]
                team['pendingTo'] = None
            LOCK.notify_all()
            return self._json({'ok': True})

    def _handle_mortal_link_respond(self, data):
        """Хозяин лобби Богов принимает ('да, подключайся') или отклоняет заявку."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        req_code = str(data.get('request', '')).upper()
        accept = bool(data.get('accept'))
        with LOCK:
            lobby = LOBBIES.get(code)
            if not lobby or token != lobby.get('hostToken'):
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            reqs = lobby.get('linkRequests', [])
            req = next((r for r in reqs if r['code'] == req_code), None)
            if not req:
                return self._json({'ok': False, 'error': 'Заявка не найдена'}, 404)
            reqs.remove(req)
            team = MORTAL_LOBBIES.get(req_code)
            if not accept:
                if team:
                    team['pendingTo'] = None
                LOCK.notify_all()
                return self._json({'ok': True, 'accepted': False})
            if not team:
                return self._json({'ok': False, 'error': 'Команда уже вышла'}, 409)
            if team.get('godLink') or lobby.get('mortalLink'):
                return self._json({'ok': False, 'error': 'Уже есть подключение'}, 409)
            now = time.time()
            lobby['mortalLink'] = {'code': req_code, 'camp': team.get('camp', 'w'),
                                   'captain': team['captainName'], 'since': now}
            team['godLink'] = {'code': code, 'host': lobby['hostName'], 'since': now}
            team['pendingTo'] = None
            # Команда привязана — остальные заявки к этому лобби не нужны
            lobby['linkRequests'] = []
            LOCK.notify_all()
            return self._json({'ok': True, 'accepted': True})

    def _handle_mortal_link_unlink(self, data):
        """Отключить команду от лобби: может хозяин лобби или капитан команды."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        with LOCK:
            lobby = LOBBIES.get(code)
            if lobby and token == lobby.get('hostToken') and lobby.get('mortalLink'):
                t = MORTAL_LOBBIES.get(lobby['mortalLink']['code'])
                lobby['mortalLink'] = None
                if t and t.get('godLink') and t['godLink']['code'] == code:
                    t['godLink'] = None
                LOCK.notify_all()
                return self._json({'ok': True})
            team = MORTAL_LOBBIES.get(code)
            if team and token == team.get('captainToken') and team.get('godLink'):
                l = LOBBIES.get(team['godLink']['code'])
                team['godLink'] = None
                if l and l.get('mortalLink') and l['mortalLink']['code'] == code:
                    l['mortalLink'] = None
                LOCK.notify_all()
                return self._json({'ok': True})
            return self._json({'ok': False, 'error': 'Нет подключения или доступа'}, 403)

    # ---------------- Боевой вызов «лобби Богов ↔ команда Смертных» ----------------
    # Хозяин лобби приглашает привязанную команду в игру; капитан принимает
    # или отклоняет. Принятый вызов создаёт дуэль: лобби Богов (чёрные, host)
    # против 24 королей-наместников команды (белые, guest). Смертные ходят
    # только королями (слоты кластера i % 6 == 0); свита остаётся на доске.

    def _mortal_duel_of(self, team_code):
        """Активная дуэль, где команда Смертных участвует (или None):
        гостья старого боя «лобби против команды» либо привязанная команда
        в дуэли лагерёв."""
        for d, duel in DUELS.items():
            if duel.get('guestIsMortal') and duel.get('guestCode') == team_code:
                return d
            if team_code and team_code in (duel.get('hostMortal'), duel.get('guestMortal')):
                return d
        return None

    def _phantom_duel_of(self, team_code):
        """Активная дуэль, где привязанная команда Фантомных Миров участвует
        в дуэли лагерёв (или None)."""
        for d, duel in DUELS.items():
            if team_code and team_code in (duel.get('hostPhantom'), duel.get('guestPhantom')):
                return d
        return None

    def _handle_mortal_invite(self, data):
        """Хозяин лобби приглашает привязанную команду Смертных в игру."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        with LOCK:
            lobby = LOBBIES.get(code)
            if not lobby or token != lobby.get('hostToken'):
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            ml = lobby.get('mortalLink')
            if not ml:
                return self._json({'ok': False, 'error': 'К лобби не подключена команда'}, 409)
            if lobby.get('duel'):
                return self._json({'ok': False, 'error': 'Лобби уже в бою'}, 409)
            team = MORTAL_LOBBIES.get(ml['code'])
            if not team:
                return self._json({'ok': False, 'error': 'Команда уже вышла'}, 409)
            if lobby.get('mortalInvite') and lobby['mortalInvite'].get('code') == team['code']:
                return self._json({'ok': True, 'already': True})
            now = time.time()
            lobby['mortalInvite'] = {'code': team['code'], 'captain': team['captainName'],
                                     'camp': team.get('camp', 'w'), 'ts': now}
            team['godInvite'] = {'code': code, 'host': lobby['hostName'], 'ts': now}
            LOCK.notify_all()
            return self._json({'ok': True})

    def _handle_mortal_invite_cancel(self, data):
        """Хозяин лобби отзывает ещё не принятое приглашение."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        with LOCK:
            lobby = LOBBIES.get(code)
            if not lobby or token != lobby.get('hostToken'):
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            inv = lobby.get('mortalInvite')
            if inv:
                team = MORTAL_LOBBIES.get(inv['code'])
                if team and team.get('godInvite') and team['godInvite'].get('code') == code:
                    team['godInvite'] = None
                lobby['mortalInvite'] = None
            LOCK.notify_all()
            return self._json({'ok': True})

    def _handle_mortal_invite_respond(self, data):
        """Капитан команды принимает ('да, играем') или отклоняет вызов."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        accept = bool(data.get('accept'))
        with LOCK:
            team = MORTAL_LOBBIES.get(code)
            if not team or token != team.get('captainToken'):
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            inv = team.get('godInvite')
            if not inv:
                return self._json({'ok': False, 'error': 'Приглашения нет'}, 404)
            lobby = LOBBIES.get(inv['code'])
            team['godInvite'] = None
            if lobby:
                lobby['mortalInvite'] = None
            if not accept:
                LOCK.notify_all()
                return self._json({'ok': True, 'accepted': False})
            if not lobby:
                return self._json({'ok': False, 'error': 'Лобби уже закрыто'}, 409)
            if lobby.get('duel'):
                return self._json({'ok': False, 'error': 'Лобби уже в бою'}, 409)
            ml = lobby.get('mortalLink')
            if not ml or ml.get('code') != code:
                return self._json({'ok': False, 'error': 'Связь с лобби потеряна'}, 409)
            now = time.time()
            duel_id = make_id('d')
            duel = {
                'id': duel_id,
                'hostCode': lobby['code'],
                'hostToken': lobby['hostToken'],
                'guestCode': code,
                'guestIsMortal': True,
                'state': None,
                'version': 0,
                'intents': [],
                'hostSeen': now,
                'guestSeen': now,
            }
            DUELS[duel_id] = duel
            lobby['duel'] = duel_id
            LOCK.notify_all()
            return self._json({'ok': True, 'accepted': True, 'duel': duel_id})

    def _handle_mortal_list(self, data):
        """Список команд Смертных (token — heartbeat своего слота)."""
        token = str((data or {}).get('token') or '')
        with LOCK:
            now = time.time()
            # Heartbeat: токен может относиться и к лобби Богов, и к команде
            touched = False
            if token and not touched:
                for l in MORTAL_LOBBIES.values():
                    if self._mortal_find_slot(l, token, now) is not None:
                        self._mortal_view(l, token, now)
                        touched = True
                        break
            # Пустые команды (без живых людей) удаляем
            dead = [c for c, l in MORTAL_LOBBIES.items()
                    if not any(s['kind'] == 'human' and is_online(s['seen'], now)
                               for s in l['slots'])]
            for c in dead:
                remove_mortal_locked(c)
            # Ссылки на удалённые стороны чистим сразу (обе стороны связи)
            purge_dead_links()
            views = [self._mortal_view(l, None, now) for l in MORTAL_LOBBIES.values()]
            return self._json({'ok': True, 'teams': views, 'serverIp': LAN_IP, 'port': PORT})

    # ---------------- Команда Фантомных Миров (96 слотов за сторону) ----------------
    # Полностью изолированный блок: не трогает лобби Богов, команду
    # Смертных и дуэли. Команда = ОДИН лагерь: 6 Фантомных игр × 16
    # фигур = 96 слотов. Слот 0 — капитан (создатель). Слот i = фигура
    # (i % 16) игры (i // 16 + 1): задний ряд R N B Q K B N R + 8 пешек.
    # Чёрных — за чёрные слоты, белых — за белые: перемешивания нет.

    def _phantom_view(self, lobby, touch_token=None, now=None):
        """Представление команды Фантомных Миров для клиента. touch_token —
        heartbeat: продлевает присутствие игрока (или возвращает ему слот,
        если он успел сброситься в «ожидание»)."""
        now = now or time.time()
        camp = lobby.get('camp', 'w')
        names = lobby.get('names') or phantom_team_names(camp)
        if touch_token:
            for i in range(PHANTOM_TEAM_SLOTS):
                s = lobby['slots'][i]
                if s['kind'] == 'human' and s.get('token') == touch_token:
                    s['seen'] = now
                    break
                if s['kind'] == 'empty' and s.get('staleToken') == touch_token:
                    s['kind'] = 'human'
                    s['token'] = touch_token
                    s['name'] = s.pop('staleName', None) or s['name']
                    s['seen'] = now
                    s.pop('staleToken', None)
                    break
        # Отвалившиеся игроки — слот в «ожидание» (токен запоминаем)
        for i in range(PHANTOM_TEAM_SLOTS):
            s = lobby['slots'][i]
            if s['kind'] == 'human' and not is_online(s['seen'], now):
                s['staleToken'] = s.get('token')
                s['staleName'] = s['name']
                s['kind'] = 'empty'
                s['token'] = None
                s['name'] = names[i]
                s['seen'] = 0.0
        humans = sum(1 for s in lobby['slots'] if s['kind'] == 'human')
        bots = sum(1 for s in lobby['slots'] if s['kind'] == 'bot')
        return {
            'code': lobby['code'],
            'captain': lobby['captainName'],
            'camp': camp,
            'humans': humans,
            'bots': bots,
            'godLink': lobby.get('godLink'),
            'pendingTo': lobby.get('pendingTo'),
            'duel': self._phantom_duel_of(lobby['code']),
            'slots': [
                {'name': s['name'], 'kind': s['kind'],
                 'game': i // 16 + 1,                 # номер Фантомной игры 1..6
                 'piece': PHANTOM_TEAM_PIECES[i % 16],  # тип фигуры
                 'online': (s['kind'] == 'human' and is_online(s['seen'], now))}
                for i, s in enumerate(lobby['slots'])
            ],
        }

    def _phantom_find_slot(self, lobby, token, now):
        """Найти слот игрока по токену (активный или «ожидание»)."""
        for i in range(PHANTOM_TEAM_SLOTS):
            s = lobby['slots'][i]
            if (s['kind'] == 'human' and s.get('token') == token) or s.get('staleToken') == token:
                return i
        return None

    def _handle_phantom_create(self, data):
        with LOCK:
            code = make_code()
            captain = str(data.get('name') or 'Капитан')[:20]
            # Лагерь команды: 'w' — белые, 'b' — чёрные
            camp = 'b' if str(data.get('camp') or 'w').lower() == 'b' else 'w'
            names = phantom_team_names(camp)
            now = time.time()
            lobby = {
                'code': code,
                'captainToken': make_id('p'),
                'captainName': captain,
                'camp': camp,
                'names': names,
                'created': now,
                'slots': [],
            }
            for i in range(PHANTOM_TEAM_SLOTS):
                if i == 0:
                    lobby['slots'].append({'kind': 'human', 'token': lobby['captainToken'],
                                           'name': captain, 'seen': now})
                else:
                    lobby['slots'].append({'kind': 'empty', 'token': None,
                                           'name': names[i], 'seen': 0.0})
            PHANTOM_LOBBIES[code] = lobby
            LOCK.notify_all()
            return self._json({'ok': True, 'code': code, 'token': lobby['captainToken'],
                               'slot': 0, 'camp': camp, 'serverIp': LAN_IP, 'port': PORT})

    def _handle_phantom_join(self, data):
        code = str(data.get('code', '')).upper().strip()
        name = str(data.get('name') or '')[:20]
        with LOCK:
            lobby = PHANTOM_LOBBIES.get(code)
            if not lobby:
                return self._json({'ok': False, 'error': 'Команда не найдена'}, 404)
            now = time.time()
            # Вернувшийся игрок (токен в «ожидании») — возвращаем его слот
            token0 = str(data.get('token') or '')
            if token0:
                idx = self._phantom_find_slot(lobby, token0, now)
                if idx is not None:
                    s = lobby['slots'][idx]
                    s['kind'] = 'human'
                    s['token'] = token0
                    s['name'] = name or s.get('staleName') or s['name']
                    s['seen'] = now
                    s.pop('staleToken', None)
                    LOCK.notify_all()
                    return self._json({'ok': True, 'code': code, 'token': token0,
                                       'slot': idx, 'camp': lobby.get('camp', 'w'),
                                       'serverIp': LAN_IP, 'port': PORT})
            # Сначала пустые слоты, затем слоты с БОТАМИ: живой игрок может
            # занять место бота (боты уступают людям), затем слоты отвалившихся
            slot = None
            for i in range(1, PHANTOM_TEAM_SLOTS):
                if lobby['slots'][i]['kind'] == 'empty':
                    slot = i
                    break
            if slot is None:
                for i in range(1, PHANTOM_TEAM_SLOTS):
                    if lobby['slots'][i]['kind'] == 'bot':
                        slot = i
                        break
            if slot is None:
                for i in range(1, PHANTOM_TEAM_SLOTS):
                    s = lobby['slots'][i]
                    if s['kind'] == 'human' and not is_online(s['seen'], now):
                        slot = i
                        break
            if slot is None:
                return self._json({'ok': False, 'error': 'Команда заполнена (96/96)'}, 409)
            token = make_id('t')
            names = lobby.get('names') or phantom_team_names(lobby.get('camp', 'w'))
            lobby['slots'][slot] = {'kind': 'human', 'token': token,
                                    'name': name or names[slot], 'seen': now}
            LOCK.notify_all()
            return self._json({'ok': True, 'code': code, 'token': token,
                               'slot': slot, 'camp': lobby.get('camp', 'w'),
                               'serverIp': LAN_IP, 'port': PORT})

    def _handle_phantom_leave(self, data):
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        slot = data.get('slot')
        with LOCK:
            lobby = PHANTOM_LOBBIES.get(code)
            if lobby and isinstance(slot, int) and 0 <= slot < PHANTOM_TEAM_SLOTS:
                s = lobby['slots'][slot]
                if s['token'] and s['token'] == token:
                    names = lobby.get('names') or phantom_team_names(lobby.get('camp', 'w'))
                    lobby['slots'][slot] = {'kind': 'empty', 'token': None,
                                            'name': names[slot], 'seen': 0.0}
                    LOCK.notify_all()
            return self._json({'ok': True})

    def _handle_phantom_bots(self, data):
        """«Добавить ботов в пустые слоты» — как на Уровне Богов, но только
        для команды Фантомных Миров. Доступ — только капитану (создателю)."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        with LOCK:
            lobby = PHANTOM_LOBBIES.get(code)
            if not lobby or token != lobby.get('captainToken'):
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            now = time.time()
            filled = 0
            for i in range(PHANTOM_TEAM_SLOTS):
                s = lobby['slots'][i]
                if s['kind'] == 'empty':
                    lobby['slots'][i] = {'kind': 'bot', 'token': None,
                                         'name': BOT_NAMES[i % len(BOT_NAMES)], 'seen': now}
                if lobby['slots'][i]['kind'] != 'empty':
                    filled += 1
            LOCK.notify_all()
            return self._json({'ok': True, 'ready': filled == PHANTOM_TEAM_SLOTS,
                               'filled': filled})

    def _handle_phantom_list(self, data):
        """Список команд Фантомных Миров (token — heartbeat своего слота)."""
        token = str((data or {}).get('token') or '')
        with LOCK:
            now = time.time()
            # Heartbeat: токен может относиться к слоту команды
            if token:
                for l in PHANTOM_LOBBIES.values():
                    if self._phantom_find_slot(l, token, now) is not None:
                        self._phantom_view(l, token, now)
                        break
            # Пустые команды (без живых людей) удаляем
            dead = [c for c, l in PHANTOM_LOBBIES.items()
                    if not any(s['kind'] == 'human' and is_online(s['seen'], now)
                               for s in l['slots'])]
            for c in dead:
                remove_phantom_locked(c)
            views = [self._phantom_view(l, None, now) for l in PHANTOM_LOBBIES.values()]
            return self._json({'ok': True, 'teams': views, 'serverIp': LAN_IP, 'port': PORT})

    # ---------------- Связь «команда Фантомных Миров ↔ лобби Богов» ----------------
    # Зеркало связи команды Смертных: капитан команды Фантомных выбирает лобби
    # Богов и отправляет заявку; хозяин лобби принимает или отклоняет. Команда
    # привязывается К ОДНОМУ лобби. Ссылки хранятся на обеих сторонах
    # (lobby.phantomLink ↔ team.godLink) и чистятся при удалении (purge_dead_links).
    # Отдельное поле заявок phantomLinkRequests — чтобы не смешивать с
    # linkRequests команды Смертных.

    def _handle_phantom_link(self, data):
        """Заявка капитана команды Фантомных на подключение к лобби Богов."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        target = str(data.get('target', '')).upper().strip()
        with LOCK:
            team = PHANTOM_LOBBIES.get(code)
            if not team or token != team.get('captainToken'):
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            if team.get('godLink'):
                return self._json({'ok': False, 'error': 'Команда уже подключена к лобби'}, 409)
            if team.get('pendingTo'):
                return self._json({'ok': False, 'error': 'Заявка уже отправлена'}, 409)
            lobby = LOBBIES.get(target)
            if not lobby:
                return self._json({'ok': False, 'error': 'Лобби не найдено'}, 404)
            if lobby.get('phantomLink'):
                return self._json({'ok': False, 'error': 'Лобби уже подключено к команде'}, 409)
            reqs = lobby.setdefault('phantomLinkRequests', [])
            if any(r['code'] == code for r in reqs):
                return self._json({'ok': False, 'error': 'Заявка уже отправлена'}, 409)
            reqs.append({'code': code, 'captain': team['captainName'],
                         'camp': team.get('camp', 'w'), 'ts': time.time()})
            team['pendingTo'] = target
            LOCK.notify_all()
            return self._json({'ok': True})

    def _handle_phantom_link_cancel(self, data):
        """Капитан отзывает свою заявку (пока хозяин лобби не ответил)."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        with LOCK:
            team = PHANTOM_LOBBIES.get(code)
            if not team or token != team.get('captainToken'):
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            target = team.get('pendingTo')
            if target:
                lobby = LOBBIES.get(target)
                if lobby:
                    lobby['phantomLinkRequests'] = [r for r in lobby.get('phantomLinkRequests', [])
                                                    if r['code'] != code]
                team['pendingTo'] = None
            LOCK.notify_all()
            return self._json({'ok': True})

    def _handle_phantom_link_respond(self, data):
        """Хозяин лобби Богов принимает или отклоняет заявку команды Фантомных."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        req_code = str(data.get('request', '')).upper()
        accept = bool(data.get('accept'))
        with LOCK:
            lobby = LOBBIES.get(code)
            if not lobby or token != lobby.get('hostToken'):
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            reqs = lobby.get('phantomLinkRequests', [])
            req = next((r for r in reqs if r['code'] == req_code), None)
            if not req:
                return self._json({'ok': False, 'error': 'Заявка не найдена'}, 404)
            reqs.remove(req)
            team = PHANTOM_LOBBIES.get(req_code)
            if not accept:
                if team:
                    team['pendingTo'] = None
                LOCK.notify_all()
                return self._json({'ok': True, 'accepted': False})
            if not team:
                return self._json({'ok': False, 'error': 'Команда уже вышла'}, 409)
            if team.get('godLink') or lobby.get('phantomLink'):
                return self._json({'ok': False, 'error': 'Уже есть подключение'}, 409)
            now = time.time()
            lobby['phantomLink'] = {'code': req_code, 'camp': team.get('camp', 'w'),
                                    'captain': team['captainName'], 'since': now}
            team['godLink'] = {'code': code, 'host': lobby['hostName'], 'since': now}
            team['pendingTo'] = None
            lobby['phantomLinkRequests'] = []
            LOCK.notify_all()
            return self._json({'ok': True, 'accepted': True})

    def _handle_phantom_link_unlink(self, data):
        """Отключить команду от лобби: может хозяин лобби или капитан команды."""
        code = str(data.get('code', '')).upper()
        token = str(data.get('token') or '')
        with LOCK:
            lobby = LOBBIES.get(code)
            if lobby and token == lobby.get('hostToken') and lobby.get('phantomLink'):
                t = PHANTOM_LOBBIES.get(lobby['phantomLink']['code'])
                lobby['phantomLink'] = None
                if t and t.get('godLink') and t['godLink']['code'] == code:
                    t['godLink'] = None
                LOCK.notify_all()
                return self._json({'ok': True})
            team = PHANTOM_LOBBIES.get(code)
            if team and token == team.get('captainToken') and team.get('godLink'):
                l = LOBBIES.get(team['godLink']['code'])
                team['godLink'] = None
                if l and l.get('phantomLink') and l['phantomLink']['code'] == code:
                    l['phantomLink'] = None
                LOCK.notify_all()
                return self._json({'ok': True})
            return self._json({'ok': False, 'error': 'Нет подключения или доступа'}, 403)

    # ---------------- Вызов в бой ----------------
    def _handle_challenge(self, data):
        code = str(data.get('code', '')).upper()          # лобби вызывающего
        token = str(data.get('token', ''))
        target = str(data.get('target', '')).upper()      # код лобби-оппонента
        with LOCK:
            lobby = LOBBIES.get(code)
            if not lobby or token != lobby['hostToken']:
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            opp = LOBBIES.get(target)
            if not opp:
                return self._json({'ok': False, 'error': 'Лобби-оппонент не найдено'}, 404)
            if opp is lobby:
                return self._json({'ok': False, 'error': 'Нельзя играть с самим собой'}, 400)
            # Лобби-оппонент должен быть готов (все слоты заняты: люди или боты)
            if any(s['kind'] == 'empty' for s in opp['slots']):
                return self._json({'ok': False, 'error': 'Лобби-оппонент ещё не собрано'}, 409)
            now = time.time()
            lobby['hostSeen'] = now
            opp['hostSeen'] = now
            duel_id = make_id('d')
            # Дуэль лагерёв: к каждому лобби привязаны его команды (Смертные
            # и Фантомные Миры). Симулятор строит доски трёх уровней и знает,
            # какие слоты команд участвуют в бою.
            duel = {
                'id': duel_id,
                'hostCode': code,
                'hostToken': lobby['hostToken'],
                'guestCode': target,
                'hostMortal': (lobby.get('mortalLink') or {}).get('code'),
                'hostPhantom': (lobby.get('phantomLink') or {}).get('code'),
                'guestMortal': (opp.get('mortalLink') or {}).get('code'),
                'guestPhantom': (opp.get('phantomLink') or {}).get('code'),
                'state': None,
                'version': 0,
                'intents': [],
                'hostSeen': time.time(),
                'guestSeen': 0.0,
            }
            DUELS[duel_id] = duel
            lobby['duel'] = duel_id
            opp['duel'] = duel_id
            LOCK.notify_all()
            return self._json({'ok': True, 'duel': duel_id})

    # ---------------- Дуэль: опрос / снимок / намерения ----------------
    def _duel_slots_view(self, duel, now):
        def lobby_slots(code):
            l = LOBBIES.get(code)
            if not l:
                return []
            return [{'name': s['name'], 'kind': s['kind'],
                     'online': (s['kind'] == 'human' and is_online(s['seen'], now)) or
                               (s['kind'] == 'bot')}
                    for s in l['slots']]
        def mortal_slots(code):
            # Ростер гостя-команды — 24 короля-наместника (слоты i*6)
            t = MORTAL_LOBBIES.get(code)
            if not t:
                return []
            out = []
            for i in range(24):
                s = t['slots'][i * 6]
                out.append({'name': s['name'], 'kind': s['kind'],
                            'online': (s['kind'] == 'human' and is_online(s['seen'], now))})
            return out
        def phantom_slots(code):
            # Ростер команды Фантомных Миров — все 96 слотов (figura каждой
            # игры): симулятору нужны kind/online для ведения ботов
            t = PHANTOM_LOBBIES.get(code)
            if not t:
                return []
            return [{'name': s['name'], 'kind': s['kind'],
                     'online': (s['kind'] == 'human' and is_online(s['seen'], now)) or
                               (s['kind'] == 'bot')}
                    for s in t['slots']]
        guest = mortal_slots(duel['guestCode']) if duel.get('guestIsMortal') \
            else lobby_slots(duel['guestCode'])
        view = {'host': lobby_slots(duel['hostCode']), 'guest': guest}
        # Дуэль лагерёв: ростеры привязанных команд (если есть). Симулятор
        # использует их, чтобы решить, какие фигуры водят люди, а какие — боты.
        view['hostMortal'] = mortal_slots(duel['hostMortal']) if duel.get('hostMortal') else []
        view['guestMortal'] = mortal_slots(duel['guestMortal']) if duel.get('guestMortal') else []
        view['hostPhantom'] = phantom_slots(duel['hostPhantom']) if duel.get('hostPhantom') else []
        view['guestPhantom'] = phantom_slots(duel['guestPhantom']) if duel.get('guestPhantom') else []
        view['links'] = {
            'hostMortal': duel.get('hostMortal'),
            'hostPhantom': duel.get('hostPhantom'),
            'guestMortal': duel.get('guestMortal'),
            'guestPhantom': duel.get('guestPhantom'),
        }
        return view

    def _handle_duel_poll(self, q):
        duel_id = (q.get('duel') or [''])[0]
        role = (q.get('role') or [''])[0]
        token = (q.get('token') or [''])[0]
        lobby_code = (q.get('code') or [''])[0].upper()
        slot = (q.get('slot') or ['-1'])[0]
        try:
            slot = int(slot)
        except ValueError:
            slot = -1
        try:
            v = int((q.get('v') or ['-1'])[0])
        except ValueError:
            v = -1

        deadline = time.time() + (0 if SHORT_POLL else POLL_TIMEOUT)
        with LOCK:
            duel = DUELS.get(duel_id)
            if not duel:
                return self._json({'ok': False, 'error': 'Дуэль не найдена'}, 404)
            now = time.time()

            # Роль 'host' — только симулятор (хозяин вызывающего лобби):
            # он водит ботов и рассылает снимки ОБЩИХ уровней.
            if role == 'host':
                if token != duel['hostToken'] or lobby_code != duel['hostCode']:
                    return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
                duel['hostSeen'] = now
                # Хозяин дуэли — слот 0 своего лобби: обновляем присутствие,
                # иначе его слот сбросится в «ожидание» во время дуэли
                hl = LOBBIES.get(duel['hostCode'])
                if hl:
                    self._touch_lobby_slot(hl, 0, duel['hostToken'], now)
                while True:
                    now = time.time()
                    if duel['intents'] or now >= deadline:
                        break
                    LOCK.wait(min(max(deadline - now, 0.05), 1.0))
                intents = duel['intents']
                duel['intents'] = []
                return self._json({
                    'ok': True,
                    'intents': intents,
                    'slots': self._duel_slots_view(duel, now),
                    'guestOnline': is_online(duel['guestSeen'], now),
                    'guestIsMortal': bool(duel.get('guestIsMortal')),
                    'version': duel['version'],
                    'shortPoll': SHORT_POLL,
                })

            # Роль 'player' — ЛЮБОЙ живой игрок дуэли (из любого лобби):
            # получает снимки ОБЩИХ уровней. Ходы он шлёт через /api/duel/intent;
            # намерения забирает и применяет ТОЛЬКО симулятор (role=host).
            if role == 'player':
                side = None
                lobby = None
                # Гость — команда Смертных: ищем слот игрока в команде и
                # продлеваем присутствие (иначе слот сбросится во время дуэли)
                if duel.get('guestIsMortal'):
                    mt = MORTAL_LOBBIES.get(duel['guestCode'])
                    if mt and 0 <= slot < MORTAL_TEAM_SLOTS:
                        ms = mt['slots'][slot]
                        if (ms['kind'] == 'human' and ms.get('token') == token) or \
                                ms.get('staleToken') == token:
                            side = 'guest'
                            if ms['kind'] == 'human':
                                ms['seen'] = now
                            else:
                                ms['kind'] = 'human'
                                ms['token'] = token
                                ms['name'] = ms.pop('staleName', None) or ms['name']
                                ms['seen'] = now
                                ms.pop('staleToken', None)
                # Дуэль лагерёв: участник привязанной команды (Смертные или
                # Фантомные Миры) одной из сторон — код запроса совпадает
                # с кодом команды в дуэли
                if not side:
                    for tkey, tside in (('hostMortal', 'host'), ('guestMortal', 'guest'),
                                        ('hostPhantom', 'host'), ('guestPhantom', 'guest')):
                        tcode = duel.get(tkey)
                        if tcode and tcode == lobby_code:
                            store = MORTAL_LOBBIES if tkey.endswith('Mortal') else PHANTOM_LOBBIES
                            if self._team_slot_auth(store.get(tcode), slot, token, now):
                                side = tside
                            break
                if not side:
                    for lcode in (duel['hostCode'], duel['guestCode']):
                        l = LOBBIES.get(lcode)
                        if l and 0 <= slot < MAX_SLOTS:
                            s = l['slots'][slot]
                            # Сопоставляем и активный токен, и staleToken: слот мог
                            # быть сброшен в «ожидание» при отключении игрока
                            if (s['token'] and s['token'] == token) or s.get('staleToken') == token:
                                side = 'host' if lcode == duel['hostCode'] else 'guest'
                                lobby = l
                                break
                if not side:
                    return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
                # Heartbeat слота лобби: возвращаем слот вернувшемуся игроку
                # и продлеваем присутствие, иначе слот сбросится во время дуэли
                if lobby is not None:
                    self._touch_lobby_slot(lobby, slot, token, now)
                if side == 'host':
                    duel['hostSeen'] = now
                else:
                    duel['guestSeen'] = now
                while True:
                    now = time.time()
                    if duel['version'] > v or now >= deadline:
                        break
                    LOCK.wait(min(max(deadline - now, 0.05), 1.0))
                return self._json({
                    'ok': True,
                    'version': duel['version'],
                    'state': duel['state'] if duel['version'] > v else None,
                    'side': side,
                    'slots': self._duel_slots_view(duel, now),
                    'hostOnline': is_online(duel['hostSeen'], now),
                    'peerOnline': is_online(duel['guestSeen'], now) if side == 'host'
                                  else is_online(duel['hostSeen'], now),
                    'shortPoll': SHORT_POLL,
                })

            return self._json({'ok': False, 'error': 'Неизвестная роль'}, 400)

    def _handle_duel_push(self, data):
        duel_id = str(data.get('duel', ''))
        code = str(data.get('code', '')).upper()
        token = str(data.get('token', ''))
        with LOCK:
            duel = DUELS.get(duel_id)
            if not duel or token != duel['hostToken'] or code != duel['hostCode']:
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            duel['state'] = data.get('state')
            duel['version'] += 1
            duel['hostSeen'] = time.time()
            LOCK.notify_all()
            return self._json({'ok': True, 'version': duel['version']})

    def _handle_duel_intent(self, data):
        duel_id = str(data.get('duel', ''))
        token = str(data.get('token', ''))
        code = str(data.get('code', '')).upper()
        slot = data.get('slot')
        intent = data.get('intent')
        with LOCK:
            duel = DUELS.get(duel_id)
            if not duel:
                return self._json({'ok': False, 'error': 'Дуэль не найдена'}, 404)
            # Определяем сторону по токену слота в лобби игрока
            side = None
            mortal = False
            # Гость — команда Смертных: ходить могут только короли-наместники
            # (слоты кластера i % 6 == 0). Свита остаётся на доске Смертных.
            if duel.get('guestIsMortal'):
                mt = MORTAL_LOBBIES.get(duel['guestCode'])
                if mt and isinstance(slot, int) and 0 <= slot < MORTAL_TEAM_SLOTS and slot % 6 == 0:
                    ms = mt['slots'][slot]
                    if ms['kind'] == 'human' and ms.get('token') == token:
                        side = 'guest'
                        mortal = True
            if not side:
                for lcode in (duel['hostCode'], duel['guestCode']):
                    l = LOBBIES.get(lcode)
                    if l and isinstance(slot, int) and 0 <= slot < MAX_SLOTS:
                        s = l['slots'][slot]
                        if s['token'] and s['token'] == token:
                            side = 'host' if lcode == duel['hostCode'] else 'guest'
                            break
            # Дуэль лагерёв: намерение от участника привязанной команды
            # (Смертные/Фантомные Миры). Слот НЕ нормализуем — симулятор
            # сам разберёт его по уровню намерения (intent.level).
            if not side:
                for tkey, tside in (('hostMortal', 'host'), ('guestMortal', 'guest'),
                                    ('hostPhantom', 'host'), ('guestPhantom', 'guest')):
                    tcode = duel.get(tkey)
                    if tcode and tcode == code:
                        store = MORTAL_LOBBIES if tkey.endswith('Mortal') else PHANTOM_LOBBIES
                        if self._team_slot_auth(store.get(tcode), slot, token, time.time()):
                            side = tside
                        break
            if not side:
                return self._json({'ok': False, 'error': 'Нет доступа'}, 403)
            # Смертный король с слота кластера (i*6) управляет фигурой гостя
            # G(i) — нормализуем слот до индекса фигуры на досках дуэли
            if mortal:
                slot = slot // 6
            if intent is not None and len(duel['intents']) < 120:
                duel['intents'].append({'side': side, 'slot': slot, 'intent': intent})
            if side == 'host':
                duel['hostSeen'] = time.time()
            else:
                duel['guestSeen'] = time.time()
            LOCK.notify_all()
            return self._json({'ok': True})


def cleanup_loop():
    while True:
        time.sleep(60)
        with LOCK:
            now = time.time()
            dead = [c for c, l in LOBBIES.items() if (now - max(l['hostSeen'], l['created'])) > ROOM_TTL]
            for c in dead:
                LOBBIES.pop(c, None)
            dead_d = [d for d, x in DUELS.items()
                      if (now - max(x['hostSeen'], x['guestSeen'])) > ROOM_TTL]
            for d in dead_d:
                DUELS.pop(d, None)
            # Лобби без живых игроков не ждут таймера — удаляются сразу
            purge_empty_lobbies()
            # Команды Смертных без живых людей — удаляем так же сразу
            dead_m = [c for c, l in MORTAL_LOBBIES.items()
                      if not any(s['kind'] == 'human' and is_online(s['seen'], now)
                                 for s in l['slots'])]
            for c in dead_m:
                remove_mortal_locked(c)
            # Команды Фантомных Миров без живых людей — удаляем так же
            dead_p = [c for c, l in PHANTOM_LOBBIES.items()
                      if not any(s['kind'] == 'human' and is_online(s['seen'], now)
                                 for s in l['slots'])]
            for c in dead_p:
                remove_phantom_locked(c)
            # Ссылки «команда ↔ лобби» на удалённые стороны чистим
            purge_dead_links()


def main():
    threading.Thread(target=cleanup_loop, daemon=True).start()
    server = ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    server.daemon_threads = True
    print('=' * 60)
    print(' КОСМИЧЕСКИЕ ШАХМАТЫ — сетевой сервер запущен')
    print(' Лобби на %d игроков, дуэли лобби, общие нижние уровни' % MAX_SLOTS)
    print(' Локально:         http://127.0.0.1:%d/' % PORT)
    if LAN_IP:
        print(' Для Android/ПК в этой же сети: http://%s:%d/' % (LAN_IP, PORT))
        print(' (телефон и компьютер должны быть в ОДНОЙ Wi-Fi сети)')
    print(' Через Интернет:   пробросьте порт %d на роутере или' % PORT)
    print('                   поднимите туннель (cloudflared / ngrok)')
    print('=' * 60)
    # pythonw (окноless, автозапуск): sys.stdout отсутствует — flush бросил бы исключение
    if sys.stdout is not None:
        sys.stdout.flush()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()