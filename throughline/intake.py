"""A1 - Package intake and registration.

Receives an authorized submission: one drafted letter, its exhibit set and the
matter identifier. Validates file types, computes hashes, reads the letter's
exhibit index. Registered identifiers and metadata go to A2; indexed-but-absent
findings and quarantine records go to A7, so they reach the review queue like
any other finding (FR-01).

Contacts nothing outside the office.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .model import (
    Actor, Exhibit, ExhibitStatus, Finding, FindingType, Package,
    PackageStatus, Statement,
)
from .register import CandidateWriter
from .registry import ExhibitRegistry

INDEX_LINE = re.compile(r"^Exhibit\s+(\d+)\s*-\s*(.+)$")
FILE_INDEX = re.compile(r"^E(\d+)_")

SECTIONS = {
    "RE: DEMAND FOR SETTLEMENT", "LIABILITY", "INJURIES AND TREATMENT",
    "SPECIAL DAMAGES", "WAGE LOSS", "DEMAND", "EXHIBIT INDEX",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def segment(letter_text: str) -> List[str]:
    """The segmentation rule documented in corpus/README.md.

    A7 stores what this returns. A3 must reproduce it exactly, which is what
    makes FR-02 (identifier stability) testable.
    """
    lines = letter_text.splitlines()
    start = 0
    for i, l in enumerate(lines):
        if l.strip().startswith("RE:"):
            start = i + 1
            break
    out, in_index = [], False
    for raw in lines[start:]:
        l = raw.strip()
        if not l:
            continue
        if l == "EXHIBIT INDEX":
            in_index = True
            continue
        if in_index:
            if l.startswith("Respectfully submitted"):
                in_index = False
            continue
        if l.startswith("Respectfully submitted") or l.startswith("Counsel for"):
            continue
        if l in SECTIONS:
            continue
        if l.isupper() and len(l) < 40:
            continue
        out.append(l)
    return out


def parse_exhibit_index(letter_text: str) -> Dict[int, str]:
    """What the letter says it attached."""
    out: Dict[int, str] = {}
    in_index = False
    for raw in letter_text.splitlines():
        l = raw.strip()
        if l == "EXHIBIT INDEX":
            in_index = True
            continue
        if not in_index:
            continue
        if l.startswith("Respectfully submitted"):
            break
        m = INDEX_LINE.match(l)
        if m:
            out[int(m.group(1))] = m.group(2).strip()
    return out


def _read(path: Path) -> Tuple[Optional[str], Optional[str]]:
    """Returns (text, quarantine_reason)."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        return None, f"unreadable file: {exc}"
    if b"\x00" in data:
        return None, "binary content; not a readable document"
    try:
        return data.decode("utf-8"), None
    except UnicodeDecodeError as exc:
        return None, f"not valid UTF-8 text: {exc}"


def register_package(*, package_dir: Path, matter_ref: str,
                     submitted_by: Actor, writer: CandidateWriter,
                     registry: ExhibitRegistry, package_id: str,
                     clock=_now) -> Package:
    """Register one package. Returns the Package; everything else lands in A7."""
    package_dir = Path(package_dir)
    letter_path = package_dir / "letter.txt"
    letter_text = letter_path.read_text(encoding="utf-8")

    pkg = Package(package_id=package_id, matter_ref=matter_ref,
                  submitted_by=submitted_by.actor_id, submitted_at=clock(),
                  letter_ref=str(letter_path.name),
                  status=PackageStatus.REGISTERED)
    writer.add_package(pkg)
    registry.bind_package(package_id, matter_ref)

    # statements, in candidate state, with no classification yet (A3 supplies it)
    for ordinal, text in enumerate(segment(letter_text), start=1):
        writer.add_statement(Statement(
            statement_id=f"{package_id}-S{ordinal:03d}",
            package_id=package_id, ordinal=ordinal, text=text))

    # exhibits actually attached
    index = parse_exhibit_index(letter_text)
    attached: Dict[int, str] = {}
    ex_dir = package_dir / "exhibits"
    for path in sorted(ex_dir.iterdir()):
        if not path.is_file():
            continue
        text, reason = _read(path)
        m = FILE_INDEX.match(path.name)
        num = int(m.group(1)) if m else None
        # files numbered 90 and above are attached but not in the index
        index_number = num if (num is not None and num < 90) else None
        exhibit_id = f"{package_id}-{path.stem.split('_')[0]}"
        content_bytes = path.read_bytes()
        ex = Exhibit(
            exhibit_id=exhibit_id, package_id=package_id,
            index_number=index_number,
            exhibit_type=path.suffix.lstrip(".") or "unknown",
            filename=path.name,
            page_count=(text.count("\n") // 50 + 1) if text else 0,
            content_hash=hashlib.sha256(content_bytes).hexdigest(),
            source="submitted with package", received_date=pkg.submitted_at,
            status=ExhibitStatus.REGISTERED if reason is None
            else ExhibitStatus.QUARANTINED,
            quarantine_reason=reason)
        writer.add_exhibit(ex)
        registry.store(ex, text)
        if index_number is not None:
            attached[index_number] = exhibit_id
        if reason is not None:
            writer.add_finding(Finding(
                finding_id=writer.new_id("F"), package_id=package_id,
                finding_type=FindingType.UNREADABLE_EXHIBIT,
                subject=exhibit_id, detail=reason, raised_at=clock(),
                raised_by="A1"))

    # indexed but not attached
    for number, description in sorted(index.items()):
        if number not in attached:
            writer.add_finding(Finding(
                finding_id=writer.new_id("F"), package_id=package_id,
                finding_type=FindingType.INDEXED_NOT_ATTACHED,
                subject=f"{package_id}-index-{number}",
                detail=f"Exhibit {number} ({description}) is listed in the "
                       f"exhibit index but no file was submitted",
                raised_at=clock(), raised_by="A1"))

    return pkg
