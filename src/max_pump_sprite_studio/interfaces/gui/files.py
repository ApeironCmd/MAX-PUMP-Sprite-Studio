import json
import sys
from copy import deepcopy
from pathlib import Path

from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMenu, QMessageBox

from max_pump_sprite_studio.config import DEMO_PROJECT, DEMO_PROJECTS
from max_pump_sprite_studio.core.models import PARTS, PIXEL, Asset, Project, uid
from max_pump_sprite_studio.features.exporting.exporter import destination, export
from max_pump_sprite_studio.features.exporting.validator import validate
from max_pump_sprite_studio.features.porting.importer import (
    IMAGE_SUFFIXES,
    import_character,
    ingest,
    scan,
    selected_shinri,
)
from max_pump_sprite_studio.features.porting.repairs import apply_repairs
from max_pump_sprite_studio.features.porting.sprite_mapper import (
    add_pair,
    auto_port,
    choose_main,
    placeholders,
)
from max_pump_sprite_studio.infrastructure.storage.project_manager import open_project, save
from max_pump_sprite_studio.interfaces.gui.common import ask, auto_port_title, background, task, tr, warn
from max_pump_sprite_studio.interfaces.gui.dialogs import Choose, Metadata, Report

IMAGE_FILTER = "Images (" + " ".join("*" + ext for ext in IMAGE_SUFFIXES) + ")"


class Files:
    def check_updates(self):
        from max_pump_sprite_studio import __version__
        from max_pump_sprite_studio.infrastructure.updates import (
            RELEASES,
            install,
            latest,
            platform_asset,
            select_release,
        )

        title = tr("Updates", "Обновления") + " · " + __version__
        if getattr(self, "updated", False):
            return QMessageBox.information(self, title, tr("Restart Studio", "Перезапустите редактор"))

        def check(cb):
            data = latest()
            release = select_release(data, platform_asset())
            return (data["tag_name"], release)

        result = task(self, title, check)
        if not result:
            return
        tag, release = result
        if not release:
            return QMessageBox.information(
                self, title, tr("Latest stable release", "Последняя стабильная версия") + " · " + tag
            )
        if not getattr(sys, "frozen", False):
            return QMessageBox.information(
                self,
                title,
                tr(
                    "Update your Python environment or download the portable build",
                    "Обновите окружение Python или скачайте переносимую сборку",
                )
                + "\n"
                + RELEASES
                + "/tag/"
                + tag,
            )
        if not ask(
            self,
            tr(
                "Update the portable executable and keep a backup?",
                "Обновить программу и оставить резервную копию?",
            )
            + f"\n{tag} · {release.size / 1024**2:.1f} MiB\n{release.name}",
        ):
            return
        backup = task(self, title, lambda cb: install(release, Path(sys.executable), cb))
        if backup:
            self.updated = True
            QMessageBox.information(
                self,
                title,
                tr(
                    "Save your project and restart Studio. Backup",
                    "Сохраните проект и перезапустите редактор. Резервная копия",
                )
                + "\n"
                + str(backup),
            )

    def write_settings(self):
        tmp = self.home / (uid() + ".tmp")
        tmp.write_text(json.dumps(self.settings, ensure_ascii=False), encoding="utf8")
        tmp.replace(self.home / "settings.json")

    def recent(self, path):
        self.settings["recent"] = [str(path)] + [
            f for f in self.settings.get("recent", []) if f != str(path)
        ][:11]
        self.write_settings()
        self.rebuild_recent()

    def can_leave(self):
        if not self.p or not self.dirty:
            return True
        choice = QMessageBox.question(
            self,
            "MAX-PUMP",
            tr("Save changes before closing?", "Сохранить изменения перед закрытием?"),
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save,
        )
        if choice == QMessageBox.Save:
            return bool(self.save_file())
        return choice == QMessageBox.Discard

    def install_project(self, p, bank, path=None, clean=False):
        if self.p and not self.can_leave():
            return False
        self.stop_recovery()
        self.p = p
        self.bank = bank
        self.path = path
        self.recovery = self.home / (uid() + ".autosave.mpsproject")
        self.key = "full" if p.emotions else "hud"
        self.eid = p.main
        self.undo_stack = []
        self.redo_stack = []
        self.current = p.dump()
        self.saved = self.current if clean else ""
        self.dirty = not clean
        self.show_editor()
        self.search.clear()
        self.tabs.setCurrentIndex(0)
        self.original.setChecked(False)
        self.canvas.reset_view()
        self.view_scale.setValue(100)
        self.refresh()
        if self.gallery.selectedIndexes():
            self.gallery.scrollTo(self.gallery.selectedIndexes()[0])
        if path:
            self.recent(path)
        self.autosave_timer.start()
        return True

    def new(self):
        p = Project()
        d = Metadata(self, p)
        if d.exec():
            d.apply(p)
            bank = self.tmp / uid()
            bank.mkdir()
            self.install_project(p, bank)

    def metadata(self):
        if not self.p:
            return
        d = Metadata(self, self.p)
        if d.exec():
            d.apply(self.p)
            self.changed()

    def save_file(self, save_as=False):
        if not self.p:
            return False
        path = self.path
        if not path or save_as:
            default_name = "Character.mpsproject"
            if self.p.kind == "Demo":
                default_name = "Akane.mpsproject" if self.p.token == "akane" else "Skeleton.mpsproject"
            name, _ = QFileDialog.getSaveFileName(
                self,
                tr("Save"),
                str(path or default_name),
                "MAX-PUMP (*.mpsproject)",
            )
            if not name:
                return False
            path = Path(name)
            if path.suffix.lower() != ".mpsproject":
                path = path.with_name(path.name + ".mpsproject")
                if path.exists() and not ask(
                    self, tr("Replace file?", "Заменить файл?") + "\n" + str(path)
                ):
                    return False
        if path.resolve() in DEMO_PROJECTS:
            warn(
                self,
                tr("Save a copy outside the demo template", "Выберите другой файл для сохранения демо"),
            )
            return False
        if not task(self, tr("Save"), lambda cb: save(self.p, self.bank, path, cb) or True):
            return False
        self.path = path
        self.saved = self.current
        self.dirty = False
        self.stop_recovery()
        self.recovery = self.home / (uid() + ".autosave.mpsproject")
        self.autosave_timer.start()
        self.recent(path)
        self.title_update()
        return True

    def open_demo(self, template=DEMO_PROJECT):
        return self.open(template)

    def open(self, path=None, recovery=False):
        if not path:
            path = QFileDialog.getOpenFileName(self, tr("Open project"), "", "MAX-PUMP (*.mpsproject)")[0]
        if not path:
            return False
        path = Path(path)
        bank = self.tmp / uid()
        if self.p and path == self.path and self.dirty:
            if not self.can_leave():
                return False
            self.dirty = False
        result = task(self, tr("Open project"), lambda cb: open_project(path, bank, cb))
        if result:
            # A template is a clean, untitled document. Only the user's saved copy is recent.
            untitled = recovery or path.resolve() in DEMO_PROJECTS
            return self.install_project(result, bank, None if untitled else path, clean=not recovery)
        if self.p:
            self.dirty = self.current != self.saved
        return False

    def autosave(self):
        if not self.p or not self.dirty or self.saving or self.current == self.last_auto:
            return
        path = self.recovery
        bank = self.bank
        snapshot = self.current
        self.saving = True

        def done(result):
            self.saving = False
            if isinstance(result, Exception):
                self.statusBar().showMessage(str(result))
            elif path == self.recovery:
                self.last_auto = snapshot
            else:
                path.unlink(missing_ok=True)

        background(lambda: save(Project.load(snapshot), bank, path), done)

    def stop_recovery(self):
        self.autosave_timer.stop()
        if self.recovery:
            self.recovery.unlink(missing_ok=True)
        self.recovery = None
        self.last_auto = ""

    def recover(self):
        for path in sorted(
            self.home.glob("*.autosave.mpsproject"), key=lambda f: f.stat().st_mtime, reverse=True
        ):
            answer = QMessageBox.question(
                self,
                "MAX-PUMP",
                tr("Recover an autosaved project?", "Восстановить проект из автосохранения?")
                + "\n"
                + str(path),
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
            )
            if answer == QMessageBox.Cancel:
                return
            if answer == QMessageBox.No:
                path.unlink(missing_ok=True)
                continue
            if self.open(path, True):
                self.recovery = path
                return

    def closeEvent(self, event):
        if not self.can_leave():
            event.ignore()
            return
        self.autosave_timer.stop()
        QThreadPool.globalInstance().waitForDone()
        self.stop_recovery()
        self.settings["sizes"] = self.split.sizes()
        self.write_settings()
        super().closeEvent(event)

    def import_menu(self, kind=""):
        m = QMenu(self)
        m.addAction(
            "ZIP  /  RAR",
            lambda: self.import_path(
                QFileDialog.getOpenFileName(self, tr("Import"), "", "ZIP / RAR (*.zip *.rar)")[0], kind
            ),
        )
        m.addAction(
            tr("Folder"),
            lambda: self.import_path(QFileDialog.getExistingDirectory(self, tr("Folder")), kind),
        )
        m.addAction(tr("Images", "Изображения"), self.png_project)
        from PySide6.QtGui import QCursor

        m.exec(QCursor.pos())
        m.deleteLater()

    def import_path(self, path, kind=""):
        if not path:
            return
        found = task(self, tr("Import"), lambda cb: scan(Path(path), self.tmp, cb))
        if found is None:
            return
        if not found:
            return warn(
                self,
                tr(
                    "No PNG or Shinri Trial VTF sprites found",
                    "Не найдены PNG или VTF-спрайты Shinri Trial",
                ),
            )
        found.sort(key=lambda c: c.kind != kind)
        if len(found) > 1:
            d = Choose(self, found)
            if not d.exec():
                return
            c = found[d.list.currentIndex().row()]
        else:
            c = found[0]
        self.import_candidate(c)

    def import_candidate(self, c):
        bank = self.tmp / uid()
        result = task(self, tr("Import"), lambda cb: import_character(c, bank, cb))
        if result and self.install_project(result, bank) and result.kind != "MAX-PUMP":
            self.check()

    def png_project(self, files=None):
        if not files:
            files = QFileDialog.getOpenFileNames(self, tr("Import"), "", IMAGE_FILTER)[0]
        if not files:
            return
        if candidate := selected_shinri(files):
            return self.import_candidate(candidate)
        from max_pump_sprite_studio.core.models import token_for
        from max_pump_sprite_studio.features.porting.importer import natural

        name = Path(files[0]).stem
        p = Project(name=name, token=token_for(name), kind="PNG")
        bank = self.tmp / uid()
        bank.mkdir()

        def work(cb):
            for i, f in enumerate(sorted(files, key=natural)):
                cb(i, len(files), str(f))
                add_pair(p, ingest(p, bank, Path(f)))
            return auto_port(p, bank, progress=cb)

        if task(self, tr("Import"), work):
            self.install_project(p, bank)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        if not paths:
            return
        event.acceptProposedAction()
        if all(f.suffix.lower() in IMAGE_SUFFIXES for f in paths):
            if self.stack.currentWidget() == self.split:
                self.add_files(paths, self.tabs.currentIndex() == 0)
            else:
                self.png_project(paths)
        else:
            for path in paths:
                if path.suffix.lower() == ".mpsproject":
                    self.open(path)
                else:
                    self.import_path(path)

    def replace_file(self):
        path = QFileDialog.getOpenFileName(self, tr("Source"), "", IMAGE_FILTER)[0]
        if path:
            sid = task(self, tr("Import"), lambda cb: ingest(self.p, self.bank, Path(path)))
            if sid:
                self.assign(sid)

    def assign(self, sid):
        if not self.asset():
            return
        k = self.key
        a = Asset(sid, edited=True)
        if k == "white":
            a.effect = "white"
        if k in PARTS:
            setattr(self.p.emotion(self.eid), k, a)
            if k == "full" and self.eid == self.p.main:
                choose_main(self.p, self.eid)
        else:
            self.p.assets[k] = a
        self.original.setChecked(False)
        self.changed()

    def add_files(self, files=None, emotions=True):
        if not files:
            files = QFileDialog.getOpenFileNames(self, tr("Import"), "", IMAGE_FILTER)[0]
        if not files:
            return
        from max_pump_sprite_studio.features.porting.importer import natural

        p = deepcopy(self.p)

        def work(cb):
            for i, f in enumerate(sorted(files, key=natural)):
                cb(i, len(files), str(f))
                sid = ingest(p, self.bank, Path(f))
                if emotions:
                    add_pair(p, sid)
            return p

        if task(self, tr("Import"), work):
            self.p = p
            if emotions:
                self.eid = p.emotions[-1].id
                self.key = "full"
                self.search.clear()
                self.tabs.setCurrentIndex(0)
            self.changed()

    def port(self):
        if not self.p:
            return
        overwrite = False
        if self.p.kind not in ("MAX-PUMP", "Demo"):
            choice = QMessageBox.question(
                self,
                auto_port_title(),
                tr(
                    "Replace manual assignments and framing? No keeps edits and fills gaps.",
                    "Заменить ручные назначения и кадрирование? «Нет» сохранит правки и заполнит пропуски.",
                ),
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
                QMessageBox.No,
            )
            if choice == QMessageBox.Cancel:
                return
            overwrite = choice == QMessageBox.Yes
        clone = deepcopy(self.p)
        if task(self, auto_port_title(), lambda cb: auto_port(clone, self.bank, overwrite, cb)):
            self.check(candidate=clone)

    def use_placeholders(self):
        if not self.p.assets["pixel"].source:
            return warn(self, tr("Missing") + " · pixel.png")
        if all(self.p.assets[k].source for k in PIXEL[1:]):
            return warn(self, tr("Both frames are assigned", "Оба кадра уже назначены"))
        placeholders(self.p)
        self.changed()

    def store_image(self, im, label):
        sid = uid()
        im.save(self.bank / sid, format="PNG")
        self.p.sources[sid] = label
        return sid

    def pixel_editor(self):
        self.edit_art(self.key if self.key in PIXEL else PIXEL[0])

    def edit_art(self, key=None, blank=False):
        from PIL import Image

        from max_pump_sprite_studio.core.models import Transform
        from max_pump_sprite_studio.features.rendering.layers import store_layers
        from max_pump_sprite_studio.interfaces.gui.pixel import PixelEditor

        key = key or self.key
        if not self.p or (not blank and key in PARTS and not self.asset()):
            return
        if (
            not blank
            and self.p.asset(key, self.eid).link
            and not ask(
                self,
                tr(
                    "Apply edits as an independent copy? This will unlink the image.",
                    "Применить правки к отдельной копии и отключить связь с исходником?",
                ),
            )
        ):
            return
        try:
            d = PixelEditor(self, self.p, self.bank, key, self.eid, blank)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            return warn(self, error)
        try:
            if not d.exec() or not d.modified:
                return
            candidate = deepcopy(self.p)
            eid = self.eid
            for i in sorted(d.modified):
                k = d.keys[i]
                sid = store_layers(candidate, self.bank, d.frames[i], k + "-edit.png")
                if blank:
                    e = add_pair(candidate, sid)
                    e.name = tr("Pose", "Поза") + f" {e.index}"
                    eid = e.id
                    if len(candidate.emotions) == 1:
                        auto_port(candidate, self.bank)
                a = candidate.asset(k, eid)
                a.source, a.link = sid, ""
                a.edited = True
                a.generated = a.review = a.placeholder = False
                if k in PIXEL:
                    a.t = Transform()
                if k == "full" and eid == candidate.main:
                    choose_main(candidate, eid)
            self.p, self.key, self.eid = candidate, d.keys[d.idx], eid
            self.original.setChecked(False)
            if blank:
                self.search.clear()
            self.tabs.setCurrentIndex(0)
            self.changed()
        except (OSError, ValueError) as error:
            warn(self, error)
        finally:
            d.timer.stop()
            d.deleteLater()

    def check(self, target=None, candidate=None):
        if not self.p:
            return False
        project = candidate or self.p
        pending = []
        if candidate:
            changed = sum(a != b for a, b in zip(project.emotions, self.p.emotions))
            if changed:
                pending.append(f"Emoji × {changed}")
            if (
                project.groups != self.p.groups
                or project.frame_top != self.p.frame_top
                or project.framed != self.p.framed
            ):
                pending.append(tr("Group framing", "Общую рамку"))
            pending.extend(k + ".png" for k, a in project.assets.items() if a != self.p.assets[k])
        result = task(self, tr("Validate"), lambda cb: validate(project, self.bank, cb, target=target))
        while result is not None:
            if not pending:
                self.report_counts(result)
            summary = ", ".join(pending) if candidate is not None else None
            d = Report(self, result, project, target is not None, pending=summary)
            accepted = d.exec()
            selected = d.selected_repairs()
            d.deleteLater()
            if target is not None:
                return bool(accepted)
            if not accepted or not (selected or pending):
                return False
            if selected:
                clone = deepcopy(project)
                apply_repairs(clone, selected)

                # Validate before committing so cancelling a long render leaves no partial edits.
                def recheck(cb):
                    issues = validate(clone, self.bank, cb)
                    cb(1, 1, tr("Ready"))
                    return issues

                checked = task(self, tr("Validate"), recheck)
                if checked is None:
                    return False
                if any(i.level == "Error" and i not in result for i in checked):
                    warn(
                        self,
                        tr(
                            "Changes would cause errors. Nothing applied.",
                            "После исправления возникли ошибки. Изменения не применены.",
                        ),
                    )
                    continue
                result, project = checked, clone
            self.p = project
            self.changed()
            pending.clear()
            self.report_counts(result)
            if not selected:
                return True
        return False

    def export_menu(self):
        if not self.p:
            return
        options = [
            tr("Folder"),
            "ZIP",
            tr("Garry’s Mod addons folder", "Папка addons Garry’s Mod"),
            "GMA · gmad",
            tr("Trial Tool · Server profile (JSON)", "Trial Tool · Профиль сервера (JSON)"),
        ]
        choice, ok = QInputDialog.getItem(self, tr("Export"), tr("Format", "Формат"), options, 0, False)
        if not ok:
            return
        n = options.index(choice)
        kind = ("folder", "zip", "folder", "gma", "trial")[n]
        gmad = None
        start = self.settings.get("out", "")
        if n == 2:
            start = self.settings.get(
                "addons",
                str(Path.home())
                if sys.platform != "win32"
                else r"C:\Program Files (x86)\Steam\steamapps\common\GarrysMod\garrysmod\addons",
            )
        if n == 3:
            gmad = QFileDialog.getOpenFileName(
                self, "gmad", self.settings.get("gmad", ""), "gmad (gmad.exe gmad gmad_linux gmad_osx)"
            )[0]
            if not gmad:
                return
            self.settings["gmad"] = gmad
        path = QFileDialog.getExistingDirectory(self, choice, start)
        if not path:
            return
        parent = Path(path)
        self.settings["addons" if n == 2 else "out"] = path
        try:
            target = destination(self.p, parent, kind)
        except ValueError as e:
            return warn(self, e)
        overwrite = target.exists()
        question = tr("Replace the existing pack?", "Заменить существующий пак?")
        if kind == "trial":
            question = tr("Update only this profile?", "Обновить только этот профиль?") + " " + self.p.token
        if overwrite and not ask(self, question + "\n" + str(target)):
            return
        if not self.check(target):
            return
        result = task(
            self, tr("Export"), lambda cb: export(self.p, self.bank, parent, kind, overwrite, cb, gmad)
        )
        if result:
            QMessageBox.information(self, tr("Export"), tr("Ready") + "\n" + str(result))
