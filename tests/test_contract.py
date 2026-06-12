"""The fixture (and later data/generated/) must conform to the data contract."""

import json
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = ROOT / "data" / "schema"

DATA_DIRS = [ROOT / "data" / "fixtures"]
if (ROOT / "data" / "generated" / "meta.json").exists():
    DATA_DIRS.append(ROOT / "data" / "generated")


def schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text())


def read(base: Path, rel: str) -> dict:
    return json.loads((base / rel).read_text())


@pytest.mark.parametrize("base", DATA_DIRS, ids=lambda p: p.name)
def test_shared_files_validate(base):
    for name in ["meta", "affixes", "uniques", "aspects", "tempers"]:
        jsonschema.validate(read(base, f"{name}.json"), schema(name))


@pytest.mark.parametrize("base", DATA_DIRS, ids=lambda p: p.name)
def test_class_files_validate(base):
    class_dirs = [d for d in (base / "classes").iterdir() if d.is_dir()]
    assert class_dirs, "no classes emitted"
    for d in class_dirs:
        jsonschema.validate(read(d, "slots.json"), schema("slots"))
        jsonschema.validate(read(d, "pools.json"), schema("pools"))


@pytest.mark.parametrize("base", DATA_DIRS, ids=lambda p: p.name)
def test_referential_integrity(base):
    affixes = read(base, "affixes.json")
    uniques = read(base, "uniques.json")
    aspects = read(base, "aspects.json")
    tempers = read(base, "tempers.json")

    for d in (base / "classes").iterdir():
        if not d.is_dir():
            continue
        slots = {s["slot_id"]: s for s in read(d, "slots.json")["slots"]}
        pools = read(d, "pools.json")
        assert set(pools) == set(slots), f"{d.name}: pools/slots slot_id mismatch"
        for slot_id, pool in pools.items():
            for aff in pool["rollable"] + pool["inherent"]:
                assert aff in affixes, f"{d.name}/{slot_id}: unknown affix {aff}"
            for u in pool["uniques"]:
                assert u in uniques, f"{d.name}/{slot_id}: unknown unique {u}"
                assert uniques[u]["item_type"] in slots[slot_id]["item_types"]
            for a in pool["aspects"]:
                assert a in aspects, f"{d.name}/{slot_id}: unknown aspect {a}"
            for t in pool["tempers"]:
                assert t in tempers, f"{d.name}/{slot_id}: unknown temper {t}"
        # lock pairs are symmetric
        for s in slots.values():
            if "locks" in s:
                assert slots[s["locks"]].get("locked_by") == s["slot_id"]
            if "locked_by" in s:
                assert slots[s["locked_by"]].get("locks") == s["slot_id"]


def test_loader_loads_fixture():
    import sys
    sys.path.insert(0, str(ROOT))
    from app.data import load

    gd = load(ROOT / "data" / "fixtures")
    assert gd.meta["source"] == "fixture"
    assert gd.uniques["Helm_Unique_Generic_002"]["rarity"] == "mythic"
    assert gd.slot("sorcerer", "w_main")["locks"] == "w_off"
    assert "AttackSpeed" in gd.pools("sorcerer", "gloves")["rollable"]
