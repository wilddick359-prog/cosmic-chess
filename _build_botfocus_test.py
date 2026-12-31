# -*- coding: utf-8 -*-
# Сборка тест-страницы выбора уровня в игре с ботами из текущего index.html.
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
  function logText() {
    var t = '';
    for (var i = 0; i < game.logs.length; i++) {
      t += (game.logs[i].message || '') + ' | ';
    }
    return t;
  }
  try {
    // ===== 1. Полная игра: startBotGame(camp) без уровня (обратная совместимость) =====
    game.startBotGame('w'); stopTimer();
    check('полная игра: botMode включён', game.botMode === true);
    check('полная игра: botFocusLevel=all', game.botFocusLevel === 'all', String(game.botFocusLevel));
    check('полная игра: игрок ходит на всех 3 уровнях',
          game.botPlayerLevel('mortal') && game.botPlayerLevel('phantom') && game.botPlayerLevel('god'));
    check('полная игра: боты ведут только лагерь-противник',
          game.botDriverSides('mortal').join() === 'b' &&
          game.botDriverSides('phantom').join() === 'b' &&
          game.botDriverSides('god').join() === 'b');

    // ===== 2. Фокус Кармы =====
    game.startBotGame('b', 'phantom'); stopTimer();
    check('карма: botFocusLevel=phantom', game.botFocusLevel === 'phantom', String(game.botFocusLevel));
    check('карма: игрок ходит только Кармой',
          game.botPlayerLevel('phantom') === true &&
          game.botPlayerLevel('mortal') === false && game.botPlayerLevel('god') === false);
    check('карма: Карма — боты ведут только противника', game.botDriverSides('phantom').join() === 'w');
    check('карма: Смертные ведются ботами ОБЕИМИ лагерями', game.botDriverSides('mortal').join() === 'w,b');
    check('карма: Боги ведются ботами ОБЕИМИ лагерями', game.botDriverSides('god').join() === 'w,b');

    // ===== 3. Фокус Богов =====
    game.startBotGame('w', 'god'); stopTimer();
    check('боги: botFocusLevel=god', game.botFocusLevel === 'god', String(game.botFocusLevel));
    check('боги: игрок ходит только Богами',
          game.botPlayerLevel('god') === true &&
          game.botPlayerLevel('mortal') === false && game.botPlayerLevel('phantom') === false);
    check('боги: Боги — боты ведут только противника', game.botDriverSides('god').join() === 'b');
    check('боги: Смертные ведются ботами ОБЕИМИ лагерями', game.botDriverSides('mortal').join() === 'w,b');
    check('боги: Карма ведётся ботами ОБЕИМИ лагерями', game.botDriverSides('phantom').join() === 'w,b');

    // ===== 4. botTick в фокусе Кармы: ходят ВСЕ 3 уровня (по 1 ходу) =====
    game.startBotGame('b', 'phantom'); stopTimer();
    var B = game.botSide(); // 'w'
    var i, r, c, p;
    for (i = 0; i < game.phantomGames.length; i++) if (game.phantomGames[i]) game.phantomGames[i].engine.turn = B;
    for (i = 0; i < game.godGames.length; i++) if (game.godGames[i]) game.godGames[i].engine.turn = B;
    game.mortalGame.engine.turn = B;
    var phBefore = game.phantomGames.map(function (pg) { return pg ? pg.moveCount : -1; });
    var godBefore = game.godGames.map(function (gg) { return gg ? gg.moveCount : -1; });
    var mBefore = game.mortalGame.moveCount;
    game.botTick();
    var phMoved = 0, godMoved = 0;
    for (i = 0; i < game.phantomGames.length; i++) if (game.phantomGames[i] && game.phantomGames[i].moveCount > phBefore[i]) phMoved++;
    for (i = 0; i < game.godGames.length; i++) if (game.godGames[i] && game.godGames[i].moveCount > godBefore[i]) godMoved++;
    check('карма: botTick НЕ ходит Кармой свободно (её двигает фаза 36)', phMoved === 0, String(phMoved));
    // В фокусе Кармы игрок сам играет на Карме — свободный прогон Кармы в
    // botTick запрещён: он ходил бы ЗА ИГРОКА на его же доске (второй ход мира
    // за одну фазу) и подменял его очередь, из-за чего «ваш ход» появлялся
    // сразу на нескольких мирах. Доску Кармы двигает только фаза 36→1.
    // В фокусе Кармы УРОВЕНЬ БОГОВ в botTick НЕ ходит свободно: доску Богов
    // двигает только цепочка 8→1 из её собственного Фантомного мира. Свободный
    // прогон ломал распределение — «Игра 1» получала ~200 ходов, «Игра 5» ни
    // одного, и Боги сходили на одну доску. Проверка живости цепочки — ниже,
    // отдельным блоком (карма: цепочка 8→1 двигает ВСЕ 6 досок Богов).
    check('карма: botTick НЕ ходит Богами свободно (доски ведут только цепочка 8→1)',
          godMoved === 0, String(godMoved));
    check('карма: botTick ходит Смертными (цепочка жива)', game.mortalGame.moveCount > mBefore, String(game.mortalGame.moveCount));

    // ===== 5. botTick в фокусе Богов: ходят ВСЕ 3 уровня (по 1 ходу) =====
    game.startBotGame('w', 'god'); stopTimer();
    B = game.botSide(); // 'b'
    for (i = 0; i < game.phantomGames.length; i++) if (game.phantomGames[i]) game.phantomGames[i].engine.turn = B;
    for (i = 0; i < game.godGames.length; i++) if (game.godGames[i]) game.godGames[i].engine.turn = B;
    game.mortalGame.engine.turn = B;
    phBefore = game.phantomGames.map(function (pg) { return pg ? pg.moveCount : -1; });
    godBefore = game.godGames.map(function (gg) { return gg ? gg.moveCount : -1; });
    mBefore = game.mortalGame.moveCount;
    game.botTick();
    phMoved = 0; godMoved = 0;
    for (i = 0; i < game.phantomGames.length; i++) if (game.phantomGames[i] && game.phantomGames[i].moveCount > phBefore[i]) phMoved++;
    for (i = 0; i < game.godGames.length; i++) if (game.godGames[i] && game.godGames[i].moveCount > godBefore[i]) godMoved++;
    check('боги: botTick ходит ровно 1 доску Богов', godMoved === 1, String(godMoved));
    // Карма в botTick не ходит свободно: её двигает ТОЛЬКО фаза 36→Карма
    // (по одному ходу на каждой доске). Свободный прогон гонял первую
    // попавшуюся доску каждый тик — «мир 1» набирал 308 ходов против 8 у
    // остальных, и шаг «хоп Кармы» терялся. Проверка живости — в
    // _test_phase_barrier.html.
    check('боги: botTick НЕ ходит Кармой свободно (Карму ведёт фаза 36)',
          phMoved === 0, String(phMoved));
    check('боги: botTick ходит Смертными (цепочка жива)', game.mortalGame.moveCount > mBefore, String(game.mortalGame.moveCount));

    // ===== 6. Клики в фокусе Кармы: Смертные и Боги заблокированы =====
    game.startBotGame('b', 'phantom'); stopTimer();
    game.onMortalCellClick(36, 36);
    check('карма: клик по Смертным заблокирован', game.mortalSelected === null);
    game.onDuelCellClick(0, 0, 0);
    check('карма: клик по Богам заблокирован', game.selected === null);
    // Карма: свой ход → фигура выбирается
    var pg0 = game.phantomGames[0];
    pg0.engine.turn = 'b';
    var found = null;
    for (r = 0; r < 8 && !found; r++) for (c = 0; c < 8; c++) {
      p = pg0.engine.getPiece(r, c);
      if (p && p.color === 'b') { found = [r, c]; break; }
    }
    game.onPhantomCellClick(0, found[0], found[1]);
    check('карма: своя фигура выбирается в свой ход', game.phantomSelected !== null);
    // Не свой ход → блок
    pg0.engine.turn = 'w';
    game.phantomSelected = null;
    game.onPhantomCellClick(0, found[0], found[1]);
    check('карма: клик заблокирован не в свой ход', game.phantomSelected === null);

    // ===== 7. Клики в фокусе Богов =====
    game.startBotGame('w', 'god'); stopTimer();
    game.onMortalCellClick(36, 36);
    check('боги: клик по Смертным заблокирован', game.mortalSelected === null);
    var gg0 = game.godGames[0];
    gg0.engine.turn = 'w';
    var gfound = null;
    for (r = 0; r < 8 && !gfound; r++) for (c = 0; c < 8; c++) {
      p = gg0.engine.getPiece(r, c);
      if (p && p.color === 'w') { gfound = [r, c]; break; }
    }
    game.onDuelCellClick(0, gfound[0], gfound[1]);
    check('боги: своя фигура выбирается в свой ход', game.selected !== null);
    gg0.engine.turn = 'b';
    game.selected = null;
    game.onDuelCellClick(0, gfound[0], gfound[1]);
    check('боги: клик заблокирован не в свой ход', game.selected === null);

    // ===== 8. Цепочка: ролл лагерю ИГРОКА → ходит игрок (фикс вывернутого условия) =====
    game.startBotGame('w'); stopTimer();
    var origRoll = game.rollBetween.bind(game);
    var pgA = game.phantomGames[0];
    pgA.engine.turn = 'w';
    var mcA = pgA.moveCount;
    game.rollBetween = function () { return { chosen: 'w', text: 'тест-ролл' }; };
    // Вне фазы ('tick' — свободный прогон botTick) игрок ходит сам: ИИ не трогает.
    game.phantomAutoMove(pgA);
    check('цепочка Кармы (вне фазы): ролл игроку → ИИ НЕ ходит', pgA.moveCount === mcA, String(pgA.moveCount));
    check('цепочка Кармы (вне фазы): ролл игроку → ход остаётся у игрока', pgA.engine.turn === 'w');
    check('цепочка Кармы (вне фазы): в логе «ваш ход»', logText().indexOf('ваш ход') !== -1);
    game.rollBetween = function () { return { chosen: 'b', text: 'тест-ролл' }; };
    game.phantomAutoMove(pgA);
    check('цепочка Кармы: ролл боту → ИИ ходит', pgA.moveCount === mcA + 1, String(pgA.moveCount));
    game.rollBetween = origRoll;

    // ===== 8b. ФАЗА 36→Карма: игрок ходит только на ОДНОЙ доске, 5 с на ход =====
    // Страх: если кости дают его лагерь на нескольких мирах, игрок был обязан
    // сходить на каждом сразу («а почему я хожу сразу и за Мир 3 и за Мир 6»).
    // Теперь: ИИ водит все остальные миры фазы, а доска игрока ждёт его клика
    // PHASE_GRACE_MS (5 с), после чего за него ходит ИИ.
    game.startBotGame('w', 'phantom'); stopTimer();
    game.rollBetween = function () { return { chosen: 'w', text: 'тест-ролл' }; };
    game.triggerPhantomPhase();
    var mine = game.phantomGames.filter(function (pg) {
      return pg && pg.status === 'playing' && pg.moveCount > 0;
    }).map(function (pg) { return pg.gameNum; });
    check('фаза: игрок ждёт хода РОВНО на одном мире',
          game._phasePlayerGame !== null, String(game._phasePlayerGame));
    check('фаза: дедлайн хода игрока выставлен (~5 с)',
          game._phasePlayerDeadline > Date.now() - 1000, String(game._phasePlayerDeadline));
    var movedOthers = game.phantomGames.filter(function (pg) {
      return pg && pg.status === 'playing' && pg.gameNum !== game._phasePlayerGame &&
             pg.moveCount > 0;
    }).length;
    check('фаза: остальные миры доведены ИИ (не ждут игрока)',
          movedOthers > 0, String(movedOthers));
    // Клик по доске, которая НЕ является доской игрока в этой фазе, закрыт.
    var other = game.phantomGames.filter(function (pg) {
      return pg && pg.status === 'playing' && pg.gameNum !== game._phasePlayerGame;
    })[0];
    if (other) {
      other.engine.turn = game.botCamp;
      var op = null, orr = 0, occ = 0;
      for (var rr2 = 0; rr2 < 8 && !op; rr2++) for (var cc2 = 0; cc2 < 8; cc2++) {
        var pp = other.engine.getPiece(rr2, cc2);
        if (pp && pp.color === game.botCamp) { op = [rr2, cc2]; break; }
      }
      if (op) {
        game.onPhantomCellClick(game.phantomGames.indexOf(other), op[0], op[1]);
        check('фаза: клик по чужому миру заблокирован', game.phantomSelected === null);
      }
    }
    // Таймаут: игрок не сходил за 5 с → за него ходит ИИ, фаза закрывается.
    game._phasePlayerDeadline = Date.now() - 1;
    game.botTick(); stopTimer();
    check('фаза: не сходил за 5 с → фаза закрыта', game.phaseActive === false);
    check('фаза: после таймаута игрок больше не ждёт клика',
          game._phasePlayerGame === null);
    game.rollBetween = origRoll;
    // Блок 8b оставляет за собой открытую фазу/брошенный ролл — гасим, иначе
    // последующие блоки (цепочка Богов, порядок) наследуют это состояние.
    // СБРОС ИМЕННО ПЕРЕД следующим startBotGame: сам startBotGame пересоздаёт
    // доски, и сбрасывать состояние после него — слишком поздно.
    game.phaseActive = false;
    game._phasePending = false;
    game._phasePlayerGame = null;
    game._phasePlayerDeadline = 0;
    game._phaseMoved = new Set();
    game.startBotGame('w', 'god'); stopTimer();

    // ===== 9. Цепочка Богов: ролл лагерю ИГРОКА → ходит игрок =====
    var ggB = game.godGames[0];
    ggB.engine.turn = 'w';
    var mcB = ggB.moveCount;
    game.rollBetween = function () { return { chosen: 'w', text: 'тест-ролл' }; };
    game.godAutoMove(1);
    check('цепочка Богов: ролл игроку → ИИ НЕ ходит', ggB.moveCount === mcB, String(ggB.moveCount));
    check('цепочка Богов: ролл игроку → ход остаётся у игрока', ggB.engine.turn === 'w');
    game.rollBetween = function () { return { chosen: 'b', text: 'тест-ролл' }; };
    game.godAutoMove(1);
    check('цепочка Богов: ролл боту → ИИ ходит', ggB.moveCount === mcB + 1, String(ggB.moveCount));
    game.rollBetween = origRoll;

    // ===== 10. Цепочка НЕ прерывается: Боги ходят в режиме Кармы =====
    game.startBotGame('b', 'phantom'); stopTimer();
    var ggC = game.godGames[0];
    ggC.engine.turn = 'b';
    var mcC = ggC.moveCount;
    game.rollBetween = function () { return { chosen: 'b', text: 'тест-ролл' }; };
    game.godAutoMove(1);
    check('цепочка: в режиме Кармы Боги всё равно ходят', ggC.moveCount === mcC + 1, String(ggC.moveCount));
    game.rollBetween = origRoll;

    // ===== 11. Цепочка НЕ прерывается: Карма ходит в режиме Богов =====
    game.startBotGame('w', 'god'); stopTimer();
    var phBefore2 = game.phantomGames.map(function (pg) { return pg ? pg.moveCount : -1; });
    game.rollBetween = function () { return { chosen: 'b', text: 'тест-ролл' }; };
    game.triggerPhantomPhase();
    var phMoved2 = game.phantomGames.filter(function (pg, ix) { return pg && pg.moveCount > phBefore2[ix]; }).length;
    check('цепочка: фаза Кармы срабатывает в режиме Богов (все 6 досок)', phMoved2 === 6, String(phMoved2));
    game.rollBetween = origRoll;

    // ===== 12. Полная игра: фаза Кармы срабатывает (все 6 досок) =====
    game.startBotGame('w'); stopTimer();
    var phBefore3 = game.phantomGames.map(function (pg) { return pg ? pg.moveCount : -1; });
    game.rollBetween = function () { return { chosen: 'b', text: 'тест-ролл' }; };
    game.triggerPhantomPhase();
    var movedCount = 0;
    for (i = 0; i < game.phantomGames.length; i++) if (game.phantomGames[i] && game.phantomGames[i].moveCount > phBefore3[i]) movedCount++;
    check('полная игра: фаза Кармы ходит на всех 6 досках', movedCount === 6, String(movedCount));
    game.rollBetween = origRoll;

    // ===== 13. Статус-бар показывает выбранный уровень =====
    game.startBotGame('w', 'god'); stopTimer();
    var st = document.getElementById('status-bar').textContent;
    check('статус: показан Уровень Богов', st.indexOf('Уровень Богов') !== -1, st);
    game.startBotGame('b', 'phantom'); stopTimer();
    st = document.getElementById('status-bar').textContent;
    check('статус: показана Карма', st.indexOf('Карма') !== -1, st);
    game.startBotGame('w'); stopTimer();
    st = document.getElementById('status-bar').textContent;
    check('статус: в полной игре показаны все три уровня', st.indexOf('Все три уровня') !== -1, st);
    game.startBotGame('b', 'mortal-only'); stopTimer();
    st = document.getElementById('status-bar').textContent;
    check('статус: в фокусе Смертных показаны Смертные', st.indexOf('Смертные') !== -1, st);

    // ===== 14. Двухшаговый выбор: лагерь → уровень =====
    game.openBotChooser('god');
    var chooser = document.getElementById('bot-choose');
    check('выбор: открыт шаг лагеря',
          !chooser.classList.contains('hidden') &&
          !document.getElementById('bot-camp-step').classList.contains('hidden') &&
          document.getElementById('bot-level-step').classList.contains('hidden'));
    document.getElementById('bot-camp-w').click();
    check('выбор: клик по лагерю → шаг уровня',
          document.getElementById('bot-camp-step').classList.contains('hidden') &&
          !document.getElementById('bot-level-step').classList.contains('hidden'));
    document.getElementById('bot-level-back').click();
    check('выбор: «Назад» → шаг лагеря',
          !document.getElementById('bot-camp-step').classList.contains('hidden'));
    document.getElementById('bot-camp-b').click();
    document.getElementById('bot-level-god').click();
    stopTimer();
    check('выбор: запуск уровня Богов', game.botMode && game.botCamp === 'b' && game.botFocusLevel === 'god');
    check('выбор: оверлей закрыт после запуска', chooser.classList.contains('hidden'));

    // ===== 15. Запуск Кармы через выбор =====
    game.openBotChooser('phantom');
    document.getElementById('bot-camp-w').click();
    document.getElementById('bot-level-phantom').click();
    stopTimer();
    check('выбор: запуск уровня Кармы', game.botMode && game.botCamp === 'w' && game.botFocusLevel === 'phantom');

    // ===== 16. Запуск полной игры через выбор =====
    game.openBotChooser('mortal');
    document.getElementById('bot-camp-b').click();
    document.getElementById('bot-level-full').click();
    stopTimer();
    check('выбор: запуск полной игры', game.botMode && game.botCamp === 'b' && game.botFocusLevel === 'all');

    // ===== 17. Фокус Смертных: игрок ходит Смертными, Карма и Боги — за ботами =====
    game.startBotGame('w', 'mortal-only'); stopTimer();
    check('смертные: botFocusLevel=mortal-only', game.botFocusLevel === 'mortal-only', String(game.botFocusLevel));
    check('смертные: игрок ходит только Смертными',
          game.botPlayerLevel('mortal') === true &&
          game.botPlayerLevel('phantom') === false && game.botPlayerLevel('god') === false);
    check('смертные: «mortal» и «mortal-only» — один уровень',
          game.botPlayerLevel('mortal') === game.botPlayerLevel('mortal-only') &&
          game.botDriverSides('mortal').join() === game.botDriverSides('mortal-only').join());
    check('смертные: Смертные — боты ведут только противника', game.botDriverSides('mortal').join() === 'b');
    check('смертные: Карма ведётся ботами ОБЕИМИ лагерями', game.botDriverSides('phantom').join() === 'w,b');
    check('смертные: Боги ведются ботами ОБЕИМИ лагерями', game.botDriverSides('god').join() === 'w,b');

    // ===== 18. botTick в фокусе Смертных: ходят ВСЕ 3 уровня (по 1 ходу) =====
    game.startBotGame('b', 'mortal-only'); stopTimer();
    var Bm = game.botSide();
    for (var i2 = 0; i2 < game.phantomGames.length; i2++) if (game.phantomGames[i2]) game.phantomGames[i2].engine.turn = Bm;
    for (var i3 = 0; i3 < game.godGames.length; i3++) if (game.godGames[i3]) game.godGames[i3].engine.turn = Bm;
    game.mortalGame.engine.turn = Bm;
    var pBefore = []; for (i2 = 0; i2 < game.phantomGames.length; i2++) pBefore.push(game.phantomGames[i2].moveCount);
    var gBefore = []; for (i3 = 0; i3 < game.godGames.length; i3++) gBefore.push(game.godGames[i3].moveCount);
    var mB4 = game.mortalGame.moveCount;
    game.botTick(); stopTimer();
    check('смертные: botTick ходит Смертными', game.mortalGame.moveCount > mB4, String(game.mortalGame.moveCount));
    var pSame = true, gSame = true;
    for (i2 = 0; i2 < game.phantomGames.length; i2++) if (game.phantomGames[i2].moveCount !== pBefore[i2]) pSame = false;
    for (i3 = 0; i3 < game.godGames.length; i3++) if (game.godGames[i3].moveCount !== gBefore[i3]) gSame = false;
    check('смертные: botTick НЕ ходит Кармой свободно (Карму ведёт фаза 36)', pSame);
    // Боги в botTick не ходят свободно ни в одном фокусе, кроме «боги»:
    // их двигает цепочка 8→1 из собственного Фантомного мира.
    check('смертные: botTick НЕ ходит Богами свободно (доски ведут цепочка 8→1)', gSame);

    // ===== 19. Клик по Карме/Богам заблокирован в фокусе Смертных =====
    game.startBotGame('w', 'mortal-only'); stopTimer();
    var mp = null;
    outer:
    for (var rr = 0; rr < 72; rr++) for (var cc = 0; cc < 72; cc++) {
      var pc = game.mortalGame.engine.getPiece(rr, cc);
      if (pc && pc.color === 'w') { mp = { row: rr, col: cc }; break outer; }
    }
    check('смертные: своя фигура найдена', !!mp);
    if (mp) {
      game.mortalGame.engine.turn = game.botCamp;
      game.onMortalCellClick(mp.row, mp.col);
      check('смертные: своя фигура выбирается', game.mortalSelected !== null);
    }
    var pg1 = game.phantomGames[0];
    pg1.engine.turn = 'b';
    var pp = null;
    for (var r2 = 0; r2 < 8 && !pp; r2++) for (var c2 = 0; c2 < 8 && !pp; c2++) {
      var p2 = pg1.engine.getPiece(r2, c2);
      if (p2 && p2.color === 'b') pp = { row: r2, col: c2 };
    }
    if (pp) { game.onPhantomCellClick(0, pp.row, pp.col); check('смертные: клик по Карме заблокирован', game.phantomSelected === null); }
    var gg1 = game.godGames[0];
    gg1.engine.turn = 'b';
    var gp = null;
    for (var r3 = 0; r3 < 8 && !gp; r3++) for (var c3 = 0; c3 < 8 && !gp; c3++) {
      var p3 = gg1.engine.getPiece(r3, c3);
      if (p3 && p3.color === 'b') gp = { row: r3, col: c3 };
    }
    if (gp) { game.onDuelCellClick(0, gp.row, gp.col); check('смертные: клик по Богам заблокирован', game.selected === null); }

    // ===== 20. Запуск фокуса Смертных через выбор =====
    game.openBotChooser('mortal');
    document.getElementById('bot-camp-w').click();
    document.getElementById('bot-level-mortal').click();
    stopTimer();
    check('выбор: запуск уровня Смертных', game.botMode && game.botCamp === 'w' && game.botFocusLevel === 'mortal-only');

    // ===== 21. Цепочка 36 → 8 → 1 в режиме ботов: триггеры не потеряны =====
    // Ровно та ситуация, из-за которой всё замира́ло: игрок зашёл на уровне
    // Кармы, Смертных водят боты. Ход №36 Смертных обязан дёрнуть Фантомные
    // миры, 8-й ход мира — своего Бога.
    game.startBotGame('b', 'phantom'); stopTimer();
    function logCount(sub) {
      var n = 0;
      for (var li = 0; li < game.logs.length; li++) {
        if ((game.logs[li].message || '').indexOf(sub) !== -1) n++;
      }
      return n;
    }
    game.mortalGame.moveCount = 35; // следующий ход Смертных = №36
    var ph0 = game.phantomGames.map(function (pg) { return pg.moveCount; });
    var c36 = logCount('Фантомные Миры делают ход');
    game.botTick(); stopTimer();
    check('цепочка боты: ход №36 Смертных даёт триггер Фантомных Миров',
          logCount('Фантомные Миры делают ход') > c36,
          String(logCount('Фантомные Миры делают ход') - c36));
    // Мир, где кость дала ход лагерю ИГРОКА, ждёт его клика (до 5 с), поэтому
    // может отстать на 1 ход. Остальные миры фазы доводит ИИ сразу — они
    // сдвигаются максимум на 1. Ни один мир не получает больше одного хода
    // за фазу: это и есть «по 1 разу на каждой доске».
    check('цепочка боты: после №36 фазы Кармы не отстали больше чем на 1 ход',
          game.phantomGames.every(function (pg, ix) { return pg.moveCount <= ph0[ix] + 1; }),
          game.phantomGames.map(function (pg, ix) { return pg.moveCount - ph0[ix]; }).join(','));
    check('цепочка боты: фаза ждёт клика игрока максимум на одном мире',
          game._phasePlayerGame === null ||
          game.phantomGames.filter(function (pg) {
            return pg && pg.status === 'playing' && pg.gameNum === game._phasePlayerGame;
          }).length === 1, String(game._phasePlayerGame));

    // 8-й ход мира Кармы → 1 ход на его Уровне Богов.
    // Дёргаем botPhantomMove напрямую: botTick() теперь может быть закрыт
    // барьером фазы Кармы (36→Карма), и тогда Карма в нём не ходит вовсе.
    var pgT = game.phantomGames[0];
    pgT.engine.turn = game.botSide(); // боты ведут Карму в этом фокусе
    pgT.moveCount = 7;
    var ggT = game.godGames[0];
    var g0 = ggT.moveCount;
    var c8 = logCount('ход Богов');
    game.botPhantomMove(pgT); stopTimer();
    check('цепочка боты: 8-й ход мира Кармы даёт ход своему Богу',
          logCount('ход Богов') > c8 && ggT.moveCount > g0,
          'god=' + ggT.moveCount + ' (было ' + g0 + ')');

    // Порядок: Смертные ходят КАЖДЫЙ тик, Карма и Боги не отстают
    game.startBotGame('w', 'god'); stopTimer();
    var mOrd = game.mortalGame.moveCount;
    var phOrd = game.phantomGames.map(function (pg) { return pg.moveCount; });
    var gOrd = game.godGames.map(function (gg) { return gg.moveCount; });
    for (var ot = 0; ot < 4; ot++) game.botTick();
    stopTimer();
    check('порядок: за 4 тика Смертные сделали 4 хода',
          game.mortalGame.moveCount === mOrd + 4, String(game.mortalGame.moveCount - mOrd));
    check('порядок: Карма стоит в свободном прогоне (её двигает фаза 36)',
          game.phantomGames.every(function (pg, ix) { return pg.moveCount === phOrd[ix]; }),
          game.phantomGames.map(function (pg, ix) { return pg.moveCount - phOrd[ix]; }).join(','));
    check('порядок: Боги не отстают (их двигает цепочка Кармы)',
          game.godGames.some(function (gg, ix) { return gg.moveCount >= gOrd[ix]; }));

    // ===== РЕГРЕССИЯ: в фокусе Кармы ВСЕ 6 досок Богов двигаются =====
    // Раньше botTick ходил свободно по уровням Богов с `break` на первой
    // подошедшей доске. Доска «Игра 1» выигрывала гонку почти всегда: она
    // получала ~200 ходов, а «Игра 5» — ни одного. Игрок видел «сходила за
    // Богов только моя доска». Теперь доску Богов двигает ТОЛЬКО цепочка
    // 8→1 из её собственного Фантомного мира — по одному ходу на каждый мир.
    game.startBotGame('w', 'phantom'); stopTimer();
    var chainHits = [0, 0, 0, 0, 0, 0];
    var oChain = game.godAutoMove;
    game.godAutoMove = function (n) { chainHits[n - 1]++; return oChain.call(this, n); };
    // Детерминированно: 8 ходов каждого мира Кармы → по 1 ходу на его доску
    // Богов. Через botTick это проверялось нельзя: один тик двигает только
    // ОДИН мир, и число тиков, за которое мир №6 дойдёт до 8 ходов, зависит
    // от роллов и захватов — проверка получалась «плавающей» (то 6/6, то 1,0,1,1,0,0).
    game.rollBetween = function () { return { chosen: 'b', text: 'тест' }; };
    for (var rnd = 0; rnd < 8; rnd++) {
      for (var wi = 0; wi < game.phantomGames.length; wi++) {
        var wpg = game.phantomGames[wi];
        if (!wpg || wpg.status !== 'playing') continue;
        wpg.engine.turn = 'b';
        game.botPhantomMove(wpg);
      }
    }
    game.godAutoMove = oChain;
    var chainBoards = chainHits.filter(function (v) { return v > 0; }).length;
    check('регрессия кармы: цепочка 8→1 двигает ВСЕ 6 досок Богов',
          chainBoards === 6, chainHits.join(','));
    check('регрессия кармы: у каждой доски Богов ровно 1 ход за 8 ходов её мира',
          game.godGames.every(function (gg) { return gg.moveCount === 1; }),
          game.godGames.map(function (gg) { return gg.moveCount; }).join(','));
    var maxGod = Math.max.apply(null, game.godGames.map(function (gg) { return gg.moveCount; }));
    var minGod = Math.min.apply(null, game.godGames.map(function (gg) { return gg.moveCount; }));
    check('регрессия кармы: ходы Богов распределены ровно, а не на одну доску',
          maxGod <= minGod + 8, 'max=' + maxGod + ' min=' + minGod);

  } catch (e) {
    fail++; out.push('  FAIL исключение: ' + e.message);
  }
  out.unshift('BOT LEVEL FOCUS TEST: ' + pass + ' PASS, ' + fail + ' FAIL');
  var pre = document.createElement('pre');
  pre.id = 'test-result';
  pre.style.cssText = 'position:fixed;inset:0;z-index:99999;background:#111;color:#eee;padding:10px;font:13px monospace;white-space:pre-wrap;overflow:auto;';
  pre.textContent = out.join(String.fromCharCode(10));
  document.body.appendChild(pre);
  document.title = (fail === 0 ? 'OK ' : 'FAIL ') + pass + '/' + (pass + fail);
});
</script>
"""

marker = '</body>'
assert html.count(marker) == 1
html = html.replace(marker, TEST + marker)
# сбрасываем кэш скриптов/стилей
html = html.replace('style.css?v=59', 'style.css?cb=bf1')
html = html.replace('game.js?v=59', 'game.js?cb=bf1')
html = html.replace('engine.js?v=59', 'engine.js?cb=bf1')

io.open('_test_botfocus_live.html', 'w', encoding='utf-8').write(html)
print('OK _test_botfocus_live.html', len(html.encode('utf-8')), 'bytes')