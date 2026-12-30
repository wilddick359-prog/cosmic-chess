# -*- coding: utf-8 -*-
# Пересборка ВСЕХ DOM-тестов (_test_*_live.html, _test_karma_highlight.html)
# из текущего index.html: вырезает встроенный тест-скрипт из старой страницы
# и вставляет его в свежий index.html. Иначе game.js init падает на новых
# элементах (#bot-camp-step / #bot-level-step / bot-level-* кнопки).
import io, re, glob, os, time

INDEX = io.open('index.html', 'r', encoding='utf-8').read()

# Встроенный тест-скрипт = последний инлайновый <script>...</script> перед </body>
INLINE_RE = re.compile(r'<script>\s*\n(.*?)</script>\s*(?=</body>)', re.DOTALL)

# Уникальный cache-buster на каждую пересборку: при постоянном ?cb=rb1 браузер
# отдаёт СТАРЫЙ game.js/style.css из кэша и тесты падают на удалённых методах.
CB = 'rb' + time.strftime('%H%M%S')

targets = sorted(glob.glob('_test_*_live.html')) + ['_test_karma_highlight.html', '_test_karma_links.html']
targets = [t for t in targets if os.path.exists(t)]

for path in targets:
    old = io.open(path, 'r', encoding='utf-8').read()
    m = INLINE_RE.search(old)
    if not m:
        print('SKIP (no inline test script):', path)
        continue
    script = m.group(0)  # полный <script>...</script>
    html = INDEX
    marker = '</body>'
    assert html.count(marker) == 1, path
    # Тесты, пишущие в <pre id="out">, требуют этот элемент (в index.html его нет)
    extra = '<pre id="out"></pre>\n' if "getElementById('out')" in script else ''
    html = html.replace(marker, extra + script + '\n' + marker)
    # свежий cache-busting параметр (версионно-независимо)
    html = re.sub(r'\?v=\d+', '?cb=' + CB, html)
    html = re.sub(r'\?cb=rb\d+', '?cb=' + CB, html)
    io.open(path, 'w', encoding='utf-8').write(html)
    print('REBUILT', path, len(html.encode('utf-8')), 'bytes')

print('DONE')