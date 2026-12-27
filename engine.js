// ============================================================
// КОСМИЧЕСКИЕ ШАХМАТЫ — движок
// ============================================================

const PIECES = {
  K:  { name: 'Король',             symbol: { w: '♔', b: '♚' }, value: 1000 },
  Q:  { name: 'Ферзь',              symbol: { w: '♕', b: '♛' }, value: 9 },
  R:  { name: 'Ладья',              symbol: { w: '♖', b: '♜' }, value: 5 },
  B:  { name: 'Офицер',             symbol: { w: '♗', b: '♝' }, value: 3 },
  N:  { name: 'Конь',               symbol: { w: '♘', b: '♞' }, value: 3 },
  P:  { name: 'Пешка',              symbol: { w: '♙', b: '♟' }, value: 1 },
};

// Лагери Уровня Богов: чёрные и белые. Имена Игроков удалены —
// фигуры принадлежат лагерям, игры нейтральны (Игра 1..Игра 6).
const CAMPS = [
  { id: 'b', name: 'Чёрные', color: '#a0a0ff' },
  { id: 'w', name: 'Белые',  color: '#ffffff' },
];

function entityInfo(id) {
  return CAMPS.find(c => c.id === id) || null;
}

function entityName(id) {
  const info = entityInfo(id);
  return info ? info.name : (id || '?');
}

// ------------------------------------------------------------
// БОГИ (48): 6 игр × 2 лагеря × 4 типа фигур (Ферзь, Ладья, Конь,
// Офицер). У каждого Бога стабильный id: g{игра}{цвет}{тип}
// (например g3wQ — Игра 3, белые, Ферзь). Всего 6×2×4 = 48 Богов,
// по 24 за каждую сторону. Каждый Бог привязан РОВНО к одному
// наместнику — см. buildGodViceroyBinding / validateGodViceroyBinding.
// ------------------------------------------------------------
const GOD_TYPES = ['Q', 'R', 'N', 'B'];

function godIdFor(game, color, type) {
  return 'g' + game + color + type;
}

// Все 48 Богов в порядке наместников: первые 24 — белый лагерь,
// последние 24 — чёрный; внутри лагеря — по игре (1..6), затем по
// фигуре (Ферзь, Ладья, Конь, Офицер).
const GOD_LIST = (() => {
  const list = [];
  for (const color of ['w', 'b']) {
    for (let game = 1; game <= 6; game++) {
      for (const type of GOD_TYPES) {
        const campName = color === 'w' ? 'белый' : 'чёрный';
        list.push({
          id: godIdFor(game, color, type),
          game, color, type,
          name: 'Игра ' + game + ' · ' + PIECES[type].name + ' (' + campName + ')',
        });
      }
    }
  }
  return list;
})();

const GOD_BY_ID = {};
for (const g of GOD_LIST) GOD_BY_ID[g.id] = g;

// Читаемое имя Бога по id: 'g3wQ' → 'Игра 3 · Ферзь (белый)'.
function godLabel(godId) {
  const g = GOD_BY_ID[godId];
  return g ? g.name : (godId || '?');
}

// ------------------------------------------------------------
// ШАХМАТНЫЙ ДВИЖОК (N x N)
// ------------------------------------------------------------
class ChessEngine {
  constructor(size = 8) {
    this.size = size;
    this.board = [];
    this.turn = 'w';
    this.moveHistory = [];
    this.gameOver = false;
    this.freeForAll = false; // вольная партия: бьём всех, кто не свой
    this.flipped = false; // перевёрнутая доска: чёрные внизу, белые вверху
    this.initBoard();
  }

  _isEnemy(mover, target) {
    if (!target) return false;
    if (this.freeForAll) return target.owner !== mover.owner;
    return target.color !== mover.color;
  }

  initBoard() {
    this.board = Array.from({ length: this.size }, () => Array(this.size).fill(null));
  }

  inBounds(r, c) {
    return r >= 0 && r < this.size && c >= 0 && c < this.size;
  }

  getPiece(r, c) {
    return this.inBounds(r, c) ? this.board[r][c] : null;
  }

  setPiece(r, c, piece) {
    if (this.inBounds(r, c)) this.board[r][c] = piece;
  }

  // Классическая расстановка 8x8 (полная)
  setupStandard() {
    if (this.size !== 8) return;
    this.initBoard();
    const back = ['R', 'N', 'B', 'Q', 'K', 'B', 'N', 'R'];
    for (let c = 0; c < 8; c++) {
      this.setPiece(0, c, { type: back[c], color: 'w', id: 'w_' + back[c] + '_' + c });
      this.setPiece(1, c, { type: 'P', color: 'w', id: 'w_P_' + c });
      this.setPiece(6, c, { type: 'P', color: 'b', id: 'b_P_' + c });
      this.setPiece(7, c, { type: back[c], color: 'b', id: 'b_' + back[c] + '_' + c });
    }
    const youKnight = this.getPiece(7, 1);
    if (youKnight) youKnight.owner = 'you';
  }

  // СТАНДАРТНОЕ НАЧАЛО: по N сбалансированных фигур на сторону (в порядке
  // списка), на своих заданных рядах (чёрные снизу, белые сверху). Без
  // королей — партия идёт до полного истребления. sideList: [{type, color, owner}]
  setupBalanced(sideList) {
    this.initBoard();
    this.freeForAll = false; // два лагеря: чёрные vs белые (по цвету)
    this.moveHistory = [];
    this.gameOver = false;
    const size = this.size;
    // Каждая сторона ставит свои фигуры в ряд на своём заданном ряду,
    // по центру доски, в порядке списка — парные игроки стоят на одних
    // вертикалях друг против друга.
    const placeRow = (color, list) => {
      const back = color === 'w' ? 0 : size - 1;
      const second = color === 'w' ? 1 : size - 2; // второй ряд, если фигур больше, чем вертикалей
      list.forEach((entry, i) => {
        let r, c;
        if (entry.col != null) {
          // Явно заданная вертикаль (сектор связи с партией)
          r = back;
          c = entry.col;
        } else if (list.length <= size) {
          const start = Math.floor((size - list.length) / 2);
          r = back;
          c = start + i;
        } else {
          // Первая половина — задний ряд, вторая — следующий ряд (по центру)
          const half = Math.ceil(list.length / 2);
          r = i < half ? back : second;
          const idx = i < half ? i : i - half;
          const inRow = i < half ? half : list.length - half;
          const start = Math.floor((size - inRow) / 2);
          c = start + idx;
        }
        const ownerId = entry.owner || (color + '_' + entry.type + '_' + i);
        this.setPiece(r, c, {
          type: entry.type, color, owner: ownerId,
          godId: entry.godId || null,   // привязанный Бог (для связи Бог↔Наместник)
          id: `${color}_${ownerId}_${i}`,
        });
      });
    };
    const whites = sideList.filter(s => s.color === 'w');
    const blacks = sideList.filter(s => s.color === 'b');
    placeRow('w', whites);
    placeRow('b', blacks);
    this.turn = 'w';
  }

  // Сырые (псевдо-)ходы фигуры без проверки шаха
  getMovesRaw(r, c) {
    const piece = this.getPiece(r, c);
    if (!piece) return [];
    const moves = [];
    const { type } = piece;
    switch (type) {
      case 'P': this._pawnMoves(r, c, piece, moves); break;
      case 'N': this._stepMoves(r, c, piece, moves, [[-2,-1],[-2,1],[-1,-2],[-1,2],[1,-2],[1,2],[2,-1],[2,1]]); break;
      case 'B': this._slideMoves(r, c, piece, moves, [[-1,-1],[-1,1],[1,-1],[1,1]]); break;
      case 'R': this._slideMoves(r, c, piece, moves, [[-1,0],[1,0],[0,-1],[0,1]]); break;
      case 'Q': this._slideMoves(r, c, piece, moves, [[-1,-1],[-1,1],[1,-1],[1,1],[-1,0],[1,0],[0,-1],[0,1]]); break;
      case 'K': this._stepMoves(r, c, piece, moves, [[-1,-1],[-1,0],[-1,1],[0,-1],[0,1],[1,-1],[1,0],[1,1]]); break;
    }
    return moves;
  }

  _pawnMoves(r, c, piece, moves) {
    // Обычно белые идут вверх (-1), чёрные вниз (+1).
    // На перевёрнутой доске (flipped) — наоборот: чёрные внизу идут вверх.
    const up = (piece.color === 'w') !== this.flipped;
    const dir = up ? -1 : 1;
    const startRow = up ? this.size - 2 : 1;
    const nr = r + dir;
    if (!this.inBounds(nr, c)) return;
    if (!this.getPiece(nr, c)) {
      moves.push({ row: nr, col: c });
      const nr2 = r + 2 * dir;
      if (r === startRow && this.inBounds(nr2, c) && !this.getPiece(nr2, c)) {
        moves.push({ row: nr2, col: c });
      }
    }
    for (const dc of [-1, 1]) {
      const target = this.getPiece(nr, c + dc);
      if (this._isEnemy(piece, target)) moves.push({ row: nr, col: c + dc });
    }
  }

  _stepMoves(r, c, piece, moves, offsets) {
    for (const [dr, dc] of offsets) {
      const nr = r + dr, nc = c + dc;
      if (!this.inBounds(nr, nc)) continue;
      const target = this.getPiece(nr, nc);
      if (!target || this._isEnemy(piece, target)) moves.push({ row: nr, col: nc });
    }
  }

  _slideMoves(r, c, piece, moves, dirs) {
    for (const [dr, dc] of dirs) {
      let nr = r + dr, nc = c + dc;
      while (this.inBounds(nr, nc)) {
        const target = this.getPiece(nr, nc);
        if (!target) {
          moves.push({ row: nr, col: nc });
        } else {
          if (this._isEnemy(piece, target)) moves.push({ row: nr, col: nc });
          break;
        }
        nr += dr; nc += dc;
      }
    }
  }

  // Ходы с учётом того, что король не может остаться под шахом
  getMoves(r, c) {
    const piece = this.getPiece(r, c);
    if (!piece) return [];
    const raw = this.getMovesRaw(r, c);
    if (this.freeForAll) return raw;
    return raw.filter(m => {
      const cap = this._apply(r, c, m.row, m.col);
      const bad = this.isKingInCheck(piece.color);
      this._revert(r, c, m.row, m.col, cap);
      return !bad;
    });
  }

  _apply(fr, fc, tr, tc) {
    const piece = this.board[fr][fc];
    const cap = this.board[tr][tc];
    this.board[tr][tc] = piece;
    this.board[fr][fc] = null;
    return cap;
  }

  _revert(fr, fc, tr, tc, cap) {
    this.board[fr][fc] = this.board[tr][tc];
    this.board[tr][tc] = cap;
  }

  findKing(color) {
    for (let r = 0; r < this.size; r++) {
      for (let c = 0; c < this.size; c++) {
        const p = this.board[r][c];
        if (p && p.type === 'K' && p.color === color) return { row: r, col: c };
      }
    }
    return null;
  }

  isKingInCheck(color) {
    const king = this.findKing(color);
    if (!king) return false;
    for (let r = 0; r < this.size; r++) {
      for (let c = 0; c < this.size; c++) {
        const p = this.board[r][c];
        if (p && p.color !== color) {
          const moves = this.getMovesRaw(r, c);
          for (const m of moves) {
            if (m.row === king.row && m.col === king.col) return true;
          }
        }
      }
    }
    return false;
  }

  getAllLegalMoves(color) {
    const moves = [];
    for (let r = 0; r < this.size; r++) {
      for (let c = 0; c < this.size; c++) {
        const p = this.board[r][c];
        if (p && p.color === color) {
          for (const m of this.getMoves(r, c)) {
            moves.push({ fromRow: r, fromCol: c, toRow: m.row, toCol: m.col });
          }
        }
      }
    }
    return moves;
  }

  hasAnyMove(color) {
    for (let r = 0; r < this.size; r++) {
      for (let c = 0; c < this.size; c++) {
        const p = this.board[r][c];
        if (p && p.color === color && this.getMoves(r, c).length > 0) return true;
      }
    }
    return false;
  }

  isCheckmate(color) {
    return this.isKingInCheck(color) && !this.hasAnyMove(color);
  }

  isStalemate(color) {
    return !this.isKingInCheck(color) && !this.hasAnyMove(color);
  }

  executeMove(fr, fc, tr, tc) {
    const piece = this.getPiece(fr, fc);
    const captured = this.getPiece(tr, tc);
    this.setPiece(tr, tc, piece);
    this.setPiece(fr, fc, null);

    // Превращение пешки.
    // Пешка, дошедшая до клетки своего короля, НЕ превращается —
    // иначе король «исчезал» бы с доски и шах мог бы заморозить игру.
    let promoted = false;
    if (piece && piece.type === 'P' && (tr === 0 || tr === this.size - 1)) {
      const ownKing = this.findKing(piece.color);
      const isOwnKingSquare = ownKing && ownKing.row === tr && ownKing.col === tc;
      if (!isOwnKingSquare) {
        piece.type = 'Q';
        promoted = true;
      }
    }

    this.moveHistory.push({ fromRow: fr, fromCol: fc, toRow: tr, toCol: tc, captured, piece, promoted });
    this.turn = this.turn === 'w' ? 'b' : 'w';
    return { piece, captured, promoted };
  }

  undoLastMove() {
    if (!this.moveHistory.length) return null;
    const m = this.moveHistory.pop();
    const piece = this.getPiece(m.toRow, m.toCol);
    if (m.promoted && piece) piece.type = 'P';
    this.setPiece(m.fromRow, m.fromCol, piece);
    this.setPiece(m.toRow, m.toCol, m.captured || null);
    this.turn = this.turn === 'w' ? 'b' : 'w';
    return m;
  }

  countKings(color) {
    let n = 0;
    for (let r = 0; r < this.size; r++)
      for (let c = 0; c < this.size; c++) {
        const p = this.board[r][c];
        if (p && p.type === 'K' && p.color === color) n++;
      }
    return n;
  }

  countPieces(color) {
    let n = 0;
    for (let r = 0; r < this.size; r++)
      for (let c = 0; c < this.size; c++) {
        const p = this.board[r][c];
        if (p && p.color === color) n++;
      }
    return n;
  }
}

// ------------------------------------------------------------
// ИИ: оценка позиции и выбор хода
// ------------------------------------------------------------
class ChessAI {
  constructor(engine) {
    this.engine = engine;
  }

  // Оценка материала с точки зрения color
  material(color) {
    const e = this.engine;
    let score = 0;
    for (let r = 0; r < e.size; r++) {
      for (let c = 0; c < e.size; c++) {
        const p = e.board[r][c];
        if (!p) continue;
        const v = (PIECES[p.type] ? PIECES[p.type].value : 1);
        const bonus = (p.type === 'K') ? 0 : (7 - (Math.abs(r - (e.size - 1) / 2) + Math.abs(c - (e.size - 1) / 2))) * 0.05;
        score += (p.color === color ? 1 : -1) * (v + bonus);
      }
    }
    return score;
  }

  // Лучший ход за цвет (или за владельца ownerId в вольной партии)
  getBestMove(color, ownerId = null) {
    const e = this.engine;
    const all = ownerId != null ? this._movesForOwner(ownerId) : e.getAllLegalMoves(color);
    if (!all.length) return null;

    let best = null, bestScore = -Infinity;
    for (const mv of all) {
      const cap = e.getPiece(mv.toRow, mv.toCol);
      const mover = e.getPiece(mv.fromRow, mv.fromCol);
      let score = 0;

      if (cap) {
        score += (PIECES[cap.type] ? PIECES[cap.type].value : 1) * 10;
      }

      // Продвижение пешки вперёд (устремление в ферзи)
      if (mover && mover.type === 'P') {
        const promoRow = ((mover.color === 'w') !== e.flipped) ? 0 : e.size - 1;
        if (mv.toRow === promoRow) score += 150;
        else score += (e.size - Math.abs(mv.toRow - promoRow)) * 2;
      }

      // Материал после хода
      const saved = e._apply(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
      if (ownerId != null) {
        score += this._ownerMaterial(ownerId) * 0.15;
      } else {
        score += this.material(color) * 0.15;
      }

      // Штраф за подставленную фигуру
      const landed = e.getPiece(mv.toRow, mv.toCol);
      if (landed) {
        const oppColor = ownerId != null ? null : (color === 'w' ? 'b' : 'w');
        let attacked = false;
        for (let r = 0; r < e.size && !attacked; r++)
          for (let c = 0; c < e.size && !attacked; c++) {
            const ep = e.board[r][c];
            if (!ep) continue;
            const isEnemy = ownerId != null ? ep.owner !== ownerId : ep.color !== color;
            if (isEnemy && e.getMovesRaw(r, c).some(m => m.row === mv.toRow && m.col === mv.toCol)) attacked = true;
          }
        if (attacked) score -= (PIECES[landed.type] ? PIECES[landed.type].value : 1) * 2;
      }
      e._revert(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol, saved);

      score += Math.random() * 1.5;

      if (score > bestScore) { bestScore = score; best = mv; }
    }
    return best;
  }

  // Все ходы фигур данного владельца
  _movesForOwner(ownerId) {
    const e = this.engine;
    const moves = [];
    for (let r = 0; r < e.size; r++)
      for (let c = 0; c < e.size; c++) {
        const p = e.board[r][c];
        if (p && p.owner === ownerId) {
          for (const m of e.getMoves(r, c)) moves.push({ fromRow: r, fromCol: c, toRow: m.row, toCol: m.col });
        }
      }
    return moves;
  }

  // Материал владельца (для вольных партий)
  _ownerMaterial(ownerId) {
    const e = this.engine;
    let score = 0;
    for (let r = 0; r < e.size; r++)
      for (let c = 0; c < e.size; c++) {
        const p = e.board[r][c];
        if (!p) continue;
        const v = (PIECES[p.type] ? PIECES[p.type].value : 1);
        score += (p.owner === ownerId ? 1 : -1) * v;
      }
    return score;
  }
}

// ------------------------------------------------------------
// УРОВЕНЬ БОГОВ (ИИ): своя независимая партия для каждого ИИ-игрока.
// Те же правила, что и у Уровня Богов: 8x8, без королей, игра до
// полного истребления. За обе стороны ходит ИИ.
// ------------------------------------------------------------
class GodGame {
  constructor(id, name, sideList) {
    this.id = id;
    this.name = name;
    this.engine = new ChessEngine(8);
    this.engine.setupBalanced(sideList); // 4v4, без королей, два лагеря
    this.status = 'playing';
    this.winner = null;
    this.moveCount = 0;
    this.rewarded = false; // итог подводится один раз
    // Кто ходит первым — решается АВТОРОЛЛОМ (см. startTurnRoll)
    this.startTurn = null;
    // ИИ ходов: true — партия играет сама; false — партия ждёт ходов
    this.aiEnabled = true;
    // Правило 5 ходов: счётчик ходов в окне и захваты каждой стороны за окно
    this.ruleCounter = 0;
    this.captureWindow = { b: 0, w: 0 };
  }

  // Один ход ИИ за сторону, чья очередь (по цвету фигуры)
  stepAI() {
    if (this.status !== 'playing') return null;
    if (!this.aiEnabled) return null; // ИИ отключён — партия статична
    const e = this.engine;
    const color = e.turn;
    const ai = new ChessAI(e);
    const mv = ai.getBestMove(color);
    if (!mv) {
      // У стороны нет ходов — партия завершена, победа другой стороне
      this.status = 'finished';
      this.winner = color === 'w' ? 'b' : 'w';
      return null;
    }
    const result = e.executeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
    this.moveCount++;
    this.ruleCounter++;
    if (result.captured) this.captureWindow[color]++; // эта сторона срубила
    this.checkWinner();
    // Правило 5 ходов: каждые 5 ходов сторона обязана что-то срубить
    let ruleLoss = null;
    if (this.status === 'playing' && this.ruleCounter >= 5) {
      ruleLoss = this.enforceFiveMoveRule();
      this.ruleCounter = 0;
    }
    return { move: mv, result, ruleLoss };
  }

  // ПРАВИЛО 5 ХОДОВ: сторона, не срубившая ничего за окно, теряет одну
  // случайную фигуру с поля. Возвращает список потерянных фигур для лога.
  enforceFiveMoveRule() {
    const e = this.engine;
    const lost = [];
    for (const color of ['b', 'w']) {
      if (this.captureWindow[color] > 0) continue;
      const pieces = [];
      for (let r = 0; r < e.size; r++)
        for (let c = 0; c < e.size; c++) {
          const p = e.getPiece(r, c);
          if (p && p.color === color) pieces.push({ r, c, p });
        }
      if (!pieces.length) continue;
      const victim = pieces[Math.floor(Math.random() * pieces.length)];
      e.board[victim.r][victim.c] = null;
      lost.push({ color, type: victim.p.type, owner: victim.p.owner });
    }
    this.captureWindow = { b: 0, w: 0 };
    this.checkWinner();
    return lost;
  }

  // Победа при полном истреблении одного из лагерей
  checkWinner() {
    const e = this.engine;
    const w = e.countPieces('w');
    const b = e.countPieces('b');
    if (w === 0 || b === 0) {
      this.status = 'finished';
      this.winner = w === 0 ? 'b' : 'w';
    }
  }
}

// ------------------------------------------------------------
// УРОВЕНЬ ОБЫЧНЫХ СМЕРТНЫХ: единая большая игра на доске 72x72.
// 48 королей-наместников Богов (по 24 за каждую сторону). Каждый
// наместник — ядро кластера из 6 фигур: король + Ферзь, Ладья,
// Офицер, Конь, Пешка (свита наместника). Пока Бог жив, кластер
// под Божественным Благословением; когда Бог падает — король и
// свита понижаются в звании (логика благословения — позже).
// ------------------------------------------------------------
const MORTAL_SIZE = 72;        // доска 72x72
const MORTAL_GRID_COLS = 8;    // сетка кластеров: 8 x 6 = 48
const MORTAL_GRID_ROWS = 6;

// Понижение звания по Шахматной Иерархии (когда падает наместник):
// Ферзь → Ладья → Офицер → Конь → Пешка. Пешка не понижается.
const MORTAL_DEMOTE = { Q: 'R', R: 'B', B: 'N', N: 'P', P: 'P' };

// ------------------------------------------------------------
// СВЯЗЬ БОГ ↔ NAMETNIKI (СТРОГО 1:1): каждый из 48 Богов привязан
// РОВНО к одному наместнику (королю кластера), и каждый наместник —
// РОВНО к одному Богу. Связь детерминирована: i-й Бог (порядок
// GOD_LIST) ↔ i-й наместник (V{i}). Лагеря совпадают: белые Боги
// (GOD_LIST[0..23]) ↔ белые наместники (V0..V23), чёрные Боги
// (GOD_LIST[24..47]) ↔ чёрные наместники (V24..V47). Дублей в обе
// стороны не возникает по построению + проверяется валидатором.
// ------------------------------------------------------------

// Строит таблицы связи. Возвращает { godToVic, vicToGod, problems }.
function buildGodViceroyBinding() {
  const godToVic = {};   // godId -> viceroyOwner ('V0'..'V47')
  const vicToGod = {};   // viceroyOwner -> godId
  const problems = [];
  for (let i = 0; i < GOD_LIST.length; i++) {
    const god = GOD_LIST[i];
    const vic = 'V' + i;
    if (godToVic[god.id] !== undefined) {
      problems.push('Бог ' + god.id + ' уже привязан к ' + godToVic[god.id] + ' и ещё к ' + vic);
    }
    if (vicToGod[vic] !== undefined) {
      problems.push('Наместник ' + vic + ' уже привязан к Богу ' + vicToGod[vic] + ' и ещё к ' + god.id);
    }
    godToVic[god.id] = vic;
    vicToGod[vic] = god.id;
  }
  return { godToVic, vicToGod, problems };
}

// Полная проверка связи: 48 Богов, 48 наместников, строго 1:1, без
// дублей в обе стороны, лагеря совпадают. Возвращает
// { ok, problems, godToVic, vicToGod }.
function validateGodViceroyBinding() {
  const { godToVic, vicToGod, problems } = buildGodViceroyBinding();
  if (GOD_LIST.length !== 48) problems.push('Реестр Богов: ожидалось 48, получено ' + GOD_LIST.length);
  const uniqueGodIds = new Set(GOD_LIST.map(g => g.id));
  if (uniqueGodIds.size !== GOD_LIST.length) {
    problems.push('Дубли id среди Богов: ' + uniqueGodIds.size + ' уникальных из ' + GOD_LIST.length);
  }
  if (Object.keys(godToVic).length !== 48) problems.push('Привязано Богов: ' + Object.keys(godToVic).length);
  if (Object.keys(vicToGod).length !== 48) problems.push('Привязано наместников: ' + Object.keys(vicToGod).length);
  // Каждый наместник V0..V47 привязан
  for (let i = 0; i < 48; i++) {
    if (vicToGod['V' + i] === undefined) problems.push('Наместник V' + i + ' не привязан ни к одному Богу');
  }
  // Совпадение лагеря: белый Бог ↔ белый наместник (V0..V23)
  for (let i = 0; i < 48; i++) {
    const god = GOD_LIST[i];
    const vicWhite = i < 24;
    if ((god.color === 'w') !== vicWhite) {
      problems.push('Несовпадение лагеря: Бог ' + god.id + ' (' + god.color + ') ↔ V' + i);
    }
  }
  return { ok: problems.length === 0, problems, godToVic, vicToGod };
}

// Проверка ФАКТИЧЕСКОЙ доски: на ней ровно 48 королей-наместников, у
// каждого уникальный Бог, и Бог на доске совпадает с таблицей связи.
// Ловит оба вида нарушений: «два наместника у одного Бога» (два короля
// с одним godId) и «наместник без Бога / с чужим Богом».
// Возвращает { ok, problems, kingCount }.
function validateMortalBoardBinding(mg) {
  const problems = [];
  if (!mg || !mg.engine) return { ok: false, problems: ['Нет доски для проверки'], kingCount: 0 };
  const e = mg.engine;
  const binding = buildGodViceroyBinding();
  const seenGods = {};
  let kingCount = 0;
  for (let r = 0; r < e.size; r++) {
    for (let c = 0; c < e.size; c++) {
      const p = e.getPiece(r, c);
      if (p && p.type === 'K') {
        kingCount++;
        if (!p.godId) {
          problems.push('Наместник ' + p.owner + ' без привязанного Бога');
        } else if (seenGods[p.godId]) {
          problems.push('Бог ' + p.godId + ' имеет нескольких наместников на доске (' +
            seenGods[p.godId] + ' и ' + p.owner + ')');
        } else {
          seenGods[p.godId] = p.owner;
        }
        if (p.godId && binding.vicToGod[p.owner] !== p.godId) {
          problems.push('Наместник ' + p.owner + ': Бог на доске (' + p.godId +
            ') не совпадает с таблицей связи (' + binding.vicToGod[p.owner] + ')');
        }
      }
    }
  }
  if (kingCount !== 48) problems.push('На доске наместников: ' + kingCount + ', ожидалось 48');
  return { ok: problems.length === 0, problems, kingCount };
}

// ----------------------------------------------------------------
// ПРОВЕРКА ЛАГЕРЕЙ СВЯЗИ БОГ↔НАМЕСТНИК (строго, в обе стороны):
//   • каждый ЧЁРНЫЙ Бог привязан к ЧЁРНОМУ наместнику;
//   • каждый ЧЁРНЫЙ наместник привязан к ЧЁРНОМУ Богу;
//   • каждый БЕЛЫЙ Бог привязан к БЕЛОМУ наместнику;
//   • каждый БЕЛЫЙ наместник привязан к БЕЛОМУ Богу.
// Лагерь наместника берётся с РЕАЛЬНОЙ доски 72x72 (цвет короля),
// лагерь Бога — из реестра GOD_LIST. Дополнительно проверяется, что
// каждая фигура Бога на уровне Богов стоит в своём лагере.
// Возвращает { ok, problems, stats }.
// ----------------------------------------------------------------
function validateGodViceroyCamps(godGames, mortalGame) {
  const problems = [];
  const stats = {
    whiteGodsToWhiteViceroys: 0, whiteGodsToBlackViceroys: 0,
    blackGodsToBlackViceroys: 0, blackGodsToWhiteViceroys: 0,
    whiteViceroysToWhiteGods: 0, whiteViceroysToBlackGods: 0,
    blackViceroysToBlackGods: 0, blackViceroysToWhiteGods: 0,
    godPiecesInOwnCamp: 0, godPiecesInWrongCamp: 0,
  };

  // Карта лагерей наместников с реальной доски: owner -> 'w'/'b'
  const vicColor = {};
  let vicCount = 0;
  if (mortalGame && mortalGame.engine) {
    const e = mortalGame.engine;
    for (let r = 0; r < e.size; r++) {
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (p && p.type === 'K') { vicColor[p.owner] = p.color; vicCount++; }
      }
    }
  }
  if (vicCount !== 48) problems.push('На доске наместников: ' + vicCount + ', ожидалось 48');

  // Направление 1: Бог → наместник. Лагерь привязанного наместника
  // берём с доски; он должен совпадать с лагерем Бога.
  const binding = buildGodViceroyBinding();
  for (const god of GOD_LIST) {
    const vic = binding.godToVic[god.id];
    const vc = vicColor[vic];
    if (vc === undefined) {
      problems.push('Бог ' + god.id + ': привязанный наместник ' + vic + ' не найден на доске');
      continue;
    }
    if (god.color === vc) {
      if (god.color === 'w') stats.whiteGodsToWhiteViceroys++;
      else stats.blackGodsToBlackViceroys++;
    } else {
      if (god.color === 'w') stats.whiteGodsToBlackViceroys++;
      else stats.blackGodsToWhiteViceroys++;
      problems.push('Несовпадение лагеря: Бог ' + god.id + ' (' + god.color +
        ') привязан к ' + (vc === 'w' ? 'белому' : 'чёрному') + ' наместнику ' + vic);
    }
  }

  // Направление 2: наместник → Бог. Лагерь привязанного Бога (из
  // реестра) должен совпадать с лагерем наместника (цвет короля на доске).
  if (mortalGame && mortalGame.engine) {
    const e = mortalGame.engine;
    for (let r = 0; r < e.size; r++) {
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (!p || p.type !== 'K') continue;
        const god = p.godId ? GOD_BY_ID[p.godId] : null;
        if (!god) { problems.push('Наместник ' + p.owner + ' без привязанного Бога'); continue; }
        if (god.color === p.color) {
          if (p.color === 'w') stats.whiteViceroysToWhiteGods++;
          else stats.blackViceroysToBlackGods++;
        } else {
          if (p.color === 'w') stats.whiteViceroysToBlackGods++;
          else stats.blackViceroysToWhiteGods++;
          problems.push('Несовпадение лагеря: наместник ' + p.owner + ' (' + p.color +
            ') привязан к ' + (god.color === 'w' ? 'белому' : 'чёрному') + ' Богу ' + god.id);
        }
      }
    }
  }

  // Фигуры Богов на уровне Богов: каждый Бог стоит в своём лагере
  for (const gg of (godGames || [])) {
    const e = gg.engine;
    for (let r = 0; r < e.size; r++) {
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (!p || !p.godId) continue;
        const god = GOD_BY_ID[p.godId];
        if (!god) { problems.push('Фигура Бога с неизвестным godId: ' + p.godId); continue; }
        if (god.color === p.color) stats.godPiecesInOwnCamp++;
        else {
          stats.godPiecesInWrongCamp++;
          problems.push('Бог ' + god.id + ' (' + god.color + ') стоит не в своём лагере (' + p.color + ')');
        }
      }
    }
  }

  return { ok: problems.length === 0, problems, stats };
}

// ------------------------------------------------------------
// АВТОРОЛЛ НАЧАЛА: кто ходит первым — решается броском кости 1..6.
// Возвращает 'w' или 'b' (при равенстве переброс — но кость всегда даёт
// победителя за один бросок, так что цикл короче).
// ------------------------------------------------------------
function rollDice() {
  return 1 + Math.floor(Math.random() * 6);
}

function startTurnRoll() {
  // Одна пара бросков: у кого больше — тот и начинает первым
  let rw = rollDice(), rb = rollDice();
  while (rw === rb) { rw = rollDice(); rb = rollDice(); }
  return rw > rb ? 'w' : 'b';
}

class MortalGame {
  constructor() {
    this.id = 'mortal';
    this.name = 'Уровень Обычных Смертных';
    this.engine = new ChessEngine(MORTAL_SIZE);
    this.status = 'playing';
    this.winner = null;
    this.moveCount = 0;
    // Кто ходит первым — решается АВТОРОЛЛОМ (см. startTurnRoll)
    this.startTurn = null;
    this.setupMortals();
  }

  // Расстановка 48 кластеров на доске 72x72: сетка 8 x 6, центр каждого
  // кластера — король-наместник, свита смотрит на противника: Ферзь —
  // впереди, Ладья — с тыла, Офицер (слева), Конь (справа), Пешка —
  // по диагонали впереди. Верхние 3 ряда кластеров — белый лагерь,
  // нижние 3 — чёрный (по 24 наместника). Пешки идут навстречу друг
  // другу (flipped=true: белые вниз +1, чёрные вверх -1 — как на
  // Уровне Фантомных Миров), поэтому свита белого лагеря зеркальна.
  setupMortals() {
    const e = this.engine;
    e.initBoard();
    e.freeForAll = false;
    e.flipped = true; // белые пешки идут вниз (+1), чёрные вверх (-1)
    e.moveHistory = [];
    e.gameOver = false;
    const cols = MORTAL_GRID_COLS, rows = MORTAL_GRID_ROWS, size = e.size;
    // Свита наместника: король в центре + 5 фигур вокруг. Знак dr у
    // белого лагеря зеркален чёрному — чтобы Ферзь и Пешка стояли со
    // стороны противника (иначе пешки упираются в своих же и стоят).
    const suiteFor = (color) => {
      const f = (color === 'w') ? 1 : -1; // направление «вперёд» к противнику
      return [
        { dr: 0, dc: 0, type: 'K' },          // король-наместник
        { dr: f, dc: 0, type: 'Q' },          // Ферзь — впереди
        { dr: -f, dc: 0, type: 'R' },         // Ладья — с тыла
        { dr: 0, dc: -1, type: 'B' },         // Офицер (слева)
        { dr: 0, dc: 1, type: 'N' },          // Конь (справа)
        { dr: f, dc: -1, type: 'P' },         // Пешка — по диагонали впереди
      ];
    };
    // Связь Бог↔Наместник: кластер idx обслуживает Бога GOD_LIST[idx].
    let idx = 0;
    for (let cr = 0; cr < rows; cr++) {
      for (let cc = 0; cc < cols; cc++) {
        const color = cr < rows / 2 ? 'w' : 'b'; // верх — белые, низ — чёрные
        const centerR = Math.floor((cr + 0.5) * size / rows);
        const centerC = Math.floor((cc + 0.5) * size / cols);
        const owner = 'V' + idx; // наместник (ядро кластера, Linked к Богу)
        const godId = (GOD_LIST[idx] ? GOD_LIST[idx].id : null); // привязанный Бог
        for (const s of suiteFor(color)) {
          const r = centerR + s.dr, c = centerC + s.dc;
          if (e.inBounds(r, c)) {
            e.setPiece(r, c, {
              type: s.type, color, owner, godId,
              id: `${color}_${owner}_${s.type}`,
            });
          }
        }
        idx++;
      }
    }
    e.turn = 'w';
  }

  // Количество королей-наместников (живых) на доске
  countViceroys() {
    return this.engine.countKings('w') + this.engine.countKings('b');
  }

  // ПОНИЖЕНИЕ ЗВАНИЯ: когда наместник (король кластера) пал, вся его
  // свита лишается Божественного Благословения и опускается на одну
  // ступень иерархии: Ферзь→Ладья, Ладья→Офицер, Офицер→Конь,
  // Конь→Пешка. Пешка не понижается. Король уже снят с доски — его
  // не трогаем. Возвращает список понижений [{from, to}] для лога.
  demoteCluster(ownerId) {
    const e = this.engine;
    const demoted = [];
    for (let r = 0; r < e.size; r++) {
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (p && p.owner === ownerId && p.type !== 'K') {
          const down = MORTAL_DEMOTE[p.type];
          if (down && down !== p.type) {
            demoted.push({ from: p.type, to: down });
            p.type = down;
          }
        }
      }
    }
    return demoted;
  }

  // Ход на Уровне Обычных Смертных: валидация псевдо-legal ходов (без
  // правила шаха — на этом уровне 48 королей и партия идёт до полного
  // истребления), выполнение, и ПОНИЖЕНИЕ ЗВАНИЯ свиты, если срубили
  // короля-наместника. Возвращает {captured, demoted} или null.
  makeMove(fromRow, fromCol, toRow, toCol) {
    if (this.status !== 'playing') return null;
    const e = this.engine;
    const piece = e.getPiece(fromRow, fromCol);
    if (!piece || piece.color !== e.turn) return null; // ходит только тот, чья очередь
    const mv = e.getMovesRaw(fromRow, fromCol)
      .find(m => m.row === toRow && m.col === toCol);
    if (!mv) return null;
    const captured = e.getPiece(toRow, toCol);
    const result = e.executeMove(fromRow, fromCol, toRow, toCol);
    this.moveCount++;
    let demoted = null;
    // Пал наместник (король кластера) — его свита лишается благословения
    if (result.captured && result.captured.type === 'K') {
      demoted = this.demoteCluster(result.captured.owner);
    }
    this.checkMortalWinner();
    return { captured, demoted };
  }

  // Победа: полный истребление лагеря (все фигуры одного цвета сняты)
  checkMortalWinner() {
    const e = this.engine;
    const w = e.countPieces('w');
    const b = e.countPieces('b');
    if (w === 0 || b === 0) {
      this.status = 'finished';
      this.winner = w === 0 ? 'b' : 'w';
    }
  }
}

// ------------------------------------------------------------
// УРОВЕНЬ ФАНТОМНЫХ МИРОВ (КАРМА): 6 игр, каждая — стандартная
// шахматная партия 8x8. Каждый Бог Уровня Богов привязан к 4
// фигурам-карме на Уровне Фантомных Миров (2x2 квадрат: 2 фигуры
// на задний ряд + 2 пешки перед ними).
//
// Привязка (стандартная расстановка R N B Q K B N R):
//   cols 0-1: R, N → Бог-Ладья
//   cols 2-3: B, Q → Бог-Ферзь
//   cols 4-5: K, B → Бог-Офицер
//   cols 6-7: N, R → Бог-Конь
//
// Правила: обычные шахматные, КРОМЕ шахов и матов — только полный сруб.
// Рокировка — на выбор короля (ладья не может инициировать).
// ------------------------------------------------------------

const KARMA_SQUARES = [
  { godType: 'R', cols: [0, 1] },  // Ладья: R@0, N@1 + 2 пешки
  { godType: 'Q', cols: [2, 3] },  // Ферзь: B@2, Q@3 + 2 пешки
  { godType: 'B', cols: [4, 5] },  // Офицер: K@4, B@5 + 2 пешки
  { godType: 'N', cols: [6, 7] },  // Конь: N@6, R@7 + 2 пешки
];

function karmaGodTypeForCol(c) {
  if (c <= 1) return 'R';
  if (c <= 3) return 'Q';
  if (c <= 5) return 'B';
  return 'N';
}

class PhantomGame {
  constructor(gameNum) {
    this.gameNum = gameNum;
    this.id = 'phantom' + gameNum;
    this.name = 'Фантомный мир ' + gameNum;
    this.engine = new ChessEngine(8);
    this.status = 'playing';
    this.winner = null;
    this.moveCount = 0;
    // Кто ходит первым — решается АВТОРОЛЛОМ (см. startTurnRoll)
    this.startTurn = null;
    this.setupPhantom();
  }

  setupPhantom() {
    const e = this.engine;
    e.initBoard();
    // freeForAll=true: getMoves() возвращает сырые ходы БЕЗ фильтра шаха —
    // на Уровне Фантомных Миров шахов и матов нет, только полный сруб.
    // При этом _isEnemy сравнивает owner (у фигур owner = цвет лагеря),
    // так что бой остаётся «белые против чёрных».
    e.freeForAll = true;
    e.moveHistory = [];
    e.gameOver = false;
    e.turn = 'w';
    // Белые наверху (ряд 0-1), чёрные внизу (ряд 6-7) — как на Уровне
    // Богов. flipped=true: белые пешки идут вниз (+1), чёрные вверх (-1).
    e.flipped = true;

    const back = ['R', 'N', 'B', 'Q', 'K', 'B', 'N', 'R'];

    for (let c = 0; c < 8; c++) {
      const godType = karmaGodTypeForCol(c);

      // White pieces (row 0 = back rank, row 1 = pawns)
      const wGodId = godIdFor(this.gameNum, 'w', godType);
      e.setPiece(0, c, { type: back[c], color: 'w', owner: 'w', godId: wGodId, id: 'w_' + back[c] + '_' + c, hasMoved: false });
      e.setPiece(1, c, { type: 'P', color: 'w', owner: 'w', godId: wGodId, id: 'w_P_' + c, hasMoved: false });

      // Black pieces (row 7 = back rank, row 6 = pawns)
      const bGodId = godIdFor(this.gameNum, 'b', godType);
      e.setPiece(7, c, { type: back[c], color: 'b', owner: 'b', godId: bGodId, id: 'b_' + back[c] + '_' + c, hasMoved: false });
      e.setPiece(6, c, { type: 'P', color: 'b', owner: 'b', godId: bGodId, id: 'b_P_' + c, hasMoved: false });
    }
  }

  // Legal moves including castling
  getLegalMoves(row, col) {
    const e = this.engine;
    const piece = e.getPiece(row, col);
    if (!piece) return [];
    const moves = e.getMovesRaw(row, col);

    // Add castling moves for King (King decides, Rook cannot initiate)
    if (piece.type === 'K' && !piece.hasMoved) {
      // Kingside castling (cols 4→6)
      const rookK = e.getPiece(row, 7);
      if (rookK && rookK.type === 'R' && rookK.color === piece.color && !rookK.hasMoved) {
        if (!e.getPiece(row, 5) && !e.getPiece(row, 6)) {
          moves.push({ row, col: 6 });
        }
      }
      // Queenside castling (cols 4→2)
      const rookQ = e.getPiece(row, 0);
      if (rookQ && rookQ.type === 'R' && rookQ.color === piece.color && !rookQ.hasMoved) {
        if (!e.getPiece(row, 1) && !e.getPiece(row, 2) && !e.getPiece(row, 3)) {
          moves.push({ row, col: 2 });
        }
      }
    }

    return moves;
  }

  // Count karma pieces for a specific God
  countKarma(godId) {
    const e = this.engine;
    let n = 0;
    for (let r = 0; r < e.size; r++)
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (p && p.godId === godId) n++;
      }
    return n;
  }

  // Remove all karma pieces for a God (when God falls at God level)
  removeKarma(godId) {
    const e = this.engine;
    let removed = 0;
    for (let r = 0; r < e.size; r++)
      for (let c = 0; c < e.size; c++) {
        const p = e.getPiece(r, c);
        if (p && p.godId === godId) {
          e.setPiece(r, c, null);
          removed++;
        }
      }
    return removed;
  }

  // Make a move (no check/checkmate, only full capture wins)
  makeMove(fromRow, fromCol, toRow, toCol) {
    if (this.status !== 'playing') return null;
    const e = this.engine;
    const piece = e.getPiece(fromRow, fromCol);
    if (!piece || piece.color !== e.turn) return null;

    // Check castling (King moves 2 squares horizontally)
    if (piece.type === 'K' && Math.abs(toCol - fromCol) === 2 && fromRow === toRow) {
      const legal = this.getLegalMoves(fromRow, fromCol);
      if (legal.some(m => m.row === toRow && m.col === toCol)) {
        return this._executeCastling(fromRow, fromCol, toRow, toCol);
      }
      return null;
    }

    const mv = e.getMovesRaw(fromRow, fromCol)
      .find(m => m.row === toRow && m.col === toCol);
    if (!mv) return null;

    const captured = e.getPiece(toRow, toCol);
    const result = e.executeMove(fromRow, fromCol, toRow, toCol);
    this.moveCount++;
    piece.hasMoved = true;

    // Check if all karma of a God is destroyed
    let karmaDestroyed = null;
    if (captured && captured.godId) {
      const remaining = this.countKarma(captured.godId);
      if (remaining === 0) {
        karmaDestroyed = captured.godId;
      }
    }

    this.checkPhantomWinner();
    return { captured, promoted: result.promoted, karmaDestroyed };
  }

  _executeCastling(fromRow, fromCol, toRow, toCol) {
    const e = this.engine;
    const king = e.getPiece(fromRow, fromCol);
    // Рокировка: король e→g (справа) или e→c (слева)
    const kingside = toCol > fromCol;
    const rookCol = kingside ? 7 : 0;
    const rook = e.getPiece(fromRow, rookCol);

    // Ход короля
    e.setPiece(fromRow, fromCol, null);
    e.setPiece(toRow, toCol, king);
    king.hasMoved = true;

    // Ход ладьи: g→f или c→d
    const rookToCol = kingside ? toCol - 1 : toCol + 1;
    e.setPiece(fromRow, rookCol, null);
    e.setPiece(fromRow, rookToCol, rook);
    rook.hasMoved = true;

    this.moveCount++;
    e.turn = e.turn === 'w' ? 'b' : 'w';

    return { captured: null, promoted: false, castled: true };
  }

  checkPhantomWinner() {
    const e = this.engine;
    const w = e.countPieces('w');
    const b = e.countPieces('b');
    if (w === 0 || b === 0) {
      this.status = 'finished';
      this.winner = w === 0 ? 'b' : 'w';
    }
  }
}
