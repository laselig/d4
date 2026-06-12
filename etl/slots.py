"""Per-class paper-doll slot configs.

Hand-written from the ItemType matrix (arBodySlots + fUsableByClass at the
pinned commit) and validated against it by transform.py: every item_type
listed for a class must admit that class in its fUsableByClass flags.

Body-slot evidence: 7=Helm 8=Chest 16=Gloves 17=Legs 18=Boots 21=Amulet
19/20=Rings 10=MainHand 9=OffHand 11=Barb2HBlunt 12=2HSlash(barb/spiritborn)
13=Ranged(rogue) 14/15=DualWield1H.
"""

ARMOR_JEWELRY = [
    {"slot_id": "helm", "label": "Helm", "group": "armor", "item_types": ["Helm"]},
    {"slot_id": "chest", "label": "Chest", "group": "armor", "item_types": ["ChestArmor"]},
    {"slot_id": "gloves", "label": "Gloves", "group": "armor", "item_types": ["Gloves"]},
    {"slot_id": "pants", "label": "Pants", "group": "armor", "item_types": ["Legs"]},
    {"slot_id": "boots", "label": "Boots", "group": "armor", "item_types": ["Boots"]},
    {"slot_id": "amulet", "label": "Amulet", "group": "jewelry", "item_types": ["Amulet"]},
    {"slot_id": "ring1", "label": "Ring 1", "group": "jewelry", "item_types": ["Ring"]},
    {"slot_id": "ring2", "label": "Ring 2", "group": "jewelry", "item_types": ["Ring"]},
]


def _main_off(one_hand, two_hand, offhand, off_label="Off Hand"):
    return [
        {"slot_id": "w_main", "label": "Main Hand", "group": "weapon",
         "item_types": one_hand + two_hand, "two_hand_types": two_hand, "locks": "w_off"},
        {"slot_id": "w_off", "label": off_label, "group": "offhand",
         "item_types": offhand, "locked_by": "w_main"},
    ]


WEAPON_ROWS = {
    "sorcerer": _main_off(
        ["Wand", "Dagger", "Mace", "Sword"],
        ["Staff", "StaffSorcerer"],
        ["Focus", "FocusBookOffHand"],
    ),
    "warlock": _main_off(
        ["Axe", "Flail", "Mace", "Sword", "Dagger"],
        ["Axe2H", "Mace2H", "Sword2H"],
        ["Focus"],
    ),
    "paladin": _main_off(
        ["Axe", "Flail", "Mace", "Sword"],
        ["Axe2H", "Mace2H", "Sword2H"],
        ["Shield"],
        off_label="Shield",
    ),
    "necromancer": _main_off(
        ["Axe", "Sword", "Mace", "Dagger", "Scythe", "Wand"],
        ["Sword2H", "Mace2H", "Axe2H", "Scythe2H"],
        ["Focus", "FocusBookOffHand", "Shield", "ShieldHTH"],
    ),
    "druid": _main_off(
        ["Axe", "Mace", "Dagger", "Sword", "Flail"],
        ["Axe2H", "Mace2H", "Mace2HDruid", "Polearm", "Staff", "StaffDruid"],
        ["OffHandTotem"],
        off_label="Totem",
    ),
    "barbarian": [
        {"slot_id": "w_2h_slash", "label": "2H Slashing", "group": "weapon",
         "item_types": ["Axe2H", "Sword2H", "Polearm"], "two_hand_types": ["Axe2H", "Sword2H", "Polearm"]},
        {"slot_id": "w_2h_blunt", "label": "2H Bludgeoning", "group": "weapon",
         "item_types": ["Mace2H"], "two_hand_types": ["Mace2H"]},
        {"slot_id": "w_1h_a", "label": "Dual Wield 1", "group": "weapon",
         "item_types": ["Axe", "Mace", "Sword", "Flail"]},
        {"slot_id": "w_1h_b", "label": "Dual Wield 2", "group": "weapon",
         "item_types": ["Axe", "Mace", "Sword", "Flail"]},
    ],
    "rogue": [
        {"slot_id": "w_melee_a", "label": "Melee 1", "group": "weapon",
         "item_types": ["Sword", "Dagger"]},
        {"slot_id": "w_melee_b", "label": "Melee 2", "group": "weapon",
         "item_types": ["Sword", "Dagger"]},
        {"slot_id": "w_ranged", "label": "Ranged", "group": "weapon",
         "item_types": ["Bow", "Crossbow", "Crossbow2H"],
         "two_hand_types": ["Bow", "Crossbow", "Crossbow2H"]},
    ],
    "spiritborn": [
        {"slot_id": "w_main", "label": "Weapon", "group": "weapon",
         "item_types": ["Glaive", "Polearm", "Quarterstaff"],
         "two_hand_types": ["Glaive", "Polearm", "Quarterstaff"]},
    ],
}


def slots_for(cls: str) -> list[dict]:
    # In-game order: armor column, then weapons, then jewelry.
    armor = [dict(s) for s in ARMOR_JEWELRY[:5]]
    jewelry = [dict(s) for s in ARMOR_JEWELRY[5:]]
    weapons = [dict(s) for s in WEAPON_ROWS[cls]]
    return armor + weapons + jewelry
