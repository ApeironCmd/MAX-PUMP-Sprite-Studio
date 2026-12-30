import re
from copy import deepcopy
from pathlib import Path

from PIL import Image

from max_pump_sprite_studio.core.models import MAX, SH, Asset, Emotion, Project, Transform
from max_pump_sprite_studio.infrastructure.storage.archive_loader import idle


def mapped(key, sid, topreset=True):
    return Asset(
        sid,
        generated=True,
        review=key in SH["review"],
        t=Transform(mode=SH["presets"].get(key, "fit") if topreset else "fit"),
    )


def add_pair(p: Project, sid: str):
    n = max((e.index for e in p.emotions), default=0) + 1
    e = Emotion(n, p.sources[sid].split("/")[-1], mapped("full", sid), mapped("portrait", sid))
    p.emotions.append(e)
    if not p.main:
        p.main = e.id
    return e


def choose_main(p, eid, force=False):
    p.main = eid
    e = p.emotion(eid)
    for k in SH["from_main"]:
        a = p.assets[k]
        if force or (a.enabled and not a.edited and (a.generated or not a.source)):
            p.assets[k] = mapped(k, e.full.source if e else "")


def dead_asset(sid):
    a = mapped("dead", sid)
    a.t.mode = "frame"
    a.effect = "cross"
    a.edited = True
    return a


def link_asset(key):
    return Asset(link=MAX["links"][key], effect="cross" if key == "select" else "white", generated=True)


def shinri_sources(p):
    lookup = {label.lower(): sid for sid, label in p.sources.items()}
    if p.kind != "Shinri Trial":
        return {}, {k: lookup.get(file) for k, file in SH["mapping"].items()}

    portraits = {
        int(match[1]): sid
        for label, sid in lookup.items()
        if (match := re.match(SH["portrait_pattern"], label))
    }

    def source(file):
        stem = Path(file).stem
        return lookup.get(stem + ".png") or lookup.get(stem + ".vtf")

    assignments = {k: source(file) for k, file in SH["mapping"].items()}
    legacy = bool(portraits) or any(
        name.endswith(".vtf") or name in ("ct_argue.png", "sprite_white.png") for name in lookup
    )
    if legacy:
        for k, file in SH["legacy_mapping"].items():
            if not assignments.get(k):
                assignments[k] = source(file)
    return portraits, assignments


def auto_port(p, bank, overwrite=False, progress=idle):
    # Native packs and demos have independent, finished portraits.
    native = p.kind in ("MAX-PUMP", "Demo")
    overwrite = overwrite and not native

    def writable(a):
        return overwrite or (a.enabled and not (a.edited or a.source or a.link))

    portraits, assignments = shinri_sources(p)
    for i, e in enumerate(p.emotions):
        progress(i, len(p.emotions), e.name)
        if not native and not e.full.edited:
            e.full = mapped("full", e.full.source)
        if writable(e.portrait) and e.full.source:
            if e.index in portraits:
                # The icon is already a close-up. Fit it without cropping the face again.
                e.portrait = Asset(portraits[e.index])
            else:
                e.portrait = mapped("portrait", e.full.source)
    if not native and (overwrite or not p.framed):
        tops = []
        for i, e in enumerate(p.emotions):
            progress(i, len(p.emotions), e.name)
            if not e.full.source:
                continue
            try:
                with Image.open(bank / e.full.source) as im:
                    box = im.convert("RGBA").getbbox()
                    if box:
                        tops.append(box[1] / im.height)
            except (OSError, ValueError):
                pass
        if tops:
            p.groups["portrait"]["top"] = round(max(0, min(tops) * 100 - 0.8), 2)
            p.frame_top = p.groups["portrait"]["top"]
            p.framed = True
    if p.main:
        choose_main(p, p.main, overwrite)
    for k, sid in assignments.items():
        asset = p.assets[k]
        replace_placeholder = asset.enabled and asset.placeholder and not asset.edited
        from_main = k in SH["from_main"] and asset.enabled and asset.generated and not asset.edited
        if sid and (writable(asset) or replace_placeholder or from_main):
            p.assets[k] = Asset(sid) if k in ("logo", "white") else mapped(k, sid)
    placeholders(p, automatic=True)
    for k, target in MAX["links"].items():
        if not assignments.get(k) and writable(p.assets[k]) and p.assets[target].source:
            p.assets[k] = link_asset(k)
    return p


def placeholders(p, keys=("run_1", "run_2"), *, automatic=False):
    pixel = p.assets["pixel"]
    if not pixel.source or (automatic and not pixel.enabled):
        return
    for k in keys:
        frame = p.assets[k]
        if frame.source or frame.link or (automatic and (not frame.enabled or frame.edited)):
            continue
        placeholder = deepcopy(pixel)
        placeholder.enabled = placeholder.placeholder = True
        placeholder.edited = False
        p.assets[k] = placeholder
