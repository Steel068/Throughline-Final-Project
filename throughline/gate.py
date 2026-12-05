"""S4 - the release gate.

A configuration change ships only after the seeded-corpus regression passes.
The gate also proves the claim in S7.2 that A6's findings are independent of
model behaviour: re-pin the adapter, re-run, and the deterministic findings
must be identical (V8).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple


def deterministic_fingerprint(ctx) -> List[Tuple[str, str, str]]:
    """The findings A6 raised, in a form that can be compared across runs."""
    from .model import FindingType
    from .pipeline import SYSTEM
    deterministic = {
        FindingType.VALUE_MISMATCH, FindingType.SPECIALS_ARITHMETIC,
        FindingType.SUPERSEDED_EXHIBIT, FindingType.DUPLICATE_EXHIBIT,
        FindingType.UNCITED_EXHIBIT, FindingType.INDEXED_NOT_ATTACHED,
        FindingType.UNREADABLE_EXHIBIT,
    }
    out = [(f.finding_type.value, f.subject, f.detail)
           for f in ctx.register.findings_for(SYSTEM, ctx.package_id)
           if f.finding_type in deterministic]
    return sorted(out)


@dataclass
class GateResult:
    passed: bool
    reasons: List[str]

    def __bool__(self) -> bool:
        return self.passed


def check_release(*, classification, passages, determinism_ok: bool) -> GateResult:
    """FR-05, FR-08 and V8, as a single release decision."""
    reasons: List[str] = []
    if not classification.measured:
        reasons.append("no keyed statements: classification accuracy unmeasured")
    elif not classification.passes:
        if classification.checkable_called_non_checkable:
            reasons.append(
                f"{len(classification.checkable_called_non_checkable)} checkable "
                f"assertions classified non-checkable (zero tolerated)")
        else:
            reasons.append("classification error above the visible-direction ceiling")
    if not passages.measured:
        reasons.append("no keyed support values: passage accuracy unmeasured")
    elif not passages.passes:
        if passages.unsupported_called_supported:
            reasons.append(
                f"{len(passages.unsupported_called_supported)} unsupported "
                f"assertions reported as supported (zero tolerated)")
        else:
            reasons.append(
                f"passage agreement {passages.agreement:.0%} below 90%")
    if not determinism_ok:
        reasons.append("A6 findings changed after a model re-pin")
    return GateResult(passed=not reasons, reasons=reasons)
