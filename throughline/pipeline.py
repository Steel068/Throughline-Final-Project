"""Wiring. A1 -> A3 -> A4/A5 -> A6, with S1, S2, S3 and S4 across them.

The order is the one §8.2 specifies and the dependencies are real: nothing can
be classified before it is registered, nothing located before it is classified,
and A6 compares what A4 located.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .access import AccessControl
from .adapters import ModelAdapter, default_adapter
from .analyse import classify_statements, locate_passages
from .audit import ExaminationRecord
from .compare import run_checks
from .config import PINNED, Configuration
from .intake import register_package
from .model import Actor, PackageStatus, Role
from .register import CandidateWriter, Register
from .registry import ExhibitRegistry

SYSTEM = Actor("sys", "Throughline pipeline", Role.SYSTEM)


@dataclass
class Context:
    package_id: str
    matter_ref: str
    register: Register
    registry: ExhibitRegistry
    access: AccessControl
    audit: ExaminationRecord
    config: Configuration
    adapter_name: str


def run(*, package_dir, package_id: str, matter_ref: str,
        actors=(), adapter: Optional[ModelAdapter] = None,
        config: Configuration = PINNED) -> Context:
    adapter = adapter or default_adapter()
    audit = ExaminationRecord(package_id)
    access = AccessControl(audit=audit)
    access.grant(SYSTEM, matter_ref)
    for a in actors:
        access.grant(a, matter_ref)
    register = Register(access, audit)
    registry = ExhibitRegistry(access, audit)

    # A1
    writer = CandidateWriter(register, "A1", SYSTEM)
    register_package(package_dir=Path(package_dir), matter_ref=matter_ref,
                     submitted_by=SYSTEM, writer=writer, registry=registry,
                     package_id=package_id)

    # A3
    classify_statements(register=register,
                        writer=CandidateWriter(register, "A3", SYSTEM),
                        adapter=adapter, config=config, actor=SYSTEM,
                        package_id=package_id, audit=audit)

    # A4 and A5
    locate_passages(register=register,
                    writer=CandidateWriter(register, "A4", SYSTEM),
                    registry=registry, adapter=adapter, config=config,
                    actor=SYSTEM, package_id=package_id, audit=audit)

    # A6
    run_checks(register=register,
               writer=CandidateWriter(register, "A6", SYSTEM),
               registry=registry, actor=SYSTEM, package_id=package_id)

    register.packages[package_id].status = PackageStatus.ANALYZED
    return Context(package_id=package_id, matter_ref=matter_ref,
                   register=register, registry=registry, access=access,
                   audit=audit, config=config, adapter_name=adapter.name)
