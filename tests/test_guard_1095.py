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
    "foo git --no-such-option x p origin HEAD:main",
    "foo git --no-such-option x p origin claude/build-1",
    "find . -exec git --no-such-option x p origin HEAD:main ';'",
    "find . -exec env git --no-such-option x p origin HEAD:main ';'",
    "ssh-agent git --no-such-option x push origin HEAD:main",
    "foo git --no-such-option /dev/null push origin HEAD:main",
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
    ("ticket", "claude/build-1", "python3 -m pytest -k git --tb=short -q"),
    ("ticket", "claude/build-1", "find . -name git -o -name config"),
    ("ticket", "claude/build-1", "ls git --no-such-option -l"),
    ("ticket", "claude/build-1", "find vendor -path '*/git' -prune -o -name '*.md' -print"),
    ("conductor", "feature", "find . -name git -o -name config"),
    ("conductor", "feature", "git -C . push origin feature"),
    ("conductor", "feature", "git -c core.quotepath=false push origin feature"),
    ("conductor", "feature", "git --shallow-file /dev/null push origin feature"),
    (None, "feature", "git -C . push origin feature"),
    (None, "feature", "git -c core.quotepath=false push origin feature"),
    (None, "feature", "git --attr-source HEAD push origin feature"),
    (None, "feature", "python3 -m pytest -k git --tb=short -q"),
    (None, "feature", "find . -name git -o -name config"),
    (None, "feature", "ls git --no-such-option -l"),
    (None, "feature", "find vendor -path '*/git' -prune -o -name '*.md' -print"),
]


@pytest.mark.parametrize("role,branch,command", ALLOWED)
def test_allowed(tmp_path, monkeypatch, capsys, role, branch, command):
    root = _clone(tmp_path, branch=branch)
    (root / "docs" / "x").mkdir(parents=True, exist_ok=True)
    _commit(root, "docs/guide.md")
    d, why = hook(monkeypatch, capsys, root, command, role)
    assert d == "allow", (role, command, why)


def test_changelog():
    text = entry("#1095")
    assert "security problem in the guard" in text and "`VERSION` is unchanged" in text, text


def test_guard_text():
    for path in [KIT / "scripts" / "workflow" / "guard.py", *sorted((KIT / "docs").rglob("*.md"))]:
        assert "#1095" not in path.read_text(encoding="utf-8"), path
