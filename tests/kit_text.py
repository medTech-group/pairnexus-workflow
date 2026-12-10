"""Read the kit's skills and docs as text, for the tests that check what they say.

The planning text tests (`tests/test_planning_six_kinds.py`,
`tests/test_planning_rounds.py`) read a part by its heading or bold lead, so a
rewording that keeps the rule passes. The kit's path is `tests/conftest.py`'s
`KIT` (#913).
"""

from conftest import KIT

PANEL = "skills/review-panel/SKILL.md"


def _read(rel: str) -> str:
    return (KIT / rel).read_text(encoding="utf-8")


def _flatten(text: str) -> str:
    return " ".join(text.split())


def _between(text: str, start: str, end: str) -> str:
    assert start in text, f"has {start!r}"
    return text.split(start, 1)[1].split(end, 1)[0]


def _planning() -> str:
    """`review-panel` §8, up to the next heading, as written."""
    return _between(_read(PANEL), ". The planning review\n", "\n## ")


def _lead(text: str, lead: str) -> str:
    """The paragraph (with its list) that opens with the bold `lead`, up to the next bold-led paragraph."""
    start = f"\n**{lead}"
    assert text.count(start) == 1, f"one paragraph opens with **{lead}"
    return text.split(start, 1)[1].split("\n\n**", 1)[0]
