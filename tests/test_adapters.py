"""The model boundary.

These tests never call a model. They check that the seam behaves: that the
default needs nothing, and that the optional adapter refuses to pretend it
has a key it does not have.
"""

import pytest

from throughline.adapters import (
    Classification, GeminiAdapter, RuleBasedAdapter, default_adapter,
)


def test_the_default_adapter_needs_no_key_and_no_network():
    a = default_adapter()
    assert isinstance(a, RuleBasedAdapter)
    assert a.name == "rule-based-1.0.0"


def test_the_default_adapter_is_deterministic():
    """The same sentence twice gives the same answer, which is why the
    accuracy evidence is stable across machines."""
    a, text = RuleBasedAdapter(), "She completed eleven sessions on 02/24/2026."
    assert a.classify(text) == a.classify(text)


def test_gemini_refuses_without_a_key():
    import os
    saved = os.environ.pop("GEMINI_API_KEY", None)
    try:
        with pytest.raises(RuntimeError) as exc:
            GeminiAdapter()
        assert "GEMINI_API_KEY" in str(exc.value)
    finally:
        if saved is not None:
            os.environ["GEMINI_API_KEY"] = saved


def test_gemini_names_itself_so_provenance_records_which_model_ran():
    import os
    os.environ["GEMINI_API_KEY"] = "not-a-real-key"
    try:
        assert GeminiAdapter(model="gemini-2.0-flash").name == \
            "gemini:gemini-2.0-flash"
    finally:
        os.environ.pop("GEMINI_API_KEY", None)


def test_both_adapters_satisfy_the_same_interface():
    for cls in (RuleBasedAdapter, GeminiAdapter):
        assert hasattr(cls, "classify") and hasattr(cls, "locate")


def test_classification_values_are_the_three_the_design_defines():
    assert {c.value for c in Classification} == {
        "checkable", "non_checkable", "uncertain"}
