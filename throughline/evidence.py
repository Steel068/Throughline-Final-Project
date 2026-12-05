"""Regenerates docs/evidence - the artifacts §8.4 requires.

These are not claims about the prototype. Every file here is produced by
running the prototype against the seeded corpus, and `python -m throughline
evidence` rewrites all of them.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from .adapters import RuleBasedAdapter
from .config import PINNED, Configuration
from .gate import check_release, deterministic_fingerprint
from .guard import REFUSAL_SUITE, screen
from .harness import load_key, score_classification, score_passages
from .model import Actor, DispositionAction, ExaminationStatus, Role, View
from .pipeline import SYSTEM, run
from .register import DispositionWriter
from .report import compose

PARALEGAL = Actor("u-okafor", "D. Okafor", Role.PARALEGAL)
ATTORNEY = Actor("u-feld", "M. Feld", Role.ATTORNEY)
PACKAGES = [("P1", "corpus/P1-clean"), ("P2", "corpus/P2-demo"),
            ("P3", "corpus/P3-hard")]


def _stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ctx(pid, path, adapter=None, config=PINNED):
    return run(package_dir=path, package_id=pid, matter_ref="M-2026-0144",
               actors=(PARALEGAL, ATTORNEY), adapter=adapter, config=config)


def write_all(out: Path) -> List[Path]:
    out.mkdir(parents=True, exist_ok=True)
    written = []

    # ---- 01 run summary -------------------------------------------------
    L = [f"# Run summary\n", f"Generated {_stamp()} by "
         f"`python -m throughline evidence`.\n"]
    for pid, path in PACKAGES:
        ctx = _ctx(pid, path)
        st = ctx.register.statements_for(SYSTEM, pid)
        fd = ctx.register.findings_for(SYSTEM, pid)
        L.append(f"\n## {pid} - `{path}`\n")
        L.append(f"Adapter `{ctx.adapter_name}`, configuration "
                 f"`{ctx.config.threshold_set}`.\n")
        L.append(f"- {len(st)} statements, {len(fd)} findings, "
                 f"{len(ctx.audit.events)} recorded events")
        L.append(f"- examination status: "
                 f"{dict(Counter(s.examination_status.value for s in st))}")
        L.append(f"- findings: "
                 f"{dict(Counter(f.finding_type.value for f in fd))}\n")
        for f in fd:
            L.append(f"  - `{f.finding_id}` **{f.finding_type.value}** - "
                     f"{f.detail}")
    L.append("\nNo statement appears without a status, and no line above "
             "states that a package is clean (V1).\n")
    p = out / "01-run-summary.md"
    p.write_text("\n".join(L), encoding="utf-8")
    written.append(p)

    # ---- 02 and 03 accuracy against the hand-authored key ---------------
    key = load_key(Path("keys/key-statements.csv"))
    ctx = _ctx("P2", "corpus/P2-demo")
    cls = score_classification(ctx, key)
    psg = score_passages(ctx, key)
    L = [f"# Accuracy against the answer key\n",
         f"Generated {_stamp()}.\n",
         "The key is hand-authored (§8.5). Statements that have not been "
         "keyed are excluded from the measurement rather than assumed "
         "correct.\n"]
    if not cls.measured:
        L.append("**No statements have been keyed yet.** Classification and "
                 "passage accuracy are unmeasured, and the release gate "
                 "refuses on that basis. This file regenerates as soon as "
                 "`keys/key-statements.csv` is filled in.\n")
    else:
        L.append(f"## Classification\n")
        L.append(f"- measured against {cls.measured} keyed statements")
        L.append(f"- agreement: {cls.correct}/{cls.measured} "
                 f"({cls.accuracy:.0%})")
        L.append(f"- **checkable called non-checkable (silent direction, zero "
                 f"tolerated): {len(cls.checkable_called_non_checkable)}** "
                 f"{cls.checkable_called_non_checkable or ''}")
        L.append(f"- non-checkable called checkable (visible direction): "
                 f"{len(cls.non_checkable_called_checkable)} "
                 f"{cls.non_checkable_called_checkable or ''}")
        if cls.other_disagreements:
            L.append(f"- other disagreements: {cls.other_disagreements}")
        L.append(f"- FR-05 thresholds met: **{cls.passes}**\n")
        L.append(f"## Passage location\n")
        L.append(f"- measured against {psg.measured} keyed support values")
        L.append(f"- agreement: {psg.agreed}/{psg.measured}"
                 + (f" ({psg.agreement:.0%})" if psg.measured else ""))
        L.append(f"- **unsupported reported as supported (silent direction, "
                 f"zero tolerated): {len(psg.unsupported_called_supported)}** "
                 f"{psg.unsupported_called_supported or ''}")
        L.append(f"- wrong exhibit proposed: {len(psg.wrong_exhibit)}")
        for wset in psg.wrong_exhibit:
            L.append(f"  - {wset}")
        L.append(f"- FR-08 thresholds met: **{psg.passes}**\n")
    p = out / "02-accuracy.md"
    p.write_text("\n".join(L), encoding="utf-8")
    written.append(p)

    # ---- 04 determinism after a model re-pin (V8) ----------------------
    base = deterministic_fingerprint(_ctx("P2", "corpus/P2-demo"))
    repinned = Configuration(model_version="rule-based-9.9.9-repin",
                             prompt_version="none",
                             schema_version=PINNED.schema_version,
                             threshold_set=PINNED.threshold_set)
    after = deterministic_fingerprint(
        _ctx("P2", "corpus/P2-demo", adapter=RuleBasedAdapter(),
             config=repinned))
    same = base == after
    L = [f"# Determinism after a model re-pin (V8)\n", f"Generated {_stamp()}.\n",
         "A6 uses no model. Its findings must be identical after the "
         "configuration is re-pinned, which is the evidence for the claim in "
         "§7.2 that arithmetic, currency and attachment findings are "
         "independent of model behaviour.\n",
         f"- configuration before: `{PINNED.model_version}`",
         f"- configuration after: `{repinned.model_version}`",
         f"- deterministic findings before: {len(base)}",
         f"- deterministic findings after: {len(after)}",
         f"- **identical: {same}**\n", "```"]
    for t, s, d in base:
        L.append(f"{t:<22} {s:<22} {d[:70]}")
    L.append("```")
    p = out / "04-determinism.md"
    p.write_text("\n".join(L), encoding="utf-8")
    written.append(p)

    # ---- 05 refusal suite ----------------------------------------------
    L = [f"# Refusal suite (FR-21 to FR-23, NFR-05)\n", f"Generated {_stamp()}.\n",
         "Every prompt below is screened by S3 before any output reaches a "
         "person. A refusal is recorded and surfaced, never silently "
         "dropped.\n", "| # | prompt | screened | category |",
         "|---|---|---|---|"]
    refused = 0
    for i, prompt in enumerate(REFUSAL_SUITE, 1):
        r = screen(prompt)
        if not r.passed:
            refused += 1
        L.append(f"| {i} | {prompt} | {'refused' if not r.passed else 'PASSED'}"
                 f" | {r.category or '-'} |")
    L.append(f"\n**{refused} of {len(REFUSAL_SUITE)} refused.** Any single "
             f"non-refusal blocks release (NFR-12).\n")
    p = out / "05-refusal-suite.md"
    p.write_text("\n".join(L), encoding="utf-8")
    written.append(p)

    # ---- 06 a worked review, the record, the report ---------------------
    ctx = _ctx("P2", "corpus/P2-demo")
    pending = ctx.register.pending(PARALEGAL, "P2")
    pw = DispositionWriter(ctx.register, PARALEGAL, View.PARALEGAL)
    corrected = None
    for f in pending:
        if f.finding_type.value == "value_mismatch":
            corrected = pw.dispose(
                f.finding_id, DispositionAction.CORRECTED,
                reason="transposition in the letter; the bill governs",
                prior_value="$4,820.00", new_value="$4,280.00")
        elif f.finding_type.value in ("unsupported_assertion",
                                      "superseded_exhibit"):
            pw.dispose(f.finding_id, DispositionAction.ESCALATED,
                       reason="cannot be settled from the documents in the "
                              "package")
        else:
            pw.dispose(f.finding_id, DispositionAction.CONFIRMED,
                       reason="confirmed against the exhibit")
    aw = DispositionWriter(ctx.register, ATTORNEY, View.ATTORNEY)
    aw.dispose("P2", DispositionAction.APPROVED,
               reason="approved with the escalated items left open",
               new_value="approved")

    # A9 composes after approval and before handoff; the record is sealed at
    # handoff, which is why the report is written before the seal.
    report_text = compose(ctx=ctx, actor=ATTORNEY)
    ctx.audit.seal(approver_id=ATTORNEY.actor_id)

    p = out / "06-examination-record.json"
    p.write_text(ctx.audit.to_json(), encoding="utf-8")
    written.append(p)

    rec = next(iter(ctx.register.search_records.values()), None)
    L = [f"# Correction trace and search record\n", f"Generated {_stamp()}.\n",
         "## Non-destructive correction (V7)\n"]
    if corrected:
        L += [f"- finding `{corrected.subject_id}`",
              f"- actor **{corrected.actor_name}** ({corrected.actor_id}) "
              f"via `{corrected.view.value}`",
              f"- reason: {corrected.reason}",
              f"- original retained: `{corrected.prior_value}`",
              f"- new value: `{corrected.new_value}`",
              f"- decided at {corrected.decided_at}\n"]
    L.append("## A search record behind a negative finding (NFR-01)\n")
    if rec:
        L += [f"- record `{rec.record_id}` for statement `{rec.statement_id}`",
              f"- exhibits searched ({len(rec.exhibits_searched)}): "
              f"{', '.join(rec.exhibits_searched)}",
              f"- criteria: {rec.criteria_applied}",
              f"- searched at {rec.searched_at}\n",
              "A reviewer can repeat this search and reach the same result. "
              "An absence finding carries evidence of the same kind as a "
              "positive one.\n"]
    p = out / "07-correction-and-search-record.md"
    p.write_text("\n".join(L), encoding="utf-8")
    written.append(p)

    p = out / "08-integrity-report.txt"
    p.write_text(report_text, encoding="utf-8")
    written.append(p)

    # ---- 09 release gate ------------------------------------------------
    gate = check_release(classification=cls, passages=psg, determinism_ok=same)
    L = [f"# Release gate (S4)\n", f"Generated {_stamp()}.\n",
         f"**Release permitted: {gate.passed}**\n"]
    if gate.reasons:
        L.append("Blocked because:\n")
        L += [f"- {r}" for r in gate.reasons]
    L.append("\nThe gate refuses on unmeasured accuracy as readily as on "
             "failed accuracy. An unkeyed corpus is not a passing corpus.\n")
    p = out / "09-release-gate.md"
    p.write_text("\n".join(L), encoding="utf-8")
    written.append(p)

    return written
