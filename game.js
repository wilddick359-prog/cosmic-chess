// ============================================================
// КОСМИЧЕСКИЕ ШАХМАТЫ — игровая логика и UI
// Одиночный режим: 6 нейтральных Игр Уровня Богов (Игра 1..Игра 6),
// по 4 фигуры с каждой стороны. ИИ выключен.
// Сетевой режим: лобби на 24 слота (по 4 фигуры в каждой из 6 игр),
// duel двух лобби на тех же 6 досках: чёрный лагерь одной стороны
// против белого лагеря другой. Каждую фигуру ведёт живой человек;
// хозяин вызывающего лобби — симулятор (хранит доски, применяет
// намерения, рассылает снимки).
// ============================================================

// ------------------------------------------------------------
// Звёздное небо
// ------------------------------------------------------------
function createStars() {
  const c = document.getElementById('stars');
  c.innerHTML = '';
  // На телефоне звёзд меньше: каждая — отдельный узел с бесконечной
  // CSS-анимацией opacity, и 120 таких анимаций держат GPU загруженным
  // всю игру (на iPhone это заметный вклад в лаги).
  const narrow = (window.innerWidth || screen.width || 1024) < 900;
  const count = narrow ? 40 : 120;
  for (let i = 0; i < count; i++) {
    const s = document.createElement('div');
    s.className = 'star';
    const size = Math.random() * 2.5 + 0.5;
    s.style.width = size + 'px';
    s.style.height = size + 'px';
    s.style.left = Math.random() * 100 + '%';
    s.style.top = Math.random() * 100 + '%';
    s.style.setProperty('--dur', (Math.random() * 4 + 2) + 's');
    s.style.setProperty('--delay', (Math.random() * 5) + 's');
    c.appendChild(s);
  }
}

// ------------------------------------------------------------
// Шахматная разметка ВЫНОСИТСЯ ЗА ПРЕДЕЛЫ доски: цифры рангов (N..1)
// слева от доски, буквы файлов (a..) под доской. Нижний ряд — ранг 1.
// ------------------------------------------------------------
function buildBoardFrame(container, size, sizeClass, fillCells) {
  container.innerHTML = '';
  const frame = document.createElement('div');
  frame.className = 'board-frame';

  const ranks = document.createElement('div');
  ranks.className = 'coord-ranks';
  for (let r = 0; r < size; r++) {
    const s = document.createElement('span');
    s.textContent = String(size - r);
    ranks.appendChild(s);
  }

  const board = document.createElement('div');
  board.className = 'chess-board ' + sizeClass;

  const files = document.createElement('div');
  files.className = 'coord-files';
  for (let c = 0; c < size; c++) {
    const s = document.createElement('span');
    s.textContent = String.fromCharCode(97 + c);
    files.appendChild(s);
  }

  frame.appendChild(ranks);
  frame.appendChild(board);
  frame.appendChild(files);
  container.appendChild(frame);

  fillCells(board, size);
  return board;
}

// ------------------------------------------------------------
// СЕТЬ: ростер лобби на 24 слота — по 4 фигуры в каждой из 6 Игр.
// Слот 0 — хозяин. Каждую фигуру ведёт живой человек.
// ------------------------------------------------------------
const NET_ROSTER = Array.from({ length: 24 }, (_, i) => {
  const game = Math.floor(i / 4) + 1;
  const type = ['Q', 'R', 'N', 'B'][i % 4];
  const typeName = { Q: 'Ферзь', R: 'Ладья', N: 'Конь', B: 'Офицер' }[type];
  return { slot: i, game, type, label: 'Игра ' + game + ' · ' + typeName };
});

// ------------------------------------------------------------
// КОМАНДА Смертных: 144 слота = ОДИН лагерь: 24 наместника-короля
// (кластера) × 6 фигур (K/Q/R/N/B/P). Слот i — фигура (i%6)
// кластера (i//6); слот 0 — капитан (король-наместник). Лагерь
// задаётся при создании команды: белые — наместники V1..V24,
// чёрные — V25..V48 (показ людям с 1; внутри доски 0-based 'V0'..'V47').
// Чёрных — за чёрные слоты, белых — за белые. Это ОТДЕЛЬНАЯ команда:
// 24-слотовые лобби Уровня Богов и дуэли не затрагиваются.
// ------------------------------------------------------------
const MORTAL_TEAM_PIECES = ['K', 'Q', 'R', 'N', 'B', 'P'];
// Номер наместника для ПОКАЗА людям: 1..48 (внутри — 0-based 'V0'..'V47').
// Белые — V1..V24, чёрные — V25..V48. Внутренние id не меняются.
function vicLabel(owner) {
  const m = /^V(\d+)$/.exec(String(owner || ''));
  return m ? 'V' + (Number(m[1]) + 1) : String(owner || '?');
}
function mortalTeamRoster(camp) {
  const base = camp === 'b' ? 24 : 0;
  return Array.from({ length: 144 }, (_, i) => {
    const cluster = base + Math.floor(i / 6);
    const type = MORTAL_TEAM_PIECES[i % 6];
    return { slot: i, cluster, type, camp: camp === 'b' ? 'b' : 'w',
             label: (cluster < 24 ? 'Белые' : 'Чёрные') + ' · V' + (cluster + 1) + ' ' + PIECES[type].name };
  });
}

// ------------------------------------------------------------
// КОМАНДА Фантомных Миров: 96 слотов = ОДИН лагерь: 6 Фантомных игр
// × 16 фигур (стандартная шахматная партия). Слот i — фигура (i % 16)
// игры (i // 16 + 1): задний ряд R N B Q K B N R + 8 пешек. Слот 0 —
// капитан (создатель). Это ОТДЕЛЬНАЯ команда: лобби Богов (24),
// команда Смертных (144) и дуэли не затрагиваются.
// ------------------------------------------------------------
const PHANTOM_TEAM_PIECES = ['R', 'N', 'B', 'Q', 'K', 'B', 'N', 'R',
                             'P', 'P', 'P', 'P', 'P', 'P', 'P', 'P'];
function phantomTeamRoster(camp) {
  const campName = camp === 'b' ? 'Чёрные' : 'Белые';
  return Array.from({ length: 96 }, (_, i) => {
    const game = Math.floor(i / 16) + 1;
    const type = PHANTOM_TEAM_PIECES[i % 16];
    return { slot: i, game, type, camp: camp === 'b' ? 'b' : 'w',
             label: campName + ' · Игра ' + game + ' · ' + PIECES[type].name };
  });
}

class NetClient {
  constructor(game) {
    this.game = game;
    this.nick = '';
    try { this.nick = localStorage.getItem('cosmic_nick') || ''; } catch (e) {}
    this.lobbyCode = null;
    this.lobbyToken = null;
    this.lobbySlot = -1;
    this.selectedCode = null;
    this.lobbyListTimer = null;
    this._roomTimer = null;
    // Команда Смертных (144 слота) — изолирована от лобби Богов
    this.mortalTeam = null;      // { code, token, slot, name, camp }
    this.mortalTeamCamp = 'w';   // лагерь новой команды: 'w' | 'b'
    this.mortalListTimer = null;
    this.mortalTeamsCache = [];
    // Команда Фантомных Миров (96 слотов) — изолирована от всего остального
    this.phantomTeam = null;      // { code, token, slot, name, camp }
    this.phantomTeamCamp = 'w';   // лагерь новой команды: 'w' | 'b'
    this.phantomListTimer = null;
    this.phantomTeamsCache = [];
    // Связь «команда Смертных ↔ лобби Богов» (Вариант 2 — только король)
    this._mortalLinkPickerOpen = false;  // раскрыт ли выбор лобби у капитана
    this._godLobbiesCache = null;        // кэш списка лобби для выбора
    // Связь «команда Фантомных Миров ↔ лобби Богов» (зеркало связи Смертных)
    this._phantomLinkPickerOpen = false;
    this._phantomLinkSig = null;         // сигнатура для перерисовки связи в лобби
    this.duelId = null;
    this.role = null;          // 'sim' (хозяин-симулятор) | 'player'
    this.mySide = null;        // 'host' | 'guest' — сторона дуэли (от сервера)
    this.version = -1;
    this.duelActive = false;
    this.mortalDuel = false;   // текущий игрок — смертный гость в дуэли
    this.phantomDuel = false;  // текущий игрок — член команды Фантомных в дуэли
    this.campDuel = false;     // дуэль лагерёв: 3 уровня (Боги+Карма+Смертные)
    this.duelGuestIsMortal = false;  // гость дуэли — команда Смертных (короли)
    this.hostOnline = false;
    this.slotsView = null;     // { host: [...], guest: [...] }
    this.shortPoll = false;
    this._pollAbort = null;
    this._pushTimer = null;
    this._stopped = true;
    this._lastPollSig = null; // сигнатура «что-то изменилось» для гостя
  }

  // Компактная сигнатура ростеров: видны ли изменения в slotsView.
  // Нужна, чтобы гость перерисовывал доску только при реальных изменениях,
  // а не каждый опрос (полная перерисовка ~6700 клеток на телефоне — лаги).
  _slotsSig(slots) {
    if (!slots) return '';
    const part = (arr) => (arr || [])
      .map(s => s ? (s.kind || '?')[0] + (s.online ? '1' : '0') + (s.name || '') : '_')
      .join(',');
    return ['host', 'guest', 'hostMortal', 'guestMortal', 'hostPhantom', 'guestPhantom']
      .map(k => part(slots[k])).join(';') + ';' + JSON.stringify(slots.links || {});
  }

  saveNick(name) {
    this.nick = (name || '').trim().slice(0, 20);
    try { localStorage.setItem('cosmic_nick', this.nick); } catch (e) {}
  }

  async api(path, body, signal) {
    const opts = body
      ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal }
      : { method: 'GET', signal };
    let lastErr = null;
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        const res = await fetch(path, opts);
        let data = null;
        try { data = await res.json(); } catch (e) {}
        if (!res.ok || !data || data.ok === false) {
          throw new Error((data && data.error) || ('Ошибка сети: ' + res.status));
        }
        return data;
      } catch (e) {
        if (signal && signal.aborted) throw e;
        lastErr = e;
        if (!(e instanceof TypeError)) throw e;
        if (attempt < 2) await new Promise(r => setTimeout(r, 700 * (attempt + 1)));
      }
    }
    throw lastErr;
  }

  // ---------------- Экраны лобби ----------------
  openLobby() {
    document.getElementById('main-menu').classList.add('hidden');
    document.getElementById('game-container').classList.add('hidden');
    document.getElementById('rules-screen').classList.add('hidden');
    document.getElementById('net-lobby').classList.remove('hidden');
    this.showChoose();
    this.startLobbyList();
  }

  showChoose() {
    document.getElementById('net-choose').classList.remove('hidden');
    document.getElementById('net-room-view').classList.add('hidden');
    document.getElementById('net-opponent-view').classList.add('hidden');
    document.getElementById('net-error').textContent = '';
    this.updateJoinBtn();
    this.renderMortalTeamPanel();
    this.renderPhantomTeamPanel();
  }

  closeLobby() {
    document.getElementById('net-lobby').classList.add('hidden');
    document.getElementById('main-menu').classList.remove('hidden');
  }

  startLobbyList() {
    this.stopLobbyList();
    this.lobbyListTimer = setInterval(() => this.refreshLobbyList(), 3000);
    this.refreshLobbyList();
    this.startMortalList();
    this.startPhantomList();
  }

  stopLobbyList() {
    if (this.lobbyListTimer) { clearInterval(this.lobbyListTimer); this.lobbyListTimer = null; }
    this.stopMortalList();
    this.stopPhantomList();
  }

  // ---------------- Команда Смертных (144 слота) ----------------
  // Отдельная команда: лобби Уровня Богов и дуэли не затрагиваются.
  startMortalList() {
    this.stopMortalList();
    this.mortalListTimer = setInterval(() => this.refreshMortalList(), 3000);
    this.refreshMortalList();
  }

  stopMortalList() {
    if (this.mortalListTimer) { clearInterval(this.mortalListTimer); this.mortalListTimer = null; }
  }

  async refreshMortalList() {
    try {
      const tok = this.mortalTeam ? this.mortalTeam.token : '';
      const d = await this.api('/api/mortal/list?token=' + encodeURIComponent(tok));
      this.mortalTeamsCache = d.teams || [];
      // Перерисовываем панель только когда данные КОГДА-ЛИБО изменились
      // (подпись по составу команд), иначе DOM каждые 3 с «уводил бы» фокус
      // из поля ника и ломал клики (stale DOM). Подпись учитывает лагерь,
      // капитана, число людей и занятые слоты — но не их никнеймы.
      let sig;
      if (this.mortalTeam) {
        // В комнате следим за своей командой: код, слот, состав людей И ботов,
        // состояние связи с лобби Богов (заявка/подключение) и боевой вызов
        const mine = this.mortalTeamsCache.find(t => t.code === this.mortalTeam.code);
        sig = 'room:' + this.mortalTeam.code + ':' + this.mortalTeam.slot + ':' +
          (mine ? (mine.slots || []).map((s, i) => s.kind === 'human' ? 'h' + i : (s.kind === 'bot' ? 'b' + i : '')).join(',') : 'gone') +
          ':' + (mine && mine.godLink ? mine.godLink.code : '') +
          ':' + (mine && mine.pendingTo ? mine.pendingTo : '') +
          ':' + (mine && mine.godInvite ? mine.godInvite.code : '') +
          ':' + (mine && mine.duel ? mine.duel : '');
        // Дуэль началась (капитан принял вызов) — все члены команды, кроме
        // того, кто уже в дуэли, заходят в неё автоматически
        if (mine && mine.duel && !this.duelActive) {
          this.enterMortalDuel(mine.duel);
          return;
        }
      } else {
        sig = 'list:' + this.mortalTeamsCache.map(t => t.code + ':' + t.camp + ':' + t.captain + ':' + t.humans + ':' + (t.bots || 0)).join('|') +
          ':camp:' + this.mortalTeamCamp;
      }
      if (sig === this._mortalPanelSig) return;
      this._mortalPanelSig = sig;
      this.renderMortalTeamPanel();
    } catch (e) { /* сеть мигнула — следующий тик повторит */ }
  }

  renderMortalTeamPanel() {
    const el = document.getElementById('mortal-team-view');
    if (!el) return;
    if (this.mortalTeam) { this.renderMortalTeamRoom(); return; }
    const teams = this.mortalTeamsCache;
    el.innerHTML = '';
    const title = document.createElement('div');
    title.className = 'mortal-team-title';
    title.textContent = 'КОМАНДА СМЕРТНЫХ · 144 слота (24 наместника × 6 фигур)';
    el.appendChild(title);
    // Выбор лагеря: чёрных — за чёрные слоты, белых — за белые
    const campRow = document.createElement('div');
    campRow.className = 'mortal-team-camp';
    const campWhite = document.createElement('button');
    campWhite.className = 'mortal-ctl' + (this.mortalTeamCamp === 'w' ? ' active' : '');
    campWhite.textContent = '♔ Белые (V1–V24)';
    campWhite.addEventListener('click', () => { this.mortalTeamCamp = 'w'; this.renderMortalTeamPanel(); });
    const campBlack = document.createElement('button');
    campBlack.className = 'mortal-ctl' + (this.mortalTeamCamp === 'b' ? ' active' : '');
    campBlack.textContent = '♚ Чёрные (V25–V48)';
    campBlack.addEventListener('click', () => { this.mortalTeamCamp = 'b'; this.renderMortalTeamPanel(); });
    campRow.appendChild(campWhite);
    campRow.appendChild(campBlack);
    el.appendChild(campRow);
    const createBtn = document.createElement('button');
    createBtn.className = 'menu-btn';
    createBtn.id = 'mortal-team-create';
    createBtn.textContent = 'Создать команду ' + (this.mortalTeamCamp === 'b' ? 'ЧЁРНЫХ' : 'БЕЛЫХ');
    createBtn.addEventListener('click', () => this.mortalCreateTeam());
    el.appendChild(createBtn);
    const list = document.createElement('div');
    list.id = 'mortal-team-list';
    if (!teams.length) {
      list.innerHTML = '<div class="net-empty">Открытых команд нет — создайте свою.</div>';
    } else {
      for (const t of teams) {
        const item = document.createElement('div');
        item.className = 'net-lobby-item';
        const campName = t.camp === 'b' ? '♚ Чёрные' : '♔ Белые';
        item.innerHTML =
          '<span class="lobby-code">' + t.code + '</span>' +
          '<span class="lobby-host">' + campName + ' · ' + (t.captain || '?') + '</span>' +
          '<span class="lobby-meta">людей: ' + t.humans + '/144 · ботов: ' + (t.bots || 0) + '</span>' +
          '<button class="mortal-ctl" type="button">Войти</button>';
        item.querySelector('button').addEventListener('click', (ev) => {
          ev.stopPropagation();
          this.mortalJoinTeam(t.code);
        });
        list.appendChild(item);
      }
    }
    el.appendChild(list);
  }

  async mortalCreateTeam() {
    const nick = (document.getElementById('net-nick-input').value || '').trim();
    if (!nick) { this.setNetError('Введите никнейм'); return; }
    this.saveNick(nick);
    try {
      const d = await this.api('/api/mortal/create', { name: nick, camp: this.mortalTeamCamp });
      this.mortalTeam = { code: d.code, token: d.token, slot: d.slot, name: nick, camp: d.camp || this.mortalTeamCamp };
      this.setNetError('');
      this.refreshMortalList();
    } catch (e) { this.setNetError(e.message); }
  }

  async mortalJoinTeam(code) {
    const nick = (document.getElementById('net-nick-input').value || '').trim();
    if (!nick) { this.setNetError('Введите никнейм'); return; }
    this.saveNick(nick);
    try {
      const d = await this.api('/api/mortal/join', { code, name: nick });
      const team = (this.mortalTeamsCache || []).find(x => x.code === code);
      this.mortalTeam = { code: d.code, token: d.token, slot: d.slot, name: nick,
                          camp: d.camp || (team && team.camp) || 'w' };
      this.setNetError('');
      this.refreshMortalList();
    } catch (e) { this.setNetError(e.message); }
  }

  async mortalLeaveTeam() {
    const t = this.mortalTeam;
    if (t) {
      try {
        await this.api('/api/mortal/leave', { code: t.code, token: t.token, slot: t.slot });
      } catch (e) {}
    }
    this.mortalTeam = null;
    this.refreshMortalList();
  }

  // «Добавить ботов в пустые слоты» — как на Уровне Богов (только капитан).
  async mortalFillBots() {
    const t = this.mortalTeam;
    if (!t) return;
    try {
      await this.api('/api/mortal/bots', { code: t.code, token: t.token });
      this.refreshMortalList();   // подпись учтёт новых ботов — комната перерисуется
    } catch (e) { this.setNetError(e.message); }
  }

  // ---------------- Команда Фантомных Миров (96 слотов) ----------------
  // Отдельная команда: 6 Фантомных игр × 16 фигур одного лагеря.
  startPhantomList() {
    this.stopPhantomList();
    this.phantomListTimer = setInterval(() => this.refreshPhantomList(), 3000);
    this.refreshPhantomList();
  }

  stopPhantomList() {
    if (this.phantomListTimer) { clearInterval(this.phantomListTimer); this.phantomListTimer = null; }
  }

  async refreshPhantomList() {
    try {
      const tok = this.phantomTeam ? this.phantomTeam.token : '';
      const d = await this.api('/api/phantom/list?token=' + encodeURIComponent(tok));
      this.phantomTeamsCache = d.teams || [];
      // Перерисовываем панель только когда данные изменились (подпись по
      // составу), иначе DOM каждые 3 с «уводил бы» фокус из поля ника.
      let sig;
      if (this.phantomTeam) {
        const mine = this.phantomTeamsCache.find(t => t.code === this.phantomTeam.code);
        sig = 'room:' + this.phantomTeam.code + ':' + this.phantomTeam.slot + ':' +
          (mine ? (mine.slots || []).map((s, i) => s.kind === 'human' ? 'h' + i : (s.kind === 'bot' ? 'b' + i : '')).join(',') : 'gone') +
          ':' + (mine && mine.duel ? mine.duel : '');
        // Дуэль началась — все члены команды, кроме уже находящегося в дуэли,
        // заходят в неё автоматически (зеркало refreshMortalList)
        if (mine && mine.duel && !this.duelActive) {
          this.enterPhantomDuel(mine.duel);
          return;
        }
      } else {
        sig = 'list:' + this.phantomTeamsCache.map(t => t.code + ':' + t.camp + ':' + t.captain + ':' + t.humans + ':' + (t.bots || 0)).join('|') +
          ':camp:' + this.phantomTeamCamp;
      }
      if (sig === this._phantomPanelSig) return;
      this._phantomPanelSig = sig;
      this.renderPhantomTeamPanel();
    } catch (e) { /* сеть мигнула — следующий тик повторит */ }
  }

  renderPhantomTeamPanel() {
    const el = document.getElementById('phantom-team-view');
    if (!el) return;
    if (this.phantomTeam) { this.renderPhantomTeamRoom(); return; }
    const teams = this.phantomTeamsCache;
    el.innerHTML = '';
    const title = document.createElement('div');
    title.className = 'phantom-team-title';
    title.textContent = 'КОМАНДА ФАНТОМНЫХ МИРОВ · 96 слотов (6 игр × 16 фигур)';
    el.appendChild(title);
    // Выбор лагеря: чёрных — за чёрные слоты, белых — за белые
    const campRow = document.createElement('div');
    campRow.className = 'mortal-team-camp';
    const campWhite = document.createElement('button');
    campWhite.className = 'mortal-ctl' + (this.phantomTeamCamp === 'w' ? ' active' : '');
    campWhite.textContent = '♔ Белые';
    campWhite.addEventListener('click', () => { this.phantomTeamCamp = 'w'; this.renderPhantomTeamPanel(); });
    const campBlack = document.createElement('button');
    campBlack.className = 'mortal-ctl' + (this.phantomTeamCamp === 'b' ? ' active' : '');
    campBlack.textContent = '♚ Чёрные';
    campBlack.addEventListener('click', () => { this.phantomTeamCamp = 'b'; this.renderPhantomTeamPanel(); });
    campRow.appendChild(campWhite);
    campRow.appendChild(campBlack);
    el.appendChild(campRow);
    const createBtn = document.createElement('button');
    createBtn.className = 'menu-btn';
    createBtn.id = 'phantom-team-create';
    createBtn.textContent = 'Создать команду ' + (this.phantomTeamCamp === 'b' ? 'ЧЁРНЫХ' : 'БЕЛЫХ');
    createBtn.addEventListener('click', () => this.phantomCreateTeam());
    el.appendChild(createBtn);
    const list = document.createElement('div');
    list.id = 'phantom-team-list';
    if (!teams.length) {
      list.innerHTML = '<div class="net-empty">Открытых команд нет — создайте свою.</div>';
    } else {
      for (const t of teams) {
        const item = document.createElement('div');
        item.className = 'net-lobby-item';
        const campName = t.camp === 'b' ? '♚ Чёрные' : '♔ Белые';
        item.innerHTML =
          '<span class="lobby-code">' + t.code + '</span>' +
          '<span class="lobby-host">' + campName + ' · ' + (t.captain || '?') + '</span>' +
          '<span class="lobby-meta">людей: ' + t.humans + '/96 · ботов: ' + (t.bots || 0) + '</span>' +
          '<button class="mortal-ctl" type="button">Войти</button>';
        item.querySelector('button').addEventListener('click', (ev) => {
          ev.stopPropagation();
          this.phantomJoinTeam(t.code);
        });
        list.appendChild(item);
      }
    }
    el.appendChild(list);
  }

  async phantomCreateTeam() {
    const nick = (document.getElementById('net-nick-input').value || '').trim();
    if (!nick) { this.setNetError('Введите никнейм'); return; }
    this.saveNick(nick);
    try {
      const d = await this.api('/api/phantom/create', { name: nick, camp: this.phantomTeamCamp });
      this.phantomTeam = { code: d.code, token: d.token, slot: d.slot, name: nick, camp: d.camp || this.phantomTeamCamp };
      this._phantomPanelSig = null;
      this.setNetError('');
      this.refreshPhantomList();
    } catch (e) { this.setNetError(e.message); }
  }

  async phantomJoinTeam(code) {
    const nick = (document.getElementById('net-nick-input').value || '').trim();
    if (!nick) { this.setNetError('Введите никнейм'); return; }
    this.saveNick(nick);
    try {
      const d = await this.api('/api/phantom/join', { code, name: nick });
      const team = (this.phantomTeamsCache || []).find(x => x.code === code);
      this.phantomTeam = { code: d.code, token: d.token, slot: d.slot, name: nick,
                           camp: d.camp || (team && team.camp) || 'w' };
      this._phantomPanelSig = null;
      this.setNetError('');
      this.refreshPhantomList();
    } catch (e) { this.setNetError(e.message); }
  }

  async phantomLeaveTeam() {
    const t = this.phantomTeam;
    if (t) {
      try {
        await this.api('/api/phantom/leave', { code: t.code, token: t.token, slot: t.slot });
      } catch (e) {}
    }
    this.phantomTeam = null;
    this._phantomPanelSig = null;
    this.refreshPhantomList();
  }

  // «Добавить ботов в пустые слоты» — только капитан (слот 0).
  async phantomFillBots() {
    const t = this.phantomTeam;
    if (!t) return;
    try {
      await this.api('/api/phantom/bots', { code: t.code, token: t.token });
      this.refreshPhantomList();
    } catch (e) { this.setNetError(e.message); }
  }

  renderPhantomTeamRoom() {
    const el = document.getElementById('phantom-team-view');
    const t = this.phantomTeam;
    const team = (this.phantomTeamsCache || []).find(x => x.code === t.code);
    if (!team) {
      // Команду удалили (все отвалились) — возвращаемся к списку
      this.phantomTeam = null;
      this._phantomPanelSig = null;
      this.renderPhantomTeamPanel();
      return;
    }
    el.innerHTML = '';
    const camp = team.camp || 'w';
    const head = document.createElement('div');
    head.className = 'phantom-team-title';
    head.textContent = (camp === 'b' ? 'КОМАНДА ЧЁРНЫХ' : 'КОМАНДА БЕЛЫХ') +
      ' · ' + team.code + ' · людей: ' + team.humans + '/96 · ботов: ' + (team.bots || 0);
    el.appendChild(head);
    // ---- Связь с лобби Богов (только капитан): заявка → ответ хозяина ----
    if (t.slot === 0) {
      const link = document.createElement('div');
      link.className = 'mortal-link';
      if (team.godLink) {
        const span = document.createElement('span');
        span.innerHTML = '🔗 Лобби Богов: <b>' + team.godLink.code + '</b> · хозяин: ' +
          (team.godLink.host || '?');
        const btn = document.createElement('button');
        btn.className = 'mortal-ctl';
        btn.textContent = 'Отключиться';
        btn.addEventListener('click', () => this.phantomUnlink());
        link.appendChild(span);
        link.appendChild(btn);
      } else if (team.pendingTo) {
        const span = document.createElement('span');
        span.innerHTML = '⏳ Заявка в лобби <b>' + team.pendingTo + '</b> — ждём ответа хозяина';
        const btn = document.createElement('button');
        btn.className = 'mortal-ctl';
        btn.textContent = 'Отменить заявку';
        btn.addEventListener('click', () => this.phantomCancelLink());
        link.appendChild(span);
        link.appendChild(btn);
      } else {
        const btn = document.createElement('button');
        btn.className = 'menu-btn';
        btn.textContent = 'Подключиться к лобби Богов';
        btn.addEventListener('click', () => this.togglePhantomLinkPicker());
        link.appendChild(btn);
        if (this._phantomLinkPickerOpen) {
          const picker = document.createElement('div');
          picker.id = 'phantom-link-picker';
          const list = this._godLobbiesCache;
          if (!list) {
            picker.innerHTML = '<div class="net-empty">Загрузка…</div>';
          } else if (!list.length) {
            picker.innerHTML = '<div class="net-empty">Открытых лобби Богов нет.</div>';
          } else {
            for (const l of list) {
              const item = document.createElement('div');
              item.className = 'net-lobby-item';
              item.innerHTML =
                '<span class="lobby-code">' + l.code + '</span>' +
                '<span class="lobby-host">' + (l.host || '?') + '</span>' +
                '<span class="lobby-meta">людей: ' + l.humans + '/24 · ботов: ' + l.bots + '</span>';
              const b = document.createElement('button');
              b.className = 'mortal-ctl';
              b.textContent = 'Подать заявку';
              b.addEventListener('click', () => this.phantomLinkTo(l.code));
              item.appendChild(b);
              picker.appendChild(item);
            }
          }
          link.appendChild(picker);
        }
      }
      el.appendChild(link);
    }
    // «Добавить ботов в пустые слоты» — как на Уровне Богов, только капитан
    if (t.slot === 0) {
      const botsBtn = document.createElement('button');
      botsBtn.className = 'menu-btn';
      botsBtn.id = 'phantom-team-bots';
      botsBtn.textContent = 'Добавить ботов в пустые слоты';
      botsBtn.addEventListener('click', () => this.phantomFillBots());
      el.appendChild(botsBtn);
    }
    const leave = document.createElement('button');
    leave.className = 'menu-btn';
    leave.textContent = 'Покинуть команду';
    leave.addEventListener('click', () => this.phantomLeaveTeam());
    el.appendChild(leave);
    const grid = document.createElement('div');
    grid.className = 'mortal-team-grid';
    const slots = team.slots || [];
    const roster = phantomTeamRoster(camp);
    for (let i = 0; i < 96; i++) {
      const s = slots[i] || { kind: 'empty', online: false };
      const r = roster[i];
      const div = document.createElement('div');
      div.className = 'mortal-team-slot' +
        (s.kind === 'human' && s.online ? ' online' : '') +
        (s.kind === 'bot' ? ' bot' : '') +
        (i === t.slot ? ' me' : '') +
        (r.camp === 'b' ? ' black' : ' white');
      const state = s.kind === 'bot' ? ' — ' + (s.name || 'Бот') + ' (бот)' :
                    s.kind === 'human' ? ' — ' + (s.name || '?') : ' — пусто';
      div.title = r.label + state;
      div.innerHTML =
        '<span class="mts-icon">' + PIECES[r.type].symbol[r.camp] + '</span>' +
        '<span class="mts-name">' + (s.kind === 'empty' ? '—' : (s.name || (s.kind === 'bot' ? 'Бот' : '?'))) + '</span>';
      grid.appendChild(div);
    }
    el.appendChild(grid);
  }

  // ---------------- Связь «команда Смертных ↔ лобби Богов» ----------------
  // Вариант 2 («только король»): капитан выбирает лобби и отправляет заявку,
  // хозяин лобби Богов принимает («да, подключайся») или отклоняет. 24 короля-
  // наместника команды связываются 1:1 со 24 слотами-Богами лобби; свита
  // (5 фигур кластера) остаётся на доске Смертных.

  // Раскрыть/скрыть список лобби для выбора (только капитан, без связи)
  async toggleMortalLinkPicker() {
    this._mortalLinkPickerOpen = !this._mortalLinkPickerOpen;
    if (this._mortalLinkPickerOpen && !this._godLobbiesCache) {
      try {
        const d = await this.api('/api/lobbies');
        // Лобби, уже привязанное к другой команде, не предлагаем
        this._godLobbiesCache = (d.lobbies || []).filter(l => !l.mortalLink);
      } catch (e) { this._godLobbiesCache = []; }
    }
    this.renderMortalTeamRoom();
  }

  // Отправить заявку на подключение к лобби Богов
  async mortalLinkTo(target) {
    const t = this.mortalTeam;
    if (!t) return;
    try {
      await this.api('/api/mortal/link', { code: t.code, token: t.token, target });
      this._mortalLinkPickerOpen = false;
      this.setNetError('');
      this.refreshMortalList();
    } catch (e) { this.setNetError(e.message); }
  }

  // Отозвать заявку (пока хозяин лобби не ответил)
  async mortalCancelLink() {
    const t = this.mortalTeam;
    if (!t) return;
    try {
      await this.api('/api/mortal/link/cancel', { code: t.code, token: t.token });
      this.refreshMortalList();
    } catch (e) { this.setNetError(e.message); }
  }

  // Капитан отключает команду от лобби Богов
  async mortalUnlink() {
    const t = this.mortalTeam;
    if (!t) return;
    try {
      await this.api('/api/mortal/link/unlink', { code: t.code, token: t.token });
      this.refreshMortalList();
    } catch (e) { this.setNetError(e.message); }
  }

  // Хозяин лобби Богов: принять или отклонить заявку команды
  async mortalRespond(reqCode, accept) {
    try {
      await this.api('/api/mortal/link/respond',
        { code: this.lobbyCode, token: this.lobbyToken, request: reqCode, accept });
      this.roomTick();
    } catch (e) { /* лобби могло исчезнуть — следующий тик обновит комнату */ }
  }

  // Хозяин лобби Богов: отключить привязанную команду
  async godUnlinkMortal() {
    try {
      await this.api('/api/mortal/link/unlink', { code: this.lobbyCode, token: this.lobbyToken });
      this.roomTick();
    } catch (e) {}
  }

  // ---------------- Связь «команда Фантомных Миров ↔ лобби Богов» ----------------
  // Зеркало связи Смертных: капитан команды Фантомных выбирает лобби и
  // отправляет заявку, хозяин лобби принимает или отклоняет.

  // Раскрыть/скрыть список лобби для выбора (только капитан, без связи)
  async togglePhantomLinkPicker() {
    this._phantomLinkPickerOpen = !this._phantomLinkPickerOpen;
    if (this._phantomLinkPickerOpen && !this._godLobbiesCache) {
      try {
        const d = await this.api('/api/lobbies');
        // Лобби, уже привязанное к команде Фантомных, не предлагаем
        this._godLobbiesCache = (d.lobbies || []).filter(l => !l.phantomLink);
      } catch (e) { this._godLobbiesCache = []; }
    }
    this.renderPhantomTeamRoom();
  }

  // Отправить заявку на подключение к лобби Богов
  async phantomLinkTo(target) {
    const t = this.phantomTeam;
    if (!t) return;
    try {
      await this.api('/api/phantom/link', { code: t.code, token: t.token, target });
      this._phantomLinkPickerOpen = false;
      this.setNetError('');
      this.refreshPhantomList();
    } catch (e) { this.setNetError(e.message); }
  }

  // Отозвать заявку (пока хозяин лобби не ответил)
  async phantomCancelLink() {
    const t = this.phantomTeam;
    if (!t) return;
    try {
      await this.api('/api/phantom/link/cancel', { code: t.code, token: t.token });
      this.refreshPhantomList();
    } catch (e) { this.setNetError(e.message); }
  }

  // Капитан отключает команду от лобби Богов
  async phantomUnlink() {
    const t = this.phantomTeam;
    if (!t) return;
    try {
      await this.api('/api/phantom/link/unlink', { code: t.code, token: t.token });
      this.refreshPhantomList();
    } catch (e) { this.setNetError(e.message); }
  }

  // Хозяин лобби Богов: принять или отклонить заявку команды Фантомных
  async phantomRespond(reqCode, accept) {
    try {
      await this.api('/api/phantom/link/respond',
        { code: this.lobbyCode, token: this.lobbyToken, request: reqCode, accept });
      this.roomTick();
    } catch (e) { /* лобби могло исчезнуть — следующий тик обновит комнату */ }
  }

  // Хозяин лобби Богов: отключить привязанную команду Фантомных
  async godUnlinkPhantom() {
    try {
      await this.api('/api/phantom/link/unlink', { code: this.lobbyCode, token: this.lobbyToken });
      this.roomTick();
    } catch (e) {}
  }

  // ---------------- Боевой вызов «лобби Богов → команда Смертных» ----------------
  // Хозяин лобби приглашает привязанную команду в игру; капитан принимает
  // или отклоняет. Принятый вызов создаёт дуэль: лобби (чёрные) против
  // 24 королей-наместников команды (белые).

  // Хозяин лобби: отправить приглашение команде
  async godInviteMortal() {
    try {
      await this.api('/api/mortal/invite', { code: this.lobbyCode, token: this.lobbyToken });
      this.roomTick();
    } catch (e) { this.setNetError(e.message); }
  }

  // Хозяин лобби: отозвать приглашение
  async godCancelInvite() {
    try {
      await this.api('/api/mortal/invite/cancel', { code: this.lobbyCode, token: this.lobbyToken });
      this.roomTick();
    } catch (e) {}
  }

  // Капитан команды: принять или отклонить боевой вызов
  async mortalRespondInvite(accept) {
    const t = this.mortalTeam;
    if (!t) return;
    try {
      const d = await this.api('/api/mortal/invite/respond',
        { code: t.code, token: t.token, accept });
      if (accept && d.duel) { this.enterMortalDuel(d.duel); }
      else { this.refreshMortalList(); }
    } catch (e) { this.setNetError(e.message); this.refreshMortalList(); }
  }

  // Учётные данные для дуэли: у смертного-гостя это команда, иначе — лобби
  _duelCreds() {
    if (this.mortalDuel && this.mortalTeam) {
      return { token: this.mortalTeam.token, code: this.mortalTeam.code, slot: this.mortalTeam.slot };
    }
    if (this.phantomDuel && this.phantomTeam) {
      return { token: this.phantomTeam.token, code: this.phantomTeam.code, slot: this.phantomTeam.slot };
    }
    return { token: this.lobbyToken, code: this.lobbyCode, slot: this.lobbySlot };
  }

  // Команда Смертных входит в дуэль с лобби Богов (гости — белые, королями)
  enterMortalDuel(duelId) {
    const t = this.mortalTeam;
    if (!t) return;
    this.stopMortalList();
    this.duelId = duelId;
    this.duelActive = true;
    this.role = 'player';
    this.mySide = 'guest';
    this.mortalDuel = true;
    this.version = -1;
    this.slotsView = null;
    this.hostOnline = true;
    document.getElementById('net-lobby').classList.add('hidden');
    this.game.enterDuel('player');
    this.startDuelLoop();
  }

  // Член команды Фантомных Миров входит в дуэль лагерёв. Сторона ('host' /
  // 'guest') придёт из опроса — она зависит от того, к какому лобби привязана
  // команда (чёрный лагерь хозяина или белый лагерь гостя).
  enterPhantomDuel(duelId) {
    const t = this.phantomTeam;
    if (!t) return;
    this.stopPhantomList();
    this.duelId = duelId;
    this.duelActive = true;
    this.role = 'player';
    this.mySide = null;          // определится первым опросом (d.side)
    this.phantomDuel = true;
    this.mortalDuel = false;
    this.version = -1;
    this.slotsView = null;
    this.hostOnline = true;
    document.getElementById('net-lobby').classList.add('hidden');
    this.game.enterDuel('player');
    this.startDuelLoop();
  }

  // Вернуться из дуэли в команду Смертных (дуэль закончилась или исчезла)
  exitMortalDuel() {
    this._stopped = true;
    if (this._pollAbort) this._pollAbort.abort();
    this._pollAbort = null;
    if (this._pushTimer) { clearTimeout(this._pushTimer); this._pushTimer = null; }
    if (this._botTimer) { clearInterval(this._botTimer); this._botTimer = null; }
    this.mortalDuel = false;
    this.phantomDuel = false;
    this.campDuel = false;
    this.duelActive = false;
    this.duelId = null;
    this.role = null;
    this.mySide = null;
    this.version = -1;
    this.game.netMode = null;
    this.game.duelGames = null;
    this.game.duelPhantomGames = null;
    this.game.duelMortalGame = null;
    this.game.selected = null;
    this.game.legalMoves = [];
    this.game.phantomSelected = null;
    this.game.phantomLegalMoves = [];
    this.game.mortalSelected = null;
    this.game.mortalLegalMoves = [];
    document.getElementById('game-container').classList.add('hidden');
    document.getElementById('net-lobby').classList.remove('hidden');
    this._mortalPanelSig = null;
    this._phantomPanelSig = null;
    if (this.mortalTeam) this.startMortalList();
    if (this.phantomTeam) this.startPhantomList();
  }

  renderMortalTeamRoom() {
    const el = document.getElementById('mortal-team-view');
    const t = this.mortalTeam;
    const team = (this.mortalTeamsCache || []).find(x => x.code === t.code);
    if (!team) {
      el.innerHTML = '<div class="net-empty">Команда «' + t.code + '» не найдена (вряд ли её удалили?).</div>';
      return;
    }
    el.innerHTML = '';
    const camp = team.camp || 'w';
    const bots = team.bots || 0;
    const head = document.createElement('div');
    head.className = 'mortal-team-title';
    head.textContent = (camp === 'b' ? 'КОМАНДА ЧЁРНЫХ' : 'КОМАНДА БЕЛЫХ') +
      ' · ' + team.code + ' · людей: ' + team.humans + '/144 · ботов: ' + bots;
    el.appendChild(head);
    // ---- ⚔️ Боевой вызов от лобби Богов ----
    // Красивый баннер: капитан принимает/отклоняет, остальные ждут решения
    if (team.godInvite) {
      const banner = document.createElement('div');
      banner.className = 'god-invite-banner';
      const title = document.createElement('div');
      title.className = 'gib-title';
      title.textContent = '⚔️  БОЕВОЙ ВЫЗОВ  ⚔️';
      banner.appendChild(title);
      const text = document.createElement('div');
      text.className = 'gib-text';
      text.innerHTML = 'Лобби Богов <b>' + team.godInvite.code + '</b>' +
        (team.godInvite.host ? ' (хозяин: ' + team.godInvite.host + ')' : '') +
        ' вызывает вашу команду в бой!';
      banner.appendChild(text);
      const sub = document.createElement('div');
      sub.className = 'gib-sub';
      sub.textContent = '24 короля-наместника команды сразятся с чёрным лагерем лобби Богов. ';
      banner.appendChild(sub);
      if (t.slot === 0) {
        const actions = document.createElement('div');
        actions.className = 'gib-actions';
        const accept = document.createElement('button');
        accept.className = 'gib-accept';
        accept.textContent = '⚔️ Принять вызов';
        accept.addEventListener('click', () => this.mortalRespondInvite(true));
        const decline = document.createElement('button');
        decline.className = 'gib-decline';
        decline.textContent = 'Отклонить';
        decline.addEventListener('click', () => this.mortalRespondInvite(false));
        actions.appendChild(accept);
        actions.appendChild(decline);
        banner.appendChild(actions);
      } else {
        const wait = document.createElement('div');
        wait.className = 'gib-sub';
        wait.textContent = 'Капитан решает судьбу команды…';
        banner.appendChild(wait);
      }
      el.appendChild(banner);
    }
    // ---- Связь с лобби Богов (только капитан): заявка → ответ хозяина ----
    if (t.slot === 0) {
      const link = document.createElement('div');
      link.className = 'mortal-link';
      if (team.godLink) {
        // Подключено: показываем лобби и хозяина; можно отключиться
        const span = document.createElement('span');
        span.innerHTML = '🔗 Лобби Богов: <b>' + team.godLink.code + '</b> · хозяин: ' +
          (team.godLink.host || '?');
        const btn = document.createElement('button');
        btn.className = 'mortal-ctl';
        btn.textContent = 'Отключиться';
        btn.addEventListener('click', () => this.mortalUnlink());
        link.appendChild(span);
        link.appendChild(btn);
      } else if (team.pendingTo) {
        // Заявка отправлена: ждём ответа хозяина лобби
        const span = document.createElement('span');
        span.innerHTML = '⏳ Заявка в лобби <b>' + team.pendingTo + '</b> — ждём ответа хозяина';
        const btn = document.createElement('button');
        btn.className = 'mortal-ctl';
        btn.textContent = 'Отменить заявку';
        btn.addEventListener('click', () => this.mortalCancelLink());
        link.appendChild(span);
        link.appendChild(btn);
      } else {
        // Свободно: кнопка выбора лобби (список подгружается по клику)
        const btn = document.createElement('button');
        btn.className = 'menu-btn';
        btn.textContent = 'Подключиться к лобби Богов';
        btn.addEventListener('click', () => this.toggleMortalLinkPicker());
        link.appendChild(btn);
        if (this._mortalLinkPickerOpen) {
          const picker = document.createElement('div');
          picker.id = 'mortal-link-picker';
          const list = this._godLobbiesCache;
          if (!list) {
            picker.innerHTML = '<div class="net-empty">Загрузка…</div>';
          } else if (!list.length) {
            picker.innerHTML = '<div class="net-empty">Открытых лобби Богов нет.</div>';
          } else {
            for (const l of list) {
              const item = document.createElement('div');
              item.className = 'net-lobby-item';
              item.innerHTML =
                '<span class="lobby-code">' + l.code + '</span>' +
                '<span class="lobby-host">' + (l.host || '?') + '</span>' +
                '<span class="lobby-meta">людей: ' + l.humans + '/24 · ботов: ' + l.bots + '</span>';
              const b = document.createElement('button');
              b.className = 'mortal-ctl';
              b.textContent = 'Подать заявку';
              b.addEventListener('click', () => this.mortalLinkTo(l.code));
              item.appendChild(b);
              picker.appendChild(item);
            }
          }
          link.appendChild(picker);
        }
      }
      el.appendChild(link);
    }
    // «Добавить ботов в пустые слоты» — как на Уровне Богов, только капитан
    // (слот 0): боты держат команду собранной, но уступают живым людям.
    if (t.slot === 0) {
      const botsBtn = document.createElement('button');
      botsBtn.className = 'menu-btn';
      botsBtn.id = 'mortal-team-bots';
      botsBtn.textContent = 'Добавить ботов в пустые слоты';
      botsBtn.addEventListener('click', () => this.mortalFillBots());
      el.appendChild(botsBtn);
    }
    const leave = document.createElement('button');
    leave.className = 'menu-btn';
    leave.textContent = 'Покинуть команду';
    leave.addEventListener('click', () => this.mortalLeaveTeam());
    el.appendChild(leave);
    const grid = document.createElement('div');
    grid.className = 'mortal-team-grid';
    const slots = team.slots || [];
    const roster = mortalTeamRoster(camp);
    for (let i = 0; i < 144; i++) {
      const s = slots[i] || { kind: 'empty', online: false };
      const r = roster[i];
      // Король-наместник (K) — единственная фигура, входящая в связь с лобби
      // Богов (Вариант 2): показываем его Бога по таблице Бог↔Наместник.
      const isKing = r.type === 'K';
      let godTip = '';
      if (isKing && typeof GOD_LIST !== 'undefined' && GOD_LIST[r.cluster]) {
        godTip = ' → Бог: ' + godLabel(GOD_LIST[r.cluster].id);
      }
      const div = document.createElement('div');
      div.className = 'mortal-team-slot' +
        (s.kind === 'human' && s.online ? ' online' : '') +
        (s.kind === 'bot' ? ' bot' : '') +
        (isKing && team.godLink ? ' linked' : '') +
        (i === t.slot ? ' me' : '') +
        (r.camp === 'b' ? ' black' : ' white');
      const state = s.kind === 'bot' ? ' — ' + (s.name || 'Бот') + ' (бот)' :
                    s.kind === 'human' ? ' — ' + (s.name || '?') : ' — пусто';
      div.title = r.label + state + godTip;
      div.innerHTML =
        '<span class="mts-icon">' + PIECES[r.type].symbol[r.camp] + '</span>' +
        '<span class="mts-name">' + (s.kind === 'empty' ? '—' : (s.name || (s.kind === 'bot' ? 'Бот' : '?'))) + '</span>';
      grid.appendChild(div);
    }
    el.appendChild(grid);
  }

  async refreshLobbyList() {
    try {
      const d = await this.api('/api/lobbies?token=' + encodeURIComponent(this.lobbyToken || ''));
      this.renderLobbyList(d.lobbies || []);
    } catch (e) { /* сеть могла мигнуть — следующий тик повторит */ }
  }

  renderLobbyList(lobbies) {
    const el = document.getElementById('net-lobby-list');
    if (!el) return;
    if (!lobbies.length) {
      el.innerHTML = '<div class="net-empty">Открытых лобби нет — создайте своё.</div>';
      return;
    }
    el.innerHTML = '';
    for (const l of lobbies) {
      const item = document.createElement('button');
      item.type = 'button';
      item.className = 'net-lobby-item selectable' + (l.code === this.selectedCode ? ' selected' : '');
      item.innerHTML =
        '<span class="lobby-code">' + l.code + '</span>' +
        '<span class="lobby-host">' + (l.host || '?') + '</span>' +
        '<span class="lobby-meta">людей: ' + l.humans + '/24 · ботов: ' + l.bots + '</span>' +
        (l.duel ? '<span class="tag-duel">дуэль</span>' :
          l.ready ? '<span class="tag-ready">готово</span>' : '<span class="tag-wait">ждёт</span>');
      item.addEventListener('click', () => {
        this.selectedCode = l.code;
        this.renderLobbyList(lobbies);
        this.updateJoinBtn();
      });
      el.appendChild(item);
    }
  }

  updateJoinBtn() {
    const btn = document.getElementById('net-join');
    if (!btn) return;
    const code = document.getElementById('net-code-input');
    const typed = code ? code.value.trim() : '';
    btn.disabled = !this.selectedCode && !typed;
  }

  joinCode() {
    const typed = (document.getElementById('net-code-input').value || '').trim().toUpperCase();
    return this.selectedCode || typed;
  }

  async createLobby() {
    const nick = (document.getElementById('net-nick-input').value || '').trim();
    if (!nick) { this.setNetError('Введите никнейм'); return; }
    this.saveNick(nick);
    try {
      const d = await this.api('/api/lobby/create', { name: this.nick });
      this.lobbyCode = d.code;
      this.lobbyToken = d.token;
      this.lobbySlot = 0;
      this.showRoom();
    } catch (e) { this.setNetError(e.message); }
  }

  async joinLobby() {
    const code = this.joinCode();
    if (!code) return;
    const nick = (document.getElementById('net-nick-input').value || '').trim();
    if (!nick) { this.setNetError('Введите никнейм'); return; }
    this.saveNick(nick);
    try {
      const d = await this.api('/api/lobby/join', { code, name: this.nick });
      this.lobbyCode = d.code;
      this.lobbyToken = d.token;
      this.lobbySlot = d.slot;
      this.showRoom();
    } catch (e) { this.setNetError(e.message); }
  }

  setNetError(msg) {
    document.querySelectorAll('.net-error-msg').forEach(el => { el.textContent = msg || ''; });
  }

  // ---------------- Комната лобби ----------------
  showRoom() {
    document.getElementById('net-choose').classList.add('hidden');
    document.getElementById('net-room-view').classList.remove('hidden');
    document.getElementById('net-opponent-view').classList.add('hidden');
    this.startRoomPoll();
  }

  startRoomPoll() {
    this.stopRoomPoll();
    this._roomTimer = setInterval(() => this.roomTick(), 2000);
    this.roomTick();
  }

  stopRoomPoll() {
    if (this._roomTimer) { clearInterval(this._roomTimer); this._roomTimer = null; }
  }

  async roomTick() {
    if (!this.lobbyCode) return;
    try {
      const d = await this.api('/api/lobbies?token=' + encodeURIComponent(this.lobbyToken));
      const mine = (d.lobbies || []).find(l => l.code === this.lobbyCode);
      if (!mine) {
        this.lobbyCode = null; this.lobbyToken = null; this.lobbySlot = -1;
        this.showChoose();
        return;
      }
      // Нас позвали в дуэль — входим в неё. Симулятор — слот 0 лобби, которое
      // вызвало дуэль (hostCode): в бою «лобби Богов против команды Смертных»
      // это хозяин лобби Богов, остальные — игроки своей стороны.
      if (mine.duel && !this.duelActive) {
        this.duelId = mine.duel;
        this.duelActive = true;
        this.mortalDuel = false;
        this.role = (mine.duelHost && this.lobbySlot === 0) ? 'sim' : 'player';
        this.mySide = this.role === 'sim' ? 'host' : null;
        this.duelGuestIsMortal = !!mine.duelGuestIsMortal;
        this.stopRoomPoll();
        this.stopLobbyList();
        document.getElementById('net-lobby').classList.add('hidden');
        this.game.enterDuel(this.role);
        this.startDuelLoop();
        return;
      }
      this.renderRoom(mine);
    } catch (e) {}
  }

  renderRoom(l) {
    const slotsEl = document.getElementById('net-slots');
    if (slotsEl) {
      slotsEl.innerHTML = '';
      // Если к лобби привязана команда Смертных — показываем наместников:
      // слот i ↔ наместник V(i) для белых, V(24+i) для чёрных (Вариант 2)
      const mlCamp = l.mortalLink ? (l.mortalLink.camp || 'w') : null;
      (l.slots || []).forEach((s, i) => {
        const r = NET_ROSTER[i];
        const vic = mlCamp ? vicLabel('V' + ((mlCamp === 'b' ? 24 : 0) + i)) : '';
        const div = document.createElement('div');
        div.className = 'net-slot' +
          (s.kind === 'human' && s.online ? ' online' : '') +
          (s.kind === 'bot' ? ' bot' : '') +
          (i === this.lobbySlot ? ' me' : '');
        const state = s.kind === 'bot' ? 'бот' : s.kind === 'human' ? (s.online ? 'онлайн' : 'ждёт') : 'пусто';
        // Никнейм — отдельным <span class="slot-nick">: по нему работает
        // подсветка .net-slot.online .slot-nick (пульсация золотым) в style.css.
        const nick = (s.kind === 'empty') ? '' : (s.name || '?');
        const namePart = nick ? ' — <span class="slot-nick"></span>' : '';
        div.innerHTML =
          '<span class="slot-icon">' + (r ? PIECES[r.type].symbol.b : '♟') + '</span>' +
          '<span class="slot-name">' + r.label + (vic ? ' → ' + vic : '') + namePart + '</span>' +
          '<span class="slot-state">' + state + '</span>';
        if (nick) div.querySelector('.slot-nick').textContent = nick;
        slotsEl.appendChild(div);
      });
    }
    // ---- Связь с командой Смертных (только хозяин лобби) ----
    // Перерисовываем только при изменении состояния связи: иначе кнопки
    // «Принять/Отклонить» пересоздаются на каждом опросе (раз в 2 c) и теряют ref/фокус.
    const linkEl = document.getElementById('net-mortal-link');
    if (linkEl) {
      const _ml = l.mortalLink;
      const _inv = l.mortalInvite;
      const linkSig = this.lobbyCode + ':' + this.lobbySlot + '::' +
        (l.linkRequests || []).map(r => r.code + ':' + r.camp + ':' + r.captain).join('|') + '::' +
        (_ml ? (_ml.code + ':' + _ml.camp + ':' + _ml.captain + ':' + (_ml.humans || 0)) : '') +
        '::inv:' + (_inv ? _inv.code : '') + '::duel:' + (l.duel || '');
      if (this._linkSig !== linkSig) {
        this._linkSig = linkSig;
        linkEl.innerHTML = '';
        if (this.lobbySlot === 0) {
          for (const r of (l.linkRequests || [])) {
            const item = document.createElement('div');
            item.className = 'net-link-item';
            item.innerHTML =
              '<span>Заявка: команда Смертных <b>' + r.code + '</b> · ' +
              (r.camp === 'b' ? '♚ Чёрные' : '♔ Белые') + ' · капитан ' + (r.captain || '?') + '</span>';
            const ok = document.createElement('button');
            ok.className = 'mortal-ctl';
            ok.textContent = 'Принять';
            ok.addEventListener('click', () => this.mortalRespond(r.code, true));
            const no = document.createElement('button');
            no.className = 'mortal-ctl';
            no.textContent = 'Отклонить';
            no.addEventListener('click', () => this.mortalRespond(r.code, false));
            item.appendChild(ok);
            item.appendChild(no);
            linkEl.appendChild(item);
          }
          if (_ml) {
            const item = document.createElement('div');
            item.className = 'net-link-item linked';
            item.innerHTML =
              '<span>🔗 Команда Смертных <b>' + _ml.code + '</b> · ' +
              (_ml.camp === 'b' ? '♚ Чёрные' : '♔ Белые') + ' · капитан ' + (_ml.captain || '?') +
              ' · людей: ' + (_ml.humans || 0) + '/144</span>';
            const off = document.createElement('button');
            off.className = 'mortal-ctl';
            off.textContent = 'Отключить';
            off.addEventListener('click', () => this.godUnlinkMortal());
            item.appendChild(off);
            linkEl.appendChild(item);
            // ---- Боевой вызов: пригласить привязанную команду в игру ----
            if (!l.duel) {
              const invItem = document.createElement('div');
              invItem.className = 'god-invite-row';
              if (_inv) {
                // Приглашение отправлено — ждём ответа капитана; можно отозвать
                invItem.className = 'god-invite-row sent';
                invItem.innerHTML =
                  '<span>⚔️ Вызов отправлен команде <b>' + _inv.code + '</b> — ждём ответа капитана…</span>';
                const cancel = document.createElement('button');
                cancel.className = 'mortal-ctl';
                cancel.textContent = 'Отозвать вызов';
                cancel.addEventListener('click', () => this.godCancelInvite());
                invItem.appendChild(cancel);
              } else {
                const invBtn = document.createElement('button');
                invBtn.className = 'menu-btn god-invite-btn';
                invBtn.textContent = '⚔️ Вызвать команду Смертных в бой';
                invBtn.title = 'Пригласите привязанную команду в дуэль: ваши слоты — чёрные, команда — белые (24 короля-наместника)';
                invBtn.addEventListener('click', () => this.godInviteMortal());
                invItem.appendChild(invBtn);
              }
              linkEl.appendChild(invItem);
            }
          }
        }
      }
    }
    // ---- Связь с командой Фантомных Миров (только хозяин лобби) ----
    const plinkEl = document.getElementById('net-phantom-link');
    if (plinkEl) {
      const _pl = l.phantomLink;
      const plSig = this.lobbyCode + ':' + this.lobbySlot + '::' +
        (l.phantomLinkRequests || []).map(r => r.code + ':' + r.camp + ':' + r.captain).join('|') + '::' +
        (_pl ? (_pl.code + ':' + _pl.camp + ':' + _pl.captain + ':' + (_pl.humans || 0)) : '') +
        '::duel:' + (l.duel || '');
      if (this._phantomLinkSig !== plSig) {
        this._phantomLinkSig = plSig;
        plinkEl.innerHTML = '';
        if (this.lobbySlot === 0) {
          for (const r of (l.phantomLinkRequests || [])) {
            const item = document.createElement('div');
            item.className = 'net-link-item';
            item.innerHTML =
              '<span>Заявка: команда Фантомных Миров <b>' + r.code + '</b> · ' +
              (r.camp === 'b' ? '♚ Чёрные' : '♔ Белые') + ' · капитан ' + (r.captain || '?') + '</span>';
            const ok = document.createElement('button');
            ok.className = 'mortal-ctl';
            ok.textContent = 'Принять';
            ok.addEventListener('click', () => this.phantomRespond(r.code, true));
            const no = document.createElement('button');
            no.className = 'mortal-ctl';
            no.textContent = 'Отклонить';
            no.addEventListener('click', () => this.phantomRespond(r.code, false));
            item.appendChild(ok);
            item.appendChild(no);
            plinkEl.appendChild(item);
          }
          if (_pl) {
            const item = document.createElement('div');
            item.className = 'net-link-item linked';
            item.innerHTML =
              '<span>🔗 Команда Фантомных Миров <b>' + _pl.code + '</b> · ' +
              (_pl.camp === 'b' ? '♚ Чёрные' : '♔ Белые') + ' · капитан ' + (_pl.captain || '?') +
              ' · людей: ' + (_pl.humans || 0) + '/96</span>';
            const off = document.createElement('button');
            off.className = 'mortal-ctl';
            off.textContent = 'Отключить';
            off.addEventListener('click', () => this.godUnlinkPhantom());
            item.appendChild(off);
            plinkEl.appendChild(item);
          }
        }
      }
    }
    const humans = (l.slots || []).filter(s => s.kind === 'human').length;
    const status = document.getElementById('net-room-status');
    if (status) {
      status.textContent = l.ready
        ? 'Лобби готово: 24/24. Хозяин может вызвать лобби-оппонента.'
        : 'Игроков: ' + humans + '/24. Ждём людей или ботов…';
    }
    const hint = document.getElementById('net-lan-hint');
    if (hint) hint.textContent = 'Передайте код лобби друзьям — они войдут в свободные слоты.';
    const codeBig = document.getElementById('net-code-big');
    if (codeBig) codeBig.textContent = l.code;
    const findBtn = document.getElementById('net-find-opponent');
    if (findBtn) findBtn.classList.toggle('hidden', this.lobbySlot !== 0);
  }

  async fillBots() {
    try { await this.api('/api/lobby/bots', { code: this.lobbyCode, token: this.lobbyToken }); } catch (e) {}
    this.roomTick();
  }

  async startGame() {
    try { await this.api('/api/lobby/start', { code: this.lobbyCode, token: this.lobbyToken }); } catch (e) {}
    this.roomTick();
  }

  // ---------------- Вызов лобби-оппонента ----------------
  async showOpponentView() {
    document.getElementById('net-room-view').classList.add('hidden');
    document.getElementById('net-opponent-view').classList.remove('hidden');
    const el = document.getElementById('net-opponent-list');
    el.innerHTML = '<div class="net-empty">Загрузка…</div>';
    try {
      const d = await this.api('/api/lobbies?token=' + encodeURIComponent(this.lobbyToken));
      const others = (d.lobbies || []).filter(l => l.code !== this.lobbyCode && l.ready && !l.duel);
      el.innerHTML = '';
      if (!others.length) {
        el.innerHTML = '<div class="net-empty">Готовых лобби-оппонентов нет.</div>';
        return;
      }
      for (const l of others) {
        const item = document.createElement('button');
        item.type = 'button';
        item.className = 'net-lobby-item selectable';
        item.innerHTML =
          '<span class="lobby-code">' + l.code + '</span>' +
          '<span class="lobby-host">' + (l.host || '?') + '</span>' +
          '<span class="lobby-meta">людей: ' + l.humans + '/24 · ботов: ' + l.bots + '</span>';
        item.addEventListener('click', () => this.challenge(l.code));
        el.appendChild(item);
      }
    } catch (e) {
      el.innerHTML = '<div class="net-empty">Ошибка сети.</div>';
    }
  }

  backFromOpponent() {
    document.getElementById('net-opponent-view').classList.add('hidden');
    document.getElementById('net-room-view').classList.remove('hidden');
  }

  async challenge(target) {
    try {
      const d = await this.api('/api/challenge', { code: this.lobbyCode, token: this.lobbyToken, target });
      this.duelId = d.duel;
      this.duelActive = true;
      this.mortalDuel = false;
      this.duelGuestIsMortal = false;   // обычная дуэль лобби↔лобби
      this.role = this.lobbySlot === 0 ? 'sim' : 'player';
      this.mySide = this.lobbySlot === 0 ? 'host' : null;
      this.stopRoomPoll();
      this.stopLobbyList();
      document.getElementById('net-lobby').classList.add('hidden');
      this.game.enterDuel(this.role);
      this.startDuelLoop();
    } catch (e) { this.setNetError(e.message); }
  }

  // ---------------- Дуэль: опрос / снимки / намерения ----------------
  startDuelLoop() {
    this._stopped = false;
    this._lastPollSig = null; // первый опрос всегда рисует доску
    if (this._pollAbort) this._pollAbort.abort();
    this._pollAbort = new AbortController();
    if (this.role === 'sim') {
      this.pollHost();
      // Симулятор водит фигуры ботов: раз в 2 секунды — по одному ходу
      // на каждой доске, строго по очереди лагерей
      this._botTimer = setInterval(() => {
        if (this.game.driveBotMoves()) { this.game.renderAll(); this.schedulePush(); }
      }, 2000);
    } else {
      this.pollPlayer();
    }
  }

  async pollHost() {
    while (!this._stopped) {
      try {
        const q = 'duel=' + this.duelId + '&role=host&token=' + encodeURIComponent(this.lobbyToken) +
          '&code=' + this.lobbyCode + '&slot=0&v=' + this.version;
        const d = await this.api('/api/duel/poll?' + q, null, this._pollAbort.signal);
        this.shortPoll = !!d.shortPoll;
        this.slotsView = d.slots;
        if (typeof d.version === 'number') this.version = d.version;
        // Дуэль лагерёв: определяется привязанными командами (links сервера).
        // При переходе в режим лагерёв — сразу пушним полный снимок v2.
        const lk = (d.slots && d.slots.links) || {};
        const wasCamp = this.campDuel;
        this.campDuel = !!(lk.hostMortal || lk.hostPhantom || lk.guestMortal || lk.guestPhantom);
        if (this.campDuel && !wasCamp) this.schedulePush();
        let applied = false;
        for (const it of (d.intents || [])) {
          if (this.game.applyDuelIntent(it.side, it.slot, it.intent)) applied = true;
        }
        if (applied) { this.game.renderAll(); this.schedulePush(); }
      } catch (e) {
        if (this._stopped || (this._pollAbort && this._pollAbort.signal.aborted)) return;
      }
      await new Promise(r => setTimeout(r, this.shortPoll ? 500 : 1200));
    }
  }

  async pollPlayer() {
    while (!this._stopped) {
      try {
        const c = this._duelCreds();
        const q = 'duel=' + this.duelId + '&role=player&token=' + encodeURIComponent(c.token) +
          '&code=' + c.code + '&slot=' + c.slot + '&v=' + this.version;
        const d = await this.api('/api/duel/poll?' + q, null, this._pollAbort.signal);
        this.shortPoll = !!d.shortPoll;
        this.slotsView = d.slots;
        this.hostOnline = d.hostOnline;
        if (d.side) this.mySide = d.side; // сторона дуэли: host (чёрные) | guest (белые)
        // Дуэль лагерёв: определяется привязанными командами (links сервера)
        const lk = (d.slots && d.slots.links) || {};
        this.campDuel = !!(lk.hostMortal || lk.hostPhantom || lk.guestMortal || lk.guestPhantom);
        if (d.state) {
          this.version = d.version;
          this.game.applySnapshot(d.state);
        }
        // Полная перерисовка — только при реальных изменениях. Сервер шлёт
        // state лишь при смене версии; остальные опросы (state=null) раньше
        // всё равно перерисовывали ~6700 клеток 2 раза в секунду — на телефоне
        // это лаги и зависание вкладки.
        let needRender = !!d.state;
        const sig = [d.version, d.hostOnline ? 1 : 0, this.mySide,
          this.campDuel ? 1 : 0, this._slotsSig(d.slots)].join('|');
        if (sig !== this._lastPollSig) { this._lastPollSig = sig; needRender = true; }
        if (needRender) this.game.renderAll();
      } catch (e) {
        if (this._stopped || (this._pollAbort && this._pollAbort.signal.aborted)) return;
        // Дуэль исчезла (команда/лобби удалены) — гость возвращается в команду
        if ((this.mortalDuel || this.phantomDuel) && /Дуэль не найдена/.test(e.message || '')) { this.exitMortalDuel(); return; }
      }
      await new Promise(r => setTimeout(r, this.shortPoll ? 500 : 1200));
    }
  }

  sendIntent(intent) {
    // Учётные данные выбираются по УРОВНЮ намерения: Карма → команда
    // Фантомных, Смертные → команда Смертных, Боги → лобби (в режиме А —
    // король-наместник). Сервер авторизует слот по коду+токену соответствующей сущности.
    const level = (intent && intent.level) || 'god';
    let c;
    if (level === 'phantom' && this.phantomTeam) {
      c = { token: this.phantomTeam.token, code: this.phantomTeam.code, slot: this.phantomTeam.slot };
    } else if (level === 'mortal' && this.mortalTeam) {
      c = { token: this.mortalTeam.token, code: this.mortalTeam.code, slot: this.mortalTeam.slot };
    } else {
      c = this._duelCreds();
    }
    this.api('/api/duel/intent', {
      duel: this.duelId, token: c.token, code: c.code,
      slot: c.slot, intent,
    }).catch(() => {});
  }

  schedulePush() {
    if (this._pushTimer) clearTimeout(this._pushTimer);
    this._pushTimer = setTimeout(() => this.pushState(), 250);
  }

  async pushState() {
    if (this._stopped || !this.duelId) return;
    try {
      await this.api('/api/duel/push', {
        duel: this.duelId, code: this.lobbyCode, token: this.lobbyToken,
        state: this.game.buildSnapshot(),
      });
    } catch (e) {}
  }

  stop() {
    this._stopped = true;
    if (this._pollAbort) this._pollAbort.abort();
    this._pollAbort = null;
    if (this._pushTimer) { clearTimeout(this._pushTimer); this._pushTimer = null; }
    if (this._botTimer) { clearInterval(this._botTimer); this._botTimer = null; }
    this.stopLobbyList();
    this.stopRoomPoll();
    // Выйти из команды Смертных (если состояли) — отдельный API.
    // Исключение: смертный гость в дуэли — команда переживает дуэль и
    // остаётся живой (участники возвращаются в неё после боя).
    if (this.mortalTeam && !this.mortalDuel) {
      const t = this.mortalTeam;
      this.mortalTeam = null;
      try {
        fetch('/api/mortal/leave', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ code: t.code, token: t.token, slot: t.slot }),
          keepalive: true,
        }).catch(() => {});
      } catch (e) {}
    }
    // Выйти из команды Фантомных Миров (если состояли) — отдельный API.
    // Исключение: член команды в дуэли лагерёв — команда переживает дуэль.
    if (this.phantomTeam && !this.phantomDuel) {
      const pt = this.phantomTeam;
      this.phantomTeam = null;
      try {
        fetch('/api/phantom/leave', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ code: pt.code, token: pt.token, slot: pt.slot }),
          keepalive: true,
        }).catch(() => {});
      } catch (e) {}
    }
    if (this.lobbyCode && this.lobbyToken && this.lobbySlot >= 0) {
      try {
        fetch('/api/lobby/leave', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ code: this.lobbyCode, token: this.lobbyToken, slot: this.lobbySlot }),
          keepalive: true,
        }).catch(() => {});
      } catch (e) {}
    }
    this.lobbyCode = null;
    this.lobbyToken = null;
    this.lobbySlot = -1;
    this.duelId = null;
    this.duelActive = false;
    this.mortalDuel = false;
    this.phantomDuel = false;
    this.campDuel = false;
    this.duelGuestIsMortal = false;
    this.role = null;
    this.mySide = null;
    this.version = -1;
  }
}

// ------------------------------------------------------------
// Главная игра
// ------------------------------------------------------------
class CosmicChess {
  constructor() {
    this.godGames = [];
    this.phantomGames = [];  // 6 игр Уровня Фантомных Миров (Карма)
    this.mortalGame = null;  // единая игра Уровня Обычных Смертных (72x72)
    this.mortalZoom = 1;     // зум камеры Уровня Смертных (1 = 100%)
    this.duelGames = null;   // доски дуэли Уровня Богов (6), создаются в enterDuel
    this.duelPhantomGames = null; // доски дуэли Кармы (6) — только в дуэли лагерёв
    this.duelMortalGame = null;   // доска дуэли Смертных (72x72) — только в дуэли лагерёв
    this.duelOver = null;    // 'host' | 'guest' | null
    this.selected = null;
    this.legalMoves = [];
    this.phantomSelected = null;   // выбранная фигура на Уровне Фантомных Миров
    this.phantomLegalMoves = [];   // допустимые ходы выбранной фигуры
    this.logs = [];
    this.netMode = null;     // null | 'sim' | 'player'
    this.botMode = false;    // одиночная игра с ботами: боты ведут лагерь-противника
    this.botCamp = null;     // 'w' | 'b' — лагерь игрока в botMode
    // Уровень, на котором игрок хочет играть в botMode:
    // 'mortal' — полная игра (Смертные → Карма → Боги, как раньше);
    // 'phantom' — только Карма (Фантомные миры), Смертные и Боги заморожены;
    // 'god' — только Боги, Смертные и Карма заморожены.
    this.botFocusLevel = null;
    this._botTimer = null;
    this._botFocus = null;   // уровень, с которого запустили игру с ботами
    // Барьер фазы 36→Карма: фаза открыта, пока не сошли все живые Миры.
    // Пока фаза открыта, Смертные и Боги не ходят (ни боты, ни игрок).
    this.phaseActive = false;
    this._phasePending = false;
    // Игрок ходит только на ОДНОЙ доске Кармы за фазу: номер мира, который
    // ждёт его клика, и дедлайн PHASE_GRACE_MS (не сходил — ходит ИИ).
    this._phasePlayerGame = null;
    this._phasePlayerDeadline = 0;
    this.PHASE_GRACE_MS = 5000;
    // Таймер хода игрока на Уровне Смертных: не сходил за PHASE_GRACE_MS —
    // за него ходит ИИ (симметрично правилу Кармы).
    this._mortalPlayerDeadline = 0;
    this.net = new NetClient(this);

    createStars();
    this.setupGodGames();
    this.setupPhantomGames();
    this.setupMortalGames();
    this.initPassSystem();
    this.bindUI();
    this.verifyGodViceroyBinding();
    this.renderAll();
    this.showMainMenu();
  }

  // ----------------------------------------------------------
  // Одиночный режим: 6 Игр Уровня Богов, по 4 фигуры с каждой
  // стороны, ИИ выключен.
  // ----------------------------------------------------------
  setupGodGames() {
    this.godGames = [1, 2, 3, 4, 5, 6].map(n => {
      // godId — стабильный id Бога (игра+лагерь+тип) для связи Бог↔Наместник
      const sideList = [
        { type: 'Q', color: 'b', owner: 'b', godId: godIdFor(n, 'b', 'Q') },
        { type: 'R', color: 'b', owner: 'b', godId: godIdFor(n, 'b', 'R') },
        { type: 'N', color: 'b', owner: 'b', godId: godIdFor(n, 'b', 'N') },
        { type: 'B', color: 'b', owner: 'b', godId: godIdFor(n, 'b', 'B') },
        { type: 'Q', color: 'w', owner: 'w', godId: godIdFor(n, 'w', 'Q') },
        { type: 'R', color: 'w', owner: 'w', godId: godIdFor(n, 'w', 'R') },
        { type: 'N', color: 'w', owner: 'w', godId: godIdFor(n, 'w', 'N') },
        { type: 'B', color: 'w', owner: 'w', godId: godIdFor(n, 'w', 'B') },
      ];
      const gg = new GodGame('g' + n, 'Игра ' + n, sideList);
      gg.aiEnabled = false;
      return gg;
    });
  }

  // ----------------------------------------------------------
  // Одиночный режим: Уровень Фантомных Миров (Карма) — 6 стандартных
  // шахматных партий 8x8. Каждый Бог привязан к 4 фигурам-карме.
  // ----------------------------------------------------------
  setupPhantomGames() {
    this.phantomGames = [1, 2, 3, 4, 5, 6].map(n => new PhantomGame(n));
    this.phantomSelected = null;
    this.phantomLegalMoves = [];
    this._phantomEls = null;
  }

  // ----------------------------------------------------------
  // Одиночный режим: Уровень Обычных Смертных — единая игра на
  // доске 72x72 с 48 королями-наместниками (по 24 за сторону).
  // ----------------------------------------------------------
  setupMortalGames() {
    this.mortalGame = new MortalGame();
    this.mortalSelected = null;
    this.mortalLegalMoves = [];
    this._mortalEls = null; // пересобрать доску при следующем рендере
  }

  // ----------------------------------------------------------
  // Проверка связи Бог↔Наместник: каждый из 48 Богов привязан РОВНО
  // к одному наместнику и каждый наместник РОВНО к одному Богу
  // (строго 1:1, без дублей в обе стороны). Проверяется и таблица
  // связи, и фактическая доска 72x72. Отдельно проверяется
  // соответствие лагерей: Чёрный Бог ↔ Чёрный наместник, Белый Бог ↔
  // Белый наместник (в обе стороны). Результат — в журнал.
  // ----------------------------------------------------------
  verifyGodViceroyBinding() {
    const table = validateGodViceroyBinding();
    const board = validateMortalBoardBinding(this.mortalGame);
    const camps = validateGodViceroyCamps(this.godGames, this.mortalGame);
    const problems = table.problems.concat(board.problems, camps.problems);
    if (problems.length === 0) {
      const s = camps.stats;
      this.addLog('Связь Бог↔Наместник: 48 Богов ↔ 48 наместников, строго 1:1 — проверено, дублей нет.', 'log-match');
      this.addLog('Лагеря: Чёрных Богов→Чёрным наместникам: ' + s.blackGodsToBlackViceroys +
        '/24 · Белых Богов→Белым наместникам: ' + s.whiteGodsToWhiteViceroys +
        '/24 · Чёрных наместников→Чёрным Богам: ' + s.blackViceroysToBlackGods +
        '/24 · Белых наместников→Белым Богам: ' + s.whiteViceroysToWhiteGods + '/24 — перекрёстных привязок нет.', 'log-match');
    } else {
      this.addLog('Связь Бог↔Наместник НАРУШЕНА: ' + problems.join('; '), 'log-capture');
    }
    return { ok: problems.length === 0, problems, camps };
  }

  // ----------------------------------------------------------
  // КАМЕРА Уровня Обычных Смертных (как в WC2/SC2): доска 72x72
  // больше экрана, поэтому её перемещают. Реализация НАМЕРЕННО
  // добавляющая: игровая логика, ходы и клики по фигурам не
  // изменяются. Перетаскивание ЛКМ по доске двигает «окно камеры»
  // (scrollLeft/scrollTop); короткий клик (без смещения > 6px) по-
  // прежнему выбирает фигуру — клик сразу после перетаскивания
  // гасится, чтобы выделение не срабатывало на движении. Зум:
  // кнопки +/−, «Вся доска» и Ctrl+колесо (CSS-переменная
  // --mortal-zoom). Тач-устройства используют нативную прокрутку.
  // ----------------------------------------------------------
  initMortalCamera() {
    const holder = document.getElementById('mortal-board-holder');
    if (!holder || holder._cameraInit) return;
    holder._cameraInit = true;

    let panning = false;        // идёт ли перетаскивание
    let justDragged = false;    // гасить ли ближайший клик (было перетаскивание)
    let startX = 0, startY = 0, lastX = 0, lastY = 0;
    let activePointer = null;   // pointerId активной мыши (иначе игнорируем движ)

    const onDown = (ev) => {
      // Только мышь и только ЛКМ; тач — нативная прокрутка, её не трогаем.
      if (ev.pointerType && ev.pointerType !== 'mouse') return;
      if (ev.button !== 0) return;
      // Начинаем перетаскивание только по самой доске (не по скроллбару).
      if (!ev.target || !ev.target.closest || !ev.target.closest('.chess-board')) return;
      justDragged = false;
      panning = false;
      startX = lastX = ev.clientX;
      startY = lastY = ev.clientY;
      activePointer = ev.pointerId;
    };

    const onMove = (ev) => {
      if (activePointer === null || ev.pointerId !== activePointer) return;
      const dx = ev.clientX - startX, dy = ev.clientY - startY;
      if (!panning) {
        // Порог 6px: пока курсор почти на месте — это ещё не перетаскивание.
        if (Math.abs(dx) + Math.abs(dy) < 6) return;
        panning = true;
        holder.classList.add('panning');
      }
      // «Камера» едет против курсора ( grab the world ): тянул вниз — поле вниз.
      holder.scrollLeft -= (ev.clientX - lastX);
      holder.scrollTop -= (ev.clientY - lastY);
      lastX = ev.clientX; lastY = ev.clientY;
    };

    const onUp = (ev) => {
      if (activePointer === null || ev.pointerId !== activePointer) return;
      if (panning) {
        justDragged = true;      // ближайший клик гасим в onClickCapture
        holder.classList.remove('panning');
      }
      activePointer = null;
      panning = false;
    };

    // Перехват клика в фазе capture: если это «хвост» перетаскивания —
    // не даём ему дойти до обработчика клетки (выделение не срабатывает).
    const onClickCapture = (ev) => {
      if (justDragged) {
        ev.stopPropagation();
        ev.preventDefault();
        justDragged = false;
      }
    };

    holder.addEventListener('pointerdown', onDown);
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
    holder.addEventListener('click', onClickCapture, true);

    // Ctrl+колесо — зум (обычное колесо — нативная прокрутка, его не трогаем).
    holder.addEventListener('wheel', (ev) => {
      if (!ev.ctrlKey) return;
      ev.preventDefault();
      const dir = ev.deltaY < 0 ? 1 : -1;
      this.mortalSetZoom(this.mortalZoom * (dir > 0 ? 1.15 : 1 / 1.15));
    }, { passive: false });

    // Кнопки панели камеры.
    const zin = document.getElementById('mortal-zoom-in');
    const zout = document.getElementById('mortal-zoom-out');
    const zfit = document.getElementById('mortal-zoom-fit');
    if (zin) zin.addEventListener('click', () => this.mortalSetZoom(this.mortalZoom * 1.25));
    if (zout) zout.addEventListener('click', () => this.mortalSetZoom(this.mortalZoom / 1.25));
    if (zfit) zfit.addEventListener('click', () => this.mortalFitBoard());

    this.mortalSetZoom(this.mortalZoom); // синхронизировать подпись зума
  }

  // Установить зум камеры (0.2..4) и обновить подпись. Зум — это CSS-
  // переменная --mortal-zoom; игровая логика о нём ничего не знает.
  mortalSetZoom(z) {
    z = Math.max(0.2, Math.min(4, z));
    this.mortalZoom = z;
    document.documentElement.style.setProperty('--mortal-zoom', String(z));
    const label = document.getElementById('mortal-zoom-label');
    if (label) label.textContent = Math.round(z * 100) + '%';
  }

  // «Вся доска»: уменьшить зум так, чтобы доска 72x72 целиком влезла
  // в окно камеры (но не увеличивать выше 100%).
  mortalFitBoard() {
    const holder = document.getElementById('mortal-board-holder');
    if (!holder) return;
    const base = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--mortal-base-cell')) || 16;
    // Доска 72x72 + колонка рангов слева (≈22px) — считаем по реальной
    // ширине рамки, иначе на телефоне правые колонки упирались в край.
    const frame = holder.querySelector('.board-frame');
    const frameExtra = frame ? Math.max(0, frame.offsetWidth - 72 * base) : 22;
    const boardPx = 72 * base + frameExtra;
    const availW = Math.max(100, holder.clientWidth - 16);
    const availH = Math.max(100, window.innerHeight * 0.72 - 16); // высота окна = max-height 72vh
    const z = Math.max(0.2, Math.min(1, Math.min(availW / boardPx, availH / boardPx)));
    this.mortalSetZoom(z);
  }

  // ----------------------------------------------------------
  // UI
  // ----------------------------------------------------------
  bindUI() {
    document.getElementById('btn-menu').addEventListener('click', () => this.showMainMenu());
    document.getElementById('btn-new').addEventListener('click', () => this.newGame());
    document.getElementById('btn-back-team').addEventListener('click', () => {
      if (this.net && (this.net.mortalDuel || this.net.phantomDuel)) this.net.exitMortalDuel();
    });
    document.getElementById('menu-classic').addEventListener('click', () => this.startFromMenu());
    document.getElementById('menu-bots').addEventListener('click', () => this.openBotChooser('mortal'));
    document.querySelectorAll('.bot-start').forEach(btn => {
      btn.addEventListener('click', () => this.openBotChooser(btn.getAttribute('data-level') || 'mortal'));
    });
    document.getElementById('bot-camp-w').addEventListener('click', () => {
      this._botCampPick = 'w';
      this._showBotLevelStep();
    });
    document.getElementById('bot-camp-b').addEventListener('click', () => {
      this._botCampPick = 'b';
      this._showBotLevelStep();
    });
    document.getElementById('bot-level-mortal').addEventListener('click', () => {
      if (this._botCampPick) this.startBotGame(this._botCampPick, 'mortal-only');
    });
    document.getElementById('bot-level-full').addEventListener('click', () => {
      if (this._botCampPick) this.startBotGame(this._botCampPick, 'all');
    });
    document.getElementById('bot-level-phantom').addEventListener('click', () => {
      if (this._botCampPick) this.startBotGame(this._botCampPick, 'phantom');
    });
    document.getElementById('bot-level-god').addEventListener('click', () => {
      if (this._botCampPick) this.startBotGame(this._botCampPick, 'god');
    });
    document.getElementById('bot-level-back').addEventListener('click', () => this.botBackToCamp());
    document.getElementById('bot-choose-cancel').addEventListener('click', () => this.closeBotChooser());
    document.getElementById('menu-network').addEventListener('click', () => { this.stopBotMode(); this.net.openLobby(); });
    document.getElementById('menu-rules').addEventListener('click', () => this.openRules());
    document.getElementById('rules-back').addEventListener('click', () => this.closeRules());
    document.getElementById('net-create').addEventListener('click', () => this.net.createLobby());
    document.getElementById('net-join').addEventListener('click', () => this.net.joinLobby());
    document.getElementById('net-fill-bots').addEventListener('click', () => this.net.fillBots());
    document.getElementById('net-start-game').addEventListener('click', () => this.net.startGame());
    document.getElementById('net-find-opponent').addEventListener('click', () => this.net.showOpponentView());
    document.getElementById('net-back-opp').addEventListener('click', () => this.net.backFromOpponent());
    const backToMenu = () => {
      this.net.stop();
      this.netMode = null;
      this.net.closeLobby();
    };
    document.getElementById('net-back').addEventListener('click', backToMenu);
    document.getElementById('net-back-room').addEventListener('click', backToMenu);
    const nickInput = document.getElementById('net-nick-input');
    if (nickInput && this.net.nick) nickInput.value = this.net.nick;
    const codeInput = document.getElementById('net-code-input');
    if (codeInput) codeInput.addEventListener('input', () => this.net.updateJoinBtn());
    this.initMortalCamera();
  }

  openRules() {
    document.getElementById('main-menu').classList.add('hidden');
    document.getElementById('game-container').classList.add('hidden');
    document.getElementById('rules-screen').classList.remove('hidden');
  }

  closeRules() {
    document.getElementById('rules-screen').classList.add('hidden');
    document.getElementById('main-menu').classList.remove('hidden');
  }

  showMainMenu() {
    document.getElementById('main-menu').classList.remove('hidden');
    document.getElementById('game-container').classList.add('hidden');
    document.getElementById('rules-screen').classList.add('hidden');
    document.getElementById('net-lobby').classList.add('hidden');
    document.getElementById('duel-roster').classList.add('hidden');
    if (this.net) this.net.stop();
    this.stopBotMode();
    this.closeBotChooser();
    this.netMode = null;
    this.duelGames = null;
    this.duelOver = null;
  }

  startFromMenu() {
    document.getElementById('main-menu').classList.add('hidden');
    document.getElementById('rules-screen').classList.add('hidden');
    document.getElementById('game-container').classList.remove('hidden');
    this.newGame();
  }

  // ----------------------------------------------------------
  // ИГРА С БОТАМИ: боты ведут лагерь-противника, игрок ходит своим лагерем.
  // Игрок выбирает лагерь (Белые/Чёрные) и уровень, на котором играет:
  // полная игра (все три уровня), только Карма или только Боги — остальные
  // уровни заморожены (боты их не водят, клики игрока заблокированы).
  // Ходы ботов — по таймеру (по одному на тик).
  // ----------------------------------------------------------
  openBotChooser(focus) {
    this._botFocus = focus || 'mortal';
    this._showBotCampStep();
    const el = document.getElementById('bot-choose');
    if (el) el.classList.remove('hidden');
  }

  closeBotChooser() {
    const el = document.getElementById('bot-choose');
    if (el) el.classList.add('hidden');
  }

  // Шаг 1 оверлея: выбор лагеря игрока.
  _showBotCampStep() {
    const campStep = document.getElementById('bot-camp-step');
    const lvlStep = document.getElementById('bot-level-step');
    if (campStep) campStep.classList.remove('hidden');
    if (lvlStep) lvlStep.classList.add('hidden');
    this._botCampPick = null;
  }

  // Шаг 2 оверлея: выбор уровня, на котором игрок будет играть.
  _showBotLevelStep() {
    const campStep = document.getElementById('bot-camp-step');
    const lvlStep = document.getElementById('bot-level-step');
    if (campStep) campStep.classList.add('hidden');
    if (lvlStep) lvlStep.classList.remove('hidden');
  }

  // Кнопка «Назад» на шаге выбора уровня — вернуться к выбору лагеря.
  botBackToCamp() {
    this._showBotCampStep();
  }

  startBotGame(camp, level) {
    this.closeBotChooser();
    this.stopBotMode();
    this.botMode = true;
    this.botCamp = camp;
    // level: 'mortal-only' (только Смертные) | 'phantom' (только Карма) |
    // 'god' (только Боги) | 'all' (полная игра, как раньше). Не задан — полная
    // игра (обратная совместимость со старым вызовом startBotGame(camp)).
    this.botFocusLevel = (level === 'phantom' || level === 'god' || level === 'mortal-only')
      ? level : 'all';
    this.netMode = null;
    if (this.net) this.net.stop();
    document.getElementById('main-menu').classList.add('hidden');
    document.getElementById('rules-screen').classList.add('hidden');
    document.getElementById('net-lobby').classList.add('hidden');
    document.getElementById('game-container').classList.remove('hidden');
    this.logs = [];
    this.passResetAll();
    this.phaseActive = false;
    this._phasePending = false;
    this._phasePlayerGame = null;
    this._phasePlayerDeadline = 0;
    this._mortalPlayerDeadline = 0;
    this.setupGodGames();
    this.setupPhantomGames();
    this.setupMortalGames();
    this.applyStartRolls();
    const campName = camp === 'w' ? 'Белых' : 'Чёрных';
    const lvlName = this.botFocusLevel === 'god' ? 'Уровне Богов'
      : this.botFocusLevel === 'phantom' ? 'Уровне Кармы (Фантомные миры)'
        : this.botFocusLevel === 'mortal-only' ? 'Уровне Обычных Смертных'
          : 'всех трёх уровней';
    this.addLog('🤖 Игра с ботами: вы за ' + campName + '. Боты ведут лагерь-противника — ' +
      (this.botFocusLevel === 'all'
        ? 'на всех трёх уровнях: Боги, Карма и Смертные.'
        : 'вы играете на ' + lvlName + ', остальные уровни боты доводят сами (цепочка 36 → 8 → 1 работает).'), 'log-rank');
    this.verifyGodViceroyBinding();
    this.renderAll();
    this._botTimer = setInterval(() => this.botTick(), 500);
    // Камера — к уровню, на котором игрок выбрал играть
    const secId = this.botFocusLevel === 'god' ? 'god-games-level'
      : this.botFocusLevel === 'phantom' ? 'phantom-level' : 'mortal-level';
    const sec = document.getElementById(secId);
    if (sec && sec.scrollIntoView) sec.scrollIntoView({ block: 'start' });
  }

  stopBotMode() {
    if (this._botTimer) { clearInterval(this._botTimer); this._botTimer = null; }
    this.botMode = false;
    this.botCamp = null;
    this.botFocusLevel = null;
  }

  // Уровень, на котором игрок ходит САМ (клик по доске разрешён).
  // 'all' или не задан — полная игра, кликать можно на всех уровнях;
  // иначе — только на выбранном. В не-бот-режиме кликает игрок везде.
  botPlayerLevel(level) {
    if (!this.botMode) return true;
    const f = this.botFocusLevel;
    if (!f || f === 'all') return true;
    // 'mortal' (имя уровня в кликах и botTick) и 'mortal-only' (значение из
    // меню выбора) — ОДИН и тот же уровень. Без сравнения их между собой
    // Уровень Обычных Смертных считался чужим: клики по своей доске 72x72
    // блокировались, а боты вели там ОБА лагеря вместо одного.
    const canon = (x) => (x === 'mortal-only' ? 'mortal' : x);
    return canon(f) === canon(level);
  }

  // Стороны, которые драйвер ботов водит на данном уровне.
  // На уровне игрока боты ведут только лагерь-противник — свой лагерь
  // ходит игрок. На ВСЕХ ОСТАЛЬНЫХ уровнях боты ведут ОБА лагеря:
  // если заморозить их, доска замирает и космическая цепочка
  // 36 ходов Смертных → 8 ходов Кармы → 1 ход Богов останавливается,
  // и на Уровнях Смертных и Богов не происходит никаких изменений.
  botDriverSides(level) {
    if (!this.botMode) return [];
    if (this.botPlayerLevel(level)) return [this.botSide()];
    return ['w', 'b'];
  }

  // Сторона бота — всегда противоположна лагерю игрока
  botSide() {
    return this.botCamp === 'w' ? 'b' : 'w';
  }

  // Тик ботов: КАЖДЫЙ уровень делает не больше одного хода за тик,
  // независимо от остальных. Раньше был один ход на весь тик с приоритетом
  // Смертные → Карма → Боги: как только Смертных начинали водить боты (игрок
  // выбрал другой уровень), они ходили каждый тик и Карма с Богами
  // голодали — партия на выбранных уровнях застывала.
  //
  // Игрок водит только свой выбранный уровень (и только свой лагерь);
  // остальные уровни боты доводят сами — ОБЕИМИ лагерями, иначе цепочка
  // 36/8/1 встанет и Уровни Смертных и Богов перестанут меняться.
  botTick() {
    if (!this.botMode || !this.botCamp) return;
    // Барьер фазы Кармы: пока открыта фаза 36→Карма и есть что доиграть —
    // Смертные и Боги стоят, Миры доходят. Ход Кармы делает только фаза.
    if (this.phaseActive || this._phasePending) {
      // Игрок не сходил за PHASE_GRACE_MS (5 с) — за него ходит ИИ и фаза
      // закрывается. Без этого доска висела бы, пока игрок думает.
      if (this.phaseActive && this._phasePlayerGame !== null &&
          Date.now() >= this._phasePlayerDeadline) {
        this.addLog('⏱ 5 с прошло — ИИ ходит за вас на Мире ' + this._phasePlayerGame + '.', 'log-rank');
        const pg = this.phantomGames.find((p) => p && p.gameNum === this._phasePlayerGame);
        this._phasePlayerGame = null;
        this._phasePlayerDeadline = 0;
        // Ходит именно botPhantomMove: _phantomAutoMove снова забронировал бы
        // эту же доску под клик игрока (бронь больше не зависит от формы вызова)
        // и вместо хода просто поставил бы её в ожидание.
        if (pg && pg.status === 'playing') {
          pg.engine.turn = this.botCamp;
          this.botPhantomMove(pg);
        }
        this._closePhase();
        this.renderAll();
        return;
      }
      this._drainPhase();
      if (this.phaseActive) { this.renderAll(); return; }
    }
    let moved = false;
    const mg = this.mortalGame;

    // ТАЙМЕР ХОДА ИГРОКА НА УРОВНЕ СМЕРТНЫХ: не сходил за PHASE_GRACE_MS (5 с)
    // — за него ходит ИИ. Симметрично правилу Кармы, чтобы доска не висела,
    // пока игрок думает («а чё зависла то игра на Смертных?..»).
    //
    // Таймер идёт ТОЛЬКО когда ход реально наш:
    //  • игрок играет на уровне Смертных (botPlayerLevel('mortal'));
    //  • очередь лагеря игрока;
    //  • боты этот лагерь НЕ водят (иначе ход уже делает ИИ — двойного хода
    //    не должно быть, ровно как с багом Кармы).
    //
    // Стоит ПОСЛЕ барьера фазы Кармы: пока фаза открыта, клик игрока по
    // Смертным заблокирован, и отсчёт его бы обманул — ИИ сходил бы за игрока,
    // которому физически нечего ходит.
    if (this.botPlayerLevel('mortal') && mg && mg.status === 'playing' &&
        mg.engine.turn === this.botCamp &&
        this.botDriverSides('mortal').indexOf(mg.engine.turn) < 0) {
      if (!this._mortalPlayerDeadline) {
        this._mortalPlayerDeadline = Date.now() + this.PHASE_GRACE_MS;
      } else if (Date.now() >= this._mortalPlayerDeadline) {
        this.addLog('⏱ 5 с прошло — ИИ ходит за вас на уровне Смертных.', 'log-rank');
        this._mortalPlayerDeadline = 0;
        moved = this.botMortalMove(mg) || moved;
        this.renderAll();
        return;
      }
    } else if (this._mortalPlayerDeadline) {
      this._mortalPlayerDeadline = 0; // ход уже не наш — отсчёт сбрасываем
    }

    if (mg && mg.status === 'playing' && this.botDriverSides('mortal').indexOf(mg.engine.turn) >= 0) moved = this.botMortalMove(mg) || moved;
    // УРОВЕНЬ КАРМЫ ВЕДЁТСЯ ТОЛЬКО ФАЗОЙ 36 → 1 — свободного прогона здесь
    // БОЛЬШЕ НЕТ вообще, ни в каком фокусе. Доски Кармы сходят строго по одному
    // ходу на каждые 36 ходов Смертных. Свободный прогон ломал это дважды:
    //  • с `break` он двигал ПЕРВУЮ попавшуюся доску каждый тик — «мир 1»
    //    набирал 308 ходов против 8 у остальных;
    //  • он же ходил сразу после открытия фазы и давал миру ВТОРОЙ ход за одну
    //    фазу, подменяя очередь лагеря игрока — отсюда «ваш ход» сразу на
    //    нескольких досках («почему я хожу сразу и за Мир 3 и за Мир 6»).
    // УРОВЕНЬ БОГОВ ВЕДЁТСЯ ТОЛЬКО ЦЕПОЧКОЙ 8 → 1, а не свободным прогоном.
    // Свободный прогон давал КАЖДОЙ доске Богов по одному ходу за тик, и
    // board 0 почти всегда выигрывал гонку (он первый в массиве) — в фокусе
    // Кармы доска «Игра 1» получала ~200 ходов, а «Игра 5» ни одного: Боги
    // сходили на одну-единственную доску. Теперь свободный прогон есть только
    // когда игрок сам играет на Уровне Богов (тогда боты двигают его доску,
    // пока он думает); на остальных уровнях доску Богов двигает её собственный
    // Фантомный мир — ровно один ход на каждые 8 ходов этого мира.
    if (this.botPlayerLevel('god')) {
      for (const gg of this.godGames) {
        if (gg && gg.status === 'playing' && this.botDriverSides('god').indexOf(gg.engine.turn) >= 0) { moved = this.botGodMove(gg) || moved; break; }
      }
    }
    if (moved) this.renderAll();
  }

  // Быстрый выбор хода бота на доске 72x72: raw-ходы БЕЗ фильтрации шаха
  // (на уровне Смертных правила шаха нет — makeMove валидирует getMovesRaw)
  // и оценка O(1) на ход. ChessAI.getBestMove здесь недопустимо дорог:
  // isKingInCheck + material — это полный обход доски (5184 клетки) на КАЖДЫЙ
  // кандидатный ход, на телефоне — секунды зависшего основного потока.
  botMortalPick(e, color) {
    let best = null, bestScore = -Infinity;
    for (let r = 0; r < e.size; r++) {
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (!p || p.color !== color) continue;
        for (const m of e.getMovesRaw(r, c)) {
          const cap = e.getPiece(m.row, m.col);
          let score = Math.random() * 1.5;
          if (cap) score += (PIECES[cap.type] ? PIECES[cap.type].value : 1) * 10;
          if (p.type === 'P') {
            const promoRow = ((p.color === 'w') !== e.flipped) ? 0 : e.size - 1;
            if (m.row === promoRow) score += 150;
            else score += (e.size - Math.abs(m.row - promoRow)) * 2;
          }
          score -= (Math.abs(m.row - e.size / 2) + Math.abs(m.col - e.size / 2)) * 0.05;
          if (score > bestScore) {
            bestScore = score;
            best = { fromRow: r, fromCol: c, toRow: m.row, toCol: m.col };
          }
        }
      }
    }
    return best;
  }

  // Ход бота на Уровне Смертных (+ цепочки: срубленный наместник →
  // падает его Бог; каждые 36 ходов → Карма).
  // Ходит тот, чья очередь (e.turn): на уровне игрока драйверу достаётся
  // только лагерь бота, на остальных уровнях — оба лагеря.
  botMortalMove(mg) {
    if (!this.breakDeadlock(mg, 'mortal', 'Смертные')) return false;
    const e = mg.engine;
    const mv = this.botMortalPick(e, e.turn);
    if (!mv) return false;
    const res = mg.makeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
    if (res && res.captured && res.captured.type === 'K' && res.captured.godId) {
      this.onViceroyCaptured(res.captured.owner);
    }
    if (mg.status === 'playing' && mg.moveCount > 0 && mg.moveCount % 36 === 0) this._phasePending = true;
    this._drainPhase();
    return true;
  }

  // Ход бота на Фантомном мире (+ цепочка: каждые 8 ходов → Боги).
  // Ходит тот, чья очередь (e.turn) — см. комментарий в botMortalMove.
  botPhantomMove(pg) {
    if (!this.breakDeadlock(pg, 'phantom', 'Фантомный мир ' + pg.gameNum)) return false;
    const mv = new ChessAI(pg.engine).getBestMove(pg.engine.turn);
    if (!mv) return false;
    const res = pg.makeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
    if (!res) return false;
    if (res.karmaDestroyed) this.onKarmaDestroyed(res.karmaDestroyed, pg.gameNum);
    if (pg.status === 'finished') {
      const winName = pg.winner === 'w' ? 'белые' : 'чёрные';
      this.addLog('[Фантомный мир ' + pg.gameNum + '] партия завершена! Победа: ' + winName, 'log-rank');
    }
    if (pg.status === 'playing' && pg.moveCount % 8 === 0) this.godAutoMove(pg.gameNum);
    return true;
  }

  // Ход бота на Уровне Богов (захват Бога сносит его Карму).
  // Ходит тот, чья очередь (e.turn) — см. комментарий в botMortalMove.
  botGodMove(gg) {
    if (!this.breakDeadlock(gg, 'god', 'Игра ' + gg.gameNum)) return false;
    const mv = new ChessAI(gg.engine).getBestMove(gg.engine.turn);
    if (!mv) return false;
    const res = gg.engine.executeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
    gg.moveCount++;
    if (res.captured) {
      this.addLog('[' + gg.name + '] бот срубил: ' + PIECES[res.captured.type].name + '!', 'log-capture');
      if (res.captured.godId) {
        const gameNum = parseInt(gg.name.replace(/\D/g, ''));
        this.onGodCapturedAtGodLevel(res.captured.godId, gameNum);
      }
    }
    gg.checkWinner();
    if (gg.status === 'finished') {
      const winName = gg.winner === 'w' ? 'белые' : 'чёрные';
      this.addLog('[' + gg.name + '] партия завершена! Победа: ' + winName, 'log-rank');
    }
    return true;
  }

  // ----------------------------------------------------------
  // Отрисовка
  // ----------------------------------------------------------
  renderAll() {
    this._karmaCounts = this.karmaCounts();
    this.renderGodGames();
    this.renderPhantom();
    this.renderMortal();
    this.renderDuelRoster();
    this.renderStatus();
    this.renderPassPanel();
    this.renderLog();
  }

  // ----------------------------------------------------------
  // ПОДСВЕТКА ЦЕПОЧКИ КАРМЫ
  // Цепочка Бога: сам Бог + его наместник (король кластера) + 5 фигур
  // свиты + 4 фигуры Кармы на Фантомной доске. Все несут godId.
  // Цвет — по числу ЖИВЫХ фигур Кармы этого Бога:
  //   4 → жёлтый, 3 → синий, 2 → белый, 1 → красный, 0 → подсветки нет.
  // ----------------------------------------------------------

  // godId → число живых фигур Кармы (0..4). Считается ОДИН раз за кадр
  // по 6 Фантомным доскам: обход на каждую клетку доски 72x72 был бы
  // слишком дорогим (5184 клетки × 384 фигуры). Все 48 Богов заранее
  // нулевые — тогда отсутствие Кармы это явный 0, а не «ключа нет».
  karmaCounts() {
    const map = {};
    if (typeof GOD_LIST !== 'undefined') for (const g of GOD_LIST) map[g.id] = 0;
    // В дуэли лагерёв Карма считается с синхронизированных дуэльных досок,
    // иначе — с одиночных
    const games = (this.netMode && this.net && this.net.campDuel) ? this.duelPhantomGames : this.phantomGames;
    if (!games) return map;
    for (const pg of games) {
      if (!pg) continue;
      const e = pg.engine;
      for (let r = 0; r < e.size; r++)
        for (let c = 0; c < e.size; c++) {
          const p = e.getPiece(r, c);
          if (p && p.godId) map[p.godId] = (map[p.godId] || 0) + 1;
        }
    }
    return map;
  }

  // CSS-класс подсветки по числу живых Карм (null — подсветки нет)
  karmaClassFor(count) {
    if (count >= 4) return 'karma-yellow';
    if (count === 3) return 'karma-blue';
    if (count === 2) return 'karma-white';
    if (count === 1) return 'karma-red';
    return null;
  }

  // Класс подсветки для КОНКРЕТНОЙ фигуры (null — без подсветки).
  // Правило видимости: цепочку видят те, кто к ней привязан — Бог,
  // Карма и 6 фигур смертного кластера. В одиночной игре весь космос
  // ведёт один игрок, значит видны все цепочки. В дуэли лагерёв доски
  // Кармы и Смертных синхронизируются — цепочки видны. В режиме А
  // (лобби Богов против команды Смертных) доска Кармы не передаётся,
  // поэтому числа Карм неизвестны — подсветка не рисуется.
  karmaClassForPiece(piece) {
    if (!piece || !piece.godId) return null;
    if (this.netMode && !(this.net && this.net.campDuel)) return null;
    const kc = this._karmaCounts || (this._karmaCounts = this.karmaCounts());
    return this.karmaClassFor(kc[piece.godId] || 0);
  }

  // Доски, которые сейчас показываем: дуэль или одиночные игры
  activeGames() {
    return this.netMode ? this.duelGames : this.godGames;
  }

  renderGodGames() {
    const container = document.getElementById('god-games-container');
    if (!container) return;
    const games = this.activeGames();
    if (!games) { container.innerHTML = ''; this._boardEls = null; return; }
    if (this.netMode) this.validateDuelSelection();
    // Числа Карм пересчитываются на каждый кадр: доски перерисовываются
    // и по одиночке (после хода), иначе подсветка «застыла» бы на старых
    // цифрах.
    this._karmaCounts = this.karmaCounts();

    // Доски создаются один раз на набор игр; дальше — точечное обновление
    // клеток (DOM-узлы стабильны: клики и выделение не теряются)
    if (!this._boardEls || this._boardEls.length !== games.length) {
      container.innerHTML = '';
      this._boardEls = games.map((gg, gi) => {
        const wrapper = document.createElement('div');
        wrapper.className = 'match-board-wrapper';
        const title = document.createElement('div');
        title.className = 'match-title';
        wrapper.appendChild(title);
        const holder = document.createElement('div');
        holder.className = 'match-board-holder';
        const cells = [];
        buildBoardFrame(holder, gg.engine.size, 'large', (board) => {
          for (let r = 0; r < gg.engine.size; r++) {
            for (let c = 0; c < gg.engine.size; c++) {
              const cell = document.createElement('div');
              cell.className = 'cell ' + ((r + c) % 2 === 0 ? 'light' : 'dark');
              cell.addEventListener('click', (ev) => { ev.stopPropagation(); this.onDuelCellClick(gi, r, c); });
              board.appendChild(cell);
              cells.push(cell);
            }
          }
        });
        wrapper.appendChild(holder);
        const status = document.createElement('div');
        status.className = 'match-status';
        wrapper.appendChild(status);
        container.appendChild(wrapper);
        return { title, cells, status, size: gg.engine.size };
      });
    }

    if (!this._godVicBinding) this._godVicBinding = buildGodViceroyBinding();
    games.forEach((gg, gi) => {
      const el = this._boardEls[gi];
      el.title.textContent = gg.name;
      const e = gg.engine;
      // Легальные ходы — Set вместо .find() на каждой клетке каждой доски
      const lmSet = new Set();
      for (const m of (this.legalMoves || [])) lmSet.add(m.row * el.size + m.col);
      for (let r = 0; r < el.size; r++) {
        for (let c = 0; c < el.size; c++) {
          const cell = el.cells[r * el.size + c];
          const piece = e.getPiece(r, c);
          let cls = (r + c) % 2 === 0 ? 'light' : 'dark';
          let text = '';
          let color = '';
          let title = '';
          if (piece) {
            text = PIECES[piece.type].symbol[piece.color];
            const owner = entityInfo(piece.owner);
            color = owner ? owner.color : (piece.color === 'w' ? '#ffffff' : '#a0a0ff');
            // Подсказка связи: Бог ↔ его наместник
            if (piece.godId) {
              const vic = this._godVicBinding.godToVic[piece.godId] || '?';
              title = 'Бог: ' + godLabel(piece.godId) + ' → наместник ' + vicLabel(vic);
            }
          }
          if (this.selected && this.selected.game === gi && this.selected.row === r && this.selected.col === c) cls += ' selected';
          const lm = lmSet.has(r * el.size + c);
          if (lm) cls += piece ? ' legal-capture' : ' legal-move';
          // Подсветка цепочки Кармы: цвет — по числу живых фигур Кармы
          const kcls = this.karmaClassForPiece(piece);
          if (kcls) cls += ' ' + kcls;
          // Поклеточная дифферизация: DOM трогаем только при реальном изменении.
          // Раньше здесь шло 5 безусловных записей на каждую из 384 клеток
          // (className/textContent/color/textShadow/title) на каждый кадр —
          // на iPhone это главный источник лагов после досок Смертных.
          const newCls = 'cell ' + cls;
          if (cell._dCls !== newCls) { cell.className = newCls; cell._dCls = newCls; }
          if (cell._dTxt !== text) { cell.textContent = text; cell._dTxt = text; }
          if (cell._dCol !== color) { cell.style.color = color; cell._dCol = color; }
          const ts = color ? '0 0 8px ' + color : '';
          if (cell._dTs !== ts) { cell.style.textShadow = ts; cell._dTs = ts; }
          if (cell._dTt !== title) { cell.title = title; cell._dTt = title; }
          if (this.netMode) {
            // Ходить можно только своей фигурой, когда очередь её лагеря
            const mine = piece && piece.owner === this.myDuelOwner() &&
              gg.status === 'playing' && e.turn === piece.color;
            const interactive = !!(mine || lm);
            if (cell._dRole !== interactive) {
              if (interactive) {
                cell.setAttribute('role', 'button');
                cell.setAttribute('tabindex', '0');
              } else {
                cell.removeAttribute('role');
                cell.removeAttribute('tabindex');
              }
              cell._dRole = interactive;
            }
          }
        }
      }
      const b = e.countPieces('b');
      const w = e.countPieces('w');
      if (gg.status === 'finished') {
        const winName = gg.winner === 'w' ? 'белые' : 'чёрные';
        el.status.textContent = 'Завершена · победа: ' + winName + ' · Чёрные ' + b + ' — Белые ' + w;
        el.status.style.color = '#ffd700';
      } else if (this.netMode) {
        const mineTurn = e.turn === this.myDuelColor();
        el.status.textContent = 'Ход ' + gg.moveCount + ' · ходят ' + (e.turn === 'w' ? 'белые' : 'чёрные') +
          (mineTurn ? ' (ваш лагерь)' : ' (соперник)') + ' · Чёрные ' + b + ' — Белые ' + w;
        el.status.style.color = mineTurn ? '#00ff88' : '';
      } else {
        el.status.textContent = 'Ход ' + gg.moveCount + ' · Чёрные ' + b + ' — Белые ' + w +
          ' · ходят ' + (e.turn === 'w' ? 'белые' : 'чёрные');
        el.status.style.color = '';
      }
    });
  }

  // ----------------------------------------------------------
  // Уровень Фантомных Миров (Карма): 6 стандартных шахматных партий.
  // Доски создаются один раз, дальше — точечное обновление клеток.
  // ----------------------------------------------------------
  renderPhantom() {
    const section = document.getElementById('phantom-level');
    const container = document.getElementById('phantom-games-container');
    if (!container) return;
    // Сетевой режим: доски Кармы показываем только в дуэли лагерёв (они
    // синхронизируются снимком); в режиме А уровень Кармы скрыт.
    const duel = this.netMode && this.net && this.net.campDuel && this.duelPhantomGames;
    if (this.netMode && !duel) {
      if (section) section.classList.add('hidden');
      return;
    }
    if (section) section.classList.remove('hidden');

    const games = duel ? this.duelPhantomGames : this.phantomGames;
    if (!games || !games.length) { container.innerHTML = ''; this._phantomEls = null; return; }
    this._karmaCounts = this.karmaCounts();
    if (duel) this.validatePhantomSelection();

    // Доски создаются один раз
    if (!this._phantomEls || this._phantomEls.length !== games.length) {
      container.innerHTML = '';
      this._phantomEls = games.map((pg, gi) => {
        const wrapper = document.createElement('div');
        wrapper.className = 'match-board-wrapper';
        const title = document.createElement('div');
        title.className = 'match-title';
        wrapper.appendChild(title);
        const holder = document.createElement('div');
        holder.className = 'match-board-holder';
        const cells = [];
        buildBoardFrame(holder, pg.engine.size, 'large', (board) => {
          for (let r = 0; r < pg.engine.size; r++) {
            for (let c = 0; c < pg.engine.size; c++) {
              const cell = document.createElement('div');
              cell.className = 'cell ' + ((r + c) % 2 === 0 ? 'light' : 'dark');
              cell.addEventListener('click', (ev) => { ev.stopPropagation(); this.onPhantomCellClick(gi, r, c); });
              board.appendChild(cell);
              cells.push(cell);
            }
          }
        });
        wrapper.appendChild(holder);
        const status = document.createElement('div');
        status.className = 'match-status';
        wrapper.appendChild(status);
        container.appendChild(wrapper);
        return { title, cells, status, size: pg.engine.size };
      });
    }

    games.forEach((pg, gi) => {
      const el = this._phantomEls[gi];
      el.title.textContent = pg.name;
      const e = pg.engine;
      // Легальные ходы — Set вместо .find() на каждой клетке каждой доски
      const lmSet = new Set();
      for (const m of (this.phantomLegalMoves || [])) lmSet.add(m.row * el.size + m.col);
      for (let r = 0; r < el.size; r++) {
        for (let c = 0; c < el.size; c++) {
          const cell = el.cells[r * el.size + c];
          const piece = e.getPiece(r, c);
          let cls = (r + c) % 2 === 0 ? 'light' : 'dark';
          let text = '';
          let color = '';
          let title = '';
          if (piece) {
            text = PIECES[piece.type].symbol[piece.color];
            color = piece.color === 'w' ? '#ffffff' : '#a0a0ff';
            // Подсказка кармы: какая фигура какому Богу принадлежит.
            // Число фигур кармы берём из уже посчитанных _karmaCounts (один
            // проход по 6 доскам за кадр) вместо pg.countKarma() — тот делал
            // полный обход доски 8x8 на КАЖДУЮ фигуру (96 обходов за кадр).
            if (piece.godId) {
              const god = godLabel(piece.godId);
              const karmaCount = (this._karmaCounts && this._karmaCounts[piece.godId]) || 0;
              title = 'Карма Бога «' + god + '» · фигур кармы: ' + karmaCount + '/4';
            }
          }
          if (this.phantomSelected && this.phantomSelected.game === gi && this.phantomSelected.row === r && this.phantomSelected.col === c) cls += ' selected';
          const lm = lmSet.has(r * el.size + c);
          if (lm) cls += piece ? ' legal-capture' : ' legal-move';
          // Подсветка цепочки Кармы: цвет — по числу живых фигур Кармы
          const kcls = this.karmaClassForPiece(piece);
          if (kcls) cls += ' ' + kcls;
          // Поклеточная дифферизация: DOM трогаем только при реальном изменении.
          const newCls = 'cell ' + cls;
          if (cell._dCls !== newCls) { cell.className = newCls; cell._dCls = newCls; }
          if (cell._dTxt !== text) { cell.textContent = text; cell._dTxt = text; }
          if (cell._dCol !== color) { cell.style.color = color; cell._dCol = color; }
          const ts = color ? '0 0 8px ' + color : '';
          if (cell._dTs !== ts) { cell.style.textShadow = ts; cell._dTs = ts; }
          if (cell._dTt !== title) { cell.title = title; cell._dTt = title; }
          if (duel) {
            // Ходить можно только своей фигурой (ctl), когда очередь её лагеря
            const mine = piece && (piece.ctl || piece.owner) === this.myDuelOwner('phantom') &&
              pg.status === 'playing' && e.turn === piece.color;
            const interactive = !!(mine || lm);
            if (cell._dRole !== interactive) {
              if (interactive) {
                cell.setAttribute('role', 'button');
                cell.setAttribute('tabindex', '0');
              } else {
                cell.removeAttribute('role');
                cell.removeAttribute('tabindex');
              }
              cell._dRole = interactive;
            }
          }
        }
      }
      const b = e.countPieces('b');
      const w = e.countPieces('w');
      if (pg.status === 'finished') {
        const winName = pg.winner === 'w' ? 'белые' : 'чёрные';
        el.status.textContent = 'Завершена · победа: ' + winName + ' · Чёрные ' + b + ' — Белые ' + w;
        el.status.style.color = '#ffd700';
      } else if (duel) {
        const mineTurn = e.turn === this.myDuelColor();
        el.status.textContent = 'Ход ' + pg.moveCount + ' · ходят ' + (e.turn === 'w' ? 'белые' : 'чёрные') +
          (mineTurn ? ' (ваш лагерь)' : ' (соперник)') + ' · Чёрные ' + b + ' — Белые ' + w;
        el.status.style.color = mineTurn ? '#00ff88' : '';
      } else {
        el.status.textContent = 'Ход ' + pg.moveCount + ' · Чёрные ' + b + ' — Белые ' + w +
          ' · ходят ' + (e.turn === 'w' ? 'белые' : 'чёрные') +
          ' · до хода Богов: ' + (8 - (pg.moveCount % 8));
        el.status.style.color = '';
      }
    });
  }

  // ----------------------------------------------------------
  // Клик по доске Уровня Фантомных Миров: выбрать фигуру и сходить.
  // При срублении всей Кармы Бога — Бог падает, наместник падает,
  // свита понижается.
  // ----------------------------------------------------------
  onPhantomCellClick(gi, row, col) {
    // Дуэль лагерёв: ход шлётся намерением симулятору (уровень 'phantom')
    if (this.netMode) {
      if (this.duelOver || !this.duelPhantomGames) return;
      const dpg = this.duelPhantomGames[gi];
      if (!dpg || dpg.status !== 'playing') {
        this.phantomSelected = null; this.phantomLegalMoves = [];
        this.renderPhantom(); return;
      }
      const de = dpg.engine;
      const myOwner = this.myDuelOwner('phantom');
      const dp = de.getPiece(row, col);
      if (this.phantomSelected && this.phantomSelected.game === gi) {
        const move = this.phantomLegalMoves.find(m => m.row === row && m.col === col);
        if (move) {
          this.net.sendIntent({ level: 'phantom', fromRow: this.phantomSelected.row, fromCol: this.phantomSelected.col, toRow: row, toCol: col });
          this.phantomSelected = null; this.phantomLegalMoves = [];
          this.renderPhantom();
          return;
        }
      }
      // Ходить можно только своей фигурой (ctl) и только в очередь её лагеря.
      // Тур «Пасс/Хочу ходить»: клик разрешён только победителю ролла.
      if (dp && (dp.ctl || dp.owner) === myOwner && de.turn === dp.color) {
        if (!this.passAllowsClick('phantom', gi, myOwner)) { this.phantomSelected = null; this.phantomLegalMoves = []; this.renderPhantom(); return; }
        this.phantomSelected = { game: gi, row, col };
        this.phantomLegalMoves = dpg.getLegalMoves(row, col);
        this.renderPhantom();
        return;
      }
      this.phantomSelected = null; this.phantomLegalMoves = [];
      this.renderPhantom();
      return;
    }
    if (!this.phantomGames) return;
    const pg = this.phantomGames[gi];
    if (!pg || pg.status !== 'playing') {
      this.phantomSelected = null; this.phantomLegalMoves = [];
      this.renderPhantom(); return;
    }
    // Тупик «фигуры есть, ходов нет» разбирается и по клику игрока: в одиночной
    // партии за оба лагеря боты не ходят, и без этой проверки доска вставала бы.
    if (this.breakDeadlock(pg, 'phantom', 'Фантомный мир ' + pg.gameNum)) this.renderPhantom();
    if (pg.status !== 'playing') { this.phantomSelected = null; this.phantomLegalMoves = []; this.renderPhantom(); return; }
    const e = pg.engine;
    // Игра с ботами: игрок ходит только на своём выбранном уровне
    if (this.botMode && !this.botPlayerLevel('phantom')) {
      this.phantomSelected = null; this.phantomLegalMoves = [];
      this.renderPhantom(); return;
    }
    // Игра с ботами: игрок ходит своим лагерем и только в свою очередь
    if (this.botMode && e.turn !== this.botCamp) {
      this.phantomSelected = null; this.phantomLegalMoves = [];
      this.renderPhantom(); return;
    }
    // Во время фазы 36→Карма игрок ходит РОВНО НА ОДНОЙ доске — той, которую
    // выбрала кость (_phasePlayerGame). Остальные его доски в этой фазе водит
    // ИИ, иначе игрок был бы обязан сходить на каждом мире, где выпал его
    // лагерь («а почему я хожу сразу и за Мир 3 и за Мир 6»).
    if (this.botMode && this.phaseActive && this._phasePlayerGame !== null &&
        pg.gameNum !== this._phasePlayerGame) {
      this.phantomSelected = null; this.phantomLegalMoves = [];
      this.renderPhantom(); return;
    }
    const piece = e.getPiece(row, col);

    // Есть выбранная фигура — пробуем сделать ход
    if (this.phantomSelected && this.phantomSelected.game === gi) {
      const move = this.phantomLegalMoves.find(m => m.row === row && m.col === col);
      if (move) {
        const res = pg.makeMove(this.phantomSelected.row, this.phantomSelected.col, row, col);
        this.phantomSelected = null;
        this.phantomLegalMoves = [];
        if (res) {
          if (res.castled) {
            this.addLog('[Фантомный мир ' + pg.gameNum + '] Рокировка! Король и ладья изменились местами.', 'log-rank');
          }
          if (res.captured) {
            this.addLog('[Фантомный мир ' + pg.gameNum + '] срублено: ' + PIECES[res.captured.type].name + '!', 'log-capture');
          }
          if (res.promoted) {
            this.addLog('[Фантомный мир ' + pg.gameNum + '] Превращение пешки в Ферзя!', 'log-rank');
          }
          // Карма снесена → Бог падает → наместник падает → свита понижается
          if (res.karmaDestroyed) {
            this.onKarmaDestroyed(res.karmaDestroyed, pg.gameNum);
          }
          if (pg.status === 'finished') {
            const winName = pg.winner === 'w' ? 'белые' : 'чёрные';
            this.addLog('[Фантомный мир ' + pg.gameNum + '] партия завершена! Победа: ' + winName, 'log-rank');
          }
          // Каждые 8 ходов Фантомного мира → 1 ход на Уровне Богов
          if (pg.status === 'playing' && pg.moveCount % 8 === 0) {
            this.godAutoMove(pg.gameNum);
          }
        }
        // Ход игрока на Карме может закрыть открытую фазу 36→Карма
        this._afterPhantomPlayerMove();
        this.renderPhantom();
        this.renderGodGames();
        this.renderMortal();
        this.renderStatus();
        this.renderLog();
        return;
      }
    }

    // Выбор своей фигуры (только в очередь её лагеря)
    if (piece && piece.color === e.turn) {
      this.phantomSelected = { game: gi, row, col };
      this.phantomLegalMoves = pg.getLegalMoves(row, col);
      this.renderPhantom();
      return;
    }

    // Клик мимо — снять выделение
    this.phantomSelected = null;
    this.phantomLegalMoves = [];
    this.renderPhantom();
  }

  // ----------------------------------------------------------
  // Убрать фигуру Бога с доски Уровня Богов (в дуэли — доска дуэли)
  // и зафиксировать итог партии. Возвращает true, если Бог найден
  // и снят. Общий шаг для всех путей падения Бога (Карма снесена,
  // захват Бога, срублен наместник).
  // ----------------------------------------------------------
  removeGodPiece(godId, gameNum) {
    const gg = (this.netMode ? this.duelGames : this.godGames)[gameNum - 1];
    if (!gg || gg.status !== 'playing') return false;
    const e = gg.engine;
    let removed = false;
    for (let r = 0; r < e.size && !removed; r++)
      for (let c = 0; c < e.size && !removed; c++) {
        const p = e.getPiece(r, c);
        if (p && p.godId === godId) {
          e.setPiece(r, c, null);
          removed = true;
          this.addLog('[Игра ' + gameNum + '] Бог «' + godLabel(godId) + '» удалён с доски Уровня Богов!', 'log-capture');
        }
      }
    if (removed) {
      gg.checkWinner();
      if (gg.status === 'finished') {
        const winName = gg.winner === 'w' ? 'белые' : 'чёрные';
        this.addLog('[Игра ' + gameNum + '] партия завершена! Победа: ' + winName, 'log-rank');
      }
    }
    return removed;
  }

  // ----------------------------------------------------------
  // Карма снесена: Бог падает → наместник падает → свита понижается.
  // godId — id павшего Бога, gameNum — номер Фантомного мира.
  // ----------------------------------------------------------
  onKarmaDestroyed(godId, gameNum) {
    const god = GOD_BY_ID[godId];
    if (!god) return;
    this.addLog('⚡ Карма Бога «' + godLabel(godId) + '» снесена полностью! Бог падает!', 'log-rank');

    // 1. Убираем фигуру Бога с доски Уровня Богов (в дуэли — доска дуэли)
    this.removeGodPiece(godId, gameNum);

    // 2. Убираем наместника (короля) с доски Уровня Смертных + понижаем свиту
    this.fallViceroy(godId);

    // 3. Убираем карму Бога с доски соответствующего Фантомного мира
    // (если Бог пал на Уровне Богов — его карта тоже исчезает)
    // Это нужно при обратном порядке: Бог пал → карта убирается
  }

  // ----------------------------------------------------------
  // Бог пал → его наместник (король) убирается с доски Уровня
  // Смертных, а его свита (5 фигур) понижается на одну ступень.
  // Вызывается при Падении Бога: и когда сносят карму, и когда
  // Бога срубили напрямую на Уровне Богов.
  // ----------------------------------------------------------
  fallViceroy(godId) {
    const mg = this.netMode ? this.duelMortalGame : this.mortalGame;
    if (!mg || mg.status !== 'playing') return;
    const binding = buildGodViceroyBinding();
    const vicOwner = binding.godToVic[godId];
    if (!vicOwner) return;
    const e = mg.engine;
    let vicFound = false;
    for (let r = 0; r < e.size && !vicFound; r++)
      for (let c = 0; c < e.size && !vicFound; c++) {
        const p = e.getPiece(r, c);
        if (p && p.type === 'K' && p.owner === vicOwner) {
          e.setPiece(r, c, null);
          vicFound = true;
          this.addLog('[Смертные] наместник ' + vicLabel(vicOwner) + ' пал (Бог «' + godLabel(godId) + '» повержен)!', 'log-capture');
        }
      }
    if (vicFound) {
      const demoted = mg.demoteCluster(vicOwner);
      if (demoted && demoted.length) {
        const names = demoted.map(d => PIECES[d.from].name + '→' + PIECES[d.to].name).join(', ');
        this.addLog('[Смертные] свита наместника ' + vicLabel(vicOwner) + ' понижена: ' + names, 'log-rank');
      }
      mg.checkMortalWinner();
      if (mg.status === 'finished') {
        const winName = mg.winner === 'w' ? 'белые' : 'чёрные';
        this.addLog('[Смертные] партия завершена! Победа: ' + winName, 'log-rank');
      }
    }
  }

  // ----------------------------------------------------------
  // Бог пал на Уровне Богов → его наместник падает на Уровне
  // Смертных (король убирается, свита понижается), а его карта
  // убирается с Фантомного мира.
  // Вызывается при захвате фигуры Бога на доске Уровня Богов.
  // ----------------------------------------------------------
  onGodCapturedAtGodLevel(godId, gameNum) {
    // Наместник падает всегда, независимо от состояния Фантомного мира
    this.fallViceroy(godId);
    const games = this.netMode ? this.duelPhantomGames : this.phantomGames;
    const pg = games && games[gameNum - 1];
    if (!pg || pg.status !== 'playing') return;
    const removed = pg.removeKarma(godId);
    if (removed > 0) {
      this.addLog('[Фантомный мир ' + gameNum + '] Бог «' + godLabel(godId) + '» пал — его карта (' + removed + ' фигур) убрана с доски!', 'log-capture');
      // Вдруг снятие кармы истребило лагерь на доске — фиксируем победу
      pg.checkPhantomWinner();
    }
  }

  // ----------------------------------------------------------
  // ОБРАТНАЯ ЦЕПОЧКА: наместник (король кластера) срубочен на Уровне
  // Смертных → его Бог лишается Божественного Покровительства и ПАДАЕТ:
  //   • фигура Бога убирается с доски Уровня Богов;
  //   • его карта (4 фигуры) убирается с доски соответствующего
  //     Фантомного мира.
  // Свиту при этом НЕ понижаем — она уже понижена в MortalGame.makeMove
  // (tamestnik пал → demoteCluster). Вызывается со всех мест хода на
  // доске Смертных: клик игрока, боты, дуэли (намерения и симулятор).
  // ----------------------------------------------------------
  onViceroyCaptured(vicOwner) {
    const binding = buildGodViceroyBinding();
    const godId = binding.vicToGod[vicOwner];
    if (!godId) return;
    this.addLog('👑 Наместник ' + vicLabel(vicOwner) + ' срублен! Бог «' + godLabel(godId) +
      '» лишается Покровительства и падает!', 'log-rank');

    // 1. Бог убирается с доски Уровня Богов
    const god = GOD_BY_ID[godId];
    const gameNum = god ? god.game : null;
    if (gameNum) this.removeGodPiece(godId, gameNum);

    // 2. Его карта убирается с доски соответствующего Фантомного мира
    if (gameNum) {
      const games = this.netMode ? this.duelPhantomGames : this.phantomGames;
      const pg = games && games[gameNum - 1];
      if (pg && pg.status === 'playing') {
        const removed = pg.removeKarma(godId);
        if (removed > 0) {
          this.addLog('[Фантомный мир ' + gameNum + '] Бог «' + godLabel(godId) +
            '» пал — его карта (' + removed + ' фигур) убрана с доски!', 'log-capture');
          pg.checkPhantomWinner();
        }
      }
    }
  }

  // ----------------------------------------------------------
  // ТАЙМИНГИ И РОЛЛ (Уровень Смертных → Фантомные Миры → Боги):
  //   • каждые 36 ходов Смертных — на КАЖДОЙ из 6 Фантомных досок
  //     делает ход 1 фигура (сторона выбирается РОЛЛОМ);
  //   • каждые 8 ходов Фантомного мира — 1 ход на его Уровне Богов
  //     (сторона тоже выбирается РОЛЛОМ).
  // Ролл: обе стороны, которые МОГУТ ходить, бросают кость 1..6;
  // у кого больше — тот и ходит (при равенстве переброс). Ход
  // выбирает ChessAI. Если ходить может только одна сторона — она
  // и ходит без ролла.
  // ----------------------------------------------------------
  rollDice() {
    return rollDice(); // глобальный бросок кости 1..6 (engine.js)
  }

  // Клетка в шахматной нотации: row 0 = ранг 8, col 0 = файл 'a'
  sqName(row, col) {
    return String.fromCharCode(97 + col) + (8 - row);
  }

  // ----------------------------------------------------------
  // ПРАВИЛО МЁРТВОЙ ДОСКИ (тупик «фигуры есть, ходов нет»).
  //
  // Баг: у стороны в очереди ФИГУРЫ ЕСТЬ, но ни одна не может сходить — все
  // заперты соседями (на доске 72x72 кластера сомкнуты почти вплотную).
  // checkWinner смотрит только на полное истребление (countPieces === 0),
  // поэтому партия НЕ завершалась и доска вставала намертво: боты не ходили
  // (pick === null), игрок не мог ходить, цепочка 36/8/1 останавливалась.
  // Замер: 34 тупика из 40 партий Смертных, 4 из 12 партий Кармы.
  //
  // Правило разбирает тупик ВЗАИМНО: снимаются фигуры-блокеры противника
  // И по одной фигуре застрявшей стороны — так же, как уже работает
  // «Правило 5 ходов» (enforceFiveMoveRule) в движке. Если за 12 попыток
  // ход так и не появился, партия завершается победой той стороны, что может ходить.
  //
  // level: 'mortal' | 'phantom' | 'god'. Возвращает true, если сторона может ходить.
  // ----------------------------------------------------------
  boardMovesOf(g, level, r, c) {
    if (level === 'phantom') return g.getLegalMoves(r, c);
    if (level === 'god') return g.engine.getMoves(r, c);
    return g.engine.getMovesRaw(r, c);
  }

  // Может ли сторона в очереди сходить хотя бы одной фигурой
  sideCanMove(g, level) {
    if (!g) return true;
    const e = g.engine;
    // ВАЖНО: статус партии лежит на ИГРЕ (g.status), а не на доске (g.engine) —
    // g.engine это поле 72x72/8x8 без поля status, и проверка e.status !== 'playing'
    // всегда давала true, из-за чего тупик никогда не обнаруживался.
    if (g.status !== 'playing' || !e) return true;
    if (e.countPieces(e.turn) === 0) return true; // истребление — это не тупик
    for (let r = 0; r < e.size; r++) {
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (!p || p.color !== e.turn) continue;
        if (this.boardMovesOf(g, level, r, c).length) return true;
      }
    }
    return false;
  }

  // Снять одну фигуру стороны color (prefer — конкретная клетка)
  _dropPiece(g, color, at) {
    const e = g.engine;
    if (at) { e.setPiece(at.r, at.c, null); return at; }
    for (let r = 0; r < e.size; r++)
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (p && p.color === color) { e.setPiece(r, c, null); return { r, c, p }; }
      }
    return null;
  }

  breakDeadlock(g, level, label) {
    if (!g || g.status !== 'playing') return true;
    const e = g.engine;
    const nm = (c) => (c === 'w' ? 'белые' : 'чёрные');
    // Полное истребление лагеря — это не тупик, а победа. Проверять обязательно:
    // само правило снимает фигуры и может снять лагерь целиком, а checkWinner
    // в движке вызывается только из makeMove, не из setPiece.
    const finishIfWiped = () => {
      const wc = e.countPieces('w'), bc = e.countPieces('b');
      if (wc === 0 || bc === 0) {
        g.status = 'finished';
        g.winner = wc === 0 ? 'b' : 'w';
        this.addLog('🏁 ' + label + ': лагерь ' + nm(wc === 0 ? 'w' : 'b') +
          ' истреблён — партия завершена. Победа: ' + nm(g.winner) + '.', 'log-rank');
        return true;
      }
      return false;
    };
    if (finishIfWiped()) return false;
    if (this.sideCanMove(g, level)) return true;
    const color = e.turn;
    const other = color === 'w' ? 'b' : 'w';
    const nearEnemy = (r, c) => {
      for (let dr = -1; dr <= 1; dr++) {
        for (let dc = -1; dc <= 1; dc++) {
          if (!dr && !dc) continue;
          const rr = r + dr, cc = c + dc;
          if (rr < 0 || cc < 0 || rr >= e.size || cc >= e.size) continue;
          const q = e.getPiece(rr, cc);
          if (q && q.color === other) return { r: rr, c: cc, p: q };
        }
      }
      return null;
    };
    let removed = 0;
    for (let attempt = 0; attempt < 12 && !this.sideCanMove(g, level); attempt++) {
      // Застрявшие фигуры стороны в очереди
      const stuck = [];
      for (let r = 0; r < e.size; r++)
        for (let c = 0; c < e.size; c++) {
          const p = e.getPiece(r, c);
          if (p && p.color === color && !this.boardMovesOf(g, level, r, c).length) stuck.push({ r, c, p });
        }
      if (!stuck.length) break;
      // Взаимно: блокеры противника (до 2) + одна застрявшая фигура
      const seen = {};
      let blocked = 0;
      for (const s of stuck) {
        const b = nearEnemy(s.r, s.c);
        if (b && !seen[b.r + ':' + b.c] && blocked < 2) {
          seen[b.r + ':' + b.c] = true;
          e.setPiece(b.r, b.c, null);
          removed++;
          blocked++;
        }
      }
      const victim = stuck[Math.floor(Math.random() * stuck.length)];
      e.setPiece(victim.r, victim.c, null);
      removed++;
      this.addLog('🪦 ' + label + ': тупик — у ' + nm(color) + ' нет ходов. ' +
        'Взаимно снято фигур: ' + removed + ' (' + PIECES[victim.p.type].name + ' ' +
        nm(color) + ' ' + this.sqName(victim.r, victim.c) + ').', 'log-match');
    }
    // Проверка истребления — ДО ветки «тупик разобран»: правило снимает фигуры
    // и могло снять лагерь целиком, даже если противнику теперь есть чем ходить.
    if (finishIfWiped()) return false;
    if (this.sideCanMove(g, level)) {
      this.addLog('▶ ' + label + ': тупик разобран, ход за ' + nm(color) + '.', 'log-rank');
      return true;
    }
    // Ход так и не появился — партия завершается: кто не может ходить, тот проиграл
    g.status = 'finished';
    g.winner = other;
    this.addLog('🏁 ' + label + ': у ' + nm(color) + ' нет ни одного хода — партия завершена. ' +
      'Победа: ' + nm(other) + '.', 'log-rank');
    return false;
  }

  // Ролл между сторонами, которые могут ходить. sides — массив 'w'/'b'.
  // Возвращает { chosen, text } — победителя и текст для журнала.
  rollBetween(sides) {
    const name = (c) => (c === 'w' ? 'белые' : 'чёрные');
    if (sides.length === 1) {
      return { chosen: sides[0], text: 'ходит ' + name(sides[0]) + ' (соперник не может ходить)' };
    }
    let rw, rb;
    do { rw = this.rollDice(); rb = this.rollDice(); } while (rw === rb);
    const chosen = rw > rb ? 'w' : 'b';
    return {
      chosen,
      text: '🎲 ролл: белые ' + rw + ' — чёрные ' + rb + ' → ходят ' + name(chosen),
    };
  }

  // Стороны, у которых есть хотя бы один ход на доске phantom-движка
  phantomMovableSides(pg) {
    const e = pg.engine;
    const sides = [];
    for (const color of ['w', 'b']) {
      let has = false;
      for (let r = 0; r < e.size && !has; r++)
        for (let c = 0; c < e.size && !has; c++) {
          const p = e.getPiece(r, c);
          if (p && p.color === color && pg.getLegalMoves(r, c).length > 0) has = true;
        }
      if (has) sides.push(color);
    }
    return sides;
  }

  // Стороны, у которых есть хотя бы один ход на доске Уровня Богов
  godMovableSides(gg) {
    const e = gg.engine;
    const sides = [];
    for (const color of ['w', 'b']) {
      if (e.getAllLegalMoves(color).length > 0) sides.push(color);
    }
    return sides;
  }

  // 36 ходов Смертных → по одному ходу в КАЖДОМ из 6 Фантомных Миров.
  // Фаза ЗАКРЫТА (blocking): пока все живые Миры не сходят, Смертные не
  // ходят дальше. Ходы Кармы копятся в _phasePending, поэтому пропущенный
  // или отложенный триггер никуда не теряется.
  //
  // Правила фазы:
  //  • завершённый мир ПРОПУСКАЕТСЯ — иначе фаза не закроется никогда;
  //  • если ролл дал ход лагерю игрока, который сам играет на Карме, игрок
  //    ходит сам, но у него есть PHASE_GRACE_MS (5 с). Не сходил за 5 с —
  //    за него ходит ИИ. Так фаза никогда не зависает на игроке.
  //
  // Важно: ИГРОК ХОДИТ ТОЛЬКО НА ОДНОЙ доске за фазу (_phasePlayerGame).
  // Раньше, если кости давали его лагерь на нескольких мирах, он был обязан
  // сходить на каждом сразу — «а почему я хожу сразу и за Мир 3 и за Мир 6».
  // Теперь все остальные миры (и все subsequent проходы) доводит ИИ.
  triggerPhantomPhase() {
    this.addLog('🌀 36 ходов Смертных — Фантомные Миры делают ход!', 'log-rank');
    this.phaseActive = true;
    this._phasePlayerGame = null;
    this._phasePlayerDeadline = 0;
    this._phaseMoved = new Set();
    this._phantomAutoMove('phase');
    this.renderAll();
  }

  // Один автоматический ход Кармы: 'phase' — из фазы 36→Карма,
  // 'tick' — из свободного прогона botTick. Возвращает true, если ход
  // реально сделан (тогда фаза может закрыться).
  phantomAutoMove(pg, from) {
    return this._phantomAutoMove(from || 'tick', pg);
  }

  _phantomAutoMove(from, only) {
    const list = only ? [only] : this.phantomGames;
    let did = false;
    // Один ход на доску за фазу. Без этой защиты доска могла сдвинуться twice:
    // первая доска с роллом лагеря игрока бронируется под его клик, а её же
    // повторный проход (или соседняя доска с тем же роллом) dobивала второй ход.
    const done = this._phaseMoved || (this._phaseMoved = new Set());
    for (const pg of list) {
      if (!pg || pg.status !== 'playing') continue;   // завершённые миры пропускаем
      if (from === 'phase' && done.has(pg.gameNum)) continue;  // уже сходил в этой фазе
      const e = pg.engine;
      if (!this.breakDeadlock(pg, 'phantom', 'Фантомный мир ' + pg.gameNum)) continue;
      const sides = this.phantomMovableSides(pg);
      if (!sides.length) continue;                    // ходов нет — пропускаем
      const roll = this.rollBetween(sides);
      const chosen = roll.chosen;
      // Игра с ботами: ролл дал ход лагерю ИГРОКА и игрок сам играет на Карме —
      // он ходит сам, но не дольше PHASE_GRACE_MS (5 с); не сходил — ходит ИИ.
      // Бронь НЕ зависит от формы вызова: раньше она ставилась только при
      // from === 'phase', а phantomAutoMove(pg) всегда звал ('tick', pg),
      // поэтому бронь не срабатывала и ИИ ходил за игрока.
      //
      // Игрок ходит РОВНО НА ОДНОЙ доске: первая забронированная — его,
      // остальные (включая его же лагерь на других мирах) доводит ИИ.
      const isPlayerBoard = !!(this.botMode && this.botPlayerLevel('phantom') &&
        chosen === this.botCamp);
      if (isPlayerBoard && this._phasePlayerGame === null) {
        e.turn = chosen;
        this._phasePlayerGame = pg.gameNum;
        this._phasePlayerDeadline = Date.now() + this.PHASE_GRACE_MS;
        this.addLog('[Фантомный мир ' + pg.gameNum + '] ' + roll.text +
          ' — ваш ход (5 с, иначе ИИ): сходите фигурой на этой доске.', 'log-match');
        // Именно ПРОПУСК этой доски делает её единственной доской игрока:
        // без continue следующая доска с тем же роллом забирала бы бронь себе.
        continue;
      }
      e.turn = chosen; // makeMove принимает ход только от текущей стороны очереди
      const ai = new ChessAI(e);
      const mv = ai.getBestMove(chosen);
      if (!mv) continue;
      const res = pg.makeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
      if (!res) continue;
      did = true;
      done.add(pg.gameNum);
      this.addLog('[Фантомный мир ' + pg.gameNum + '] ' + roll.text +
        ' · ход: ' + this.sqName(mv.fromRow, mv.fromCol) + '→' +
        this.sqName(mv.toRow, mv.toCol), 'log-match');
      if (res.captured) {
        this.addLog('[Фантомный мир ' + pg.gameNum + '] срублено: ' + PIECES[res.captured.type].name + '!', 'log-capture');
      }
      if (res.karmaDestroyed) this.onKarmaDestroyed(res.karmaDestroyed, pg.gameNum);
      if (pg.status === 'finished') {
        this.addLog('[Фантомный мир ' + pg.gameNum + '] партия завершена! Победа: ' +
          (pg.winner === 'w' ? 'белые' : 'чёрные'), 'log-rank');
      }
      // Каждые 8 ходов Фантомного мира → 1 ход на Уровне Богов.
      if (pg.status === 'playing' && pg.moveCount % 8 === 0) {
        this.godAutoMove(pg.gameNum);
      }
    }
    if (from === 'phase') this._closePhase();
    return did;
  }

  // Игрок сходил сам на доске Кармы — проверить, не закрылась ли фаза.
  _afterPhantomPlayerMove() {
    if (this.phaseActive) {
      this._phasePlayerGame = null;
      this._phasePlayerDeadline = 0;
      this._closePhase();
    }
  }

  // Закрыть фазу Кармы. Если игрок сам играет на Карме и ждёт его ход
  // (_phasePlayerGame) — фаза держится, но НЕ больше PHASE_GRACE_MS: после
  // этого за него ходит ИИ. Завершив фазу, сразу добираем отложенный триггер
  // (если пока ждали, Смертные успели сделать ещё 36).
  _closePhase() {
    if (this.phaseActive && this._phasePlayerGame !== null) {
      if (Date.now() < this._phasePlayerDeadline) return; // ещё есть время
      // Время вышло — этот мир доигрывает ИИ, фаза закрывается.
      this._phasePlayerGame = null;
      this._phasePlayerDeadline = 0;
    }
    this.phaseActive = false;
    if (this._phasePending) this._drainPhase();
  }

  // Довести открытые фазы Кармы до конца. Вызывается перед каждым ходом
  // Смертных (и ботами, и игроком): пока фаза открыта, Смертные НЕ ходят —
  // «блочкируется всё, пока по разу не сойдут все живые Миры».
  //
  // Один проход = ОДИН ход на каждой живой доске Кармы. Если фаза осталась
  // открытой (какой-то мир ждёт клика игрока), ждём его и НЕ крутим цикл
  // дальше: иначе один тик сжигал бы по несколько ходов на доске.
  _drainPhase() {
    let guard = 0;
    while ((this.phaseActive || this._phasePending) && guard++ < 12) {
      if (this.phaseActive && !this._phasePending) break; // ждём клика игрока
      this._phasePending = false;
      this.triggerPhantomPhase();
      if (this.phaseActive) break; // фаза ждёт клика игрока на Карме
    }
  }

  // 8 ходов Фантомного мира → 1 автоматический ход на Уровне Богов
  // (та же игра по номеру). Сторону решает ролл, ход выбирает ИИ.
  // Ход на Уровне Богов, triggered каждые 8 ходов соответствующего Фантомного мира.
  // gameNum — НОМЕР мира Кармы (1..6), а godGames/duelGames — массивы с индексами 0..5.
  // Без вычета «-1» цепочка сдвигалась на одну доску вправо: мир 1 ходил за «Игру 2»,
  // а мир 6 не ходил вообще (godGames[6] === undefined). Игра 1 не получала хода Богов никогда.
  godAutoMove(gameNum) {
    const gg = this.godGames[gameNum - 1];
    if (!gg) return;
    if (!this.breakDeadlock(gg, 'god', 'Игра ' + gg.gameNum)) return;
    const e = gg.engine;
    const sides = this.godMovableSides(gg);
    if (!sides.length) return;
    const roll = this.rollBetween(sides);
    const chosen = roll.chosen;
    // Игра с ботами: если ролл дал ход лагерю ИГРОКА (botCamp) И игрок
    // играет на Уровне Богов — ходит сам игрок. На чужом уровне ход за
    // лагерь игрока делает ИИ, иначе доска встанет (клик по ней закрыт).
    if (this.botMode && this.botPlayerLevel('god') && chosen === this.botCamp) {
      e.turn = chosen;
      this.addLog('[Игра ' + gameNum + '] ' + roll.text + ' — ваш ход на Уровне Богов.', 'log-match');
      return;
    }
    e.turn = chosen;
    const ai = new ChessAI(e);
    const mv = ai.getBestMove(chosen);
    if (!mv) return;
    const res = e.executeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
    gg.moveCount++;
    this.addLog('[Игра ' + gameNum + '] 8 ходов Фантомного мира → ход Богов! ' + roll.text +
      ' · ' + this.sqName(mv.fromRow, mv.fromCol) + '→' + this.sqName(mv.toRow, mv.toCol), 'log-match');
    if (res.captured) {
      this.addLog('[Игра ' + gameNum + '] захват: ' + PIECES[res.captured.type].name + '!', 'log-capture');
      // Бог пал на Уровне Богов → его карма убирается с Фантомной доски
      if (res.captured.godId) this.onGodCapturedAtGodLevel(res.captured.godId, gameNum);
    }
    gg.checkWinner();
    if (gg.status === 'finished') {
      this.addLog('[Игра ' + gameNum + '] партия завершена! Победа: ' +
        (gg.winner === 'w' ? 'белые' : 'чёрные'), 'log-rank');
    }
  }

  // ----------------------------------------------------------
  // Уровень Обычных Смертных: доска 72x72 с 48 королями-наместниками.
  // Доска создаётся один раз, дальше — точечное обновление клеток.
  // ----------------------------------------------------------
  renderMortal() {
    const section = document.getElementById('mortal-level');
    const container = document.getElementById('mortal-board-holder');
    if (!container) return;
    // Сетевой режим: доска Смертных показывается только в дуэли лагерёв (она
    // синхронизируется снимком); в режиме А уровень смертных скрыт.
    const duel = this.netMode && this.net && this.net.campDuel && this.duelMortalGame;
    if (this.netMode && !duel) {
      if (section) section.classList.add('hidden');
      return;
    }
    if (section) section.classList.remove('hidden');
    const mg = duel ? this.duelMortalGame : this.mortalGame;
    if (!mg) { container.innerHTML = ''; this._mortalEls = null; return; }
    this._karmaCounts = this.karmaCounts();
    if (duel) this.validateMortalSelection();
    const size = mg.engine.size;

    // Каркас доски строится один раз на игру
    if (!this._mortalEls) {
      container.innerHTML = '';
      const board = document.createElement('div');
      board.className = 'chess-board mortal';
      const cells = [];
      for (let r = 0; r < size; r++) {
        for (let c = 0; c < size; c++) {
          const cell = document.createElement('div');
          cell.className = 'cell ' + ((r + c) % 2 === 0 ? 'light' : 'dark');
          cell.addEventListener('click', (ev) => { ev.stopPropagation(); this.onMortalCellClick(r, c); });
          board.appendChild(cell);
          cells.push(cell);
        }
      }
      container.appendChild(board);
      this._mortalEls = { cells, size };
    }

    const e = mg.engine;
    // Легальные ходы — Set вместо .find() на каждой из 5184 клеток
    const lmSet = new Set();
    for (const m of (this.mortalLegalMoves || [])) lmSet.add(m.row * size + m.col);
    const sel = this.mortalSelected;
    for (let r = 0; r < size; r++) {
      for (let c = 0; c < size; c++) {
        const cell = this._mortalEls.cells[r * size + c];
        const piece = e.getPiece(r, c);
        let cls = (r + c) % 2 === 0 ? 'light' : 'dark';
        let text = '';
        let color = '';
        let title = '';
        if (piece) {
          text = PIECES[piece.type].symbol[piece.color];
          color = piece.color === 'w' ? '#ffffff' : '#a0a0ff';
          // Подсказка связи: наместник/свита ↔ их Бог
          if (piece.godId) {
            const god = godLabel(piece.godId);
            title = piece.type === 'K'
              ? 'Наместник ' + vicLabel(piece.owner) + ' → Бог: ' + god
              : 'Свита наместника ' + vicLabel(piece.owner) + ' → Бог: ' + god;
          }
        }
        if (sel && sel.row === r && sel.col === c) cls += ' selected';
        const lm = lmSet.has(r * size + c);
        if (lm) cls += piece ? ' legal-capture' : ' legal-move';
        // Подсветка цепочки Кармы: цвет — по числу живых фигур Кармы
        const kcls = this.karmaClassForPiece(piece);
        if (kcls) cls += ' ' + kcls;
        // Поклеточная дифферизация: DOM трогаем только при реальном изменении.
        // Полный проход с записью className/textContent/style на 5184 клетках
        // каждые полсекунды — главный источник лагов на телефоне.
        const newCls = 'cell ' + cls;
        if (cell._dCls !== newCls) { cell.className = newCls; cell._dCls = newCls; }
        if (cell._dTxt !== text) { cell.textContent = text; cell._dTxt = text; }
        if (cell._dCol !== color) { cell.style.color = color; cell._dCol = color; }
        const ts = color ? '0 0 4px ' + color : '';
        if (cell._dTs !== ts) { cell.style.textShadow = ts; cell._dTs = ts; }
        if (cell._dTt !== title) { cell.title = title; cell._dTt = title; }
        if (duel) {
          // Ходить можно только своим кластером (наместник), когда очередь лагеря
          const mine = piece && piece.owner === this.myDuelOwner('mortal') &&
            mg.status === 'playing' && e.turn === piece.color;
          const interactive = !!(mine || lm);
          if (cell._dRole !== interactive) {
            if (interactive) {
              cell.setAttribute('role', 'button');
              cell.setAttribute('tabindex', '0');
            } else {
              cell.removeAttribute('role');
              cell.removeAttribute('tabindex');
            }
            cell._dRole = interactive;
          }
        }
      }
    }

    const statusEl = document.getElementById('mortal-status');
    if (statusEl) {
      const kings = mg.countViceroys();
      const w = e.countPieces('w');
      const b = e.countPieces('b');
      if (mg.status === 'finished') {
        const winName = mg.winner === 'w' ? 'белые' : 'чёрные';
        statusEl.textContent = 'Партия завершена · победа: ' + winName +
          ' · Чёрные ' + b + ' — Белые ' + w;
        statusEl.style.color = '#ffd700';
      } else if (duel) {
        const mineTurn = e.turn === this.myDuelColor();
        statusEl.textContent = 'Доска 72x72 · королей-наместников: ' + kings +
          ' · Чёрные ' + b + ' — Белые ' + w +
          ' · ход ' + mg.moveCount + ' · ходят ' + (e.turn === 'w' ? 'белые' : 'чёрные') +
          (mineTurn ? ' (ваш лагерь)' : ' (соперник)');
        statusEl.style.color = mineTurn ? '#00ff88' : '';
      } else {
        const turnName = e.turn === 'w' ? 'белые' : 'чёрные';
        // Ваш ход на Уровне Смертных помечаем явно: без этого доска выглядела
        // зависшей («а чё зависла то игра на Смертных?..») — боты водят только
        // лагерь-противник, и очередь игрока просто стоит и ждёт клика.
        // Показываем и остаток отсчёта, после которого ходит ИИ.
        const myTurn = !!(this.botMode && this.botPlayerLevel('mortal') &&
          e.turn === this.botCamp &&
          this.botDriverSides('mortal').indexOf(e.turn) < 0);
        let suffix = ' · до Фантомных Миров: ' + (36 - (mg.moveCount % 36));
        if (myTurn) {
          const left = this._mortalPlayerDeadline
            ? Math.max(0, Math.ceil((this._mortalPlayerDeadline - Date.now()) / 1000))
            : Math.ceil(this.PHASE_GRACE_MS / 1000);
          suffix += ' · ВАШ ХОД (' + left + ' с, иначе ИИ)';
        }
        statusEl.textContent = 'Доска 72x72 · королей-наместников: ' + kings +
          ' · фигур: ' + (w + b) + ' · Чёрные ' + b + ' — Белые ' + w +
          ' · ход ' + mg.moveCount + ' · ходят ' + turnName + suffix;
        statusEl.style.color = myTurn ? '#00ff88' : '';
      }
    }
  }

  // ----------------------------------------------------------
  // Клик по доске Уровня Обычных Смертных: выбрать свою фигуру
  // (текущей очереди) и сходить. При срублении короля-наместника его
  // свита понижается в звании (см. MortalGame.makeMove).
  // ----------------------------------------------------------
  onMortalCellClick(row, col) {
    // Дуэль лагерёв: ход шлётся намерением симулятору (уровень 'mortal')
    if (this.netMode) {
      if (this.duelOver || !this.duelMortalGame) return;
      const dmg = this.duelMortalGame;
      if (dmg.status !== 'playing') {
        this.mortalSelected = null; this.mortalLegalMoves = [];
        this.renderMortal(); return;
      }
      const de = dmg.engine;
      const myOwner = this.myDuelOwner('mortal');
      const dp = de.getPiece(row, col);
      if (this.mortalSelected) {
        const move = (this.mortalLegalMoves || []).find(m => m.row === row && m.col === col);
        if (move) {
          this.net.sendIntent({ level: 'mortal', fromRow: this.mortalSelected.row, fromCol: this.mortalSelected.col, toRow: row, toCol: col });
          this.mortalSelected = null; this.mortalLegalMoves = [];
          this.renderMortal();
          return;
        }
      }
      // Ходить можно только своим кластером (наместник) и в очередь лагеря.
      // Тур «Пасс/Хочу ходить»: клик разрешён только победителю ролла.
      if (dp && dp.owner === myOwner && de.turn === dp.color) {
        if (!this.passAllowsClick('mortal', 0, myOwner)) { this.mortalSelected = null; this.mortalLegalMoves = []; this.renderMortal(); return; }
        this.mortalSelected = { row, col };
        this.mortalLegalMoves = de.getMovesRaw(row, col);
        this.renderMortal();
        return;
      }
      this.mortalSelected = null; this.mortalLegalMoves = [];
      this.renderMortal();
      return;
    }
    if (!this.mortalGame) return;
    const mg = this.mortalGame;
    if (mg.status !== 'playing') {
      this.mortalSelected = null; this.mortalLegalMoves = [];
      this.renderMortal(); return;
    }
    // Тупик «фигуры есть, ходов нет» — разбираем и по клику игрока (hot-seat).
    if (this.breakDeadlock(mg, 'mortal', 'Смертные')) this.renderMortal();
    if (mg.status !== 'playing') { this.mortalSelected = null; this.mortalLegalMoves = []; this.renderMortal(); return; }
    const e = mg.engine;
    // Игра с ботами: игрок ходит только на своём выбранном уровне
    if (this.botMode && !this.botPlayerLevel('mortal')) {
      this.mortalSelected = null; this.mortalLegalMoves = [];
      this.renderMortal(); return;
    }
    // Игра с ботами: игрок ходит своим лагерем и только в свою очередь
    if (this.botMode && e.turn !== this.botCamp) {
      this.mortalSelected = null; this.mortalLegalMoves = [];
      this.renderMortal(); return;
    }
    // БАРЬЕР ФАЗЫ КАРМЫ: пока Фаза 36→Карма не закрыта (не сошли все живые
    // Миры), Смертные не ходят — ни ботом, ни игроком. Иначе Смертные успевали
    // сделать следующий ход раньше, чем Карма отработала фазу.
    if (this.phaseActive || this._phasePending) {
      this._drainPhase();
      this.mortalSelected = null; this.mortalLegalMoves = [];
      this.renderAll();
      return;
    }
    const piece = e.getPiece(row, col);

    // Есть выбранная фигура — пробуем сделать ход
    if (this.mortalSelected) {
      const move = (this.mortalLegalMoves || []).find(m => m.row === row && m.col === col);
      if (move) {
        const res = mg.makeMove(this.mortalSelected.row, this.mortalSelected.col, row, col);
        this.mortalSelected = null;
        this.mortalLegalMoves = [];
        // Игрок сходил сам — отсчёт его хода больше не нужен. Без этого сброса
        // таймер сработал бы на СЛЕДУЮЩЕМ ходу игрока, съев его ход.
        this._mortalPlayerDeadline = 0;
        if (res) {
          if (res.captured) {
            this.addLog('[Смертные] срублено: ' + PIECES[res.captured.type].name + '!', 'log-capture');
          }
          if (res.demoted && res.demoted.length) {
            const names = res.demoted.map(d => PIECES[d.from].name + '→' + PIECES[d.to].name).join(', ');
            const godName = res.captured && res.captured.godId ? godLabel(res.captured.godId) : 'наместник';
            this.addLog('[Смертные] пал наместник Бога «' + godName + '»! Свита лишена благословения и понижена: ' + names, 'log-rank');
          }
          // Срублен наместник → его Бог лишается Покровительства и падает
          if (res.captured && res.captured.type === 'K' && res.captured.godId) {
            this.onViceroyCaptured(res.captured.owner);
          }
          if (mg.status === 'finished') {
            const winName = mg.winner === 'w' ? 'белые' : 'чёрные';
            this.addLog('[Смертные] партия завершена! Победа: ' + winName, 'log-rank');
          }
        }
        this.renderMortal();
        // После каждого хода Смертных проверяем тупик: если у стороны в очереди
        // нет ни одного хода, взаимно снимаем блокеры (иначе доска встаёт).
        this.breakDeadlock(mg, 'mortal', 'Смертные');
        // Каждый 36 ходов Смертных — Фантомные Миры делают по ходу.
        // Если фаза ещё открыта (игрок на Карме не сходил) — копим,
        // не теряя триггер: следующий ход Смертных её доигрует.
        if (mg.status === 'playing' && mg.moveCount > 0 && mg.moveCount % 36 === 0) {
          this._phasePending = true;
        }
        this._drainPhase();
        return;
      }
    }

    // Выбор своей фигуры (только в очередь её лагеря)
    if (piece && piece.color === e.turn) {
      this.mortalSelected = { row, col };
      this.mortalLegalMoves = e.getMovesRaw(row, col);
      this.renderMortal();
      return;
    }

    // Клик мимо — снять выделение
    this.mortalSelected = null;
    this.mortalLegalMoves = [];
    this.renderMortal();
  }

  // Ростер дуэли: своё лобби против лобби соперника (по стороне дуэли)
  renderDuelRoster() {
    const el = document.getElementById('duel-roster');
    if (!el) return;
    if (!this.netMode || !this.net.slotsView) { el.classList.add('hidden'); return; }
    el.classList.remove('hidden');
    const fmt = (side) => ((this.net.slotsView[side] || [])
      .map(s => s.name + (s.kind === 'bot' ? ' 🤖' : '')).join(', '));
    const mySide = this.myDuelSide();
    const oppSide = mySide === 'host' ? 'guest' : 'host';
    const camp = (c) => (c === 'b' ? 'чёрные' : 'белые');
    // Дуэль лагерёв: лагерь = лобби Богов + команда Фантомных + команда Смертных
    if (this.net.campDuel) {
      const myName = mySide === 'host' ? 'Ваш лагерь' : 'Лагерь соперника';
      const oppName = mySide === 'host' ? 'Лагерь соперника' : 'Ваш лагерь';
      el.innerHTML = '<b>' + myName + ' (' + camp(this.myDuelColor()) + '):</b> ' + fmt(mySide) +
        '<br><b>' + oppName + ' (' + camp(mySide === 'host' ? 'w' : 'b') + '):</b> ' + fmt(oppSide);
      return;
    }
    // Бой «лобби Богов против команды Смертных»: подписи сторон
    const mortalGuest = this.net.mortalDuel || this.net.duelGuestIsMortal;
    if (mortalGuest) {
      const hostName = mySide === 'host' ? 'Ваше лобби Богов' : 'Лобби Богов';
      const guestName = mySide === 'guest' ? 'Ваша команда Смертных' : 'Команда Смертных';
      el.innerHTML = '<b>' + hostName + ' (' + camp('b') + '):</b> ' + fmt('host') +
        '<br><b>' + guestName + ' (' + camp('w') + '):</b> ' + fmt('guest');
      return;
    }
    el.innerHTML = '<b>Ваше лобби (' + camp(this.myDuelColor()) + '):</b> ' + fmt(mySide) +
      '<br><b>Лобби противника (' + camp(mySide === 'host' ? 'w' : 'b') + '):</b> ' + fmt(oppSide);
  }

  // Установка строки статуса с дифферизацией: renderAll идёт каждые 0.5 с,
  // а текст меняется редко. Перезапись innerHTML каждый кадр — это teardown
  // DOM и парсинг HTML дважды в секунду впустую; сравниваем строку и пишем
  // только при реальном изменении.
  _setBar(html) {
    const bar = document.getElementById('status-bar');
    if (!bar) return;
    if (bar._barHtml === html) return;
    bar._barHtml = html;
    bar.innerHTML = html;
  }

  renderStatus() {
    const bar = document.getElementById('status-bar');
    if (!bar) return;
    // Кнопка «Вернуться в команду» — для гостя команды (Смертные/Фантомы) в дуэли
    const backTeam = document.getElementById('btn-back-team');
    if (backTeam) backTeam.classList.toggle('hidden', !(this.net && (this.net.mortalDuel || this.net.phantomDuel)));
    if (this.botMode) {
      // Статус уровня, который выбрал игрок (botFocusLevel)
      let ph = '';
      let lvl = '';
      if (this.botFocusLevel === 'god') {
        lvl = 'Уровень Богов';
        const your = (this.godGames || []).some(gg => gg && gg.status === 'playing' && gg.engine.turn === this.botCamp);
        ph = your ? 'ваш ход' : 'ходит бот';
      } else if (this.botFocusLevel === 'phantom') {
        lvl = 'Карма';
        const your = (this.phantomGames || []).some(pg => pg && pg.status === 'playing' && pg.engine.turn === this.botCamp);
        ph = your ? 'ваш ход' : 'ходит бот';
      } else {
        lvl = this.botFocusLevel === 'mortal-only' ? 'Смертные' : 'Все три уровня';
        const mg = this.mortalGame;
        ph = mg && mg.status === 'playing' ? (mg.engine.turn === this.botCamp ? 'ваш ход' : 'ходит бот') : '';
      }
      this._setBar('<span class="status-turn">🤖 Игра с ботами · вы за ' +
        (this.botCamp === 'w' ? 'Белых' : 'Чёрных') + ' · ' + lvl + (ph ? ' · ' + ph : '') + '</span>');
      return;
    }
    if (!this.netMode) {
      const mg = this.mortalGame;
      const playing = mg && mg.status === 'playing';
      const turnName = playing ? (mg.engine.turn === 'w' ? 'белые' : 'чёрные') : '';
      this._setBar('<span class="status-turn">Одиночная игра · ходите обеими сторонами по очереди · ' +
        'игра начинается с Уровня Смертных' + (playing ? ' · сейчас ходят ' + turnName : '') + '</span>');
      return;
    }
    const offline = (this.netMode === 'player' && this.net && !this.net.hostOnline)
      ? ' <span class="status-check">(связь с хозяином потеряна)</span>' : '';
    if (this.duelOver) {
      // Счёт по всем активным доскам (в дуэли лагерёв — три уровня)
      const all = (this.duelGames || []).slice();
      if (this.net && this.net.campDuel) {
        (this.duelPhantomGames || []).forEach(g => all.push(g));
        if (this.duelMortalGame) all.push(this.duelMortalGame);
      }
      const hostWins = all.filter(g => g.winner === 'b').length;
      const guestWins = all.filter(g => g.winner === 'w').length;
      const won = this.myDuelSide() === this.duelOver;
      this._setBar('<span class="status-mate">ДУЭЛЬ ОКОНЧЕНА: ' + hostWins + ' — ' + guestWins + ' · ' +
        (won ? 'победа вашего лагеря!' : 'победа соперника') + '</span>' + offline);
      return;
    }
    // Очерёдность: на каждой доске свой ход — белые → чёрные → белые…
    const myColor = this.myDuelColor();
    const myOwner = this.myDuelOwner();
    const mine = [], camp = [], theirs = [];
    (this.duelGames || []).forEach(gg => {
      if (gg.status !== 'playing') return;
      const e = gg.engine;
      if (e.turn !== myColor) { theirs.push(gg.name); return; }
      // Ход моего лагеря: личный ли это ход (у меня есть живая фигура с ходами)
      let personal = false;
      for (let r = 0; r < e.size && !personal; r++)
        for (let c = 0; c < e.size && !personal; c++) {
          const p = e.getPiece(r, c);
          if (p && p.owner === myOwner && e.getMoves(r, c).length > 0) personal = true;
        }
      (personal ? mine : camp).push(gg.name);
    });
    const parts = [];
    if (mine.length) parts.push('<span class="status-turn">Ваш ход: ' + mine.join(', ') + ' — ходите своей фигурой</span>');
    if (camp.length) parts.push('<span style="color:#88aaff">Ход вашего лагеря: ' + camp.join(', ') + '</span>');
    if (theirs.length) parts.push('<span style="color:#8888cc">Ход соперника: ' + theirs.join(', ') + '</span>');
    // Дуэль лагерёв: краткая сводка по уровням Кармы и Смертных
    if (this.net && this.net.campDuel) {
      const lvlTurn = (game, name) => {
        if (!game || game.status !== 'playing') return;
        const t = game.engine.turn;
        parts.push('<span style="color:' + (t === myColor ? '#00ff88' : '#8888cc') + '">' +
          name + ': ход ' + (t === 'w' ? 'белых' : 'чёрных') + (t === myColor ? ' (ваш лагерь)' : ' (соперник)') + '</span>');
      };
      lvlTurn(this.duelMortalGame, 'Смертные');
      const ph = this.duelPhantomGames || [];
      const phPlaying = ph.filter(g => g && g.status === 'playing');
      if (phPlaying.length) {
        const phMine = phPlaying.filter(g => g.engine.turn === myColor).length;
        parts.push('<span style="color:' + (phMine ? '#00ff88' : '#8888cc') + '">Карма: ход ' +
          (phPlaying[0].engine.turn === 'w' ? 'белых' : 'чёрных') +
          (phMine ? ' — ' + phMine + ' доска(ы) вашего лагеря' : ' (соперник)') + '</span>');
      }
    }
    if (!parts.length) parts.push('<span class="status-turn">Дуэль…</span>');
    this._setBar(parts.join(' · ') + offline);
  }

  addLog(message, className) {
    this.logs.unshift({ message, className, time: new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) });
    if (this.logs.length > 60) this.logs.pop();
  }

  renderLog() {
    const el = document.getElementById('event-log');
    if (!el) return;
    // Дифферизация: renderAll вызывается каждые полсекунды, а журнал меняется
    // редко. Пересборка innerHTML на 60 записей каждый кадр — это полный
    // teardown DOM + парсинг HTML + 60 новых элементов дважды в секунду.
    // Сигнатура по длине и первой записи ловит любое изменение журнала.
    const sig = this.logs.length + '|' + (this.logs[0] ? this.logs[0].message : '');
    if (el._logSig === sig) return;
    el._logSig = sig;
    el.innerHTML = this.logs.map(l =>
      `<div class="log-entry ${l.className}"><span class="log-time">${l.time}</span>${l.message}</div>`
    ).join('');
  }

  // ----------------------------------------------------------
  // Дуэль: вход, доски, ходы
  // ----------------------------------------------------------
  enterDuel(role) {
    document.getElementById('main-menu').classList.add('hidden');
    document.getElementById('rules-screen').classList.add('hidden');
    document.getElementById('net-lobby').classList.add('hidden');
    document.getElementById('game-container').classList.remove('hidden');
    this.netMode = role;
    this.duelOver = null;
    this.selected = null;
    this.legalMoves = [];
    this.phantomSelected = null;
    this.phantomLegalMoves = [];
    this.mortalSelected = null;
    this.mortalLegalMoves = [];
    this.logs = [];
    this._turnAt = [];
    this._turnAtPh = [];
    this._turnAtM = null;
    // Три уровня дуэли: Боги (6 досок), Карма (6 досок), Смертные (72x72).
    // Доски Кармы/Смертных строятся всегда, но активны только в дуэли лагерёв
    // (флаг campDuel выставляется по links сервера при первом опросе).
    this.duelGames = this.buildDuelBoards();
    this.duelPhantomGames = this.buildDuelPhantomBoards();
    this.duelMortalGame = this.buildDuelMortalBoard();
    // Авторолл начала: Смертные ходят первыми, стартовая сторона — бросок кости
    this.passResetAll();
    this.applyStartRolls();
    this.addLog('Дуэль началась! Чёрный лагерь против Белого на трёх уровнях: Боги, Фантомные Миры (Карма) и Смертные. Ходите своими фигурами по очереди лагерей.', 'log-rank');
    this.renderAll();
    if (role === 'sim') this.net.schedulePush();
  }

  // Доски дуэли: чёрный лагерь — слоты хозяина (H0..H23),
  // белый лагерь — слоты гостя (G0..G23). Расстановка прежняя: по 4 фигуры
  // (Ферзь/Ладья/Конь/Офицер) на сторону. В дуэли «лобби Богов против
  // команды Смертных» белые фигуры ведут короли-наместники команды
  // (слот i*6 команды → белый слот i).
  buildDuelBoards() {
    return [1, 2, 3, 4, 5, 6].map(n => {
      const sideList = [];
      for (let i = 0; i < 4; i++) {
        const type = NET_ROSTER[(n - 1) * 4 + i].type;
        sideList.push({ type, color: 'b', owner: 'H' + ((n - 1) * 4 + i), godId: godIdFor(n, 'b', type) });
        sideList.push({ type, color: 'w', owner: 'G' + ((n - 1) * 4 + i), godId: godIdFor(n, 'w', type) });
      }
      const gg = new GodGame('d' + n, 'Игра ' + n, sideList);
      gg.aiEnabled = false;
      return gg;
    });
  }

  // Доски дуэли Уровня Кармы (Фантомные Миры): 6 стандартных партий 8x8.
  // Фигуры сохраняют owner='w'/'b' (цвет лагеря — его сравнивает freeForAll
  // в _isEnemy), а управление привязывается полем ctl: слот i команды =
  // игра (i//16+1), фигура (i%16): 0..7 — задний ряд, 8..15 — пешки.
  // Белые фигуры (ряды 0-1) ведут слоты гостя ('G'+i), чёрные (ряды 6-7) —
  // слоты хозяина ('H'+i).
  buildDuelPhantomBoards() {
    const boards = [1, 2, 3, 4, 5, 6].map(n => {
      const pg = new PhantomGame(n);
      pg.aiEnabled = false;
      return pg;
    });
    for (let i = 0; i < 96; i++) {
      const pg = boards[Math.floor(i / 16)];
      const e = pg.engine;
      const j = i % 16;
      if (j < 8) {
        const w = e.getPiece(0, j), b = e.getPiece(7, j);
        if (w) w.ctl = 'G' + i;
        if (b) b.ctl = 'H' + i;
      } else {
        const c = j - 8;
        const w = e.getPiece(1, c), b = e.getPiece(6, c);
        if (w) w.ctl = 'G' + i;
        if (b) b.ctl = 'H' + i;
      }
    }
    return boards;
  }

  // Доска дуэли Уровня Смертных (72x72): единая партия 48 кластеров.
  // Управление — наместник (король кластера): слот i*6 команды ведёт кластер
  // i своего лагеря (белые V0..V23 — гости, чёрные V24..V47 — хозяин).
  // Свита (i*6+k, k!=0) наблюдает — как в режиме «лобби Богов против команды
  // Смертных». owner фигур остаётся 'V'+idx (его используют понижение звания
  // и связь Бог↔Наместник), поэтому отдельное поле ctl здесь не нужно.
  buildDuelMortalBoard() {
    const mg = new MortalGame();
    return mg;
  }

  // Сторона дуэли: 'host' (лобби-хозяин, чёрный лагерь) | 'guest'
  myDuelSide() {
    if (this.net && this.net.mySide) return this.net.mySide;
    return this.net && this.net.role === 'sim' ? 'host' : 'guest';
  }

  // Цвет лагеря игрока: хозяин дуэли — чёрные, остальные — белые
  myDuelColor() {
    return this.myDuelSide() === 'host' ? 'b' : 'w';
  }

  // Фигура (или кластер), которой управляет текущий живой игрок на уровне.
  // level: 'god' (доски Богов) | 'phantom' (доски Кармы) | 'mortal' (кластер
  // на доске Смертных). Возвращает owner-идентификатор или null (не управляет).
  myDuelOwner(level) {
    if (!this.net) return null;
    level = level || 'god';
    if (level === 'god') {
      // Режим А (лобби Богов против команды Смертных): король-наместник
      // (слот i*6) управляет белым Богом G(i); сервер нормализует слот так же.
      if (this.net.mortalDuel && this.net.mortalTeam) {
        if (this.net.mortalTeam.slot % 6 !== 0) return null;
        return 'G' + Math.floor(this.net.mortalTeam.slot / 6);
      }
      if (this.net.lobbySlot < 0) return null;
      return (this.myDuelSide() === 'host' ? 'H' : 'G') + this.net.lobbySlot;
    }
    if (level === 'phantom') {
      // Дуэль лагерёв: слот команды Фантомных ведёт свою фигуру (ctl).
      if (!this.net.campDuel || !this.net.phantomTeam) return null;
      return (this.myDuelSide() === 'host' ? 'H' : 'G') + this.net.phantomTeam.slot;
    }
    if (level === 'mortal') {
      // Дуэль лагерёв: король-наместник (слот i*6) ведёт кластер i своего лагеря.
      if (!this.net.campDuel || !this.net.mortalTeam) return null;
      const slot = this.net.mortalTeam.slot;
      if (slot % 6 !== 0) return null; // свита — наблюдает
      const vic = (this.myDuelSide() === 'host' ? 24 : 0) + Math.floor(slot / 6);
      return 'V' + vic;
    }
    return null;
  }

  // Выделение живёт только пока: фигура цела, её лагерь в очереди хода
  validateDuelSelection() {
    if (!this.netMode || !this.selected || !this.duelGames) return;
    const gg = this.duelGames[this.selected.game];
    const e = gg && gg.engine;
    const p = e && e.getPiece(this.selected.row, this.selected.col);
    if (!p || p.owner !== this.myDuelOwner('god') || gg.status !== 'playing' || e.turn !== p.color) {
      this.selected = null;
      this.legalMoves = [];
      return;
    }
    this.legalMoves = e.getMoves(this.selected.row, this.selected.col);
  }

  // Выделение на доске Кармы: фигура цела, ctl = мой, лагерь в очереди хода
  validatePhantomSelection() {
    if (!this.netMode || !this.phantomSelected || !this.duelPhantomGames) return;
    const pg = this.duelPhantomGames[this.phantomSelected.game];
    const e = pg && pg.engine;
    const p = e && e.getPiece(this.phantomSelected.row, this.phantomSelected.col);
    if (!p || (p.ctl || p.owner) !== this.myDuelOwner('phantom') || pg.status !== 'playing' || e.turn !== p.color) {
      this.phantomSelected = null;
      this.phantomLegalMoves = [];
      return;
    }
    this.phantomLegalMoves = pg.getLegalMoves(this.phantomSelected.row, this.phantomSelected.col);
  }

  // Выделение на доске Смертных: фигура цела, кластер = мой, очередь лагеря
  validateMortalSelection() {
    if (!this.netMode || !this.mortalSelected || !this.duelMortalGame) return;
    const mg = this.duelMortalGame;
    const e = mg.engine;
    const p = e.getPiece(this.mortalSelected.row, this.mortalSelected.col);
    if (!p || p.owner !== this.myDuelOwner('mortal') || mg.status !== 'playing' || e.turn !== p.color) {
      this.mortalSelected = null;
      this.mortalLegalMoves = [];
      return;
    }
    this.mortalLegalMoves = e.getMovesRaw(this.mortalSelected.row, this.mortalSelected.col);
  }

  onDuelCellClick(gi, row, col) {
    if (this.duelOver) return;
    // Одиночный режим (hot-seat): ходит тот лагерь, чья очередь. Клик по
    // фигуре выбирает её, клик по подсвеченной клетке выполняет ход.
    // Захват Бога запускает ту же цепочку, что и в дуэли: карма снимается
    // с Фантомной доски, наместник падает, свита Смертных понижается.
    if (!this.netMode) {
      const sg = (this.godGames || [])[gi];
      if (!sg || sg.status !== 'playing') { this.selected = null; this.legalMoves = []; return; }
      // Тупик «фигуры есть, ходов нет» — разбираем по клику и здесь (hot-seat:
      // боты за оба лагеря не ходят, доска встала бы намертво).
      if (this.breakDeadlock(sg, 'god', 'Игра ' + (gi + 1))) this.renderGodGames();
      if (sg.status !== 'playing') { this.selected = null; this.legalMoves = []; return; }
      const se = sg.engine;
      // Игра с ботами: уровень Богов заморожен, если игрок выбрал другой уровень
      if (this.botMode && !this.botPlayerLevel('god')) { this.selected = null; this.legalMoves = []; this.renderGodGames(); return; }
      // Игра с ботами: игрок ходит своим лагерем и только в свою очередь
      if (this.botMode && se.turn !== this.botCamp) { this.selected = null; this.legalMoves = []; this.renderGodGames(); return; }
      const sp = se.getPiece(row, col);
      if (this.selected && this.selected.game === gi) {
        const move = this.legalMoves.find(m => m.row === row && m.col === col);
        if (move) {
          const res = se.executeMove(this.selected.row, this.selected.col, row, col);
          this.selected = null;
          this.legalMoves = [];
          sg.moveCount++;
          if (res.captured) {
            this.addLog('[Игра ' + (gi + 1) + '] срублено: ' + PIECES[res.captured.type].name + '!', 'log-capture');
            if (res.captured.godId) this.onGodCapturedAtGodLevel(res.captured.godId, gi + 1);
          }
          sg.checkWinner();
          if (sg.status === 'finished') {
            const winName = sg.winner === 'w' ? 'белые' : 'чёрные';
            this.addLog('[Игра ' + (gi + 1) + '] партия завершена! Победа: ' + winName, 'log-rank');
          }
          this.renderAll();
          return;
        }
      }
      // Ходить можно только фигурой того лагеря, чья очередь
      if (sp && sp.color === se.turn) {
        this.selected = { game: gi, row, col };
        this.legalMoves = se.getMoves(row, col);
        this.renderGodGames();
        return;
      }
      this.selected = null;
      this.legalMoves = [];
      this.renderGodGames();
      return;
    }
    if (!this.duelGames) return;
    const gg = this.duelGames[gi];
    if (!gg || gg.status !== 'playing') { this.selected = null; this.legalMoves = []; return; }
    const e = gg.engine;
    const myOwner = this.myDuelOwner();
    const piece = e.getPiece(row, col);

    if (this.selected && this.selected.game === gi) {
      const move = this.legalMoves.find(m => m.row === row && m.col === col);
      if (move) {
        this.net.sendIntent({ level: 'god', fromRow: this.selected.row, fromCol: this.selected.col, toRow: row, toCol: col });
        this.selected = null;
        this.legalMoves = [];
        this.renderGodGames();
        return;
      }
    }

    // Ходить можно только своей фигурой и только в очередь её лагеря.
    // Тур «Пасс/Хочу ходить»: клик разрешён только победителю ролла.
    if (piece && piece.owner === myOwner && e.turn === piece.color) {
      if (!this.passAllowsClick('god', gi, piece.owner)) { this.selected = null; this.legalMoves = []; this.renderGodGames(); return; }
      this.selected = { game: gi, row, col };
      this.legalMoves = e.getMoves(row, col);
      this.renderGodGames();
      return;
    }

    this.selected = null;
    this.legalMoves = [];
    this.renderGodGames();
  }

  // Симулятор: применить намерение хода игрока (side + slot + level).
  // level: 'god' (доски Богов, owner=H/G+слот лобби) | 'phantom' (доски
  // Кармы, ctl=H/G+слот команды Фантомных) | 'mortal' (доска Смертных,
  // король-наместник ведёт кластер V). Старые намерения без level = 'god'.
  applyDuelIntent(side, slot, intent) {
    if (this.netMode !== 'sim' || this.duelOver || !this.duelGames) return false;
    if (!intent) return false;
    const level = intent.level || 'god';
    // Голос «Пасс/Хочу ходить» от гостя (sendIntent с полем pass)
    if (intent.pass && typeof intent.pass.vote === 'boolean') {
      const gi = Number(intent.pass.gi) || 0;
      const prefix = side === 'host' ? 'H' : 'G';
      let mover = null;
      if (level === 'god') mover = prefix + slot;
      else if (level === 'phantom') mover = prefix + (this.net.phantomTeam ? this.net.phantomTeam.slot : slot);
      else if (level === 'mortal' && slot % 6 === 0) mover = 'V' + ((side === 'host' ? 24 : 0) + Math.floor(slot / 6));
      if (mover) this.passVote(level, gi, mover, intent.pass.vote);
      return true;
    }
    if (typeof intent.fromRow !== 'number') return false;
    const prefix = side === 'host' ? 'H' : 'G';
    if (level === 'god') return this.applyGodIntent(prefix + slot, intent);
    // Карма и Смертные активны только в дуэли лагерёв
    if (!(this.net && this.net.campDuel)) return false;
    if (level === 'phantom') return this.applyPhantomIntent(prefix + slot, intent);
    if (level === 'mortal') {
      if (slot % 6 !== 0) return false; // свита не ходит — только короли
      const vic = (side === 'host' ? 24 : 0) + Math.floor(slot / 6);
      return this.applyMortalIntent('V' + vic, intent);
    }
    return false;
  }

  // Уровень Богов: фигура с owner=owner, очередь её лагеря, ход легален.
  // Если на доске активен тур «Пасс/Хочу ходить» — ход только победителя.
  applyGodIntent(owner, intent) {
    for (let gi = 0; gi < this.duelGames.length; gi++) {
      const gg = this.duelGames[gi];
      if (gg.status !== 'playing') continue;
      const e = gg.engine;
      const p = e.getPiece(intent.fromRow, intent.fromCol);
      if (!p || p.owner !== owner) continue;
      // Очерёдность: ходит только тот лагерь, чья очередь
      if (e.turn !== p.color) return false;
      if (this.passActive('god', gi) && !this.passAllowsClick('god', gi, owner)) return false;
      if (!e.getMoves(intent.fromRow, intent.fromCol).some(m => m.row === intent.toRow && m.col === intent.toCol)) return false;
      const res = e.executeMove(intent.fromRow, intent.fromCol, intent.toRow, intent.toCol);
      gg.moveCount++;
      if (res.captured) {
        this.addLog(`[${gg.name}] захват: ${PIECES[res.captured.type].name}!`, 'log-capture');
        // Бог пал на Уровне Богов → убрать его карму с Фантомного мира
        if (res.captured.godId) {
          const gameNum = parseInt(gg.name.replace(/\D/g, ''));
          this.onGodCapturedAtGodLevel(res.captured.godId, gameNum);
        }
      }
      // Тур «Пасс/Хочу ходить» отработал — закрываем его
      this.passCloseRound('god', gi);
      this.checkDuelGameEnd(gg);
      this.checkDuelOverAll();
      return true;
    }
    return false;
  }

  // Уровень Кармы: фигура с ctl=ctl, очередь лагеря, ход легален (с рокировкой).
  // Если на доске активен тур «Пасс/Хочу ходить» — ход только победителя.
  applyPhantomIntent(ctl, intent) {
    const games = this.duelPhantomGames || [];
    for (let gi = 0; gi < games.length; gi++) {
      const pg = games[gi];
      if (pg.status !== 'playing') continue;
      const e = pg.engine;
      const p = e.getPiece(intent.fromRow, intent.fromCol);
      if (!p || (p.ctl || p.owner) !== ctl) continue;
      if (e.turn !== p.color) return false;
      if (this.passActive('phantom', gi) && !this.passAllowsClick('phantom', gi, ctl)) return false;
      if (!pg.getLegalMoves(intent.fromRow, intent.fromCol).some(m => m.row === intent.toRow && m.col === intent.toCol)) return false;
      const res = pg.makeMove(intent.fromRow, intent.fromCol, intent.toRow, intent.toCol);
      if (!res) return false;
      this.passCloseRound('phantom', gi);
      this.afterPhantomMove(pg, res);
      return true;
    }
    return false;
  }

  // Уровень Смертных: фигура кластера owner=vicOwner, очередь лагеря.
  // Если активен тур «Пасс/Хочу ходить» — ход только победителя.
  applyMortalIntent(vicOwner, intent) {
    const mg = this.duelMortalGame;
    if (!mg || mg.status !== 'playing') return false;
    const e = mg.engine;
    const p = e.getPiece(intent.fromRow, intent.fromCol);
    if (!p || p.owner !== vicOwner) return false;
    if (e.turn !== p.color) return false;
    if (this.passActive('mortal', 0) && !this.passAllowsClick('mortal', 0, vicOwner)) return false;
    if (!e.getMovesRaw(intent.fromRow, intent.fromCol).some(m => m.row === intent.toRow && m.col === intent.toCol)) return false;
    const res = mg.makeMove(intent.fromRow, intent.fromCol, intent.toRow, intent.toCol);
    if (!res) return false;
    this.passCloseRound('mortal', 0);
    this.afterMortalMove(mg, res);
    return true;
  }

  // Журнал + межуровневые каскады после хода на доске Кармы
  afterPhantomMove(pg, res) {
    if (res.castled) this.addLog('[Фантомный мир ' + pg.gameNum + '] Рокировка! Король и ладья изменились местами.', 'log-rank');
    if (res.captured) this.addLog('[Фантомный мир ' + pg.gameNum + '] срублено: ' + PIECES[res.captured.type].name + '!', 'log-capture');
    if (res.promoted) this.addLog('[Фантомный мир ' + pg.gameNum + '] Превращение пешки в Ферзя!', 'log-rank');
    // Карма снесена → Бог падает → наместник падает → свита понижается
    if (res.karmaDestroyed) this.onKarmaDestroyed(res.karmaDestroyed, pg.gameNum);
    if (pg.status === 'finished') {
      const winName = pg.winner === 'w' ? 'белые' : 'чёрные';
      this.addLog('[Фантомный мир ' + pg.gameNum + '] партия завершена! Победа: ' + winName, 'log-rank');
    }
    this.checkDuelOverAll();
  }

  // Журнал + каскады после хода на доске Смертных
  afterMortalMove(mg, res) {
    if (res.captured) this.addLog('[Смертные] срублено: ' + PIECES[res.captured.type].name + '!', 'log-capture');
    if (res.demoted && res.demoted.length) {
      const names = res.demoted.map(d => PIECES[d.from].name + '→' + PIECES[d.to].name).join(', ');
      this.addLog('[Смертные] пал наместник! Свита лишена благословения и понижена: ' + names, 'log-rank');
    }
    // Срублен наместник → его Бог лишается Покровительства и падает
    if (res.captured && res.captured.type === 'K' && res.captured.godId) {
      this.onViceroyCaptured(res.captured.owner);
    }
    if (mg.status === 'finished') {
      const winName = mg.winner === 'w' ? 'белые' : 'чёрные';
      this.addLog('[Смертные] партия завершена! Победа: ' + winName, 'log-rank');
    }
    this.checkDuelOverAll();
  }

  // Симулятор водит ботов на всех трёх уровнях дуэли (по одному ходу за тик
  // на каждой доске). Очерёдность: на каждой доске строго по очереди лагерей.
  // Доски с активным туром «Пасс/Хочу ходить» боты НЕ трогают — их ход
  // решает ролл (passTick/passBotMove).
  driveBotMoves() {
    if (this.netMode !== 'sim' || this.duelOver || !this.duelGames) return false;
    const slots = this.net && this.net.slotsView;
    if (!slots) return false;
    let moved = false;
    for (let gi = 0; gi < this.duelGames.length; gi++) {
      if (this.passActive('god', gi)) continue;
      if (this.driveGodBots(slots, gi)) moved = true;
    }
    if (this.net.campDuel) {
      for (let gi = 0; gi < (this.duelPhantomGames || []).length; gi++) {
        if (this.passActive('phantom', gi)) continue;
        if (this.drivePhantomBots(slots, gi)) moved = true;
      }
      if (!this.passActive('mortal', 0) && this.driveMortalBots(slots)) moved = true;
    }
    return moved;
  }

  // Уровень Богов: боты водятся по owner (H/G + слот лобби). gi — индекс доски.
  driveGodBots(slots, gi) {
    if (!this._turnAt) this._turnAt = [];
    const BOT_GRACE_MS = 15000;
    const slotOf = (owner) => {
      const side = owner[0] === 'H' ? 'host' : 'guest';
      const list = slots[side] || [];
      return list[Number(owner.slice(1))];
    };
    let moved = false;
    const gg = this.duelGames[gi];
    if (!gg || gg.status !== 'playing') return false;
    const e = gg.engine;
    const color = e.turn;
    // Время начала текущего хода (сбрасывается после каждого хода)
    const mark = this._turnAt[gi];
    if (!mark || mark.color !== color || mark.move !== gg.moveCount) {
      this._turnAt[gi] = { color, move: gg.moveCount, at: Date.now() };
    }
    // У лагеря, чья очередь, нет ни одного хода — пропускаем ход
    if (e.getAllLegalMoves(color).length === 0) {
      e.turn = color === 'w' ? 'b' : 'w';
      moved = true;
      return moved;
    }
    // Пока в очереди есть живой человек с ходом — боты не торопят его (15 сек)
    let humanAlive = false;
    for (let r = 0; r < e.size && !humanAlive; r++)
      for (let c = 0; c < e.size && !humanAlive; c++) {
        const p = e.getPiece(r, c);
        if (p && p.color === color && p.owner) {
          const s = slotOf(p.owner);
          if (s && s.kind === 'human' && s.online && e.getMoves(r, c).length > 0) humanAlive = true;
        }
      }
    if (humanAlive && Date.now() - this._turnAt[gi].at < BOT_GRACE_MS) return false;
    const owners = [];
    for (let r = 0; r < e.size; r++)
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (p && p.color === color && p.owner && slotOf(p.owner) &&
            slotOf(p.owner).kind === 'bot' && owners.indexOf(p.owner) < 0) owners.push(p.owner);
      }
    for (let i = owners.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      const t = owners[i]; owners[i] = owners[j]; owners[j] = t;
    }
    for (const owner of owners) {
      const mv = new ChessAI(e).getBestMove(null, owner);
      if (!mv) continue;
      const res = e.executeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
      gg.moveCount++;
      if (res.captured) {
        this.addLog(`[${gg.name}] Бот срубил: ${PIECES[res.captured.type].name}!`, 'log-capture');
        if (res.captured.godId) {
          const gameNum = parseInt(gg.name.replace(/\D/g, ''));
          this.onGodCapturedAtGodLevel(res.captured.godId, gameNum);
        }
      }
      this.checkDuelGameEnd(gg);
      moved = true;
      break;
    }
    return moved;
  }

  // Уровень Кармы: боты водятся по ctl (H/G + слот команды Фантомных). gi — индекс доски.
  drivePhantomBots(slots, gi) {
    if (!this.duelPhantomGames) return false;
    if (!this._turnAtPh) this._turnAtPh = [];
    const BOT_GRACE_MS = 15000;
    let moved = false;
    const pg = this.duelPhantomGames[gi];
    if (!pg || pg.status !== 'playing') return false;
    const e = pg.engine;
    const color = e.turn;
    const prefix = color === 'b' ? 'H' : 'G'; // хозяин = чёрные, гость = белые
    const roster = color === 'b' ? (slots.hostPhantom || []) : (slots.guestPhantom || []);
    const mark = this._turnAtPh[gi];
    if (!mark || mark.color !== color || mark.move !== pg.moveCount) {
      this._turnAtPh[gi] = { color, move: pg.moveCount, at: Date.now() };
    }
    // У лагеря, чья очередь, нет ни одного хода — пропускаем ход
    if (!this.phantomColorHasMoves(pg, color)) {
      e.turn = color === 'w' ? 'b' : 'w';
      moved = true;
      return moved;
    }
    // Пока в очереди живой человек с ходом — боты не торопят его (15 сек)
    let humanAlive = false;
    for (let s = 0; s < roster.length && !humanAlive; s++) {
      const sl = roster[s];
      if (sl && sl.kind === 'human' && sl.online && this.ctlHasMoves(pg, prefix + s)) humanAlive = true;
    }
    if (humanAlive && Date.now() - this._turnAtPh[gi].at < BOT_GRACE_MS) return false;
    // Ход бота: один за тик на доску
    for (let s = 0; s < roster.length; s++) {
      const sl = roster[s];
      if (!sl || sl.kind !== 'bot') continue;
      const mv = this.duelBotPick(e, prefix + s, (r, c) => pg.getLegalMoves(r, c));
      if (!mv) continue;
      const res = pg.makeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
      if (!res) continue;
      this.afterPhantomMove(pg, res);
      moved = true;
      break;
    }
    return moved;
  }

  // Уровень Смертных: боты водятся наместниками (кластер owner 'V'+idx).
  // Вызывается только когда тур «Пасс/Хочу ходить» не активен (driveBotMoves).
  driveMortalBots(slots) {
    const mg = this.duelMortalGame;
    if (!mg || mg.status !== 'playing') return false;
    const e = mg.engine;
    const color = e.turn;
    const isHost = color === 'b'; // хозяин = чёрный лагерь
    const roster = isHost ? (slots.hostMortal || []) : (slots.guestMortal || []);
    if (!this._turnAtM || this._turnAtM.color !== color || this._turnAtM.move !== mg.moveCount) {
      this._turnAtM = { color, move: mg.moveCount, at: Date.now() };
    }
    // У лагеря, чья очередь, нет ни одного хода — пропускаем ход
    if (!this.mortalColorHasMoves(mg, color)) {
      e.turn = color === 'w' ? 'b' : 'w';
      return true;
    }
    // Пока в очереди живой наместник с ходом — боты не торопят его (15 сек)
    let humanAlive = false;
    for (let i = 0; i < roster.length && !humanAlive; i++) {
      const sl = roster[i];
      const vic = (isHost ? 24 : 0) + i;
      if (sl && sl.kind === 'human' && sl.online && this.mortalClusterHasMoves(mg, 'V' + vic)) humanAlive = true;
    }
    if (humanAlive && Date.now() - this._turnAtM.at < 15000) return false;
    // Ход бота: один за тик
    for (let i = 0; i < roster.length; i++) {
      const sl = roster[i];
      if (!sl || sl.kind !== 'bot') continue;
      const vic = (isHost ? 24 : 0) + i;
      const mv = this.duelBotPick(e, 'V' + vic);
      if (!mv) continue;
      const res = mg.makeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
      if (!res) continue;
      this.afterMortalMove(mg, res);
      return true;
    }
    return false;
  }

  // Универсальный выбор хода бота: лучший ход среди фигур, управляемых
  // ctlOwner. Оценка: захват (по ценности фигуры), продвижение пешки, центр.
  // movesFn(r,c) — легальные ходы фигуры (для Кармы getLegalMoves с рокировкой,
  // для Смертных getMovesRaw — без правила шаха).
  duelBotPick(e, ctlOwner, movesFn) {
    const getMoves = movesFn || ((r, c) => e.getMovesRaw(r, c));
    let best = null, bestScore = -Infinity;
    for (let r = 0; r < e.size; r++) {
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (!p || (p.ctl || p.owner) !== ctlOwner) continue;
        for (const m of getMoves(r, c)) {
          const cap = e.getPiece(m.row, m.col);
          let score = Math.random() * 1.5;
          if (cap) score += (PIECES[cap.type] ? PIECES[cap.type].value : 1) * 10;
          if (p.type === 'P') {
            const promoRow = ((p.color === 'w') !== e.flipped) ? 0 : e.size - 1;
            if (m.row === promoRow) score += 150;
            else score += (e.size - Math.abs(m.row - promoRow)) * 2;
          }
          score -= (Math.abs(m.row - e.size / 2) + Math.abs(m.col - e.size / 2)) * 0.05;
          if (score > bestScore) {
            bestScore = score;
            best = { fromRow: r, fromCol: c, toRow: m.row, toCol: m.col };
          }
        }
      }
    }
    return best;
  }

  // Есть ли ход у фигуры с ctl=ctl? (Карма)
  ctlHasMoves(pg, ctl) {
    const e = pg.engine;
    for (let r = 0; r < e.size; r++)
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (p && (p.ctl || p.owner) === ctl && pg.getLegalMoves(r, c).length > 0) return true;
      }
    return false;
  }

  // Есть ли у лагеря (цвет) хотя бы один ход? (Карма)
  phantomColorHasMoves(pg, color) {
    const e = pg.engine;
    for (let r = 0; r < e.size; r++)
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (p && p.color === color && pg.getLegalMoves(r, c).length > 0) return true;
      }
    return false;
  }

  // Есть ли ход у кластера наместника (owner)? (Смертные)
  mortalClusterHasMoves(mg, vicOwner) {
    const e = mg.engine;
    for (let r = 0; r < e.size; r++)
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (p && p.owner === vicOwner && e.getMovesRaw(r, c).length > 0) return true;
      }
    return false;
  }

  // Есть ли у лагеря (цвет) хотя бы один ход? (Смертные)
  mortalColorHasMoves(mg, color) {
    const e = mg.engine;
    for (let r = 0; r < e.size; r++)
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (p && p.color === color && e.getMovesRaw(r, c).length > 0) return true;
      }
    return false;
  }

  // Игра завершена при полном истреблении лагеря (на конкретной доске)
  checkDuelGameEnd(gg) {
    if (gg.status !== 'playing') return;
    const b = gg.engine.countPieces('b');
    const w = gg.engine.countPieces('w');
    if (b === 0 || w === 0) {
      gg.status = 'finished';
      gg.winner = b === 0 ? 'w' : 'b';
      this.addLog(`[${gg.name}] Партия завершена!`, 'log-rank');
    }
    this.checkDuelOverAll();
  }

  // Дуэль окончена, когда завершены все активные доски (в дуэли лагерёв —
  // три уровня: 6 Богов + 6 Кармы + 1 Смертных). Победа — лагерю, взявшему
  // больше досок.
  checkDuelOverAll() {
    if (this.duelOver) return;
    const all = (this.duelGames || []).slice();
    if (this.net && this.net.campDuel) {
      (this.duelPhantomGames || []).forEach(g => all.push(g));
      if (this.duelMortalGame) all.push(this.duelMortalGame);
    }
    if (!all.length || !all.every(g => g.status === 'finished')) return;
    const hostWins = all.filter(g => g.winner === 'b').length;
    const guestWins = all.filter(g => g.winner === 'w').length;
    this.duelOver = hostWins >= guestWins ? 'host' : 'guest';
    this.addLog(`ДУЭЛЬ ОКОНЧЕНА: ${hostWins} — ${guestWins}`, 'log-rank');
  }

  // Снимок состояния дуэли (симулятор → гостям), формат v2:
  // { v:2, gods:[6 досок Богов], phantoms:[6 досок Кармы], mortal:{доска Смертных} }.
  // Карточка доски: { board, turn, status, winner, moveCount }; клеткаboard —
  // [type, color, owner, id, ctl, godId] (ctl — управляющий слот для фигур
  // Кармы, godId — привязка к Богу для подсветки Кармы и подсказок).
  buildSnapshot() {
    const serGame = (game) => {
      const e = game.engine;
      const rows = [];
      for (let r = 0; r < e.size; r++) {
        const row = [];
        for (let c = 0; c < e.size; c++) {
          const p = e.board[r][c];
          row.push(p ? [p.type, p.color, p.owner || '', p.id || '', p.ctl || '', p.godId || ''] : null);
        }
        rows.push(row);
      }
      return {
        board: rows,
        turn: e.turn,
        status: game.status,
        winner: game.winner || null,
        moveCount: game.moveCount,
      };
    };
    const campDuel = this.net && this.net.campDuel;
    return {
      v: 2,
      gods: (this.duelGames || []).map(serGame),
      phantoms: campDuel ? (this.duelPhantomGames || []).map(serGame) : [],
      mortal: campDuel && this.duelMortalGame ? serGame(this.duelMortalGame) : null,
      pass: this.buildPassSnapshot(),
    };
  }

  // Сериализация туров «Пасс/Хочу ходить» (симулятор → гостям)
  buildPassSnapshot() {
    const ser = (st) => st ? {
      phase: st.phase, votes: st.votes, rolls: st.rolls, lastRolls: st.lastRolls || {},
      roundNo: st.roundNo, deadline: st.deadline, resolveAt: st.resolveAt, winner: st.winner || null,
    } : null;
    return {
      god: (this.passState ? this.passState.god : []).map(ser),
      phantom: (this.passState ? this.passState.phantom : []).map(ser),
      mortal: ser(this.passState && this.passState.mortal),
    };
  }

  // Гость: применить туры «Пасс/Хочу ходить» из снимка. Состояние туров
  // авторитетно у симулятора — гость только отображает его и голосует
  // (голос уезжает на сервер в составе намерения/опроса и возвращается
  // в следующем снимке).
  applyPassSnapshot(ps) {
    if (!ps || !this.passState) return;
    const ap = (st, d) => {
      if (!st || !d) return;
      st.phase = d.phase || 'idle';
      st.votes = d.votes || {};
      st.rolls = d.rolls || {};
      st.lastRolls = d.lastRolls || {};
      st.roundNo = d.roundNo || 0;
      st.deadline = d.deadline || 0;
      st.resolveAt = d.resolveAt || 0;
      st.winner = d.winner || null;
    };
    (ps.god || []).forEach((d, i) => ap(this.passState.god[i], d));
    (ps.phantom || []).forEach((d, i) => ap(this.passState.phantom[i], d));
    ap(this.passState.mortal, ps.mortal);
  }

  // Гость: отправить свой голос «Пасс/Хочу ходить» симулятору через
  // существующий канал намерений (sendIntent) — сервер не меняется.
  // level: 'god' | 'phantom' | 'mortal'.
  passSendVote(level, gi, mover, vote) {
    if (!this.net || !this.net.duelId) return;
    this.net.sendIntent({ level, pass: { gi, vote: !!vote } });
  }

  // Гость: восстановить доски из снимка (v2 или старый массив из 6 досок Богов)
  applySnapshot(snap) {
    if (!snap || !this.duelGames) return;
    // Старый формат (v1): массив из 6 досок Уровня Богов
    if (Array.isArray(snap)) {
      const deserV1 = (e, rows) => {
        e.initBoard();
        for (let r = 0; r < rows.length; r++)
          for (let c = 0; c < rows[r].length; c++) {
            const cell = rows[r][c];
            if (cell) e.board[r][c] = { type: cell[0], color: cell[1], owner: cell[2] || null, id: cell[3] || null };
          }
      };
      snap.forEach((g, i) => {
        if (!this.duelGames[i]) return;
        deserV1(this.duelGames[i].engine, g.board);
        this.duelGames[i].engine.turn = g.turn === 'b' ? 'b' : 'w';
        this.duelGames[i].status = g.status;
        this.duelGames[i].winner = g.winner || null;
        this.duelGames[i].moveCount = g.moveCount;
      });
      this.checkDuelOverAll();
      return;
    }
    if (snap.v !== 2) return;
    const deser = (e, rows) => {
      e.initBoard();
      for (let r = 0; r < rows.length; r++)
        for (let c = 0; c < rows[r].length; c++) {
          const cell = rows[r][c];
          if (cell) e.board[r][c] = { type: cell[0], color: cell[1], owner: cell[2] || null, id: cell[3] || null, ctl: cell[4] || null, godId: cell[5] || null };
        }
    };
    const applyGame = (game, data) => {
      if (!game || !data) return;
      deser(game.engine, data.board);
      // Очерёдность приходит из снимка — иначе очередь застынет навсегда
      game.engine.turn = data.turn === 'b' ? 'b' : 'w';
      game.status = data.status;
      game.winner = data.winner || null;
      game.moveCount = data.moveCount;
    };
    (snap.gods || []).forEach((g, i) => applyGame(this.duelGames[i], g));
    (snap.phantoms || []).forEach((g, i) => applyGame(this.duelPhantomGames && this.duelPhantomGames[i], g));
    if (snap.mortal) applyGame(this.duelMortalGame, snap.mortal);
    if (snap.pass) this.applyPassSnapshot(snap.pass);
    // Перепроверка выделений после синхронизации
    if (this.selected) {
      const gg = this.duelGames[this.selected.game];
      const p = gg && gg.engine.getPiece(this.selected.row, this.selected.col);
      if (!p || p.owner !== this.myDuelOwner('god') || gg.status !== 'playing' || gg.engine.turn !== p.color) {
        this.selected = null;
        this.legalMoves = [];
      }
    }
    if (this.phantomSelected) {
      const pg = this.duelPhantomGames && this.duelPhantomGames[this.phantomSelected.game];
      const p = pg && pg.engine.getPiece(this.phantomSelected.row, this.phantomSelected.col);
      if (!p || (p.ctl || p.owner) !== this.myDuelOwner('phantom') || pg.status !== 'playing' || pg.engine.turn !== p.color) {
        this.phantomSelected = null;
        this.phantomLegalMoves = [];
      }
    }
    if (this.mortalSelected && this.duelMortalGame) {
      const p = this.duelMortalGame.engine.getPiece(this.mortalSelected.row, this.mortalSelected.col);
      if (!p || p.owner !== this.myDuelOwner('mortal') || this.duelMortalGame.status !== 'playing' || this.duelMortalGame.engine.turn !== p.color) {
        this.mortalSelected = null;
        this.mortalLegalMoves = [];
      }
    }
    // Гость тоже узнаёт об окончании дуэли (симулятор шлёт статусы партий)
    this.checkDuelOverAll();
  }

  // ----------------------------------------------------------
  // ПАСС / Я ХОЧУ ХОДИТЬ (все уровни)
  // Каждый игрок, который МОЖЕТ ходить в текущем туре, выбирает:
  // ходить или Пасс. Если хотят ходить несколько — ролл между ними;
  // если никто не хочет — тоже ролл; при равенстве максимального
  // значения победители роллятся между собой, остальные остаются
  // в предыдущем туре и в ролле больше не участвуют. Все решения
  // принимаются АВТОРОЛЛОМ по таймеру — вписывать ничего не нужно.
  // ----------------------------------------------------------
  initPassSystem() {
    this.PASS_WINDOW_MS = 5000;   // решение «Пасс / Я хочу ходить»: не нажал = автоматически Пасс
    this.PASS_MOVE_MS = 5000;     // таймер хода победителю: не сходил за 5 с — ход за тебя делает ИИ
    this.PASS_RESULT_MS = 1500;   // пауза на показ результата ролла (бот ходит сразу после неё)
    const newState = () => ({ phase: 'idle', votes: {}, rolls: {}, lastRolls: {}, roundNo: 0, deadline: 0, resolveAt: 0, graceAt: 0, winner: null });
    this.passState = {
      god: [1, 2, 3, 4, 5, 6].map(newState),
      phantom: [1, 2, 3, 4, 5, 6].map(newState),
      mortal: newState(),
    };
    this._passTimer = setInterval(() => this.passTick(), 500);
  }

  passGames(level) {
    if (level === 'god') return (this.netMode ? this.duelGames : this.godGames) || [];
    if (level === 'phantom') {
      const gs = this.netMode ? this.duelPhantomGames : this.phantomGames;
      return gs || [];
    }
    const mg = this.netMode ? this.duelMortalGame : this.mortalGame;
    return mg ? [mg] : [];
  }

  passStateOf(level, gi) {
    const st = this.passState;
    if (!st) return null;
    if (level === 'mortal') return st.mortal;
    if (level === 'phantom') return st.phantom[gi] || null;
    return st.god[gi] || null;
  }

  // Игроки (владельцы фигур), которые МОГУТ ходить в текущем туре уровня
  passMovers(level, gi) {
    const games = this.passGames(level);
    const g = games[gi];
    if (!g || g.status !== 'playing') return [];
    const e = g.engine;
    const keyOf = (p) => (level === 'god' ? p.owner : level === 'phantom' ? (p.ctl || p.owner) : p.owner);
    const movers = [];
    for (let r = 0; r < e.size; r++) {
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (!p || p.color !== e.turn) continue;
        const legal = level === 'phantom' ? g.getLegalMoves(r, c) : (level === 'god' ? e.getMoves(r, c) : e.getMovesRaw(r, c));
        if (!legal.length) continue;
        const k = keyOf(p);
        if (k && movers.indexOf(k) < 0) movers.push(k);
      }
    }
    return movers;
  }

  // Слот, управляющий игроком-идентификатором mover на данном уровне.
  // god: H/G+слот лобби → slots.host/guest; phantom: H/G+слот команды
  // Фантомных → slots.hostPhantom/guestPhantom (96 слотов); mortal: V{vic}
  // → slots.hostMortal/guestMortal (24 наместника; vic=(host?24:0)+i).
  passSlotOf(level, mover) {
    const slots = this.net && this.net.slotsView;
    if (!slots || !mover) return null;
    if (level === 'god') {
      const side = mover[0] === 'H' ? 'host' : 'guest';
      return (slots[side] || [])[Number(mover.slice(1))] || null;
    }
    if (level === 'phantom') {
      const roster = mover[0] === 'H' ? (slots.hostPhantom || []) : (slots.guestPhantom || []);
      return roster[Number(mover.slice(1))] || null;
    }
    if (level === 'mortal') {
      const vic = Number(String(mover).slice(1));
      if (isNaN(vic)) return null;
      const isHost = vic >= 24;
      const roster = isHost ? (slots.hostMortal || []) : (slots.guestMortal || []);
      return roster[vic - (isHost ? 24 : 0)] || null;
    }
    return null;
  }

  // Живой ли человек управляет этим игроком-идентификатором на уровне
  passMoverIsHuman(level, mover) {
    const sl = this.passSlotOf(level, mover);
    return !!(sl && sl.kind === 'human' && sl.online);
  }

  // Живые люди, которые МОГУТ ходить в текущем туре уровня: [{mover}].
  // Берём тех же movers, что и тур (passMovers), и оставляем только тех,
  // чей слот — живой человек (иначе доску водит обычный драйвер ботов).
  passLivingHumans(level, gi) {
    if (!this.net || !this.net.slotsView) return [];
    return this.passMovers(level, gi)
      .filter(m => this.passMoverIsHuman(level, m))
      .map(m => ({ mover: m }));
  }

  // Запустить тур «Пасс/Хочу ходить» для уровня (одной доски)
  passOpenRound(level, gi) {
    const st = this.passStateOf(level, gi);
    if (!st || st.phase !== 'idle') return;
    const movers = this.passMovers(level, gi);
    if (!movers.length) return;
    st.phase = 'voting';
    st.votes = {};
    st.rolls = {};
    st.roundNo = 0;
    st.graceAt = 0;
    st.deadline = Date.now() + this.PASS_WINDOW_MS;
    this.addLog('🕐 Уровень ' + (level === 'god' ? 'Богов' : level === 'phantom' ? 'Кармы (мир ' + (gi + 1) + ')' : 'Смертных') +
      ': кто хочет ходить — выбор «Пасс / Я хочу ходить» (' + Math.round(this.PASS_WINDOW_MS / 1000) + ' с; не нажал = автоматически Пасс).', 'log-match');
    this.renderAll();
  }

  // Голос игрока: true = хочу ходить, false = Пасс
  passVote(level, gi, mover, want) {
    const st = this.passStateOf(level, gi);
    if (!st || st.phase !== 'voting') return;
    if (st.votes[mover] !== undefined) return; // голос уже дан
    st.votes[mover] = !!want;
    this.renderAll();
  }

  // Голос от гостя: авторитет у симулятора, но гость тоже фиксирует его
  // локально, чтобы кнопка не мигала до следующего снимка
  passVoteLocal(level, gi, mover, want) {
    const st = this.passStateOf(level, gi);
    if (!st || st.phase !== 'voting') return;
    if (st.votes[mover] === undefined) st.votes[mover] = !!want;
  }

  // Игроки, ещё не давшие голос (в текущем туре)
  passPendingVoters(level, gi) {
    const st = this.passStateOf(level, gi);
    if (!st || st.phase !== 'voting') return [];
    return this.passMovers(level, gi).filter(m => st.votes[m] === undefined);
  }

  // Разрешить тур: кто ходит. Все решения — АВТОРОЛЛОМ.
  // st.rolls хранит {mover: roll} ТЕКУЩЕГО раунда; st.lastRolls — броски
  // предыдущего раунда (для панели). Равные максимумы → перерброс только
  // между победителями раунда; остальные остаются в предыдущем туре.
  passResolveRound(level, gi) {
    const st = this.passStateOf(level, gi);
    if (!st) return;
    const movers = this.passMovers(level, gi);
    if (!movers.length) { st.phase = 'idle'; return; }
    const nm = (k) => this.passMoverName(level, k);
    st.roundNo++;
    st.lastRolls = st.rolls;
    st.rolls = {};
    if (st.phase === 'voting') {
      // Нет ответа за окно — АВТОРОЛЛ за отсутствующего (Пасс)
      for (const m of movers) if (st.votes[m] === undefined) st.votes[m] = false;
      const want = movers.filter(m => st.votes[m]);
      if (want.length === 0) {
        this.addLog('🎲 Уровень ' + this.passLevelName(level, gi) +
          ': никто не хочет ходить — ролл между всеми, кто может ходить.', 'log-match');
        for (const m of movers) st.rolls[m] = rollDice();
      } else if (want.length === 1) {
        st.rolls[want[0]] = 6; // единственный хотевший — ходит без ролла
        this.addLog('✋ ' + nm(want[0]) + ' хочет ходить — ходит ' + nm(want[0]) + '.', 'log-match');
      } else {
        this.addLog('🎲 Несколько хотят ходить (' + want.map(nm).join(', ') + ') — ролл между ними.', 'log-match');
        for (const m of want) st.rolls[m] = rollDice();
      }
    }
    // Победитель раунда: максимум броска среди участников этого раунда.
    // Равные максимумы → эти игроки роллятся между собой (повторяем,
    // пока не останется один максимум); остальные остаются в предыдущем
    // туре и в перербросе больше не участвуют.
    const participants = Object.keys(st.rolls);
    let maxV = 0;
    for (const m of participants) maxV = Math.max(maxV, st.rolls[m]);
    let winners = participants.filter(m => st.rolls[m] === maxV);
    let guard = 0;
    while (winners.length > 1 && guard < 12) {
      guard++;
      this.addLog('🎲 Ровно по ' + maxV + ' у ' + winners.map(nm).join(', ') +
        ' — ролл между ними; остальные остаются в предыдущем туре и в ролле не участвуют.', 'log-match');
      const tied = winners.slice();
      const rr = {};
      for (const m of tied) rr[m] = rollDice();
      st.rolls = rr;
      let mx = 0;
      for (const m of tied) mx = Math.max(mx, rr[m]);
      winners = tied.filter(m => rr[m] === mx);
      maxV = mx;
    }
    if (winners.length > 1) {
      // Страховка: равенство не разрешилось — решаем жребием
      winners = [winners[Math.floor(Math.random() * winners.length)]];
      this.addLog('🎲 Равенство не разрешилось — жребий: ходит ' + nm(winners[0]) + '.', 'log-match');
    }
    st.phase = 'chosen';
    st.winner = winners[0];
    st.graceAt = 0;
    // Таймер хода = 5 секунд. Победитель-человек успевает сделать ход сам;
    // не сходил за 5 с — ход за него делает ИИ (passExecuteMove → passBotMove).
    // Победитель-бот ходит сразу после короткой паузы показа результата.
    const isHumanWinner = this.passMoverIsHuman(level, st.winner);
    st.resolveAt = Date.now() + (isHumanWinner ? this.PASS_MOVE_MS : this.PASS_RESULT_MS);
    this.addLog('🎲 Ролл: ' + Object.keys(st.rolls).map(m => nm(m) + ' ' + st.rolls[m]).join(' · ') +
      ' → ходит ' + nm(st.winner) + (isHumanWinner ? ' (5 с на ход, иначе ИИ)' : '') + '.', 'log-rank');
    this.renderAll();
  }

  passLevelName(level, gi) {
    if (level === 'god') return 'Богов';
    if (level === 'phantom') return 'Кармы (мир ' + (gi + 1) + ')';
    return 'Смертных';
  }

  // Отображаемое имя игрока-идентификатора на уровне. level нужен, потому что
  // префиксы H/G встречаются и на Богов (слот лобби), и на Карме (слот команды
  // Фантомных); V{vic} — наместник Смертных (показываем 1-based через vicLabel).
  passMoverName(level, m) {
    if (!m) return '?';
    const sl = this.passSlotOf(level, m);
    const base = m[0] === 'V' ? vicLabel(m) : (sl && sl.name ? sl.name : m);
    return base + (sl && sl.kind === 'bot' ? ' 🤖' : '');
  }

  // Тик: таймеры туров «Пасс/Хочу ходить» + автооткрытие туров.
  // Тур открывается, когда на доске ход лагеря, в котором есть живой
  // человек (иначе доску водит обычный драйвер ботов — без туров).
  passTick() {
    if (!this.passState || !this.netMode) return;
    let changed = false;
    // Все доски всех уровней: 6 игр Богов + 6 фантомных миров + Смертные
    const levels = [];
    for (let i = 0; i < this.passGames('god').length; i++) levels.push(['god', i]);
    for (let i = 0; i < this.passGames('phantom').length; i++) levels.push(['phantom', i]);
    if (this.passGames('mortal').length) levels.push(['mortal', 0]);
    for (const [level, gi] of levels) {
      const st = this.passStateOf(level, gi);
      if (!st) continue;
      if (st.phase === 'idle') {
        this.passMaybeOpenRound(level, gi);
        continue;
      }
      const now = Date.now();
      if (this.netMode !== 'sim') continue; // гость: туры разрешает симулятор
      if (st.phase === 'voting' && now >= st.deadline) {
        this.passResolveRound(level, gi);
        changed = true;
      } else if (st.phase === 'chosen' && now >= st.resolveAt) {
        // Таймер хода истёк: победитель-человек не успел — ход за него делает ИИ
        // (если он успел сходить, тур уже закрыт и сюда мы не попадём).
        this.passExecuteMove(level, gi);
        changed = true;
      }
    }
    if (changed && this.netMode === 'sim' && this.net && this.net.schedulePush) this.net.schedulePush();
    // Панель перерисовываем всегда (у гостя — по снимку симулятора)
    this.renderPassPanel();
  }

  // Открыть тур, если доска ждёт решения: ход лагеря, в котором ЕСТЬ
  // живой человек, который может ходить (иначе доску водит драйвер ботов).
  passMaybeOpenRound(level, gi) {
    const games = this.passGames(level);
    const g = games[gi];
    if (!g || g.status !== 'playing') return;
    const humans = this.passLivingHumans(level, gi);
    if (!humans.length) return;
    const anyHumanMove = humans.some(h => this.passMoverHasMoves(level, gi, h.mover));
    if (!anyHumanMove) return;
    this.passOpenRound(level, gi);
  }

  // Может ли конкретный игрок (mover) сделать хоть один ход в текущей позиции
  passMoverHasMoves(level, gi, mover) {
    const games = this.passGames(level);
    const g = games[gi];
    if (!g || g.status !== 'playing') return false;
    const e = g.engine;
    for (let r = 0; r < e.size; r++) {
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (!p || p.color !== e.turn) continue;
        const key = level === 'god' ? p.owner : level === 'phantom' ? (p.ctl || p.owner) : p.owner;
        if (key !== mover) continue;
        const legal = level === 'phantom' ? g.getLegalMoves(r, c) : (level === 'god' ? e.getMoves(r, c) : e.getMovesRaw(r, c));
        if (legal.length) return true;
      }
    }
    return false;
  }

  // Исполнить победивший ход: в сетевом режиме симулятора ход делает
  // бот-победитель; у гостя победитель просто получает право клика
  // (клик по фигуре шлёт намерение, симулятор его применит).
  // ВАЖНО: тур НЕ закрывается до самого хода — иначе симулятор успеет
  // сходить драйвером ботов раньше победителя ролла.
  passExecuteMove(level, gi) {
    const st = this.passStateOf(level, gi);
    if (!st || st.phase !== 'chosen') return;
    const winner = st.winner;
    if (this.netMode === 'sim') {
      const ok = this.passBotMove(level, gi, winner);
      if (ok) this.passCloseRound(level, gi);
      this.renderAll();
      return;
    }
    // Гость: победитель определён — клик по его фигуре делает ход.
    // Тур закрывается после применения намерения (applyDuelIntent).
    this.renderAll();
  }



  // Ход бота-победителя (симулятор)
  passBotMove(level, gi, winner) {
    const games = this.passGames(level);
    const g = games[gi];
    if (!g || g.status !== 'playing') return;
    const e = g.engine;
    let best = null, bestScore = -Infinity;
    const movesFn = level === 'phantom' ? ((r, c) => g.getLegalMoves(r, c)) : (level === 'god' ? ((r, c) => e.getMoves(r, c)) : ((r, c) => e.getMovesRaw(r, c)));
    for (let r = 0; r < e.size; r++) {
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (!p || p.color !== e.turn) continue;
        const key = level === 'god' ? p.owner : level === 'phantom' ? (p.ctl || p.owner) : p.owner;
        if (key !== winner) continue;
        for (const m of movesFn(r, c)) {
          const cap = e.getPiece(m.row, m.col);
          let score = Math.random() * 1.5;
          if (cap) score += (PIECES[cap.type] ? PIECES[cap.type].value : 1) * 10;
          if (score > bestScore) { bestScore = score; best = { fromRow: r, fromCol: c, toRow: m.row, toCol: m.col }; }
        }
      }
    }
    if (!best) return false;
    this.passApplyMove(level, gi, best);
    return true;
  }

  // Применить ход победившего игрока (общий для бота и намерения гостя)
  passApplyMove(level, gi, mv) {
    const games = this.passGames(level);
    const g = games[gi];
    if (!g || g.status !== 'playing') return false;
    const e = g.engine;
    let res = null;
    if (level === 'god') {
      res = e.executeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
      g.moveCount++;
      if (res.captured && res.captured.godId) {
        const gameNum = parseInt(g.name.replace(/\D/g, ''));
        this.onGodCapturedAtGodLevel(res.captured.godId, gameNum);
      }
      this.checkDuelGameEnd(g);
    } else if (level === 'phantom') {
      res = g.makeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
      if (!res) return false;
      if (this.netMode === 'sim') this.afterPhantomMove(g, res);
      else {
        if (res.karmaDestroyed) this.onKarmaDestroyed(res.karmaDestroyed, g.gameNum);
        if (g.status === 'finished') this.addLog('[Фантомный мир ' + g.gameNum + '] партия завершена!', 'log-rank');
      }
      if (g.status === 'playing' && g.moveCount % 8 === 0) this.godAutoMove(g.gameNum);
    } else {
      res = g.makeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
      if (!res) return false;
      if (this.netMode === 'sim') this.afterMortalMove(g, res);
      else {
        // Срублен наместник → его Бог лишается Покровительства и падает
        if (res.captured && res.captured.type === 'K' && res.captured.godId) {
          this.onViceroyCaptured(res.captured.owner);
        }
        if (g.status === 'finished') this.addLog('[Смертные] партия завершена!', 'log-rank');
        if (g.status === 'playing' && g.moveCount > 0 && g.moveCount % 36 === 0) this.triggerPhantomPhase();
      }
    }
    this.checkDuelOverAll();
    return true;
  }

  // Можно ли сейчас кликать фигуру (учитывает тур «Пасс/Хочу ходить»)
  passAllowsClick(level, gi, mover) {
    const st = this.passStateOf(level, gi);
    if (!st || st.phase === 'idle') return true; // нет активного тура — клики свободны
    if (st.phase === 'chosen') return st.winner === mover;
    return false; // идёт голосование/перерброс — клики заблокированы
  }

  // Активен ли тур «Пасс/Хочу ходить» на уровне (для блокировки кликов)
  passActive(level, gi) {
    const st = this.passStateOf(level, gi);
    return !!(st && st.phase !== 'idle');
  }

  // Закрыть тур после ХОДА победителя (намерение применено симулятором)
  passCloseRound(level, gi) {
    const st = this.passStateOf(level, gi);
    if (!st || st.phase === 'idle') return;
    st.phase = 'idle';
    st.votes = {}; st.rolls = {}; st.lastRolls = {}; st.roundNo = 0;
    st.deadline = 0; st.resolveAt = 0; st.graceAt = 0; st.winner = null;
  }

  // Мой игрок-идентификатор на уровне (для кнопки «Пасс/Хочу ходить»)
  passMyMover(level) {
    if (this.netMode === 'sim') return null; // симулятор не голосует — он водит ботов
    return this.myDuelOwner(level);
  }

  // Дала ли я уже голос в текущем туре
  passMyVote(level, gi) {
    const st = this.passStateOf(level, gi);
    const me = this.passMyMover(level);
    if (!st || !me) return undefined;
    return st.votes[me];
  }

  // ----------------------------------------------------------
  // ПАНЕЛЬ «ПАСС / Я ХОЧУ ХОДИТЬ»: показ текущих туров всех уровней
  // ----------------------------------------------------------
  renderPassPanel() {
    const panel = document.getElementById('pass-panel');
    if (!panel) return;
    if (!this.passState || !this.netMode) { panel.classList.add('hidden'); panel.innerHTML = ''; return; }
    const rows = [];
    const levelTitle = { god: 'Боги', phantom: 'Карма', mortal: 'Смертные' };
    const fmtRolls = (level, st) => {
      const parts = Object.keys(st.rolls).map(m => this.passMoverName(level, m) + ' 🎲' + st.rolls[m]);
      return parts.join(' · ');
    };
    const addRow = (level, gi, name) => {
      const st = this.passStateOf(level, gi);
      if (!st || st.phase === 'idle') return;
      const me = this.passMyMover(level);
      let html = '<div class="pass-row pass-' + st.phase + '">';
      html += '<b>' + name + '</b> ';
      if (st.phase === 'voting') {
        const left = Math.max(0, Math.ceil((st.deadline - Date.now()) / 1000));
        const myVote = me !== null && st.votes[me] !== undefined ? st.votes[me] : null;
        html += '⏳ ' + left + ' с · ';
        if (me !== null && st.votes[me] === undefined) {
          html += '<button class="pass-btn pass-want" data-level="' + level + '" data-gi="' + gi + '" data-vote="1">✋ Я хочу ходить</button> ' +
            '<button class="pass-btn pass-pass" data-level="' + level + '" data-gi="' + gi + '" data-vote="0">⏭ Пасс</button>';
        } else if (myVote === true) html += '<span class="pass-mine">✋ вы хотите ходить</span>';
        else if (myVote === false) html += '<span class="pass-mine">⏭ вы — Пасс</span>';
        else html += '<span class="pass-mine">ждём голосов…</span>';
      } else if (st.phase === 'reroll') {
        html += '🎲 перерброс: ' + fmtRolls(level, st);
      } else if (st.phase === 'chosen') {
        const myMover = this.passMyMover(level);
        const isMe = !!(myMover && myMover === st.winner);
        let hint = '';
        if (this.passMoverIsHuman(level, st.winner)) {
          const left = Math.max(0, Math.ceil((st.resolveAt - Date.now()) / 1000));
          hint = isMe ? ', ваш ход (' + left + ' с, иначе ИИ)' : ', ждём ход (' + left + ' с)';
        }
        html += '➡ ходит <b>' + this.passMoverName(level, st.winner) + '</b>' + hint + ' (' + fmtRolls(level, st) + ')';
      }
      html += '</div>';
      rows.push(html);
    };
    (this.netMode ? this.duelGames : []).forEach((gg, gi) => {
      if (gg && gg.status === 'playing') addRow('god', gi, gg.name);
    });
    const ph = this.netMode ? this.duelPhantomGames : null;
    if (ph) ph.forEach((pg, gi) => {
      if (pg && pg.status === 'playing') addRow('phantom', gi, 'Карма ' + (gi + 1));
    });
    const mg = this.netMode ? this.duelMortalGame : null;
    if (mg && mg.status === 'playing') addRow('mortal', 0, 'Смертные');
    if (!rows.length) { panel.classList.add('hidden'); panel.innerHTML = ''; return; }
    panel.classList.remove('hidden');
    panel.innerHTML = '<div class="pass-title">🎲 ПАСС / Я ХОЧУ ХОДИТЬ</div>' + rows.join('');
    // Кнопки голосов
    panel.querySelectorAll('.pass-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const level = btn.getAttribute('data-level');
        const gi = Number(btn.getAttribute('data-gi'));
        const vote = btn.getAttribute('data-vote') === '1';
        const me = this.passMyMover(level);
        if (me === null) return;
        if (this.netMode === 'sim') this.passVote(level, gi, me, vote);
        else { this.passVoteLocal(level, gi, me, vote); this.passSendVote(level, gi, me, vote); }
        this.renderAll();
      });
    });
  }

  // Очистить все туры (смена игры/дуэли)
  passResetAll() {
    if (!this.passState) return;
    for (const st of [...this.passState.god, this.passState.mortal, ...this.passState.phantom]) {
      st.phase = 'idle'; st.votes = {}; st.rolls = {}; st.lastRolls = {}; st.roundNo = 0;
      st.deadline = 0; st.resolveAt = 0; st.graceAt = 0; st.winner = null;
    }
  }

  // ----------------------------------------------------------
  // АВТОРОЛЛ НАЧАЛА: кто ходит первым решается броском кости.
  // Первыми начинают СМЕРТНЫЕ (их очередь всегда первая). На Уровнях
  // Богов и Кармы стартовая сторона ('w'/'b') выбирается автороллом.
  // ----------------------------------------------------------
  applyStartRolls() {
    const first = startTurnRoll(); // авторолл: кто из лагерей ходит первым
    const nm = (c) => (c === 'w' ? 'Белые' : 'Чёрные');
    // В дуэли активные доски — дуэльные; в одиночной игре — обычные
    const inDuel = !!this.netMode;
    const godGames = inDuel ? (this.duelGames || []) : (this.godGames || []);
    const phantomGames = inDuel ? (this.duelPhantomGames || []) : (this.phantomGames || []);
    const mortalGame = inDuel ? this.duelMortalGame : this.mortalGame;
    for (const gg of godGames) {
      gg.startTurn = first;
      gg.engine.turn = first;
    }
    for (const pg of phantomGames) {
      pg.startTurn = first;
      pg.engine.turn = first;
    }
    // Уровень Смертных начинает ПЕРВЫМ — очередь всегда у Смертных
    if (mortalGame) {
      mortalGame.startTurn = first;
      mortalGame.engine.turn = first;
    }
    this.addLog('🎲 Авторолл начала: на Уровнях Богов и Кармы первыми ходят ' +
      nm(first) + ' (бросок кости 1..6, при равенстве переброс).', 'log-rank');
    this.addLog('⚔️ Первыми ходит Уровень Обычных Смертных — игрок выбирает: ходить или Пасс.', 'log-match');
  }

  // ----------------------------------------------------------
  // Новая партия (одиночный режим)
  // ----------------------------------------------------------
  newGame() {
    document.getElementById('main-menu').classList.add('hidden');
    document.getElementById('rules-screen').classList.add('hidden');
    document.getElementById('game-container').classList.remove('hidden');
    this.logs = [];
    this.stopBotMode();
    this.phaseActive = false;
    this._phasePending = false;
    this._phasePlayerGame = null;
    this._phasePlayerDeadline = 0;
    this._mortalPlayerDeadline = 0;
    this.passResetAll();
    this.setupGodGames();
    this.setupPhantomGames();
    this.setupMortalGames();
    this.applyStartRolls();
    this.addLog('Новая космическая партия! 6 Игр Уровня Богов, 6 Фантомных Миров и Уровень Обычных Смертных (72x72). Одиночная игра: ходите обеими сторонами по очереди.', 'log-rank');
    this.verifyGodViceroyBinding();
    this.renderAll();
    // Игра начинается с Уровня Обычных Смертных — камера к доске 72x72
    const mortalSection = document.getElementById('mortal-level');
    if (mortalSection && mortalSection.scrollIntoView) {
      mortalSection.scrollIntoView({ block: 'start' });
    }
  }
}

// ------------------------------------------------------------
// Старт
// ------------------------------------------------------------
let game;
window.addEventListener('DOMContentLoaded', () => {
  game = new CosmicChess();
  const marker = document.getElementById('boot-marker');
  if (marker) marker.remove();
});