"""#1042: the changelog note. The architecture page's fix, saying how a test
gets an awkward `project.repo` past the profile, is split out to #1045, so
this pull request changes no page and holds the note alone.
"""

from changelog_notes import entry, released
from kit_text import _read


def test_changelog_note_under_unreleased():
    note = entry("#1042")
    assert "docs/architecture/scripts--workflow.md" in note
    assert "#1045" in note
    assert "`VERSION` is unchanged" in note
    assert "tests/test_profile_repo_patch_doc.py" in note
    assert _read("VERSION").strip() == released()
