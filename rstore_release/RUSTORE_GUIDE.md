# Космические Шахматы — загрузка на RuStore

## Файл для загрузки

`cosmic-chess-rustore-v2.apk` — подписанный release-APK (versionCode 2).

- Package ID: `com.boris1985.cosmicchess`
- Имя: Космические Шахматы (на лаунчере: КосмоШахматы)
- Подпись: тот же ключ, что и для Google Play
  (SHA-256: `D3:D2:0C:5B:3B:8D:3E:99:07:F8:C6:64:78:CB:5A:30:38:8E:DA:5D:1F:AE:18:EA:21:6A:BE:A7:9F:6A:66:4D`)
  — он уже прописан в `https://boris1985.pythonanywhere.com/.well-known/assetlinks.json`,
  поэтому Trusted Web Activity открывается без браузера-заглушки.
- Мин. Android: 7.0 (API 24), таргет: 36.

## Что исправлено в v2 (по сравнению с первым APK)

1. **Сайт не открывался** — в первом APK launchUrl склеивался дважды
   (`https://host` + `https://host/`). Теперь launchUrl = `https://boris1985.pythonanywhere.com/`.
2. **Экран загрузки висел на иконке** — splash был квадратной копией иконки и рисовался
   без масштабирования. Теперь splash — портретный арт (1080×1890) и масштабируется
   целиком (FIT_CENTER) на тёмном фоне #05051A; иконка лаунчера/магазина осталась старой.

## Иконка для карточки в RuStore

Старая иконка «Space Chess» (та же, что загружалась раньше): `twa/icons/icon-512.png` (512×512)
или `icon-1024.png` (1024×1024) в корне проекта. Она НЕ менялась.

## Тексты для карточки

Берите из `play_release/PLAY_CONSOLE_GUIDE.md` (название, описания, политика
конфиденциальности `https://boris1985.pythonanywhere.com/privacy.html`).

## Обновления в будущем

1. `twa/twa-manifest.json`: appVersionCode 3, 4, ... и `twa/app/build.gradle`: versionCode 3, 4...
2. Пересобрать: `gradlew.bat --offline assembleRelease` в папке `twa`, затем zipalign + apksigner
   (команды в README сборки / истории чата). Тот же keystore — подписи совпадут.
3. ВАЖНО: в `twa/twa-manifest.json` поле `startUrl` должно быть путём (`/`), а не полным URL —
   иначе gradle снова склеит адрес дважды.