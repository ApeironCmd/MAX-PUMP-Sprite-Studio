"""Read a static Source texture at full resolution, without an external converter."""

import os
from struct import unpack_from

from PIL import Image

# VTF image format -> Pillow BC decoder and bytes per 4×4 block.
_BLOCK = {13: (1, 8), 14: (2, 16), 15: (3, 16), 20: (1, 8)}
_RAW = {0: "RGBA", 1: "ABGR", 2: "RGB", 3: "BGR", 11: "ARGB", 12: "BGRA", 16: "BGRX"}


def _size(fmt, w, h):
    if fmt in _BLOCK:
        return ((w + 3) // 4) * ((h + 3) // 4) * _BLOCK[fmt][1]
    if fmt in _RAW:
        return w * h * len(_RAW[fmt])
    raise ValueError(f"Unsupported image format / Неизвестный формат текстуры {fmt}")


def _read(stream, length):
    data = stream.read(length)
    if len(data) != length:
        raise ValueError("Truncated texture / Неполная текстура")
    return data


def _decode(stream):
    header = _read(stream, 64)
    magic, major, minor, start, w, h, flags, frames = unpack_from("<4sIIIHHIH", header)
    if magic != b"VTF\0" or major != 7 or minor > 5 or start < 64:
        raise ValueError("Invalid or unsupported VTF header / Проверьте заголовок и версию VTF")
    fmt, levels, thumb, tw, th = unpack_from("<iBiBB", header, 52)
    if not (w and h and w * h <= 4096**2 and 1 <= levels <= max(w, h).bit_length()):
        raise ValueError("Invalid size or mip count / Проверьте размер и уровни детализации")
    depth = 1
    if minor >= 2:
        if start < 80:
            raise ValueError("Invalid header size / Неверный размер заголовка")
        header += _read(stream, 16)
        depth = unpack_from("<H", header, 63)[0]
    if frames != 1 or flags & 0x4000 or depth > 1:
        raise ValueError("Expected a static 2D texture / Нужна статичная двумерная текстура")

    if minor >= 3:
        count = unpack_from("<I", header, 68)[0]
        if count > 32 or start < 80 + count * 8:
            raise ValueError("Invalid resource table / Неверная таблица ресурсов")
        for _ in range(count):
            tag, offset = unpack_from("<II", _read(stream, 8))
            if tag == 0x30 and offset >= start:
                start = offset
                break
        else:
            raise ValueError("Missing image resource / Не найдена основная текстура")
    elif tw and th:
        start += _size(thumb, tw, th)

    # Smaller mipmaps precede the full image. Other resources may follow it.
    start += sum(_size(fmt, max(1, w >> i), max(1, h >> i)) for i in range(1, levels))
    length = _size(fmt, w, h)
    if start + length > os.fstat(stream.fileno()).st_size:
        raise ValueError("Truncated texture / Неполная текстура")
    stream.seek(start)
    data = _read(stream, length)
    if fmt in _BLOCK:
        return Image.frombytes("RGBA", (w, h), data, "bcn", _BLOCK[fmt][0])
    mode = _RAW[fmt]
    if "A" in mode:
        return Image.frombytes("RGBA", (w, h), data, "raw", mode)
    return Image.frombytes("RGB", (w, h), data, "raw", mode).convert("RGBA")


def open_vtf(path):
    try:
        with path.open("rb") as stream:
            return _decode(stream)
    except ValueError as exc:
        raise ValueError(f"{path.name} · {exc}") from exc
