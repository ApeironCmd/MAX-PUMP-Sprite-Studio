from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageOps

from max_pump_sprite_studio.core.models import MAX, PARTS, PIXEL, Project, group_defaults


@dataclass
class Result:
    image: Image.Image
    clipped: bool
    rect: tuple[int, int, int, int]
    box: tuple | None
    opaque_source: bool = False


@lru_cache(maxsize=4)
def decode(path: Path, mtime: int):
    with Image.open(path) as src:
        if src.format != "PNG":
            raise ValueError("Expected PNG")
        return src.convert("RGBA"), "A" not in src.getbands() and "transparency" not in src.info


def silhouette(im):
    out = Image.new("RGBA", im.size, "white")
    out.putalpha(im.getchannel("A"))
    return out


def voting(im, c):
    overlay = Image.new("RGBA", im.size)
    factor = im.width / 88
    x, y = [round((44 + c[k]) * factor) for k in ("x", "y")]
    radius = round(c["span"] * factor)
    draw = ImageDraw.Draw(overlay)
    for sign in (-1, 1):
        draw.line(
            (x - radius, y - sign * radius, x + radius, y + sign * radius),
            ImageColor.getrgb(c["color"])[:3] + (c["opacity"],),
            max(1, round(c["width"] * factor)),
        )
    return Image.alpha_composite(im, overlay)


def render(p: Project, bank: Path, k: str, eid="") -> Result:
    a = p.asset(k, eid)
    pixel = k in PIXEL
    nearest = Image.Resampling.NEAREST
    t = a.t
    if a.link:
        if MAX["links"].get(k) != a.link:
            raise ValueError("Invalid link")
        im = render(p, bank, a.link).image
        opaque = False
    else:
        if a.source not in p.sources:
            raise ValueError("Нет исходника / Missing source")
        path = bank / a.source
        im, opaque = decode(path, path.stat().st_mtime_ns)
    W, H = MAX["sizes"][k]
    clipped = False
    if any(t.crop):
        left_edge, u, r, b = t.crop
        if min(t.crop) < 0 or left_edge + r >= im.width or u + b >= im.height:
            raise ValueError("Кадрирование / Crop")
        bounds = (left_edge, u, im.width - r, im.height - b)
        box = im.getbbox()
        clipped = bool(box and any((v - w) * s > 0 for v, w, s in zip(box, bounds, (-1, -1, 1, 1))))
        im = im.crop(bounds)
    if t.flip_x:
        im = ImageOps.mirror(im)
    if t.flip_y:
        im = ImageOps.flip(im)
    if t.angle % 360:
        im = im.rotate(-t.angle, nearest if pixel else Image.Resampling.BICUBIC, expand=True)
    w, h = im.size
    g = p.groups[k] if k in PARTS else group_defaults()
    mode = t.mode
    ratio = (max if mode == "fill" else min)(W / w, H / h)
    if mode == "frame":
        ratio = H / (h * MAX["framing"].get(k, 0.32))
    if mode == "actual":
        ratio = 1
    scale = ratio * t.scale * g["scale"]
    if scale <= 0:
        raise ValueError("Scale")
    sw, sh = max(1, round(w * scale)), max(1, round(h * scale))
    x = (W - sw) * g["anchor"] / 100
    y = (H - sh) * 0.5
    if mode == "bottom":
        y = H - sh
    if mode == "frame":
        y = -sh * (g["top"] if k == "portrait" else p.frame_top) / 100
    if t.align_x == "left":
        x = 0
    if t.align_x == "right":
        x = W - sw
    if t.align_y == "middle":
        y = (H - sh) * 0.5
    if t.align_y == "top":
        y = 0
    if t.align_y == "bottom":
        y = H - sh
    x = round(x + g["x"] + t.x)
    y = round(y + g["y"] + t.y + H * (g["baseline"] - 100) / 100)
    box = im.getbbox()
    if box:
        left_edge, u, r, b = box
        clipped |= (
            x + left_edge * sw / w < -0.5
            or y + u * sh / h < -0.5
            or x + r * sw / w > W + 0.5
            or y + b * sh / h > H + 0.5
        )
    # Resample just the visible source interval. Avoid allocating huge zoomed canvases.
    left, top, right, bottom = max(0, x), max(0, y), min(W, x + sw), min(H, y + sh)
    out = Image.new("RGBA", (W, H))
    if left < right and top < bottom:
        if (w, h) == (sw, sh):
            out.paste(im, (x, y))
        else:
            region = ((left - x) * w / sw, (top - y) * h / sh, (right - x) * w / sw, (bottom - y) * h / sh)
            part = im.resize(
                (right - left, bottom - top), nearest if pixel else Image.Resampling.LANCZOS, box=region
            )
            out.paste(part, (left, top))
    if a.effect == "white":
        out = silhouette(out)
    if a.effect == "cross":
        out = voting(out, p.cross)
    return Result(out, clipped, (x, y, sw, sh), out.getbbox(), opaque)
