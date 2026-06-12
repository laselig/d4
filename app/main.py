from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

APP_DIR = Path(__file__).parent

app = FastAPI(title="D4 Build Planner")
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")


@app.get("/")
def index():
    return {"status": "scaffold", "app": "d4 build planner"}
