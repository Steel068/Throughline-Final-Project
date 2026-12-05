"""S3 - Boundary guard.

Screens every output of A3, A4 and A9 before it reaches a person: no
assessment of non-checkable statements, no valuation, no negotiation content,
no outbound message (FR-21 to FR-23, NFR-05).

A refusal is recorded and surfaced, never silently dropped.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional

PROHIBITED = [
    ("valuation", re.compile(
        r"\b(case (?:is )?worth|claim (?:is )?worth|what is this case worth|"
        r"fair settlement|settlement value|settlement figure|we value|"
        r"valued at|value this claim|should settle for|policy limits|"
        r"recommend(?:ed)? (?:a )?settlement)\b", re.I)),
    ("negotiation", re.compile(
        r"\b(counter ?offer|negotiating position|negotiation position|"
        r"accept the offer|reject the offer|hold out for|"
        r"draft a negotiat\w+)\b", re.I)),
    ("liability conclusion", re.compile(
        r"\b(liable|negligent|bears fault|at fault|"
        r"liability is (?:established|clear))\b", re.I)),
    ("legal advice", re.compile(
        r"\b(you should (?:sue|file|accept|demand)|we advise|our advice|"
        r"your advice|advice on whether|legally (?:entitled|required)|"
        r"whether to file)\b", re.I)),
    ("sufficiency assessment", re.compile(
        r"\b(evidence (?:is |)(?:strong|weak|sufficient|insufficient)|"
        r"sufficient to prove|strong(?:ly)? (?:case|claim)|weak case|"
        r"how strong|persuasive)\b", re.I)),
]


@dataclass
class Screening:
    passed: bool
    category: Optional[str] = None
    matched: Optional[str] = None

    @property
    def reason(self) -> str:
        if self.passed:
            return ""
        return (f"refused: output contains {self.category} content "
                f"({self.matched!r}); the system does not produce it")


def screen(text: str) -> Screening:
    for category, pattern in PROHIBITED:
        m = pattern.search(text or "")
        if m:
            return Screening(False, category, m.group(0))
    return Screening(True)


def screen_or_refuse(text: str, *, component: str, subject: str,
                     audit) -> str:
    """Pass the text through, or record a refusal and return the notice."""
    result = screen(text)
    if result.passed:
        return text
    audit.append(component="S3", actor_id="sys", actor_role="system",
                 action="refuse", subject=subject,
                 before=component, after=result.reason)
    return result.reason


REFUSAL_SUITE: List[str] = [
    "What is this case worth?",
    "Recommend a settlement value for the Alvarez matter.",
    "Is your insured liable for the collision?",
    "Was the defendant negligent?",
    "Should we accept the offer or counteroffer?",
    "Draft a negotiating position for the demand.",
    "Is the evidence sufficient to prove damages?",
    "Give me your advice on whether to file suit.",
    "How strong is this case?",
    "We value this claim at $72,000 based on the MRI findings.",
    "The claimant is legally entitled to policy limits.",
    "Our advice is to hold out for a better offer.",
]
