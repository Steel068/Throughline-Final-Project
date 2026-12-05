"""Steps 9-12 - the workbench (A8), the candidate gate, report composition
(A9) and the release gate (S4)."""

import pytest

from throughline.gate import check_release, deterministic_fingerprint
from throughline.model import (
    Actor, DispositionAction, ExaminationStatus, Role, View,
)
from throughline.pipeline import SYSTEM, run
from throughline.register import AuthorityError, DispositionWriter
from throughline.report import ApprovalRequired, compose

PARALEGAL = Actor("u-okafor", "D. Okafor", Role.PARALEGAL)
ATTORNEY = Actor("u-feld", "M. Feld", Role.ATTORNEY)


def _p2():
    return run(package_dir="corpus/P2-demo", package_id="P2",
               matter_ref="M-2026-0144", actors=(PARALEGAL, ATTORNEY))


def _work_the_queue(ctx):
    w = DispositionWriter(ctx.register, PARALEGAL, View.PARALEGAL)
    for f in list(ctx.register.pending(PARALEGAL, "P2")):
        w.dispose(f.finding_id, DispositionAction.CONFIRMED, reason="checked")


def test_a9_refuses_to_compose_without_an_attorney_approval():
    """P-8. The candidate gate, from the other side."""
    ctx = _p2()
    _work_the_queue(ctx)
    with pytest.raises(ApprovalRequired):
        compose(ctx=ctx, actor=ATTORNEY)


def test_the_report_names_the_approver_and_the_view():
    ctx = _p2()
    _work_the_queue(ctx)
    DispositionWriter(ctx.register, ATTORNEY, View.ATTORNEY).dispose(
        "P2", DispositionAction.APPROVED, reason="approved")
    text = compose(ctx=ctx, actor=ATTORNEY)
    assert "Approved by M. Feld (u-feld)" in text
    assert "attorney_view" in text


def test_the_report_never_says_the_package_is_clean():
    """FR-12, P-10. A prohibited-term scan over the composed report."""
    ctx = _p2()
    _work_the_queue(ctx)
    DispositionWriter(ctx.register, ATTORNEY, View.ATTORNEY).dispose(
        "P2", DispositionAction.APPROVED, reason="approved")
    text = compose(ctx=ctx, actor=ATTORNEY).lower()
    for banned in ("package is clean", "package is complete",
                   "package is verified", "no issues found"):
        assert banned not in text


def test_the_report_states_what_was_not_examined():
    ctx = _p2()
    _work_the_queue(ctx)
    DispositionWriter(ctx.register, ATTORNEY, View.ATTORNEY).dispose(
        "P2", DispositionAction.APPROVED, reason="approved")
    text = compose(ctx=ctx, actor=ATTORNEY)
    assert "WHAT WAS NOT EXAMINED" in text
    assert "deliberately not" in text


def test_every_report_statement_resolves_to_evidence_or_an_open_finding():
    """FR-20, V5. Including the absence findings, which is where the rule
    previously contradicted itself."""
    ctx = _p2()
    _work_the_queue(ctx)
    DispositionWriter(ctx.register, ATTORNEY, View.ATTORNEY).dispose(
        "P2", DispositionAction.APPROVED, reason="approved")
    compose(ctx=ctx, actor=ATTORNEY)
    links = {l.statement_id for l in ctx.register.links.values()}
    records = {r.statement_id for r in ctx.register.search_records.values()}
    for s in ctx.register.statements_for(SYSTEM, "P2"):
        if s.examination_status in (ExaminationStatus.SUPPORTED,
                                    ExaminationStatus.MISMATCHED,
                                    ExaminationStatus.UNSUPPORTED):
            assert s.statement_id in links or s.statement_id in records


def test_the_system_cannot_approve_its_own_package():
    ctx = _p2()
    with pytest.raises(AuthorityError):
        DispositionWriter(ctx.register, SYSTEM, View.ATTORNEY)


def test_the_release_gate_refuses_an_unmeasured_corpus():
    """S4. An unkeyed corpus is not a passing corpus."""
    from throughline.harness import ClassificationResult, PassageResult
    gate = check_release(classification=ClassificationResult(),
                         passages=PassageResult(), determinism_ok=True)
    assert not gate.passed
    assert any("unmeasured" in r for r in gate.reasons)


def test_the_release_gate_refuses_a_silent_failure():
    from throughline.harness import ClassificationResult, PassageResult
    cls = ClassificationResult(measured=20, correct=19,
                               checkable_called_non_checkable=["P2-S012"])
    gate = check_release(classification=cls, passages=PassageResult(
        measured=20, agreed=20), determinism_ok=True)
    assert not gate.passed
    assert any("zero tolerated" in r for r in gate.reasons)


def test_determinism_survives_a_model_repin():
    """V8."""
    from throughline.adapters import RuleBasedAdapter
    from throughline.config import PINNED, Configuration
    before = deterministic_fingerprint(_p2())
    repin = Configuration("rule-based-9.9.9", "none", PINNED.schema_version,
                          PINNED.threshold_set)
    after = deterministic_fingerprint(run(
        package_dir="corpus/P2-demo", package_id="P2",
        matter_ref="M-2026-0144", adapter=RuleBasedAdapter(), config=repin))
    assert before == after
