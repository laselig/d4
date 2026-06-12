"""String resolution: display names and the scoped affix-text formatter.

The formatter is deliberately NOT a full template grammar (see SCHEMA.md):
it substitutes value/power placeholders with "X"/names, strips color codes,
and reports a bail-out metric instead of chasing every construct.
"""

import json
import re
from functools import lru_cache

from .fetch import CACHE, fetch

BAILOUTS: list[str] = []  # attribute keys whose template didn't parse

_TOC_POWER_GROUP = "29"  # CoreTOC group for Powers (verified: 288106 -> Sorcerer_Teleport)


@lru_cache(maxsize=None)
def _power_stems() -> dict[str, str]:
    """SNO id (str) -> power stem, from the cached CoreTOC index."""
    toc_path = CACHE / "json" / "base" / "CoreTOC.dat.json"
    if not toc_path.exists():
        return {}
    return json.loads(toc_path.read_text()).get(_TOC_POWER_GROUP, {})


@lru_cache(maxsize=None)
def _attribute_templates() -> dict[str, str]:
    stl = fetch("StringList", "AttributeDescriptions.stl.json")
    return {e["szLabel"]: e["szText"] for e in stl["arStrings"]}


@lru_cache(maxsize=None)
def stl_strings(prefix: str, stem: str) -> dict[str, str]:
    """All szLabel -> szText entries of <prefix>_<stem>.stl.json ({} if absent)."""
    try:
        stl = fetch("StringList", f"{prefix}_{stem}.stl.json")
    except FileNotFoundError:
        return {}
    return {e["szLabel"]: e["szText"] for e in stl.get("arStrings", [])}


def item_name(stem: str) -> str | None:
    return stl_strings("Item", stem).get("Name")


def prettify(stem: str) -> str:
    """Last-resort display text from an internal stem."""
    s = re.sub(r"^(Tempered|INHERENT)_", "", stem)
    s = re.sub(r"_Tier\d+$", "", s)
    return s.replace("_", " ").strip()


_PARAM_SEPS = ["_Tag_", "_Category_", "_Type_Bonus_", "_Type_DoT_Bonus_",
               "_With_", "_With", "_Per_", "_To_", "_to_"]


def param_from_stem(stem: str) -> str:
    """Guess a template's {VALUE1} parameter (skill tag, damage type, …)
    from the affix stem: Damage_Tag_Pyromancy -> 'Pyromancy',
    Tempered_Damage_Barb_With2HBludgeon_Tier3 -> '2H Bludgeon'."""
    s = re.sub(r"^Tempered_|_Tier\d+$", "", stem)
    for sep in _PARAM_SEPS:
        if sep in s:
            s = s.split(sep)[-1]
            break
    else:
        s = s.split("_")[-1]
    s = s.replace("_", " ")
    s = re.sub(r"(?<=[a-z])(?=[A-Z0-9])", " ", s)
    return s.strip()


@lru_cache(maxsize=None)
def power_name(sno_id: int) -> str | None:
    stem = _power_stems().get(str(sno_id))
    if not stem:
        return None
    strings = stl_strings("Power", stem)
    name = strings.get("name") or strings.get("Name")
    if name:
        return name
    # e.g. "Sorcerer_FrostNova" -> "Frost Nova"
    tail = stem.split("_", 1)[-1]
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", tail)


_VALUE_TOKEN = re.compile(r"\[?\{VALUE2?\}[^\]]*\]|\{VALUE2?\}")
_COLOR_TOKEN = re.compile(r"\{/?[a-z_]+[^}]*\}")
_BRACKET_EXPR = re.compile(r"\[[^\[\]]*\]")


def render_attribute(attr_name: str, power: str | None) -> str | None:
    """Template -> display line with values collapsed to X. None = bail out."""
    tpl = _attribute_templates().get(attr_name)
    if tpl is None:
        BAILOUTS.append(attr_name)
        return None
    out = tpl
    if power and "{VALUE1}" in out:
        out = out.replace("{VALUE1}", power)
    # value expressions like [{VALUE} * 100|1%|] -> X% ; bare {VALUE} -> X
    def value_sub(m: re.Match) -> str:
        return "X%" if "%" in m.group(0) else "X"
    out = _VALUE_TOKEN.sub(value_sub, out)
    out = _COLOR_TOKEN.sub("", out)
    out = _BRACKET_EXPR.sub("X", out)  # any leftover bracket math
    out = re.sub(r"\s+", " ", out).strip()
    if "{" in out or "[" in out:
        BAILOUTS.append(attr_name)
        return None
    return out


def affix_text(affix: dict, stem: str) -> str:
    """Display line for a (rollable or tempered) affix, with fallback."""
    attrs = affix.get("ptItemAffixAttributes") or []
    if attrs:
        t = attrs[0].get("tAttribute") or {}
        attr_name = t.get("__eAttribute_name__")
        nparam = t.get("nParam")
        power = power_name(nparam) if isinstance(nparam, int) and nparam > 0 else None
        if attr_name:
            rendered = render_attribute(attr_name, power or param_from_stem(stem))
            if rendered:
                return rendered
    return prettify(stem)
