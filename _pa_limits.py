# -*- coding: utf-8 -*-
"""Пробуем разные эндпоинты API PA: лимиты диска/трафика/баз данных."""
import io
import json
import os
import sys
import urllib.error
import urllib.request

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

ROOT = os.path.dirname(os.path.abspath(__file__))
TOKEN = io.open(os.path.join(ROOT, 'pa_token.txt'), encoding='utf-8').read().strip()
USER = io.open(os.path.join(ROOT, 'pa_username.txt'), encoding='utf-8').read().strip()
HOST = 'www.pythonanywhere.com'


def get(path):
    req = urllib.request.Request('https://%s/api/v0/user/%s%s' % (HOST, USER, path),
                                 headers={'Authorization': 'Token ' + TOKEN})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception as e:
        return 0, str(e)


for path in ('/cpu/', '/space_used/', '/disk_usage/', '/usage/', '/quota/',
             '/bandwidth/', '/traffic/', '/databases/', '/webapps/', '/consoles/'):
    st, data = get(path)
    print(path, '->', st, (json.dumps(data, ensure_ascii=False)[:200] if data else ''))