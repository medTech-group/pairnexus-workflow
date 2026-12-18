"""#1042: the architecture page tells a test how to get an awkward
`project.repo` past the profile. Since #327, `profile.parse` checks the repo
against `profile.REPO`, GitHub's `owner/name` rule, after `issues.has_control`,
so `issues.CC` patched alone still leaves a repo holding a newline refused. A
test that needs one past the profile patches both, as
`tests/test_fetch_failure_repo.py`, `tests/test_status_fetch_numbers.py` and
`tests/test_ready_fetch_numbers.py` do.

The page is read through `tests/kit_text.py`'s readers, never a copy of them.
"""

import re

import pytest

from changelog_notes import entry, released
from kit_text import _read, _sentences
from workflow import issues as issues_mod
from workflow import profile as profile_mod

PAGE = "docs/architecture/scripts--workflow.md"
AWKWARD = "acme/de\nmo"  # the ticket's scenario: a newline, which GitHub would never name


def _how_to_get_past() -> list[str]:
    """The page's sentences on how a test gets a value past the profile, each
    split within its own line, so a bullet's last sentence never runs into the
    next bullet."""
    return [s for line in _read(PAGE).splitlines() for s in _sentences(line) if "past the profile" in s]


def _parse(tmp_path):
    return profile_mod.parse({"project": {"name": "demo", "repo": AWKWARD}}, tmp_path)


def test_issues_cc_alone_leaves_the_repo_refused(monkeypatch, tmp_path):
    """What the page said before: the control-character check passes, and the
    owner/name rule refuses the repo."""
    monkeypatch.setattr(issues_mod, "CC", re.compile(r"(?!)"))
    with pytest.raises(profile_mod.ProfileError) as refused:
        _parse(tmp_path)
    assert str(refused.value) == "project.repo must be owner/repo"


def test_patching_both_as_the_page_says_gets_the_repo_past(monkeypatch, tmp_path):
    monkeypatch.setattr(issues_mod, "CC", re.compile(r"(?!)"))
    monkeypatch.setattr(profile_mod, "REPO", re.compile(r"[^/]+/[^/]+"))  # any owner/name with one `/`, as before #327
    assert _parse(tmp_path).repo == AWKWARD


def test_the_page_names_both_patches():
    found = _how_to_get_past()
    assert found, f"{PAGE} says how a test gets a repo past the profile"
    for sentence in found:
        assert "`issues.CC`" in sentence and "`profile.REPO`" in sentence, sentence
        assert "repo GitHub wouldn't name" in sentence, sentence


def test_the_reader_sees_a_sentence_naming_issues_cc_alone():
    """The check above fails on the page as it was: its one sentence names only
    `issues.CC`."""
    old = "A test that needs a control character past the profile patches `issues.CC`."
    found = [s for s in _sentences(f"- `has_control`: in `issues.py`, the Cc set. {old}") if "past the profile" in s]
    assert found == [old]
    assert "`profile.REPO`" not in found[0]


def test_changelog_note_under_unreleased():
    note = entry("#1042")
    assert "docs/architecture/scripts--workflow.md" in note
    assert "`profile.REPO`" in note
    assert "`VERSION` is unchanged" in note
    assert "tests/test_profile_repo_patch_doc.py" in note
    assert _read("VERSION").strip() == released()
