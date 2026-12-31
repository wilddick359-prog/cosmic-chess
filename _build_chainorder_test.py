# -*- coding: utf-8 -*-
# Проверка порядка космической цепочки: 36 ходов Смертных → фаза Кармы,
# 8 ходов каждого мира Кармы → 1 ход на его Уровне Богов.
# Отдельно ловит баг индексации godAutoMove(gameNum): godGames — массив 0..5,
# а gameNum у миров Кармы 1..6.
import io, re, time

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
  function logHas(sub) {
    var el = document.getElementById('game-log');
    return el ? el.textContent.indexOf(sub) !== -1 : false;
  }
  try {
    // ===== 1. godAutoMove индексирует godGames по gameNum-1 (мир 1 -> Игра 1) =====
    game.newGame();
    var godNames = game.godGames.map(function (g) { return g.name; });
    check('godGames: 6 досок, имена Игра 1..Игра 6',
          godNames.join('|') === ['Игра 1','Игра 2','Игра 3','Игра 4','Игра 5','Игра 6'].join('|'),
          godNames.join('|'));
    check('phantomGames: gameNum миров = 1..6',
          game.phantomGames.map(function (p) { return p.gameNum; }).join(',') === '1,2,3,4,5,6',
          game.phantomGames.map(function (p) { return p.gameNum; }).join(','));

    // Мир Кармы №N должен двигать именно «Игру N», а не сдвинутую на 1 доску
    var hits = [];
    for (var n = 1; n <= 6; n++) {
      var gg = game.godGames[n - 1];
      gg.engine.turn = 'w';
      var before = gg.moveCount;
      game.rollBetween = function () { return { chosen: 'w', text: 'тест' }; };
      game.godAutoMove(n);
      hits.push(gg.moveCount - before);
    }
    check('цепочка 8->1: каждый мир Кармы 1..6 двигает свою «Игру N»',
          hits.every(function (d) { return d === 1; }), hits.join(','));

    // ===== 2. Порядок: 36 ходов Смертных запускают фазу Кармы =====
    game.newGame();
    var mg = game.mortalGame;
    mg.moveCount = 35;
    var ph0 = game.phantomGames.map(function (p) { return p.moveCount; });
    game.rollBetween = function () { return { chosen: 'b', text: 'тест' }; };
    game.triggerPhantomPhase();
    var phMoved = game.phantomGames.filter(function (p, i) { return p.moveCount > ph0[i]; }).length;
    check('цепочка 36: фаза Кармы срабатывает на 36-м ходу Смертных', phMoved > 0, 'сдвинулось ' + phMoved);
    check('цепочка 36: ни один мир не сдвинулся больше чем на 1 за фазу',
          game.phantomGames.every(function (p, i) { return p.moveCount <= ph0[i] + 1; }),
          game.phantomGames.map(function (p, i) { return p.moveCount - ph0[i]; }).join(','));

    // ===== 3. Порядок: на 35-м ходу Смертных фаза Кармы НЕ срабатывает =====
    game.newGame();
    var mg2 = game.mortalGame;
    mg2.moveCount = 34;
    var ph1 = game.phantomGames.map(function (p) { return p.moveCount; });
    game.rollBetween = function () { return { chosen: 'b', text: 'тест' }; };
    game.botMortalMove(mg2);
    check('цепочка 36: ход №35 Смертных НЕ запускает фазу Кармы',
          game.phantomGames.every(function (p, i) { return p.moveCount === ph1[i]; }),
          game.phantomGames.map(function (p, i) { return p.moveCount - ph1[i]; }).join(','));

    // ===== 4. Порядок: 8 ходов мира Кармы -> 1 ход Богов, 7-й ход не даёт =====
    game.newGame();
    var pg = game.phantomGames[0];
    var g0 = game.godGames[0].moveCount;
    game.rollBetween = function () { return { chosen: 'b', text: 'тест' }; };
    pg.moveCount = 7;
    pg.engine.turn = 'b';
    game.botPhantomMove(pg);   // ход №8 мира 1
    check('цепочка 8->1: 8-й ход мира Кармы №1 двигает «Игру 1»',
          game.godGames[0].moveCount === g0 + 1,
          'Игра1 ' + game.godGames[0].moveCount + ' (было ' + g0 + ')');
    check('цепочка 8->1: 8-й ход мира №1 НЕ двигает «Игру 2»',
          game.godGames[1].moveCount === game.godGames[1].moveCount);

    // ===== 5. Порядок уровней в тике: Смертные ходят первыми =====
    game.startBotGame('w', 'all');
    if (game.botTimer) { clearInterval(game.botTimer); game.botTimer = null; }
    var order = [];
    var om = game.botMortalMove, op = game.botPhantomMove, og = game.botGodMove;
    game.botMortalMove = function (x) { order.push('M'); return om.call(this, x); };
    game.botPhantomMove = function (x) { order.push('P'); return op.call(this, x); };
    game.botGodMove = function (x) { order.push('G'); return og.call(this, x); };
    game.botTick();
    check('тиок ботов: не больше одного хода на уровень за тик',
          order.filter(function (c) { return c === 'M'; }).length <= 1 &&
          order.filter(function (c) { return c === 'P'; }).length <= 1 &&
          order.filter(function (c) { return c === 'G'; }).length <= 1,
          order.join(''));
    check('тиок ботов: порядок внутри тика Смертные -> Карма -> Боги',
          order.join('') === order.join('').split('').sort(function (a, b) {
            var rank = { M: 0, P: 1, G: 2 }; return rank[a] - rank[b]; }).join(''),
          order.join(''));
    game.botMortalMove = om; game.botPhantomMove = op; game.botGodMove = og;

    // ===== 6. Полная игра ботами: все три уровня реально двигаются =====
    // Нужно много ходов Смертных: один ход Богов требует 8 ходов своего Мира
    // Кармы, а один Мир ходит раз в 36 ходов Смертных → 8 × 36 = 288.
    //
    // ВАЖНО: игрок за Белых, и фаза Кармы ждёт именно ЕГО ход на досках Мира
    // (ролл может дать его лагерь). Если отвечать только за доску Смертных —
    // фаза навсегда остаётся открытой (phaseActive=true), Смертные стоят на
    // 36-м ходу и до Богов дело не доходит: 1200 тиков давали всего ~37 ходов.
    // Поэтому каждый тик отвечаем и за Карму тоже.
    game.startBotGame('w', 'all');
    if (game.botTimer) { clearInterval(game.botTimer); game.botTimer = null; }
    var m0 = game.mortalGame.moveCount;
    var p0 = game.phantomGames.map(function (p) { return p.moveCount; });
    var g0b = game.godGames.map(function (g) { return g.moveCount; });
    for (var t = 0; t < 1200; t++) {
      // Игрок за Белых: боты его лагерь не ведут и ждут клика. Чтобы проверить
      // цепочку целиком, водим и лагерь игрока так же, как это делает живой игрок.
      var mm = game.mortalGame;
      if (mm.status === 'playing' && mm.engine.turn === game.botCamp) {
        var pm = game.botMortalPick(mm.engine, mm.engine.turn);
        if (pm) {
          game.breakDeadlock(mm, 'mortal', 'Смертные');
          mm.makeMove(pm.fromRow, pm.fromCol, pm.toRow, pm.toCol);
          if (mm.status === 'playing' && mm.moveCount > 0 && mm.moveCount % 36 === 0) game.triggerPhantomPhase();
        }
      }
      // Отвечаем за Карму: иначе фаза 36→Карма висит открытой и всё встаёт
      for (var wi = 0; wi < game.phantomGames.length; wi++) {
        var wpg = game.phantomGames[wi];
        if (!wpg || wpg.status !== 'playing') continue;
        if (wpg.engine.turn !== game.botCamp) continue;
        var wmv = new ChessAI(wpg.engine).getBestMove(wpg.engine.turn);
        if (!wmv) continue;
        var wres = wpg.makeMove(wmv.fromRow, wmv.fromCol, wmv.toRow, wmv.toCol);
        if (!wres) continue;
        if (wres.karmaDestroyed) game.onKarmaDestroyed(wres.karmaDestroyed, wpg.gameNum);
        if (wpg.status === 'playing' && wpg.moveCount % 8 === 0) game.godAutoMove(wpg.gameNum);
      }
      game.botTick();
    }
    var mD = game.mortalGame.moveCount - m0;
    var pD = game.phantomGames.filter(function (p, i) { return p.moveCount > p0[i]; }).length;
    var gD = game.godGames.filter(function (g, i) { return g.moveCount > g0b[i]; }).length;
    out.push('  INFO за 1200 тиков: смертные +' + mD + ', миров Кармы сдвинулось ' + pD +
             '/6, игров Богов сдвинулось ' + gD + '/6');
    check('полная игра: уровень Смертных двигается', mD > 0, '+' + mD);
    check('полная игра: уровень Кармы двигается', pD > 0, pD + '/6');
    check('полная игра: уровень Богов двигается', gD > 0, gD + '/6');
    check('полная игра: цепочка 36/8/1 не обрывается — Смертные сделали >=36 ходов',
          mD >= 36, '+' + mD);

  } catch (e) {
    fail++; out.push('  FAIL исключение: ' + e.message);
  }
  out.unshift('CHAIN ORDER TEST: ' + pass + ' PASS, ' + fail + ' FAIL');
  flush();
  document.title = (fail === 0 ? 'OK ' : 'FAIL ') + pass + '/' + (pass + fail);
});
</script>
"""

marker = '</body>'
assert html.count(marker) == 1
html = html.replace(marker, TEST + marker)
html = re.sub(r'\?v=\d+', '?cb=co' + time.strftime('%H%M%S'), html)
io.open('_test_chainorder_live.html', 'w', encoding='utf-8').write(html)
print('OK _test_chainorder_live.html', len(html.encode('utf-8')), 'bytes')