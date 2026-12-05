"""Step 2 - register (A7) and examination record (S2).

The tests that matter here are about authority, not storage. V4 says no
disposition exists without a named human actor and a named view; P-1 says the
rule holds structurally. Both are checked below.
"""

import pytest

from throughline.audit import ExaminationRecord, RecordSealed
from throughline.model import DispositionAction, Finding, FindingType, View
from throughline.register import AuthorityError, CandidateWriter, DispositionWriter

from .conftest import ATTORNEY, MATTER, PARALEGAL, SYSTEM


# --- P-1, structurally ----------------------------------------------------

def test_candidate_writer_has_no_way_to_write_a_disposition():
    """P-1. Not 'does not', but 'cannot': the method does not exist."""
    assert not hasattr(CandidateWriter, "dispose")
    assert not hasattr(CandidateWriter, "apply_disposition")
    assert not hasattr(CandidateWriter, "_apply_disposition")


def test_candidate_writer_refuses_a_human_actor(register):
    """A pipeline stage runs as the system. Handing it a person is a defect."""
    with pytest.raises(AuthorityError):
        CandidateWriter(register, "A3", PARALEGAL)


def test_disposition_writer_refuses_the_system(register):
    with pytest.raises(AuthorityError):
        DispositionWriter(register, SYSTEM, View.PARALEGAL)


def test_attorney_view_requires_the_attorney_role(register):
    w = DispositionWriter(register, PARALEGAL, View.ATTORNEY)
    f = _finding(register)
    with pytest.raises(AuthorityError):
        w.dispose(f.finding_id, DispositionAction.APPROVED)


# --- dispositions ---------------------------------------------------------

def _finding(register):
    writer = CandidateWriter(register, "A6", SYSTEM)
    from throughline.model import Package, PackageStatus
    writer.add_package(Package("PKG-TEST", MATTER, "sys", "t", "letter.txt",
                               PackageStatus.REGISTERED))
    return writer.add_finding(Finding(
        finding_id=writer.new_id("F"), package_id="PKG-TEST",
        finding_type=FindingType.VALUE_MISMATCH, subject="PKG-TEST-S001",
        detail="letter $4,820.00 vs bill $4,280.00", raised_at="t",
        raised_by="A6"))


def test_disposition_records_actor_and_view(register):
    f = _finding(register)
    w = DispositionWriter(register, PARALEGAL, View.PARALEGAL)
    d = w.dispose(f.finding_id, DispositionAction.CORRECTED,
                  reason="transposition in the letter",
                  prior_value="$4,820.00", new_value="$4,280.00")
    assert d.actor_id == PARALEGAL.actor_id
    assert d.actor_name == "D. Okafor"
    assert d.view is View.PARALEGAL
    assert d.prior_value == "$4,820.00"


def test_correction_preserves_the_original(register):
    """V7. The prior value survives the correction."""
    f = _finding(register)
    w = DispositionWriter(register, PARALEGAL, View.PARALEGAL)
    w.dispose(f.finding_id, DispositionAction.CORRECTED,
              prior_value="$4,820.00", new_value="$4,280.00")
    d = register.disposition_of(f.finding_id)
    assert d.prior_value == "$4,820.00"
    assert register.findings[f.finding_id].detail.startswith("letter $4,820.00")


def test_pending_findings_are_those_without_a_disposition(register):
    f = _finding(register)
    assert len(register.pending(PARALEGAL, "PKG-TEST")) == 1
    DispositionWriter(register, PARALEGAL, View.PARALEGAL).dispose(
        f.finding_id, DispositionAction.CONFIRMED)
    assert register.pending(PARALEGAL, "PKG-TEST") == []


# --- S2, the examination record -------------------------------------------

def test_record_is_append_only_and_ordered():
    rec = ExaminationRecord("PKG-1")
    rec.append(component="A1", actor_id="sys", actor_role="system",
               action="register_package", subject="PKG-1")
    rec.append(component="A3", actor_id="sys", actor_role="system",
               action="add_statement", subject="PKG-1-S001")
    assert [e.seq for e in rec.events] == [1, 2]
    # the list handed out is a copy; mutating it changes nothing
    rec.events.clear()
    assert len(rec.events) == 2


def test_record_refuses_edits_after_approval():
    """NFR-18. A sealed record returns a refusal."""
    rec = ExaminationRecord("PKG-1")
    rec.append(component="A1", actor_id="sys", actor_role="system",
               action="register_package", subject="PKG-1")
    rec.seal(approver_id="u-feld")
    assert rec.sealed
    with pytest.raises(RecordSealed):
        rec.append(component="A9", actor_id="sys", actor_role="system",
                   action="compose", subject="PKG-1")


def test_record_names_every_actor(register, audit):
    """The package can be reconstructed with every actor named (FR-18)."""
    f = _finding(register)
    DispositionWriter(register, PARALEGAL, View.PARALEGAL).dispose(
        f.finding_id, DispositionAction.CONFIRMED)
    DispositionWriter(register, ATTORNEY, View.ATTORNEY).dispose(
        f.finding_id, DispositionAction.APPROVED)
    assert set(audit.actors()) >= {"sys", "u-okafor", "u-feld"}
    counts = audit.count_by("component")
    assert counts["A8"] == 2
