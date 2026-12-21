"""The changelog notes written since 0.1.10.

Build tickets add their notes under "## Unreleased", and a release moves them
under its own version heading, so a test that checks a ticket's note reads
everything from "## Unreleased" down to "## 0.1.10" instead of the
"## Unreleased" section alone.
"""

import re
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]


def since_0110(text: str | None = None) -> str:
    text = (KIT / "CHANGELOG.md").read_text() if text is None else text
    start = text.index("## Unreleased")
    return text[start:text.index("\n## 0.1.10\n", start)]


def released(text: str | None = None) -> str:
    """The latest released version: the heading after "## Unreleased",
    without a leading "v"."""
    text = (KIT / "CHANGELOG.md").read_text() if text is None else text
    return text.split("\n## ")[2].split()[0].lstrip("v")


def released_log(version: str = "0.1.99", text: str | None = None) -> str:
    """The changelog as a release leaves it: `version`'s heading straight
    under "## Unreleased", every note under that heading and "## Unreleased"
    empty, so a test checks a ticket's note is found after a release too
    (#1030)."""
    text = (KIT / "CHANGELOG.md").read_text() if text is None else text
    log = text.replace("## Unreleased\n", f"## Unreleased\n\n## {version}\n", 1)
    assert f"## Unreleased\n\n## {version}\n" in log
    return log


def entry(ticket: str, notes: str | None = None) -> str:
    """The note whose heading ends with `(<ticket>).`, from that heading down
    to the next note's (#717), never an earlier note naming the ticket in its
    body (#901)."""
    notes = since_0110() if notes is None else notes
    heading = re.search(r"(?m)^\*\*[^\n]*?\*\* \(" + re.escape(ticket) + r"\)\.", notes)
    if heading is None:
        raise ValueError(f"no note headed ({ticket}).")
    start = heading.start()
    return notes[start:notes.index("\n\n**", start)]


def updating(ticket: str, notes: str | None = None) -> str:
    """The one "For projects updating" line of `ticket`'s note, as `entry`
    reads the note (#1085)."""
    lines = [l for l in entry(ticket, notes).splitlines() if l.startswith("- **For projects updating:**")]
    if len(lines) != 1:
        raise ValueError(f"({ticket})'s note has {len(lines)} 'For projects updating' lines, not one")
    return lines[0]
