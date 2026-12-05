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
import urllib.error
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


class GeminiAdapter:
    """Optional. Calls Google Gemini over its REST API, using the standard
    library only.

    Reads GEMINI_API_KEY from the environment. No key is committed and the
    prototype runs fully without one; this adapter exists to demonstrate that
    the model boundary is a real seam rather than a stand-in shape.

    Running it re-opens every accuracy question. The figures in docs/evidence
    were measured against RuleBasedAdapter, and S4's regression is what would
    re-establish them for any other adapter.
    """

    BASE = ("https://generativelanguage.googleapis.com/v1beta/models/"
            "{model}:generateContent")

    def __init__(self, model: str = "gemini-2.0-flash",
                 api_key: Optional[str] = None, timeout: int = 60):
        self._key = api_key or os.environ.get("GEMINI_API_KEY")
        if not self._key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. The prototype runs without it on "
                "the rule-based adapter; this one is for demonstration. See "
                "the README for how to set it.")
        self.model = model
        self.timeout = timeout
        self.name = f"gemini:{model}"

    def _ask(self, prompt: str, max_tokens: int = 64) -> str:
        body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0,          # as close to reproducible as the
                "maxOutputTokens": max_tokens,   # API allows
            },
        }).encode()
        req = urllib.request.Request(
            self.BASE.format(model=self.model),
            data=body,
            headers={"content-type": "application/json",
                     "x-goog-api-key": self._key})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = json.loads(r.read())
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"Gemini returned {exc.code}: {exc.read()[:300].decode(errors='replace')}"
            ) from exc
        try:
            parts = data["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError):
            return ""
        return "".join(p.get("text", "") for p in parts)

    def classify(self, text: str) -> Tuple[Classification, float]:
        out = self._ask(
            "You are classifying one sentence from a personal-injury demand "
            "letter. Answer with exactly one word.\n"
            "checkable - a factual assertion a document could confirm or "
            "contradict (a date, an amount, a provider, what a record says).\n"
            "non_checkable - attorney characterisation, argument, or a legal "
            "conclusion.\n"
            "uncertain - you genuinely cannot tell.\n\n"
            f"Sentence: {text}\n\nAnswer:", max_tokens=8).strip().lower()
        for c in (Classification.NON_CHECKABLE, Classification.CHECKABLE,
                  Classification.UNCERTAIN):
            if c.value in out:
                return c, 0.75
        return Classification.UNCERTAIN, 0.30

    def locate(self, statement: str, passages):
        if not passages:
            return None
        # keep the prompt bounded: offer the strongest rule-based shortlist
        shortlist = passages[:120]
        numbered = "\n".join(f"[{i}] {p[2][:220]}"
                              for i, p in enumerate(shortlist))
        out = self._ask(
            "Which passage, if any, supports the statement? A passage "
            "supports it if it is about the same fact, even where a figure or "
            "date disagrees - a disagreement is still support for the subject "
            "and is reported separately.\n"
            "Reply with the bracketed number alone, or NONE.\n\n"
            f"Statement: {statement}\n\nPassages:\n{numbered}\n\nAnswer:",
            max_tokens=8).strip()
        if "none" in out.lower():
            return None
        m = re.search(r"\d+", out)
        if not m:
            return None
        i = int(m.group(0))
        if 0 <= i < len(shortlist):
            exhibit_id, page, passage = shortlist[i]
            return exhibit_id, page, passage, 0.75
        return None


def default_adapter() -> ModelAdapter:
    return RuleBasedAdapter()
