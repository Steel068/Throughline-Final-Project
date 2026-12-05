"""Shared parsing for the values A6 compares. No model involved."""

from __future__ import annotations

import re
from typing import List, Optional

MONEY = re.compile(r"\$\s?([0-9][0-9,]*(?:\.[0-9]{2})?)")
DATE = re.compile(
    r"\b(?:(\d{1,2})/(\d{1,2})/(\d{4})"
    r"|(January|February|March|April|May|June|July|August|September|October|"
    r"November|December)\s+(\d{1,2}),\s*(\d{4}))\b")

_MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December"], start=1)}


def amounts(text: str) -> List[float]:
    out = []
    for m in MONEY.finditer(text):
        try:
            out.append(float(m.group(1).replace(",", "")))
        except ValueError:
            pass
    return out


def dates(text: str) -> List[str]:
    """Normalised to YYYY-MM-DD so two spellings of one date compare equal."""
    out = []
    for m in DATE.finditer(text):
        if m.group(1):
            mo, da, yr = int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            mo, da, yr = _MONTHS[m.group(4)], int(m.group(5)), int(m.group(6))
        out.append(f"{yr:04d}-{mo:02d}-{da:02d}")
    return out


def fmt(value: float) -> str:
    return f"${value:,.2f}"
