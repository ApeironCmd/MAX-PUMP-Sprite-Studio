"""Plan opt-in changes against a validation snapshot, using stable emotion IDs."""

from copy import deepcopy
from dataclasses import dataclass

from max_pump_sprite_studio.core.models import MAX, PARTS, Transform, group_defaults, token_for
from max_pump_sprite_studio.features.porting.sprite_mapper import dead_asset
from max_pump_sprite_studio.infrastructure.storage.archive_loader import component


@dataclass(frozen=True)
class Repair:
    action: str
    key: str = ""
    eid: str = ""
    value: str = ""


def proposals(p, issues):
    """Map report rows to optional repairs. Unresolved warnings stay visible."""
    outputs = {name: (key, eid) for name, key, eid, _ in p.outputs()}
    main = p.emotion(p.main)
    choices = {}
    for i, issue in enumerate(issues):
        if issue.level != "Warning":
            continue
        key = issue.item
        asset = p.assets.get(key)
        match issue.message:
            case "Recommended token":
                token = token_for(p.token or p.name)
                try:
                    component(token)
                except ValueError:
                    token += "_character"
                choices[i] = Repair("Normalize token", value=token)
            case "Empty title":
                choices[i] = Repair("Set title", value=(p.name.strip() or "Character") + " FOR MAX-PUMP")
            case "Index gaps" if p.original_indices:
                choices[i] = Repair("Renumber enabled emotions from 1")
            case "No emotions" if main and main.full.source and main.portrait.source:
                choices[i] = Repair("Enable main emotion", eid=main.id, value=main.name)
            case "Disabled" if asset and (asset.source or asset.link):
                choices[i] = Repair("Include in export", key)
            case "Missing" if key == "dead" and main and main.full.source:
                choices[i] = Repair("Create from main pose with a cross", key)
            case "Missing" if key in ("run_1", "run_2") and p.assets["pixel"].source:
                choices[i] = Repair("Copy pixel.png as a static placeholder", key)
            case "Clipped pixels" if key in outputs:
                part, eid = outputs[key]
                choices[i] = Repair("Fit entire image and reset crop and position", part, eid)
    return choices


def apply_repairs(p, choices):
    # Resolve filenames before the plan is built. Renumbering must not retarget a crop.
    for fix in choices:
        k = fix.key
        match fix.action:
            case "Normalize token":
                p.token = fix.value
            case "Set title":
                p.addon["title"] = fix.value
            case "Renumber enabled emotions from 1":
                p.original_indices = False
            case "Enable main emotion":
                p.emotion(fix.eid).enabled = True
            case "Include in export":
                p.assets[k].enabled = True
            case "Create from main pose with a cross":
                p.assets[k] = dead_asset(p.emotion(p.main).full.source)
            case "Copy pixel.png as a static placeholder":
                a = deepcopy(p.assets["pixel"])
                a.enabled = a.placeholder = True
                p.assets[k] = a
            case "Fit entire image and reset crop and position":
                a = p.asset(k, fix.eid)
                g = p.groups[k] if k in PARTS else group_defaults()
                # Compensate for shared group offsets without moving other poses.
                a.t = Transform(
                    angle=a.t.angle,
                    flip_x=a.t.flip_x,
                    flip_y=a.t.flip_y,
                    scale=1 / g["scale"],
                    x=-round(g["x"]),
                    y=-round(g["y"] + MAX["sizes"][k][1] * (g["baseline"] - 100) / 100),
                )
                a.edited = True
            case _:
                raise ValueError(fix.action)
