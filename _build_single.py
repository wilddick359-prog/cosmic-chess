# -*- coding: utf-8 -*-
# Сборка однофайловой версии игры: CSS + JS инлайнятся в HTML.
# Нужно для туннелей, где многозапросная загрузка ломается (обрезка/троттлинг).
import io
import re

def read(p):
    with io.open(p, 'r', encoding='utf-8') as f:
        return f.read()

html = read('index.html')
css = read('style.css')
engine = read('engine.js')
game = read('game.js')

# Защита: в JS не должно быть </script> — иначе инлайн сломается
for name, src in (('engine.js', engine), ('game.js', game)):
    assert '</script>' not in src, name + ' содержит </script>!'

# 1) CSS инлайн вместо <link> (версия ?v=NN не важна)
html, n_css = re.subn(r'<link rel="stylesheet" href="style\.css(?:\?v=\d+)?">',
                      lambda m: '<style>\n' + css + '\n</style>', html)
# 2) JS инлайн (порядок важен: engine antes game)
html, n_eng = re.subn(r'<script src="engine\.js(?:\?v=\d+)?"></script>',
                      lambda m: '<script>\n' + engine + '\n</script>', html)
html, n_game = re.subn(r'<script src="game\.js(?:\?v=\d+)?"></script>',
                       lambda m: '<script>\n' + game + '\n</script>', html)

# Контроль: все подстановки прошли
assert '<style>' in html and '</style>' in html, 'CSS не инлайнился'
assert html.count('<script>') == 2, 'JS инлайнился не полностью'
assert 'src="engine.js' not in html and 'src="game.js' not in html, 'старые теги остались'

with io.open('game_full.html', 'w', encoding='utf-8') as f:
    f.write(html)

print('OK game_full.html:', len(html.encode('utf-8')), 'bytes')