from copy import deepcopy

from max_pump_sprite_studio.core.models import Asset, Project
from max_pump_sprite_studio.features.exporting.validator import Issue, validate
from max_pump_sprite_studio.features.porting.importer import ingest
from max_pump_sprite_studio.features.porting.repairs import apply_repairs, proposals
from max_pump_sprite_studio.features.porting.sprite_mapper import add_pair, auto_port


def test_auto_port_respects_pixel_and_frame_settings(tmp_path):
    p = Project()
    auto_port(p, tmp_path)
    assert not p.assets["run_1"].source and not p.assets["run_2"].source
    p.assets["pixel"] = Asset("static", enabled=False)
    auto_port(p, tmp_path)
    assert not p.assets["run_1"].source and not p.assets["run_2"].source
    p.assets["pixel"].enabled = True
    p.assets["run_1"].enabled = False
    p.assets["run_2"] = Asset("custom", edited=True)
    before = p.dump()
    assert auto_port(p, tmp_path).dump() == before


def test_repair_by_id_and_preserve_unselected(tmp_path, png):
    p = Project(token="CON!", name="My Hero", original_indices=True)
    p.addon["title"] = ""
    sid = ingest(p, tmp_path, png(tmp_path / "p.png"))
    e = add_pair(p, sid)
    e.index = 4
    e.portrait.t.flip_x = True
    e.portrait.t.crop[0] = 1
    e.portrait.edited = True
    p.groups["portrait"].update(scale=1.5, baseline=110, x=30, y=-22)
    p.assets["pixel"] = Asset(sid)
    p.assets["argue"] = Asset(sid, enabled=False)
    before = deepcopy(p)
    issues = validate(p, tmp_path)
    choices = proposals(p, issues)
    assert before == p
    assert any(issues[i].item == "emoji/4_m.png" for i in choices)
    apply_repairs(p, [r for r in choices.values() if r.key != "run_2"])
    assert p.token == "con_character" and p.addon["title"] == "My Hero FOR MAX-PUMP"
    assert p.numbers() == {e.id: 1} and e.index == 4
    assert e.portrait.t.flip_x and not any(e.portrait.t.crop)
    assert p.groups == before.groups and e.full == before.emotions[0].full
    assert p.assets["argue"].enabled and p.assets["dead"].effect == "cross"
    assert p.assets["run_1"].placeholder and not p.assets["run_2"].source
    result = validate(p, tmp_path)
    assert not any(i.level == "Error" or i.item == "emoji/1_m.png" for i in result)
    assert Issue("Warning", "Placeholder", "run_1") in result
    assert p.sources == before.sources


def test_manual_only_warnings():
    p = Project()
    issues = [
        Issue("Warning", k) for k in ("No emotions", "No alpha channel", "Target exists", "Placeholder")
    ]
    issues += [Issue("Warning", "Missing", "run_1"), Issue("Info", "Disabled", "greeting_new")]
    assert not proposals(p, issues)
