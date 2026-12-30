"""Exercise the actual FastAPI routes and SQLite database without a network."""

import asyncio
import sqlite3
from contextlib import closing
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from src.api import create_app
from src.sqlite_store import SQLiteStore

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(tmp_path):
    app = create_app(SQLiteStore(tmp_path / "test.sqlite3"))
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-Workspace": str(uuid4())},
    ) as http:
        yield http


async def edit(client, application_id, status="enrolled", **kwargs):
    return await client.patch(
        f"/api/applications/{application_id}", json={"status": status}, **kwargs
    )


def statuses(board):
    return {row["id"]: row["status"] for row in board["applications"]}


def waitlist_positions(board):
    positions = {}
    for row in board["applications"]:
        if row["status"] == "waitlisted":
            positions[row["id"]] = row["waitlist_position"]
        else:
            assert row["waitlist_position"] is None
    return positions


async def test_workspace_must_be_uuid4(client):
    del client.headers["X-Workspace"]
    assert (await client.get("/api/board")).status_code == 422
    for value in ("invalid", "00000000-0000-0000-0000-000000000000"):
        client.headers["X-Workspace"] = value
        assert (await edit(client, 1042)).status_code == 422
        assert (await client.post("/api/reset")).status_code == 422


async def test_invalid_changes_leave_board_untouched(client):
    before = (await client.get("/api/board")).json()
    assert (await edit(client, 9999)).status_code == 404
    assert (await edit(client, 1042, "unknown")).status_code == 422
    response = await client.patch(
        "/api/applications/1042", json={"status": "enrolled", "course_id": "design"}
    )
    assert response.status_code == 422
    assert (await client.get("/api/board")).json() == before


async def test_retry_and_release_last_seat(client):
    first = await edit(client, 1042)
    assert first.status_code == 200
    assert statuses(first.json())[1042] == "enrolled"
    retry = await edit(client, 1042)
    assert retry.status_code == 200
    assert retry.json() == first.json()
    assert (await edit(client, 1039)).status_code == 409
    assert (await client.get("/api/board")).json() == first.json()

    assert (await edit(client, 1042, "declined")).status_code == 200
    assert (await edit(client, 1039)).status_code == 200
    final = statuses((await client.get("/api/board")).json())
    assert (final[1042], final[1039]) == ("declined", "enrolled")


async def test_waitlist_rejects_open_courses_and_enrolled_applicants(client):
    assert (await edit(client, 1039, "waitlisted")).status_code == 409
    full = await edit(client, 1042)
    assert full.status_code == 200
    assert (await edit(client, 1042, "waitlisted")).status_code == 409
    assert (await edit(client, 1038, "waitlisted")).status_code == 409
    assert (await client.get("/api/board")).json() == full.json()


async def test_waitlist_follows_join_order_per_course(client):
    for pk in (1042, 1038, 1032):  # Fill Python and Data.
        assert (await edit(client, pk)).status_code == 200
    # Data joins first. Only the Python queue should move when a Python seat opens.
    for pk in (1026, 1024, 1039, 1023):
        assert (await edit(client, pk, "waitlisted")).status_code == 200
    queued = (await client.get("/api/board")).json()
    assert waitlist_positions(queued) == {1024: 1, 1039: 2, 1023: 3, 1026: 1}
    assert (await edit(client, 1024, "waitlisted")).json() == queued
    assert (await edit(client, 1039)).status_code == 409
    assert (await client.get("/api/board")).json() == queued

    left = (await edit(client, 1039, "new")).json()
    assert statuses(left)[1039] == "new"
    assert waitlist_positions(left) == {1024: 1, 1023: 2, 1026: 1}
    rejoined = await edit(client, 1039, "waitlisted")
    assert waitlist_positions(rejoined.json()) == {1024: 1, 1023: 2, 1039: 3, 1026: 1}

    response = await edit(client, 1042, "new")
    assert response.headers["X-Promoted-Id"] == "1024"
    released = response.json()
    assert statuses(released)[1042] == "new"
    assert statuses(released)[1024] == "enrolled"
    assert waitlist_positions(released) == {1023: 1, 1039: 2, 1026: 1}
    retry = await edit(client, 1042, "new")
    assert retry.json() == released
    assert "X-Promoted-Id" not in retry.headers
    assert (await client.get("/api/board")).json() == released


async def race_edits(monkeypatch, first, second):
    # Both requests must see the same snapshot before either attempts a write.
    read = SQLiteStore.read
    gate = asyncio.Barrier(2)
    reads = 0

    async def synchronized_read(self, workspace):
        nonlocal reads
        snapshot = await read(self, workspace)
        reads += 1
        if reads <= 2:
            await asyncio.wait_for(gate.wait(), timeout=5)
        return snapshot

    monkeypatch.setattr(SQLiteStore, "read", synchronized_read)
    return await asyncio.gather(first, second)


@pytest.mark.parametrize("existing", [False, True], ids=["insert", "update"])
async def test_two_requests_compete_for_one_seat(client, monkeypatch, existing):
    if existing:
        assert (await edit(client, 1041, "declined")).status_code == 200

    results = await race_edits(monkeypatch, edit(client, 1042), edit(client, 1039))
    assert sorted(result.status_code for result in results) == [200, 409]
    saved = (await client.get("/api/board")).json()
    assert saved == next(result.json() for result in results if result.status_code == 200)
    final = statuses(saved)
    assert sorted((final[1042], final[1039])) == ["enrolled", "new"]
    if existing:
        assert final[1041] == "declined"


async def test_duplicate_release_only_promotes_once(client, monkeypatch):
    for pk, status in [(1042, "enrolled"), (1039, "waitlisted"), (1024, "waitlisted")]:
        assert (await edit(client, pk, status)).status_code == 200
    results = await race_edits(
        monkeypatch, edit(client, 1042, "declined"), edit(client, 1042, "declined")
    )
    assert results[0].json() == results[1].json()
    assert {r.headers.get("X-Promoted-Id") for r in results} == {"1039", None}
    assert waitlist_positions(results[0].json()) == {1024: 1}


async def test_two_concurrent_releases_promote_the_first_two(client, monkeypatch):
    assert (await edit(client, 1042)).status_code == 200
    for pk in (1024, 1039, 1023):
        assert (await edit(client, pk, "waitlisted")).status_code == 200

    results = await race_edits(
        monkeypatch, edit(client, 1042, "declined"), edit(client, 1036, "contacted")
    )
    assert all(result.status_code == 200 for result in results)
    assert {result.headers["X-Promoted-Id"] for result in results} == {"1024", "1039"}
    saved = (await client.get("/api/board")).json()
    final = statuses(saved)
    assert (final[1042], final[1036]) == ("declined", "contacted")
    assert final[1024] == final[1039] == "enrolled"
    assert waitlist_positions(saved) == {1023: 1}


async def test_reset_only_affects_current_workspace(client):
    other = {"X-Workspace": str(uuid4())}
    original = (await client.get("/api/board")).json()
    assert (await edit(client, 1042)).status_code == 200
    assert (await edit(client, 1039, "waitlisted")).status_code == 200
    assert (await client.get("/api/board", headers=other)).json() == original
    second = await edit(client, 1039, headers=other)
    assert second.status_code == 200

    assert (await client.post("/api/reset")).json() == original
    assert (await client.get("/api/board")).json() == original
    assert (await client.get("/api/board", headers=other)).json() == second.json()


async def test_read_only_board_and_expiry(client, tmp_path):
    response = await client.get("/api/board")
    assert response.status_code == 200
    assert "no-store" in response.headers["cache-control"]
    with closing(sqlite3.connect(tmp_path / "test.sqlite3", isolation_level=None)) as db:
        assert db.execute("SELECT COUNT(*) FROM boards").fetchone()[0] == 0
        assert (await edit(client, 1042)).status_code == 200
        assert (await edit(client, 1039, "waitlisted")).status_code == 200
        ttl = db.execute("SELECT expires_at - unixepoch() FROM boards").fetchone()[0]
        assert 86390 <= ttl <= 86400
        db.execute("UPDATE boards SET expires_at = unixepoch() - 1")

    assert (await client.get("/api/board")).json() == response.json()
    assert (await edit(client, 1039)).status_code == 200
    final = statuses((await client.get("/api/board")).json())
    assert (final[1042], final[1039]) == ("new", "enrolled")
