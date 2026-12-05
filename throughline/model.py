"""Information structures (Solution Design Report S7.4) and the state
vocabulary (S7.7).

Three status dimensions are kept deliberately separate. Conflating them is how
a system comes to appear more certain than its evidence.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional, List, Dict, Any


# --------------------------------------------------------------------------
# Dimension 1: examination status. Set by the pipeline, from A4 and A6 output.
# --------------------------------------------------------------------------
class ExaminationStatus(str, Enum):
    NOT_EXAMINED = "not_examined"
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    MISMATCHED = "mismatched"
    SUPERSEDED = "superseded"
    UNCERTAIN = "uncertain"


# --------------------------------------------------------------------------
# Dimension 2: review disposition. A named human only, via A8.
# --------------------------------------------------------------------------
class DispositionAction(str, Enum):
    CONFIRMED = "confirmed"
    CORRECTED = "corrected"
    REJECTED = "rejected"
    ESCALATED = "escalated"
    APPROVED = "approved"          # attorney view
    RETURNED = "returned"          # attorney view
    ACCEPTED_OPEN = "accepted_open"  # attorney view


# --------------------------------------------------------------------------
# Dimension 3: package processing.
# --------------------------------------------------------------------------
class PackageStatus(str, Enum):
    RECEIVED = "received"
    REGISTERED = "registered"
    ANALYZED = "analyzed"
    IN_REVIEW = "in_review"
    ATTORNEY_REVIEW = "attorney_review"
    APPROVED = "approved"
    HANDED_OFF = "handed_off"


class ExhibitStatus(str, Enum):
    REGISTERED = "registered"
    QUARANTINED = "quarantined"


class Classification(str, Enum):
    CHECKABLE = "checkable"
    NON_CHECKABLE = "non_checkable"
    UNCERTAIN = "uncertain"


class FindingType(str, Enum):
    INDEXED_NOT_ATTACHED = "indexed_not_attached"
    UNREADABLE_EXHIBIT = "unreadable_exhibit"
    UNSUPPORTED_ASSERTION = "unsupported_assertion"
    VALUE_MISMATCH = "value_mismatch"
    SPECIALS_ARITHMETIC = "specials_arithmetic"
    SUPERSEDED_EXHIBIT = "superseded_exhibit"
    DUPLICATE_EXHIBIT = "duplicate_exhibit"
    UNCITED_EXHIBIT = "uncited_exhibit"
    LOW_CONFIDENCE_MATCH = "low_confidence_match"


class Role(str, Enum):
    PARALEGAL = "paralegal"
    ATTORNEY = "attorney"
    SYSTEM = "system"


class View(str, Enum):
    PARALEGAL = "paralegal_view"
    ATTORNEY = "attorney_view"


@dataclass(frozen=True)
class Actor:
    """A named person, or the system. Only non-system actors may dispose."""
    actor_id: str
    name: str
    role: Role

    @property
    def is_human(self) -> bool:
        return self.role in (Role.PARALEGAL, Role.ATTORNEY)


@dataclass
class Provenance:
    provenance_id: str
    model_version: str
    prompt_version: str
    schema_version: str
    threshold_set: str
    generated_at: str


@dataclass
class Exhibit:
    exhibit_id: str
    package_id: str
    index_number: Optional[int]      # None when attached but not in the index
    exhibit_type: str
    filename: str
    page_count: int
    content_hash: str
    source: str
    received_date: str
    version: int = 1
    status: ExhibitStatus = ExhibitStatus.REGISTERED
    quarantine_reason: Optional[str] = None
    # A2 holds a *candidate* currency status only. A confirmed determination is
    # a disposition and lives in the register (A7).
    currency_candidate: Optional[str] = None


@dataclass
class Statement:
    statement_id: str
    package_id: str
    ordinal: int
    text: str
    classification: Optional[Classification] = None
    classification_confidence: Optional[float] = None
    examination_status: ExaminationStatus = ExaminationStatus.NOT_EXAMINED
    provenance_id: Optional[str] = None


@dataclass
class CandidateLink:
    link_id: str
    statement_id: str
    exhibit_id: str
    page: int
    quoted_passage: str
    match_confidence: Optional[float] = None
    provenance_id: Optional[str] = None


@dataclass
class SearchRecord:
    """A5. Evidence behind a negative result."""
    record_id: str
    statement_id: str
    exhibits_searched: List[str]
    criteria_applied: str
    searched_at: str
    provenance_id: Optional[str] = None


@dataclass
class Finding:
    finding_id: str
    package_id: str
    finding_type: FindingType
    subject: str                       # statement_id or exhibit_id
    evidence_ref: Optional[str] = None  # link_id or record_id
    values_compared: Optional[Dict[str, Any]] = None
    detail: str = ""
    raised_at: str = ""
    raised_by: str = ""                # component id, e.g. "A6"


@dataclass
class Disposition:
    disposition_id: str
    subject_id: str                    # finding_id or statement_id
    actor_id: str
    actor_name: str
    view: View
    action: DispositionAction
    reason: str
    prior_value: Any
    new_value: Any
    decided_at: str


@dataclass
class Package:
    package_id: str
    matter_ref: str
    submitted_by: str
    submitted_at: str
    letter_ref: str
    status: PackageStatus = PackageStatus.RECEIVED


def to_jsonable(obj: Any) -> Any:
    """Dataclass -> plain dict, with enums flattened to their values."""
    if hasattr(obj, "__dataclass_fields__"):
        return {k: to_jsonable(v) for k, v in asdict(obj).items()}
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    return obj
