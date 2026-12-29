"""Run against your own local server. No existing workspace is touched."""

from uuid import uuid4

import httpx

# Every request in this example belongs to one fresh, temporary demo.
workspace = {"X-Workspace": str(uuid4())}
with httpx.Client(base_url="http://127.0.0.1:8085", headers=workspace) as client:
    board = client.get("/api/board").raise_for_status().json()
    print("Applications:", len(board["applications"]))

    try:
        # The first learner takes the last seat. Retrying is harmless.
        # Another learner cannot take that same seat.
        for number in [1042, 1042, 1039]:
            path = f"/api/applications/{number}"
            response = client.patch(path, json={"status": "enrolled"})
            print("PATCH", path, "->", response.status_code)
            if response.status_code != 409:
                response.raise_for_status()
    finally:
        client.post("/api/reset").raise_for_status()

