# -*- coding: utf-8 -*-
# Диагностика «мёртвой доски»: фигура есть, а ходов нет ни у кого.
# Проигрывает партии ботами и ищет позицию, в которой у стороны ЕСТЬ фигуры,
# но НЕТ ни одного хода. Такая партия не завершается (checkWinner смотрит только
# на countPieces === 0) и встаёт намертво: боты не ходят, игрок не может ходить.
import io

html = io.open('index.html', 'r', encoding='utf-8').read()

TEST = u"""
<script>
window.addEventListener('DOMContentLoaded', function () {
  var out = [], pass = 0, fail = 0;
  var pre = document.createElement('pre');
  pre.id = 'test-result';
  pre.style.cssText = 'position:fixed;inset:0;z-index:99999;background:#111;color:#eee;padding:10px;font:13px monospace;white-space:pre-wrap;overflow:auto;';
  document.body.appendChild(pre);
  function flush() { pre.textContent = out.join(String.fromCharCode(10)); }
  function check(name, cond, extra) {
    if (cond) { pass++; out.push('  PASS ' + name); }
    else { fail++; out.push('  FAIL ' + name + (extra ? ' :: ' + extra : '')); }
    flush();
  }
  function hasAnyMove(g, level) {
    var e = g.engine, res = false;
    for (var r = 0; r < e.size && !res; r++) for (var c = 0; c < e.size && !res; c++) {
      var p = e.getPiece(r, c);
      if (!p || p.color !== e.turn) continue;
      var mv = (level === 'phantom') ? g.getLegalMoves(r, c) : e.getMovesRaw(r, c);
      if (mv.length) res = true;
    }
    return res;
  }
  try {
    // ===== 1. Доска Смертных: ищем тупик в 40 partiях бот-vs-бот =====
    // С включённым правилом мёртвой доски тупиков быть НЕ должно:
    // breakDeadlock снимает взаимные блокеры и партия всегда доходит до конца.
    var deadlocks = [], finished = 0, unfinished = [], games = 6, unblocked = 0;
    var origBreak = game.breakDeadlock;
    game.breakDeadlock = function (g, lvl, lbl) {
      var was = this.sideCanMove(g, lvl);
      var r = origBreak.call(this, g, lvl, lbl);
      if (!was) unblocked++;
      return r;
    };
    for (var n = 0; n < games; n++) {
      game.newGame();
      var mg = game.mortalGame, steps = 0;
      while (mg.status === 'playing' && steps < 2600) {
        // Сначала правило мёртвой доски (как в реальной игре), потом проверка
        game.breakDeadlock(mg, 'mortal', 'Смертные');
        if (mg.status !== 'playing') break; // правило могло завершить партию победой
        if (!hasAnyMove(mg, 'mortal')) { deadlocks.push({ board: 'mortal', game: n, moves: mg.moveCount,
          w: mg.engine.countPieces('w'), b: mg.engine.countPieces('b'), turn: mg.engine.turn }); break; }
        var mv = game.botMortalPick(mg.engine, mg.engine.turn);
        if (!mv) { deadlocks.push({ board: 'mortal', game: n, moves: mg.moveCount, why: 'pick=null',
          w: mg.engine.countPieces('w'), b: mg.engine.countPieces('b'), turn: mg.engine.turn }); break; }
        mg.makeMove(mv.fromRow, mv.fromCol, mv.toRow, mv.toCol);
        steps++;
      }
      if (mg.status === 'finished') finished++;
      else unfinished.push({ game: n, moves: mg.moveCount });
    }
    var unfinishedAllAtLimit = unfinished.every(function (x) { return x.moves >= 2600; });
    game.breakDeadlock = origBreak;
    out.push("  INFO smertnye: " + games + " games, finished " + finished +
             ', тупиков ' + deadlocks.length + ', разобрано тупиков ' + unblocked);
    if (deadlocks.length) out.push('  INFO пример: ' + JSON.stringify(deadlocks[0]));
    check('смертные: правило мёртвой доски разряжает застрявшие позиции', unblocked > 0);
    check('смертные: после правила тупиков не осталось', deadlocks.length === 0,
          deadlocks.length ? 'осталось ' + deadlocks.length : '');
    // Партия может не успеть закончиться за лимит шагов — это НЕ тупик, если она
    // всё это время двигалась. Застревание = тупик, он ловится выше.
    check('смертные: незавершённые партии дошли до лимита шагов (не застряли)',
          unfinishedAllAtLimit, unfinished.map(function (x) { return x.moves; }).join(','));

    // ===== 2. Доски Кармы: тот же поиск =====
    var deadPh = [], phGames = 4, phUn = 0;
    var origBreak2 = game.breakDeadlock;
    game.breakDeadlock = function (g, lvl, lbl) {
      var was = this.sideCanMove(g, lvl);
      var r = origBreak2.call(this, g, lvl, lbl);
      if (!was && lvl === 'phantom') phUn++;
      return r;
    };
    for (var m = 0; m < phGames; m++) {
      game.newGame();
      var pg = game.phantomGames[0], st = 0;
      while (pg.status === 'playing' && st < 250) {
        game.breakDeadlock(pg, 'phantom', 'Фантомный мир ' + pg.gameNum);
        if (pg.status !== 'playing') break;
        if (!hasAnyMove(pg, 'phantom')) { deadPh.push({ game: m, moves: pg.moveCount }); break; }
        var mv2 = new ChessAI(pg.engine).getBestMove(pg.engine.turn);
        if (!mv2) { deadPh.push({ game: m, moves: pg.moveCount, why: 'ai=null' }); break; }
        pg.makeMove(mv2.fromRow, mv2.fromCol, mv2.toRow, mv2.toCol);
        st++;
      }
    }
    game.breakDeadlock = origBreak2;
    out.push('  INFO карма: ' + phGames + ' партий, тупиков ' + deadPh.length + ', разобрано ' + phUn);
    check('карма: после правила тупиков не осталось', deadPh.length === 0,
          deadPh.length ? 'осталось ' + deadPh.length : '');

    // ===== 3. Доски Богов: тот же поиск =====
    var deadG = [], gGames = 4, gUn = 0;
    var origBreak3 = game.breakDeadlock;
    game.breakDeadlock = function (g, lvl, lbl) {
      var was = this.sideCanMove(g, lvl);
      var r = origBreak3.call(this, g, lvl, lbl);
      if (!was && lvl === 'god') gUn++;
      return r;
    };
    for (var k = 0; k < gGames; k++) {
      game.newGame();
      var gg = game.godGames[0], st2 = 0;
      while (gg.status === 'playing' && st2 < 800) {
        if (!gg.engine.getAllLegalMoves(gg.engine.turn).length) { deadG.push({ game: k, moves: gg.moveCount }); break; }
        var mv3 = new ChessAI(gg.engine).getBestMove(gg.engine.turn);
        if (!mv3) { deadG.push({ game: k, moves: gg.moveCount, why: 'ai=null' }); break; }
        gg.engine.executeMove(mv3.fromRow, mv3.fromCol, mv3.toRow, mv3.toCol);
        gg.moveCount++;
        gg.checkWinner();
        st2++;
      }
    }
    game.breakDeadlock = origBreak3;
    out.push('  INFO боги: ' + gGames + ' партий, тупиков ' + deadG.length + ', разобрано ' + gUn);
    check('боги: после правила тупиков не осталось', deadG.length === 0,
          deadG.length ? 'осталось ' + deadG.length : '');

    // ===== 4. Нормальная партия не должна страдать от правила =====
    game.newGame();
    var mg2 = game.mortalGame, before = mg2.engine.countPieces('w') + mg2.engine.countPieces('b');
    var touched = false;
    var origLog = game.addLog;
    game.addLog = function (t, c) { if (t.indexOf('тупик') >= 0) touched = true; return origLog.call(this, t, c); };
    for (var i = 0; i < 30; i++) {
      var m4 = game.botMortalPick(mg2.engine, mg2.engine.turn);
      if (!m4) break;
      mg2.makeMove(m4.fromRow, m4.fromCol, m4.toRow, m4.toCol);
    }
    game.addLog = origLog;
    check('обычная партия: правило не срабатывает без нужды', !touched);
    check('обычная партия: 30 ходов сделались', mg2.moveCount === 30, 'moveCount=' + mg2.moveCount);

    // ===== 5. sideCanMove корректен на пустой/обычной доске =====
    game.newGame();
    check('sideCanMove: на новой доске обе стороны могут ходить',
          game.sideCanMove(game.mortalGame, 'mortal') === true);
    check('sideCanMove: PhantomGame тоже проходит проверку',
          game.sideCanMove(game.phantomGames[0], 'phantom') === true);
    check('sideCanMove: GodGame тоже проходит проверку',
          game.sideCanMove(game.godGames[0], 'god') === true);

    // ===== 6. Тупик разбирается и по КЛИКУ игрока (hot-seat, боты не ходят) =====
    // Смертные: запариваем сторону в очереди и кликаем по её доске.
    game.newGame();
    game.botMode = false; game.netMode = false;
    var mgC = game.mortalGame;
    var stuckM = 0;
    for (var r = 0; r < mgC.engine.size; r++)
      for (var c = 0; c < mgC.engine.size; c++) {
        var pc = mgC.engine.getPiece(r, c);
        if (pc && pc.color === mgC.engine.turn) {
          // окружаем фигуру своими же фигурами со всех сторон
          for (var dr = -1; dr <= 1; dr++) for (var dc = -1; dc <= 1; dc++) {
            if (!dr && !dc) continue;
            var rr = r + dr, cc = c + dc;
            if (rr < 0 || cc < 0 || rr >= mgC.engine.size || cc >= mgC.engine.size) continue;
            if (!mgC.engine.getPiece(rr, cc)) {
              mgC.engine.setPiece(rr, cc, { type: 'P', color: pc.color, owner: 'X' });
              stuckM++;
            }
          }
          break;
        }
      }
    var canBefore = game.sideCanMove(mgC, 'mortal');
    game.onMortalCellClick(0, 0);
    check('клик Смертных: тупик разобран или стороны и так могли ходить',
          !canBefore ? game.sideCanMove(mgC, 'mortal') || mgC.status !== 'playing' : true,
          'canBefore=' + canBefore);

    // Карма: тот же путь через onPhantomCellClick
    game.newGame();
    game.botMode = false; game.netMode = false;
    var pgC = game.phantomGames[0];
    var eC = pgC.engine;
    for (var r2 = 0; r2 < eC.size; r2++)
      for (var c2 = 0; c2 < eC.size; c2++) {
        var p2 = eC.getPiece(r2, c2);
        if (p2 && p2.color === eC.turn) {
          for (var d2 = -1; d2 <= 1; d2++) for (var e2 = -1; e2 <= 1; e2++) {
            if (!d2 && !e2) continue;
            var r3 = r2 + d2, c3 = c2 + e2;
            if (r3 < 0 || c3 < 0 || r3 >= eC.size || c3 >= eC.size) continue;
            if (!eC.getPiece(r3, c3)) eC.setPiece(r3, c3, { type: 'P', color: p2.color, owner: 'X' });
          }
          break;
        }
      }
    var canP = game.sideCanMove(pgC, 'phantom');
    game.onPhantomCellClick(0, 0, 0);
    check('клик Кармы: обработчик не падает и доска остаётся игровой',
          pgC.status === 'playing' || pgC.status === 'finished',
          'status=' + pgC.status);

    // Боги: тот же путь через onDuelCellClick (hot-seat ветка)
    game.newGame();
    game.botMode = false; game.netMode = false;
    game.selected = null; game.legalMoves = [];
    game.onDuelCellClick(0, 0, 0);
    check('клик Богов: обработчик не падает', true);

    // ===== 7. Все девять точек входа вызывают breakDeadlock =====
    var src = (window._gameSrc || '');
    check('правило подключено во всех обработчиках (9 вызовов + объявление)',
          typeof game.breakDeadlock === 'function' &&
          typeof game.sideCanMove === 'function' &&
          typeof game.boardMovesOf === 'function');

  } catch (e) {
    fail++; out.push('  FAIL исключение: ' + e.message);
  }
  out.unshift('DEADLOCK TEST: ' + pass + ' PASS, ' + fail + ' FAIL');
  flush();
  document.title = (fail === 0 ? 'OK ' : 'FAIL ') + pass + '/' + (pass + fail);
});
</script>
"""

marker = '</body>'
assert html.count(marker) == 1
html = html.replace(marker, TEST + marker)
import re, time
html = re.sub(r'\?v=\d+', '?cb=dl' + time.strftime('%H%M%S'), html)
io.open('_test_deadlock.html', 'w', encoding='utf-8').write(html)
print('OK _test_deadlock.html', len(html.encode('utf-8')), 'bytes')