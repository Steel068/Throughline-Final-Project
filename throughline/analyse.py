"""A3 - Segmentation and classification, and A4/A5 - passage location and the
search record.

A3 sets CANDIDATE only; it cannot write a disposition, because the writer it
is given has no method for one. A4 has two outputs: a candidate link, or a
search trace handed to A5, which records what was examined and attaches that
record to an absence finding. Without A5 the system's most consequential
findings would be the only ones carrying no evidence (NFR-01).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from .adapters import ModelAdapter
from .config import ABSTAIN_ABOVE, Configuration
from .guard import screen_or_refuse
from .model import (
    Actor, CandidateLink, Classification, ExaminationStatus, ExhibitStatus,
    Finding, FindingType, SearchRecord,
)
from .register import CandidateWriter, Register


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def classify_statements(*, register: Register, writer: CandidateWriter,
                        adapter: ModelAdapter, config: Configuration,
                        actor: Actor, package_id: str, audit,
                        clock=_now) -> None:
    """A3. Every statement leaves with exactly one classification (P-2)."""
    for st in register.statements_for(actor, package_id):
        classification, confidence = adapter.classify(st.text)
        prov = config.stamp(writer.new_id("PV"))
        st.classification = classification
        st.classification_confidence = confidence
        st.provenance_id = prov.provenance_id
        # S3 screens generative output before a person sees it
        screen_or_refuse(f"{classification.value}", component="A3",
                         subject=st.statement_id, audit=audit)
        audit.append(component="A3", actor_id="sys", actor_role="system",
                     action="classify", subject=st.statement_id,
                     after=classification.value)
        if classification is Classification.NON_CHECKABLE:
            # P-4: reported as classification and nothing else. No support
            # value is computed for it at any stage.
            writer.set_examination_status(
                st.statement_id, ExaminationStatus.NOT_EXAMINED)
        elif classification is Classification.UNCERTAIN:
            writer.set_examination_status(
                st.statement_id, ExaminationStatus.UNCERTAIN)


def _passages(register: Register, registry, actor: Actor,
              package_id: str) -> List[Tuple[str, int, str]]:
    """Every readable line of every registered exhibit, as a candidate passage."""
    out: List[Tuple[str, int, str]] = []
    for ex in register.exhibits_for(actor, package_id):
        if ex.status is not ExhibitStatus.REGISTERED:
            continue   # a quarantined file can never support anything
        for line in registry.content(actor, ex).splitlines():
            line = line.strip()
            if len(line) > 12:
                out.append((ex.exhibit_id, 1, line))
    return out


def locate_passages(*, register: Register, writer: CandidateWriter,
                    registry, adapter: ModelAdapter, config: Configuration,
                    actor: Actor, package_id: str, audit,
                    clock=_now) -> None:
    """A4 and A5. Every checkable assertion gets a link or an absence finding
    carrying a search record. Neither outcome may be omitted (P-3)."""
    passages = _passages(register, registry, actor, package_id)
    searched = sorted({p[0] for p in passages})

    for st in register.statements_for(actor, package_id):
        if st.classification is not Classification.CHECKABLE:
            continue
        hit = adapter.locate(st.text, passages)
        prov = config.stamp(writer.new_id("PV"))

        if hit is not None:
            exhibit_id, page, passage, confidence = hit
            link = writer.add_link(CandidateLink(
                link_id=writer.new_id("L"), statement_id=st.statement_id,
                exhibit_id=exhibit_id, page=page, quoted_passage=passage,
                match_confidence=confidence, provenance_id=prov.provenance_id))
            if confidence >= ABSTAIN_ABOVE:
                writer.set_examination_status(st.statement_id,
                                              ExaminationStatus.SUPPORTED)
            else:
                # the match is real but weak. Reporting it as support would be
                # a claim the evidence does not carry, so the system abstains
                # and a person decides (P-10, V2).
                writer.set_examination_status(st.statement_id,
                                              ExaminationStatus.UNCERTAIN)
                writer.add_finding(Finding(
                    finding_id=writer.new_id("F"), package_id=package_id,
                    finding_type=FindingType.LOW_CONFIDENCE_MATCH,
                    subject=st.statement_id, evidence_ref=link.link_id,
                    detail=(f"a passage was located at confidence "
                            f"{confidence}, below the {ABSTAIN_ABOVE} needed "
                            f"to report support; the proposed passage is "
                            f"attached for review"),
                    raised_at=clock(), raised_by="A4"))
            audit.append(component="A4", actor_id="sys", actor_role="system",
                         action="locate_passage", subject=st.statement_id,
                         after=f"{exhibit_id} ({confidence})")
        else:
            # A5: the search that failed is the evidence behind the finding
            record = writer.add_search_record(SearchRecord(
                record_id=writer.new_id("SR"), statement_id=st.statement_id,
                exhibits_searched=searched,
                criteria_applied=(
                    f"token overlap and exact figure or date match, "
                    f"threshold {config.threshold_set}"),
                searched_at=clock(), provenance_id=prov.provenance_id))
            writer.add_finding(Finding(
                finding_id=writer.new_id("F"), package_id=package_id,
                finding_type=FindingType.UNSUPPORTED_ASSERTION,
                subject=st.statement_id, evidence_ref=record.record_id,
                detail=(f"no passage in the {len(searched)} registered "
                        f"exhibits supports this statement"),
                raised_at=clock(), raised_by="A4"))
            writer.set_examination_status(st.statement_id,
                                          ExaminationStatus.UNSUPPORTED)
            audit.append(component="A5", actor_id="sys", actor_role="system",
                         action="record_search", subject=st.statement_id,
                         after=record.record_id)
