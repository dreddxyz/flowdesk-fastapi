"""Local adapter. Keep CPython's sqlite3 outside the Cloudflare import path."""

import asyncio
import sqlite3
from contextlib import closing
from pathlib import Path

from .storage import READ, Store


class SQLiteStore(Store):
    def __init__(self, path: str | Path):
        self.path = path
        schema = Path(__file__).resolve().parents[1] / "schema.sql"
        with closing(sqlite3.connect(path)) as db:
            db.executescript(schema.read_text(encoding="utf-8"))

    def _query(self, sql: str, *args: str):
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            cursor = db.execute(sql, args)
            if cursor.description:
                row = cursor.fetchone()
                return row[0] if row else None
            return cursor.rowcount > 0

    async def read(self, workspace: str) -> str | None:
        return await asyncio.to_thread(self._query, READ, workspace)

    async def execute(self, sql: str, *args: str) -> bool:
        return await asyncio.to_thread(self._query, sql, *args)
