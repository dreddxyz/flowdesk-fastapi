"""Enrollment decisions for a single workspace snapshot."""

import json
from typing import Literal

if __package__:
    from .catalog import APPLICATIONS, COURSES
else:
    from catalog import APPLICATIONS, COURSES


Status = Literal["new", "contacted", "enrolled", "declined", "waitlisted"]
CAPACITY = {course["id"]: course["capacity"] for course in COURSES}
BY_ID = {application["id"]: application for application in APPLICATIONS}


class EnrollmentConflict(Exception):
    """A valid status cannot be applied to this course right now."""


class Roster:
    def __init__(self, snapshot: str | None):
        self._edits = json.loads(snapshot) if snapshot else {}
        # Older workspaces only contain numeric keys for status overrides.
        self._queues: dict[str, list[int]] = self._edits.pop("waitlists", {})
        self.promoted_id: int | None = None

    @property
    def changes(self) -> dict:
        if self._queues:
            return {**self._edits, "waitlists": self._queues}
        return self._edits

    def status(self, application: dict) -> Status:
        if application["id"] in self._queues.get(application["course_id"], ()):
            return "waitlisted"
        return self._edits.get(str(application["id"]), application["status"])

    def board(self) -> dict:
        positions = {
            pk: position
            for queue in self._queues.values()
            for position, pk in enumerate(queue, start=1)
        }
        return {
            "courses": COURSES,
            "applications": [
                {**item, "status": self.status(item), "waitlist_position": positions.get(item["id"])}
                for item in APPLICATIONS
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
            self._edits.pop(key, None)
        else:
            self._edits[key] = status

    def change(self, application: dict, status: Status) -> bool:
        """Release and reassign a seat in the same conditional database write."""
        self.promoted_id = None
        current = self.status(application)
        course = application["course_id"]
        if current == status:
            return False
        if status == "waitlisted":
            if current == "enrolled":
                raise EnrollmentConflict("Ученик уже зачислен в группу.")
            if not self.full(course):
                raise EnrollmentConflict("В группе есть свободное место. Можно зачислить ученика.")
            # Membership alone determines waitlisted status. A retry keeps its position.
            self._edits.pop(str(application["id"]), None)
            self._queues.setdefault(course, []).append(application["id"])
            return True
        if status == "enrolled" and self.full(course):
            raise EnrollmentConflict("В этой группе нет свободных мест.")

        queue = self._queues.get(course)
        if queue:
            if current == "waitlisted":
                queue.remove(application["id"])
            elif current == "enrolled":
                self.promoted_id = queue.pop(0)
                self._record(BY_ID[self.promoted_id], "enrolled")
            if not queue:
                del self._queues[course]
        self._record(application, status)
        return True
