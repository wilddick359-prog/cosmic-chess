# -*- coding: utf-8 -*-
# Сборка теста «Все связи Кармы на всех уровнях» из текущего index.html.
# Проверяет цепочку Бог ↔ Карма (4 фигуры) ↔ Наместник + свита (6 фигур)
# в НОВОЙ полной игре на всех трёх уровнях.
import io

html = io.open('index.html', 'r', encoding='utf-8').read()

TEST = u"""
<script>
window.addEventListener('DOMContentLoaded', function () {
  var out = [], pass = 0, fail = 0;
  function check(name, cond, extra) {
    if (cond) { pass++; out.push('  PASS ' + name); }
    else { fail++; out.push('  FAIL ' + name + (extra ? ' :: ' + extra : '')); }
  }
  function stopTimer() { if (game && game._botTimer) { clearInterval(game._botTimer); game._botTimer = null; } }

  // Собрать все фигуры доски в список {r, c, p}
  function allPieces(e) {
    var list = [];
    for (var r = 0; r < e.size; r++)
      for (var c = 0; c < e.size; c++) {
        var p = e.getPiece(r, c);
        if (p) list.push({ r: r, c: c, p: p });
      }
    return list;
  }
  // Все фигуры с данным godId на доске e
  function byGod(e, godId) {
    return allPieces(e).filter(function (x) { return x.p.godId === godId; });
  }

  try {
    // ===== НОВАЯ ПОЛНАЯ ИГРА: все три уровня =====
    game.newGame();
    stopTimer();
    check('режим: не бот, не сеть', !game.botMode && !game.netMode);

    // ----- 1. Реестр Богов -----
    check('реестр: 48 Богов', GOD_LIST.length === 48, String(GOD_LIST.length));
    check('реестр: 24 белых + 24 чёрных',
          GOD_LIST.filter(function (g) { return g.color === 'w'; }).length === 24 &&
          GOD_LIST.filter(function (g) { return g.color === 'b'; }).length === 24);

    // ----- 2. УРОВЕНЬ БОГОВ: 6 досок × 8 фигур, у каждой свой godId -----
    var godPieces = [];
    for (var gi = 0; gi < game.godGames.length; gi++) {
      var gg = game.godGames[gi];
      var gp = allPieces(gg.engine);
      check('боги: Игра ' + (gi + 1) + ' — 8 фигур', gp.length === 8, String(gp.length));
      for (var k = 0; k < gp.length; k++) godPieces.push(gp[k].p);
    }
    check('боги: всего 48 фигур на 6 досках', godPieces.length === 48, String(godPieces.length));
    var godIdsOnBoard = {};
    var dupGod = 0, noId = 0;
    for (var i = 0; i < godPieces.length; i++) {
      if (!godPieces[i].godId) { noId++; continue; }
      if (godIdsOnBoard[godPieces[i].godId]) dupGod++;
      godIdsOnBoard[godPieces[i].godId] = true;
    }
    check('боги: у каждой фигуры есть godId', noId === 0, String(noId));
    check('боги: godId не повторяются', dupGod === 0, String(dupGod));
    check('боги: на доске ровно 48 уникальных godId', Object.keys(godIdsOnBoard).length === 48,
          String(Object.keys(godIdsOnBoard).length));
    // Бог стоит на СВОЁЙ доске: godId «g{N}...» → Игра N
    var wrongBoard = 0;
    for (var b = 0; b < game.godGames.length; b++) {
      var bp = allPieces(game.godGames[b].engine);
      for (var q = 0; q < bp.length; q++) {
        var m = /^g(\\d)/.exec(bp[q].p.godId || '');
        if (!m || parseInt(m[1], 10) !== b + 1) wrongBoard++;
      }
    }
    check('боги: каждый Бог стоит на своей доске (g{N} → Игра N)', wrongBoard === 0, String(wrongBoard));

    // ----- 3. УРОВЕНЬ КАРМЫ: у каждого Бога ровно 4 фигуры Кармы -----
    check('карма: 6 Фантомных миров', game.phantomGames.length === 6);
    var kc = game.karmaCounts();
    check('карма: karmaCounts покрывает все 48 Богов', Object.keys(kc).length === 48, String(Object.keys(kc).length));
    var kcMin = 99, kcMax = -1, kcBad = [];
    for (var g2 = 0; g2 < GOD_LIST.length; g2++) {
      var n = kc[GOD_LIST[g2].id];
      if (n < kcMin) kcMin = n;
      if (n > kcMax) kcMax = n;
      if (n !== 4) kcBad.push(GOD_LIST[g2].id + '=' + n);
    }
    check('карма: у каждого Бога ровно 4 фигуры Кармы', kcBad.length === 0, kcBad.slice(0, 6).join(','));
    check('карма: min=4 max=4', kcMin === 4 && kcMax === 4, kcMin + '/' + kcMax);
    // Всего фигур Кармы = 192 (6 досок × 32)
    var karmaTotal = 0;
    for (var pi = 0; pi < game.phantomGames.length; pi++) karmaTotal += allPieces(game.phantomGames[pi].engine).length;
    check('карма: всего 192 фигуры на 6 досках', karmaTotal === 192, String(karmaTotal));
    // Карма каждого Бога лежит на его мире: godId «g{N}...» → мир N
    var karmaWrongWorld = 0;
    for (var pi2 = 0; pi2 < game.phantomGames.length; pi2++) {
      var kp = allPieces(game.phantomGames[pi2].engine);
      for (var q2 = 0; q2 < kp.length; q2++) {
        var m2 = /^g(\\d)/.exec(kp[q2].p.godId || '');
        if (!m2 || parseInt(m2[1], 10) !== pi2 + 1) karmaWrongWorld++;
      }
    }
    check('карма: Карма каждого Бога на своём мире', karmaWrongWorld === 0, String(karmaWrongWorld));
    // Явная проверка по каждому миру 1..6 (в обе стороны):
    //  a) на доске N нет чужой Кармы (все godId начинаются с g{N});
    //  b) у каждого из 8 Богов игры N ровно 4 фигуры Кармы ИМЕННО на доске N.
    for (var pn = 1; pn <= 6; pn++) {
      var pgn = game.phantomGames[pn - 1];
      var foreign = 0, missing = 0, detail = [];
      var piecesN = allPieces(pgn.engine);
      for (var fn = 0; fn < piecesN.length; fn++) {
        var gidN = piecesN[fn].p.godId || '';
        if (gidN.charAt(0) !== 'g' || parseInt(gidN.charAt(1), 10) !== pn) { foreign++; detail.push(gidN); }
      }
      for (var gn = 0; gn < GOD_LIST.length; gn++) {
        var godN = GOD_LIST[gn];
        if (godN.game !== pn) continue;
        var cntN = pgn.countKarma(godN.id);
        if (cntN !== 4) { missing++; detail.push(godN.name + '=' + cntN); }
      }
      check('карма: доска ' + pn + ' — только Карма Богов игры ' + pn + ' (чужой: ' + foreign + ', некомплект: ' + missing + ')',
            foreign === 0 && missing === 0, detail.slice(0, 5).join(','));
    }
    // Карма 2x2: 4 фигуры одного Бога стоят в одном 2x2 квадрате
    var karmaNotSquare = 0;
    for (var pi3 = 0; pi3 < game.phantomGames.length; pi3++) {
      var e3 = game.phantomGames[pi3].engine;
      for (var g3 = 0; g3 < GOD_LIST.length; g3++) {
        var god = GOD_LIST[g3];
        if (god.game !== pi3 + 1) continue;
        var cells = byGod(e3, god.id);
        if (cells.length !== 4) { karmaNotSquare++; continue; }
        var rs = cells.map(function (x) { return x.r; }), cs = cells.map(function (x) { return x.c; });
        var rMin = Math.min.apply(null, rs), rMax = Math.max.apply(null, rs);
        var cMin = Math.min.apply(null, cs), cMax = Math.max.apply(null, cs);
        if (rMax - rMin !== 1 || cMax - cMin !== 1) karmaNotSquare++;
      }
    }
    check('карма: 4 фигуры каждого Бога — в одном 2x2 квадрате', karmaNotSquare === 0, String(karmaNotSquare));
    // Цвет Кармы соответствует типу фигуры (KARMA_SQUARES)
    var karmaTypeBad = 0;
    for (var pi4 = 0; pi4 < game.phantomGames.length; pi4++) {
      var e4 = game.phantomGames[pi4].engine;
      for (var g4 = 0; g4 < GOD_LIST.length; g4++) {
        var god4 = GOD_LIST[g4];
        if (god4.game !== pi4 + 1) continue;
        var cells4 = byGod(e4, god4.id);
        for (var z = 0; z < cells4.length; z++) {
          if (karmaGodTypeForCol(cells4[z].c) !== god4.type) karmaTypeBad++;
        }
      }
    }
    check('карма: тип фигуры соответствует типу Бога (KARMA_SQUARES)', karmaTypeBad === 0, String(karmaTypeBad));

    // ----- 4. УРОВЕНЬ СМЕРТНЫХ: 48 наместников + свиты по 6 -----
    var me = game.mortalGame.engine;
    check('смертные: доска 72x72', me.size === 72);
    var kings = allPieces(me).filter(function (x) { return x.p.type === 'K'; });
    check('смертные: 48 королей-наместников', kings.length === 48, String(kings.length));
    var vicSeen = {}, vicDup = 0;
    for (var kk = 0; kk < kings.length; kk++) {
      if (!kings[kk].p.godId) continue;
      if (vicSeen[kings[kk].p.godId]) vicDup++;
      vicSeen[kings[kk].p.godId] = kings[kk].p.owner;
    }
    check('смертные: у каждого наместника свой Бог (без дублей)', vicDup === 0, String(vicDup));
    check('смертные: 48 уникальных godId у наместников', Object.keys(vicSeen).length === 48,
          String(Object.keys(vicSeen).length));
    // Свитa каждого наместника = 6 фигур (K + Q + R + B + N + P)
    var suiteBad = [];
    for (var vk = 0; vk < kings.length; vk++) {
      var owner = kings[vk].p.owner;
      var suite = allPieces(me).filter(function (x) { return x.p.owner === owner; });
      var types = suite.map(function (x) { return x.p.type; }).sort().join('');
      if (types !== 'KQRBNP'.split('').sort().join('')) suiteBad.push(owner + ':' + types);
    }
    check('смертные: свита каждого наместника = 6 фигур (K,Q,R,B,N,P)', suiteBad.length === 0,
          suiteBad.slice(0, 4).join(' '));
    check('смертные: всего 288 фигур (48 × 6)', allPieces(me).length === 288, String(allPieces(me).length));
    // Связь Бог↔Наместник строго 1:1 (таблица)
    var bind = validateGodViceroyBinding();
    check('связь: таблица Бог↔Наместник валидна', bind.ok, bind.problems.slice(0, 3).join('; '));
    var board = validateMortalBoardBinding(game.mortalGame);
    check('связь: фактическая доска 72x72 валидна', board.ok, board.problems.slice(0, 3).join('; '));
    var camps = validateGodViceroyCamps(game.godGames, game.mortalGame);
    check('связь: лагеря совпадают в обе стороны', camps.ok, camps.problems.slice(0, 3).join('; '));

    // ----- 5. ЕДИНАЯ ЦЕПОЧКА: у каждого Бога один и тот же godId на всех 3 уровнях -----
    var chainBroken = [];
    for (var g5 = 0; g5 < GOD_LIST.length; g5++) {
      var gid = GOD_LIST[g5].id;
      // Бог на уровне Богов
      var onGodLevel = false;
      for (var gg5 = 0; gg5 < game.godGames.length; gg5++) {
        if (byGod(game.godGames[gg5].engine, gid).length === 1) onGodLevel = true;
      }
      // Карма на уровне Кармы
      var onKarma = byGod(game.phantomGames[GOD_LIST[g5].game - 1].engine, gid).length === 4;
      // Наместник на уровне Смертных
      var vicCells = byGod(me, gid).filter(function (x) { return x.p.type === 'K'; });
      var onMortal = vicCells.length === 1;
      // Свита того же наместника тоже несёт godId
      var vicOwner = onMortal ? vicCells[0].p.owner : null;
      var suiteLinked = vicOwner ? allPieces(me).filter(function (x) { return x.p.owner === vicOwner && x.p.godId === gid; }).length === 6 : false;
      if (!onGodLevel || !onKarma || !onMortal || !suiteLinked) {
        chainBroken.push(gid + ' god=' + onGodLevel + ' karma=' + onKarma + ' vic=' + onMortal + ' suite=' + suiteLinked);
      }
    }
    check('цепочка: у всех 48 Богов godId совпадает на всех 3 уровнях', chainBroken.length === 0,
          chainBroken.slice(0, 3).join(' | '));

    // ----- 6. ПОДСВЕТКА КАРМЫ на всех трёх уровнях -----
    check('подсветка: 4 Кармы → жёлтый', game.karmaClassFor(4) === 'karma-yellow');
    check('подсветка: 3 Кармы → синий', game.karmaClassFor(3) === 'karma-blue');
    check('подсветка: 2 Кармы → белый', game.karmaClassFor(2) === 'karma-white');
    check('подсветка: 1 Карма → красный', game.karmaClassFor(1) === 'karma-red');
    check('подсветка: 0 Кармы → нет', game.karmaClassFor(0) === null);
    // Фигуры на всех трёх уровнях несут godId → подсветка должна быть жёлтой
    var hlGod = 0, hlKarma = 0, hlMortal = 0;
    for (var hg = 0; hg < godPieces.length; hg++) if (game.karmaClassForPiece(godPieces[hg]) === 'karma-yellow') hlGod++;
    for (var hk = 0; hk < game.phantomGames.length; hk++) {
      var hp = allPieces(game.phantomGames[hk].engine);
      for (var hk2 = 0; hk2 < hp.length; hk2++) if (game.karmaClassForPiece(hp[hk2].p) === 'karma-yellow') hlKarma++;
    }
    var mp = allPieces(me);
    for (var hm = 0; hm < mp.length; hm++) if (game.karmaClassForPiece(mp[hm].p) === 'karma-yellow') hlMortal++;
    check('подсветка: жёлтая на уровне Богов (48 фигур)', hlGod === 48, String(hlGod));
    check('подсветка: жёлтая на уровне Кармы (192 фигуры)', hlKarma === 192, String(hlKarma));
    check('подсветка: жёлтая на уровне Смертных (288 фигур)', hlMortal === 288, String(hlMortal));

    // ----- 7. DOM: классы Кармы реально проставлены во всех трёх уровнях -----
    game.renderAll();
    var domYellow = 0;
    var godCells = document.querySelectorAll('#god-games-container .cell.karma-yellow');
    var phCells = document.querySelectorAll('#phantom-level .cell.karma-yellow');
    var mtCells = document.querySelectorAll('#mortal-level .cell.karma-yellow');
    check('DOM: подсветка есть на уровне Богов', godCells.length === 48, String(godCells.length));
    check('DOM: подсветка есть на уровне Кармы', phCells.length === 192, String(phCells.length));
    check('DOM: подсветка есть на уровне Смертных', mtCells.length === 288, String(mtCells.length));
    domYellow = godCells.length + phCells.length + mtCells.length;
    check('DOM: всего подсвечено 528 клеток (48+192+288)', domYellow === 528, String(domYellow));

    // ----- 8. РАЗРЫВ ЦЕПОЧКИ: снос Кармы → падение Бога → падение наместника -----
    var testGod = GOD_LIST[0]; // g1wQ — Игра 1, белый Ферзь
    var pg1 = game.phantomGames[0];
    var removed = pg1.removeKarma(testGod.id);
    check('разрыв: снесено 4 фигуры Кармы', removed === 4, String(removed));
    check('разрыв: Карма этого Бога = 0', pg1.countKarma(testGod.id) === 0);
    check('разрыв: другой Бог не задет (4 Кармы)', pg1.countKarma(GOD_LIST[1].id) === 4,
          String(pg1.countKarma(GOD_LIST[1].id)));
    game.onKarmaDestroyed(testGod.id, 1);
    var godStillThere = false;
    for (var gg8 = 0; gg8 < game.godGames.length; gg8++) {
      if (byGod(game.godGames[gg8].engine, testGod.id).length > 0) godStillThere = true;
    }
    check('разрыв: Бог снят с уровня Богов', !godStillThere);
    var vicAfter = byGod(me, testGod.id).filter(function (x) { return x.p.type === 'K'; });
    check('разрыв: наместник снят с уровня Смертных', vicAfter.length === 0, String(vicAfter.length));
    var suiteAfter = allPieces(me).filter(function (x) { return x.p.godId === testGod.id; });
    check('разрыв: свита понижена (осталось 5 фигур, короля нет)', suiteAfter.length === 5, String(suiteAfter.length));
    var demotedOk = suiteAfter.every(function (x) { return x.p.type !== 'Q'; });
    check('разрыв: Ферзь свиты понижен (Q нет)', demotedOk);
    // Другие наместники не задеты
    var otherKings = allPieces(me).filter(function (x) { return x.p.type === 'K'; });
    check('разрыв: осталось 47 наместников', otherKings.length === 47, String(otherKings.length));
    // Подсветка после разрыва: у павшего Бога нет, у остальных есть
    game._karmaCounts = game.karmaCounts();
    check('разрыв: у павшего Бога подсветки нет', game.karmaClassForPiece({ godId: testGod.id }) === null);
    check('разрыв: у целого Бога подсветка жёлтая', game.karmaClassForPiece({ godId: GOD_LIST[1].id }) === 'karma-yellow');

    // ----- 9. Обратная цепочка: снос наместника → падение Бога и Кармы -----
    var g2 = GOD_LIST[1]; // g1wR
    var vic2 = byGod(me, g2.id).filter(function (x) { return x.p.type === 'K'; })[0];
    check('обратная: наместник #2 найден', !!vic2);
    if (vic2) {
      game.onViceroyCaptured(vic2.p.owner);
      var god2There = false;
      for (var gg9 = 0; gg9 < game.godGames.length; gg9++) {
        if (byGod(game.godGames[gg9].engine, g2.id).length > 0) god2There = true;
      }
      check('обратная: Бог снят с уровня Богов', !god2There);
      check('обратная: Карма снята с уровня Кармы', game.phantomGames[0].countKarma(g2.id) === 0,
            String(game.phantomGames[0].countKarma(g2.id)));
    }

    // ----- 10. Партия остаётся играбельной -----
    check('итог: партия Смертных ещё играется', game.mortalGame.status === 'playing');
    check('итог: все 6 партий Богов играются', game.godGames.every(function (g) { return g.status === 'playing'; }));
    check('итог: логи содержат проверку связи', logText().indexOf('Связь Бог↔Наместник') !== -1);
  } catch (err) {
    out.push('  EXCEPTION: ' + (err && err.message ? err.message : String(err)));
    fail++;
  }
  function logText() {
    var t = '';
    for (var i = 0; i < game.logs.length; i++) t += (game.logs[i].message || '') + ' | ';
    return t;
  }
  var head = (fail === 0 ? 'OK ' : 'FAIL ') + pass + '/' + (pass + fail);
  var pre = document.createElement('pre');
  pre.id = 'out';
  pre.textContent = 'KARMA LINKS TEST: ' + head + ', ' + fail + ' FAIL\\n' + out.join('\\n');
  document.body.insertBefore(pre, document.body.firstChild);
});
</script>
"""

marker = '</body>'
idx = html.rfind(marker)
new_html = html[:idx] + TEST + html[idx:]
io.open('_test_karma_links.html', 'w', encoding='utf-8').write(new_html)
print('OK _test_karma_links.html %d bytes' % len(new_html.encode('utf-8')))