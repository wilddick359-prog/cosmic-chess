# -*- coding: utf-8 -*-
# Сборка живой проверки цепочки ходов: _test_chain36_live.html
# (index.html + harness перед </body>, тот же паттерн, что у _test_karma_live.html)
import io

HARNESS = r'''<script>
// Живая проверка цепочки: каждые 36 ходов Смертных — по 1 ходу в КАЖДОМ из
// 6 Фантомных Миров; каждые 8 ходов Фантомного мира — 1 ход на его Уровне Богов.
// Ходы Смертных делаются через реальный путь UI: game.onMortalCellClick.
const out = [];
let pass = 0, fail = 0;
function check(name, cond, info) {
  if (cond) { pass++; out.push('  PASS ' + name + (info ? '  ' + info : '')); }
  else { fail++; out.push('  FAIL ' + name + (info ? '  ' + info : '')); }
}
window.addEventListener('DOMContentLoaded', () => {
  try {
    game.startFromMenu();
    const mg = game.mortalGame;
    const pgs = game.phantomGames;
    const ggs = game.godGames;
    check('Доска Смертных создана', !!mg);
    check('6 Фантомных миров', pgs.length === 6, String(pgs.length));
    check('6 Игр Богов', ggs.length === 6, String(ggs.length));
    check('Старт: ход Смертных = 0', mg.moveCount === 0);
    check('Старт: у всех Миров Кармы ходов = 0', pgs.every(p => p.moveCount === 0));
    check('Старт: у всех Игр Богов ходов = 0', ggs.every(g => g.moveCount === 0));

    // 1 ход Смертных через реальный путь кликов (выбор фигуры → ход)
    function mortalMoveOnce() {
      const e = mg.engine;
      if (mg.status !== 'playing') return false;
      for (let r = 0; r < e.size; r++) {
        for (let c = 0; c < e.size; c++) {
          const p = e.getPiece(r, c);
          if (!p || p.color !== e.turn) continue;
          const moves = e.getMovesRaw(r, c);
          if (!moves.length) continue;
          const mv = moves[0];
          game.onMortalCellClick(r, c);
          game.onMortalCellClick(mv.row, mv.col);
          return true;
        }
      }
      return false;
    }

    // Ходы 1..35: Карма ещё НЕ должна ходить
    let ok35 = true;
    for (let i = 1; i <= 35; i++) {
      if (!mortalMoveOnce() || mg.moveCount !== i) { ok35 = false; break; }
      if (!pgs.every(p => p.moveCount === 0)) { ok35 = false; break; }
    }
    check('Ходы 1..35: счёт растёт, Карма молчит (0 ходов)', ok35, 'moveCount=' + mg.moveCount);

    // Ход №36 → триггер: в каждом из 6 миров ровно +1 ход
    const moved36 = mortalMoveOnce();
    check('Ход №36 выполнен', moved36 && mg.moveCount === 36, 'moveCount=' + mg.moveCount);
    check('После 36 ходов: в КАЖДОМ мире Кармы ровно 1 ход', pgs.every(p => p.moveCount === 1),
          pgs.map(p => p.moveCount).join(','));
    check('После 36 ходов: Боги ещё 0 (1 % 8 != 0)', ggs.every(g => g.moveCount === 0),
          ggs.map(g => g.moveCount).join(','));

    // Ходы 37..72 → второй триггер: у каждого мира +1 (итого 2)
    let ok72 = true;
    for (let i = 37; i <= 72; i++) {
      if (!mortalMoveOnce() || mg.moveCount !== i) { ok72 = false; break; }
    }
    check('Ходы 37..72 выполнены', ok72 && mg.moveCount === 72, 'moveCount=' + mg.moveCount);
    check('После 72 ходов: в каждом мире Кармы 2 хода', pgs.every(p => p.moveCount === 2),
          pgs.map(p => p.moveCount).join(','));

    // Цепочка 8 → Боги: ещё 6 фаз Кармы (миры доходят до 8 ходов)
    for (let k = 0; k < 6; k++) game.triggerPhantomPhase();
    check('После 8 ходов Кармы в каждом мире', pgs.every(p => p.moveCount === 8),
          pgs.map(p => p.moveCount).join(','));
    check('После 8 ходов Кармы: в каждой Игре Богов 1 ход', ggs.every(g => g.moveCount === 1),
          ggs.map(g => g.moveCount).join(','));

    check('Партия Смертных всё ещё играется', mg.status === 'playing');
  } catch (e) {
    fail++; out.push('  FAIL исключение: ' + e.message);
  }
  out.unshift('CHAIN TEST: ' + pass + ' PASS, ' + fail + ' FAIL');
  const pre = document.createElement('pre');
  pre.id = 'test-result';
  pre.style.cssText = 'position:fixed;inset:0;z-index:99999;background:#111;color:#eee;padding:10px;font:13px monospace;white-space:pre-wrap;overflow:auto;';
  pre.textContent = out.join(String.fromCharCode(10));
  document.body.appendChild(pre);
  document.title = (fail === 0 ? 'OK ' : 'FAIL ') + pass + '/' + (pass + fail);
});
</script>'''

idx = io.open('index.html', encoding='utf-8').read()
assert idx.count('</body>') == 1
out = idx.replace('</body>', HARNESS + '\n</body>')
io.open('_test_chain36_live.html', 'w', encoding='utf-8', newline='\n').write(out)
print('OK _test_chain36_live.html:', len(out.encode('utf-8')), 'bytes')