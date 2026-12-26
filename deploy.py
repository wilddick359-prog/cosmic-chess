# -*- coding: utf-8 -*-
"""
Деплой «Космических Шахмат» на бесплатный хостинг Hugging Face Spaces.
Никакого GitHub не нужно: файлы загружаются напрямую через API.

Запуск (из папки разработки):
    python deploy.py            — собрать game_full.html, залить текущую версию
                                  и дождаться, пока сервер поднимется
    python deploy.py status     — показать состояние Space и адрес
    python deploy.py restart    — перезапустить Space

Токен: huggingface.co/settings/tokens → Create new token → тип Write.
Токен читается из переменной окружения HF_TOKEN или из файла hf_token.txt
рядом с этим скриптом (одна строка — сам токен).
"""
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
SPACE_NAME = 'cosmic-chess'
TOKEN_FILE = os.path.join(ROOT, 'hf_token.txt')
STAGE_DIR = os.path.join(ROOT, '_deploy_stage')

# Что уходит на сервер. Только нужное для игры — никаких .exe/.msi, логов,
# бэкапов и временных файлов.
FILES = ['net_server.py', 'index.html', 'style.css', 'engine.js', 'game.js',
         'game_full.html', 'Dockerfile']

SPACE_README = """---
title: Cosmic Chess
emoji: ♟️
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

# Космические Шахматы — сетевой сервер

Игра доступна по адресу: https://{host}/

Сервер: `net_server.py` (только стандартная библиотека Python, ничего ставить не нужно).
Обновление: `python deploy.py` из папки разработки.
"""


def load_token():
    tok = (os.environ.get('HF_TOKEN') or '').strip()
    if tok:
        return tok
    if os.path.isfile(TOKEN_FILE):
        with open(TOKEN_FILE, 'r', encoding='utf-8') as f:
            tok = f.read().strip()
        if tok:
            return tok
    # Интерактивный режим (двойной клик по deploy.bat): спросить токен и запомнить
    if sys.stdin is not None and sys.stdin.isatty():
        print()
        try:
            tok = input('Вставьте токен hf_... и нажмите Enter: ').strip()
        except (EOFError, KeyboardInterrupt):
            return None
        if tok:
            with open(TOKEN_FILE, 'w', encoding='utf-8') as f:
                f.write(tok + '\n')
            print('Токен сохранён в ' + TOKEN_FILE + ' (в следующий раз спрашивать не буду)')
            return tok
    return None


def print_token_help():
    print()
    print('Нужен токен Hugging Face (бесплатно, без карты):')
    print('  1) Зарегистрируйтесь: https://huggingface.co/join')
    print('  2) Создайте токен:    https://huggingface.co/settings/tokens')
    print('     → Create new token → тип Write → скопируйте hf_...')
    print('  3) Запустите deploy.bat и вставьте токен — он запомнится')
    print('     (или положите токен в файл ' + TOKEN_FILE + ',')
    print('      или задайте переменную окружения HF_TOKEN)')
    print()


def ensure_hf():
    try:
        import huggingface_hub  # noqa: F401
    except ImportError:
        print('Устанавливаю huggingface_hub (один раз)...')
        subprocess.check_call([sys.executable, '-m', 'pip', 'install',
                               '--quiet', 'huggingface_hub'])
    from huggingface_hub import HfApi
    return HfApi


def build_single():
    """Пересобрать однофайловую версию (game_full.html) перед деплоем."""
    script = os.path.join(ROOT, '_build_single.py')
    if not os.path.isfile(script):
        return
    print('Сборка game_full.html...')
    r = subprocess.run([sys.executable, script], cwd=ROOT,
                       capture_output=True, text=True)
    out = (r.stdout or '').strip()
    if r.returncode != 0:
        print('  ВНИМАНИЕ: сборка не удалась, заливаю game_full.html как есть')
        print((r.stderr or '').strip()[:500])
    elif out:
        print('  ' + out)


def space_host(username):
    # Адрес Space: <username>-<space>.hf.space (нижний регистр, '_' → '-')
    return (username + '-' + SPACE_NAME).lower().replace('_', '-') + '.hf.space'


def stage_files(host):
    """Собрать папку _deploy_stage с точным набором файлов + README.md Space."""
    if os.path.isdir(STAGE_DIR):
        shutil.rmtree(STAGE_DIR)
    os.makedirs(STAGE_DIR)
    for name in FILES:
        src = os.path.join(ROOT, name)
        if not os.path.isfile(src):
            raise SystemExit('Не найден файл: ' + name)
        shutil.copy2(src, os.path.join(STAGE_DIR, name))
    with open(os.path.join(STAGE_DIR, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(SPACE_README.format(host=host))


def show_runtime(api, repo_id, host):
    try:
        rt = api.get_space_runtime(repo_id)
        stage = getattr(rt, 'stage', '?')
        print('Состояние Space: %s' % stage)
    except Exception as e:
        print('Не удалось получить состояние: %s' % e)
    print('Страница Space:  https://huggingface.co/spaces/' + repo_id)
    print('Адрес игры:      https://' + host + '/')


def wait_running(api, repo_id, host, timeout=480):
    """Ждать, пока Space соберётся и запустится. Возвращает True при RUNNING."""
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        try:
            rt = api.get_space_runtime(repo_id)
            stage = getattr(rt, 'stage', '?')
        except Exception as e:
            stage = 'ошибка запроса: %s' % e
        if stage != last:
            print('  [%3d сек] %s' % (int(time.time() - t0), stage))
            last = stage
        if stage == 'RUNNING':
            print()
            print('ГОТОВО! Игра доступна: https://%s/' % host)
            print('(Страница Space: https://huggingface.co/spaces/%s)' % repo_id)
            return True
        if stage in ('BUILD_ERROR', 'RUNTIME_ERROR', 'PAUSED'):
            print()
            print('ОШИБКА: Space в состоянии %s. Логи: https://huggingface.co/spaces/%s' % (stage, repo_id))
            return False
        time.sleep(5)
    print()
    print('Время ожидания вышло (Space всё ещё собирается). Проверьте позже:')
    print('  python deploy.py status')
    return False


def cmd_deploy(api, username):
    repo_id = '%s/%s' % (username, SPACE_NAME)
    host = space_host(username)
    print('Пользователь: %s' % username)
    print('Space:        %s' % repo_id)
    print('Адрес:        https://%s/' % host)

    build_single()
    stage_files(host)

    print('Создаю Space (если его ещё нет)...')
    api.create_repo(repo_id=repo_id, repo_type='space', space_sdk='docker',
                    private=False, exist_ok=True)

    print('Загружаю файлы (%d шт.)...' % (len(FILES) + 1))
    commit = api.upload_folder(
        folder_path=STAGE_DIR,
        repo_id=repo_id,
        repo_type='space',
        commit_message='deploy: update from dev folder',
    )
    if commit is None or getattr(commit, 'oid', None) is None:
        print('Файлы не изменились с прошлого деплоя — перезапускаю Space,')
        print('чтобы применились изменения окружения (если они были).')
        try:
            api.restart_space(repo_id)
        except Exception as e:
            print('  (перезапуск не понадобился: %s)' % e)
    else:
        print('  загружено, коммит: %s' % str(commit.oid)[:10])

    # Уточняем адрес у самого HF (на случай нестандартного имени)
    try:
        info = api.space_info(repo_id)
        host = getattr(info, 'host', None) or host
    except Exception:
        pass

    print('Жду сборку и запуск (первый раз ~2-4 минуты)...')
    ok = wait_running(api, repo_id, host)
    shutil.rmtree(STAGE_DIR, ignore_errors=True)
    return 0 if ok else 2


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    mode = args[0].lower() if args else 'deploy'

    token = load_token()
    if not token:
        print_token_help()
        return 1

    HfApi = ensure_hf()
    api = HfApi(token=token)
    try:
        who = api.whoami()
    except Exception as e:
        print('Токен не подошёл: %s' % e)
        print('Проверьте токен (тип Write) в файле %s' % TOKEN_FILE)
        return 1
    username = who.get('name')
    if not username:
        print('Не удалось определить имя пользователя по токену.')
        return 1

    if mode == 'status':
        show_runtime(api, '%s/%s' % (username, SPACE_NAME), space_host(username))
        return 0
    if mode == 'restart':
        repo_id = '%s/%s' % (username, SPACE_NAME)
        api.restart_space(repo_id)
        print('Перезапускаю Space...')
        return 0 if wait_running(api, repo_id, space_host(username)) else 2
    return cmd_deploy(api, username)


if __name__ == '__main__':
    sys.exit(main())
