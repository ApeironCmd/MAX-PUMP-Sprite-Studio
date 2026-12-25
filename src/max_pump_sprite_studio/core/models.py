from __future__ import annotations

import json
import re
import unicodedata
import uuid
from dataclasses import asdict, dataclass, field

from max_pump_sprite_studio.config import profile
from max_pump_sprite_studio.core.exceptions import ProjectFormatError

MAX = profile("max_pump")
SH = profile("shinri_trial")
PARTS = MAX["parts"]
SPECIAL = [k for items in MAX["groups"].values() for k in items]
PIXEL = MAX["groups"]["Pixel scenes"]


def uid():
    return uuid.uuid4().hex


def token_for(name):
    ru = dict(
        zip(
            "абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
            [
                "a",
                "b",
                "v",
                "g",
                "d",
                "e",
                "yo",
                "zh",
                "z",
                "i",
                "y",
                "k",
                "l",
                "m",
                "n",
                "o",
                "p",
                "r",
                "s",
                "t",
                "u",
                "f",
                "kh",
                "ts",
                "ch",
                "sh",
                "shch",
                "_",
                "y",
                "_",
                "e",
                "yu",
                "ya",
            ],
        )
    )
    s = "".join(ru.get(c, c) for c in name.lower())
    return re.sub("[^a-z0-9]+", "_", unicodedata.normalize("NFKD", s)).strip("_") or "character"


def group_defaults():
    return {"scale": 1.0, "x": 0, "y": 0, "anchor": 50, "baseline": 100, "top": 6}


@dataclass
class Transform:
    mode: str = "fit"
    scale: float = 1.0
    x: int = 0
    y: int = 0
    angle: float = 0.0
    flip_x: bool = False
    flip_y: bool = False
    crop: list[int] = field(default_factory=lambda: [0, 0, 0, 0])
    align_x: str = "center"
    align_y: str = "center"


@dataclass
class Asset:
    source: str = ""
    link: str = ""
    enabled: bool = True
    edited: bool = False
    placeholder: bool = False
    review: bool = False
    generated: bool = False
    effect: str = ""
    t: Transform = field(default_factory=Transform)

    @classmethod
    def load(cls, d):
        return cls(**{**d, "t": Transform(**d["t"])})

    def status(self, key):
        if not self.enabled:
            return "Disabled"
        if not (self.link or self.source):
            return "Optional" if key in MAX["optional"] else "Missing"
        if self.placeholder:
            return "Placeholder"
        if self.edited:
            return "Manually edited"
        if self.review:
            return "Needs review"
        if self.generated or self.effect or self.link:
            return "Generated"
        return "Ready"


@dataclass
class Emotion:
    index: int
    name: str
    full: Asset = field(default_factory=Asset)
    portrait: Asset = field(default_factory=Asset)
    id: str = field(default_factory=uid)
    enabled: bool = True

    @classmethod
    def load(cls, d):
        return cls(**{**d, **{k: Asset.load(d[k]) for k in PARTS}})


@dataclass
class LayerInfo:
    key: str
    name: str
    visible: bool = True
    opacity: int = 100
    blend: str = "normal"
    locked: bool = False
    clip: bool = False


BLENDS = ("normal", "multiply", "screen", "overlay", "darken", "lighten")
MAX_LAYERS = 48


@dataclass
class Project:
    name: str = "Character"
    token: str = "character"
    addon: dict = field(default_factory=lambda: MAX["addon"].copy())
    sources: dict[str, str] = field(default_factory=dict)
    emotions: list[Emotion] = field(default_factory=list)
    main: str = ""
    assets: dict[str, Asset] = field(default_factory=lambda: {k: Asset() for k in SPECIAL})
    groups: dict = field(default_factory=lambda: {k: group_defaults() for k in PARTS})
    cross: dict = field(default_factory=lambda: MAX["cross"].copy())
    original_indices: bool = False
    framed: bool = False
    frame_top: float = 6.0
    kind: str = "New"
    version: int = 1
    stacks: dict[str, list[LayerInfo]] = field(default_factory=dict)

    def layer_files(self):
        return dict.fromkeys(layer.key for stack in self.stacks.values() for layer in stack)

    def __post_init__(self):
        if not self.addon.get("title"):
            self.addon["title"] = self.name + " FOR MAX-PUMP"

    def emotion(self, eid):
        return next((e for e in self.emotions if e.id == eid), None)

    def asset(self, k, eid="") -> Asset:
        if k in PARTS:
            return getattr(self.emotion(eid or self.main), k)
        return self.assets[k]

    def numbers(self):
        return {
            e.id: e.index if self.original_indices else n
            for n, e in enumerate((e for e in self.emotions if e.enabled), 1)
        }

    def outputs(self):
        numbers = self.numbers()
        for e in self.emotions:
            if e.enabled:
                for k, template in PARTS.items():
                    yield MAX["emoji"] + "/" + template.format(n=numbers[e.id]), k, e.id, getattr(e, k)
        for k in SPECIAL:
            a = self.assets[k]
            if a.enabled and (a.link or a.source):
                yield k + ".png", k, "", a

    def dump(self):
        data = asdict(self)
        if not self.stacks:
            del data["stacks"]
        return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))

    @classmethod
    def load(cls, s):
        d = json.loads(s)
        if d["version"] not in (1, 2):
            raise ProjectFormatError("Unsupported .mpsproject version")
        if "stacks" in d:
            if d["version"] != 2 or not isinstance(d["stacks"], dict):
                raise ValueError("Invalid layer schema")
            for sid, stack in d["stacks"].items():
                if (
                    sid not in d["sources"]
                    or not isinstance(stack, list)
                    or not 1 <= len(stack) <= MAX_LAYERS
                ):
                    raise ValueError("Invalid layer stack")
                for i, record in enumerate(stack):
                    layer = LayerInfo(**record)
                    if (
                        not re.fullmatch("[0-9a-f]{32}", layer.key)
                        or layer.key in d["sources"]
                        or not isinstance(layer.name, str)
                        or len(layer.name) > 128
                        or type(layer.visible) is not bool
                        or type(layer.locked) is not bool
                        or type(layer.clip) is not bool
                        or type(layer.opacity) is not int
                        or not 0 <= layer.opacity <= 100
                        or layer.blend not in BLENDS
                    ):
                        raise ValueError("Invalid layer")
                    stack[i] = layer
        d["assets"] = {k: Asset.load(d["assets"][k]) for k in SPECIAL}
        d["emotions"] = [Emotion.load(e) for e in d["emotions"]]
        d.setdefault("frame_top", d["groups"]["portrait"]["top"])
        metadata = d["addon"].copy()
        p = cls(**d)
        if any(
            not re.fullmatch("[0-9a-f]{32}", sid) or not isinstance(label, str)
            for sid, label in p.sources.items()
        ):
            raise ValueError("Invalid source")
        if len({e.id for e in p.emotions}) != len(p.emotions) or (p.emotions and not p.emotion(p.main)):
            raise ValueError("Invalid emotion ID")
        for e in p.emotions:
            if type(e.index) is not int or not re.fullmatch("[0-9a-f]{32}", e.id):
                raise ValueError("Invalid index")
        for k in PARTS:
            if p.groups[k].keys() != group_defaults().keys():
                raise ValueError("Invalid group")
        for k, a in list(p.assets.items()) + [(k, getattr(e, k)) for e in p.emotions for k in PARTS]:
            if a.link and MAX["links"].get(k) != a.link:
                raise ValueError("Invalid link")
            if a.source and a.source not in p.sources:
                raise ValueError("Invalid source")
        import math

        def number(x):
            return type(x) in (float, int) and math.isfinite(x)

        if not all(
            isinstance(s, str)
            for s in (
                p.token,
                p.name,
                p.kind,
                p.addon["title"],
                p.addon["type"],
                *[e.name for e in p.emotions],
            )
        ):
            raise ValueError("Invalid name")
        for key in ("tags", "ignore"):
            if not isinstance(p.addon[key], list) or not all(isinstance(s, str) for s in p.addon[key]):
                raise ValueError("Invalid metadata")
        if not number(p.frame_top) or not all(number(v) for key in PARTS for v in p.groups[key].values()):
            raise ValueError("Invalid group")
        for key in MAX["cross"]:
            if key == "color":
                if not re.fullmatch("#[a-fA-F0-9]{6}", p.cross[key]):
                    raise ValueError("Invalid color")
            elif type(p.cross[key]) is not int or abs(p.cross[key]) > 255:
                raise ValueError("Invalid cross")
        for a in list(p.assets.values()) + [getattr(e, k) for e in p.emotions for k in PARTS]:
            t = a.t
            if (
                t.mode not in ["fit", "fill", "frame", "bottom", "actual"]
                or len(t.crop) != 4
                or not all(number(v) for v in [t.scale, t.x, t.y, t.angle, *t.crop])
            ):
                raise ValueError("Invalid transform")
        p.addon = metadata
        return p
