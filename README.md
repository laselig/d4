# d4 — Diablo 4 Build Planner

Stateless build planner for Diablo 4 **Season 13** (Lord of Hatred, build
3.0.3.72031). Pick a class, click a gear slot, choose **Crafted** (4 affixes +
a temper as the 5th + an optional Codex aspect) or a **Unique / Mythic**
(mythics badged, sorted first), and share the build via URL.

- **Stack:** FastAPI + Jinja2 + HTMX 2, vanilla CSS/JS. No DB — the canonical
  build state lives client-side and round-trips through a `?b=` query param,
  so shared links cold-render server-side.
- **Data:** datamined JSON from [DiabloTools/d4data](https://github.com/DiabloTools/d4data),
  pinned by commit SHA in `etl/config.py`, transformed into static JSON under
  `data/generated/` (committed — the app deploys without running ETL).
- **Icons:** hotlinked from the zamimg CDN keyed by datamined texture handles,
  with a local placeholder fallback.

## Run

```
uv sync
uv run uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. `DATA_DIR=data/fixtures` runs against the small
hand-authored fixture instead of the full generated data.

## Tests

```
uv run pytest
```

Contract tests validate both fixture and generated data against
`data/schema/`; route/editor tests cover the full slot-editor flow.

## ETL

```
uv run python -m etl.transform   # cache/ -> data/generated/
uv run python -m etl.validate    # schema + cardinality + goldens; nonzero exit on failure
```

The pipeline reads only from `cache/` (raw fetches pinned to the commit SHA
in `etl/config.py`). To bump game versions: update the SHAs in `etl/config.py`,
delete `cache/`, re-run transform + validate, and review the `data/generated/`
diff. `etl/labels.py` documents the item-label semantics the pools depend on;
`data/goldens/goldens.json` holds the hand-verified game facts that gate a
release.

Game data and art belong to Blizzard Entertainment. Personal/fan-tool use.
