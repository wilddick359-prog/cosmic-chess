# -*- coding: utf-8 -*-
"""
Подготовка «Космических Шахмат» к загрузке на PythonAnywhere.

PythonAnywhere не принимает загрузку по API без отдельной настройки, поэтому
скрипт делает всю рутину локально и кладёт готовый архив:

    python deploy_pa.py            — собрать game_full.html, проверить файлы
                                     и упаковать их в pa_upload.zip
    python deploy_pa.py check      — только проверить, без архива

Что попадает в архив (только нужное для игры — без .exe, логов и бэкапов):
    net_server.py    — серверная логика (используется как библиотека)
    pa_wsgi.py       — WSGI-адаптер
    index.html, style.css, engine.js, game.js
    game_full.html   — однофайловая версия (запасной вариант)

Дальше: Files → Upload pa_upload.zip → Unzip here, и вставить
содержимое pa_wsgi_config.py в WSGI configuration file. Подробности — в
PA_SETUP.md.
"""
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
ZIP_NAME = 'pa_upload.zip'
STAGE_DIR = os.path.join(ROOT, '_pa_stage')

# Файлы, которые уходят на хостинг
FILES = ['net_server.py', 'pa_wsgi.py',
         'index.html', 'style.css', 'engine.js', 'game.js',
         'game_full.html']

# Файлы, которые НЕ должны попасть на хостинг ни при каких условиях
FORBIDDEN = ('.exe', '.msi', '.zip', '.log', '.bak', '.tmp', '.pyc')


def build_single():
    """Пересобрать однофайловую версию (game_full.html) перед упаковкой."""
    script = os.path.join(ROOT, '_build_single.py')
    if not os.path.isfile(script):
        print('  (нет _build_single.py — беру game_full.html как есть)')
        return
    print('Сборка game_full.html...')
    r = subprocess.run([sys.executable, script], cwd=ROOT,
                       capture_output=True, text=True)
    out = (r.stdout or '').strip()
    if r.returncode != 0:
        print('  ВНИМАНИЕ: сборка не удалась, кладу game_full.html как есть')
        print('  ' + (r.stderr or '').strip()[:500])
    elif out:
        print('  ' + out)


def check_files():
    """Проверить, что все нужные файлы на месте и не пустые."""
    problems = []
    for name in FILES:
        path = os.path.join(ROOT, name)
        if not os.path.isfile(path):
            problems.append('нет файла: ' + name)
        elif os.path.getsize(path) == 0:
            problems.append('пустой файл: ' + name)
    # game_full.html должен быть однофайловым: без внешних <script src>
    full = os.path.join(ROOT, 'game_full.html')
    if os.path.isfile(full):
        with open(full, 'r', encoding='utf-8') as f:
            html = f.read()
        if 'src="engine.js' in html or 'src="game.js' in html:
            problems.append('game_full.html не собран (остались внешние <script src>)')
        if html.count('<script>') < 2:
            problems.append('game_full.html: JS не инлайнился')
    return problems


def syntax_check():
    """Убедиться, что серверные файлы компилируются (иначе сайт упадёт с 500)."""
    problems = []
    for name in ('net_server.py', 'pa_wsgi.py'):
        path = os.path.join(ROOT, name)
        if not os.path.isfile(path):
            continue
        r = subprocess.run([sys.executable, '-m', 'py_compile', path],
                           cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            problems.append('%s: ошибка компиляции — %s'
                            % (name, (r.stderr or '').strip()[:300]))
    return problems


def stage():
    """Собрать папку _pa_stage и упаковать её в pa_upload.zip."""
    if os.path.isdir(STAGE_DIR):
        shutil.rmtree(STAGE_DIR)
    os.makedirs(STAGE_DIR)
    for name in FILES:
        shutil.copy2(os.path.join(ROOT, name), os.path.join(STAGE_DIR, name))

    zip_path = os.path.join(ROOT, ZIP_NAME)
    if os.path.isfile(zip_path):
        os.remove(zip_path)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in FILES:
            z.write(os.path.join(STAGE_DIR, name), name)
    shutil.rmtree(STAGE_DIR, ignore_errors=True)
    return zip_path


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    mode = args[0].lower() if args else 'pack'

    build_single()

    problems = check_files() + syntax_check()
    if problems:
        print()
        print('НЕ ГОТОВО К ЗАГРУЗКЕ:')
        for p in problems:
            print('  - ' + p)
        return 1
    print('Проверка файлов: OK (%d шт.)' % len(FILES))

    if mode == 'check':
        return 0

    zip_path = stage()
    size = os.path.getsize(zip_path)
    print()
    print('ГОТОВО: %s (%.1f КБ)' % (ZIP_NAME, size / 1024.0))
    print()
    print('Дальше (подробности в PA_SETUP.md):')
    print('  1) PythonAnywhere → Files → Upload → выберите %s' % ZIP_NAME)
    print('  2) В файловом менеджере: правый клик по архиву → Unzip here')
    print('     (распаковывать в /home/<username>/cosmic-chess)')
    print('  3) Web → WSGI configuration file → Edit → вставить содержимое')
    print('     pa_wsgi_config.py → Save')
    print('  4) Web → зелёная кнопка Reload → открыть сайт')
    return 0


if __name__ == '__main__':
    sys.exit(main())