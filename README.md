# d4 — Diablo 4 Build Planner

Stateless build planner for Diablo 4 Season 13 (Lord of Hatred). Pick a class,
configure each gear slot (crafted legendary with 4 affixes + temper + aspect,
or a unique/mythic), share the build via URL.

- **Stack:** FastAPI + Jinja2 + HTMX, vanilla CSS/JS. No DB — build state lives
  in the client and a `?b=` query param.
- **Data:** datamined JSON from [DiabloTools/d4data](https://github.com/DiabloTools/d4data),
  pinned by commit SHA in `etl/config.py`, transformed by `etl/` into static
  JSON under `data/generated/` (committed — the app deploys without running ETL).
- **Icons:** hotlinked from the zamimg CDN keyed by datamined texture handles.

## Run

```
uv sync
uv run uvicorn app.main:app --reload
```

## ETL

```
uv run python -m etl.transform   # reads cache/, writes data/generated/
uv run python -m etl.validate    # schema + golden checks; nonzero exit on failure
```

Game data and art belong to Blizzard Entertainment. Personal/fan-tool use.
