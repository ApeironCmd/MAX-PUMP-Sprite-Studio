# Сторонние компоненты

[Apache-2.0](../LICENSE) относится к собственному коду MAX-PUMP Sprite Studio. Импортированные материалы, игры, чужие имена и изображения остаются у их правообладателей.

## Иллюстрации и демопроекты

| Материал | Статус |
|---|---|
| `akane.mpsproject` | 66 PNG с персонажем Akane из Danganronpa. Права на персонажа и изображения остаются у их правообладателей. Исходный RAR в сборку не входит. |
| `skeleton.mpsproject` | Права на персонажа Скелет принадлежат автору проекта. Лицензия на код не распространяется на иллюстрации и сторонние элементы коллажей. |

## Библиотеки и инструменты

| Компонент | Сведения |
|---|---|
| [Geologica](https://github.com/google/fonts/tree/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/geologica) | Переменный шрифт для интерфейса. [SIL OFL 1.1](../src/max_pump_sprite_studio/assets/fonts/Geologica-OFL.txt) |
| [Unbounded](https://github.com/google/fonts/tree/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/unbounded) | Переменный шрифт для заголовков. [SIL OFL 1.1](../src/max_pump_sprite_studio/assets/fonts/Unbounded-OFL.txt) |
| Python | [PSF License](https://www.python.org/psf/license/) |
| Qt 6 | [Qt Base](https://code.qt.io/cgit/qt/qtbase.git/) |
| PySide6 Essentials, Shiboken6 | [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/), [LGPL v3](https://www.gnu.org/licenses/lgpl-3.0.html) |
| Pillow | [Текст лицензии](LICENSE-Pillow.txt) |
| rarfile | [Текст лицензии](LICENSE-rarfile.txt) |
| PyInstaller | [Проект и условия использования](https://pyinstaller.org/) |

Версии библиотек указаны в pyproject.toml и uv.lock. Для самостоятельной пересборки см. [установку](installation.md). Внешние UnRAR, 7-Zip и gmad.exe в EXE не включены.
