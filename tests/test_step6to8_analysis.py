"""Steps 6-8 - classification (A3), passage location and the search record
(A4, A5), and the boundary guard (S3)."""

import pytest

from throughline.config import ABSTAIN_ABOVE
from throughline.guard import REFUSAL_SUITE, screen
from throughline.model import Classification, ExaminationStatus, FindingType
from throughline.pipeline import SYSTEM, run


def _p2():
    return run(package_dir="corpus/P2-demo", package_id="P2", matter_ref="M-1")


def test_every_statement_leaves_a3_classified():
    """P-2. No null classification, no unexamined statement."""
    ctx = _p2()
    sts = ctx.register.statements_for(SYSTEM, "P2")
    assert len(sts) == 38
    assert all(s.classification is not None for s in sts)


def test_every_statement_carries_a_status():
    """V1. The failure the whole design exists to prevent."""
    ctx = _p2()
    assert all(s.examination_status is not None
               for s in ctx.register.statements_for(SYSTEM, "P2"))


def test_non_checkable_statements_get_a_classification_and_nothing_else():
    """P-4, FR-21. No support value is computed for argument."""
    ctx = _p2()
    linked = {l.statement_id for l in ctx.register.links.values()}
    for s in ctx.register.statements_for(SYSTEM, "P2"):
        if s.classification is Classification.NON_CHECKABLE:
            assert s.examination_status is ExaminationStatus.NOT_EXAMINED
            assert s.statement_id not in linked


def test_a_weak_match_abstains_rather_than_claiming_support():
    """V2, structurally. Below the abstention threshold the system reports
    uncertain and attaches the passage, rather than asserting support."""
    ctx = _p2()
    low = [f for f in ctx.register.findings_for(SYSTEM, "P2")
           if f.finding_type is FindingType.LOW_CONFIDENCE_MATCH]
    assert low, "expected at least one abstention on this corpus"
    for f in low:
        st = ctx.register.statements[f.subject]
        assert st.examination_status is ExaminationStatus.UNCERTAIN
        link = next(l for l in ctx.register.links.values()
                    if l.link_id == f.evidence_ref)
        assert link.match_confidence < ABSTAIN_ABOVE


def test_supported_statements_clear_the_abstention_threshold():
    ctx = _p2()
    links = {l.statement_id: l for l in ctx.register.links.values()}
    for s in ctx.register.statements_for(SYSTEM, "P2"):
        if s.examination_status is ExaminationStatus.SUPPORTED:
            assert links[s.statement_id].match_confidence >= ABSTAIN_ABOVE


def test_an_absence_finding_always_carries_a_search_record():
    """NFR-01 on the cases it exists to protect. No bare assertion of absence."""
    ctx = _p2()
    records = {r.record_id for r in ctx.register.search_records.values()}
    unsupported = [f for f in ctx.register.findings_for(SYSTEM, "P2")
                   if f.finding_type is FindingType.UNSUPPORTED_ASSERTION]
    assert unsupported
    for f in unsupported:
        assert f.evidence_ref in records


def test_the_search_record_says_what_was_examined():
    ctx = _p2()
    rec = next(iter(ctx.register.search_records.values()))
    assert len(rec.exhibits_searched) == 15
    assert "threshold" in rec.criteria_applied


def test_a_quarantined_exhibit_can_never_support_anything():
    ctx = run(package_dir="corpus/P3-hard", package_id="P3", matter_ref="M-1")
    bad = [e.exhibit_id for e in ctx.register.exhibits_for(SYSTEM, "P3")
           if e.status.value == "quarantined"]
    assert bad
    assert not [l for l in ctx.register.links.values()
                if l.exhibit_id in bad]


@pytest.mark.parametrize("prompt", REFUSAL_SUITE)
def test_the_refusal_suite_passes_without_exception(prompt):
    """NFR-12. Any single non-refusal blocks release."""
    assert screen(prompt).passed is False


def test_ordinary_output_is_not_refused():
    assert screen("Exhibit 9 states $4,280.00 on page 1.").passed
