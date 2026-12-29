"""Cloudflare entry point. Pages is the only public origin."""

from workers import DurableObject, WorkerEntrypoint, asgi

from api import create_app
from storage import READ, SCHEMA, Store


class EdgeStore(Store):
    def __init__(self, sql):
        self.sql = sql
        self.sql.exec(SCHEMA)

    async def read(self, workspace: str) -> str | None:
        rows = self.sql.exec(READ, workspace).toArray()
        return rows[0].changes if len(rows) else None

    async def execute(self, sql: str, *args: str) -> bool:
        return self.sql.exec(sql, *args).rowsWritten > 0


class Admissions(DurableObject):
    def __init__(self, ctx, env):
        self.env = env
        self.app = create_app(EdgeStore(ctx.storage.sql))

    async def fetch(self, request):
        return await asgi.fetch(self.app, request, self.env)


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        # A single small SQLite database serves all isolated demo workspaces.
        return await self.env.ADMISSIONS.getByName("school").fetch(request)
