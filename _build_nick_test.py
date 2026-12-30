# -*- coding: utf-8 -*-
# Сборка тест-страницы подсветки никнеймов лобби Богов из текущего index.html.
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
  try {
    var slots = [
      { name: 'Борис',  kind: 'human', online: true  },
      { name: 'Гость',  kind: 'human', online: false },
      { name: 'Робо',   kind: 'bot',   online: true  },
      { name: '',       kind: 'empty', online: false }
    ];
    var nc = Object.create(NetClient.prototype);
    nc.lobbySlot = 0;
    nc.renderRoom({ code: 'TST1', ready: false, slots: slots });

    var rows = document.querySelectorAll('#net-slots .net-slot');
    check('4 строки слотов', rows.length === 4, String(rows.length));

    // Никнейм вынесен в отдельный span — по нему бьёт CSS-подсветка
    var nicks = document.querySelectorAll('#net-slots .slot-nick');
    check('есть span.slot-nick у занятых слотов', nicks.length === 3, String(nicks.length));
    check('пустой слот без span.slot-nick',
          rows[3].querySelector('.slot-nick') === null);

    // Текст никнейма попал именно в него, а не в label
    check('никнейм в span.slot-nick', nicks[0].textContent === 'Борис', nicks[0].textContent);
    // Ник жив ТОЛЬКО внутри span.slot-nick: текстовые узлы label его не содержат
    var nameEl = rows[0].querySelector('.slot-name');
    var direct = '';
    for (var ci = 0; ci < nameEl.childNodes.length; ci++) {
      if (nameEl.childNodes[ci].nodeType === 3) direct += nameEl.childNodes[ci].nodeValue;
    }
    check('текст label (без span ника) не содержит никнейм', direct.indexOf('Борис') === -1, direct);

    // Пульсация золотым — только у онлайн-игрока
    var anim = getComputedStyle(nicks[0]).animationName;
    check('онлайн: никнейм пульсирует (pulse-yellow)', anim === 'pulse-yellow', anim);
    var weight = getComputedStyle(nicks[0]).fontWeight;
    check('онлайн: никнейм жирный', weight === '700' || weight === 'bold', weight);

    var animOff = getComputedStyle(rows[1].querySelector('.slot-nick')).animationName;
    check('офлайн: никнейм НЕ пульсирует', animOff === 'none', animOff);

    var animBot = getComputedStyle(rows[2].querySelector('.slot-nick')).animationName;
    check('бот: никнейм НЕ пульсирует', animBot === 'none', animBot);

    // Свой слот подсвечен золотой рамкой
    check('свой слот имеет класс me', rows[0].className.indexOf('me') !== -1, rows[0].className);
    check('онлайн-слот имеет класс online', rows[0].className.indexOf('online') !== -1, rows[0].className);

    // Никнейм с HTML-символами не ломает разметку (textContent, не innerHTML)
    var slots2 = [{ name: '<b>x</b>', kind: 'human', online: true },
                  { name: '', kind: 'empty', online: false }];
    nc.renderRoom({ code: 'TST2', ready: false, slots: slots2 });
    var n2 = document.querySelectorAll('#net-slots .slot-nick');
    check('спецсимволы в нике экранированы', n2.length === 1 && n2[0].textContent === '<b>x</b>',
          n2.length ? n2[0].textContent : 'нет span');

    // Привязанная команда Смертных: подпись наместника остаётся в label
    var slots3 = [{ name: 'Капитан', kind: 'human', online: true },
                  { name: '', kind: 'empty', online: false }];
    nc.renderRoom({ code: 'TST3', ready: false, mortalLink: { camp: 'w' }, slots: slots3 });
    var label3 = document.querySelector('#net-slots .slot-name').textContent;
    check('подпись наместника V1 в label', label3.indexOf('V1') !== -1, label3);
  } catch (e) {
    fail++; out.push('  FAIL исключение: ' + e.message);
  }
  out.unshift('NICK HIGHLIGHT TEST: ' + pass + ' PASS, ' + fail + ' FAIL');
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
# сбрасываем кэш стилей/скриптов
html = html.replace('style.css?v=59', 'style.css?cb=nick1')
html = html.replace('game.js?v=59', 'game.js?cb=nick1')
html = html.replace('engine.js?v=59', 'engine.js?cb=nick1')

io.open('_test_nick_live.html', 'w', encoding='utf-8').write(html)
print('OK _test_nick_live.html', len(html.encode('utf-8')), 'bytes')