"""Pinned d4data source coordinates and shared ETL constants.

Everything that ties generated data to a specific game build lives here.
Bumping the game version = updating these SHAs and re-running the pipeline.
"""

# DiabloTools/d4data @ master, game build 3.0.3.72031 (pushed 2026-06-02)
D4DATA_REPO = "DiabloTools/d4data"
D4DATA_COMMIT = "8a1ea07db594245d6f134ca131a451fa8d305645"
D4DATA_BUILD = "3.0.3.72031"

# Subtree SHAs under the pinned commit — lets fetch.py list one directory
# per git-trees API call instead of walking from the root each time.
SUBTREES = {
    "Affix": "d0783c9ea62515185201a139bea2265160eff036",
    "Aspect": "ce9beb44595ce9502741d3244c88c21fbc2ce0af",
    "Item": "8bf2a996b20bc3a2f3ff958d90cfafe134c7131f",
    "ItemType": "8dab5d4ed3a201ef2f69516f97ff4a2ca3283151",
    "Recipe": "f61e2600e50fed45a40751e82ff806d5728214e1",
    "GameBalance": "03970f80c9ff7893f1babcc7494a24f455f78f04",
    "PlayerClass": "500fdfd4bc75304fa74e5b4f6b35ed08006bced5",
    "Actor": "c4980d3f5add2d8ad9a7185a33c4cfd96be75d6e",  # lazy per-item fetches only
    "StringList": "f9de36477d0ed13dc23b5d8e15ba9cf3f06b2d43",
}

# Directory prefixes inside the repo (StringList is NOT under json/base).
META_PREFIX = "json/base/meta"
STRINGLIST_PREFIX = "json/enUS_Text/meta/StringList"

RAW_URL = f"https://raw.githubusercontent.com/{D4DATA_REPO}/{D4DATA_COMMIT}"
TREES_URL = f"https://api.github.com/repos/{D4DATA_REPO}/git/trees"

# Live-verified icon CDN (item art 120x180, aspect icons 128x128).
ICON_CDN = "https://wow.zamimg.com/d4/d4/texture/hash/{bucket}/{handle}.webp"


def icon_url(handle: int) -> str:
    return ICON_CDN.format(bucket=handle % 256, handle=handle)


# Index order of fUsableByClass / fAllowedForPlayerClass / tInvImages arrays.
CLASS_ORDER = [
    "sorcerer",
    "druid",
    "barbarian",
    "rogue",
    "necromancer",
    "spiritborn",
    "paladin",
    "warlock",
]
