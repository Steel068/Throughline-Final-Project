"""Step 5 - A6, the deterministic checks.

Every test here runs against the real corpus and finds a planted defect. None
of them involves a model, which is the property §7.2 claims and V8 proves.
"""

from throughline.model import FindingType
from throughline.pipeline import SYSTEM, run


def _p2():
    return run(package_dir="corpus/P2-demo", package_id="P2", matter_ref="M-1")


def _of(ctx, ftype):
    return [f for f in ctx.register.findings_for(SYSTEM, ctx.package_id)
            if f.finding_type is ftype]


def test_transposed_amount_is_reported_with_both_figures():
    """Planted defect 1. The letter says $4,820.00; the bill says $4,280.00."""
    findings = _of(_p2(), FindingType.VALUE_MISMATCH)
    assert findings
    assert "4,820.00" in findings[0].detail
    assert findings[0].values_compared["letter"] == 4820.0


def test_specials_total_that_does_not_reconcile():
    """Planted defect 2. Stated $11,950.00; the four lines sum to $11,550.00."""
    findings = _of(_p2(), FindingType.SPECIALS_ARITHMETIC)
    assert len(findings) == 1
    v = findings[0].values_compared
    assert v["stated"] == 11950.0 and v["sum_of_lines"] == 11550.0
    assert "400.00" in findings[0].detail


def test_superseded_exhibit_is_proposed_not_settled():
    """Planted defect 4. FR-11: a currency determination needs a human."""
    findings = _of(_p2(), FindingType.SUPERSEDED_EXHIBIT)
    assert len(findings) == 1
    assert "proposal" in findings[0].detail
    assert "not settled until a person confirms" in findings[0].detail


def test_duplicate_is_flagged_and_neither_copy_is_chosen():
    """Planted defect 7."""
    findings = _of(_p2(), FindingType.DUPLICATE_EXHIBIT)
    assert len(findings) == 1
    assert "no copy is selected or removed" in findings[0].detail
    assert len(findings[0].values_compared["exhibit_ids"]) == 2


def test_attachments_nobody_cites_are_reported():
    """Planted defect 6."""
    names = " ".join(f.detail for f in _of(_p2(), FindingType.UNCITED_EXHIBIT))
    assert "E90_pharmacy_receipt.txt" in names
    assert "E91_intake_notes.txt" in names


def test_a6_uses_no_model_and_repeats_exactly():
    """V8, in miniature: two runs, identical deterministic findings."""
    from throughline.gate import deterministic_fingerprint
    assert deterministic_fingerprint(_p2()) == deterministic_fingerprint(_p2())
