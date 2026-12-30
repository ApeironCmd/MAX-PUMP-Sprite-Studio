import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

from max_pump_sprite_studio.core.models import MAX, SH, Asset, Emotion, Project, token_for, uid
from max_pump_sprite_studio.features.porting.sprite_mapper import auto_port
from max_pump_sprite_studio.infrastructure.storage.archive_loader import extract, idle, linked, pack_image
from max_pump_sprite_studio.infrastructure.storage.vtf import open_vtf


def natural(s):
    return [int(part) if part.isdigit() else part.casefold() for part in re.split(r"(\d+)", str(s))]


@dataclass
class Candidate:
    root: Path
    kind: str
    files: list[Path]
    addon: dict

    @property
    def formats(self):
        return sorted({f.suffix[1:].upper() for f in self.files})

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


def prefer_png(images):
    """A converted PNG next to its old VTF is the same sprite."""
    png_stems = {f.stem.lower() for f in images if f.suffix.lower() == ".png"}
    return [f for f in images if f.suffix.lower() == ".png" or f.stem.lower() not in png_stems]


def selected_shinri(files):
    """Recognise a selection from one legacy pack without reading unselected siblings."""
    paths = [Path(f) for f in files]
    if (
        len({f.parent for f in paths}) == 1
        and any(f.suffix.lower() == ".vtf" for f in paths)
        and all(pack_image(f.name) for f in paths)
        and any(re.match(SH["pattern"], f.name, re.IGNORECASE) for f in paths)
    ):
        return Candidate(paths[0].parent, "Shinri Trial", sorted(prefer_png(paths), key=natural), {})
    return None


def scan(path: Path, temp: Path, progress=idle) -> list[Candidate]:
    if linked(path):
        raise ValueError("Unsafe link")
    if path.is_file() and path.suffix.lower() in (".png", ".vtf"):
        return [Candidate(path.parent, path.suffix[1:].upper(), [path], {})]
    if path.is_file():
        path = extract(path, temp / uid(), progress)
    folders = {}
    meta = {}
    for root, dirs, files in os.walk(path, followlinks=False):
        folder = Path(root)
        progress(0, 0, folder.name)
        dirs[:] = [d for d in dirs if not linked(folder / d)]
        images = []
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
            elif pack_image(name):
                images.append(f)
        if images:
            folders[folder] = prefer_png(images)
    roots = {}
    for folder, images in folders.items():
        s = "/" + folder.as_posix().lower() + "/"
        if folder.name.lower() == MAX["emoji"] and any(
            re.match(MAX["pattern"], f.name, re.IGNORECASE) for f in images
        ):
            roots[folder.parent] = "MAX-PUMP"
        elif any(
            re.match(SH["pattern"], f.name, re.IGNORECASE)
            or re.match(SH["portrait_pattern"], f.name, re.IGNORECASE)
            or f.suffix.lower() == ".vtf"
            or f.stem.lower() in ("ct_objection", "ct_argue", "pixel_sprite", "vote_sprite")
            for f in images
        ) or re.search("/" + SH["root"] + "/[^/]+/[^/]+/$", s):
            roots[folder] = "Shinri Trial"
        elif re.search("/" + MAX["root"] + "/[^/]+/$", s) or any(
            f.stem.lower() in ("hud", "white", "argue", "greeting_new") for f in images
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


IMAGE_SUFFIXES = (".png", ".vtf", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif", ".psd")


def open_bitmap(path):
    if Path(path).suffix.lower() == ".vtf":
        return open_vtf(Path(path))
    with Image.open(path, formats=("PNG", "JPEG", "WEBP", "BMP", "TIFF", "GIF", "PSD")) as im:
        return ImageOps.exif_transpose(im).convert("RGBA")


def ingest(p: Project, bank: Path, path: Path, label=None):
    if linked(path):
        raise ValueError("Unsafe link")
    sid = uid()
    if path.suffix.lower() == ".png":
        shutil.copyfile(path, bank / sid)
    else:
        open_bitmap(path).save(bank / sid, format="PNG", compress_level=3)
    p.sources[sid] = label or path.name
    return sid


def import_character(c: Candidate, bank: Path, progress=idle) -> Project:
    bank.mkdir(parents=True, exist_ok=True)
    native = c.kind == "MAX-PUMP"
    loose = c.kind in ("PNG", "VTF")
    name = c.files[0].stem if loose else c.root.name
    p = Project(name=name, token=name if native else token_for(name), kind=c.kind)
    if c.kind == "Shinri Trial" and "VTF" in c.formats and isinstance(c.addon.get("title"), str):
        p.addon["title"] = c.addon["title"]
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
        elif (match := re.match(SH["pattern"], f.name, re.IGNORECASE)) or loose:
            idx = int(match[1]) if match else i + 1
            p.emotions.append(Emotion(idx, f.stem, Asset(sid)))
    if native:
        p.emotions = [pairs[i] for i in sorted(pairs)]
    if p.emotions:
        p.main = p.emotions[0].id
    if not native:
        auto_port(p, bank, progress=progress)
    return p
