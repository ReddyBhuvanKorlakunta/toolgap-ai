"""Deterministic code-generation recipes.

In place of a hosted LLM (so the whole lifecycle is testable offline and with
no external accounts), each recipe deterministically produces a tool
implementation, its input schema, and a small generated test suite for a
known capability. This is the seam where `llm.ollama.OllamaProvider` can be
plugged in later to generate genuinely novel tools instead of picking from
this fixed catalog.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Recipe:
    tool_name: str
    description: str
    input_schema: dict[str, str]
    output_description: str
    code: str
    tests_code: str


_DATE_DIFFERENCE = Recipe(
    tool_name="date_difference",
    description="Calculates the absolute number of days between two ISO dates (YYYY-MM-DD).",
    input_schema={"start_date": "str", "end_date": "str"},
    output_description="Integer number of days between the two dates.",
    code='''def date_difference(start_date: str, end_date: str) -> int:
    """Return the absolute number of days between two ISO-formatted dates."""
    from datetime import date

    y1, m1, d1 = (int(part) for part in start_date.split("-"))
    y2, m2, d2 = (int(part) for part in end_date.split("-"))
    first = date(y1, m1, d1)
    second = date(y2, m2, d2)
    return abs((second - first).days)
''',
    tests_code='''def test_date_difference():
    assert date_difference("2026-01-01", "2026-01-17") == 16


def test_date_difference_is_absolute():
    assert date_difference("2026-01-17", "2026-01-01") == 16
''',
)

_TEXT_STATS = Recipe(
    tool_name="text_stats",
    description="Computes word, character, and sentence counts for a block of text.",
    input_schema={"text": "str"},
    output_description="A dict with 'words', 'characters', and 'sentences' counts.",
    code='''def text_stats(text: str) -> dict:
    """Return basic statistics (words, characters, sentences) for a string."""
    import re

    words = len(text.split())
    characters = len(text)
    sentences = len([part for part in re.split(r"[.!?]+", text) if part.strip()])
    return {"words": words, "characters": characters, "sentences": sentences}
''',
    tests_code='''def test_text_stats_counts_words_and_sentences():
    result = text_stats("Hello world. ToolGap works!")
    assert result["words"] == 4
    assert result["sentences"] == 2


def test_text_stats_counts_characters():
    result = text_stats("Hello world. ToolGap works!")
    assert result["characters"] == len("Hello world. ToolGap works!")
''',
)

CATALOG: dict[str, Recipe] = {
    "date_difference": _DATE_DIFFERENCE,
    "text_stats": _TEXT_STATS,
}


def get_recipe(capability: str) -> Recipe:
    if capability not in CATALOG:
        raise KeyError(f"No recipe available for capability '{capability}'")
    return CATALOG[capability]
