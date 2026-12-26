# Космические Шахматы на PythonAnywhere

**Сайт работает:** https://boris1985.pythonanywhere.com/ (аккаунт `Boris1985`, хост `www.pythonanywhere.com`, Python 3.13).
Файлы: `/home/Boris1985/cosmic-chess`, веб-приложение `Boris1985.pythonanywhere.com`,
WSGI-файл: `/var/www/boris1985_pythonanywhere_com_wsgi.py` (имя файла в **нижнем** регистре — так его называет PA).

PythonAnywhere запускает сайты не через `net_server.py`, а через **WSGI**
(mod_wsgi). Для этого в проекте есть адаптер `pa_wsgi.py`: он принимает запросы
от WSGI и передаёт их тому же `net_server.Handler`, что и обычный сервер, а
статику (`index.html`, `game.js`, …) отдаёт сам.

## Что уже готово в проекте

| Файл | Назначение |
|---|---|
| `pa_wsgi.py` | WSGI-адаптер (точка входа `application`) |
| `pa_wsgi_config.py` | **заготовка** — что вставить в WSGI-файл на хостинге |
| `deploy_pa.py` | собирает `game_full.html` и пакует `pa_upload.zip` |
| `upload_pa.py` | заливает всё на PythonAnywhere через REST API (см. ниже) |
| `_test_pa.py` | тесты адаптера (29 проверок, 1 поток) |
| `_test_pa_e2e.py` | сквозной тест архива в раскладке хостинга |
| `_test_upload_pa.py` | тест `upload_pa.py` на локальном моке API PA |
| `_run_pa_local.py` | локальный запуск WSGI-версии на порту 8800 |
| `_kill_pa_local.py` | остановить локальный WSGI-сервер |

## Ограничения бесплатного тарифа (что учтено)

- **1 web-worker, один запрос за раз.** Длинный опрос дуэли (10 с) заблокировал
  бы сайт, поэтому адаптер включает `SHORT_POLL = True`: сервер отвечает сразу,
  а клиент сам держит паузу 0.7 с между опросами (флаг `shortPoll` в ответе).
- **Состояние в памяти.** Лобби и дуэли живут в памяти процесса: при Reload
  сайта они сбрасываются. Это нормально — на 1 воркере все запросы попадают в
  один процесс, так что лобби видят друг друга.
- **Исходящие соединения не нужны** — сервер никуда не звонит сам.
- **Адрес** — `https://<username>.pythonanywhere.com` (свой домен только на
  платном тарифе).

## Установка (5 минут)

### Способ А — автоматически через API (одна команда)

Нужны два значения:
- **Имя пользователя** PythonAnywhere (видно в адресе `https://<username>.pythonanywhere.com`).
- **API-токен**: Account → **API Token** → *Create new API token*.

Положите их в файлы рядом со скриптом (по одной строке):
`pa_username.txt` и `pa_token.txt` — либо задайте переменные окружения
`PA_USERNAME` / `PA_TOKEN`.

```
python upload_pa.py
```

Скрипт сам: проверит токен и определит хост (www / eu) → зальёт 7 файлов в
`/home/<username>/cosmic-chess` → создаст веб-приложение
`<username>.pythonanywhere.com` (manual configuration, свежий Python 3) →
пропишет `source_directory` → запишет WSGI-файл → сделает Reload → проверит
`/api/ping` и главную страницу.

Полезные режимы:

```
python upload_pa.py check   # проверить токен и показать веб-приложения
python upload_pa.py files   # только залить файлы (без Web-настроек)
```

Если записать WSGI-файл в `/var/www/...` через API не разрешат (у бесплатных
аккаунтов доступ к `/var/www` может быть ограничен), скрипт скажет об этом и
остановится на шаге 3 ручной инструкции ниже — файлы и веб-приложение к этому
моменту уже будут готовы.

### Способ Б — вручную (архив)

### 1. Собрать архив

В папке разработки:

```
python deploy_pa.py
```

Появится `pa_upload.zip` (~80 КБ): `net_server.py`, `pa_wsgi.py`, `index.html`,
`style.css`, `engine.js`, `game.js`, `game_full.html`. В архив не попадают
`.exe`, логи, бэкапы и прочий мусор.

### 2. Загрузить файлы

1. PythonAnywhere → **Files**.
2. Откройте свою домашнюю папку (`/home/<username>`), создайте папку
   `cosmic-chess`.
3. Войдите в неё, нажмите **Upload** и выберите `pa_upload.zip`.
4. В файловом менеджере: правый клик по `pa_upload.zip` → **Unzip here**.
5. Убедитесь, что рядом лежат `pa_wsgi.py` и `net_server.py` (а не вложенная
   папка).

### 3. Создать веб-приложение

1. Вкладка **Web** → **Add a new web app**.
2. **Manual configuration** (не Flask/Django) → выберите Python 3.10+.
3. В поле **Source code** укажите `/home/<username>/cosmic-chess`.
4. Там же откройте **WSGI configuration file** (это
   `/var/www/<username>_pythonanywhere_com_wsgi.py`).
5. **Удалите всё его содержимое** и вставьте содержимое `pa_wsgi_config.py` из
   проекта. Оно само находит папку с игрой в домашнем каталоге.
6. **Save**, затем зелёная кнопка **Reload**.

### 4. Проверить

Откройте `https://<username>.pythonanywhere.com`. Должна открыться игра;
в «Сетевой игре» создаётся лобби, кнопка «НАЧАТЬ ИГРУ!!!» добивает его ботами.

Быстрая проверка из браузера: `https://<username>.pythonanywhere.com/api/ping`
должен вернуть `{"ok": true, ...}` с `"serverIp": null`.

## Как обновить игру

```
python upload_pa.py
```

Или вручную: `python deploy_pa.py`, затем в PythonAnywhere загрузите новый
`pa_upload.zip` в `/home/<username>/cosmic-chess`, распакуйте (Unzip here →
перезаписать) и нажмите **Reload** на вкладке Web.

## Если что-то не так

| Симптом | Причина и что делать |
|---|---|
| Страница 500 / «Internal Server Error» | Web → **Error log**. Чаще всего — неверный путь в WSGI-файле или файлы лежат не в `/home/<username>/cosmic-chess`. |
| `upload_pa.py`: «WSGI-файл через API -> HTTP 403/404» | Файлы и веб-приложение уже готовы; осталось вставить `pa_wsgi_config.py` в WSGI configuration file вручную и нажать Reload. |
| `upload_pa.py`: HTTP 401 | Токен неверный или удалён — создайте новый в Account → API Token. |
| В логе `Не найдена папка с игрой (файл pa_wsgi.py)` | Архив распаковался во вложенную папку — перенесите файлы в `/home/<username>/cosmic-chess`. |
| Игра открылась, но лобби не создаётся | Откройте `/api/ping` — если 404, WSGI-файл не вставлен или не нажат Reload. |
| После Reload пропали лобби | Так и должно быть: состояние в памяти процесса. |
| Долгая загрузка | Проверьте, что в ответе `/api/duel/poll` есть `"shortPoll": true` — иначе адаптер не подхватился (в WSGI-файле должен быть `from pa_wsgi import application`). |
| `upload_pa.py`: HTTP 400 `missing_domain_name_error` | API PA принимает `POST/PATCH /webapps/` только **form-encoded**, не JSON — уже учтено в скрипте. |
| `upload_pa.py`: HTTP 400 `"python313" is not a valid choice` | `PATCH /webapps/` не принимает версию в формате `python313` — скрипт её больше не передаёт (версия ставится при создании). |
| Сайт 404 «Page not found» после записи WSGI | Активный WSGI-файл называется в нижнем регистре: `/var/www/boris1985_pythonanywhere_com_wsgi.py`. Файл с заглавной буквы хостинг игнорирует. |

## Локальная проверка перед загрузкой

```
python _test_pa.py        # 29 проверок адаптера (порт 8800)
python _test_pa_e2e.py    # сквозной прогон pa_upload.zip как на хостинге (порт 8802)
```

Обе команды поднимают однопоточный WSGI-сервер (как 1 воркер на PA) и сами
его останавливают. Для ручной проверки в браузере:

```
python _run_pa_local.py   # http://127.0.0.1:8800/
python _kill_pa_local.py  # остановить
```