"""Reading the kit's text by heading and bold lead, for the tests that read a
skill or a doc as a text contract: `review-panel` §8's planning review among
them (tests/test_planning_six_kinds.py, tests/test_planning_rounds.py)."""

from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
PANEL = "skills/review-panel/SKILL.md"


def read(rel: str) -> str:
    return (KIT / rel).read_text(encoding="utf-8")


def flatten(text: str) -> str:
    return " ".join(text.split())


def between(text: str, start: str, end: str) -> str:
    assert start in text, f"has {start!r}"
    return text.split(start, 1)[1].split(end, 1)[0]


def planning() -> str:
    """`review-panel` §8, up to the next heading, as written."""
    return between(read(PANEL), ". The planning review\n", "\n## ")


def lead(text: str, lead: str) -> str:
    """The paragraph (with its list) that opens with the bold `lead`, up to the next bold-led paragraph."""
    start = f"\n**{lead}"
    assert text.count(start) == 1, f"one paragraph opens with **{lead}"
    return text.split(start, 1)[1].split("\n\n**", 1)[0]
