"""Full ETL: cached d4data -> data/generated/ per the SCHEMA.md contract.

Run: uv run python -m etl.transform
Reads only from cache/ (warm it via fetch helpers first); writes
data/generated/. Validate with etl.validate afterwards.
"""

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .config import CLASS_ORDER, D4DATA_BUILD, D4DATA_COMMIT, icon_url
from .fetch import fetch, fetch_many, listing
from .labels import SLOT_LABELS, WEAPON_TYPE_LABELS, is_junk, slot_eligible
from .slots import slots_for
from .strings import BAILOUTS, affix_text, item_name, prettify, stl_strings

OUT = Path(__file__).resolve().parent.parent / "data" / "generated"

CLASS_TOKENS = {
    "Sorc": "sorcerer", "Sorcerer": "sorcerer",
    "Druid": "druid",
    "Barb": "barbarian", "Barbarian": "barbarian",
    "Rogue": "rogue",
    "Necro": "necromancer", "Necromancer": "necromancer",
    "Spiritborn": "spiritborn",
    "Paladin": "paladin",
    "Warlock": "warlock", "War": "warlock",  # temper recipes abbreviate Warlock
}


def flags_to_classes(flags: list[int]) -> list[str] | None:
    """all-ones (or empty) -> None = all classes; else named classes."""
    if not flags or all(flags):
        return None
    return [CLASS_ORDER[i] for i, f in enumerate(flags) if f]


def filename_class(stem: str) -> str | None:
    for tok in stem.split("_"):
        if tok in CLASS_TOKENS:
            return CLASS_TOKENS[tok]
    return None


# ---------------------------------------------------------------- affixes

def is_rollable(stem: str, a: dict) -> bool:
    return (
        not is_junk(stem)
        and not stem.startswith("INHERENT_")
        and a.get("eAffixType") == 2
        and a.get("eMagicType") == 0
        and not a.get("bIsTemperedAffix")
        and a.get("nWeight", 0) > 0
        and a.get("dwAllowedQualityLevels") == 63
        and bool(a.get("arAllowedItemLabels"))
    )


def build_affixes() -> tuple[dict, dict]:
    """-> (affixes.json dict incl. inherents, raw affix dicts by stem)."""
    out, raw = {}, {}
    odd_quality = Counter()
    for f in listing("Affix"):
        stem = f.replace(".aff.json", "")
        a = fetch("Affix", f)
        raw[stem] = a
        inherent = stem.startswith("INHERENT_") and not is_junk(stem)
        if not (is_rollable(stem, a) or (inherent and a.get("arAllowedItemLabels"))):
            if (a.get("eAffixType") == 2 and a.get("eMagicType") == 0
                    and not a.get("bIsTemperedAffix") and a.get("nWeight", 0) > 0
                    and not is_junk(stem) and a.get("dwAllowedQualityLevels") != 63):
                odd_quality[a.get("dwAllowedQualityLevels")] += 1
            continue
        text = affix_text(a, stem)
        out[stem] = {
            "name": re.sub(r"^[+\-]?X%? ?", "", text) or prettify(stem),
            "text": text,
            "template_raw": None,
            "labels": a["arAllowedItemLabels"],
            "classes": flags_to_classes(a.get("fAllowedForPlayerClass") or []),
        }
    print(f"affixes: {len(out)} kept (incl. {sum(1 for s in out if s.startswith('INHERENT_'))} inherent); "
          f"odd quality masks excluded: {dict(odd_quality)}")
    return out, raw


# ---------------------------------------------------------------- uniques

def resolve_icon(item: dict, class_idx: int | None = None) -> str | None:
    """tInvImages[classIdx] -> tInvImages[0] -> actor ptItemData fallback."""
    inv = item.get("tInvImages") or []
    for idx in ([class_idx] if class_idx is not None else []) + [0]:
        if idx is not None and idx < len(inv) and inv[idx].get("hDefaultImage"):
            return icon_url(inv[idx]["hDefaultImage"])
    ref = (item.get("snoActor") or {}).get("__targetFileName__")
    if ref:
        try:
            actor = fetch("Actor", ref.split("/")[-1] + ".json")
        except FileNotFoundError:
            return None
        h = (actor.get("ptItemData") or [{}])[0].get("hDefaultImage")
        if h:
            return icon_url(h)
    return None


def unique_power_texts(item: dict, raw_affixes: dict) -> tuple[str, list[str]]:
    """(power_text, forced affix display lines) from arForcedAffixes."""
    powers, lines = [], []
    for ref in item.get("arForcedAffixes") or []:
        stem = (ref.get("name") or "")
        if not stem:
            continue
        strings = stl_strings("Affix", stem.lower()) or stl_strings("Affix", stem)
        desc = strings.get("Desc") or strings.get("CodexDesc")
        if desc:
            powers.append(re.sub(r"\{[^}]*\}|\[[^\]]*\]", lambda m: "X" if "Value" in m.group(0) or "VALUE" in m.group(0) else "", desc).strip())
            continue
        a = raw_affixes.get(stem)
        lines.append(affix_text(a, stem) if a else prettify(stem))
    return (" ".join(powers), lines)


def build_uniques(raw_affixes: dict) -> dict:
    out = {}
    skipped = Counter()
    for f in listing("Item"):
        if "unique" not in f.lower():
            continue
        stem = f.replace(".itm.json", "")
        if (is_junk(stem) or stem.startswith("Talisman_Charm")
                or "Boost" in stem or "NoPowers" in stem):
            # charm copies are a seasonal mechanic (v0.1); Boost/NoPowers are
            # max-level test items that have real display names
            skipped["junk"] += 1
            continue
        it = fetch("Item", f)
        magic = it.get("eMagicType")
        if magic not in (2, 4):
            skipped[f"magic={magic}"] += 1
            continue
        if not it.get("arForcedAffixes"):
            skipped["no-forced"] += 1
            continue
        name = item_name(stem)
        if not name:
            skipped["no-name"] += 1
            continue
        item_type = (it.get("snoItemType") or {}).get("name")
        if not item_type:
            skipped["no-itemtype"] += 1
            continue
        rarity = "mythic" if magic == 4 and it.get("eForcedItemQualityModifier") == 2 else "unique"
        power_text, forced = unique_power_texts(it, raw_affixes)
        out[stem] = {
            "name": name,
            "item_type": item_type,
            "rarity": rarity,
            "classes": flags_to_classes(it.get("fUsableByClass") or []),
            "power_text": power_text,
            "forced_affixes": forced,
            "icon_url": resolve_icon(it),
        }
    print(f"uniques: {len(out)} kept "
          f"({sum(1 for u in out.values() if u['rarity'] == 'mythic')} mythic); skipped: {dict(skipped)}")
    return out


# ---------------------------------------------------------------- aspects

def build_aspects(raw_affixes: dict) -> dict:
    out = {}
    skipped = Counter()
    for f in listing("Aspect"):
        stem = f.replace(".asp.json", "")
        if is_junk(stem) or "_x1" in stem.lower():
            skipped["junk"] += 1
            continue
        asp = fetch("Aspect", f)
        aff_stem = ((asp.get("snoAffix") or {}).get("name")) or ""
        aff = raw_affixes.get(aff_stem)
        if aff is None:
            skipped["no-affix"] += 1
            continue
        strings = stl_strings("Affix", aff_stem.lower()) or stl_strings("Affix", aff_stem)
        name = strings.get("Name")
        if not name:
            skipped["no-name"] += 1
            continue
        labels = aff.get("arAllowedItemLabels") or []
        if not labels:
            skipped["no-labels"] += 1
            continue
        desc = strings.get("CodexDesc") or strings.get("Desc")
        if desc:
            desc = re.sub(r"\{[^}]*\}", "", re.sub(r"\[[^\]]*\]", "X", desc)).strip()
        out[stem] = {
            "name": name,
            "desc": desc,
            "labels": labels,
            "classes": [filename_class(stem)] if filename_class(stem) else None,
            "icon_url": icon_url(asp["hIconOverride"]) if asp.get("hIconOverride") else None,
        }
    print(f"aspects: {len(out)} kept; skipped: {dict(skipped)}")
    return out


# ---------------------------------------------------------------- tempers

TEMPER_GROUP_LABELS = {  # verified from TemperedItemLabelGroups.gam.json
    "Weapons": [0, 15],
    "Offensive": [0, 28, 26, 19, 15],
    "Defensive": [16, 17, 30, 26, 15],
    "Utility": [16, 17, 29, 28, 26, 15, 30],
    "Mobility": [29, 26],
    "Resource": [19, 26],
}


def build_tempers(raw_affixes: dict) -> dict:
    families: dict[str, dict] = {}
    for f in listing("Recipe"):
        if not f.startswith("Tempering_") or f.startswith("Reset_Tempering"):
            continue
        stem = f.replace(".rcp.json", "")
        if is_junk(stem):
            continue
        rec = fetch("Recipe", f)
        td = rec.get("temperingData") or {}
        family = (td.get("gbidRecipeFamily") or {}).get("name")
        category = (td.get("gbidItemLabelGroup") or {}).get("name")
        if not family or category not in TEMPER_GROUP_LABELS:
            continue
        tier_m = re.search(r"_Tier(\d+)$", stem)
        tier = int(tier_m.group(1)) if tier_m else 1
        prev = families.get(family)
        if prev and prev["_tier"] >= tier:
            prev["_tiers"] = max(prev["_tiers"], tier)
            continue
        affixes = []
        for ref in td.get("arTemperedAffixes") or []:
            a_stem = (ref.get("snoAffix") or {}).get("name") or ""
            a = raw_affixes.get(a_stem)
            if a_stem:
                affixes.append({"id": a_stem, "text": affix_text(a, a_stem) if a else prettify(a_stem)})
        if not affixes:
            continue
        families[family] = {
            "name": item_name(stem) or prettify(family),
            "category": category,
            "classes": [filename_class(stem)] if filename_class(stem) else None,
            "affixes": affixes,
            "_tier": tier,
            "_tiers": max(tier, (prev or {}).get("_tiers", 0)),
        }
    out = {}
    for family, t in families.items():
        out[family] = {k: v for k, v in t.items() if not k.startswith("_")}
    counts = Counter(t["category"] for t in out.values())
    print(f"tempers: {len(out)} manuals; by category: {dict(counts)}")
    return out


# ---------------------------------------------------------------- pools

def weapon_slot_labels(slot: dict) -> set[int]:
    labels = {0}
    for t in slot["item_types"]:
        if t in WEAPON_TYPE_LABELS:
            labels.add(WEAPON_TYPE_LABELS[t])
    two_hand = set(slot.get("two_hand_types") or [])
    if set(slot["item_types"]) - two_hand:
        labels.add(8)  # has 1H options
    if two_hand:
        labels.add(9)  # has 2H options
    if slot["group"] == "offhand":
        labels.add(23)
    return labels


# weapon-type aliases that share a label/pool with their canonical type
ALIASES = {"StaffSorcerer": "Staff", "StaffDruid": "Staff", "Mace2HDruid": "Mace2H",
           "FocusBookOffHand": "Focus", "ShieldHTH": "Shield", "Crossbow2H": "Crossbow"}
WEAPON_TYPE_LABELS.update({"Axe2H": 1, "Sword2H": 2, "Mace2H": 3, "Scythe2H": 46})
WEAPON_TYPE_LABELS.update({alias: WEAPON_TYPE_LABELS[canon] for alias, canon in ALIASES.items()})


def slot_label_set(slot: dict) -> set[int]:
    if slot["group"] in ("weapon", "offhand"):
        return weapon_slot_labels(slot)
    return SLOT_LABELS[slot["slot_id"]]


def class_admits(classes: list[str] | None, cls: str) -> bool:
    return classes is None or cls in classes


def base_icon_for(item_type: str, item_listing: list[str], cache: dict) -> str | None:
    """Representative legendary-generic art for crafted tiles."""
    if item_type in cache:
        return cache[item_type]
    canon = ALIASES.get(item_type, item_type)
    stems = {"ChestArmor": "Chest", "Legs": "Pants", "OffHandTotem": "Totem",
             "Axe2H": "Axe", "Mace2H": "Mace", "Sword2H": "Sword",
             "Scythe2H": "Scythe"}.get(canon, canon)
    url = None
    patterns = [
        re.compile(rf"(X\d_)?(1H|2H)?{stems}\w*_Legendary_Generic", re.IGNORECASE),
        re.compile(rf"(X\d_)?(1H|2H)?{stems}\w*_Legendary_\w+", re.IGNORECASE),
    ]
    for pat in patterns:
        for f in item_listing:
            if pat.match(f) and not f.startswith("Merc_") and "test" not in f.lower():
                try:
                    url = resolve_icon(fetch("Item", f))
                except FileNotFoundError:
                    continue
                if url:
                    break
        if url:
            break
    cache[item_type] = url
    return url


def build_class_files(affixes, uniques, aspects, tempers) -> dict:
    classes_out = {}
    item_listing = listing("Item")
    icon_cache: dict = {}
    for cls in CLASS_ORDER:
        slots = slots_for(cls)
        for slot in slots:
            slot["base_icon_url"] = base_icon_for(slot["item_types"][0], item_listing, icon_cache)
        pools = {}
        for slot in slots:
            labels = slot_label_set(slot)
            slot_types = set(slot["item_types"]) | {ALIASES.get(t, t) for t in slot["item_types"]}
            rollable = sorted(
                s for s, a in affixes.items()
                if not s.startswith("INHERENT_")
                and slot_eligible(labels, a["labels"]) and class_admits(a["classes"], cls)
            )
            inherent = sorted(
                s for s, a in affixes.items()
                if s.startswith("INHERENT_")
                and slot_eligible(labels, a["labels"]) and class_admits(a["classes"], cls)
            )
            slot_uniques = sorted(
                (u for u, d in uniques.items()
                 if (d["item_type"] in slot_types or ALIASES.get(d["item_type"], d["item_type"]) in slot_types)
                 and class_admits(d["classes"], cls)),
                key=lambda u: (uniques[u]["rarity"] != "mythic", uniques[u]["name"]),
            )
            slot_aspects = sorted(
                a for a, d in aspects.items()
                if slot_eligible(labels, d["labels"]) and class_admits(d["classes"], cls)
            )
            slot_tempers = sorted(
                t for t, d in tempers.items()
                if slot_eligible(labels, set(TEMPER_GROUP_LABELS[d["category"]]))
                and class_admits(d["classes"], cls)
            )
            pools[slot["slot_id"]] = {
                "rollable": rollable, "inherent": inherent, "uniques": slot_uniques,
                "aspects": slot_aspects, "tempers": slot_tempers,
            }
        classes_out[cls] = {"class": cls, "slots": slots, "pools": pools}
    return classes_out


# ---------------------------------------------------------------- main

def main():
    affixes, raw_affixes = build_affixes()
    uniques = build_uniques(raw_affixes)
    aspects = build_aspects(raw_affixes)
    tempers = build_tempers(raw_affixes)
    classes = build_class_files(affixes, uniques, aspects, tempers)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "affixes.json").write_text(json.dumps(affixes, indent=1))
    (OUT / "uniques.json").write_text(json.dumps(uniques, indent=1))
    (OUT / "aspects.json").write_text(json.dumps(aspects, indent=1))
    (OUT / "tempers.json").write_text(json.dumps(tempers, indent=1))
    for cls, data in classes.items():
        d = OUT / "classes" / cls
        d.mkdir(parents=True, exist_ok=True)
        (d / "slots.json").write_text(json.dumps({"class": cls, "slots": data["slots"]}, indent=1))
        (d / "pools.json").write_text(json.dumps(data["pools"], indent=1))
    meta = {
        "source": "etl",
        "d4data_commit": D4DATA_COMMIT,
        "build": D4DATA_BUILD,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "counts": {
            "affixes": len(affixes),
            "uniques": len(uniques),
            "mythics": sum(1 for u in uniques.values() if u["rarity"] == "mythic"),
            "aspects": len(aspects),
            "tempers": len(tempers),
            "classes": len(classes),
            "formatter_bailouts": len(BAILOUTS),
        },
    }
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1))
    print(f"meta: {json.dumps(meta['counts'])}")
    if BAILOUTS:
        print(f"formatter bail-outs ({len(BAILOUTS)}): {sorted(set(BAILOUTS))[:10]}")


if __name__ == "__main__":
    main()
