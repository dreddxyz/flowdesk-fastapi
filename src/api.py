"""FastAPI routes and enrollment rules shared by local and hosted demos."""

import json
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import UUID4, BaseModel, ConfigDict

if __package__:
    from .catalog import APPLICATIONS, COURSES
    from .storage import Store
else:
    # Python Workers load sibling modules from the entrypoint directory.
    from catalog import APPLICATIONS, COURSES
    from storage import Store


Status = Literal["new", "contacted", "enrolled", "declined"]
Workspace = Annotated[UUID4, Header(alias="X-Workspace")]
CAPACITY = {course["id"]: course["capacity"] for course in COURSES}
BY_ID = {application["id"]: application for application in APPLICATIONS}


class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Status


class Application(BaseModel):
    id: int
    name: str
    course_id: str
    source: str
    created_at: str
    status: Status


class Course(BaseModel):
    id: str
    title: str
    capacity: int


class Board(BaseModel):
    courses: list[Course]
    applications: list[Application]


def board(changes: dict) -> dict:
    """Overlay the visitor's edits without mutating the shared demo catalog."""
    return {
        "courses": COURSES,
        "applications": [
            {**item, "status": changes.get(str(item["id"]), item["status"])}
            for item in APPLICATIONS
        ],
    }


def create_app(store: Store) -> FastAPI:
    app = FastAPI(title="Flowdesk", redoc_url=None)

    @app.get("/api/board", response_model=Board)
    async def get_board(response: Response, workspace: Workspace):
        response.headers["Cache-Control"] = "private, no-store"
        snapshot = await store.read(str(workspace))
        return board(json.loads(snapshot) if snapshot else {})

    @app.patch("/api/applications/{id}", response_model=Board)
    async def change_status(
        id: int, change: StatusChange, workspace: Workspace,
    ):
        if id not in BY_ID:
            raise HTTPException(404, "Заявка не найдена.")


        key = str(workspace)
        original = BY_ID[id]
        for _ in range(5):
            snapshot = await store.read(key)
            changes = json.loads(snapshot) if snapshot else {}
            if changes.get(str(id), original["status"]) == change.status:
                return board(changes)

            if change.status == original["status"]:
                changes.pop(str(id), None)
            else:
                changes[str(id)] = change.status

            updated = board(changes)
            if change.status == "enrolled":
                course = original["course_id"]
                taken = sum(
                    item["course_id"] == course and item["status"] == "enrolled"
                    for item in updated["applications"]
                )
                if taken > CAPACITY[course]:
                    raise HTTPException(409, "В этой группе нет свободных мест.")

            if await store.save(key, snapshot, changes):
                return updated
            # A concurrent edit won. Recheck capacity against the latest snapshot.
        raise HTTPException(409, "Заявки изменились. Обновите список и повторите.")

    @app.post("/api/reset", response_model=Board)
    async def reset_board(workspace: Workspace):
        await store.reset(str(workspace))
        return board({})

    return app
