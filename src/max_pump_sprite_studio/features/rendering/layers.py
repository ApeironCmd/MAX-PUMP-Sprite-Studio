"""Copy-on-write RGBA layers. The game and galleries only see the composite PNG."""

from dataclasses import dataclass, replace

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from max_pump_sprite_studio.core.models import MAX, PIXEL, LayerInfo, Transform, uid
from max_pump_sprite_studio.features.rendering.render_engine import decode, render

BLEND_OPS = {
    "multiply": ImageChops.multiply,
    "screen": ImageChops.screen,
    "overlay": ImageChops.overlay,
    "darken": ImageChops.darker,
    "lighten": ImageChops.lighter,
}


@dataclass(frozen=True)
class Layer:
    image: Image.Image
    info: LayerInfo

    def pixels(self, image):
        return Layer(image, replace(self.info, key=""))

    def settings(self, **kwargs):
        return Layer(self.image, replace(self.info, **kwargs))


def composite(layers):
    out = Image.new("RGBA", layers[0].image.size)
    for layer in layers:
        info = layer.info
        if not info.visible or not info.opacity:
            continue
        top = layer.image
        if info.clip or info.opacity != 100 or info.blend != "normal":
            alpha = top.getchannel("A").point(lambda x: round(x * info.opacity / 100))
            rgb = top.convert("RGB")
            if info.blend != "normal":
                mixed = BLEND_OPS[info.blend](out.convert("RGB"), rgb)
                rgb = Image.composite(mixed, rgb, out.getchannel("A"))
            if info.clip:
                # Paint into the existing silhouette without changing edge opacity.
                clipped = Image.composite(rgb, out.convert("RGB"), alpha)
                clipped.putalpha(out.getchannel("A"))
                out = clipped
                continue
            rgb.putalpha(alpha)
            top = rgb
        out = Image.alpha_composite(out, top)
    return out


def load_layers(project, bank, key, eid="", blank=False):
    size = tuple(MAX["sizes"][key])
    if blank:
        return [Layer(Image.new("RGBA", size), LayerInfo("", key))]
    a = project.asset(key, eid)
    stack = project.stacks.get(a.source)
    # Pixel scenes always edit the final 128px grid. New placement bakes a new snapshot.
    if stack and not a.link and (key not in PIXEL or a.t == Transform()):
        layers = []
        for info in stack:
            path = bank / info.key
            im = decode(path, path.stat().st_mtime_ns)[0]
            if layers and im.size != layers[0].image.size:
                raise ValueError("Layer dimensions differ / Размеры слоёв различаются")
            if im.width * im.height * len(stack) > 128_000_000:
                raise ValueError("Layer memory limit / Превышен лимит памяти слоёв")
            layers.append(Layer(im, info))
        if key not in PIXEL or layers[0].image.size == size:
            return layers
    if not (a.source or a.link):
        im = Image.new("RGBA", size)
    elif key in PIXEL or a.link:
        im = render(project, bank, key if key in PIXEL else a.link).image
    else:
        path = bank / a.source
        im = decode(path, path.stat().st_mtime_ns)[0]
    return [Layer(im, LayerInfo("", key))]


def store_layers(project, bank, layers, label):
    image = composite(layers)
    if not image.getbbox():
        raise ValueError("Empty canvas / Пустой холст")
    stack = []
    for layer in layers:
        info = layer.info
        if not info.key:
            info = replace(info, key=uid())
            layer.image.save(bank / info.key, format="PNG")
        stack.append(info)
    sid = uid()
    image.save(bank / sid, format="PNG")
    project.sources[sid] = label
    project.stacks[sid] = stack
    project.version = 2
    return sid


def bounds(start, end):
    x, y = start
    u, v = end
    return min(x, u), min(y, v), max(x, u) + 1, max(y, v) + 1


def move(image, dx, dy, box=None):
    if box is None:
        out = Image.new("RGBA", image.size)
        out.paste(image, (dx, dy))
    else:
        out = image.copy()
        out.paste((0, 0, 0, 0), box)
        out.alpha_composite(image.crop(box), (box[0] + dx, box[1] + dy))
    return out


def draw_mark(im, kind, start, end, color, width, filled=False, mirror=False):
    draw = ImageDraw.Draw(im)
    if mirror:
        draw_mark(
            im,
            kind,
            (im.width - 1 - start[0], start[1]),
            (im.width - 1 - end[0], end[1]),
            color,
            width,
            filled,
        )
    if kind in ("rectangle", "ellipse"):
        x, y, u, v = bounds(start, end)
        getattr(draw, kind)(
            (x, y, u - 1, v - 1), fill=color if filled else None, outline=color, width=width
        )
    else:
        ink = (0, 0, 0, 0) if kind == "eraser" else color
        draw.line([start, end], fill=ink, width=width)
        if width > 1:
            for x, y in (start, end):
                left, top = x - width // 2, y - width // 2
                draw.ellipse((left, top, left + width - 1, top + width - 1), fill=ink)


def soft_stroke(im, start, end, color, width, mirror):
    from math import ceil, dist

    steps = max(1, ceil(dist(start, end) / max(1, width / 5)))
    dab = Image.new("RGBA", (width, width), color)
    dab.putalpha(
        Image.radial_gradient("L").resize(dab.size).point(lambda x: round((1 - x / 255) ** 2 * color[3]))
    )
    for i in range(1, steps + 1):
        x, y = (round(a + (b - a) * i / steps) for a, b in zip(start, end))
        im.alpha_composite(dab, (x - width // 2, y - width // 2))
        if mirror:
            im.alpha_composite(dab, (im.width - 1 - x - width // 2, y - width // 2))


def color_mask(im, sample, tolerance):
    diff = ImageChops.difference(im, Image.new("RGBA", im.size, sample))
    r, g, b, a = diff.split()
    worst = ImageChops.lighter(ImageChops.lighter(r, g), ImageChops.lighter(b, a))
    return worst.point(lambda x: 255 if x <= tolerance else 0)


def adjust(im, brightness=100, contrast=100, saturation=100, blur=0, invert=False):
    rgb = im.convert("RGB")
    for factor, op in [
        (brightness, ImageEnhance.Brightness),
        (contrast, ImageEnhance.Contrast),
        (saturation, ImageEnhance.Color),
    ]:
        if factor != 100:
            rgb = op(rgb).enhance(factor / 100)
    if invert:
        rgb = ImageOps.invert(rgb)
    rgb.putalpha(im.getchannel("A"))
    if blur:
        return rgb.convert("RGBa").filter(ImageFilter.GaussianBlur(blur)).convert("RGBA")
    return rgb


def fit_layer(im, size, pixel):
    resample = Image.Resampling.NEAREST if pixel else Image.Resampling.LANCZOS
    im = ImageOps.contain(im, size, resample)
    out = Image.new("RGBA", size)
    out.paste(im, ((size[0] - im.width) // 2, (size[1] - im.height) // 2))
    return out


def sheet_cells(image, columns, rows, first, count):
    if image.width % columns or image.height % rows or first < 0 or first + count > columns * rows:
        raise ValueError("Check cell count and image size / Проверьте число ячеек и размер листа")
    w, h = image.width // columns, image.height // rows
    for i in range(first, first + count):
        y, x = divmod(i, columns)
        yield image.crop((x * w, y * h, (x + 1) * w, (y + 1) * h))
