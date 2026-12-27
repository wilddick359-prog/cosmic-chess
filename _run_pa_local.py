# -*- coding: utf-8 -*-
# Локальный запуск WSGI-версии (как на PythonAnywhere, 1 поток) для проверки в браузере
from wsgiref.simple_server import make_server
import pa_wsgi

if __name__ == '__main__':
    make_server('127.0.0.1', 8800, pa_wsgi.application).serve_forever()
