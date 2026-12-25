import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

from max_pump_sprite_studio.core.models import MAX, SH, Asset, Emotion, Project, token_for, uid
from max_pump_sprite_studio.features.porting.sprite_mapper import auto_port
from max_pump_sprite_studio.infrastructure.storage.archive_loader import extract, idle, linked


def natural(s):
    return [int(part) if part.isdigit() else part.casefold() for part in re.split(r"(\d+)", str(s))]


@dataclass
class Candidate:
    root: Path
    kind: str
    files: list[Path]
    addon: dict

    @property
    def cover(self):
        return next(
            (
                f
                for f in self.files
                if re.match(SH["pattern"], f.name, re.IGNORECASE)
                or re.match(MAX["pattern"], f.name, re.IGNORECASE)
            ),
            self.files[0],
        )


def scan(path: Path, temp: Path, progress=idle) -> list[Candidate]:
    if linked(path):
        raise ValueError("Unsafe link")
    if path.is_file() and path.suffix.lower() == ".png":
        return [Candidate(path.parent, "PNG", [path], {})]
    if path.is_file():
        path = extract(path, temp / uid(), progress)
    folders = {}
    meta = {}
    for root, dirs, files in os.walk(path, followlinks=False):
        folder = Path(root)
        progress(0, 0, folder.name)
        dirs[:] = [d for d in dirs if not linked(folder / d)]
        png = []
        for name in files:
            f = folder / name
            if linked(f):
                continue
            if name.lower() == "addon.json":
                try:
                    data = json.loads(f.read_text("utf-8-sig"))
                    if isinstance(data, dict):
                        meta[folder] = data
                except (ValueError, OSError):
                    pass
            elif f.suffix.lower() == ".png":
                png.append(f)
        if png:
            folders[folder] = sorted(png, key=natural)
    roots = {}
    for folder, png in folders.items():
        s = "/" + folder.as_posix().lower() + "/"
        if folder.name.lower() == MAX["emoji"] and any(
            re.match(MAX["pattern"], f.name, re.IGNORECASE) for f in png
        ):
            roots[folder.parent] = "MAX-PUMP"
        elif any(
            re.match(SH["pattern"], f.name, re.IGNORECASE)
            or f.name.lower() in ("ct_objection.png", "pixel_sprite.png", "vote_sprite.png")
            for f in png
        ) or re.search("/" + SH["root"] + "/[^/]+/[^/]+/$", s):
            roots[folder] = "Shinri Trial"
        elif re.search("/" + MAX["root"] + "/[^/]+/$", s) or any(
            f.stem.lower() in ("hud", "white", "argue", "greeting_new") for f in png
        ):
            roots[folder] = "MAX-PUMP"
    groups = {}
    for folder, files in folders.items():
        parent = next((d for d in (folder, *folder.parents) if d in roots), folder)
        groups.setdefault(parent, []).extend(files)
    result = []
    for parent, files in sorted(groups.items(), key=lambda kv: natural(kv[0])):
        addon = next((meta[d] for d in (parent, *parent.parents) if d in meta), {})
        result.append(Candidate(parent, roots.get(parent, "PNG"), sorted(files, key=natural), addon))
    return result


IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif", ".psd")


def open_bitmap(path):
    with Image.open(path, formats=("PNG", "JPEG", "WEBP", "BMP", "TIFF", "GIF", "PSD")) as im:
        return ImageOps.exif_transpose(im).convert("RGBA")


def ingest(p: Project, bank: Path, path: Path, label=None):
    if linked(path):
        raise ValueError("Unsafe link")
    sid = uid()
    if path.suffix.lower() == ".png":
        shutil.copyfile(path, bank / sid)
    else:
        open_bitmap(path).save(bank / sid, format="PNG")
    p.sources[sid] = label or path.name
    return sid


def import_character(c: Candidate, bank: Path, progress=idle) -> Project:
    bank.mkdir(parents=True, exist_ok=True)
    native = c.kind == "MAX-PUMP"
    name = c.root.name if c.kind != "PNG" else c.files[0].stem
    p = Project(name=name, token=name if native else token_for(name), kind=c.kind)
    if native:
        for k, v in c.addon.items():
            if (
                k in p.addon
                and isinstance(v, type(p.addon[k]))
                and (not isinstance(v, list) or all(isinstance(s, str) for s in v))
            ):
                p.addon[k] = v
    pairs = {}
    for i, f in enumerate(c.files):
        progress(i, len(c.files), f.name)
        rel = f.relative_to(c.root).as_posix()
        sid = ingest(p, bank, f, rel)
        key = f.stem.lower()
        if native:
            match = re.match(MAX["pattern"], f.name, re.IGNORECASE)
            if match and f.parent.name.lower() == MAX["emoji"]:
                idx = int(match[1])
                e = pairs.setdefault(idx, Emotion(idx, str(idx)))
                part = "portrait" if match[2] else "full"
                if getattr(e, part).source:
                    raise ValueError("Duplicate / Повтор " + rel)
                setattr(e, part, Asset(sid))
            elif f.parent == c.root and key in p.assets:
                p.assets[key] = Asset(sid)
        elif (match := re.match(SH["pattern"], f.name, re.IGNORECASE)) or c.kind == "PNG":
            idx = int(match[1]) if match else i + 1
            p.emotions.append(Emotion(idx, f.stem, Asset(sid)))
    if native:
        p.emotions = [pairs[i] for i in sorted(pairs)]
    if p.emotions:
        p.main = p.emotions[0].id
    if not native:
        auto_port(p, bank, progress=progress)
    return p
