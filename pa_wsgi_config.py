# -*- coding: utf-8 -*-
# ============================================================================
#  ЭТОТ ФАЙЛ — ЗАГОТОВКА ДЛЯ ВСТАВКИ, НА ХОСТИНГ ЕГРУЗИТЬ НЕ НУЖНО.
#
#  Куда вставить: PythonAnywhere → вкладка Web → «WSGI configuration file»
#  → Edit (на хостинге это /var/www/<username>_pythonanywhere_com_wsgi.py).
#
#  Что делает: находит папку с игрой в домашней директории, добавляет её
#  в sys.path и отдаёт WSGI-приложение из pa_wsgi.py.
#  Free-тариф: 1 web-worker, поэтому длинный опрос отключён (SHORT_POLL).
# ============================================================================
import os
import sys

HOME = os.path.expanduser('~')

# --- 1. Находим папку с игрой ------------------------------------------------
# Стандартное место — /home/<username>/cosmic-chess. Если файл лежит в другом
# каталоге, ищем его среди подпапок домашней директории.
APP_DIR = None
for cand in [os.path.join(HOME, 'cosmic-chess')] + [
        os.path.join(HOME, n) for n in sorted(os.listdir(HOME))]:
    if os.path.isfile(os.path.join(cand, 'pa_wsgi.py')):
        APP_DIR = cand
        break

if APP_DIR is None:
    raise RuntimeError(
        'Не найдена папка с игрой (файл pa_wsgi.py). Загрузите файлы игры '
        'в /home/<username>/cosmic-chess и нажмите Reload.')

if APP_DIR not in sys.path:
    sys.path.append(APP_DIR)

# --- 2. Отдаём приложение ---------------------------------------------------
from pa_wsgi import application  # noqa: E402