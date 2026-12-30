<p align="center">
  <img src="docs/media/skeletea.png" width="100%" alt="MAX-PUMP Sprite Studio — Скелетеа на фоне ночного города">
</p>

<p align="center">
  <a href="https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/releases/latest"><img src="https://img.shields.io/github/v/release/ApeironCmd/MAX-PUMP-Sprite-Studio?style=flat-square&amp;label=release&amp;labelColor=151c24&amp;color=176588" alt="Последний релиз"></a>
  <a href="https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/ApeironCmd/MAX-PUMP-Sprite-Studio/ci.yml?branch=main&amp;style=flat-square&amp;label=CI&amp;labelColor=151c24" alt="Проверки ветки main"></a>
  <a href="docs/installation.md"><img src="https://img.shields.io/badge/Python-3.12-34485a?style=flat-square&amp;labelColor=151c24" alt="Python 3.12 для сборки"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/ApeironCmd/MAX-PUMP-Sprite-Studio?style=flat-square&amp;labelColor=151c24&amp;color=34485a" alt="Лицензия Apache-2.0"></a>
</p>

<p align="center">
  <strong>Редактор спрайтов для MAX-PUMP в Garry’s Mod</strong><br>
  Импортируйте персонажа из Shinri Trial или MAX-PUMP, настройте позы и соберите аддон.
</p>

## Скачать Sprite Studio 2.1.0

| Система | x64 | ARM64 |
| --- | --- | --- |
| Windows | [EXE для Intel и AMD](https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/releases/download/v2.1.0/MAX-PUMP-Sprite-Studio-Windows-x64.exe) | [EXE для Windows on Arm](https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/releases/download/v2.1.0/MAX-PUMP-Sprite-Studio-Windows-arm64.exe) |
| Linux | [Архив x64](https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/releases/download/v2.1.0/MAX-PUMP-Sprite-Studio-Linux-x64.tar.gz) | [Архив ARM64](https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/releases/download/v2.1.0/MAX-PUMP-Sprite-Studio-Linux-arm64.tar.gz) |
| macOS | [Архив для Intel](https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/releases/download/v2.1.0/MAX-PUMP-Sprite-Studio-macOS-x64.tar.gz) | [Архив для Apple Silicon](https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/releases/download/v2.1.0/MAX-PUMP-Sprite-Studio-macOS-arm64.tar.gz) |

В Windows запустите EXE. В Linux и macOS распакуйте архив и запустите файл без расширения из терминала. Python уже включён в сборки. На macOS запуск может блокироваться из-за отсутствия подписи издателя и нотарификации.

[Установка и обновление](docs/installation.md) · [SHA-256](https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/releases/download/v2.1.0/SHA256SUMS.txt) · [Что изменилось](CHANGELOG.md) · [Сообщить об ошибке](https://github.com/ApeironCmd/MAX-PUMP-Sprite-Studio/issues/new/choose)

> [!IMPORTANT]
> **Переход с 1.x.** Скачайте новую сборку один раз. Перед добавлением слоёв сохраните проект под другим именем. Проекты 1.x открываются в 2.0, но прежний редактор не сможет открыть файл со слоями. Для следующих версий используйте **Проект → Проверить обновления**. Программа проверит SHA-256 и оставит резервную копию рядом с исполняемым файлом.

## Что нового в 2.1.0

**[Авто-Порт старых паков Shinri Trial](docs/usage.md#старые-паки-shinri-trial-в-формате-vtf)** читает VTF прямо из папки, ZIP или RAR. Выберите **Импорт Shinri Trial** на главной. Редактор найдёт позы, подставит готовые портреты по номерам и подготовит ресурсы MAX-PUMP. Предварительная конвертация не нужна.

**Обновление с 2.0.x.** На главной нажмите **Обновления** или в редакторе выберите **Проект → Проверить обновления**. Сохраните текущий проект перед перезапуском.

## Экспорт для MAX-PUMP

- **[Автокамера Trial Tool](docs/usage.md#автокамера-trial-tool).** При экспорте Studio сохраняет видимые границы каждой ростовой позы в PNG. Обновлённый Trial Tool учитывает эти данные в планах «В полный рост» и «Суд · по пояс». Чтобы добавить их в старый пак, повторите экспорт из проекта.
- **Профиль для сервера.** Если на сервере нет PNG, выберите **Экспорт → Trial Tool · Профиль сервера (JSON)**. Studio обновит запись текущего персонажа в `trial_profiles.json` и сохранит остальные.
- **Авто-Порт.** Пропущенные кадры бега заполняются статическими копиями включённого `pixel.png`. В отчёте они отмечены как заглушки.

## Главная и настройки студии

- **Вернуться на главную.** Нажмите на череп или надпись **MAX-PUMP**. Кнопка **Продолжить** вернёт к тому же спрайту с сохранением масштаба, правок и истории отмены.
- **Настроить студию.** Нажмите правой кнопкой на логотип, щёлкните по значку ползунков рядом с ним или нажмите **Ctrl + запятая**. Выберите язык, фон, сетку и интервал создания копии для восстановления от 15 секунд до 10 минут. Копия не заменяет сохранение проекта через **Ctrl+S**.
- **Новые шрифты.** Unbounded и Geologica встроены в приложение и поддерживают кириллицу.

[![Настройки студии с параметрами языка, восстановления и холста](docs/media/preferences.png)](docs/usage.md#главная-и-настройки-студии)

## Рисование и слои

[![Холст с кадром бега, инструментами и слоями](docs/media/workbench.png)](docs/usage.md#рисование-и-слои)

- **Создать персонажа.** Выберите **Новый проект → Нарисовать позу**. После применения редактор создаст ростовой спрайт и портрет.
- **Подправить позу.** Откройте **Рисование и слои** (Ctrl+Shift+E). На отдельном слое можно поправить контур, перекрасить одежду по силуэту, убрать фон или добавить текст. Доступны шесть режимов наложения.
- **Перенести рисунок.** Добавьте PNG, JPEG, WebP, BMP, TIFF, первый кадр GIF или сводное изображение совместимого PSD. С версии 2.1.0 можно также выбрать статичную текстуру VTF.
- **Собрать бег.** Откройте **Пиксельный редактор → Бег → Нарезать лист кадров**. Проверьте два кадра на сетке 128 × 128 и настройте частоту просмотра.

[Инструменты и горячие клавиши](docs/usage.md#рисование-и-слои) · [Формат проекта](migrations/README.md) · [Аудит и ограничения](docs/character-audit.md)

## Два демо в Sprite Studio

На стартовом экране и в меню **Проект** выберите персонажа. Оба проекта встроены в программу и открываются как редактируемые копии. Тип персонажа служит подсказкой при выборе демо. Формат экспорта одинаковый.

| Демо | Что попробовать | Экспорт |
| --- | --- | --- |
| **1. Стандартный персонаж · Akane** | Найдите «Радость» или `emoji/14_m.png`. Переключите **Рост** и **Портрет**, затем пролистайте соседние эмоции стрелками. | 27 пар и 12 специальных файлов, всего 66 PNG |
| **2. Уникальный персонаж · Скелет** | Сравните восемь ролей на холсте и откройте пиксельные сцены в предпросмотре. | 8 пар и 12 специальных файлов, всего 28 PNG |

### Скелет в восьми ролях

[![Кино, Джаз, Гамлет и Орбита](docs/media/collages-01-04.png)](docs/media/collages-01-04.png)
[![Волна, Глэм, Сон и VHS](docs/media/collages-05-08.png)](docs/media/collages-05-08.png)

В «Волне» Скелет прячется за веером с гравюрой Хокусая, а в «Глэме» выходит на сцену с молнией Боуи. Выберите позу в галерее и сравните её с портретом. Затем откройте предпросмотр бега, чтобы увидеть пиксельные кадры.

[![Akane в редакторе. Портрет «Радость» и парные миниатюры Emoji](docs/media/studio.png)](docs/media/studio.png)

## Как собрать аддон

1. **Откройте пак.** Перетащите папку, ZIP или RAR в окно. Если в паке несколько персонажей, выберите нужного. Для RAR понадобится unrar или 7-Zip.
2. **Проверьте результат Авто-Порта.** При импорте Shinri Trial редактор подберёт пары спрайтов и назначит специальные ресурсы. Отметьте нужные исправления в отчёте и подтвердите их. Отменить применение можно через **Ctrl+Z**.
3. **Настройте эмоции.** В разделе **Emoji · Игрок и Суд** выберите **Рост** или **Портрет**. У файлов `N.png` и `N_m.png` независимые настройки. Калька покажет, смещается ли персонаж при смене позы.
4. **Нажмите «Проверить», затем «Экспорт».** Выберите папку, ZIP или каталог `garrysmod/addons`. Для сборки GMA укажите путь к локальному `gmad` или `gmad.exe`.

> [!TIP]
> Сохраните проект через **Ctrl+S**. Файл `.mpsproject` содержит исходники, слои и настройки. Его можно перенести на другой компьютер без исходного архива.

## Внутри редактора

Нажмите **F5**, чтобы увидеть спрайт и иконку выбранной эмоции рядом. Для первого проекта можно взять [учебный пак Orbit](examples/README.md).

| Просмотр Emoji | Пиксельные сцены |
| :---: | :---: |
| [![Спрайт и иконка одной эмоции Akane в окне просмотра](docs/media/compare.png)](docs/media/compare.png) | [![Пиксельные сцены и анимация бега](docs/media/pixel-scenes.png)](docs/media/pixel-scenes.png) |
| Для сверки соседних эмоций выберите **Сравнение поз**, затем **Рост** или **Портрет**. | Включите **Бег**, чтобы проверить цикл рядом со статичными кадрами. |

<details>
<summary><strong>Как сравнить спрайт HUD с белым силуэтом</strong></summary>

Откройте **F5 → Основные ресурсы**. Слева показан `hud.png`, справа — `white.png`. Оба изображения сохраняют одинаковый масштаб, чтобы было проще сверить контуры и положение персонажа.

[![Спрайт Akane и белый силуэт на вкладке «Основные ресурсы»](docs/media/core.png)](docs/media/core.png)

</details>

<details>
<summary><strong>Как сравнить пиксельные кадры с анимацией бега</strong></summary>

Откройте **F5 → Пиксельные сцены**. Рядом видны `pixel.png`, `run_1.png` и `run_2.png`. Включите **Бег**, чтобы посмотреть анимацию в четвёртой колонке. Настройте частоту в поле **FPS** и общий масштаб для всех кадров.

</details>

<details>
<summary><strong>Как сравнить три изображения представления</strong></summary>

Откройте **F5 → Представление**. В трёх колонках видны `greeting_new.png`, `greeting_splash.png` и `splash.png`. Сверьте кадрирование и разрешение каждого изображения. Если у персонажа нет `greeting_new.png`, два других изображения останутся видны.

[![Три изображения Akane на вкладке «Представление»](docs/media/presentation.png)](docs/media/presentation.png)

</details>

<details>
<summary><strong>Как посмотреть иконку голосования в исходном размере</strong></summary>

Откройте **F5 → Голосование**, чтобы сравнить `logo.png`, `select.png` и `dead.png` рядом. Кнопки **1:1**, **2×** и **Вписать** меняют масштаб первых двух иконок одновременно. Изображение `dead.png` всегда помещается в своей колонке.

[![Три изображения Akane в окне голосования](docs/media/icons.png)](docs/media/icons.png)

</details>

<details>
<summary><strong>Как настроить портрет отдельно от ростового спрайта</strong></summary>

Выберите эмоцию в галерее и откройте **Emoji · Игрок и Суд → Портрет**. Включите сетку, подберите масштаб и перетащите изображение мышью. Чтобы повторить кадрирование, нажмите **К выделенным** или **Ко всем** и отметьте нужные параметры.

[![Кадрирование портрета 400 × 560 с направляющими и настройками группы](docs/media/portrait.png)](docs/media/portrait.png)

</details>

<details>
<summary><strong>Стартовый экран и недавние проекты</strong></summary>

Откройте сохранённый проект через **Ctrl+O** или перетащите файл `.mpsproject` прямо в окно.

[![Стартовый экран со Скелетеа, импортом и списком недавних проектов](docs/media/start.png)](docs/media/start.png)

</details>

Предпросмотр приблизительный. Если есть `pixel.png`, Авто-Порт автоматически заполняет недостающие кадры бега его статическими копиями и помечает их как заглушки. Для анимации нарисуйте или импортируйте разные кадры.

## Запуск из исходников

Для разработки нужны Python 3.12 и [uv](https://docs.astral.sh/uv/). В корне репозитория выполните команды ниже.

```powershell
uv sync --locked
uv run --locked python -m max_pump_sprite_studio
```

[Установка и сборка](docs/installation.md) · [Среда разработки](docs/development.md) · [Архитектура](docs/architecture.md) · [Результаты тестов](docs/testing.md) · [История версий](CHANGELOG.md)

<details>
<summary><strong>Структура проекта и команды проверки</strong></summary>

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

```powershell
uv run --locked pytest -q
uv run --locked ruff check src tests scripts examples main.py
.\build.ps1
```

Сценарии с закрытыми референсами пропускаются при отсутствии архива. Остальные тесты используют встроенные демо и синтетические материалы.

</details>

## Участие и лицензия

Перед изменениями прочтите [правила участия](CONTRIBUTING.md) и [кодекс поведения](CODE_OF_CONDUCT.md). Для конфиденциальных сообщений см. [SECURITY](SECURITY.md).

Собственный код проекта распространяется по [Apache License 2.0](LICENSE). Лицензия не распространяется на игры, персонажей и импортированные материалы. См. [NOTICE](NOTICE) и [сторонние компоненты](docs/third-party.md).
