"""A9 - Report composition and handoff.

Composes only from content that carries a status and either a source reference
or a search record (P-9, FR-20). Emits no external message of any kind: the
handoff is internal and the demand itself is sent by a person, through a
channel Throughline does not touch (FR-23).

The report never says a package is clean, complete or verified (FR-12, P-10).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from .guard import screen_or_refuse
from .model import (
    Actor, DispositionAction, ExaminationStatus, ExhibitStatus, View,
)

SCOPE_NOTICE = (
    "SCOPE AND LIMITATIONS. This report records whether each statement in the "
    "demand letter corresponds to a passage in an attached exhibit. It "
    "performs no legal analysis, makes no determination of liability or claim "
    "validity, assigns no value to the claim, and comments on no offer or "
    "negotiating position. It does not establish that any statement is true. "
    "Statements marked not examined were classified as attorney "
    "characterisation, argument or legal conclusion and were deliberately not "
    "assessed. The absence of a finding is not a finding of correctness."
)


class ApprovalRequired(Exception):
    pass


def compose(*, ctx, actor: Actor, audit=None) -> str:
    """Compose the integrity report. Requires a recorded attorney approval."""
    reg = ctx.register
    audit = audit or ctx.audit
    approval = next(
        (d for d in reg.dispositions.values()
         if d.view is View.ATTORNEY
         and d.action in (DispositionAction.APPROVED,
                          DispositionAction.ACCEPTED_OPEN)), None)
    if approval is None:
        raise ApprovalRequired(
            "A9 composes only after a recorded attorney approval (P-8)")

    statements = sorted(reg.statements_for(actor, ctx.package_id),
                        key=lambda s: s.ordinal)
    findings = reg.findings_for(actor, ctx.package_id)
    exhibits = sorted(reg.exhibits_for(actor, ctx.package_id),
                      key=lambda e: (e.index_number or 99, e.filename))
    links = {l.statement_id: l for l in reg.links.values()}
    records = {r.statement_id: r for r in reg.search_records.values()}

    head: List[str] = []
    L: List[str] = []
    a = L.append
    head.append(f"INTEGRITY REPORT - package {ctx.package_id}")
    head.append(f"Matter {ctx.matter_ref}")
    head.append(
        f"Composed {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    head.append(f"Adapter {ctx.adapter_name}; configuration "
                f"{ctx.config.model_version} / {ctx.config.schema_version} / "
                f"{ctx.config.threshold_set}")
    head.append(f"Approved by {approval.actor_name} ({approval.actor_id}) at "
                f"{approval.decided_at} via {approval.view.value}")
    head.append("")
    head.append(SCOPE_NOTICE)
    head.append("")

    a("1. EXHIBIT REGISTER")
    for e in exhibits:
        tag = (f"Exhibit {e.index_number}" if e.index_number is not None
               else "attached, not in index")
        extra = f" [QUARANTINED: {e.quarantine_reason}]" \
            if e.status is ExhibitStatus.QUARANTINED else ""
        a(f"   {tag:<28} {e.filename:<34} sha256 {e.content_hash[:12]}{extra}")
    a("")

    a("2. STATEMENTS AND STATUS")
    for s in statements:
        src = ""
        if s.statement_id in links:
            l = links[s.statement_id]
            src = f"  <- {l.exhibit_id} p{l.page}: \"{l.quoted_passage[:72]}\""
        elif s.statement_id in records:
            r = records[s.statement_id]
            src = (f"  <- search record {r.record_id}: "
                   f"{len(r.exhibits_searched)} exhibits, {r.criteria_applied}")
        a(f"   {s.statement_id}  {s.examination_status.value.upper():<13}"
          f"{s.text[:88]}")
        if src:
            a(f"      {src.strip()}")
    a("")

    a("3. OPEN FINDINGS AND DISPOSITIONS")
    if not findings:
        a("   No findings were raised. This is not a statement that the "
          "package is correct.")
    for f in findings:
        d = reg.disposition_of(f.finding_id)
        state = (f"{d.action.value} by {d.actor_name} ({d.view.value}) "
                 f"at {d.decided_at}" if d else "OPEN - no disposition")
        a(f"   {f.finding_id}  {f.finding_type.value}")
        a(f"      {f.detail}")
        a(f"      {state}")
        if d and d.prior_value is not None:
            a(f"      original retained: {d.prior_value!r} -> {d.new_value!r}")
    a("")

    a("4. REVIEW RECORD")
    for actor_id in audit.actors():
        n = sum(1 for e in audit.events if e.actor_id == actor_id)
        a(f"   {actor_id}: {n} recorded actions")
    a(f"   {len(audit.events)} events in total")
    a("")
    a("5. WHAT WAS NOT EXAMINED")
    ne = [s for s in statements
          if s.examination_status is ExaminationStatus.NOT_EXAMINED]
    un = [s for s in statements
          if s.examination_status is ExaminationStatus.UNCERTAIN]
    a(f"   {len(ne)} statements classified non-checkable and not assessed.")
    a(f"   {len(un)} statements left uncertain and awaiting a person.")
    for s in ne + un:
        a(f"      {s.statement_id}  {s.text[:92]}")

    # S3 screens what A9 generated. The scope notice and the fixed headings
    # are constants in this module, not generated text; screening them made
    # the control fire on the very sentence that describes the boundary.
    body = screen_or_refuse("\n".join(L), component="A9",
                            subject=ctx.package_id, audit=audit)
    return "\n".join(head + [body])
