"""One small JSON document per workspace. Both databases use the same SQL."""

import json


class Store:
    async def read(self, workspace: str) -> str | None:
        raise NotImplementedError

    async def execute(self, sql: str, *args: str) -> bool:
        """Return whether the statement changed a row."""
        raise NotImplementedError

    async def save(self, workspace: str, previous: str | None, changes: dict) -> bool:
        # Only one request can update the snapshot that it checked for free seats.
        data = json.dumps(changes, sort_keys=True)
        if previous is None:
            return await self.execute(
                """
                INSERT INTO boards (workspace, changes, expires_at)
                VALUES (?, ?, unixepoch() + 86400)
                ON CONFLICT(workspace) DO UPDATE SET
                    changes = excluded.changes, expires_at = excluded.expires_at
                WHERE boards.expires_at <= unixepoch()
                """,
                workspace, data,
            )
        return await self.execute(
            """
            UPDATE boards SET changes = ?, expires_at = unixepoch() + 86400
            WHERE workspace = ? AND changes = ? AND expires_at > unixepoch()
            """,
            data, workspace, previous,
        )

    async def reset(self, workspace: str) -> None:
        await self.execute("DELETE FROM boards WHERE workspace = ?", workspace)


READ = "SELECT changes FROM boards WHERE workspace = ? AND expires_at > unixepoch()"
