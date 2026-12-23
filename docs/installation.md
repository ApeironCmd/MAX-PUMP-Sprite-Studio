# Установка и запуск

## Готовое приложение

Для Windows x64 скачайте [готовый EXE](https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/releases/latest/download/MAX-PUMP-Sprite-Studio-Windows-x64.exe) и запустите его. Путь при локальной сборке — `dist/MAX-PUMP Sprite Studio.exe`. Программа не требует системного Python. Для RAR установите WinRAR с UnRAR.exe или полный 7-Zip. Для экспорта GMA укажите путь к установленному `gmad.exe`.

[Основные операции](usage.md) и [учебный пример](../examples/README.md).

## Запуск с uv

В PowerShell из корня проекта выполните команды ниже. Для первой установки нужны доступ к пакетам и [uv](https://docs.astral.sh/uv/getting-started/installation/). В CI закреплена версия uv 0.14.0. Файл .python-version указывает Python 3.12.

```powershell
uv sync --locked
uv run --locked python -m max_pump_sprite_studio
```

В уже настроенном локальном окружении работают `.\.venv\Scripts\python.exe main.py` и `.\.venv\Scripts\max-pump-sprite-studio.exe`. Если uv установлен только в папке проекта, вместо `uv` используйте `.\.tools\bin\uv.exe`.

## Запуск с pip

Для чистого каталога с установленным Python 3.12 x64:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e . -r requirements-dev.txt
.\.venv\Scripts\python.exe -m max_pump_sprite_studio
```

## Сборка для Windows

```powershell
.\build.ps1
.\build.ps1 -Reference '..\pRoJJect.rar'
```

Выберите первую команду для обычной сборки либо вторую для дополнительной проверки EXE на полном локальном архиве из трёх персонажей. Скрипт проверяет версию Python, устанавливает зависимости, выполняет pytest, запускает PyInstaller и печатает SHA-256. Ключ `-SkipTests` пропускает pytest и проверку собранного приложения. Выходной файл — `dist/MAX-PUMP Sprite Studio.exe`.
