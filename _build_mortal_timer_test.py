# Проверка таймера 5 с на Уровне Смертных.
import io, os, re, subprocess, sys, time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

html = io.open('index.html', 'r', encoding='utf-8').read()

TEST = u"""
<script>
window.addEventListener('DOMContentLoaded', function () {
  var out = [], pass = 0, fail = 0;
  function check(n, c, x) {
    if (c) { pass++; out.push('  PASS ' + n); }
    else { fail++; out.push('  FAIL ' + n + (x ? ' :: ' + x : '')); }
  }
  function stopTimer() { if (game && game._botTimer) { clearInterval(game._botTimer); game._botTimer = null; } }
  try {
    // ===== 1. Игрок на Смертных, его очередь → отсчёт ставится, потом ИИ ходит =====
    game.startBotGame('w', 'mortal-only'); stopTimer();
    var mg = game.mortalGame;
    mg.engine.turn = 'w';           // очередь игрока
    game._mortalPlayerDeadline = 0;

    game.botTick(); stopTimer();
    check('1. отсчёт хода игрока поставлен', game._mortalPlayerDeadline > 0,
          String(game._mortalPlayerDeadline));
    var mc = mg.moveCount;
    game.botTick(); stopTimer();
    check('1. пока 5 с не прошло — ИИ НЕ ходит за игрока', mg.moveCount === mc,
          String(mg.moveCount - mc));

    // Истекаем отсчёт
    game._mortalPlayerDeadline = Date.now() - 1;
    game.botTick(); stopTimer();
    check('1. через 5 с ИИ ходит за игрока', mg.moveCount === mc + 1,
          String(mg.moveCount - mc));
    check('1. отсчёт сброшен после хода ИИ', game._mortalPlayerDeadline === 0,
          String(game._mortalPlayerDeadline));

    // ===== 2. Игрок сходил сам → отсчёт сброшен, ИИ не дублирует ход =====
    game.startBotGame('w', 'mortal-only'); stopTimer();
    var mg2 = game.mortalGame;
    mg2.engine.turn = 'w';
    game._mortalPlayerDeadline = Date.now() + 5000;
    var e = mg2.engine, from = null, to = null;
    for (var r = 0; r < e.size && !from; r++) for (var c = 0; c < e.size; c++) {
      var p = e.getPiece(r, c);
      if (!p || p.color !== 'w') continue;
      var ms = e.getMovesRaw(r, c);
      if (ms && ms.length) { from = [r, c]; to = [ms[0].row, ms[0].col]; break; }
    }
    var before = mg2.moveCount;
    game.onMortalCellClick(from[0], from[1]);
    check('2. фигура выбрана', !!(game.mortalSelected));
    game.onMortalCellClick(to[0], to[1]);
    check('2. игрок сходил сам', mg2.moveCount === before + 1, String(mg2.moveCount - before));
    check('2. отсчёт сброшен после хода игрока', game._mortalPlayerDeadline === 0,
          String(game._mortalPlayerDeadline));
    var afterPlayer = mg2.moveCount;
    // очередь теперь у бота — бот ходит сам, но отсчёт игрока не должен вырасти
    game.botTick(); stopTimer();
    check('2. ИИ не сходил ЗА игрока после его хода',
          game._mortalPlayerDeadline === 0, String(game._mortalPlayerDeadline));

    // ===== 3. Не наш уровень (игрок на Карме) → таймер Смертных НЕ тикает =====
    game.startBotGame('w', 'phantom'); stopTimer();
    game.mortalGame.engine.turn = 'w';   // ход лагеря игрока, но уровень не его
    game._mortalPlayerDeadline = 0;
    game.botTick(); stopTimer();
    check('3. на чужом уровне таймер Смертных не ставится',
          game._mortalPlayerDeadline === 0, String(game._mortalPlayerDeadline));

    // ===== 4. Очередь бота → таймер не ставится =====
    game.startBotGame('w', 'mortal-only'); stopTimer();
    game.mortalGame.engine.turn = 'b';   // очередь бота (его водят боты)
    game._mortalPlayerDeadline = 0;
    game.botTick(); stopTimer();
    check('4. в очередь бота таймер игрока не ставится',
          game._mortalPlayerDeadline === 0, String(game._mortalPlayerDeadline));

    // ===== 5. Во время фазы Кармы таймер Смертных НЕ сжигает ход игрока =====
    game.startBotGame('w', 'mortal-only'); stopTimer();
    game.mortalGame.engine.turn = 'w';
    game._mortalPlayerDeadline = Date.now() - 1;   // «просрочен»
    game.phaseActive = true;                        // фаза открыта
    game._phasePlayerGame = 1;
    game._phasePlayerDeadline = Date.now() + 5000;  // Карма ждёт игрока
    var mc5 = game.mortalGame.moveCount;
    game.botTick(); stopTimer();
    check('5. пока фаза Кармы открыта — Смертные стоят (ход игрока не сожжён)',
          game.mortalGame.moveCount === mc5, String(game.mortalGame.moveCount - mc5));
    game.phaseActive = false; game._phasePlayerGame = null;

    // ===== 6. Регрессия: цепочка 36 → Карма жива на уровне Смертных =====
    game.startBotGame('w', 'mortal-only'); stopTimer();
    game.botFocusLevel = 'god';   // боты ведут Смертных -> ход №36 делает botMortalMove
    var trig = 0;
    var origTrig = game.triggerPhantomPhase.bind(game);
    game.triggerPhantomPhase = function () { trig++; return origTrig(); };
    for (var t = 0; t < 80; t++) { game.botTick(); stopTimer(); }
    check('6. цепочка 36→Карма сработала на уровне Смертных', trig >= 2, String(trig));

    // ===== 7. Подсказка «ВАШ ХОД» в статусе — иначе доска выглядит зависшей =====
    game.startBotGame('w', 'mortal-only'); stopTimer();
    game.mortalGame.engine.turn = 'w';
    game._mortalPlayerDeadline = Date.now() + 4000;
    game.renderMortal();
    var st = document.getElementById('mortal-status');
    var stTxt = st ? st.textContent : '';
    check('7. в статусе видно «ВАШ ХОД»', stTxt.indexOf('ВАШ ХОД') !== -1, stTxt.slice(-70));
    check('7. в статусе показан остаток отсчёта', /ВАШ ХОД \\(\\d+ с/.test(stTxt), stTxt.slice(-70));
    // Очередь бота — подсказки быть не должно
    game.mortalGame.engine.turn = 'b';
    game._mortalPlayerDeadline = 0;
    game.renderMortal();
    stTxt = st ? st.textContent : '';
    check('7. в очередь бота подсказки «ВАШ ХОД» нет',
          stTxt.indexOf('ВАШ ХОД') === -1, stTxt.slice(-70));

    out.unshift('MORTAL TIMER TEST: ' + pass + ' PASS, ' + fail + ' FAIL');
    document.title = (fail === 0 ? 'OK ' + pass + '/' + (pass + fail) : 'FAIL ' + pass + '/' + (pass + fail));
    var pre = document.createElement('pre');
    pre.id = 'out';
    pre.textContent = out.join('\\n');
    document.body.appendChild(pre);
  } catch (e2) {
    document.title = 'FAIL 0/1';
    var p = document.createElement('pre');
    p.id = 'out';
    p.textContent = 'ERR ' + e2.message;
    document.body.appendChild(p);
  }
});
</script>
"""

html2 = html.replace('</body>', TEST + '</body>')
CB = 'mt1' + str(int(time.time()))
html2 = re.sub(r'(game|engine|style)\.(js|css)\?v=\d+', lambda m: m.group(0).split('?')[0] + '?cb=' + CB, html2)
io.open('_test_mortal_timer.html', 'w', encoding='utf-8').write(html2)

CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
if not os.path.exists(CHROME):
    CHROME = r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe'
url = 'http://127.0.0.1:8799/_test_mortal_timer.html?cb=' + str(int(time.time()))
proc = subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-sandbox',
                       '--virtual-time-budget=40000', '--dump-dom', url],
                      capture_output=True, timeout=300)
dom = proc.stdout.decode('utf-8', 'replace')
m = re.search(r'<pre id="out">(.*?)</pre>', dom, re.DOTALL)
print(re.sub(r'<[^>]+>', '', m.group(1)) if m else 'NO OUT')