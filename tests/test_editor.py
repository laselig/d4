import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app import state as st
from app.main import DATA, app

client = TestClient(app)


def post(path, state, **fields):
    return client.post(path, data={"b": st.encode(state), **fields})


def patch_of(resp):
    return json.loads(resp.headers["HX-Trigger"])["slotUpdate"]


def empty():
    return {"v": 1, "cls": "sorcerer", "slots": {}}


def apply_patch(state, resp):
    d = patch_of(resp)
    if d["patch"] is None:
        state["slots"].pop(d["slot_id"], None)
    else:
        state["slots"][d["slot_id"]] = d["patch"]
    for sid in d["clear"]:
        state["slots"].pop(sid, None)
    return state


def test_entry_screens():
    r = post("/editor/helm", empty())
    assert r.status_code == 200 and "Crafted" in r.text and "Unique / Mythic" in r.text
    configured = {"v": 1, "cls": "sorcerer", "slots": {
        "helm": {"kind": "unique", "unique_id": "Helm_Unique_Generic_002", "temper": None}}}
    r = post("/editor/helm", configured)
    assert "Harlequin Crest" in r.text and "sum-card" in r.text


def test_unique_flow_three_clicks():
    state = empty()
    r = post("/editor/helm", state)                       # click 1: tile
    assert "Unique / Mythic" in r.text
    r = post("/editor/helm/uniques", state)               # click 2: kind
    assert "MYTHIC" in r.text                             # mythics badged in grid
    assert r.text.index("Harlequin") < r.text.index("Godslayer")  # mythics sorted first
    r = post("/editor/helm/set-unique", state, unique_id="Helm_Unique_Generic_003")  # click 3
    assert r.status_code == 200
    state = apply_patch(state, r)
    assert state["slots"]["helm"]["unique_id"] == "Helm_Unique_Generic_003"
    assert "Godslayer Crown" in r.text


def test_crafted_flow_auto_advance():
    state = empty()
    post("/editor/gloves", state)
    r = post("/editor/gloves/affixes", state)
    assert "Pick affix 1 of 4" in r.text
    state = apply_patch(state, r)
    pool = DATA.pools("sorcerer", "gloves")["rollable"]
    for i, affix in enumerate(pool[:4]):
        r = post("/editor/gloves/set-affix", state, affix_id=affix)
        assert r.status_code == 200, r.text
        state = apply_patch(state, r)
    assert len(state["slots"]["gloves"]["affixes"]) == 4
    assert "temper manual" in r.text                      # auto-advanced to S3a
    cat = DATA.pools("sorcerer", "gloves")["tempers"][0]
    r = post(f"/editor/gloves/tempers/{cat}", state)
    affix_id = DATA.tempers[cat]["affixes"][0]["id"]
    r = post("/editor/gloves/set-temper", state, cat_id=cat, affix_id=affix_id)
    state = apply_patch(state, r)
    assert state["slots"]["gloves"]["temper"]["affix_id"] == affix_id
    # crafted with no aspect -> auto-advanced to S4
    assert "aspect" in r.text.lower()
    aspect = DATA.pools("sorcerer", "gloves")["aspects"][0]
    r = post("/editor/gloves/set-aspect", state, aspect_id=aspect)
    state = apply_patch(state, r)
    assert state["slots"]["gloves"]["aspect_id"] == aspect
    assert "sum-card" in r.text


def test_legality_enforced():
    state = empty()
    r = post("/editor/helm/set-unique", state, unique_id="Gloves_Unique_Generic_003")
    assert r.status_code == 422
    r = post("/editor/gloves/set-affix", state, affix_id="Movement_Speed")  # boots/amulet affix
    assert r.status_code == 422
    state["slots"]["gloves"] = {"kind": "crafted", "affixes": ["AttackSpeed"], "temper": None, "aspect_id": None}
    r = post("/editor/gloves/set-affix", state, affix_id="AttackSpeed")     # duplicate
    assert r.status_code == 422
    r = post("/editor/gloves/set-temper", state, cat_id="Sorc_Defensive_Cold",
             affix_id="Tempered_CDR_Skill_Sorc_FrostNova_Tier3")            # Defensive not legal on gloves
    assert r.status_code == 422


def test_two_handed_clears_offhand():
    state = {"v": 1, "cls": "sorcerer", "slots": {
        "w_off": {"kind": "unique", "unique_id": "1HFocus_Unique_Sorc_101", "temper": None}}}
    r = post("/editor/w_main/set-unique", state, unique_id="2HStaff_Unique_Sorc_100")
    d = patch_of(r)
    assert d["clear"] == ["w_off"]
    assert "Off Hand was cleared" in r.text
    state = apply_patch(state, r)
    assert "w_off" not in state["slots"]


def test_unique_keeps_temper_and_clear_closes():
    state = empty()
    state["slots"]["gloves"] = {"kind": "crafted", "affixes": [],
                                "temper": {"cat_id": "Sorc_Utility_Size_Fiery",
                                           "affix_id": "Tempered_Size_Skill_Sorc_Meteor_Tier3"},
                                "aspect_id": None}
    r = post("/editor/gloves/set-unique", state, unique_id="Gloves_Unique_Generic_003")
    state = apply_patch(state, r)
    assert state["slots"]["gloves"]["temper"]["affix_id"] == "Tempered_Size_Skill_Sorc_Meteor_Tier3"
    r = post("/editor/gloves/clear", state)
    d = patch_of(r)
    assert d["patch"] is None and d["close"] is True


def test_summary_edit_position():
    state = empty()
    state["slots"]["gloves"] = {"kind": "crafted", "affixes": ["AttackSpeed", "CritChance"],
                                "temper": None, "aspect_id": None}
    r = post("/editor/gloves/step/affixes", state, edit_position=0)
    assert "Replace" in r.text
    r = post("/editor/gloves/set-affix", state, affix_id="CoreStat_Intelligence", position=0)
    state = apply_patch(state, r)
    assert state["slots"]["gloves"]["affixes"][0] == "CoreStat_Intelligence"
    assert "sum-card" in r.text
