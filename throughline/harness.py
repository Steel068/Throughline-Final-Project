"""Accuracy measurement against the hand-authored answer key.

The key is ground truth and is not generated (§8.5). Where a statement has not
been keyed, it is excluded from the measurement rather than assumed correct,
and the report says how many were measured.

Both error directions are counted separately, because they are not equally
harmful. A checkable assertion classified non-checkable leaves the examination
unreported and no reviewer can catch it. The opposite error produces a visible
flag a reviewer rejects in seconds.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .model import Classification, ExaminationStatus


@dataclass
class KeyRow:
    statement_id: str
    package: str
    classification: Optional[str]
    support: Optional[str]
    exhibit: Optional[str]
    passage: Optional[str]


def load_key(path) -> Dict[str, KeyRow]:
    out: Dict[str, KeyRow] = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            c = (r.get("classification") or "").strip().lower().replace("-", "_")
            if not c:
                continue                      # not yet keyed: excluded
            out[r["statement_id"]] = KeyRow(
                statement_id=r["statement_id"], package=r.get("package", ""),
                classification=c,
                support=(r.get("support") or "").strip().lower() or None,
                exhibit=(r.get("exhibit") or "").strip() or None,
                passage=(r.get("passage") or "").strip() or None)
    return out


@dataclass
class ClassificationResult:
    measured: int = 0
    correct: int = 0
    # the silent direction: truly checkable, called non-checkable
    checkable_called_non_checkable: List[str] = field(default_factory=list)
    # the visible direction: truly non-checkable, called checkable
    non_checkable_called_checkable: List[str] = field(default_factory=list)
    other_disagreements: List[str] = field(default_factory=list)

    @property
    def accuracy(self) -> Optional[float]:
        return self.correct / self.measured if self.measured else None

    @property
    def passes(self) -> bool:
        """FR-05. Zero tolerance on the silent direction; one in twenty on the
        visible one."""
        if not self.measured:
            return False
        if self.checkable_called_non_checkable:
            return False
        return len(self.non_checkable_called_checkable) <= max(
            1, self.measured // 20)


@dataclass
class PassageResult:
    measured: int = 0
    agreed: int = 0
    # the silent direction: truly unsupported, reported supported
    unsupported_called_supported: List[str] = field(default_factory=list)
    wrong_exhibit: List[str] = field(default_factory=list)

    @property
    def agreement(self) -> Optional[float]:
        return self.agreed / self.measured if self.measured else None

    @property
    def passes(self) -> bool:
        """FR-08. Zero false-supported findings; nine in ten exact agreement."""
        if not self.measured:
            return False
        if self.unsupported_called_supported:
            return False
        return (self.agreement or 0) >= 0.90


def score_classification(ctx, key: Dict[str, KeyRow]) -> ClassificationResult:
    from .pipeline import SYSTEM
    res = ClassificationResult()
    for st in ctx.register.statements_for(SYSTEM, ctx.package_id):
        k = key.get(st.statement_id)
        if not k or st.classification is None:
            continue
        res.measured += 1
        got = st.classification.value
        want = k.classification
        if got == want:
            res.correct += 1
        elif want == Classification.CHECKABLE.value and got == Classification.NON_CHECKABLE.value:
            res.checkable_called_non_checkable.append(st.statement_id)
        elif want == Classification.NON_CHECKABLE.value and got == Classification.CHECKABLE.value:
            res.non_checkable_called_checkable.append(st.statement_id)
        else:
            res.other_disagreements.append(f"{st.statement_id}: want {want}, got {got}")
    return res


def score_passages(ctx, key: Dict[str, KeyRow]) -> PassageResult:
    from .pipeline import SYSTEM
    res = PassageResult()
    links = {l.statement_id: l for l in ctx.register.links.values()}
    for st in ctx.register.statements_for(SYSTEM, ctx.package_id):
        k = key.get(st.statement_id)
        if not k or k.classification != Classification.CHECKABLE.value:
            continue
        if not k.support:
            continue
        res.measured += 1
        link = links.get(st.statement_id)
        if k.support == "unsupported":
            if link is not None:
                res.unsupported_called_supported.append(st.statement_id)
            else:
                res.agreed += 1
            continue
        # keyed as supported or mismatched: a passage should have been found
        if link is None:
            res.wrong_exhibit.append(f"{st.statement_id}: no link proposed")
        elif k.exhibit and k.exhibit.split("_")[0] not in link.exhibit_id:
            res.wrong_exhibit.append(
                f"{st.statement_id}: key says {k.exhibit}, "
                f"proposed {link.exhibit_id}")
        else:
            res.agreed += 1
    return res
