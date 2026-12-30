# -*- coding: utf-8 -*-
# Сборка _test_perf_live.html из текущего index.html: замер стоимости
# выбора хода бота и отрисовки доски Смертных (старый путь ChessAI vs новый
# botMortalPick; первый проход renderMortal vs повторный с дифференциацией).
import io, re

INDEX = io.open('index.html', 'r', encoding='utf-8').read()

SCRIPT = r'''<script>
// Замер производительности на полной доске 72x72 (288 фигур).
window.addEventListener('DOMContentLoaded', () => {
  const out = [];
  const pre = document.getElementById('out');
  function log(s) { out.push(s); pre.textContent = out.join(String.fromCharCode(10)); }
  try {
    const mg = game.mortalGame;
    const e = mg.engine;
    let count = 0;
    for (let r = 0; r < e.size; r++) for (let c = 0; c < e.size; c++) if (e.getPiece(r, c)) count++;
    log('Фигур на доске: ' + count);

    // 1) СТАРЫЙ путь: ChessAI.getBestMove — фильтрация шаха (isKingInCheck —
    //    полный обход доски на каждый кандидат) + material() на каждый ход.
    let t0 = performance.now();
    const mvOld = new ChessAI(e).getBestMove('b');
    const tOld = performance.now() - t0;
    log('ChessAI.getBestMove (старый путь): ' + tOld.toFixed(0) + ' мс' + (mvOld ? '' : ' (нет ходов!)'));

    // 2) НОВЫЙ путь: botMortalPick — raw-ходы, оценка O(1).
    t0 = performance.now();
    const mvNew = game.botMortalPick(e, 'b');
    const tNew = performance.now() - t0;
    log('botMortalPick (новый путь): ' + tNew.toFixed(1) + ' мс');
    log('Ускорение выбора хода: x' + (tNew > 0 ? (tOld / tNew).toFixed(0) : '—'));
    log('Ход найден: ' + (mvNew ? 'да' : 'НЕТ'));

    // 3) renderMortal: первый проход (построение 5184 клеток + запись DOM)
    //    vs повторный (дифференциация — DOM не трогается).
    t0 = performance.now();
    game.renderMortal();
    const r1 = performance.now() - t0;
    t0 = performance.now();
    game.renderMortal();
    const r2 = performance.now() - t0;
    log('renderMortal: первый проход ' + r1.toFixed(1) + ' мс; повторный (дифф) ' + r2.toFixed(1) + ' мс');

    // 4) Сигнатура ростеров гостя (полная сетка: 24+24+24+24+96+96 слотов).
    const fake = { host: [], guest: [], hostMortal: [], guestMortal: [], hostPhantom: [], guestPhantom: [], links: { hostMortal: 'ABCD', hostPhantom: 'EFGH' } };
    for (let i = 0; i < 24; i++) {
      fake.host.push({ name: 'P' + i, kind: 'human', online: true });
      fake.guest.push({ name: 'B' + i, kind: 'bot', online: true });
      fake.hostMortal.push({ name: 'V' + i, kind: 'human', online: i % 2 === 0 });
    }
    for (let i = 0; i < 96; i++) {
      fake.hostPhantom.push({ name: 'H' + i, kind: 'human', online: true });
      fake.guestPhantom.push({ name: 'G' + i, kind: 'bot', online: false });
    }
    t0 = performance.now();
    for (let i = 0; i < 100; i++) game.net._slotsSig(fake);
    log('_slotsSig (полная сетка) x100: ' + (performance.now() - t0).toFixed(1) + ' мс');

    // 5) passMovers по доске Смертных (полный обход + генерация ходов).
    t0 = performance.now();
    const movers = game.passMovers('mortal', 0);
    log('passMovers (mortal): ' + (performance.now() - t0).toFixed(1) + ' мс; движков: ' + movers.length);

    log('PERF DONE');
    document.title = 'PERF DONE';
  } catch (err) {
    log('EXCEPTION: ' + err.message);
    document.title = 'PERF FAIL';
  }
});
</script>'''

html = INDEX
assert html.count('</body>') == 1
html = html.replace('</body>', '<pre id="out" style="position:fixed;inset:0;z-index:99999;background:#111;color:#eee;padding:10px;font:13px monospace;white-space:pre-wrap;overflow:auto;"></pre>\n' + SCRIPT + '\n</body>')
html = re.sub(r'\?v=\d+', '?cb=perf1', html)
io.open('_test_perf_live.html', 'w', encoding='utf-8').write(html)
print('OK _test_perf_live.html', len(html.encode('utf-8')), 'bytes')