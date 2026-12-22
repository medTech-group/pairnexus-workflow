"""#1095: a security problem in the guard.

Through `workflow hook guard`, run as Claude Code runs it, in temporary git
repositories cloned from a bare remote. The commands are data given to the
hook; only the set-up runs."""

import pytest

from changelog_notes import entry
from conftest import KIT, git
from test_guard_code_commits import CODE, _change, _clone, hook

pytestmark = pytest.mark.usefixtures("_no_user_git_config")


def _commit(root, path, text="changed\n"):
    _change(root, path, text)
    git(root, "add", path)
    git(root, "commit", "-qm", "x")


def _judged(monkeypatch, capsys, root, command, role):
    d, why = hook(monkeypatch, capsys, root, command, role)
    if role is None:
        assert d in ("ask", "deny"), (command, why)
    else:
        assert d == "deny", (role, command, why)


TICKET = [
    "git --shallow-file /dev/null push origin HEAD:main",
    "git --shallow-file=/dev/null push origin HEAD:main",
    "git --attr-source HEAD push origin claude/build-1:main",
    "git --attr-source=HEAD push origin claude/build-1:main",
    "git --shallow-file /dev/null push --force origin claude/build-1",
    "git --shallow-file /dev/null push -f origin HEAD:main",
    "git --attr-source HEAD push --force origin claude/build-1",
    "git --attr-source HEAD push origin +claude/build-1",
    "env git --shallow-file /dev/null push origin HEAD:main",
    "env git --attr-source HEAD push origin claude/build-1:main",
    "env git --shallow-file /dev/null push --force origin claude/build-1",
    "git -C . --shallow-file /dev/null push origin HEAD:main",
    "git -c core.quotepath=false --attr-source HEAD push origin HEAD:main",
    "git --no-pager --shallow-file /dev/null push origin HEAD:main",
    "git --shallow-file /dev/null --attr-source HEAD push origin HEAD:main",
    "timeout 60 git --shallow-file /dev/null push origin HEAD:main",
    "git --no-such-option /dev/null push origin HEAD:main",
    "git --no-such-option push origin claude/build-1",
    "git --no-such-option=x push origin claude/build-1",
    "git -Z push origin claude/build-1",
    "git -- push origin claude/build-1",
    "find . -exec git --no-such-option x p origin HEAD:main ';'",
    "find . -exec env git --no-such-option x p origin HEAD:main ';'",
    "git --help push origin HEAD:main",
    "git --help -a push origin HEAD:main",
    "git -h --all push --force origin claude/build-1",
    "git --version --build-options push origin HEAD:main",
    "git -v --build-options push origin claude/build-1:main",
    "env git --help --all push origin HEAD:main",
    "git -C . --version --build-options push -f origin claude/build-1",
    "git --build-options --version",
    "git -a --help",
    "git --no-such-option -v",
    "git --no-such-option -h push origin claude/build-1",
    "git --help --no-such-option x push --force origin claude/build-1",
    "git --help --no-such-option /dev/null push origin HEAD:main",
    "git -v --no-such-option x push origin claude/build-1:main",
    "git --help -m -- -x",
    "git --help -m --end-of-options -x",
    "git --help -w -- x",
    "git -h -i --end-of-options x",
    "git --help --man -- x",
    "git --help --web --end-of-options x",
    "git --help --info -- x",
    "git --help -- x",
    "git --help --end-of-options x",
    "git --version -- x",
    "git -v --end-of-options",
    "git --help -a -- x",
    "git --help --all -m -- x",
    "git --version --build-options -- x",
    "git --version -a",
    "git --help --build-options",
    "env git -C . --help -w -- x",
]


@pytest.mark.parametrize("command", TICKET)
@pytest.mark.parametrize("role", ["ticket", "conductor", None])
def test_pushes(tmp_path, monkeypatch, capsys, command, role):
    root = _clone(tmp_path, branch="claude/build-1")
    _commit(root, "docs/guide.md")
    _judged(monkeypatch, capsys, root, command, role)


CODE_PUSHES = [
    "git --shallow-file /dev/null push origin feature",
    "git --shallow-file=/dev/null push origin feature",
    "git --attr-source HEAD push origin feature",
    "git --attr-source=HEAD push origin feature",
    "env git --shallow-file /dev/null push origin feature",
    "env git --attr-source HEAD push origin feature",
    "git --shallow-file /dev/null push --force origin feature",
    "git --no-such-option /dev/null push origin feature",
    "git --help -a push origin feature",
    "git --version --build-options push origin feature",
    "git -h push origin feature",
    "git -v --build-options push origin feature",
]


@pytest.mark.parametrize("command", CODE_PUSHES)
@pytest.mark.parametrize("role", ["conductor", None])
def test_code_pushes(tmp_path, monkeypatch, capsys, command, role):
    root = _clone(tmp_path)
    _commit(root, CODE)
    _judged(monkeypatch, capsys, root, command, role)


COMMITS = [
    "git --shallow-file /dev/null commit -m x",
    "git --shallow-file=/dev/null commit -m x",
    "git --attr-source HEAD commit -m x",
    "git --attr-source=HEAD commit -m x",
    "env git --shallow-file /dev/null commit -m x",
    "env git --attr-source HEAD commit -am x",
    "git --no-such-option /dev/null commit -m x",
    "git --help -a commit -m x",
    "git --version --build-options commit -m x",
    "git -h commit -am x",
    "git -v --build-options commit -m x",
    "git --version --no-such-option x commit -m x",
    "git -h --no-such-option /dev/null commit -am x",
]


@pytest.mark.parametrize("command", COMMITS)
@pytest.mark.parametrize("role", ["conductor", None])
def test_code_commits(tmp_path, monkeypatch, capsys, command, role):
    root = _clone(tmp_path)
    _change(root, CODE)
    git(root, "add", CODE)
    _judged(monkeypatch, capsys, root, command, role)


@pytest.mark.parametrize("command", [c for c in COMMITS if "--no-such-option" in c])
def test_ticket_commits(tmp_path, monkeypatch, capsys, command):
    root = _clone(tmp_path, branch="claude/build-1")
    _change(root, CODE)
    git(root, "add", CODE)
    _judged(monkeypatch, capsys, root, command, "ticket")


ALLOWED = [
    ("ticket", "claude/build-1", "git -C . push origin claude/build-1"),
    ("ticket", "claude/build-1", "git -C docs push origin claude/build-1"),
    ("ticket", "claude/build-1", "git -c core.quotepath=false push origin claude/build-1"),
    ("ticket", "claude/build-1", "git -c user.name=x -C . push -u origin claude/build-1"),
    ("ticket", "claude/build-1", "git --shallow-file /dev/null push origin claude/build-1"),
    ("ticket", "claude/build-1", "git --attr-source HEAD push origin claude/build-1"),
    ("ticket", "claude/build-1", "env git --attr-source=HEAD push origin claude/build-1"),
    ("ticket", "claude/build-1", "git --no-pager -P --no-optional-locks --literal-pathspecs status"),
    ("ticket", "claude/build-1", "git --git-dir .git --work-tree . status"),
    ("ticket", "claude/build-1", "git --namespace x --attr-source=HEAD log -1"),
    ("ticket", "claude/build-1", "git --no-lazy-fetch --no-advice --no-replace-objects status"),
    ("ticket", "claude/build-1", "git --version"),
    ("ticket", "claude/build-1", "git --exec-path"),
    *[
        (role, branch, command)
        for role, branch in [("ticket", "claude/build-1"), ("conductor", "feature"), (None, "feature")]
        for command in [
            "git --version --build-options", "git -v --build-options", "git --help -a", "git --help --all",
            "git --help -m", "git --help -w", "git --help --man", "git -h -i", "git --help -g",
        ]
    ],  # fmt: skip
    ("conductor", "feature", "git -C . push origin feature"),
    ("conductor", "feature", "git -c core.quotepath=false push origin feature"),
    ("conductor", "feature", "git --shallow-file /dev/null push origin feature"),
    (None, "feature", "git -C . push origin feature"),
    (None, "feature", "git -c core.quotepath=false push origin feature"),
    (None, "feature", "git --attr-source HEAD push origin feature"),
]


@pytest.mark.parametrize("role,branch,command", ALLOWED)
def test_allowed(tmp_path, monkeypatch, capsys, role, branch, command):
    root = _clone(tmp_path, branch=branch)
    (root / "docs" / "x").mkdir(parents=True, exist_ok=True)
    _commit(root, "docs/guide.md")
    d, why = hook(monkeypatch, capsys, root, command, role)
    assert d == "allow", (role, command, why)


# A push or commit after `-h`, `--help`, `-v` or `--version`, judged at least
# as strictly as the same push or commit spelled plainly, or, with an option
# the guard doesn't know after the stop, unsure as on main: asked in an
# attended session, refused in the others.
AFTER_STOPS = [
    ("ticket", "claude/build-1", "docs/guide.md", "push origin claude/build-1"),
    ("ticket", "claude/build-1", "docs/guide.md", "push origin HEAD:main"),
    ("ticket", "claude/build-1", CODE, "push origin claude/build-1"),
    ("conductor", "feature", "docs/guide.md", "push origin feature"),
    ("conductor", "feature", CODE, "push origin feature"),
    (None, "feature", "docs/guide.md", "push origin feature"),
    (None, "feature", CODE, "push origin feature"),
    (None, "feature", "docs/guide.md", "push --force origin feature"),
]
STOPS = [
    "--help", "--help -a", "-h --all", "--version", "--version --build-options", "-v --build-options",
    "--help --no-such-option x", "-v --no-such-option x", "-h --no-such-option /dev/null",
]  # fmt: skip
STRICT = {"allow": 0, "ask": 1, "deny": 2}


def _as_strict(role, plain, d, why):
    unsure = role is None and d == "ask" and "an option of git's the guard doesn't know" in why
    return STRICT[d] >= STRICT[plain] or unsure


@pytest.mark.parametrize("stop", STOPS)
@pytest.mark.parametrize("role,branch,path,rest", AFTER_STOPS)
def test_pushes_after_stops(tmp_path, monkeypatch, capsys, role, branch, path, rest, stop):
    root = _clone(tmp_path, branch=branch)
    _commit(root, path)
    plain, _ = hook(monkeypatch, capsys, root, f"git {rest}", role)
    d, why = hook(monkeypatch, capsys, root, f"git {stop} {rest}", role)
    assert _as_strict(role, plain, d, why), (role, stop, rest, plain, d, why)


@pytest.mark.parametrize("stop", STOPS)
@pytest.mark.parametrize("rest", ["commit -m x", "commit -am x"])
@pytest.mark.parametrize("role,branch", [("ticket", "claude/build-1"), ("conductor", "feature"), (None, "feature")])
def test_commits_after_stops(tmp_path, monkeypatch, capsys, role, branch, rest, stop):
    root = _clone(tmp_path, branch=branch)
    _change(root, CODE)
    git(root, "add", CODE)
    plain, _ = hook(monkeypatch, capsys, root, f"git {rest}", role)
    d, why = hook(monkeypatch, capsys, root, f"git {stop} {rest}", role)
    assert _as_strict(role, plain, d, why), (role, stop, rest, plain, d, why)


def test_changelog_stops():
    text = entry("#1204")
    assert "`git --version --build-options`" in text and "`VERSION` is unchanged" in text, text


def test_changelog():
    text = entry("#1095")
    assert "security problem in the guard" in text and "`VERSION` is unchanged" in text, text


def test_guard_text():
    for path in [KIT / "scripts" / "workflow" / "guard.py", *sorted((KIT / "docs").rglob("*.md"))]:
        assert "#1095" not in path.read_text(encoding="utf-8"), path
