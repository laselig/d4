"""Hand-curated item-label table — the authority for label-id semantics.

Built from live d4data observation (see SCHEMA.md and spike findings).
Wrong entries here mean plausible-but-wrong affix pools, so every id is
annotated with the evidence that pinned it.
"""

# Verified by observation: which affixes carry the label vs where they roll
# in game. E.g. AttackSpeed/CritChance=[28] (gloves-only rolls);
# Movement_Speed=[26,29] (amulet+boots); Life=[19,30,16,15,17]
# (ring/pants/helm/shield/chest); CritDamage=[<weapons>,19].
LABELS = {
    0: "Any",
    1: "Axe",
    2: "Sword",
    3: "Mace",
    6: "Dagger",
    7: "Polearm",
    8: "OneHand",       # group
    9: "TwoHand",       # group
    10: "Bow",
    11: "Crossbow",
    12: "Wand",
    13: "Staff",
    14: "Armor",        # group
    15: "Shield",
    16: "Helm",
    17: "ChestArmor",
    19: "Ring",
    23: "Offhand",      # PROVISIONAL group: appears in CooldownReductionCDR
                        # [26,16,23,15] and CritChanceJewelry [19,23] — both
                        # roll on focus/totem offhands in game. Spike confirms.
    26: "Amulet",
    28: "Gloves",
    29: "Boots",
    30: "Legs",
    31: "Focus",
    46: "Scythe",
    47: "Totem",
    61: "Glaive",
    62: "Quarterstaff",
    72: "Flail",
}

# slot_id -> label ids whose presence in arAllowedItemLabels makes an affix
# eligible for that slot (before class flags and inherent subtraction).
# Label 0 = "any WEAPON" (spike evidence: Damage_Category_Basics=[0,23],
# weapon-style damage affixes carry it) — it belongs to weapon/offhand
# eligibility only, never armor/jewelry.
SLOT_LABELS = {
    "helm": {14, 16},
    "chest": {14, 17},
    "gloves": {14, 28},
    "pants": {14, 30},
    "boots": {14, 29},
    "amulet": {26},
    "ring1": {19},
    "ring2": {19},
    # weapon/offhand slots resolve through the slot's item_types instead —
    # see WEAPON_TYPE_LABELS; 0 (any weapon) and the 8/9 hand groups apply.
}

# item_type name (ItemType stem) -> specific weapon label
WEAPON_TYPE_LABELS = {
    "Axe": 1, "Sword": 2, "Mace": 3, "Dagger": 6, "Polearm": 7,
    "Bow": 10, "Crossbow": 11, "Wand": 12, "Staff": 13,
    "Scythe": 46, "Totem": 47, "Glaive": 61, "Quarterstaff": 62, "Flail": 72,
    "Shield": 15, "Focus": 31,
}

# Filename markers for non-player, non-live, or unique-rolled content.
# Seasonal prefixes (S04_, S05_, S10_, S12_, ...) are caught by regex.
import re

JUNK_PREFIXES = (
    "PTR_", "Test_", "TEST", "zz", "KNTEST", "QST_", "DEBUG_",
    "X1_", "X2_", "NPC_", "Mount_",
)
_SEASON_RE = re.compile(r"^S\d+_")


def is_junk(stem: str) -> bool:
    return (
        stem.startswith(JUNK_PREFIXES)
        or bool(_SEASON_RE.match(stem))
        or "UBERUNIQUE" in stem
        or "UNIQUE" in stem  # unique-rolled affixes never enter rollable pools
    )


def slot_eligible(slot_labels: set[int], affix_labels: list[int]) -> bool:
    return bool(slot_labels & set(affix_labels))
