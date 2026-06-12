import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app import state as st
from app.data import load
from app.main import DATA, app

client = TestClient(app)


def test_index_all_classes():
    for cls in DATA.classes:
        r = client.get("/", params={"cls": cls})
        assert r.status_code == 200, cls
        assert f'data-class="{cls}"' in r.text


def test_state_round_trip():
    state = {"v": 1, "cls": "sorcerer", "slots": {
        "helm": {"kind": "unique", "unique_id": "Helm_Unique_Generic_002", "temper": None},
        "gloves": {"kind": "crafted", "affixes": ["AttackSpeed", "CritChance"],
                   "temper": {"cat_id": "Sorc_Utility_Size_Fiery",
                              "affix_id": "Tempered_Size_Skill_Sorc_Meteor_Tier3"},
                   "aspect_id": "Asp_Legendary_Sorc_004"},
    }}
    b = st.encode(state)
    decoded = st.decode(b, DATA)
    assert decoded == state
    r = client.get("/", params={"b": b})
    assert r.status_code == 200
    assert "Harlequin Crest" in r.text
    assert "MYTHIC" in r.text


def test_malformed_state_is_safe():
    for b in ["!!!", "eyJ4IjoxfQ", "", "AAAA"]:
        r = client.get("/", params={"b": b})
        assert r.status_code == 200


def test_two_handed_locks_offhand():
    state = {"v": 1, "cls": "sorcerer", "slots": {
        "w_main": {"kind": "unique", "unique_id": "2HStaff_Unique_Sorc_100", "temper": None},
    }}
    locked = st.offhand_locked(state, DATA)
    assert locked == {"w_off": "Staff of Lam Esen"}
    r = client.get("/", params={"b": st.encode(state)})
    assert "Held by Staff of Lam Esen" in r.text


def test_tile_renders_from_state():
    state = {"v": 1, "cls": "sorcerer", "slots": {}}
    r = client.post("/tile/helm", data={"b": st.encode(state)})
    assert r.status_code == 200
    assert 'id="tile-helm"' in r.text
