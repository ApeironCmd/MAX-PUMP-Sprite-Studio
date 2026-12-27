import json
import os
import subprocess
import tempfile
import zipfile
from pathlib import Path

from max_pump_sprite_studio.core.models import MAX, Project
from max_pump_sprite_studio.features.exporting.validator import validate
from max_pump_sprite_studio.infrastructure.storage.archive_loader import component, idle, linked


def destination(p: Project, parent: Path, kind="folder"):
    if kind == "trial":
        return parent / "trial_profiles.json"
    if kind not in ("folder", "zip", "gma"):
        raise ValueError(kind)
    return parent / (component(p.token) + "_MAX_PUMP" + ("" if kind == "folder" else "." + kind))


def trial_json(token, boxes, previous):
    visible = [box for box in boxes if box]
    if not visible:
        raise ValueError("No visible poses / Нет видимых ростовых поз")
    profiles = json.loads(previous.decode("utf-8-sig")) if previous is not None else {}
    if not isinstance(profiles, dict):
        raise ValueError("Invalid trial_profiles.json / Ожидался объект JSON")
    bounds = [fn(column) for fn, column in zip((min, min, max, max), zip(*visible))]
    sizes = MAX["sizes"]["full"] * 2
    profiles[token] = [len(boxes), *(round(v / size, 6) for v, size in zip(bounds, sizes))]
    return json.dumps(profiles, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def export(p, bank, parent, kind="folder", overwrite=False, progress=idle, gmad=None):
    parent = Path(parent).resolve(strict=True)
    target = destination(p, parent, kind)

    def check():
        if linked(target) or target.resolve().parent != parent:
            raise ValueError("Unsafe target")
        if target.exists():
            if not overwrite:
                raise FileExistsError(target)
            if target.is_dir() != (kind == "folder"):
                raise ValueError("Destination type")

    check()
    with tempfile.TemporaryDirectory(dir=parent, prefix=".mps-") as work:
        work = Path(work)
        root = work / (p.token + "_MAX_PUMP")
        dest = root / MAX["root"] / component(p.token)
        boxes = [] if kind == "trial" else None
        previous = target.read_bytes() if kind == "trial" and target.exists() else None
        issues = validate(p, bank, progress, None if kind == "trial" else dest, trial_boxes=boxes)
        errors = [i for i in issues if i.level == "Error"]
        if errors:
            raise ValueError("\n".join(f"{e.item}  {e.message}" for e in errors))
        artifact = root
        if kind == "trial":
            artifact = work / target.name
            artifact.write_text(trial_json(p.token, boxes, previous), encoding="utf8")
        else:
            (root / "addon.json").write_text(
                json.dumps(p.addon, ensure_ascii=False, indent=2), encoding="utf8"
            )
        if kind == "zip":
            artifact = work / "pack.zip"
            with zipfile.ZipFile(artifact, "w") as z:
                files = sorted(f for f in root.rglob("*") if f.is_file())
                for i, f in enumerate(files):
                    progress(i, len(files), f.name)
                    z.writestr(zipfile.ZipInfo(f.relative_to(work).as_posix()), f.read_bytes())
        elif kind == "gma":
            artifact = work / "pack.gma"
            if (
                not gmad
                or Path(gmad).name.lower() not in ("gmad.exe", "gmad", "gmad_linux", "gmad_osx")
                or not Path(gmad).is_absolute()
            ):
                raise ValueError("gmad")
            progress(0, 0, Path(gmad).name)
            proc = subprocess.run(
                [str(gmad), "create", "-folder", str(root), "-out", str(artifact)],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
                capture_output=True,
                timeout=300,
            )
            if proc.returncode or not artifact.is_file() or not artifact.stat().st_size:
                raise RuntimeError((proc.stdout + proc.stderr).decode(errors="replace")[-1500:] or "gmad")
        progress(1, 1, target.name)
        check()
        if kind == "trial" and (target.read_bytes() if target.exists() else None) != previous:
            raise FileExistsError(target)
        if target.exists() and target.is_dir():
            backups = parent / ".mps-backups"
            if linked(backups):
                raise ValueError("Unsafe backup folder")
            backups.mkdir(exist_ok=True)
            backup = backups / (target.name + "-" + work.name[5:])
            target.rename(backup)
            try:
                artifact.rename(target)
            except BaseException:
                backup.rename(target)
                raise
        elif overwrite:
            os.replace(artifact, target)
        else:
            artifact.rename(target)
    return target
