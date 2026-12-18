"""#1045 (split from #1042): the architecture page's recipe for getting an
awkward `project.repo` past the profile. Since #327, `profile.parse` checks a
repo against `profile.REPO` (GitHub's `owner/name`) as well as `issues.CC`
(#821), so patching `issues.CC` alone no longer gets `acme/de\\nmo` through.
`tests/profile_patches.py`'s `past_the_profile` patches both; the page names
both, and says what still limits a repo, which these tests check against
`profile.parse` with the helper applied. The page is read through
`tests/kit_text.py`'s readers.
"""

import tomllib

import pytest

from changelog_notes import entry, released
from kit_text import _between, _read, _sentence
from profile_patches import past_the_profile
from workflow import cli
from workflow import issues as issues_mod
from workflow import profile as profile_mod

PAGE = "docs/architecture/scripts--workflow.md"
LEAD = "- `has_control`: in `issues.py`"


def _recipe() -> str:
    """The `has_control` line's sentence on getting a repo past the profile."""
    (line,) = [l for l in _read(PAGE).splitlines() if l.startswith(LEAD)]
    return _sentence(line, "past the profile")


def _project(monkeypatch, tmp_path, repo: str):
    (tmp_path / ".claude/workflow").mkdir(parents=True)
    toml = '[project]\nname = "demo"\nrepo = "' + repo.encode("unicode_escape").decode() + '"\n'
    (tmp_path / ".claude/workflow/profile.toml").write_text(toml, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.setenv("WORKFLOW_UPDATE_CHECK", "off")
    for k in ("WORKFLOW_EXPERIENCE", "CLAUDE_CONFIG_DIR", "WORKFLOW_ROLE"):
        monkeypatch.delenv(k, raising=False)


def _fetched(monkeypatch) -> list[str]:
    """`cli._fetch`'s repos, as it is called: it reads nothing."""
    seen = []

    def fetch(repo, what):
        seen.append(repo)
        return []

    monkeypatch.setattr(cli, "_fetch", fetch)
    return seen


# ---------- the scenario ----------


def test_both_patches_get_the_repo_to_fetch(monkeypatch, capsys, tmp_path):
    """Following the page, a test patches `issues.CC` and `profile.REPO`, and
    `acme/de\\nmo` reaches `_fetch`."""
    _project(monkeypatch, tmp_path, "acme/de\nmo")
    past_the_profile(monkeypatch)
    seen = _fetched(monkeypatch)
    cli.main(["status", "--fetch"])
    capsys.readouterr()
    assert seen and set(seen) == {"acme/de\nmo"}, seen


def test_issues_cc_alone_leaves_it_refused(monkeypatch, tmp_path):
    """The page's old recipe: `issues.CC` alone, and the profile refuses the repo."""
    monkeypatch.setattr(issues_mod, "CC", issues_mod.re.compile(r"(?!)"))
    data = tomllib.loads('[project]\nname = "demo"\nrepo = "acme/de\\nmo"\n')
    with pytest.raises(profile_mod.ProfileError) as e:
        profile_mod.parse(data, tmp_path)
    assert str(e.value) == "project.repo must be owner/repo"


# ---------- the page ----------


def _names_both(recipe: str) -> None:
    assert "a control character, or any repo GitHub wouldn't name, past the profile" in recipe, recipe
    assert "patches `issues.CC` and `profile.REPO`" in recipe, recipe
    assert "`tests/profile_patches.py`'s `past_the_profile`" in recipe, recipe


def test_the_page_names_both_patches():
    _names_both(_recipe())


def test_the_check_fails_on_a_line_naming_only_issues_cc():
    """The page's line before #1045."""
    old = "A test that needs a control character past the profile patches `issues.CC`."
    with pytest.raises(AssertionError):
        _names_both(old)


# ---------- what still limits a repo ----------

REPOS = ["acme/de/mo", "acme", "", "acme/", "/demo", "/"]


def _refused(repo: str, tmp_path) -> bool:
    data = {"project": {"name": "demo", "repo": repo}}
    try:
        profile_mod.parse(data, tmp_path)
    except profile_mod.ProfileError as e:
        assert str(e) == "project.repo must be owner/repo"
        return True
    return False


@pytest.mark.parametrize("repo", REPOS, ids=lambda r: r or "empty")
def test_what_the_page_says_still_limits_a_repo(monkeypatch, tmp_path, repo):
    """With `past_the_profile` applied, the page names each repo `profile.parse`
    refuses among those still refused, and each it takes among those that pass,
    and its rule, exactly one `/`, says the same."""
    past_the_profile(monkeypatch)
    recipe = _recipe()
    assert "exactly one `/`" in recipe, recipe
    still_refused = _between(recipe, "exactly one `/` (", ")")
    passes = _between(recipe, "an empty owner or name (", ")")
    shown = f"`{repo}`" if repo else '`""`'
    refused = _refused(repo, tmp_path)
    assert refused == (repo.count("/") != 1)
    assert (shown in still_refused) == refused, (shown, still_refused)
    assert (shown in passes) == (not refused), (shown, passes)


def test_the_helper_takes_what_github_would_not_name(monkeypatch, tmp_path):
    past_the_profile(monkeypatch)
    for repo in ("acme/de\nmo", "acme/de`mo", "acme/de\u202emo", "acme/de.git"):
        assert not _refused(repo, tmp_path), repo


def test_the_tests_page_lists_the_helper():
    page = _read("docs/architecture/tests.md")
    assert "Covers: tests/profile_patches.py" in page.splitlines()
    (line,) = [l for l in page.splitlines() if l.startswith("- `past_the_profile`:")]
    assert "`issues.CC`" in line and "`profile.REPO`" in line
    assert "exactly one `/`" in line


def test_the_changelog_note():
    note = entry("#1045")
    assert PAGE in note
    assert "tests/profile_patches.py" in note
    assert "`VERSION` is unchanged" in note
    assert "tests/test_profile_repo_past_the_profile.py" in note
    assert _read("VERSION").strip() == released()
