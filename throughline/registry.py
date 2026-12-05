"""A2 - Exhibit registry.

Preserves originals, versions, provenance and candidate currency status.
Resubmission creates a version; nothing is overwritten. Serves content to A3,
A4 and A6 under matter scope.

A confirmed currency determination is a disposition and lives in A7. A2 holds
the candidate status only, which is why no element may mark an exhibit
superseded here.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from .access import AccessControl
from .model import Actor, Exhibit, ExhibitStatus


class ExhibitRegistry:
    def __init__(self, access: AccessControl, audit):
        self._access = access
        self._audit = audit
        self._content: Dict[str, str] = {}      # exhibit_id -> text
        self._versions: Dict[str, List[str]] = {}  # logical key -> exhibit_ids
        self._matters: Dict[str, str] = {}      # package_id -> matter_ref

    def store(self, exhibit: Exhibit, content: Optional[str]) -> None:
        """Store content for a registered exhibit. Quarantined exhibits carry
        no content, which is why nothing downstream can cite one."""
        if exhibit.status is ExhibitStatus.REGISTERED:
            self._content[exhibit.exhibit_id] = content or ""
        key = f"{exhibit.package_id}:{exhibit.filename}"
        self._versions.setdefault(key, []).append(exhibit.exhibit_id)

    def content(self, actor: Actor, exhibit: Exhibit) -> str:
        """Read exhibit text under matter scope."""
        self._access.check(actor, self._matter(exhibit), "read")
        if exhibit.status is ExhibitStatus.QUARANTINED:
            raise KeyError(
                f"{exhibit.exhibit_id} is quarantined: "
                f"{exhibit.quarantine_reason}")
        return self._content[exhibit.exhibit_id]

    def versions_of(self, package_id: str, filename: str) -> List[str]:
        return list(self._versions.get(f"{package_id}:{filename}", []))

    def _matter(self, exhibit: Exhibit) -> str:
        return self._matters[exhibit.package_id]

    def bind_package(self, package_id: str, matter_ref: str) -> None:
        self._matters[package_id] = matter_ref
