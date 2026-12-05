"""The model interface used by A3 and A4, and its two implementations.

The default is deterministic and runs offline, so the prototype clones and
runs with no key and produces identical accuracy evidence on every machine.
The second calls a real model and exists to demonstrate that the interface is
a real boundary, not a stand-in shape.

What the rule-based adapter is: a stand-in for a model behind the same
interface. It is not a claim that classification and passage location are
rule-shaped problems. The accuracy evidence in docs/evidence measures this
adapter; swapping in the LLM adapter re-opens every accuracy question and
S4's regression is what would answer it.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import List, Optional, Protocol, Tuple

from .config import LOCATE_THRESHOLD
from .model import Classification

# ---------------------------------------------------------------------------

EVALUATIVE = re.compile(
    r"\b(entirely avoidable|reasonabl\w+|appropriate|fundamentally|"
    r"not (?:reasonably )?in dispute|egregious|clearly|undoubtedly|"
    r"altered her daily life|altered his daily life|any reasonable)\b", re.I)

LEGAL_CONCLUSION = re.compile(
    r"\b(liability|negligen\w+|at fault|entitled to|duty of care)\b", re.I)

FACTUAL_MARKER = re.compile(
    r"(\$\s?[0-9]|\b\d{1,2}/\d{1,2}/\d{4}\b|"
    r"\b(?:January|February|March|April|May|June|July|August|September|"
    r"October|November|December)\s+\d{1,2},\s*\d{4}\b|"
    r"\b(?:January|February|March|April|May|June|July|August|September|"
    r"October|November|December)\s+\d{4}\b|"
    r"\b(?:documented|recorded|attended|completed|discharged|totals|"
    r"performed|obtained|measured|demonstrated|showed|cited|employed|"
    r"was absent|confirms)\b)", re.I)

HEARSAY = re.compile(r"\b(told our office|reports? that she|she has been unable|"
                     r"he has been unable)\b", re.I)

# "may" is excluded because the modal and the month are indistinguishable as
# bare tokens, and the modal appears in boilerplate ("to whom it may concern")
# that has nothing to do with any statement.
STOP = set("the a an of to in on at for and or by with from is are was were "
           "be been has have had that this her his she he it as not no may "
           "through whom concern".split())


def _tokens(text: str) -> List[str]:
    """Words and figures, with surrounding punctuation stripped.

    Keeping the trailing period made "2026." and "2026" different tokens, so a
    year at the end of a sentence looked rare and could carry a false match on
    its own. Interior punctuation is kept, because "4,820.00" is one token.
    """
    out = []
    for raw in re.findall(r"[a-z0-9$][a-z0-9$.,/-]*", text.lower()):
        t = raw.strip(".,/-")
        if len(t) > 2 and t not in STOP:
            out.append(t)
    return out


class ModelAdapter(Protocol):
    name: str

    def classify(self, text: str) -> Tuple[Classification, float]: ...

    def locate(self, statement: str,
               passages: List[Tuple[str, int, str]]
               ) -> Optional[Tuple[str, int, str, float]]: ...


class RuleBasedAdapter:
    """Deterministic. The default, and what the accuracy evidence measures."""

    name = "rule-based-1.0.0"

    def classify(self, text: str) -> Tuple[Classification, float]:
        if EVALUATIVE.search(text):
            return Classification.NON_CHECKABLE, 0.90
        if LEGAL_CONCLUSION.search(text) and not FACTUAL_MARKER.search(text):
            return Classification.NON_CHECKABLE, 0.80
        if HEARSAY.search(text):
            return Classification.UNCERTAIN, 0.50
        if FACTUAL_MARKER.search(text):
            return Classification.CHECKABLE, 0.85
        return Classification.UNCERTAIN, 0.40

    def locate(self, statement: str, passages):
        """Locate the passage a statement is about, in two stages.

        Support usually spans an exhibit rather than sitting in one line, so
        the exhibit is chosen first and the quoted line second. Scoring a
        statement against isolated lines made short lines from unrelated
        exhibits win on incidental word overlap.

        Deliberately does not require a figure to match. If the letter says
        $4,820 and the bill says $4,280, the exhibit is still the right one
        and the disagreement is A6's finding to raise. Requiring the match
        here would turn every transposition into a false absence.
        """
        want = _tokens(statement)
        if not want or not passages:
            return None

        from .money import amounts, dates
        s_amt, s_date = set(amounts(statement)), set(dates(statement))

        by_exhibit = {}
        for exhibit_id, page, passage in passages:
            by_exhibit.setdefault(exhibit_id, []).append((page, passage))

        # rarer tokens carry more weight than ones every exhibit contains
        freq = {}
        for lines in by_exhibit.values():
            seen = set()
            for _, passage in lines:
                seen |= set(_tokens(passage))
            for t in seen:
                freq[t] = freq.get(t, 0) + 1
        n = max(len(by_exhibit), 1)
        weight = {t: 1.0 / (1 + freq.get(t, 0) / n * 3) for t in set(want)}
        total = sum(weight.values()) or 1.0

        def score(tokens, amt, dte):
            sc = sum(weight[t] for t in set(want) & tokens) / total
            if s_amt and amt and s_amt & amt:
                sc += 0.40
            if s_date and dte:
                sc += 0.30 if s_date & dte else -0.25
            return sc

        # A token common to most exhibits carries no evidence. "Alvarez",
        # "2026" and "through" appear everywhere; "headaches" appears where
        # headaches are discussed. Without this floor a statement can be
        # matched to an unrelated exhibit on incidental overlap alone, which
        # produces a false support - the one failure V2 does not tolerate.
        rare = {t for t in set(want) if freq.get(t, 0) <= max(1, n * 0.4)}

        # stage one: which exhibit
        best_ex, best_ex_score = None, 0.0
        for exhibit_id, lines in by_exhibit.items():
            toks, amt, dte = set(), set(), set()
            for _, passage in lines:
                toks |= set(_tokens(passage))
                amt |= set(amounts(passage))
                dte |= set(dates(passage))
            if rare and not (rare & toks) and not (s_amt & amt):
                continue   # nothing distinctive in common
            sc = score(toks, amt, dte)
            if sc > best_ex_score:
                best_ex, best_ex_score = exhibit_id, sc
        if best_ex is None or best_ex_score < LOCATE_THRESHOLD:
            return None

        # stage two: which line within it
        best_line, best_line_score = None, -1.0
        for page, passage in by_exhibit[best_ex]:
            p_amt = set(amounts(passage))
            sc = score(set(_tokens(passage)), p_amt, set(dates(passage)))
            # quoting a header helps nobody: if the statement carries a figure,
            # prefer a line that carries one, so A6 has something to compare
            if s_amt and p_amt:
                sc += 0.20
            if sc > best_line_score:
                best_line, best_line_score = (page, passage), sc
        page, passage = best_line
        return best_ex, page, passage, round(best_ex_score, 3)


class LLMAdapter:
    """Optional. Reads ANTHROPIC_API_KEY from the environment; never committed.

    Demonstration only. Running it re-opens every accuracy question, because
    the evidence in docs/evidence was measured against the rule-based adapter.
    """

    name = "anthropic-api"
    URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, model: str = "claude-sonnet-4-5",
                 api_key: Optional[str] = None):
        self.model = model
        self._key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self._key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. The prototype runs without it "
                "on the rule-based adapter; this one is for demonstration.")
        self.name = f"anthropic:{model}"

    def _ask(self, prompt: str, max_tokens: int = 300) -> str:
        body = json.dumps({
            "model": self.model, "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }).encode()
        req = urllib.request.Request(
            self.URL, data=body, headers={
                "content-type": "application/json",
                "x-api-key": self._key,
                "anthropic-version": "2023-06-01"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read())
        return "".join(b.get("text", "") for b in data.get("content", []))

    def classify(self, text: str) -> Tuple[Classification, float]:
        out = self._ask(
            "A demand letter statement is one of: checkable (a factual "
            "assertion a document could confirm or contradict), non_checkable "
            "(attorney characterisation, argument or legal conclusion), or "
            "uncertain. Reply with one word only.\n\n"
            f"Statement: {text}", max_tokens=10).strip().lower()
        for c in Classification:
            if c.value in out:
                return c, 0.75
        return Classification.UNCERTAIN, 0.3

    def locate(self, statement: str, passages):
        numbered = "\n".join(
            f"[{i}] {p[2][:300]}" for i, p in enumerate(passages))
        out = self._ask(
            "Which passage supports the statement? Reply with the bracketed "
            "number alone, or NONE.\n\n"
            f"Statement: {statement}\n\nPassages:\n{numbered}",
            max_tokens=10).strip()
        m = re.search(r"\d+", out)
        if not m:
            return None
        i = int(m.group(0))
        if 0 <= i < len(passages):
            eid, page, passage = passages[i]
            return eid, page, passage, 0.75
        return None


def default_adapter() -> ModelAdapter:
    return RuleBasedAdapter()
