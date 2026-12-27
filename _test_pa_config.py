# -*- coding: utf-8 -*-
"""Проверка авто-поиска папки с игрой из pa_wsgi_config.py.

Создаём «домашнюю директорию» с папкой cosmic-chess (как на PythonAnywhere),
подменяем HOME/USERPROFILE и выполняем содержимое pa_wsgi_config.py.
"""
import io
import os
import runpy
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(HERE, '_sim_home')
FAKE_HOME = os.path.join(SIM, 'home')
APP = os.path.join(FAKE_HOME, 'cosmic-chess')

shutil.rmtree(SIM, ignore_errors=True)
os.makedirs(APP)
with zipfile.ZipFile(os.path.join(HERE, 'pa_upload.zip')) as z:
    z.extractall(APP)

os.environ['HOME'] = FAKE_HOME
os.environ['USERPROFILE'] = FAKE_HOME

# Как на PA: каталога разработки в sys.path нет (там только WSGI-файл),
# модули игры должны подтягиваться из папки cosmic-chess.
sys.path = [p for p in sys.path
            if os.path.normcase(os.path.abspath(p or '.')) != os.path.normcase(HERE)]
g = runpy.run_path(os.path.join(HERE, 'pa_wsgi_config.py'))

app = g.get('application')
print('application found:', app is not None)
print('APP_DIR:', g.get('APP_DIR'))
print('APP_DIR == fake cosmic-chess:', os.path.normcase(os.path.abspath(g['APP_DIR'])) ==
      os.path.normcase(os.path.abspath(APP)))
import pa_wsgi
print('ns.ROOT == fake cosmic-chess:', os.path.normcase(os.path.abspath(pa_wsgi.ns.ROOT)) ==
      os.path.normcase(os.path.abspath(APP)))
print('SHORT_POLL:', pa_wsgi.ns.SHORT_POLL, '| LAN_IP:', pa_wsgi.ns.LAN_IP)