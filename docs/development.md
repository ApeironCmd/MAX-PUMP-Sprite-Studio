# Разработка

Работайте из корня проекта. Требуются Python 3.12 и uv. Установку через pip и сборку Windows описывает [отдельное руководство](installation.md).

## Обычный цикл

```powershell
uv sync --locked
uv run --locked python -m max_pump_sprite_studio
uv run --locked ruff check src tests scripts examples main.py
uv run --locked ruff format --check src tests scripts examples main.py
uv run --locked pytest -q
```

Эти операции также доступны через цели Makefile install, run, check и test. Для локальных хуков можно выполнить `uvx pre-commit install` и `uvx pre-commit run --all-files`. Хуки используют uv из PATH.

## Наборы проверок

| Каталог | Что проверяет |
|---|---|
| tests/unit | Преобразования, валидация, версия JSON, ресурсы пакета |
| tests/integration | Импорт, архивы, хранение и безопасная замена файлов |
| tests/e2e | Окна Qt, большой пак и полный цикл для трёх закрытых референсов |

Для одного раздела добавьте его путь к команде pytest. Qt в тестах использует платформу offscreen. Три проверки референсов ищут `pRoJJect.rar` в родительской папке репозитория. Чтобы задать собственный путь в PowerShell, используйте `$env:MPS_REFERENCE = 'D:\fixtures\pRoJJect.rar'`. Нужен UnRAR или 7-Zip. При отсутствии архива три проверки пропускаются. Приложение не читает .env автоматически.

Для локальной визуальной проверки распакуйте архив с верхним каталогом pRoJJect в references. Выполните `uv run --locked python scripts/smoke.py`. Файлы появятся в qa. Скрипты analyze.py и example.py в том же каталоге scripts создают таблицу замеров и локальный переносимый пример соответственно.

## Контейнер

Команда `docker compose run --build --rm tests` собирает образ для pytest на Linux и выполняет проверки Qt без дисплея. При сборке нужен доступ к репозиториям пакетов. Тестовый сервис стартует без сети, без доступа к рабочему каталогу хоста и без реальных паков персонажей. Сборка EXE выполняется в Windows.

## Сборка и выпуск

```powershell
uv lock --check
uv build
uv run --locked python scripts/check_wheel.py
.\build.ps1
```

После изменения `src/max_pump_sprite_studio/assets/studio.svg` выполните `uv run --locked python scripts/build_icon.py`. Сценарий собирает значок Windows в девяти размерах. Баннер в `assets/skeletea.png` совпадает с публичным баннером в `docs/media`.

Команда uv build создаёт sdist и wheel в dist. Проверка wheel запускает Qt из распакованного пакета в изолированном процессе и проверяет лицензию, точку входа, значок и профили.

CI запускается при запросе на слияние, отправке в main или вручную. Задача release запускается вручную или при создании тега вида v1.1.0. Версия тега должна совпадать с project.version. [Матрица GitHub Actions](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) охватывает Windows, macOS и Linux на x64 и ARM64. Каждая задача тестирует свою платформу и формирует отдельный артефакт. При отправке тега после успешной сборки всех шести вариантов задача draft проверяет тип процессора в заголовках программ, сверяет файлы с манифестами обновления и содержимым архивов. Затем она готовит черновик GitHub Release с общим списком SHA256SUMS.txt, файлами для пользователей, JSON для обновления и одной парой пакетов Python. Публикация выполняется вручную после проверки. Ручной запуск сборок через workflow_dispatch оставляет результаты в Actions.

Для локальной сборки на целевой платформе выполните следующие команды после `uv sync --locked`.

```sh
uv run --locked python -m PyInstaller --noconfirm --clean studio.spec
uv run --locked python scripts/package_release.py
```

Сценарий запускает готовый бинарный файл с `--self-test` в режиме Qt offscreen. Он проверяет демо, добавление слоя, сохранение, чтение и совпадение итоговых пикселей. Результат находится в `dist/release-<версия>/`. Версии в pyproject.toml и __init__.py должны совпадать.

При изменении зависимостей обновите pyproject.toml, выполните `uv lock` и синхронизируйте requirements*.txt. Сведения о формате сохранений находятся в [migrations](../migrations/README.md).
