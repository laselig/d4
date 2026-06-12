"""Validate data/generated/ — three layers, nonzero exit on any failure.

1. JSON Schema conformance (data/schema/*.schema.json)
2. Cardinality bounds (no empty pools where the game has content)
3. Golden fixtures (data/goldens/goldens.json) incl. negative assertions

Run: uv run python -m etl.validate
"""

import json
import sys
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parent.parent
GEN = ROOT / "data" / "generated"
FIX = ROOT / "data" / "fixtures"
SCHEMA_DIR = ROOT / "data" / "schema"

FAILURES: list[str] = []


def fail(msg: str):
    FAILURES.append(msg)
    print(f"  FAIL {msg}")


def ok(msg: str):
    print(f"  ok   {msg}")


def read(base: Path, rel: str) -> dict:
    return json.loads((base / rel).read_text())


def check_schemas():
    print("[1/3] JSON Schema")
    for name in ["meta", "affixes", "uniques", "aspects", "tempers"]:
        schema = json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text())
        try:
            jsonschema.validate(read(GEN, f"{name}.json"), schema)
            ok(f"{name}.json")
        except jsonschema.ValidationError as e:
            fail(f"{name}.json: {e.message[:140]}")
    for d in sorted((GEN / "classes").iterdir()):
        for name in ["slots", "pools"]:
            schema = json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text())
            try:
                jsonschema.validate(read(d, f"{name}.json"), schema)
            except jsonschema.ValidationError as e:
                fail(f"{d.name}/{name}.json: {e.message[:140]}")
    ok("all class files")


def check_cardinality():
    print("[2/3] cardinality")
    meta = read(GEN, "meta.json")["counts"]
    bounds = {"affixes": (200, 2000), "uniques": (500, 2000), "aspects": (350, 800),
              "tempers": (120, 300), "mythics": (10, 40)}
    for key, (lo, hi) in bounds.items():
        if not lo <= meta.get(key, 0) <= hi:
            fail(f"count {key}={meta.get(key)} outside [{lo}, {hi}]")
        else:
            ok(f"count {key}={meta[key]}")
    uniques = read(GEN, "uniques.json")
    aspects = read(GEN, "aspects.json")
    tempers = read(GEN, "tempers.json")
    affixes = read(GEN, "affixes.json")
    for d in sorted((GEN / "classes").iterdir()):
        pools = read(d, "pools.json")
        slots = {s["slot_id"] for s in read(d, "slots.json")["slots"]}
        if set(pools) != slots:
            fail(f"{d.name}: pools/slots mismatch")
        for slot_id, pool in pools.items():
            if not pool["rollable"]:
                fail(f"{d.name}/{slot_id}: empty rollable pool")
            if not pool["tempers"]:
                fail(f"{d.name}/{slot_id}: empty temper list")
            if slot_id in ("helm", "gloves", "amulet", "ring1") and not pool["uniques"]:
                fail(f"{d.name}/{slot_id}: no uniques")
            for ids, src in [(pool["rollable"], affixes), (pool["inherent"], affixes),
                             (pool["uniques"], uniques), (pool["aspects"], aspects),
                             (pool["tempers"], tempers)]:
                for i in ids:
                    if i not in src:
                        fail(f"{d.name}/{slot_id}: dangling id {i}")
    ok("per-class pools non-empty and referentially intact")


def check_goldens():
    print("[3/3] goldens")
    g = json.loads((ROOT / "data" / "goldens" / "goldens.json").read_text())
    affixes = read(GEN, "affixes.json")
    uniques = read(GEN, "uniques.json")
    tempers = read(GEN, "tempers.json")

    mythic_names = {u["name"] for u in uniques.values() if u["rarity"] == "mythic"}
    for name in g["mythics"]:
        if name in mythic_names:
            ok(f"mythic present: {name}")
        else:
            fail(f"mythic missing or not flagged: {name}")

    def pools_for(cls):
        return read(GEN / "classes" / cls, "pools.json")

    for c in g["pool_contains"]:
        if c["affix"] in pools_for(c["class"])[c["slot"]]["rollable"]:
            ok(f"{c['class']}/{c['slot']} has {c['affix']}")
        else:
            fail(f"{c['class']}/{c['slot']} missing {c['affix']}")
    for c in g["pool_not_contains"]:
        if c["affix"] in pools_for(c["class"])[c["slot"]]["rollable"]:
            fail(f"{c['class']}/{c['slot']} must NOT have {c['affix']}")
        else:
            ok(f"{c['class']}/{c['slot']} correctly lacks {c['affix']}")

    for c in g["unique_in_slot"]:
        pool = pools_for(c["class"])[c["slot"]]["uniques"]
        if "unique" in c:
            (ok if c["unique"] in pool else fail)(f"{c['class']}/{c['slot']} unique {c.get('unique')}")
        else:
            types = {uniques[u]["item_type"] for u in pool}
            (ok if c["unique_item_type"] in types else fail)(
                f"{c['class']}/{c['slot']} has a {c['unique_item_type']} unique")

    for cls, slot_map in g["temper_categories"].items():
        pools = pools_for(cls)
        for slot_id, expected in slot_map.items():
            got = sorted({tempers[t]["category"] for t in pools[slot_id]["tempers"]})
            if got == sorted(expected):
                ok(f"{cls}/{slot_id} temper categories {got}")
            else:
                fail(f"{cls}/{slot_id} temper categories {got} != {sorted(expected)}")

    for family, expected in g["temper_family_affixes"].items():
        got = [a["id"] for a in tempers.get(family, {}).get("affixes", [])]
        (ok if got == expected else fail)(f"temper family {family} affixes {got}")

    bad = [s for s in affixes if any(sub in s for sub in g["forbidden_in_rollable_substrings"])
           and not s.startswith("INHERENT_")]
    (ok if not bad else fail)(f"forbidden substrings in affixes.json: {bad[:5]}")

    if g["fixture_subset"]["enabled"]:
        fix_affixes = read(FIX, "affixes.json")
        missing = [a for a in fix_affixes if a not in affixes]
        (ok if not missing else fail)(f"fixture affixes ⊂ generated (missing: {missing})")
        for fname, src in [("uniques.json", uniques), ("tempers.json", tempers)]:
            fix_ids = read(FIX, fname)
            missing = [i for i in fix_ids if i not in src]
            (ok if not missing else fail)(f"fixture {fname} ids ⊂ generated (missing: {missing})")


def main():
    check_schemas()
    check_cardinality()
    check_goldens()
    print(f"\n{'PASS' if not FAILURES else 'FAIL'} — {len(FAILURES)} failure(s)")
    sys.exit(1 if FAILURES else 0)


if __name__ == "__main__":
    main()
