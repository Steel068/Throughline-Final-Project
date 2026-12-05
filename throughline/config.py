"""S4 - Configuration and change control.

Pins model, prompt and schema versions per release and stamps them on every
generated item. No configuration reaches production without a passing
seeded-corpus regression (NFR-12, NFR-13).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from .model import Provenance


@dataclass(frozen=True)
class Configuration:
    model_version: str
    prompt_version: str
    schema_version: str
    threshold_set: str
    adapter: str = "rule-based"

    def stamp(self, provenance_id: str) -> Provenance:
        return Provenance(
            provenance_id=provenance_id,
            model_version=self.model_version,
            prompt_version=self.prompt_version,
            schema_version=self.schema_version,
            threshold_set=self.threshold_set,
            generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))


# The pinned release. A change here must pass the regression in
# tests/test_step12_regression.py before it ships.
PINNED = Configuration(
    model_version="rule-based-1.0.0",
    prompt_version="none",
    schema_version="statement-v1",
    threshold_set="t1:locate=0.28,abstain=0.55",
)

LOCATE_THRESHOLD = 0.28

# Above this, a located passage is reported as support. Between this and
# LOCATE_THRESHOLD the match is real but weak, and the system abstains: the
# statement is reported uncertain, the proposed passage is attached as
# evidence, and a person decides. Abstaining is how V2 is held structurally -
# a weak match can never become a silent claim of support.
ABSTAIN_ABOVE = 0.55
