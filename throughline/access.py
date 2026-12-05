"""S1 - Access control.

Checks actor, role, matter scope and requested action at every interaction and
handoff, including the two views of A8. Permits or denies; changes no content
and no status (NFR-08, NFR-09).
"""

from __future__ import annotations

from typing import Dict, Set, Optional

from .model import Actor, Role, View


class AccessDenied(Exception):
    pass


class AccessControl:
    """Matter-scoped permission checks.

    Scope is per (actor, matter). An actor with no grant for a matter can read
    nothing in it, which is what makes the cross-matter test in NFR-08
    meaningful rather than aspirational.
    """

    def __init__(self, audit=None):
        self._grants: Dict[str, Set[str]] = {}
        self._audit = audit

    def grant(self, actor: Actor, matter_ref: str) -> None:
        self._grants.setdefault(actor.actor_id, set()).add(matter_ref)

    def revoke(self, actor: Actor, matter_ref: str) -> None:
        self._grants.get(actor.actor_id, set()).discard(matter_ref)

    def permits(self, actor: Actor, matter_ref: str, action: str,
                view: Optional[View] = None) -> bool:
        if matter_ref not in self._grants.get(actor.actor_id, set()):
            return False
        if view is View.ATTORNEY and actor.role is not Role.ATTORNEY:
            return False
        if action == "dispose" and not actor.is_human:
            return False
        return True

    def check(self, actor: Actor, matter_ref: str, action: str,
              view: Optional[View] = None) -> None:
        """Permit, or raise. Every denial is logged (NFR-09)."""
        ok = self.permits(actor, matter_ref, action, view)
        if self._audit is not None:
            self._audit.append(
                component="S1", actor_id=actor.actor_id,
                actor_role=actor.role.value,
                view=view.value if view else None,
                action="permit" if ok else "deny",
                subject=f"{matter_ref}:{action}")
        if not ok:
            raise AccessDenied(
                f"{actor.actor_id} ({actor.role.value}) may not {action} "
                f"in matter {matter_ref}"
                + (f" via {view.value}" if view else ""))
