"""Build-state codec and derived state.

The client owns the canonical buildState; the server is a pure function of
(slot_id, step, state). State arrives either via the ?b= query param (cold
load / share links) or hx-vals on editor requests. Malformed state never
500s — it decodes to an empty build.
"""

import base64
import json
from typing import Any

STATE_VERSION = 1


def empty(cls: str) -> dict:
    return {"v": STATE_VERSION, "cls": cls, "slots": {}}


def decode(b: str | None, data, default_cls: str = "sorcerer") -> dict:
    """base64url(JSON) -> validated buildState; fail-soft to empty."""
    if not b:
        return empty(default_cls)
    try:
        raw = json.loads(base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)))
        cls = raw.get("cls")
        if raw.get("v") != STATE_VERSION or cls not in data.classes:
            return empty(default_cls)
        slot_ids = {s["slot_id"] for s in data.slots(cls)}
        state = empty(cls)
        for slot_id, sel in (raw.get("slots") or {}).items():
            if slot_id in slot_ids and isinstance(sel, dict):
                cleaned = _clean_selection(sel, data, cls, slot_id)
                if cleaned:
                    state["slots"][slot_id] = cleaned
        return state
    except Exception:
        return empty(default_cls)


def encode(state: dict) -> str:
    raw = json.dumps(state, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _clean_selection(sel: dict, data, cls: str, slot_id: str) -> dict | None:
    pool = data.pools(cls, slot_id)
    kind = sel.get("kind")
    temper = sel.get("temper")
    if isinstance(temper, dict):
        fam, aff = temper.get("cat_id"), temper.get("affix_id")
        legal = fam in pool["tempers"] and any(
            a["id"] == aff for a in data.tempers.get(fam, {}).get("affixes", []))
        temper = {"cat_id": fam, "affix_id": aff} if legal else None
    else:
        temper = None
    if kind == "unique":
        if sel.get("unique_id") in pool["uniques"]:
            return {"kind": "unique", "unique_id": sel["unique_id"], "temper": temper}
        return None
    if kind == "crafted":
        affixes = [a for a in (sel.get("affixes") or []) if a in pool["rollable"]]
        seen: list[str] = []
        for a in affixes:
            if a not in seen:
                seen.append(a)
        aspect = sel.get("aspect_id")
        if aspect not in pool["aspects"]:
            aspect = None
        return {"kind": "crafted", "affixes": seen[:4], "temper": temper, "aspect_id": aspect}
    return None


# ----------------------------------------------------------- derived state

def selection(state: dict, slot_id: str) -> dict | None:
    return state["slots"].get(slot_id)


def is_two_handed(sel: dict | None, data, cls: str, slot: dict) -> bool:
    """Does this slot currently hold a 2H item? (uniques only carry types;
    crafted items are typeless in v0, so only a unique can be 2H)."""
    two_hand = set(slot.get("two_hand_types") or [])
    if not (sel and two_hand):
        return False
    if sel["kind"] == "unique":
        return data.uniques[sel["unique_id"]]["item_type"] in two_hand
    # crafted: 2H iff the slot has no 1H option at all
    return set(slot["item_types"]) == two_hand


def offhand_locked(state: dict, data) -> dict[str, str]:
    """slot_id -> name of the 2H item holding it, for locked offhand slots."""
    cls = state["cls"]
    locked = {}
    for slot in data.slots(cls):
        partner_id = slot.get("locks")
        if not partner_id:
            continue
        sel = selection(state, slot["slot_id"])
        if is_two_handed(sel, data, cls, slot):
            name = (data.uniques[sel["unique_id"]]["name"]
                    if sel["kind"] == "unique" else "a two-handed item")
            locked[partner_id] = name
    return locked


def slot_status(sel: dict | None, data) -> str:
    """EMPTY | CRAFTED_PARTIAL | CRAFTED_COMPLETE | UNIQUE | MYTHIC"""
    if not sel:
        return "EMPTY"
    if sel["kind"] == "unique":
        rarity = data.uniques[sel["unique_id"]]["rarity"]
        return "MYTHIC" if rarity == "mythic" else "UNIQUE"
    if len(sel.get("affixes") or []) == 4 and sel.get("temper"):
        return "CRAFTED_COMPLETE"
    return "CRAFTED_PARTIAL"
