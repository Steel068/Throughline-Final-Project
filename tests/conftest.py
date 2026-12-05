"""Shared fixtures. Named test users only - no authentication infrastructure
is in scope for the prototype (S8.1)."""

import pytest

from throughline.access import AccessControl
from throughline.audit import ExaminationRecord
from throughline.model import Actor, Role
from throughline.register import Register

MATTER = "M-2026-0144"

SYSTEM = Actor("sys", "Throughline pipeline", Role.SYSTEM)
PARALEGAL = Actor("u-okafor", "D. Okafor", Role.PARALEGAL)
ATTORNEY = Actor("u-feld", "M. Feld", Role.ATTORNEY)
OUTSIDER = Actor("u-other", "T. Nunes", Role.PARALEGAL)


@pytest.fixture
def audit():
    return ExaminationRecord("PKG-TEST")


@pytest.fixture
def access(audit):
    ac = AccessControl(audit=audit)
    for a in (SYSTEM, PARALEGAL, ATTORNEY):
        ac.grant(a, MATTER)
    return ac


@pytest.fixture
def register(access, audit):
    return Register(access, audit)
