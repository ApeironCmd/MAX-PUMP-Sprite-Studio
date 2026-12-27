import re
from dataclasses import dataclass
from pathlib import Path

from PIL import Image
from PIL.PngImagePlugin import PngInfo

from max_pump_sprite_studio.core.models import MAX, PARTS, Project
from max_pump_sprite_studio.features.rendering.render_engine import render
from max_pump_sprite_studio.infrastructure.storage.archive_loader import component, idle, linked


@dataclass
class Issue:
    level: str
    message: str
    item: str = ""


def structure(p: Project, target: Path | None = None):
    issues = []

    def add(*args):
        issues.append(Issue(*args))

    try:
        component(p.token)
    except ValueError:
        add("Error", "Invalid token", p.token)
    if not re.fullmatch("[a-z0-9_]+", p.token):
        add("Warning", "Recommended token", p.token)
    if not p.addon.get("title", "").strip():
        add("Warning", "Empty title")
    if target and (linked(target) or target.exists()):
        add("Warning", "Target exists", str(target))
    nums = sorted(p.numbers().values())
    if not nums:
        add("Warning", "No emotions")
    if nums and (nums[0] < 1 or len(nums) != len(set(nums))):
        add("Error", "Invalid or duplicate index")
    if nums != list(range(1, len(nums) + 1)):
        add("Warning", "Index gaps")
    for e in p.emotions:
        if e.enabled:
            for k in PARTS:
                if not getattr(e, k).source:
                    add("Error", "Incomplete pair", f"{e.name} / {k}")
    for k, a in p.assets.items():
        if not a.enabled or not (a.source or a.link):
            add(
                "Info" if k in MAX["optional"] else "Warning", "Disabled" if not a.enabled else "Missing", k
            )
        elif a.placeholder:
            add("Warning", "Placeholder", k)
    return issues


def trial_bounds(image):
    mask = image.getchannel("A").point([0] * 16 + [255] * 240)
    return mask.getbbox()


def trial_metadata(image):
    """Keep the first chunk after IHDR readable without decoding the sprite on the server."""
    bounds = trial_bounds(image) or (0, 0, 0, 0)
    info = PngInfo()
    info.add_text("MAX-PUMP-Trial", "1 " + " ".join(map(str, bounds)))
    return info


def verify_png(path, size):
    with Image.open(path) as im:
        im.load()
        if im.format != "PNG" or im.mode != "RGBA" or im.size != tuple(size) or not im.getbbox():
            raise ValueError("Invalid PNG / Некорректный PNG")


def validate(p, bank, progress=idle, out=None, target=None, *, trial_boxes=None):
    issues = structure(p, target)
    outputs = list(p.outputs())
    if not outputs:
        issues.append(Issue("Error", "Empty pack"))
    if any(v.level == "Error" for v in issues):
        return issues
    for i, (name, k, eid, a) in enumerate(outputs):
        progress(i, len(outputs), name)
        if not (re.fullmatch(MAX["pattern"], Path(name).name) if k in PARTS else name == k + ".png"):
            issues.append(Issue("Error", "Invalid name", name))
            continue
        try:
            result = render(p, bank, k, eid)
            if not result.box or result.image.size != tuple(MAX["sizes"][k]) or result.image.mode != "RGBA":
                issues.append(Issue("Error", "Empty or invalid canvas", name))
                continue
            if result.opaque_source:
                issues.append(Issue("Warning", "No alpha channel", name))
            if result.clipped:
                issues.append(Issue("Warning", "Clipped pixels", name))
            if a.review and not a.edited:
                issues.append(Issue("Info", "Needs review", name))
            if trial_boxes is not None and k == "full":
                trial_boxes.append(trial_bounds(result.image))
            if out:
                path = out / name
                path.parent.mkdir(parents=True, exist_ok=True)
                metadata = trial_metadata(result.image) if k == "full" else None
                result.image.save(path, compress_level=3, pnginfo=metadata)
                verify_png(path, MAX["sizes"][k])
        except (
            OSError,
            ValueError,
            TypeError,
            OverflowError,
            Image.DecompressionBombError,
            SyntaxError,
        ) as error:
            issues.append(Issue("Error", str(error), name))
    issues.append(Issue("Info", "Images", str(len(outputs))))
    return issues
