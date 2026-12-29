"""Run from the project root with python -m uvicorn src.local:app --reload."""

import os
from pathlib import Path

from fastapi.staticfiles import StaticFiles

from .api import create_app
from .sqlite_store import SQLiteStore

ROOT = Path(__file__).resolve().parents[1]
app = create_app(SQLiteStore(os.getenv("FLOWDESK_DB", ROOT / "flowdesk.sqlite3")))
app.mount("/", StaticFiles(directory=ROOT / "public", html=True), name="frontend")
