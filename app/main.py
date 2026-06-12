from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import state as st
from .data import load

APP_DIR = Path(__file__).parent

app = FastAPI(title="D4 Build Planner")
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")

templates = Jinja2Templates(directory=APP_DIR / "templates")

DATA = load()
DEFAULT_CLASS = "sorcerer" if "sorcerer" in DATA.classes else sorted(DATA.classes)[0]


def ctx(request: Request, state: dict, **extra) -> dict:
    cls = state["cls"]
    return {
        "request": request,
        "state": state,
        "classes": sorted(DATA.classes),
        "slots": DATA.slots(cls),
        "uniques": DATA.uniques,
        "aspects": DATA.aspects,
        "tempers": DATA.tempers,
        "affixes": DATA.affixes,
        "meta": DATA.meta,
        "locked": st.offhand_locked(state, DATA),
        "slot_status": lambda sel: st.slot_status(sel, DATA),
        **extra,
    }


def decode_state(request: Request, b: str | None, cls: str | None = None) -> dict:
    state = st.decode(b, DATA, default_cls=cls or DEFAULT_CLASS)
    if cls and cls in DATA.classes and state["cls"] != cls:
        state = st.empty(cls)
    return state


@app.get("/", response_class=HTMLResponse)
def index(request: Request, b: str | None = None, cls: str | None = None):
    state = decode_state(request, b, cls)
    return templates.TemplateResponse(request, "base.html", ctx(request, state))


@app.post("/tile/{slot_id}", response_class=HTMLResponse)
async def tile(request: Request, slot_id: str):
    form = await request.form()
    state = decode_state(request, form.get("b"))
    slot = DATA.slot(state["cls"], slot_id)
    return templates.TemplateResponse(request, "tile.html", ctx(request, state, slot=slot))
