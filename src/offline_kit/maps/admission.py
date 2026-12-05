"""Small shared admission gate for memory-sensitive Maps jobs."""
from __future__ import annotations

import threading

from fastapi import HTTPException


class MapJobAdmission:
    """Run one Maps job at a time and retain at most one waiting job."""
    def __init__(self, max_pending: int = 1):
        self.max_pending = max(0, min(int(max_pending), 1))
        self._condition = threading.Condition()
        self._active: str | None = None
        self._pending: list[str] = []

    def reserve(self, job_id: str) -> None:
        with self._condition:
            if self._active is None and not self._pending:
                self._active = job_id
                return
            if len(self._pending) >= self.max_pending:
                raise HTTPException(409, "Maps is busy; finish or cancel its current and queued operation first")
            self._pending.append(job_id)

    def enter(self, job_id: str, cancel_event: threading.Event) -> bool:
        with self._condition:
            while self._active != job_id:
                if cancel_event.is_set():
                    self._discard_pending(job_id)
                    return False
                self._condition.wait(timeout=0.25)
            if cancel_event.is_set():
                self._advance(job_id)
                return False
            return True

    def release(self, job_id: str) -> None:
        with self._condition:
            if self._active == job_id:
                self._advance(job_id)
            else:
                self._discard_pending(job_id)

    def _discard_pending(self, job_id: str) -> None:
        try:
            self._pending.remove(job_id)
        except ValueError:
            pass
        self._condition.notify_all()

    def _advance(self, job_id: str) -> None:
        if self._active == job_id:
            self._active = self._pending.pop(0) if self._pending else None
        else:
            self._discard_pending(job_id)
        self._condition.notify_all()
