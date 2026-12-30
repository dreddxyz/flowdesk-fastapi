"""Enrollment decisions for a single workspace snapshot."""

import json
from typing import Literal

if __package__:
    from .catalog import APPLICATIONS, COURSES
else:
    from catalog import APPLICATIONS, COURSES


Status = Literal["new", "contacted", "enrolled", "declined"]
CAPACITY = {course["id"]: course["capacity"] for course in COURSES}
BY_ID = {application["id"]: application for application in APPLICATIONS}


class EnrollmentConflict(Exception):
    """A valid status cannot be applied to this course right now."""


class Roster:
    def __init__(self, snapshot: str | None):
        self.changes = json.loads(snapshot) if snapshot else {}

    def status(self, application: dict) -> Status:
        return self.changes.get(str(application["id"]), application["status"])

    def board(self) -> dict:
        return {
            "courses": COURSES,
            "applications": [
                {**item, "status": self.status(item)} for item in APPLICATIONS
            ],
        }

    def full(self, course: str) -> bool:
        taken = sum(
            item["course_id"] == course and self.status(item) == "enrolled"
            for item in APPLICATIONS
        )
        return taken >= CAPACITY[course]

    def _record(self, application: dict, status: Status) -> None:
        key = str(application["id"])
        if status == application["status"]:
            self.changes.pop(key, None)
        else:
            self.changes[key] = status

    def change(self, application: dict, status: Status) -> bool:
        if self.status(application) == status:
            return False
        if status == "enrolled" and self.full(application["course_id"]):
            raise EnrollmentConflict("В этой группе нет свободных мест.")
        self._record(application, status)
        return True
