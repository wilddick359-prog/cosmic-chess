# -*- coding: utf-8 -*-
# Прогон ВСЕХ DOM-тестов через headless Chrome (быстрее, чем 11 вкладок браузера).
# Chrome рендерит страницу, даёт скрипту отработать (virtual time), и печатает
# DOM в stdout. Из <title> ("OK 62/62" / "FAIL 60/61") и первой строки <pre>
# снимаем итог. Запуск: python _run_all_tests.py
import io
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
if not os.path.exists(CHROME):
    CHROME = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'

PAGES = [
    '_test_botfocus_live.html',
    '_test_bots_live.html',
    '_test_chain36_live.html',
    '_test_chainorder_live.html',
    '_test_deadlock.html',
    '_test_karma_live.html',
    '_test_karma_highlight.html',
    '_test_karma_links.html',
    '_test_mortal_timer.html',
    '_test_netstart_live.html',
    '_test_nick_live.html',
    '_test_phase_barrier.html',
    '_test_solo_live.html',
    '_test_turns_live.html',
    '_test_viceroy_live.html',
]

# Уникальный cache-buster на весь прогон: ?v=62 в index.html постоянный, и
# Chrome отдаёт СТАРЫЙ game.js из кэша между запусками.
CB = 'run' + str(int(time.time()))

total_pass = total_fail = 0
rows = []

for page in PAGES:
    path = os.path.join(ROOT, page)
    if not os.path.exists(path):
        rows.append((page, 'MISSING', ''))
        continue
    url = 'http://127.0.0.1:8799/' + page + '?cb=' + CB
    try:
        proc = subprocess.run(
            [CHROME, '--headless=new', '--disable-gpu', '--no-sandbox',
             '--disable-extensions', '--virtual-time-budget=20000',
             '--dump-dom', url],
            capture_output=True, timeout=180)
        dom = proc.stdout.decode('utf-8', 'replace')
    except subprocess.TimeoutExpired:
        rows.append((page, 'TIMEOUT', ''))
        continue

    title = re.search(r'<title>(.*?)</title>', dom, re.DOTALL)
    title = (title.group(1).strip() if title else '')
    # Первая строка результата внутри <pre> (id=out или id=test-result)
    pre = re.search(r'<pre[^>]*>(.*?)</pre>', dom, re.DOTALL)
    first = ''
    if pre:
        txt = re.sub(r'<[^>]+>', '', pre.group(1))
        for line in txt.splitlines():
            if 'PASS' in line or 'FAIL' in line or 'TEST' in line:
                first = line.strip()
                break
    fails = re.findall(r'FAIL ([^\n<]+)', dom)
    if title.startswith('OK'):
        npass = int(re.search(r'OK\s+(\d+)', title).group(1)); nfail = 0
    elif title.startswith('FAIL'):
        mm = re.search(r'FAIL\s+(\d+)/(\d+)', title)
        npass, nfail = int(mm.group(1)), int(mm.group(2)) - int(mm.group(1))
    else:
        # Страницы, которые не трогают document.title (karma_links): итог живёт
        # только в первой строке <pre> — «... OK 60/60, 0 FAIL».
        mm = re.search(r'OK\s+(\d+)/(\d+),\s*(\d+)\s*FAIL', first)
        if mm:
            npass, nfail = int(mm.group(1)), int(mm.group(3))
        else:
            mm = re.search(r'(\d+)\s*PASS,\s*(\d+)\s*FAIL', first)
            npass, nfail = (int(mm.group(1)), int(mm.group(2))) if mm else (-1, -1)
        title = ('OK %d/%d' % (npass, npass + nfail)) if npass >= 0 else (title or 'NO TITLE')
    if npass >= 0:
        total_pass += npass
        total_fail += nfail
    rows.append((page, title or 'NO TITLE', first or ('; '.join(fails[:3]) if fails else '')))

w = max(len(r[0]) for r in rows)
for page, title, first in rows:
    print('%-*s  %-14s  %s' % (w, page, title, first[:150]))
print('-' * (w + 20))
print('REGRESSION: %d PASS, %d FAIL across %d pages' % (total_pass, total_fail, len(rows)))
sys.exit(1 if total_fail else 0)