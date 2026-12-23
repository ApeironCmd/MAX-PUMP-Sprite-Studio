# MAX-PUMP Sprite Studio

**Windows x64 · Python 3.12 · PySide6 · Apache-2.0**

Локальный редактор персонажей для MAX-PUMP в Garry’s Mod. Преобразует Shinri Trial в структуру MAX-PUMP, открывает готовые паки и сохраняет изменения в переносимом проекте. Интерфейс на русском и английском языках. Во время работы редактора интернет не нужен.

## Быстрый старт

**[Скачать для Windows x64](https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/releases/latest/download/MAX-PUMP-Sprite-Studio-Windows-x64.exe)** · [Все релизы и контрольные суммы](https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/releases)

Запустите скачанный EXE и перетащите папку, ZIP или RAR в окно. Для RAR понадобится WinRAR или 7-Zip. Откройте настройки персонажа, проверьте токен и композицию, затем нажмите **Проверить → Экспорт**.

**Из исходников.** В корне проекта выполните команды с [uv](https://docs.astral.sh/uv/).

```powershell
uv sync --locked
uv run --locked python -m max_pump_sprite_studio
```

[Установка и сборка EXE](docs/installation.md) · [Руководство редактора](docs/usage.md) · [Учебный пак Orbit](examples/README.md)

## Возможности

- Импорт нескольких персонажей, естественная сортировка и автоматическое создание пар `N.png` и `N_m.png`.
- Независимая правка роста и портрета, общая рамка группы, калька и массовые преобразования.
- Настраиваемый крест для голосования, белый силуэт HUD и отдельный пиксельный редактор для кадров бега.
- Автосохранение, восстановление и переносимый формат `.mpsproject` с оригиналами изображений.
- Проверка PNG, путей и нумерации. Экспорт папкой, ZIP, в addons или через локальный `gmad.exe`.

Предпросмотры приблизительные. Кадры бега нужно назначить или нарисовать вручную. Статические копии создаются только по выбору пользователя.

## Структура репозитория

```text
.github/                     Проверки, сборка, шаблоны и Dependabot
src/max_pump_sprite_studio/
  core/                      Модель, ошибки и журнал
  features/                  Портирование, рендеринг, проверка и экспорт
  infrastructure/storage/    Архивы и переносимые проекты
  interfaces/                GUI на Qt и диагностика через CLI
  assets/ и profiles/        Тема, значки и правила форматов
tests/                       unit, integration и e2e
scripts/                     Проверка пакета и локальные инструменты
examples/                    Воспроизводимый пример без игровых ресурсов
migrations/                  Совместимость версий проектов
docs/                        Руководства, архитектура и проверка
```

## Разработка

```powershell
uv run --locked pytest -q
uv run --locked ruff check src tests scripts examples main.py
.\build.ps1
```

Сценарии с закрытыми референсами пропускаются при отсутствии архива. Остальные тесты используют синтетические материалы.

[Среда разработки](docs/development.md) · [Архитектура](docs/architecture.md) · [Отчёт о проверке](docs/testing.md) · [История версий](CHANGELOG.md)

## Участие и лицензия

Перед изменениями прочтите [CONTRIBUTING](CONTRIBUTING.md) и [кодекс поведения](CODE_OF_CONDUCT.md). Для конфиденциальных сообщений см. [SECURITY](SECURITY.md).

Собственный код проекта распространяется по [Apache License 2.0](LICENSE). Лицензия не распространяется на игры, персонажей и импортированные материалы. См. [NOTICE](NOTICE) и [сторонние компоненты](docs/third-party.md).
