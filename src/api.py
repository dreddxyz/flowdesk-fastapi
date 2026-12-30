"""FastAPI routes and enrollment rules shared by local and hosted demos."""

from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import UUID4, BaseModel, ConfigDict

if __package__:
    from .admissions import BY_ID, EnrollmentConflict, Roster, Status
    from .storage import Store
else:
    # Python Workers load sibling modules from the entrypoint directory.
    from admissions import BY_ID, EnrollmentConflict, Roster, Status
    from storage import Store


Workspace = Annotated[UUID4, Header(alias="X-Workspace")]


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


def create_app(store: Store) -> FastAPI:
    app = FastAPI(title="Flowdesk", redoc_url=None)

    @app.get("/api/board", response_model=Board)
    async def get_board(response: Response, workspace: Workspace):
        response.headers["Cache-Control"] = "private, no-store"
        snapshot = await store.read(str(workspace))
        return Roster(snapshot).board()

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
            roster = Roster(snapshot)
            try:
                changed = roster.change(original, change.status)
            except EnrollmentConflict as exc:
                raise HTTPException(409, str(exc)) from exc

            if not changed or await store.save(key, snapshot, roster.changes):
                return roster.board()
            # A concurrent edit won. Recheck capacity against the latest snapshot.
        raise HTTPException(409, "Заявки изменились. Обновите список и повторите.")

    @app.post("/api/reset", response_model=Board)
    async def reset_board(workspace: Workspace):
        await store.reset(str(workspace))
        return Roster(None).board()

    return app
