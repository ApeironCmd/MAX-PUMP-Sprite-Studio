import os
import re
import shutil
import stat
import zipfile
from pathlib import Path

import rarfile

from max_pump_sprite_studio.core.models import SH

_TEXTURES = {
    *SH["extra_textures"],
    *SH["legacy_mapping"].values(),
    *(name.replace(".png", ".vtf") for name in SH["mapping"].values()),
}


def pack_image(name):
    name = name.lower()
    return (
        name.endswith(".png")
        or name in _TEXTURES
        or re.match(SH["pattern"], name) is not None
        or re.match(SH["portrait_pattern"], name) is not None
    )


def idle(done=0, total=0, item=""):
    pass


def component(s: str) -> str:
    if (
        not s
        or s[-1] in ". "
        or re.search(r'[<>:"/\\|?*\x00-\x1f]', s)
        or re.fullmatch(
            r"(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$)",
            s.split(".")[0].rstrip(),
            re.IGNORECASE,
        )
    ):
        raise ValueError(f"Unsafe path / Недопустимый путь {s!r}")
    return s


def safe_parts(name):
    return [component(v) for v in name.replace("\\", "/").removesuffix("/").split("/")]


def linked(p):
    return p.is_symlink() or p.is_junction()


def rar_backend():
    for var, folder, exe in [("UNRAR_TOOL", "WinRAR", "UnRAR.exe"), ("SEVENZIP_TOOL", "7-Zip", "7z.exe")]:
        for root in ("ProgramFiles", "ProgramFiles(x86)") if os.name == "nt" else ():
            path = Path(os.environ.get(root, "C:/Program Files")) / folder / exe
            if path.is_file():
                setattr(rarfile, var, str(path))
                break
    try:
        rarfile.tool_setup(bsdtar=False, unar=False, force=True)
    except rarfile.RarCannotExec as error:
        raise RuntimeError("Установите unrar или 7-Zip / Install unrar or 7-Zip for RAR support") from error


def extract(src: Path, dest: Path, progress=idle):
    """Stream regular members only. No native extract-all, permission or link restoration."""
    israr = src.suffix.lower() == ".rar"
    if israr:
        rar_backend()
    dest.mkdir(parents=True, exist_ok=False)
    with rarfile.RarFile(src, errors="strict") if israr else zipfile.ZipFile(src) as archive:
        members = []
        seen = set()
        space = shutil.disk_usage(dest).free
        for entry in archive.infolist():
            parts = safe_parts(entry.filename if israr else entry.orig_filename)
            if israr:
                reject = entry.is_symlink() or getattr(entry, "file_redir", None)
            else:
                reject = (
                    stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG, stat.S_IFDIR)
                    or entry.external_attr & 0x400
                )
            if reject:
                raise ValueError("Unsafe link / Ссылка в архиве")
            if entry.is_dir():
                continue
            if not (pack_image(parts[-1]) or parts[-1].lower() == "addon.json"):
                continue
            path = dest.joinpath(*parts)
            if str(path).casefold() in seen:
                raise ValueError("Duplicate file / Повтор пути")
            seen.add(str(path).casefold())
            space -= entry.file_size
            if space < 0:
                raise OSError("Недостаточно места / Disk full")
            members.append((entry, path))
        for i, (entry, path) in enumerate(members):
            progress(i, len(members), path.name)
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.resolve().is_relative_to(dest.resolve()):
                raise ValueError("Invalid path")
            with archive.open(entry) as reader, path.open("xb") as writer:
                shutil.copyfileobj(reader, writer, 1024 * 1024)
                if writer.tell() != entry.file_size:
                    raise OSError(path.name)
    return dest
