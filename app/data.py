"""Load a DATA_DIR conforming to data/schema/SCHEMA.md into memory.

The app is read-only over this data; everything is plain dicts loaded once
at startup. DATA_DIR defaults to the hand-authored fixture so the app runs
before the ETL exists; Phase 5 flips it to data/generated/.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_GENERATED = ROOT / "data" / "generated"
DEFAULT_DATA_DIR = _GENERATED if (_GENERATED / "meta.json").exists() else ROOT / "data" / "fixtures"


@dataclass
class GameData:
    meta: dict
    affixes: dict
    uniques: dict
    aspects: dict
    tempers: dict
    classes: dict = field(default_factory=dict)  # class -> {"slots": [...], "pools": {...}}

    def slots(self, cls: str) -> list[dict]:
        return self.classes[cls]["slots"]

    def slot(self, cls: str, slot_id: str) -> dict:
        for s in self.slots(cls):
            if s["slot_id"] == slot_id:
                return s
        raise KeyError(f"{cls}/{slot_id}")

    def pools(self, cls: str, slot_id: str) -> dict:
        return self.classes[cls]["pools"][slot_id]


def load(data_dir: str | Path | None = None) -> GameData:
    base = Path(data_dir or os.environ.get("DATA_DIR") or DEFAULT_DATA_DIR)

    def read(name: str) -> dict:
        return json.loads((base / name).read_text())

    classes = {}
    for class_dir in sorted((base / "classes").iterdir()):
        if class_dir.is_dir():
            classes[class_dir.name] = {
                "slots": json.loads((class_dir / "slots.json").read_text())["slots"],
                "pools": json.loads((class_dir / "pools.json").read_text()),
            }

    return GameData(
        meta=read("meta.json"),
        affixes=read("affixes.json"),
        uniques=read("uniques.json"),
        aspects=read("aspects.json"),
        tempers=read("tempers.json"),
        classes=classes,
    )
