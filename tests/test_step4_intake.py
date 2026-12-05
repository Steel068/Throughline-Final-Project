"""Step 4 - intake and registry (A1, A2), run against the seeded corpus.

Nothing can be examined until content is registered with version identity, so
these tests assert on the corpus itself rather than on fixtures invented for
the test.
"""

import csv
from pathlib import Path

import pytest

from throughline.access import AccessControl
from throughline.audit import ExaminationRecord
from throughline.intake import parse_exhibit_index, register_package, segment
from throughline.model import ExhibitStatus, FindingType
from throughline.register import CandidateWriter, Register
from throughline.registry import ExhibitRegistry

from .conftest import MATTER, PARALEGAL, SYSTEM

CORPUS = Path(__file__).resolve().parents[1] / "corpus"


def _load(package_dir, package_id):
    audit = ExaminationRecord(package_id)
    access = AccessControl(audit=audit)
    for a in (SYSTEM, PARALEGAL):
        access.grant(a, MATTER)
    register = Register(access, audit)
    registry = ExhibitRegistry(access, audit)
    writer = CandidateWriter(register, "A1", SYSTEM)
    pkg = register_package(package_dir=package_dir, matter_ref=MATTER,
                           submitted_by=SYSTEM, writer=writer,
                           registry=registry, package_id=package_id)
    return pkg, register, registry, audit


# --- segmentation is ground truth, shipped with the corpus ----------------

@pytest.mark.parametrize("name,pid", [("P1-clean", "P1"), ("P2-demo", "P2"),
                                      ("P3-hard", "P3")])
def test_segmentation_matches_the_corpus_exactly(name, pid):
    """FR-02. A3 will have to reproduce this; A1 establishes it."""
    d = CORPUS / name
    produced = segment((d / "letter.txt").read_text(encoding="utf-8"))
    with open(d / "statements.tsv", encoding="utf-8") as f:
        expected = [r["text"] for r in csv.DictReader(f, delimiter="\t")]
    assert produced == expected


def test_identifiers_are_stable_across_runs():
    """FR-02. The same letter twice produces the same identifiers."""
    a = _load(CORPUS / "P2-demo", "P2")[1]
    b = _load(CORPUS / "P2-demo", "P2")[1]
    assert sorted(a.statements) == sorted(b.statements)
    assert len(a.statements) == 38


# --- registration ---------------------------------------------------------

def test_p2_registers_every_attached_file():
    _, register, _, _ = _load(CORPUS / "P2-demo", "P2")
    exhibits = register.exhibits_for(PARALEGAL, "P2")
    assert len(exhibits) == 15
    assert all(e.content_hash for e in exhibits)


def test_p2_separates_indexed_exhibits_from_bare_attachments():
    _, register, _, _ = _load(CORPUS / "P2-demo", "P2")
    exhibits = register.exhibits_for(PARALEGAL, "P2")
    indexed = [e for e in exhibits if e.index_number is not None]
    bare = [e for e in exhibits if e.index_number is None]
    assert len(indexed) == 11          # index lists 12; one is not attached
    assert len(bare) == 4              # E90, E91, E92, E93


def test_p2_reports_the_exhibit_that_was_indexed_but_not_attached():
    """Planted defect 5. The letter promises Exhibit 12; no file arrived."""
    _, register, _, _ = _load(CORPUS / "P2-demo", "P2")
    findings = [f for f in register.findings_for(PARALEGAL, "P2")
                if f.finding_type is FindingType.INDEXED_NOT_ATTACHED]
    assert len(findings) == 1
    assert "Exhibit 12" in findings[0].detail
    assert "Discharge Summary" in findings[0].detail


def test_the_duplicate_pair_hashes_identically():
    """Planted defect 7. A6 will use this; A1 has to make it true first."""
    _, register, _, _ = _load(CORPUS / "P2-demo", "P2")
    by_file = {e.filename: e for e in register.exhibits_for(PARALEGAL, "P2")}
    assert (by_file["E02_er_record.txt"].content_hash
            == by_file["E92_beacon_ed_copy.txt"].content_hash)


def test_the_exhibit_index_is_read_from_the_letter():
    index = parse_exhibit_index(
        (CORPUS / "P2-demo" / "letter.txt").read_text(encoding="utf-8"))
    assert len(index) == 12
    assert index[1].startswith("Traffic Crash Report")


# --- exceptions -----------------------------------------------------------

def test_p3_quarantines_the_unreadable_file_and_keeps_going():
    """The rest of the package must still register (FR-01)."""
    _, register, registry, _ = _load(CORPUS / "P3-hard", "P3")
    exhibits = {e.filename: e for e in register.exhibits_for(PARALEGAL, "P3")}
    bad = exhibits["E06_scanned_page.bin"]
    assert bad.status is ExhibitStatus.QUARANTINED
    assert bad.quarantine_reason
    good = [e for e in exhibits.values()
            if e.status is ExhibitStatus.REGISTERED]
    assert len(good) == 5
    findings = [f for f in register.findings_for(PARALEGAL, "P3")
                if f.finding_type is FindingType.UNREADABLE_EXHIBIT]
    assert len(findings) == 1


def test_a_quarantined_exhibit_serves_no_content():
    """Nothing downstream can cite a file that could not be read."""
    _, register, registry, _ = _load(CORPUS / "P3-hard", "P3")
    bad = next(e for e in register.exhibits_for(PARALEGAL, "P3")
               if e.status is ExhibitStatus.QUARANTINED)
    with pytest.raises(KeyError):
        registry.content(PARALEGAL, bad)


def test_the_clean_package_raises_nothing():
    """P1. An absence of findings, which is not the same as a clean bill."""
    _, register, _, _ = _load(CORPUS / "P1-clean", "P1")
    assert register.findings_for(PARALEGAL, "P1") == []
    assert len(register.exhibits_for(PARALEGAL, "P1")) == 4


# --- the record -----------------------------------------------------------

def test_registration_is_recorded_event_by_event():
    _, _, _, audit = _load(CORPUS / "P2-demo", "P2")
    actions = audit.count_by("action")
    assert actions["register_package"] == 1
    assert actions["register_exhibit"] == 15
    assert actions["add_statement"] == 38
