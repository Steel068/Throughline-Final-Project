"""S2 - Examination record.

Append-only. Receives an event from every stage and every review action, with
actor, time and before/after. Records decisions; makes none. Not editable
after approval (NFR-18, FR-18).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


class RecordSealed(Exception):
    """Raised on any attempt to write to a record sealed at approval."""


@dataclass(frozen=True)
class Event:
    seq: int
    at: str
    component: str          # "A1", "A8", "S1" ...
    actor_id: str
    actor_role: str
    view: Optional[str]
    action: str
    subject: str
    before: Any
    after: Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ExaminationRecord:
    """One per package. Append-only, sealed at approval."""

    def __init__(self, package_id: str, clock=_now):
        self.package_id = package_id
        self._events: List[Event] = []
        self._sealed = False
        self._sealed_by: Optional[str] = None
        self._sealed_at: Optional[str] = None
        self._clock = clock

    # -- writing ----------------------------------------------------------
    def append(self, *, component: str, actor_id: str, actor_role: str,
               action: str, subject: str, before: Any = None,
               after: Any = None, view: Optional[str] = None) -> Event:
        if self._sealed:
            raise RecordSealed(
                f"examination record for {self.package_id} was sealed at "
                f"{self._sealed_at} and cannot be edited")
        ev = Event(seq=len(self._events) + 1, at=self._clock(),
                   component=component, actor_id=actor_id,
                   actor_role=actor_role, view=view, action=action,
                   subject=subject, before=before, after=after)
        self._events.append(ev)
        return ev

    def seal(self, *, approver_id: str) -> None:
        """Called once, at attorney approval. After this the record is fixed."""
        if self._sealed:
            raise RecordSealed("already sealed")
        self._sealed = True
        self._sealed_by = approver_id
        self._sealed_at = self._clock()

    # -- reading ----------------------------------------------------------
    @property
    def sealed(self) -> bool:
        return self._sealed

    @property
    def events(self) -> List[Event]:
        """A copy. The internal list is never handed out."""
        return list(self._events)

    def actors(self) -> List[str]:
        seen, out = set(), []
        for e in self._events:
            if e.actor_id not in seen:
                seen.add(e.actor_id)
                out.append(e.actor_id)
        return out

    def count_by(self, field: str) -> Dict[str, int]:
        """Counting by class, package and period (FR-18)."""
        counts: Dict[str, int] = {}
        for e in self._events:
            k = str(getattr(e, field))
            counts[k] = counts.get(k, 0) + 1
        return counts

    def to_json(self, indent: int = 2) -> str:
        return json.dumps({
            "package_id": self.package_id,
            "sealed": self._sealed,
            "sealed_by": self._sealed_by,
            "sealed_at": self._sealed_at,
            "events": [asdict(e) for e in self._events],
        }, indent=indent)
