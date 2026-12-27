# -*- coding: utf-8 -*-
# Сборка живой проверки очерёдности ходов: _test_turns_live.html
# (index.html + harness перед </body>, тот же паттерн, что у _test_karma_live.html)
#
# Harness асинхронный (yield между фазами), чтобы страница загрузилась сразу,
# а прогресс шёл в document.title: PHASE A… → OK n/n / FAIL n/m.
#
# Что проверяется (запись каждого executeMove: доска, цвет ходившего, чья была очередь):
#  A. Одиночная игра: Смертные 35 ходов кликами — строгая очерёдность w/b/w/b…
#  B. Негатив: попытка хода не в свою очередь отклоняется (никто не ходит 2 раза подряд)
#  C. Карма: по 6 ходов кликами на каждом из 6 миров — строгая очерёдность
#  D. Боги: по 4 хода кликами на каждой из 6 игр — строгая очерёдность
#  E. Боты: бот вызывается только в свою очередь; сессия игрок+бот — очерёдность держится
import io

HARNESS = r'''<script>
// Живая проверка очерёдности: ни Белые, ни Чёрные не ходят два раза подряд.
// Записываем КАЖДЫЙ executeMove: {доска, цвет ходившего, чья была очередь до хода}.
const out = [];
let pass = 0, fail = 0;
function check(name, cond, info) {
  if (cond) { pass++; out.push('  PASS ' + name + (info ? '  ' + info : '')); }
  else { fail++; out.push('  FAIL ' + name + (info ? '  ' + info : '')); }
}
const tick = () => new Promise(r => setTimeout(r, 20));
window.addEventListener('DOMContentLoaded', async () => {
  const setTitle = (t) => { document.title = t; };
  try {
    const rec = [];
    const origExec = ChessEngine.prototype.executeMove;
    ChessEngine.prototype.executeMove = function (fr, fc, tr, tc) {
      const tb = this.turn;
      const piece = this.getPiece(fr, fc);
      const res = origExec.call(this, fr, fc, tr, tc);
      rec.push({ bid: this.__bid || '?', color: piece ? piece.color : '?', tb: tb });
      return res;
    };
    const tag = () => {
      game.mortalGame.engine.__bid = 'm';
      game.phantomGames.forEach((p, i) => { p.engine.__bid = 'p' + i; });
      game.godGames.forEach((g, i) => { g.engine.__bid = 'g' + i; });
    };
    const seq = (bid) => rec.filter(r => r.bid === bid).map(r => r.color);
    const altOK = (a) => a.every((c, i) => i === 0 || c !== a[i - 1]);
    const tbOK = (bid) => rec.filter(r => r.bid === bid).every(r => r.color === r.tb);
    const findMove = (e) => {
      for (let r = 0; r < e.size; r++) {
        for (let c = 0; c < e.size; c++) {
          const p = e.getPiece(r, c);
          if (!p || p.color !== e.turn) continue;
          const ms = e.getMovesRaw(r, c);
          if (ms.length) return { r, c, mv: ms[0] };
        }
      }
      return null;
    };

    setTitle('PHASE A: mortal');
    game.startFromMenu();
    tag();
    for (let i = 0; i < 35; i++) {
      const f = findMove(game.mortalGame.engine);
      if (!f) break;
      game.onMortalCellClick(f.r, f.c);
      game.onMortalCellClick(f.mv.row, f.mv.col);
      if (i % 5 === 0) await tick();
    }
    check('Смертные: 35 ходов сделано', game.mortalGame.moveCount === 35, 'moveCount=' + game.mortalGame.moveCount);
    check('Смертные: строгая очерёдность w/b/w/b… (35 записей)', seq('m').length === 35 && altOK(seq('m')), seq('m').join(''));
    check('Смертные: каждый ход — фигурой очереди', tbOK('m'));

    setTitle('PHASE B: negative');
    const e = game.mortalGame.engine;
    const opp = e.turn === 'w' ? 'b' : 'w';
    let fo = null;
    for (let r = 0; r < e.size && !fo; r++) {
      for (let c = 0; c < e.size && !fo; c++) {
        const p = e.getPiece(r, c);
        if (p && p.color === opp) { const ms = e.getMovesRaw(r, c); if (ms.length) fo = { r, c, mv: ms[0] }; }
      }
    }
    game.onMortalCellClick(fo.r, fo.c);
    game.onMortalCellClick(fo.mv.row, fo.mv.col);
    check('Не в свою очередь: ход отклонён (счёт не вырос)',
      game.mortalGame.moveCount === 35 && seq('m').length === 35, 'moveCount=' + game.mortalGame.moveCount);

    setTitle('PHASE C: phantom');
    for (let gi = 0; gi < 6; gi++) {
      const pe = game.phantomGames[gi].engine;
      for (let i = 0; i < 6; i++) {
        const f = findMove(pe);
        if (!f) break;
        game.onPhantomCellClick(gi, f.r, f.c);
        game.onPhantomCellClick(gi, f.mv.row, f.mv.col);
      }
      await tick();
    }
    let cOK = true, cInfo = [];
    for (let gi = 0; gi < 6; gi++) {
      const s = seq('p' + gi);
      if (s.length !== 6 || !altOK(s) || !tbOK('p' + gi)) cOK = false;
      cInfo.push(s.join(''));
    }
    check('Карма: 6 ходов на каждом из 6 миров, строгая очерёдность', cOK, cInfo.join(' '));

    setTitle('PHASE D: god');
    for (let gi = 0; gi < 6; gi++) {
      const ge = game.godGames[gi].engine;
      for (let i = 0; i < 4; i++) {
        const f = findMove(ge);
        if (!f) break;
        game.onDuelCellClick(gi, f.r, f.c);
        game.onDuelCellClick(gi, f.mv.row, f.mv.col);
      }
      await tick();
    }
    let dOK = true, dInfo = [];
    for (let gi = 0; gi < 6; gi++) {
      const s = seq('g' + gi);
      if (s.length !== 4 || !altOK(s) || !tbOK('g' + gi)) dOK = false;
      dInfo.push(s.join(''));
    }
    check('Боги: 4 хода на каждой из 6 игр, строгая очерёдность', dOK, dInfo.join(' '));

    setTitle('PHASE E: bots');
    game.startBotGame('w');
    clearInterval(game._botTimer); game._botTimer = null; // детерминизм: тикаем вручную
    tag();
    rec.length = 0;
    let botOutTurn = 0;
    const wrapBot = (name) => {
      const orig = game[name].bind(game);
      game[name] = function (arg) {
        const eng = arg.engine;
        if (eng.turn !== game.botSide()) botOutTurn++;
        return orig(arg);
      };
    };
    wrapBot('botMortalMove'); wrapBot('botPhantomMove'); wrapBot('botGodMove');
    const me = game.botCamp;
    for (let i = 0; i < 24; i++) {
      if (game.mortalGame.engine.turn === me) {
        const f = findMove(game.mortalGame.engine);
        if (f) { game.onMortalCellClick(f.r, f.c); game.onMortalCellClick(f.mv.row, f.mv.col); }
      } else if (game.phantomGames[0].engine.turn === me) {
        const f = findMove(game.phantomGames[0].engine);
        if (f) { game.onPhantomCellClick(0, f.r, f.c); game.onPhantomCellClick(0, f.mv.row, f.mv.col); }
      } else if (game.godGames[0].engine.turn === me) {
        const f = findMove(game.godGames[0].engine);
        if (f) { game.onDuelCellClick(0, f.r, f.c); game.onDuelCellClick(0, f.mv.row, f.mv.col); }
      }
      game.botTick();
      if (i % 4 === 0) await tick();
    }
    check('Боты: ни один bot*Move не вызван не в свою очередь', botOutTurn === 0, 'outOfTurn=' + botOutTurn);
    check('Бот-сессия: Смертные — строгая очерёдность', altOK(seq('m')) && tbOK('m') && seq('m').length === game.mortalGame.moveCount, seq('m').join(''));
    check('Бот-сессия: мир 1 Кармы — строгая очерёдность', altOK(seq('p0')) && tbOK('p0') && seq('p0').length === game.phantomGames[0].moveCount, seq('p0').join(''));
    check('Бот-сессия: Игра 1 Богов — каждый ход фигурой очереди', tbOK('g0') && seq('g0').length === game.godGames[0].moveCount, seq('g0').join(''));
  } catch (err) {
    fail++; out.push('  FAIL исключение: ' + err.message);
  }
  out.unshift('TURNS TEST: ' + pass + ' PASS, ' + fail + ' FAIL');
  const pre = document.createElement('pre');
  pre.id = 'test-result';
  pre.style.cssText = 'position:fixed;inset:0;z-index:99999;background:#111;color:#eee;padding:10px;font:13px monospace;white-space:pre-wrap;overflow:auto;';
  pre.textContent = out.join(String.fromCharCode(10));
  document.body.appendChild(pre);
  setTitle((fail === 0 ? 'OK ' : 'FAIL ') + pass + '/' + (pass + fail));
});
</script>'''

idx = io.open('index.html', encoding='utf-8').read()
assert idx.count('</body>') == 1
out = idx.replace('</body>', HARNESS + '\n</body>')
io.open('_test_turns_live.html', 'w', encoding='utf-8', newline='\n').write(out)
print('OK _test_turns_live.html:', len(out.encode('utf-8')), 'bytes')