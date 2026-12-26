# Космические Шахматы (Cosmic Chess)

Онлайн-реалтайм стратегия: три уровня — **Уровень Богов** (6 партий 8x8,
по 4 фигуры с каждой стороны), **Уровень Фантомных Миров** (6 стандартных
шахматных партий, «Карма» Богов) и **Уровень Обычных Смертных** (доска
72x72, 48 королей-наместников). Сетевая игра: лобби, команды (24 слота —
Уровень Богов, 144 — Смертные, 96 — Фантомные Миров) и дуэли.

## Структура

| Файл | Назначение |
|---|---|
| `index.html`, `style.css` | Клиент (UI) |
| `engine.js` | Движки: ChessEngine/ChessAI, GodGame, MortalGame, PhantomGame |
| `game.js` | Сетевой клиент (NetClient) и игровая логика UI |
| `game_full.html` | Однофайловая сборка (CSS+JS инлайном) — запасной вариант |
| `net_server.py` | Сервер (чистая stdlib Python, ThreadingHTTPServer) |
| `pa_wsgi.py`, `pa_wsgi_config.py` | WSGI-адаптер для PythonAnywhere |
| `upload_pa.py` | Деплой на PythonAnywhere через REST API |
| `deploy_pa.py` | Подготовка архива `pa_upload.zip` для загрузки на PA вручную |
| `deploy.py` | Деплой на Hugging Face Spaces (Docker, через API) |
| `_build_single.py` | Сборка `game_full.html` из исходников |
| `Dockerfile` | Контейнер для Hugging Face Spaces (порт 7860) |
| `PA_SETUP.md` | Пошаговая настройка PythonAnywhere |
| `_test_phantom_net.py` | Регресс-тест сетевых эндпоинтов команды Фантомных Миров |

## Запуск локально

```bash
python net_server.py          # сервер на http://127.0.0.1:8765
```

Открыть `http://127.0.0.1:8765/` в браузере.

## Деплой

* **PythonAnywhere:** `python upload_pa.py` (нужен API-токен в `pa_token.txt`,
  файл в `.gitignore` — в репозиторий не попадает).
* **Hugging Face Spaces:** `python deploy.py` (Docker-контейнер; токен —
  в `hf_token.txt` или переменной `HF_TOKEN`).
* **Сборка однофайловой версии:** `python _build_single.py`.

## Замечание про GitHub

GitHub не умеет запускать Python-сервер: GitHub Pages отдаёт только
статические файлы, Actions — одноразовые CI-задачи. Для живого сервера
подходят PythonAnywhere или Hugging Face Spaces (скрипты выше).
Репозиторий на GitHub полезен как хранилище кода и истории версий.