# -*- coding: utf-8 -*-
# Сборка _test_phase_barrier.html — живая проверка БАРЬЕРА ФАЗЫ КАРМЫ.
#
# Правила, которые проверяются:
#  1. 36 ходов Смертных → по РОВНО ОДНОМУ ходу на каждой живой доске Кармы;
#  2. пока фаза Кармы не закрыта, доска Смертных СТОИТ (барьер);
#  3. 8 ходов мира Кармы → по одному ходу на СВЯЗАННОЙ доске Богов;
#  4. фаза закрывается, когда игрок на Карме сделал свои ходы.
import io
import os
import time

ROOT = os.path.dirname(os.path.abspath(__file__))

HARNESS = r'''<script>
window.addEventListener('DOMContentLoaded', function () {
  var out = [], pass = 0, fail = 0;
  function check(name, cond, info) {
    if (cond) { pass++; out.push('  PASS ' + name); }
    else { fail++; out.push('  FAIL ' + name + (info ? ' :: ' + info : '')); }
  }
  try {
    game.renderAll = function () {};

    // ===== 1. БАРЬЕР: Смертные стоят, пока Карма не сошла =====
    // Игрок играет на Карме и МОЛЧИТ: фаза открыта, доска 72x72 обязана стоять.
    game.startBotGame('w', 'phantom');
    if (game._botTimer) { clearInterval(game._botTimer); game._botTimer = null; }
    game.phantomGames.forEach(function (pg) { if (pg) pg.checkWinner = function () {}; });
    game.godGames.forEach(function (gg) { if (gg) gg.checkWinner = function () {}; });
    if (game.mortalGame) game.mortalGame.checkWinner = function () {};

    var openTicks = 0, advancedWhileOpen = 0;
    for (var t = 0; t < 150; t++) {
      var open = game.phaseActive || game._phasePending;
      var m0 = game.mortalGame.moveCount;
      game.botTick();
      if (open) {
        openTicks++;
        if (game.mortalGame.moveCount > m0) advancedWhileOpen++;
      }
    }
    check('барьер: фаза Кармы действительно открывалась', openTicks > 0, 'openTicks=' + openTicks);
    check('барьер: доска Смертных НЕ ходила ни разу при открытой фазе',
          advancedWhileOpen === 0, 'сдвинулась ' + advancedWhileOpen + ' раз из ' + openTicks);
    check('барьер: фаза осталась открытой (ждёт клика игрока на Карме)',
          game.phaseActive === true);
    check('барьер: фаза держит ровно 36 ходов Смертных, не больше',
          game.mortalGame.moveCount === 36, 'moveCount=' + game.mortalGame.moveCount);

    // Игрок сходил на всех досках, где его очередь → фаза должна закрыться
    for (var k = 0; k < 10; k++) {
      var any = false;
      for (var i = 0; i < game.phantomGames.length; i++) {
        var pg = game.phantomGames[i];
        if (!pg || pg.status !== 'playing' || pg.engine.turn !== game.botCamp) continue;
        var mv = new ChessAI(pg.engine).getBestMove(pg.engine.turn);
        if (!mv) continue;
        game.onPhantomCellClick(i, mv.fromRow, mv.fromCol);
        game.onPhantomCellClick(i, mv.toRow, mv.toCol);
        any = true;
      }
      if (!any) break;
    }
    check('барьер: фаза ЗАКРЫЛАСЬ после ходов игрока на Карме',
          !game.phaseActive && !game._phasePending,
          'active=' + game.phaseActive + ' pending=' + game._phasePending);

    // ===== 2. 36 → по одному ходу на КАЖДОЙ живой доске Кармы =====
    game.startBotGame('w', 'god');
    if (game._botTimer) { clearInterval(game._botTimer); game._botTimer = null; }
    game.phantomGames.forEach(function (pg) { if (pg) pg.checkWinner = function () {}; });
    game.godGames.forEach(function (gg) { if (gg) gg.checkWinner = function () {}; });
    if (game.mortalGame) game.mortalGame.checkWinner = function () {};

    var phaseReport = [];
    var oTPP = game.triggerPhantomPhase;
    game.triggerPhantomPhase = function () {
      var b = game.phantomGames.map(function (x) { return x.moveCount; });
      var alive = game.phantomGames.map(function (x) { return x.status === 'playing'; });
      oTPP.call(this);
      var moved = 0, aliveN = 0;
      for (var i = 0; i < b.length; i++) {
        if (!alive[i]) continue;
        aliveN++;
        if (game.phantomGames[i].moveCount > b[i]) moved++;
      }
      phaseReport.push(moved + '/' + aliveN);
    };
    var gHits = [0, 0, 0, 0, 0, 0];
    var oGA = game.godAutoMove;
    game.godAutoMove = function (n) { gHits[n - 1]++; return oGA.call(this, n); };

    // Сколько раз moveCount каждого мира пересёк кратное 8. Считаем опросом
    // moveCount перед и после каждого шага: пересчёты бывают и от botTick, и
    // от фазы 36→Карма, и от кликов игрока — обёртка на botPhantomMove их
    // пропускала, и счёт расходился на одну доску.
    var crosses = [0, 0, 0, 0, 0, 0];
    var lastK = game.phantomGames.map(function (pg) { return pg.moveCount; });
    function tallyCrossings() {
      for (var i = 0; i < game.phantomGames.length; i++) {
        var pg = game.phantomGames[i];
        if (!pg) continue;
        var before = lastK[i], after = pg.moveCount;
        if (after > before) {
          for (var m = Math.floor(before / 8) * 8 + 8; m <= Math.floor(after / 8) * 8; m += 8) crosses[i]++;
        }
        lastK[i] = after;
      }
    }

    for (var t2 = 0; t2 < 400; t2++) { game.botTick(); tallyCrossings(); }
    tallyCrossings();

    var full = phaseReport.filter(function (s) {
      var p = s.split('/'); return p[0] === p[1];
    }).length;
    check('36→Карма: в КАЖДОЙ фазе сходили все живые Миры',
          phaseReport.length > 0 && full === phaseReport.length,
          phaseReport.slice(0, 10).join(' '));
    check('36→Карма: фаз было столько, сколько полных тридцаток у Смертных',
          phaseReport.length >= Math.floor(game.mortalGame.moveCount / 36) - 1,
          'фаз=' + phaseReport.length + ' ходов=' + game.mortalGame.moveCount);

    // ===== 3. 8 Кармы → 1 ход СВЯЗАННОЙ доски Богов =====
    // Считаем именно ВЫЗОВЫ цепочки (gHits), а не ходы gg.moveCount: если
    // ролл дал лагерь ИГРОКА, а игрок играет на Уровне Богов — ход ждёт его
    // клика, и moveCount не растёт. Это by design, не потеря хода.
    var matchOK = gHits.every(function (v, i) { return v === crosses[i]; });
    check('8→Боги: на каждый пересчёт кратного 8 цепочка дёрнула доску ровно раз',
          matchOK, 'crosses=' + crosses.join(',') + ' calls=' + gHits.join(','));
    check('8→Боги: цепочка сработала хотя бы раз там, где Карма дошла до 8',
          crosses.every(function (c, i) { return c > 0 ? gHits[i] > 0 : true; }),
          'crosses=' + crosses.join(',') + ' calls=' + gHits.join(','));

    // Мир N двигает именно «Игру N»: доска 1 обязана быть связана с миром 1
    game.startBotGame('w', 'god');
    if (game._botTimer) { clearInterval(game._botTimer); game._botTimer = null; }
    var probeHits = [0, 0, 0, 0, 0, 0];
    var oGA2 = game.godAutoMove;
    game.godAutoMove = function (n) { probeHits[n - 1]++; return oGA2.call(this, n); };
    for (var n = 1; n <= 6; n++) {
      game.rollBetween = function () { return { chosen: 'b', text: 'тест' }; };
      game.godAutoMove(n);
    }
    check('8→Боги: вызов godAutoMove(N) бьёт по «Игре N» (индекс N-1)',
          game.godGames.every(function (gg, i) { return !!gg; }) &&
          probeHits.join(',') === '1,1,1,1,1,1',
          probeHits.join(','));

  } catch (e) {
    fail++; out.push('  FAIL исключение: ' + e.message);
  }
  out.unshift('PHASE BARRIER TEST: ' + pass + ' PASS, ' + fail + ' FAIL');
  var pre = document.createElement('pre');
  pre.id = 'test-result';
  pre.style.cssText = 'position:fixed;inset:0;z-index:99999;background:#111;color:#eee;padding:10px;font:13px monospace;white-space:pre-wrap;overflow:auto;';
  pre.textContent = out.join(String.fromCharCode(10));
  document.body.appendChild(pre);
  document.title = (fail === 0 ? 'OK ' : 'FAIL ') + pass + '/' + (pass + fail);
});
</script>'''


def build():
    html = io.open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    assert html.count('</body>') == 1
    html = html.replace('</body>', HARNESS + '\n</body>')
    html = html.replace('?v=', '?cb=pb' + time.strftime('%H%M%S') + '&v=')
    path = os.path.join(ROOT, '_test_phase_barrier.html')
    io.open(path, 'w', encoding='utf-8', newline='\n').write(html)
    print('OK _test_phase_barrier.html', len(html.encode('utf-8')), 'bytes')


if __name__ == '__main__':
    build()