"""#1042: the architecture page tells a test how to get an awkward
`project.repo` past the profile. Since #327, `profile.parse` checks the repo
against `profile.REPO`, GitHub's `owner/name` rule, after `issues.has_control`,
so `issues.CC` patched alone still leaves a repo holding a newline refused. A
test that needs one past the profile patches both, with the shared helper
`past_the_profile` in `tests/profile_patches.py`.

The page is read through `tests/kit_text.py`'s readers, never a copy of them.
"""

import ast

import profile_patches
import pytest
from changelog_notes import entry, released
from kit_text import _read, _sentences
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
    profile_patches.past_the_control_check(monkeypatch)
    with pytest.raises(profile_mod.ProfileError) as refused:
        _parse(tmp_path)
    assert str(refused.value) == "project.repo must be owner/repo"


def test_patching_both_as_the_page_says_gets_the_repo_past(monkeypatch, tmp_path):
    profile_patches.past_the_profile(monkeypatch)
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


# --- round 1, finding 1: the two patches are one shared helper, not a copy ---


def _setattr_calls(rel: str) -> list[str]:
    """Each `….setattr(…)` a tests file makes itself, as written."""
    source = _read(rel)
    return [
        ast.get_source_segment(source, node)
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "setattr"
    ]


def test_this_test_patches_through_the_shared_helpers():
    """The overview's "Reuse, not copies": the patches are `tests/profile_patches.py`'s,
    never a copy of the lines other tests already hold."""
    assert _setattr_calls("tests/test_profile_repo_patch_doc.py") == []
    assert {"past_the_control_check", "past_the_profile"} <= set(dir(profile_patches))


def test_the_tests_page_lists_the_helpers():
    page = _read("docs/architecture/tests.md")
    assert "Covers: tests/profile_patches.py" in page.splitlines()
    for helper in ("past_the_control_check", "past_the_profile"):
        assert f"- `{helper}`: in `profile_patches.py`" in page, helper


def test_the_page_names_the_shared_helper():
    found = _how_to_get_past()
    assert found, f"{PAGE} says how a test gets a repo past the profile"
    for sentence in found:
        assert "`past_the_profile`" in sentence and "`tests/profile_patches.py`" in sentence, sentence
        assert "test_fetch_failure_repo.py" not in sentence, sentence


# --- round 1, finding 3: a repo without exactly one `/` stays refused ---


@pytest.mark.parametrize("repo", ["acme/de/mo", "acme", ""])
def test_a_repo_without_one_slash_stays_refused_with_both_patched(monkeypatch, tmp_path, repo):
    """`profile.parse` counts the `/` before either patched check."""
    profile_patches.past_the_profile(monkeypatch)
    with pytest.raises(profile_mod.ProfileError) as refused:
        profile_mod.parse({"project": {"name": "demo", "repo": repo}}, tmp_path)
    assert str(refused.value) == "project.repo must be owner/repo"


def test_the_page_says_the_repo_still_holds_one_slash():
    line = next(l for l in _read(PAGE).splitlines() if l.startswith("- `has_control`: in `issues.py`"))
    said = [s for s in _sentences(line) if "exactly one `/`" in s]
    assert len(said) == 1, said
    assert "before either check" in said[0] and "`acme/de/mo`" in said[0], said[0]
