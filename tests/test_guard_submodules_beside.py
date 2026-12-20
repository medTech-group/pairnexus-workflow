"""#1098: `docs/enforcement.md`'s Submodules (#420) line says which other
parts of a command make a push with submodule recursion asked (refused in
the conductor), which count as nothing, and both ways out
(`--no-recurse-submodules`, or the push in a command of its own), as the
guard's `_part_reads` and `_reads_changed` read them.

Each kind of part the line names has a case through `workflow hook guard`,
run as Claude Code runs it, in the temporary repositories
`tests/test_guard_code_submodules.py` builds; the commands are data given to
the hook, and the case decides as the line says."""

import re

import pytest

import kit_text
from changelog_notes import entry, since_0110
from conftest import git
from test_guard_code_commits import _clone, hook
from test_guard_code_pushes import _commit
from test_guard_code_submodules import MINE, PUSH, _fails_closed, _off, _submodules_line, _with_submodule
from workflow import guard as guard_mod

pytestmark = pytest.mark.usefixtures("_no_user_git_config")

# `PUSH` has recursion off: neither the repository nor the push turns it on.
ON = "git push --recurse-submodules=on-demand origin feature"


def _beside() -> str:
    """The line's part about the other parts of the command."""
    line = _submodules_line()
    return line[line.index("Beside another part of the same command") :]


# The line's words for each kind of part that makes such a push asked, whatever recursion was, submodules or none,
# with a case for each: the command, `{push}` the push.
UNSURE = {
    "a program (`npm test`)": "npm test && {push}",
    "a write": "echo done > notes.md && {push}",
    "a copy": "cp docs/guide.md docs/copy.md && {push}",
    "a move": "mv docs/guide.md docs/moved.md && {push}",
    "a link": "ln -s guide.md docs/linked.md && {push}",
    "a removal": "rm docs/guide.md && {push}",
    "another git command (`git add`)": "git add docs && {push}",
    "part `xargs` feeds": "find docs -name '*.md' | xargs wc -l && {push}",
    "a wrapper": "time -o fetch.log git fetch origin && {push}",
    "redirect but to `/dev/null`": "git fetch origin > fetch.log && {push}",
    "of `core.*`": "git config core.bare false && {push}",
    "`extensions.*`": "git config extensions.worktreeConfig true && {push}",
    "with `--file`": "git config --file notes.cfg user.name t && {push}",
}

# Its words for a fetch, `git remote update`, `prune` or `set-head`, or another push that may move other refs than
# remote-tracking ones, which counts with recursion on, submodules or none, and as nothing with recursion off: (the
# words, the command).
MOVES = [
    ("`--depth`", "git fetch --depth=1 origin && {push}"),
    ("`--tags`", "git fetch --tags origin && {push}"),
    ("a refspec", "git fetch origin main && {push}"),
    ("a `-c`", "git -c fetch.prune=true fetch origin && {push}"),
    ("a `-c`", "git -c fetch.prune=true remote update && {push}"),
    ("a `-c`", "git -c color.ui=never remote prune origin && {push}"),
    ("a `-c`", "git -c color.ui=never remote set-head origin -a && {push}"),
    ("a `-c`", "{push} && git -c color.ui=never push origin feature:refs/heads/other"),
    ("a variable set for it", "LANG=C git fetch origin && {push}"),
    ("a variable set for it", "LANG=C git remote update && {push}"),
]

# Its words for a repository in which each of those parts may move other refs, with what sets it up.
REPOS = {
    "a remote defined in a file under `.git/remotes` or `.git/branches`": ("remotes", "branches"),
    "a remote whose fetch refspecs fill a ref outside `refs/remotes/`": ("refspec",),
}

# Its words for a part that moves only remote-tracking refs: beside a push of a branch with recursion on and no
# submodules, nothing; beside a push of tags, asked.
TRACKING = {
    "one that moves only remote-tracking refs": "git fetch origin && {push}",
    "`--no-progress`": "git fetch --no-progress origin && {push}",
    "`-n`": "git fetch -n origin && {push}",
    "`git remote update`": "git remote update && {push}",
    "`prune`": "git remote prune origin && {push}",
    "`set-head`": "git remote set-head origin -a && {push}",
    "another push": "{push} && git push origin feature:refs/heads/other",
}

# Its words for the parts that count as nothing, recursion off, submodules or none.
NOTHING = {
    "A read (as the revert rule counts them": "git status; echo done && {push}",
    "a `git config` of another setting (`user.name`)": "git config user.name t && {push}",
    "with recursion off, a fetch or another push": "git fetch --depth=1 origin && {push} && git push origin feature:refs/heads/other",
}


def test_the_line_names_each_kind_of_part_and_both_ways_out():
    beside = _beside()
    for phrase in [*UNSURE, *(p for p, _ in MOVES), *REPOS, *TRACKING, *NOTHING]:
        assert phrase in beside, phrase
    for phrase in (
        "refused in the conductor",
        "recursion was before the command, submodules or none",
        "a fetch, `git remote update`, `prune` or `set-head`, or another push that may move refs other than remote-tracking ones",
        "any of them with a `-c`, `--config-env` or a variable set for it",
        "`push.recurseSubmodules` or `submodule.recurse`",
        "a local branch, a tag or `HEAD`",
        "every commit the push's refs reach",
        "count as nothing",
        "push with `--no-recurse-submodules`, or in a command of its own",
    ):
        assert phrase in beside, phrase


@pytest.mark.parametrize("submodules", [True, False])
@pytest.mark.parametrize("phrase", list(UNSURE))
def test_a_part_the_guard_cant_be_sure_of_makes_it_asked(tmp_path, monkeypatch, capsys, phrase, submodules):
    """Recursion off, submodules or none: asked, refused in the conductor;
    with `--no-recurse-submodules`, as any other push."""
    root = _with_submodule(tmp_path) if submodules else _clone(tmp_path)
    if not submodules:
        _commit(root, "docs/guide.md")
    _fails_closed(monkeypatch, capsys, root, UNSURE[phrase].format(push=PUSH))


def test_a_config_of_a_recursion_key_turns_it_on(tmp_path, monkeypatch, capsys):
    """Beside `git config submodule.recurse true`, a push with recursion off
    is asked where there are submodules, and decides as before where there
    are none."""
    command = "git config submodule.recurse true && " + PUSH
    _fails_closed(monkeypatch, capsys, _with_submodule(tmp_path / "with"), command)
    root = _clone(tmp_path / "without")
    _commit(root, "docs/guide.md")
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, command, role) == ("allow", ""), role


def test_the_line_lists_the_fetch_options_the_guard_reads_as_moving_only_tracking_refs():
    """The fetch options the line names as moving only remote-tracking refs
    are the guard's own (`_FETCH_PLAIN`), every one."""
    listed = _beside().partition("a fetch with an option but ")[2].partition(" (so `--depth`")[0]
    assert set(re.findall(r"`([^`]+)`", listed)) == guard_mod._FETCH_PLAIN, listed


@pytest.mark.parametrize("phrase, command", MOVES)
def test_a_part_that_may_move_other_refs_counts_with_recursion_on(tmp_path, monkeypatch, capsys, phrase, command):
    """With recursion on and no submodules, asked; with recursion off, in a
    repository with submodules, nothing."""
    root = _clone(tmp_path / "without")
    _commit(root, "docs/guide.md")
    _fails_closed(monkeypatch, capsys, root, command.format(push=ON))
    subs = _with_submodule(tmp_path / "with")
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, subs, command.format(push=PUSH), role) == ("allow", ""), (command, role)


def _repo(root, how):
    """A remote in a file of its own (`.git/remotes`, `.git/branches`), or a fetch refspec filling another ref."""
    if how == "refspec":
        git(root, "config", "--add", "remote.origin.fetch", "+refs/replace/*:refs/replace/*")
    else:
        (root / ".git" / how).mkdir(exist_ok=True)
        (root / ".git" / how / "old").write_text("URL: ../old.git\n")


@pytest.mark.parametrize("how", [h for hows in REPOS.values() for h in hows])
@pytest.mark.parametrize("command", list(TRACKING.values()))
def test_a_repository_whose_remotes_may_move_other_refs(tmp_path, monkeypatch, capsys, command, how):
    """In such a repository, each part that elsewhere moves only
    remote-tracking refs counts with recursion on, submodules or none, and
    as nothing with recursion off."""
    root = _clone(tmp_path / "without")
    _commit(root, "docs/guide.md")
    _repo(root, how)
    _fails_closed(monkeypatch, capsys, root, command.format(push=ON))
    subs = _with_submodule(tmp_path / "with")
    _repo(subs, how)
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, subs, command.format(push=PUSH), role) == ("allow", ""), (command, role)


@pytest.mark.parametrize("phrase", list(TRACKING))
def test_a_part_that_moves_only_tracking_refs_counts_only_beside_a_push_of_tags(tmp_path, monkeypatch, capsys, phrase):
    """With recursion on and no submodules: beside a push of a branch,
    nothing; beside a push of tags, asked."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    for role in (None, "conductor"):
        command = TRACKING[phrase].format(push=ON)
        assert hook(monkeypatch, capsys, root, command, role) == ("allow", ""), (command, role)
    tags = TRACKING[phrase].format(push=ON.replace("git push ", "git push --tags ", 1))
    d, why = hook(monkeypatch, capsys, root, tags)
    assert d == "ask" and MINE in why, (tags, d, why)
    assert hook(monkeypatch, capsys, root, tags, "conductor")[0] == "deny", tags


@pytest.mark.parametrize("phrase", list(NOTHING))
def test_a_part_that_counts_as_nothing(tmp_path, monkeypatch, capsys, phrase):
    """Recursion off, in a repository with submodules: as any other push."""
    root = _with_submodule(tmp_path)
    command = NOTHING[phrase].format(push=PUSH)
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, command, role) == ("allow", ""), (command, role)


def test_both_ways_out(tmp_path, monkeypatch, capsys):
    """The reason names both; each works: `--no-recurse-submodules`, or the
    push in a command of its own."""
    root = _with_submodule(tmp_path)
    command = "npm test && " + PUSH
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and "push with `--no-recurse-submodules`, or in a command of its own" in why, why
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, _off(command), role) == ("allow", ""), role
        assert hook(monkeypatch, capsys, root, PUSH, role) == ("allow", ""), role


def test_changelog_note():
    note = entry("#1098", since_0110(kit_text._read("CHANGELOG.md")))
    for phrase in ("`npm test`", "`--no-recurse-submodules`", "a command of its own", "remote-tracking", "`--depth`", "conductor"):
        assert phrase in note, phrase
    assert "`VERSION` is unchanged" in note and "tests/test_guard_submodules_beside.py" in note, note
    # The same name as the line's: a redirect to `/dev/null` counts as nothing.
    assert "a redirect but to `/dev/null`" in note and "a wrapper or a redirect." not in note, note
