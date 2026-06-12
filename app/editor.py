"""Slot-editor fragment routes.

Every route is a pure function of (slot_id, step, b). Mutating routes
validate legality server-side, commit by sending an HX-Trigger slotUpdate
patch (the client folds it into buildState + URL), and return the next
screen. Illegal requests return a 422 fragment, never a 500.
"""

import json
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from . import state as st

router = APIRouter()

# wired by main.py to avoid circular imports
DATA: Any = None
templates: Any = None


def _render(request, template, state, slot, status_code=200, headers=None, **extra):
    cls = state["cls"]
    sel = st.selection(state, slot["slot_id"])
    pool = DATA.pools(cls, slot["slot_id"])
    ctx = {
        "request": request,
        "state": state,
        "slot": slot,
        "sel": sel,
        "status": st.slot_status(sel, DATA),
        "pool": pool,
        "uniques": DATA.uniques,
        "aspects": DATA.aspects,
        "tempers": DATA.tempers,
        "affixes": DATA.affixes,
        "edit_position": None,
        "error": None,
        "notice": None,
        **extra,
    }
    return templates.TemplateResponse(
        request, f"editor/{template}", ctx, status_code=status_code, headers=headers or {})


def _patch_headers(slot_id, patch, clear=None, close=False):
    detail = {"slot_id": slot_id, "patch": patch, "clear": clear or [], "close": close}
    return {"HX-Trigger": json.dumps({"slotUpdate": detail})}


async def _load(request: Request, slot_id: str):
    form = await request.form()
    state = st.decode(form.get("b"), DATA)
    slot = DATA.slot(state["cls"], slot_id)
    return form, state, slot


def _error(request, state, slot, screen, message):
    return _render(request, screen, state, slot, status_code=422, error=message)


@router.post("/editor/{slot_id}", response_class=HTMLResponse)
async def editor_entry(request: Request, slot_id: str):
    form, state, slot = await _load(request, slot_id)
    screen = "summary.html" if st.selection(state, slot_id) else "s0_kind.html"
    return _render(request, screen, state, slot)


@router.post("/editor/{slot_id}/step/{step}", response_class=HTMLResponse)
async def editor_step(request: Request, slot_id: str, step: str):
    form, state, slot = await _load(request, slot_id)
    screens = {"kind": "s0_kind.html", "uniques": "s1_uniques.html",
               "affixes": "s2_affixes.html", "temper": "s3a_temper_cat.html",
               "aspect": "s4_aspects.html", "sum": "summary.html"}
    if step not in screens:
        return _error(request, state, slot, "s0_kind.html", "Unknown step")
    edit_position = form.get("edit_position")
    return _render(request, screens[step], state, slot,
                   edit_position=int(edit_position) if edit_position is not None else None)


@router.post("/editor/{slot_id}/uniques", response_class=HTMLResponse)
async def uniques_grid(request: Request, slot_id: str):
    form, state, slot = await _load(request, slot_id)
    return _render(request, "s1_uniques.html", state, slot)


@router.post("/editor/{slot_id}/set-unique", response_class=HTMLResponse)
async def set_unique(request: Request, slot_id: str):
    form, state, slot = await _load(request, slot_id)
    unique_id = form.get("unique_id")
    pool = DATA.pools(state["cls"], slot_id)
    if unique_id not in pool["uniques"]:
        return _error(request, state, slot, "s1_uniques.html", "That item can't go in this slot.")
    prev = st.selection(state, slot_id) or {}
    temper = prev.get("temper")  # keep temper if still legal (same slot, same pool)
    sel = {"kind": "unique", "unique_id": unique_id, "temper": temper}
    state["slots"][slot_id] = sel

    cleared, notice = [], None
    if slot.get("locks") and st.is_two_handed(sel, DATA, state["cls"], slot):
        partner = slot["locks"]
        if st.selection(state, partner):
            state["slots"].pop(partner)
            cleared = [partner]
            notice = f"Off Hand was cleared — {DATA.uniques[unique_id]['name']} is two-handed."
    return _render(request, "summary.html", state, slot, notice=notice,
                   headers=_patch_headers(slot_id, sel, clear=cleared))


@router.post("/editor/{slot_id}/affixes", response_class=HTMLResponse)
async def affixes_screen(request: Request, slot_id: str):
    form, state, slot = await _load(request, slot_id)
    if (st.selection(state, slot_id) or {}).get("kind") != "crafted":
        state["slots"][slot_id] = {"kind": "crafted", "affixes": [], "temper": None, "aspect_id": None}
    edit_position = form.get("edit_position")
    return _render(request, "s2_affixes.html", state, slot,
                   edit_position=int(edit_position) if edit_position is not None else None,
                   headers=_patch_headers(slot_id, state["slots"][slot_id]))


@router.post("/editor/{slot_id}/set-affix", response_class=HTMLResponse)
async def set_affix(request: Request, slot_id: str):
    form, state, slot = await _load(request, slot_id)
    affix_id = form.get("affix_id")
    pool = DATA.pools(state["cls"], slot_id)
    sel = st.selection(state, slot_id)
    if not sel or sel["kind"] != "crafted":
        sel = {"kind": "crafted", "affixes": [], "temper": None, "aspect_id": None}
    if affix_id not in pool["rollable"]:
        return _error(request, state, slot, "s2_affixes.html", "That affix can't roll on this slot.")
    if affix_id in sel["affixes"]:
        return _error(request, state, slot, "s2_affixes.html", "That affix is already on this item.")

    position = form.get("position")
    if position is not None and position != "":
        pos = int(position)
        if 0 <= pos < len(sel["affixes"]):
            sel["affixes"][pos] = affix_id
        else:
            sel["affixes"].append(affix_id)
        next_screen = "summary.html"
    elif len(sel["affixes"]) < 4:
        sel["affixes"].append(affix_id)
        if len(sel["affixes"]) == 4:
            next_screen = "summary.html" if sel.get("temper") else "s3a_temper_cat.html"
        else:
            next_screen = "s2_affixes.html"
    else:
        return _error(request, state, slot, "s2_affixes.html", "All 4 affixes are picked — edit one from the summary.")

    state["slots"][slot_id] = sel
    return _render(request, next_screen, state, slot, headers=_patch_headers(slot_id, sel))


@router.post("/editor/{slot_id}/remove-affix", response_class=HTMLResponse)
async def remove_affix(request: Request, slot_id: str):
    form, state, slot = await _load(request, slot_id)
    sel = st.selection(state, slot_id)
    if sel and sel["kind"] == "crafted":
        pos = int(form.get("position", -1))
        if 0 <= pos < len(sel["affixes"]):
            sel["affixes"].pop(pos)
        state["slots"][slot_id] = sel
        return _render(request, "s2_affixes.html", state, slot, headers=_patch_headers(slot_id, sel))
    return _error(request, state, slot, "s0_kind.html", "Nothing to remove.")


@router.post("/editor/{slot_id}/tempers/{cat_id}", response_class=HTMLResponse)
async def temper_affixes(request: Request, slot_id: str, cat_id: str):
    form, state, slot = await _load(request, slot_id)
    pool = DATA.pools(state["cls"], slot_id)
    if cat_id not in pool["tempers"]:
        return _error(request, state, slot, "s3a_temper_cat.html", "That manual doesn't apply to this slot.")
    return _render(request, "s3b_temper_affix.html", state, slot, cat=DATA.tempers[cat_id], cat_id=cat_id)


@router.post("/editor/{slot_id}/set-temper", response_class=HTMLResponse)
async def set_temper(request: Request, slot_id: str):
    form, state, slot = await _load(request, slot_id)
    cat_id, affix_id = form.get("cat_id"), form.get("affix_id")
    pool = DATA.pools(state["cls"], slot_id)
    legal = cat_id in pool["tempers"] and any(
        a["id"] == affix_id for a in DATA.tempers.get(cat_id, {}).get("affixes", []))
    if not legal:
        return _error(request, state, slot, "s3a_temper_cat.html", "That temper isn't legal here.")
    sel = st.selection(state, slot_id)
    if not sel:
        return _error(request, state, slot, "s0_kind.html", "Pick an item kind first.")
    sel["temper"] = {"cat_id": cat_id, "affix_id": affix_id}
    state["slots"][slot_id] = sel
    next_screen = ("s4_aspects.html"
                   if sel["kind"] == "crafted" and not sel.get("aspect_id") and pool["aspects"]
                   else "summary.html")
    return _render(request, next_screen, state, slot, headers=_patch_headers(slot_id, sel))


@router.post("/editor/{slot_id}/aspects", response_class=HTMLResponse)
async def aspects_screen(request: Request, slot_id: str):
    form, state, slot = await _load(request, slot_id)
    return _render(request, "s4_aspects.html", state, slot)


@router.post("/editor/{slot_id}/set-aspect", response_class=HTMLResponse)
async def set_aspect(request: Request, slot_id: str):
    form, state, slot = await _load(request, slot_id)
    aspect_id = form.get("aspect_id") or None
    pool = DATA.pools(state["cls"], slot_id)
    sel = st.selection(state, slot_id)
    if not sel or sel["kind"] != "crafted":
        return _error(request, state, slot, "s0_kind.html", "Aspects only go on crafted items.")
    if aspect_id is not None and aspect_id not in pool["aspects"]:
        return _error(request, state, slot, "s4_aspects.html", "That aspect can't be imprinted here.")
    sel["aspect_id"] = aspect_id
    state["slots"][slot_id] = sel
    return _render(request, "summary.html", state, slot, headers=_patch_headers(slot_id, sel))


@router.post("/editor/{slot_id}/clear", response_class=HTMLResponse)
async def clear_slot(request: Request, slot_id: str):
    form, state, slot = await _load(request, slot_id)
    state["slots"].pop(slot_id, None)
    return HTMLResponse("", headers=_patch_headers(slot_id, None, close=True))
