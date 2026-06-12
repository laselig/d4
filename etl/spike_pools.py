"""Phase 1b spike: derive rollable affix pools from the cached Affix dir
and print them for the gate check (diff vs known in-game S13 pools).

Throwaway by design; the validated rules graduate into transform.py.
Run: uv run python -m etl.spike_pools [slot ...]
"""

import sys
from collections import Counter

from .config import CLASS_ORDER
from .fetch import fetch, listing
from .labels import SLOT_LABELS, is_junk, slot_eligible


def affix_classes(flags: list[int]) -> list[str] | None:
    """all-ones -> None (all classes); one-hot/sparse -> named classes."""
    if all(flags):
        return None
    return [CLASS_ORDER[i] for i, f in enumerate(flags) if f]


def is_rollable(stem: str, a: dict) -> tuple[bool, str]:
    if is_junk(stem):
        return False, "junk-prefix"
    if a.get("eAffixType") != 2:
        return False, f"type={a.get('eAffixType')}"
    if a.get("eMagicType") != 0:
        return False, f"magic={a.get('eMagicType')}"
    if a.get("bIsTemperedAffix"):
        return False, "tempered"
    if a.get("nWeight", 0) <= 0:
        return False, "weight=0"
    if a.get("dwAllowedQualityLevels") != 63:
        return False, f"qual={a.get('dwAllowedQualityLevels')}"
    if not a.get("arAllowedItemLabels"):
        return False, "no-labels"
    if stem.startswith("INHERENT_"):
        return False, "inherent-prefix"
    return True, "ok"


def main():
    slots = sys.argv[1:] or ["gloves", "boots", "amulet"]
    files = listing("Affix")

    rollable: dict[str, dict] = {}
    rejects = Counter()
    odd_quals = []
    for f in files:
        stem = f.replace(".aff.json", "")
        a = fetch("Affix", f)
        ok, why = is_rollable(stem, a)
        if ok:
            rollable[stem] = a
        else:
            rejects[why.split("=")[0]] += 1
            if why.startswith("qual=") and a.get("eAffixType") == 2 and a.get("eMagicType") == 0 \
               and not a.get("bIsTemperedAffix") and a.get("nWeight", 0) > 0 and not is_junk(stem):
                odd_quals.append((stem, a.get("dwAllowedQualityLevels")))

    print(f"rollable affixes: {len(rollable)} / {len(files)}")
    print(f"rejects: {dict(rejects)}")
    print(f"odd quality masks passing every other check: {len(odd_quals)}")
    for stem, q in odd_quals[:15]:
        print(f"   {stem}: qual={q}")

    for slot in slots:
        labels = SLOT_LABELS[slot]
        pool = sorted(
            stem for stem, a in rollable.items()
            if slot_eligible(labels, a["arAllowedItemLabels"])
            and (affix_classes(a["fAllowedForPlayerClass"]) is None
                 or "sorcerer" in affix_classes(a["fAllowedForPlayerClass"]))
        )
        print(f"\n=== {slot} (sorcerer): {len(pool)} affixes ===")
        for stem in pool:
            print(f"  {stem}  labels={rollable[stem]['arAllowedItemLabels']}")


if __name__ == "__main__":
    main()
