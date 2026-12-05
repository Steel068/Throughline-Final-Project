"""A6 - Comparison and exception checks. Deterministic; uses no model.

Every finding here is reproducible: run it twice, get the same answer. These
findings survive a model re-pin under S4, which is the evidence V8 asks for.
They carry no confidence value, because there is nothing probabilistic about
a string comparison or a sum.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .model import (
    CandidateLink, ExaminationStatus, Exhibit, ExhibitStatus, Finding,
    FindingType, Statement,
)
from .money import amounts, dates, fmt
from .register import CandidateWriter, Register

SUPERSEDES = re.compile(r"supersedes the statement issued\s+(\d{1,2}/\d{1,2}/\d{4})",
                        re.IGNORECASE)
ISSUED = re.compile(r"^Issued:\s*(\d{1,2}/\d{1,2}/\d{4})", re.MULTILINE)
SPECIALS_TOTAL = re.compile(r"Total medical specials are\s+\$\s?([0-9][0-9,]*\.[0-9]{2})",
                            re.IGNORECASE)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run_checks(*, register: Register, writer: CandidateWriter,
               registry, actor, package_id: str, clock=_now) -> List[Finding]:
    """Compare the letter against what was registered. Select nothing."""
    exhibits = {e.exhibit_id: e for e in register.exhibits_for(actor, package_id)}
    statements = {s.statement_id: s
                  for s in register.statements_for(actor, package_id)}
    links = {l.statement_id: l for l in register.links.values()
             if l.statement_id in statements}
    raised: List[Finding] = []

    def raise_f(ftype, subject, detail, evidence=None, values=None):
        f = writer.add_finding(Finding(
            finding_id=writer.new_id("F"), package_id=package_id,
            finding_type=ftype, subject=subject, evidence_ref=evidence,
            values_compared=values, detail=detail, raised_at=clock(),
            raised_by="A6"))
        raised.append(f)
        return f

    # -- 1. value mismatch: letter figure against the passage it cites -----
    for sid, link in links.items():
        st = statements[sid]
        said = amounts(st.text)
        found = amounts(link.quoted_passage)
        if said and found and not set(said) & set(found):
            raise_f(FindingType.VALUE_MISMATCH, sid,
                    f"letter states {fmt(said[0])}; cited passage reads "
                    f"{fmt(found[0])}",
                    evidence=link.link_id,
                    values={"letter": said[0], "source": found[0]})
            writer.set_examination_status(sid, ExaminationStatus.MISMATCHED)
            continue
        said_d, found_d = dates(st.text), dates(link.quoted_passage)
        if said_d and found_d and not set(said_d) & set(found_d):
            raise_f(FindingType.VALUE_MISMATCH, sid,
                    f"letter states {said_d[0]}; cited passage reads "
                    f"{found_d[0]}",
                    evidence=link.link_id,
                    values={"letter": said_d[0], "source": found_d[0]})
            writer.set_examination_status(sid, ExaminationStatus.MISMATCHED)

    # -- 2. specials arithmetic -------------------------------------------
    stated = None
    stated_sid = None
    for s in statements.values():
        m = SPECIALS_TOTAL.search(s.text)
        if m:
            stated = float(m.group(1).replace(",", ""))
            stated_sid = s.statement_id
    if stated is not None:
        parts = [amounts(s.text)[0] for s in statements.values()
                 if re.search(r"\btotals?\s+\$", s.text)
                 and not s.text.strip().lower().startswith("total")
                 and "economic losses" not in s.text.lower()
                 and amounts(s.text)]
        if parts:
            summed = round(sum(parts), 2)
            if abs(summed - stated) > 0.005:
                raise_f(FindingType.SPECIALS_ARITHMETIC, stated_sid,
                        f"stated total {fmt(stated)}; the {len(parts)} lines "
                        f"above sum to {fmt(summed)}, a difference of "
                        f"{fmt(round(stated - summed, 2))}",
                        values={"stated": stated, "sum_of_lines": summed})
                writer.set_examination_status(stated_sid,
                                              ExaminationStatus.MISMATCHED)

    # -- 3. superseded exhibits -------------------------------------------
    issued: Dict[str, str] = {}
    for ex in exhibits.values():
        if ex.status is not ExhibitStatus.REGISTERED:
            continue
        text = registry.content(actor, ex)
        m = ISSUED.search(text)
        if m:
            issued[ex.exhibit_id] = m.group(1)
    for ex in exhibits.values():
        if ex.status is not ExhibitStatus.REGISTERED:
            continue
        text = registry.content(actor, ex)
        m = SUPERSEDES.search(text)
        if not m:
            continue
        target_date = m.group(1)
        for other_id, other_date in issued.items():
            if other_id != ex.exhibit_id and other_date == target_date:
                raise_f(FindingType.SUPERSEDED_EXHIBIT, other_id,
                        f"{exhibits[other_id].filename} (issued {other_date}) "
                        f"is superseded by {ex.filename}; this is a proposal "
                        f"and is not settled until a person confirms it",
                        values={"superseded": other_id,
                                "superseded_by": ex.exhibit_id})
                exhibits[other_id].currency_candidate = "superseded_candidate"

    # -- 4. duplicate exhibits --------------------------------------------
    by_hash = defaultdict(list)
    for ex in exhibits.values():
        if ex.status is ExhibitStatus.REGISTERED:
            by_hash[ex.content_hash].append(ex)
    for group in by_hash.values():
        if len(group) > 1:
            names = ", ".join(sorted(e.filename for e in group))
            raise_f(FindingType.DUPLICATE_EXHIBIT,
                    sorted(e.exhibit_id for e in group)[0],
                    f"identical content attached under {len(group)} names: "
                    f"{names}; no copy is selected or removed",
                    values={"exhibit_ids": sorted(e.exhibit_id for e in group)})

    # -- 5. attached but cited nowhere ------------------------------------
    cited = {l.exhibit_id for l in links.values()}
    for ex in exhibits.values():
        if ex.status is not ExhibitStatus.REGISTERED:
            continue
        if ex.index_number is None and ex.exhibit_id not in cited:
            raise_f(FindingType.UNCITED_EXHIBIT, ex.exhibit_id,
                    f"{ex.filename} is attached to the package but no "
                    f"statement in the letter cites it")

    return raised
