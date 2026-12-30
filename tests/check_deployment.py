"""Check a running deployment, using two fresh and disposable workspaces."""

import asyncio
import sys
from uuid import uuid4

import httpx


async def check(base_url: str):
    headers = {"X-Workspace": str(uuid4())}
    other = {"X-Workspace": str(uuid4())}
    async with httpx.AsyncClient(base_url=base_url, timeout=30) as client:
        for path in ["/docs", "/openapi.json"]:
            (await client.get(path)).raise_for_status()
        assert (await client.get("/api/board")).status_code == 422
        first = (await client.get("/api/board", headers=headers)).raise_for_status().json()
        assert len(first["applications"]) == 20

        async def edit(pk, status="enrolled"):
            return await client.patch(
                f"/api/applications/{pk}", headers=headers, json={"status": status}
            )

        try:
            a, b = await asyncio.gather(edit(1042), edit(1039))
            print("Two requests for one seat:", a.status_code, b.status_code)
            assert sorted([a.status_code, b.status_code]) == [200, 409], (a.text[:160], b.text[:160])
            winner, waiting = (1042, 1039) if a.is_success else (1039, 1042)
            current = (await edit(winner)).raise_for_status().json()
            assert current == (a if a.is_success else b).json()
            assert current != first
            assert (await client.get("/api/board", headers=headers)).json() == current
            (await edit(waiting, "waitlisted")).raise_for_status()
            queued = (await edit(1024, "waitlisted")).raise_for_status().json()
            assert (await edit(waiting, "waitlisted")).raise_for_status().json() == queued
            released = (await edit(winner, "declined")).raise_for_status()
            assert released.headers["X-Promoted-Id"] == str(waiting)
            rows = {r["id"]: r for r in released.json()["applications"]}
            assert rows[waiting]["status"] == "enrolled"
            assert rows[1024]["waitlist_position"] == 1
            assert sum(r["course_id"] == "python" and r["status"] == "enrolled" for r in rows.values()) == 5
            assert (await client.get("/api/board", headers=headers)).json() == released.json()
            print(f"Released {winner}, promoted {waiting}, next 1024, course still full")
            assert (await client.get("/api/board", headers=other)).json() == first
        finally:
            reset = await client.post("/api/reset", headers=headers)
            assert reset.raise_for_status().json() == first
        assert (await client.get("/api/board", headers=headers)).json() == first
        print("Docs, validation, capacity, retries, persistence, isolation and reset OK")


if __name__ == "__main__":
    asyncio.run(check(sys.argv[1]))
