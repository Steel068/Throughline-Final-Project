"""A7 - Assertion and finding register.

Holds every statement with its status, its candidate link or search record, and
every finding. Candidates stay distinct from dispositioned items.

P-1 is enforced structurally rather than by convention. The register is never
handed to a pipeline stage directly. A stage receives a CandidateWriter, which
has no method for writing a disposition; only a DispositionWriter has one, and
it refuses any actor that is not a named human. A reviewer checking P-1 can
assert the absence of the method rather than audit every call site.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .access import AccessControl
from .model import (
    Actor, CandidateLink, Disposition, DispositionAction, ExaminationStatus,
    Exhibit, Finding, Package, PackageStatus, Role, SearchRecord, Statement,
    View, to_jsonable,
)


class AuthorityError(Exception):
    """A disposition was attempted without a named human actor."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Register:
    """The store. Reached only through a writer facade."""

    def __init__(self, access: AccessControl, audit, clock=_now):
        self._access = access
        self._audit = audit
        self._clock = clock
        self.packages: Dict[str, Package] = {}
        self.exhibits: Dict[str, Exhibit] = {}
        self.statements: Dict[str, Statement] = {}
        self.links: Dict[str, CandidateLink] = {}
        self.search_records: Dict[str, SearchRecord] = {}
        self.findings: Dict[str, Finding] = {}
        self.dispositions: Dict[str, Disposition] = {}
        self._seq = 0

    # -- identifiers ------------------------------------------------------
    def _next(self, prefix: str) -> str:
        self._seq += 1
        return f"{prefix}-{self._seq:05d}"

    # -- reads (matter-scoped) -------------------------------------------
    def _matter_of(self, package_id: str) -> str:
        return self.packages[package_id].matter_ref

    def statements_for(self, actor: Actor, package_id: str) -> List[Statement]:
        self._access.check(actor, self._matter_of(package_id), "read")
        return [s for s in self.statements.values() if s.package_id == package_id]

    def findings_for(self, actor: Actor, package_id: str) -> List[Finding]:
        self._access.check(actor, self._matter_of(package_id), "read")
        return [f for f in self.findings.values() if f.package_id == package_id]

    def exhibits_for(self, actor: Actor, package_id: str) -> List[Exhibit]:
        self._access.check(actor, self._matter_of(package_id), "read")
        return [e for e in self.exhibits.values() if e.package_id == package_id]

    def disposition_of(self, subject_id: str) -> Optional[Disposition]:
        for d in self.dispositions.values():
            if d.subject_id == subject_id:
                return d
        return None

    def pending(self, actor: Actor, package_id: str) -> List[Finding]:
        """Findings with no disposition. The candidate gate reads this."""
        return [f for f in self.findings_for(actor, package_id)
                if self.disposition_of(f.finding_id) is None]

    # -- candidate writes (pipeline side) --------------------------------
    def _add_package(self, pkg: Package) -> Package:
        self.packages[pkg.package_id] = pkg
        return pkg

    def _add_exhibit(self, ex: Exhibit) -> Exhibit:
        self.exhibits[ex.exhibit_id] = ex
        return ex

    def _add_statement(self, st: Statement) -> Statement:
        self.statements[st.statement_id] = st
        return st

    def _add_link(self, ln: CandidateLink) -> CandidateLink:
        self.links[ln.link_id] = ln
        return ln

    def _add_search_record(self, sr: SearchRecord) -> SearchRecord:
        self.search_records[sr.record_id] = sr
        return sr

    def _add_finding(self, fd: Finding) -> Finding:
        self.findings[fd.finding_id] = fd
        return fd

    # -- the only path to a disposition ----------------------------------
    def _apply_disposition(self, actor: Actor, view: View, subject_id: str,
                           action: DispositionAction, reason: str,
                           prior_value: Any, new_value: Any) -> Disposition:
        if not actor.is_human:
            raise AuthorityError(
                f"{actor.actor_id} has role {actor.role.value}; only a named "
                f"human may write a disposition (P-1, NFR-04)")
        if view is View.ATTORNEY and actor.role is not Role.ATTORNEY:
            raise AuthorityError("attorney view requires the attorney role")
        pkg_id = self._package_of_subject(subject_id)
        self._access.check(actor, self._matter_of(pkg_id), "dispose", view)
        d = Disposition(
            disposition_id=self._next("D"), subject_id=subject_id,
            actor_id=actor.actor_id, actor_name=actor.name, view=view,
            action=action, reason=reason, prior_value=prior_value,
            new_value=new_value, decided_at=self._clock())
        self.dispositions[d.disposition_id] = d
        self._audit.append(component="A8", actor_id=actor.actor_id,
                           actor_role=actor.role.value, view=view.value,
                           action=f"dispose:{action.value}", subject=subject_id,
                           before=prior_value, after=new_value)
        return d

    def _package_of_subject(self, subject_id: str) -> str:
        if subject_id in self.packages:
            return subject_id
        if subject_id in self.findings:
            return self.findings[subject_id].package_id
        if subject_id in self.statements:
            return self.statements[subject_id].package_id
        raise KeyError(f"unknown subject {subject_id}")

    def snapshot(self) -> Dict[str, Any]:
        return {
            "packages": [to_jsonable(p) for p in self.packages.values()],
            "exhibits": [to_jsonable(e) for e in self.exhibits.values()],
            "statements": [to_jsonable(s) for s in self.statements.values()],
            "links": [to_jsonable(l) for l in self.links.values()],
            "search_records": [to_jsonable(s) for s in self.search_records.values()],
            "findings": [to_jsonable(f) for f in self.findings.values()],
            "dispositions": [to_jsonable(d) for d in self.dispositions.values()],
        }


class CandidateWriter:
    """Handed to pipeline stages A1 and A3-A6.

    Deliberately has no method for writing a disposition. This is the
    structural form of P-1: a pipeline stage cannot write a decision because
    nothing in its interface does.
    """

    def __init__(self, register: Register, component: str, actor: Actor):
        if actor.role is not Role.SYSTEM:
            raise AuthorityError(
                "a CandidateWriter runs as the system, not as a person")
        self._r = register
        self._c = component
        self._actor = actor

    def _log(self, action: str, subject: str, after: Any = None) -> None:
        self._r._audit.append(component=self._c, actor_id=self._actor.actor_id,
                              actor_role=self._actor.role.value, action=action,
                              subject=subject, after=after)

    def new_id(self, prefix: str) -> str:
        return self._r._next(prefix)

    def add_package(self, pkg: Package) -> Package:
        out = self._r._add_package(pkg)
        self._log("register_package", pkg.package_id, pkg.status.value)
        return out

    def add_exhibit(self, ex: Exhibit) -> Exhibit:
        out = self._r._add_exhibit(ex)
        self._log("register_exhibit", ex.exhibit_id, ex.status.value)
        return out

    def add_statement(self, st: Statement) -> Statement:
        out = self._r._add_statement(st)
        self._log("add_statement", st.statement_id,
                  st.classification.value if st.classification else None)
        return out

    def add_link(self, ln: CandidateLink) -> CandidateLink:
        out = self._r._add_link(ln)
        self._log("add_candidate_link", ln.link_id, ln.exhibit_id)
        return out

    def add_search_record(self, sr: SearchRecord) -> SearchRecord:
        out = self._r._add_search_record(sr)
        self._log("add_search_record", sr.record_id, sr.criteria_applied)
        return out

    def add_finding(self, fd: Finding) -> Finding:
        out = self._r._add_finding(fd)
        self._log("raise_finding", fd.finding_id, fd.finding_type.value)
        return out

    def set_examination_status(self, statement_id: str,
                               status: ExaminationStatus) -> None:
        st = self._r.statements[statement_id]
        before = st.examination_status.value
        st.examination_status = status
        self._log("set_examination_status", statement_id, status.value)
        _ = before


class DispositionWriter:
    """Handed only to A8, and only with a named human actor."""

    def __init__(self, register: Register, actor: Actor, view: View):
        if not actor.is_human:
            raise AuthorityError(
                f"{actor.actor_id} is not a named human; A8 refuses the handle")
        self._r = register
        self._actor = actor
        self._view = view

    @property
    def actor(self) -> Actor:
        return self._actor

    @property
    def view(self) -> View:
        return self._view

    def dispose(self, subject_id: str, action: DispositionAction, *,
                reason: str = "", prior_value: Any = None,
                new_value: Any = None) -> Disposition:
        return self._r._apply_disposition(
            self._actor, self._view, subject_id, action, reason,
            prior_value, new_value)
