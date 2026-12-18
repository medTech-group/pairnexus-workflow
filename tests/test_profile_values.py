"""#327: the profile refuses values that would be used wrongly later, and its
experience warning reads correctly. Through `cli.main`: `workflow profile
check` for the profile's values, `workflow status` for the warning.

- `project.repo` must be a GitHub `owner/name`, by the rule `workflow adopt`
  uses for `--repo` (one rule, in `profile.py`), since it goes into `gh api`
  paths; refused in the existing "project.repo must be owner/repo" words.
- `project.base_branch`, `run.ticket_environment` and
  `run.conductor_environment` must be text: a number or a table is refused,
  never read as its `str()`.
- `project.base_branch = "refs/heads/main"` is refused with a message naming
  the field, as the profile refuses `project.owner` written with its `@`
  rather than stripping it (#319's remaining part).
- The experience warning says "neither new nor developer".
"""

import pytest

from changelog_notes import entry
from workflow import adopt, cli
from workflow import profile as profile_mod

REPO_REFUSAL = "workflow: project.repo must be owner/repo"


def _project(monkeypatch, tmp_path, body: str = ""):
    (tmp_path / ".claude/workflow").mkdir(parents=True)
    text = body if "[project]" in body else f'[project]\nname = "demo"\nrepo = "acme/demo"\n{body}'
    (tmp_path / ".claude/workflow/profile.toml").write_text(text, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.setenv("WORKFLOW_UPDATE_CHECK", "off")
    for k in ("WORKFLOW_EXPERIENCE", "CLAUDE_CONFIG_DIR", "WORKFLOW_ROLE"):
        monkeypatch.delenv(k, raising=False)


def _refused(capsys, *args) -> list[str]:
    """The command's refusal: exit non-zero, its lines on standard error,
    nothing on standard output, no traceback."""
    code = cli.main(list(args))
    out = capsys.readouterr()
    assert code != 0
    assert out.out == ""
    assert "Traceback" not in out.err
    return out.err.splitlines()


def _checked(capsys) -> str:
    assert cli.main(["profile", "check"]) == 0
    out = capsys.readouterr()
    assert '"ok": true' in out.out
    return out.out


def _repo(repo: str) -> str:
    return f'[project]\nname = "demo"\nrepo = "{repo}"\n'


# ---------- project.repo ----------


@pytest.mark.parametrize(
    "repo",
    ["a/b?x", "a/..", "a/.", "-a/b", "a/b.git", "a/b.GIT", "a-/b", "a--b/c", "a/b c", "a/", "/b", "acme/de`mo", "acme/de\\u202Emo", "acme/démo", "a" * 40 + "/b", "a/" + "b" * 101],
    ids=["query", "dot-dot", "dot", "leading-hyphen", "dot-git", "dot-git-capitals", "trailing-hyphen", "double-hyphen", "space", "no-name", "no-owner", "backtick", "right-to-left-override", "accented", "owner-too-long", "name-too-long"],
)
def test_a_repo_that_is_not_a_github_owner_and_name_is_refused(monkeypatch, capsys, tmp_path, repo):
    _project(monkeypatch, tmp_path, _repo(repo))
    assert _refused(capsys, "profile", "check") == [REPO_REFUSAL]


@pytest.mark.parametrize(
    "repo",
    ["medTech-group/pairnexus-workflow", "acme/demo", "a/.github", "a1/b_c.d-e", "a" * 39 + "/" + "b" * 100, "acme/x.gitx"],
    ids=["this-kit", "ordinary", "dot-github", "every-character", "longest", "git-not-at-the-end"],
)
def test_a_github_owner_and_name_passes(monkeypatch, capsys, tmp_path, repo):
    _project(monkeypatch, tmp_path, _repo(repo))
    assert f'"repo": "{repo}"' in _checked(capsys)


def test_a_line_break_after_the_name_is_still_a_control_character(monkeypatch, capsys, tmp_path):
    """`$` would match before a final newline: the control-character
    refusal (#821) comes first, in its own words."""
    _project(monkeypatch, tmp_path, _repo("acme/demo\\n"))
    assert _refused(capsys, "profile", "check") == [f"workflow: {profile_mod.REPO_CONTROL}"]


def test_adopt_and_the_profile_share_one_rule():
    assert adopt.REPO is profile_mod.REPO
    assert adopt.LOGIN is profile_mod.LOGIN


# ---------- text values ----------


@pytest.mark.parametrize(
    "field,toml",
    [
        ("project.base_branch", 'base_branch = 5\n'),
        ("project.base_branch", 'base_branch = true\n'),
        ("project.base_branch", 'base_branch = ["main"]\n'),
        ("run.ticket_environment", '[run]\nticket_environment = 5\n'),
        ("run.ticket_environment", '[run]\nticket_environment = { name = "x" }\n'),
        ("run.conductor_environment", '[run]\nconductor_environment = 0\n'),
        ("run.conductor_environment", '[run]\nconductor_environment = ["x"]\n'),
    ],
    ids=["base-number", "base-bool", "base-list", "ticket-number", "ticket-table", "conductor-zero", "conductor-list"],
)
def test_a_value_that_is_not_text_is_refused(monkeypatch, capsys, tmp_path, field, toml):
    _project(monkeypatch, tmp_path, toml)
    lines = _refused(capsys, "profile", "check")
    assert len(lines) == 1 and lines[0].startswith(f"workflow: {field} must be text")


def test_text_values_pass_and_empty_ones_keep_their_defaults(monkeypatch, capsys, tmp_path):
    _project(monkeypatch, tmp_path, 'base_branch = "trunk"\n[run]\nticket_environment = "t"\nconductor_environment = "c"\n')
    out = _checked(capsys)
    assert '"base_branch": "trunk"' in out and '"ticket_environment": "t"' in out and '"conductor_environment": "c"' in out
    _project(monkeypatch, tmp_path / "empty", 'base_branch = ""\n[run]\nticket_environment = ""\n')
    out = _checked(capsys)
    assert '"base_branch": "main"' in out and '"ticket_environment": null' in out


# ---------- refs/heads/ ----------


@pytest.mark.parametrize("base", ["refs/heads/main", "refs/heads/release/1"])
def test_a_base_branch_written_as_a_ref_is_refused_naming_the_field(monkeypatch, capsys, tmp_path, base):
    _project(monkeypatch, tmp_path, f'base_branch = "{base}"\n')
    lines = _refused(capsys, "profile", "check")
    assert lines == ["workflow: project.base_branch must be the branch's name, like main, without refs/heads/"]


def test_a_branch_named_like_refs_elsewhere_still_passes(monkeypatch, capsys, tmp_path):
    _project(monkeypatch, tmp_path, 'base_branch = "release/refs/heads"\n')
    assert '"base_branch": "release/refs/heads"' in _checked(capsys)


# ---------- the experience warning ----------


def test_the_experience_warning_says_neither_nor(monkeypatch, capsys, tmp_path):
    _project(monkeypatch, tmp_path)
    monkeypatch.setenv("WORKFLOW_EXPERIENCE", "guru")
    assert cli.main(["status"]) == 0
    out = capsys.readouterr().out
    assert "warning: ignored WORKFLOW_EXPERIENCE: it holds neither new nor developer" in out.splitlines()


def test_the_file_s_warning_says_neither_nor_and_what_to_write(tmp_path):
    (tmp_path / ".workflow").mkdir()
    (tmp_path / ".workflow/experience").write_text("guru\n")
    exp = profile_mod.resolve_experience(tmp_path, environ={})
    assert exp.warnings == ["ignored .workflow/experience: it holds neither new nor developer (write new or developer)"]


# ---------- the changelog ----------


def test_the_changelog_says_what_changed():
    note = entry("#327")
    for words in ("project.repo", "base_branch", "refs/heads/", "ticket_environment", "neither new nor developer", "`VERSION` is unchanged", "tests/test_profile_values.py"):
        assert words in note
