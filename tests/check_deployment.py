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
        assert len(first["applications"]) == 18

        async def enroll(pk):
            return await client.patch(
                f"/api/applications/{pk}", headers=headers, json={"status": "enrolled"}
            )

        try:
            a, b = await asyncio.gather(enroll(1042), enroll(1039))
            print("Two requests for one seat:", a.status_code, b.status_code)
            assert sorted([a.status_code, b.status_code]) == [200, 409], (a.text[:160], b.text[:160])
            winner = 1042 if a.is_success else 1039
            current = (await enroll(winner)).raise_for_status().json()
            assert current == (a if a.is_success else b).json()
            assert current != first
            assert (await client.get("/api/board", headers=headers)).json() == current
            assert (await client.get("/api/board", headers=other)).json() == first
        finally:
            reset = await client.post("/api/reset", headers=headers)
            assert reset.raise_for_status().json() == first
        assert (await client.get("/api/board", headers=headers)).json() == first
        print("Docs, validation, capacity, retries, persistence, isolation and reset OK")


if __name__ == "__main__":
    asyncio.run(check(sys.argv[1]))
