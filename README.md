# Game Stretch — визуальный растяг для всех игр (Android, без Root + Shizuku)

Универсальное приложение на Python (Kivy + Buildozer) для Android **без Root** и **без принудительной смены разрешения экрана**.

## Возможности

- **Работает со всеми играми** — автоматически сканирует установленные приложения через `PackageManager` (поиск и избранное `★`).
- **Запуск в Split-Screen (`FLAG_ACTIVITY_LAUNCH_ADJACENT`)** — открывает игру рядом без перезапуска/дублирования.
- **Интерактивный предпросмотр** коэффициента (`16:9`, `16:10`, `4:3`, `1:1` или ползунок) с подсказкой доли окна.
- **Интеграция с Shizuku (`rish`)** — проверяет наличие обоих файлов (`rish` и `rish_shizuku.dex`), передаёт `RISH_APPLICATION_ID` и запускает/копирует команду `settings put global force_resizable_activities 1`.

## Как использовать с Shizuku (`rish`)

1. Установите и запустите **Shizuku** (через «Отладку по Wi-Fi» на Android 11+).
2. В Shizuku нажмите **Use Shizuku in terminal apps → Export files** и сохраните **оба файла** (`rish` и `rish_shizuku.dex`) в одну папку `Download/`.
3. Дайте приложению **Game Stretch** доступ к памяти (если попросит Android) и нажмите **«Включить Split для всех»**.

## Как собрать `.apk` через GitHub Actions

1. Создайте репозиторий на [GitHub](https://github.com/new).
2. Распакуйте архив и загрузите **все файлы и папку `.github`** в корень репозитория.
3. Перейдите во вкладку **Actions** → дождитесь завершения **Build Game Stretch APK** (около 10–15 минут в первый раз).
4. Скачайте артефакт **Game-Stretch-Android-APK** и установите `.apk` на телефон (`arm64-v8a`).
