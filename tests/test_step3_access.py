"""Step 3 - access control (S1).

Matter scope is a parameter of every read. The cross-matter test is the one
NFR-08 names as evidence, so it is written here rather than described.
"""

import pytest

from throughline.access import AccessDenied
from throughline.model import View

from .conftest import ATTORNEY, MATTER, OUTSIDER, PARALEGAL, SYSTEM


def test_cross_matter_read_returns_nothing_and_is_logged(access, audit):
    """NFR-08. A read from outside the matter is denied, and the denial is
    recorded rather than failing silently."""
    with pytest.raises(AccessDenied):
        access.check(OUTSIDER, MATTER, "read")
    denials = [e for e in audit.events if e.action == "deny"]
    assert len(denials) == 1
    assert denials[0].actor_id == OUTSIDER.actor_id
    assert denials[0].component == "S1"


def test_permitted_read_is_also_logged(access, audit):
    """NFR-09. Every access is logged, not only the refused ones."""
    access.check(PARALEGAL, MATTER, "read")
    permits = [e for e in audit.events if e.action == "permit"]
    assert len(permits) == 1


def test_attorney_view_is_refused_to_a_paralegal(access):
    access.check(PARALEGAL, MATTER, "read", View.PARALEGAL)
    with pytest.raises(AccessDenied):
        access.check(PARALEGAL, MATTER, "read", View.ATTORNEY)


def test_the_system_may_read_but_never_dispose(access):
    access.check(SYSTEM, MATTER, "read")
    with pytest.raises(AccessDenied):
        access.check(SYSTEM, MATTER, "dispose")


def test_revoking_a_grant_closes_the_matter(access):
    access.check(ATTORNEY, MATTER, "read")
    access.revoke(ATTORNEY, MATTER)
    with pytest.raises(AccessDenied):
        access.check(ATTORNEY, MATTER, "read")


def test_register_reads_are_matter_scoped(register):
    """The denial reaches callers of the register, not just S1 directly."""
    from throughline.model import Package, PackageStatus
    from throughline.register import CandidateWriter
    CandidateWriter(register, "A1", SYSTEM).add_package(
        Package("PKG-X", MATTER, "sys", "t", "letter.txt",
                PackageStatus.REGISTERED))
    assert register.statements_for(PARALEGAL, "PKG-X") == []
    with pytest.raises(AccessDenied):
        register.statements_for(OUTSIDER, "PKG-X")
