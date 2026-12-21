"""#420: under `code_writers = "ticket"`, a `git push` to `project.repo`
with submodule recursion in force (`--recurse-submodules` other than `no` or
`check`, or, without it, `push.recurseSubmodules` or `submodule.recurse`)
in a repository with submodules is one the guard can't tell about: git also
runs `git push <remote> <refspecs>` in each submodule with new commits,
whose code the push rule never reads. Asked in attended work, refused in the
conductor (fail closed). Recursion off, or no submodules, decides as today;
under `"any"` and with `code_writers` absent, every case decides as today.

Through `workflow hook guard`, run as Claude Code runs it, in temporary git
repositories cloned from a bare remote (`…/acme/demo.git`), the submodule a
clone of that same remote. The commands are data given to the hook; only
the set-up runs."""

import os
import shutil

import pytest

from changelog_notes import since_0110
from conftest import KIT, git
from kit_text import _read, _sentence
from test_guard_code_commits import CODE, NOT_TICKET, _clone, _on, hook
from test_guard_code_pushes import _commit, _other_remote
from workflow import guard as guard_mod

pytestmark = pytest.mark.usefixtures("_no_user_git_config")

FILE = ["-c", "protocol.file.allow=always"]  # git refuses a local submodule's URL without it
MINE = "git also pushes the submodules' new commits"  # this rule's reason


def _bare(tmp_path, name="proj"):
    return tmp_path / f"{name}-remote" / "acme" / "demo.git"


def _with_submodule(tmp_path, code_writers="ticket"):
    """A clone on `feature` with a submodule `sub` cloned from `project.repo`,
    in which code is committed on `feature`, and the gitlink's change
    committed outside any code path: what the outer push sends carries none."""
    root = _clone(tmp_path, code_writers)
    git(root, *FILE, "submodule", "add", "-q", str(_bare(tmp_path)), "sub")
    git(root, "commit", "-qm", "add the submodule")
    sub = root / "sub"
    git(sub, "config", "user.email", "t@example.com")
    git(sub, "config", "user.name", "t")
    git(sub, "checkout", "-q", "-b", "feature")
    _commit(sub, CODE)
    git(root, "add", "sub")
    git(root, "commit", "-qm", "bump the submodule")
    return root


@pytest.fixture
def subs(tmp_path):
    return _with_submodule(tmp_path)


# What turns recursion on: (the command, the settings to set first).
ON = [
    ("git push --recurse-submodules=on-demand origin feature", ()),
    ("git push --recurse-submodules on-demand origin feature", ()),
    ("git push --recurse-submodules=only origin feature", ()),
    ("git push --recurse on-demand origin feature", ()),
    ("git push --no-recurse-submodules --recurse-submodules=on-demand origin feature", ()),
    ("git push origin feature", ("push.recurseSubmodules", "on-demand")),
    ("git push origin feature", ("push.recurseSubmodules", "only")),
    ("git push origin feature", ("submodule.recurse", "true")),
    ("git push origin feature", ("push.recurseSubmodules", "no", "submodule.recurse", "true")),
    ("git push origin feature", ("submodule.recurse", "true", "push.recurseSubmodules", "no")),
    ("git push", ("submodule.recurse", "true")),
    ("git push origin HEAD", ("submodule.recurse", "true")),
    ("git -c submodule.recurse=true push origin feature", ()),
    ("git -c push.recurseSubmodules=on-demand push origin feature", ()),
    ("git --config-env submodule.recurse=R push origin feature", ()),
    ("GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=submodule.recurse GIT_CONFIG_VALUE_0=true git push origin feature", ()),
    ("git -c submodule.recurse push origin feature", ()),
    ("git -c submodule.recurse=false -c push.recurseSubmodules=on-demand push origin feature", ()),
    ("git -c submodule.recurse=true push origin feature", ("submodule.recurse", "false")),
    # #1090: a `-c` is read as git reads it, but what the guard can't read still counts as on.
    ("git --config-env=submodule.recurse=R push origin feature", ()),
    ("git -c submodule.recurse=false --config-env=submodule.recurse=R push origin feature", ()),
    ("git -c submodule.recurse=false --config-env submodule.recurse=R push origin feature", ("submodule.recurse", "false")),
    ("git -c submodule.recurse=false -c submodule.recurse push origin feature", ()),
    ("git -c submodule.recurse=no -c submodule.recurse=yes push origin feature", ()),
    ("git -c submodule.recurse=false -c submodule.recurse=true push origin feature", ("submodule.recurse", "")),
    ("GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=submodule.recurse GIT_CONFIG_VALUE_0=true git -c submodule.recurse=false push origin feature", ()),
    # #1090, round 1: the push rule.
    ("git -c submodule.recurse=false -c {user.name=x,-c,submodule.recurse=true} push origin feature", ()),
    ("git -c submodule.recurse=false -c {user.name=x,-c,submodule.recurse=true} push origin feature", ("submodule.recurse", "true")),
    ("git -c submodule.recurse=false -c {submodule.recurse=true,} push origin feature", ()),
    ("git -c {submodule.recurse=true,} push origin feature", ("submodule.recurse", "")),
    ("git -c submodule.recurse=false -c {push.recurseSubmodules=on-demand,} push origin feature", ()),
    ("git -c submodule.recurse=false -c user.name=$(echo x -c submodule.recurse=true) push origin feature", ()),
    ("git -c submodule.recurse=false -c user.name=`echo x -c submodule.recurse=true` push origin feature", ()),
    ("git -c submodule.recurse=false -c user.name=$X push origin feature", ()),
    # #1090, round 2: the push rule.
    ("R=1 git -c submodule.recurse=false --config-env{=submodule.recurse=R,=user.name=R} push origin feature", ()),
    ("git -c submodule.recurse=false -c$(echo ' user.name=x -c submodule.recurse=true') push origin feature", ("submodule.recurse", "true")),
    ("git -c submodule.recurse=false -{-config-env=submodule.recurse=SHLVL,p} push origin feature", ()),
    ('X="c submodule.recurse=true"; git -c submodule.recurse=false -$X push origin feature', ()),
    ("git -c submodule.recurse=false -$(echo c submodule.recurse=true) push origin feature", ()),
    ("git -{-config-env=submodule.recurse=SHLVL,p} push origin feature", ("submodule.recurse", "")),
    ("git -c submodule.recurse=false push -{-recurse-submodules=on-demand,v} origin feature", ()),
    ("M=on-demand git -c submodule.recurse=no -{-config-env=push.recurseSubmodules=M,p} push origin feature", ()),
    ("git -c user.name=$X push origin feature", ()),
    ('git -c "submodule.recurse=$V" push origin feature', ()),
    ("git --config-env=user.name=$X push origin feature", ()),
]


def _set(root, settings):
    for k in range(0, len(settings), 2):
        git(root, "config", settings[k], settings[k + 1])


@pytest.mark.parametrize("command, settings", ON)
def test_a_push_with_recursion_in_a_repository_with_submodules_is_asked(tmp_path, monkeypatch, capsys, command, settings):
    root = _with_submodule(tmp_path)
    _set(root, settings)
    git(root, "config", "branch.feature.remote", "origin")
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask", (command, settings, d, why)
    assert "can't tell" in why and "submodule" in why, why
    assert "--no-recurse-submodules" in why and "code path `" not in why, why


@pytest.mark.parametrize("command, settings", ON)
def test_the_conductor_is_refused_it(tmp_path, monkeypatch, capsys, command, settings):
    root = _with_submodule(tmp_path)
    _set(root, settings)
    git(root, "config", "branch.feature.remote", "origin")
    d, why = hook(monkeypatch, capsys, root, command, "conductor")
    assert d == "deny", (command, settings, d, why)
    if not any(w in command for w in (" -c ", "--config-env", "GIT_CONFIG_")):  # else the guard's other rules refuse it first
        assert MINE in why and "the conductor writes no code" in why, why


@pytest.mark.parametrize(
    "name, command",
    [
        ("--config-env=submodule.recurse=SHLVL", "git -c submodule.recurse=false --config-en[v]=submodule.recurse=SHLVL push origin feature"),
        ("--recurse-submodules=on-demand", "git -c submodule.recurse=false push --recurse-submodule[s]=on-demand origin feature"),
    ],
)
def test_the_push_rule_round_2(subs, monkeypatch, capsys, name, command):
    """#1090, round 2: the push rule, with a file of that name in the checkout."""
    (subs / name).write_text("")
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why and "--no-recurse-submodules" in why, (command, d, why)
    assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny", command


@pytest.mark.parametrize("who", list(NOT_TICKET))
def test_every_session_that_writes_no_code_gets_it(tmp_path, monkeypatch, capsys, who):
    role, branch = NOT_TICKET[who]
    root = _with_submodule(tmp_path)
    _on(root, branch)
    command = f"git push --recurse-submodules=on-demand origin {branch}"
    want = "deny" if role == "conductor" else "ask"
    for mode in (None, "default"):
        d, why = hook(monkeypatch, capsys, root, command, role, mode)
        assert d == want and MINE in why, (who, mode, d, why)
    for mode in ("bypassPermissions", "dontAsk"):  # nobody there to ask
        d, why = hook(monkeypatch, capsys, root, command, role, mode)
        assert d == "deny" and MINE in why, (who, mode, d, why)


def test_the_ask_says_why_and_how_to_push_without_it(subs, monkeypatch, capsys):
    d, why = hook(monkeypatch, capsys, subs, "git push --recurse-submodules=on-demand origin feature")
    assert d == "ask", why
    reason = why.partition("] ")[2]
    assert reason.startswith("the guard can't tell what `git push` would send to `acme/demo`"), reason
    assert MINE in reason, reason
    assert "`.gitmodules`" in reason and "push with `--no-recurse-submodules`" in reason, reason


ROUND_1_B = [
    "git config submodule.recurse true && git push origin feature",
    "git config --global submodule.recurse true; git push origin feature",
    "git config --local --bool submodule.recurse true; git push origin feature",
    "git config --add submodule.recurse true; git push origin feature",
    "git config set --append submodule.recurse true; git push origin feature",
    "git config --unset submodule.recurse; git push origin feature",
    "git config push.recurseSubmodules on-demand; git push origin feature",
    "git config --rename-section other submodule; git push origin feature",
]


@pytest.mark.parametrize("command", ROUND_1_B)
def test_the_guard_round_1_b(subs, monkeypatch, capsys, command):
    """The guard (round 1)."""
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, subs, command, "conductor")
    assert d == "deny" and (MINE in why or "git config push." in command), (command, d, why)  # else refused by another rule first


@pytest.mark.parametrize(
    "command",
    [
        "git config user.name t && git push origin feature",
        "git config --get submodule.recurse; git push origin feature",
        "git config submodule.recurse true && git push --no-recurse-submodules origin feature",
    ],
)
def test_the_guard_round_1_b_too(subs, monkeypatch, capsys, command):
    """The guard (round 1)."""
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, subs, command, role) == ("allow", ""), (command, role)


def test_the_guard_round_1_b_without_submodules(tmp_path, monkeypatch, capsys):
    """The guard (round 1)."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, ROUND_1_B[0], role) == ("allow", ""), role


@pytest.mark.parametrize("before", ["HOME={home} ", "git config submodule.recurse true && "])
def test_recursion_set_by_the_command_for_a_push_by_url(subs, tmp_path, monkeypatch, capsys, before):
    """A push by URL with its refspecs goes there whatever the config says,
    but what the command sets still decides whether git recurses."""
    home = tmp_path / "home"
    home.mkdir()
    (home / ".gitconfig").write_text("[submodule]\n\trecurse = true\n")
    url = _bare(tmp_path)
    command = before.format(home=home) + f"git push {url} feature"
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, subs, command, "conductor")
    assert d == "deny" and MINE in why, (command, d, why)
    off = before.format(home=home) + f"git push --no-recurse-submodules {url} feature"
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, subs, off, role) == ("allow", ""), (off, role)


# ---------- recursion off: as today ----------


OFF = [
    ("git push origin feature", ()),
    ("git push --no-recurse-submodules origin feature", ()),
    ("git push --recurse-submodules=check origin feature", ()),
    ("git push --recurse-submodules=no origin feature", ()),
    ("git push --recurse-submodules=false origin feature", ()),
    ("git push --recurse-submodules= origin feature", ()),
    ("git push --recurse-submodules=on-demand --no-recurse-submodules origin feature", ()),
    ("git push --no-recurse-submodules origin feature", ("submodule.recurse", "true")),
    ("git push --recurse-submodules=check origin feature", ("push.recurseSubmodules", "on-demand")),
    ("git push origin feature", ("push.recurseSubmodules", "check")),
    ("git push origin feature", ("push.recurseSubmodules", "no")),
    ("git push origin feature", ("submodule.recurse", "false")),
    ("git push --dry-run --recurse-submodules=on-demand origin feature", ()),
]


@pytest.mark.parametrize("command, settings", OFF)
def test_recursion_off_decides_as_today(tmp_path, monkeypatch, capsys, command, settings):
    root = _with_submodule(tmp_path)
    _set(root, settings)
    for role in (None, "conductor"):
        d, why = hook(monkeypatch, capsys, root, command, role)
        assert d == "allow", (command, settings, role, d, why)
    _commit(root, CODE)  # a code commit the outer push sends: refused for its code, as today
    if "--dry-run" not in command:
        d, why = hook(monkeypatch, capsys, root, command)
        assert d == "deny" and "code path `src/app.py` (src/**)" in why and MINE not in why, (command, why)


@pytest.mark.parametrize("command, settings", ON)
@pytest.mark.usefixtures("below_the_gate")
def test_no_submodules_decides_as_today(tmp_path, monkeypatch, capsys, command, settings):
    root = _clone(tmp_path)
    _set(root, settings)
    git(root, "config", "branch.feature.remote", "origin")
    _commit(root, "docs/guide.md")
    # Settings given on the command line are asked about by the guard's other rules, as today.
    other_rule = any(w in command for w in (" -c ", "--config-env", "GIT_CONFIG_"))
    for role in (None, "conductor"):
        d, why = hook(monkeypatch, capsys, root, command, role)
        assert MINE not in why and (other_rule or d == "allow"), (command, settings, role, d, why)
    _commit(root, CODE)
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "deny" and "code path `src/app.py` (src/**)" in why and MINE not in why, (command, why)


def test_a_key_with_no_value_turns_recursion_on(subs, monkeypatch, capsys):
    """git reads `[submodule] recurse`, with no `=`, as true."""
    with open(subs / ".git" / "config", "a") as f:
        f.write("[submodule]\n\trecurse\n")
    d, why = hook(monkeypatch, capsys, subs, "git push origin feature")
    assert d == "ask" and MINE in why, why


def test_a_code_commit_beside_a_submodule_is_still_refused_for_its_code(subs, monkeypatch, capsys):
    """A push the guard can read that carries code is refused, as today,
    with recursion on or off."""
    _commit(subs, CODE)
    for command in ("git push origin feature", "git push --recurse-submodules=on-demand origin feature"):
        for role in (None, "conductor"):
            d, why = hook(monkeypatch, capsys, subs, command, role)
            assert d == "deny" and "code path `src/app.py` (src/**)" in why and MINE not in why, (command, role, why)


# ---------- what counts as having submodules ----------


def test_a_submodule_only_in_the_commits_it_sends_counts(tmp_path, monkeypatch, capsys):
    """No `.gitmodules`, no gitlink in the index, nothing under
    `.git/modules`: a repository nested in the checkout, and a gitlink to it
    only in a commit the push sends, which git reads to find what to push."""
    root = _clone(tmp_path)
    git(tmp_path, "clone", "-q", str(_bare(tmp_path)), str(root / "nested"))
    git(root, "checkout", "-q", "-b", "other")
    git(root, "add", "nested")
    git(root, "commit", "-qm", "a gitlink")
    git(root, "checkout", "-q", "feature")  # `nested` stays, as an untracked repository
    assert not (root / ".gitmodules").exists() and "160000" not in git(root, "ls-files", "-s")
    d, why = hook(monkeypatch, capsys, root, "git push --recurse-submodules=on-demand origin other")
    assert d == "ask" and "submodule `nested`" in why, why
    assert hook(monkeypatch, capsys, root, "git push --recurse-submodules=on-demand origin other", "conductor")[0] == "deny"
    # Sent without recursion, or once on the remote's tracking refs, which git doesn't read again: as today.
    assert hook(monkeypatch, capsys, root, "git push origin other") == ("allow", "")
    git(root, "push", "-q", "origin", "other")
    assert hook(monkeypatch, capsys, root, "git push --recurse-submodules=on-demand origin other") == ("allow", "")
    # Given a URL, git reads every commit the push's refs reach, the remote's tracking refs among them.
    url = str(_bare(tmp_path))
    d, why = hook(monkeypatch, capsys, root, f"git push --recurse-submodules=on-demand {url} other")
    assert d == "ask" and "submodule `nested`" in why, why


def test_a_gitlink_in_the_index_counts(tmp_path, monkeypatch, capsys):
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    git(tmp_path, "clone", "-q", str(_bare(tmp_path)), str(root / "nested"))
    git(root, "add", "nested")  # staged, not committed: no commit the push sends holds it
    d, why = hook(monkeypatch, capsys, root, "git push --recurse-submodules=on-demand origin feature")
    assert d == "ask" and "index" in why, why


def test_modules_under_the_git_directory_count(tmp_path, monkeypatch, capsys):
    root = _with_submodule(tmp_path)
    git(root, "push", "-q", "--no-recurse-submodules", "origin", "feature")
    git(root, "rm", "-q", "sub")
    (root / ".gitmodules").unlink(missing_ok=True)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "drop the submodule")
    assert (root / ".git/modules/sub").is_dir()
    d, why = hook(monkeypatch, capsys, root, "git push --recurse-submodules=on-demand origin feature")
    assert d == "ask" and "`.git/modules`" in why, why


def _round_1_a(tmp_path, replace=True):
    root = _clone(tmp_path)
    nested = root / "nested"
    git(tmp_path, "clone", "-q", str(_bare(tmp_path)), str(nested))
    git(nested, "config", "user.email", "t@example.com")
    git(nested, "config", "user.name", "t")
    git(nested, "checkout", "-q", "-b", "feature")
    _commit(nested, CODE)
    _commit(root, "docs/guide.md")
    plain = git(root, "rev-parse", "HEAD").strip()
    git(root, "checkout", "-q", "-b", "tmp", "feature~1")
    git(root, "add", "nested")
    _commit(root, "docs/guide.md")
    other = git(root, "rev-parse", "HEAD").strip()
    git(root, "checkout", "-q", "feature")
    git(root, "branch", "-q", "-D", "tmp")
    if not replace:
        return root, plain, other
    git(root, "replace", plain, other)
    return root


@pytest.mark.parametrize(
    "command, settings",
    [
        ("git push --recurse-submodules=on-demand origin feature", ()),
        ("git -c submodule.recurse=true push origin feature", ()),
        ("git push origin feature", ("submodule.recurse", "true")),
    ],
)
def test_the_guard_round_1_a(tmp_path, monkeypatch, capsys, command, settings):
    """The guard (round 1)."""
    root = _round_1_a(tmp_path)
    _set(root, settings)
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, root, command, "conductor")
    assert d == "deny", (command, d, why)
    assert hook(monkeypatch, capsys, root, "git push --no-recurse-submodules origin feature") == ("allow", "")


def test_the_guard_round_1_a_too(tmp_path, monkeypatch, capsys):
    """The guard (round 1)."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    on = "git push --recurse-submodules=on-demand origin feature"
    assert hook(monkeypatch, capsys, root, on) == ("allow", "")
    d, why = hook(monkeypatch, capsys, root, f"GIT_REPLACE_REF_BASE=refs/x/ {on}")
    assert d == "ask" and MINE in why, why
    assert hook(monkeypatch, capsys, root, f"GIT_REPLACE_REF_BASE=refs/x/ {on}", "conductor")[0] == "deny"
    assert hook(monkeypatch, capsys, root, "GIT_REPLACE_REF_BASE=refs/x/ git push origin feature") == ("allow", "")
    monkeypatch.setenv("GIT_REPLACE_REF_BASE", "refs/x/")
    d, why = hook(monkeypatch, capsys, root, on)
    assert d == "ask" and MINE in why, why
    assert hook(monkeypatch, capsys, root, "git push origin feature") == ("allow", "")


def _round_2_a(tmp_path):
    root = _clone(tmp_path)
    nested = root / "nested"
    git(tmp_path, "clone", "-q", str(_bare(tmp_path)), str(nested))
    git(nested, "config", "user.email", "t@example.com")
    git(nested, "config", "user.name", "t")
    git(nested, "checkout", "-q", "-b", "feature")
    _commit(nested, CODE)
    git(root, "add", "nested")
    _commit(root, "docs/guide.md")
    git(root, "push", "-q", "--no-recurse-submodules", "origin", "feature:refs/heads/base-p")
    _commit(root, "docs/guide.md", "again\n")
    tip = git(root, "rev-parse", "HEAD").strip()
    first = git(root, "rev-list", "--max-parents=0", "HEAD").strip()
    git(root, "checkout", "-q", "-b", "work", "origin/main")
    g = tmp_path / "g"
    g.write_text(f"{tip} {first}\n")
    return root, g


@pytest.mark.parametrize(
    "command",
    [
        "GIT_GRAFT_FILE={g} git push --recurse-submodules=on-demand origin feature",
        "export GIT_GRAFT_FILE={g}; git push --recurse-submodules=on-demand origin feature",
        "env GIT_GRAFT_FILE={g} git push --recurse-submodules=on-demand origin feature",
        "GIT_GRAFT_FILE={g} git -c submodule.recurse=true push origin feature",
    ],
)
def test_the_guard_round_2_a(tmp_path, monkeypatch, capsys, command):
    """The guard (round 2)."""
    root, g = _round_2_a(tmp_path)
    command = command.format(g=g)
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, root, command, "conductor")
    assert d == "deny", (command, d, why)
    off = f"GIT_GRAFT_FILE={g} git push --no-recurse-submodules origin feature"
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, off, role) == ("allow", ""), role


def test_the_guard_round_2_a_too(tmp_path, monkeypatch, capsys):
    """The guard (round 2)."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    on = "git push --recurse-submodules=on-demand origin feature"
    assert hook(monkeypatch, capsys, root, on) == ("allow", "")
    monkeypatch.setenv("GIT_GRAFT_FILE", str(tmp_path / "g"))
    d, why = hook(monkeypatch, capsys, root, on)
    assert d == "ask" and MINE in why, why
    assert hook(monkeypatch, capsys, root, on, "conductor")[0] == "deny"
    assert hook(monkeypatch, capsys, root, "git push origin feature") == ("allow", "")


def _round_2_b(tmp_path, elsewhere=False):
    root = _clone(tmp_path)
    nested = root / "nested"
    git(tmp_path, "clone", "-q", str(_bare(tmp_path)), str(nested))
    git(nested, "config", "user.email", "t@example.com")
    git(nested, "config", "user.name", "t")
    git(nested, "checkout", "-q", "-b", "feature")
    _commit(nested, CODE)
    if elsewhere:
        git(root, "push", "-q", "origin", "origin/main:refs/heads/old")
    git(root, "add", "nested")
    git(root, "commit", "-qm", "gitlink")
    git(root, "rm", "-q", "--cached", "nested")
    git(root, "update-ref", "refs/remotes/origin/old", "HEAD")
    return root


@pytest.mark.parametrize(
    "before, elsewhere",
    [
        ("git fetch --prune origin && ", False),
        ("git remote prune origin && ", False),
        ("git remote update --prune && ", False),
        ("git fetch origin && ", True),
    ],
)
def test_the_guard_round_2_b(tmp_path, monkeypatch, capsys, before, elsewhere):
    """The guard (round 2)."""
    root = _round_2_b(tmp_path, elsewhere)
    command = before + "git push --recurse-submodules=on-demand origin feature"
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, root, command, "conductor")
    assert d == "deny" and MINE in why, (command, d, why)
    for off in (before + "git push --no-recurse-submodules origin feature", "git status && git push --recurse-submodules=on-demand origin feature"):
        for role in (None, "conductor"):
            assert hook(monkeypatch, capsys, root, off, role) == ("allow", ""), (off, role)


def test_the_guard_round_2_b_too(tmp_path, monkeypatch, capsys):
    """The guard (round 2)."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    on = "git push --recurse-submodules=on-demand origin feature"
    for before in ("git status && ", "git config submodule.recurse true && "):
        for role in (None, "conductor"):
            assert hook(monkeypatch, capsys, root, before + on, role) == ("allow", ""), (before, role)


@pytest.mark.parametrize("way", ["fetch", "link"])
def test_the_guard_round_2_c(tmp_path, monkeypatch, capsys, way):
    """The guard (round 2)."""
    root, plain, other = _round_1_a(tmp_path, replace=False)
    if way == "fetch":
        git(root, "push", "-q", "--no-recurse-submodules", str(_bare(tmp_path)), f"{other}:refs/replace/{plain}")
        git(root, "config", "--add", "remote.origin.fetch", "+refs/replace/*:refs/replace/*")
        before = "git fetch origin && "
    else:
        (root / ".git" / "refs" / "replace").mkdir(exist_ok=True)
        (root / "rr").symlink_to(".git/refs/replace")
        (root / "val").write_text(other + "\n")
        before = f"cp val rr/{plain} && "
    command = before + "git push --recurse-submodules=on-demand origin feature"
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, root, command, "conductor")
    assert d == "deny" and MINE in why, (command, d, why)
    off = before + "git push --no-recurse-submodules origin feature"
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, off, role) == ("allow", ""), (off, role)


@pytest.mark.parametrize(
    "before",
    [
        "cp rec.cfg.src rec.cfg && ",
        "git log -1 --output=rec.cfg --format='[submodule]%nrecurse = true' && ",
        'printf "[submodule]\\n\\trecurse = true\\n" > {dir}/inc.cfg; ',
        "git config --get user.name > rec.cfg && ",
        "git config --file rec.cfg user.name t && ",
    ],
)
def test_the_guard_round_2_d(subs, tmp_path, monkeypatch, capsys, before):
    """The guard (round 2)."""
    inc = tmp_path / "inc"
    inc.mkdir()
    git(subs, "config", "include.path", "../rec.cfg")
    git(subs, "config", "--add", "include.path", str(inc / "inc.cfg"))
    (subs / "rec.cfg.src").write_text("[submodule]\n\trecurse = true\n")
    before = before.format(dir=inc)
    command = before + "git push origin feature"
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, subs, command, "conductor")
    assert d == "deny" and MINE in why, (command, d, why)
    for off in (before + "git push --no-recurse-submodules origin feature", "git status && git push origin feature"):
        for role in (None, "conductor"):
            assert hook(monkeypatch, capsys, subs, off, role) == ("allow", ""), (off, role)


def test_the_guard_round_2_d_without_submodules(tmp_path, monkeypatch, capsys):
    """The guard (round 2)."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    _fails_closed(monkeypatch, capsys, root, "cp docs/guide.md docs/copy.md && git push origin feature")
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, "git push origin feature", role) == ("allow", ""), role


@pytest.mark.parametrize(
    "command",
    [
        "echo true | xargs git config submodule.recurse; git push origin feature",
        "echo true | xargs -n1 git config submodule.recurse; git push origin feature",
        "xargs git config submodule.recurse <<< true; git push origin feature",
        "xargs git config submodule.recurse < /dev/null; git push origin feature",
    ],
)
def test_the_guard_round_2_e(subs, monkeypatch, capsys, command):
    """The guard (round 2)."""
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, subs, command, "conductor")
    assert d == "deny", (command, d, why)


def test_a_bare_repository_pushes_no_submodule(tmp_path, monkeypatch, capsys):
    """git recurses into submodules only from a repository with a work tree."""
    root = _with_submodule(tmp_path)
    git(root, "push", "-q", "--no-recurse-submodules", "origin", "feature")
    git(root, "checkout", "-q", "-b", "extra")
    _commit(root / "sub", "docs/guide.md")
    git(root, "add", "sub")
    git(root, "commit", "-qm", "bump it again")  # a gitlink's change on no tracking ref
    mirror = tmp_path / "proj" / "mirror.git"
    git(tmp_path, "clone", "-q", "--bare", str(root), str(mirror))
    git(mirror, "remote", "add", "up", str(_bare(tmp_path)))
    git(mirror, "fetch", "-q", "up")
    command = f"git -C {mirror} push --recurse-submodules=on-demand up extra"
    assert hook(monkeypatch, capsys, root, command) == ("allow", "")


# ---------- the other parts of the command ----------


def _off(command):
    """The command with recursion off for each of its pushes."""
    return command.replace("--recurse-submodules=on-demand ", "").replace("git push ", "git push --no-recurse-submodules ")


def _fails_closed(monkeypatch, capsys, root, command):
    """`command` is one the guard can't tell about (asked, refused in the
    conductor), and decides as today with `--no-recurse-submodules`."""
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, root, command, "conductor")
    assert d == "deny", (command, d, why)
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, _off(command), role) == ("allow", ""), (_off(command), role)


PUSH = "git push origin feature"
# Beside these, the guard is sure nothing changes what git reads: a read, a fetch, another push, a `git config` of
# another setting.
SURE = [
    "git fetch origin && {push}",
    "git fetch && {push}",
    "{push} && git push origin feature:refs/heads/other",
    "git -C sub config --get remote.origin.url; {push}",
    "git config user.name t && {push}",
    "git status; {push}",
    "git log --oneline | head -n 3; {push}",
    "echo done && {push}",
    "{push} 2>&1 | tail -n 3",
]
# Beside these, it isn't: a program, a write, a link, a copy, a move, a removal, a one-liner, a part `xargs` feeds, a wrapper,
# another git command, a `git config` that may change which files git reads.
UNSURE = [
    "npm test && {push}",
    "npm test 2>&1 | tail -n 5 && {push}",
    "make lint && {push}",
    "set -e; {push}",
    "export FOO=1; {push}",
    "sleep 1 && {push}",
    "echo $(date) && {push}",
    "echo done > notes.md && {push}",
    "touch x && {push}",
    "cp docs/guide.md docs/copy.md && {push}",
    "mv docs/guide.md docs/moved.md && {push}",
    "ln -s guide.md docs/linked.md && {push}",
    "rm docs/guide.md && {push}",
    """python3 -c "print(1)" && {push}""",
    "find docs -name '*.md' | xargs wc -l && {push}",
    "git add docs && {push}",
    "git fetch origin > fetch.log && {push}",
    "time -o fetch.log git fetch origin && {push}",
    "git config core.bare false && {push}",
    "{push} && npm test",
]


@pytest.mark.parametrize("settings", [(), ("push.recurseSubmodules", "no"), ("push.recurseSubmodules", "check"), ("submodule.recurse", "false")])
@pytest.mark.parametrize("before", SURE)
def test_other_parts_with_recursion_off_decide_as_today(subs, monkeypatch, capsys, before, settings):
    """With recursion off, a push beside parts the guard is sure leave what
    git reads unchanged decides as today."""
    _set(subs, settings)
    command = before.format(push=PUSH)
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, subs, command, role) == ("allow", ""), (command, settings, role)
        assert hook(monkeypatch, capsys, subs, _off(command), role) == ("allow", ""), (command, settings, role)


@pytest.mark.parametrize("settings", [(), ("push.recurseSubmodules", "no"), ("submodule.recurse", "false")])
@pytest.mark.parametrize("before", UNSURE)
@pytest.mark.usefixtures("below_the_gate")
def test_other_parts_the_guard_cant_be_sure_of_fail_closed(subs, monkeypatch, capsys, before, settings):
    """Beside a part the guard can't be sure leaves what git reads unchanged,
    a push without `--no-recurse-submodules` is one it can't tell about,
    recursion on or off (the cost of failing closed); with it, as today."""
    _set(subs, settings)
    _fails_closed(monkeypatch, capsys, subs, before.format(push=PUSH))


def test_a_part_beside_the_push_that_posts_fails_closed_too(subs, monkeypatch, capsys):
    """`gh pr create` after the push counts as any program does; with
    `--no-recurse-submodules`, the guard decides it as today."""
    command = PUSH + " && gh pr create --fill"
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, why
    assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny"
    for role in (None, "conductor"):
        assert MINE not in hook(monkeypatch, capsys, subs, _off(command), role)[1], role


@pytest.mark.parametrize("push", ["git push origin feature", "git push --recurse-submodules=on-demand origin feature"])
@pytest.mark.parametrize(
    "before",
    [
        "git fetch origin && {push}",
        "git fetch --prune origin && {push}",
        "git remote prune origin && {push}",
        "git remote update && {push}",
        "{push} && git push origin feature:refs/heads/other",
        "git config submodule.recurse true && {push}",
        "git status; {push}",
    ],
)
def test_other_parts_without_submodules_decide_as_today(tmp_path, monkeypatch, capsys, before, push):
    """With recursion on and no submodule in any commit the push's refs
    reach, a push beside parts the guard is sure leave what git reads
    unchanged decides as today, a fetch or another push among them."""
    root = _clone(tmp_path)
    git(root, "config", "submodule.recurse", "true")
    _commit(root, "docs/guide.md")
    command = before.format(push=push)
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, command, role) == ("allow", ""), (command, role)


@pytest.mark.parametrize("push", ["git push origin feature", "git push --recurse-submodules=on-demand origin feature"])
@pytest.mark.parametrize("before", ["npm test && {push}", "cp docs/guide.md docs/copy.md && {push}", "touch x && {push}", "git add docs && {push}", "{push} && npm test"])
def test_other_parts_the_guard_cant_be_sure_of_fail_closed_without_submodules(tmp_path, monkeypatch, capsys, before, push):
    """Without submodules too, recursion on or off: another part may add
    them, or turn recursion on."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    _fails_closed(monkeypatch, capsys, root, before.format(push=push))


def test_the_reason_names_the_other_part(subs, monkeypatch, capsys):
    """The reason says what turns recursion on, and both ways out."""
    d, why = hook(monkeypatch, capsys, subs, "git config submodule.recurse true && git push origin feature")
    assert d == "ask" and "another part of the command, `git config submodule.recurse`," in why, why
    assert "push with `--no-recurse-submodules`, or in a command of its own" in why, why
    d, why = hook(monkeypatch, capsys, subs, "git push --recurse-submodules=on-demand origin feature")
    assert d == "ask" and "another part" not in why and "in a command of its own" not in why, why


def _round_3_c(tmp_path, replace):
    """A gitlink commit already on the remote, and a docs commit on it."""
    root = _clone(tmp_path)
    nested = root / "nested"
    git(tmp_path, "clone", "-q", str(_bare(tmp_path)), str(nested))
    git(nested, "config", "user.email", "t@example.com")
    git(nested, "config", "user.name", "t")
    git(nested, "checkout", "-q", "-b", "feature")
    _commit(nested, CODE)
    git(root, "add", "nested")
    _commit(root, "docs/guide.md")
    if replace:
        git(root, "push", "-q", "--no-recurse-submodules", "origin", "HEAD:refs/heads/base-p")
    else:
        git(root, "update-ref", "refs/remotes/origin/base-p", "HEAD")
    _commit(root, "docs/guide.md", "again\n")
    tip = git(root, "rev-parse", "HEAD").strip()
    git(root, "rm", "-q", "--cached", "nested")
    if replace:
        first = git(root, "rev-list", "--max-parents=0", "HEAD").strip()
        git(root, "replace", "--graft", tip, first)
        (tmp_path / "rsha").write_text(git(root, "rev-parse", f"refs/replace/{tip}"))
        git(root, "update-ref", "-d", f"refs/replace/{tip}")
        (root / ".git" / "refs" / "replace").mkdir(exist_ok=True)
        (root / "rr").symlink_to(".git/refs/replace")
    (root / "cfg").symlink_to(".git/config")
    inc = tmp_path / "inc"
    inc.mkdir()
    git(root, "config", "include.path", str(inc / "inc.cfg"))
    return root, tip


@pytest.mark.parametrize(
    "before",
    [
        "printf '[submodule]\\n\\trecurse = true\\n' > {inc}/inc.cfg; git fetch --prune origin && ",
        "git fetch --prune origin && ",
    ],
)
def test_the_guard_round_3_a(tmp_path, monkeypatch, capsys, before):
    """The guard (round 3)."""
    root = _round_2_b(tmp_path)
    inc = tmp_path / "inc"
    inc.mkdir()
    git(root, "config", "include.path", str(inc / "inc.cfg"))
    before = before.format(inc=inc)
    command = before + "git push origin feature"
    if "printf" in before:
        d, why = hook(monkeypatch, capsys, root, command)
        assert d == "ask" and MINE in why, (command, d, why)
        assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny"
    else:
        for role in (None, "conductor"):
            assert hook(monkeypatch, capsys, root, command, role) == ("allow", ""), role
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, _off(command), role) == ("allow", ""), role


@pytest.mark.parametrize("command", ["git config core.bare false && {push}", "git config core.worktree {root} && {push}"])
def test_the_guard_round_3_b(subs, monkeypatch, capsys, command):
    """The guard (round 3)."""
    git(subs, "config", "core.bare", "true")
    command = command.format(root=subs, push="git push --recurse-submodules=on-demand origin feature")
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, (command, d, why)
    assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny"
    assert hook(monkeypatch, capsys, subs, "git push --recurse-submodules=on-demand origin feature") == ("allow", "")


def test_the_guard_round_3_b_too(tmp_path, monkeypatch, capsys):
    """The guard (round 3)."""
    root = _with_submodule(tmp_path)
    git(root, "push", "-q", "--no-recurse-submodules", "origin", "feature")
    git(root, "checkout", "-q", "-b", "extra")
    _commit(root / "sub", "docs/guide.md")
    git(root, "add", "sub")
    git(root, "commit", "-qm", "bump it again")
    mirror = tmp_path / "proj" / "mirror.git"
    git(tmp_path, "clone", "-q", "--bare", str(root), str(mirror))
    git(mirror, "remote", "add", "up", str(_bare(tmp_path)))
    git(mirror, "fetch", "-q", "up")
    git(root / "sub", "remote", "add", "up", str(_bare(tmp_path)))
    git(root / "sub", "branch", "extra")
    push = f"git --git-dir={mirror} push --recurse-submodules=on-demand up extra"
    command = f"git --git-dir={mirror} config core.bare false && {push}"
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny"
    assert hook(monkeypatch, capsys, root, push) == ("allow", "")


def test_the_guard_round_3_c(tmp_path, monkeypatch, capsys):
    """The guard (round 3)."""
    root, plain, other = _round_1_a(tmp_path, replace=False)
    (root / ".git" / "refs" / "replace").mkdir(exist_ok=True)
    (root / "rr").symlink_to(".git/refs/replace")
    (root / "val").write_text(other + "\n")
    git(root, "config", "include.path", "../rec.cfg")
    (root / "rec.cfg.src").write_text("[submodule]\n\trecurse = true\n")
    command = f"cp rec.cfg.src rec.cfg && cp val rr/{plain} && git push origin feature"
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny"
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, _off(command), role) == ("allow", ""), role


@pytest.mark.parametrize("where", ["cfg", "{inc}/inc.cfg"])
def test_the_guard_round_3_d(tmp_path, monkeypatch, capsys, where):
    """The guard (round 3)."""
    root, tip = _round_3_c(tmp_path, replace=True)
    where = where.format(inc=tmp_path / "inc")
    command = f'printf "[submodule]\\n\\trecurse = true\\n" >> {where}; cp {tmp_path}/rsha rr/{tip}; git push origin feature'
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny"
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, _off(command), role) == ("allow", ""), role


def test_the_guard_round_3_e(tmp_path, monkeypatch, capsys):
    """The guard (round 3)."""
    root, _ = _round_3_c(tmp_path, replace=False)
    command = 'printf "[submodule]\\n\\trecurse = true\\n" >> cfg; git fetch --prune origin; git push origin feature'
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny"
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, _off(command), role) == ("allow", ""), role


def test_the_guard_round_3_f(tmp_path, monkeypatch, capsys):
    """The guard (round 3)."""
    root = _round_2_b(tmp_path, elsewhere=True)
    command = "git push origin --delete old && git push --recurse-submodules=on-demand origin feature"
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny"


@pytest.mark.parametrize(
    "before",
    [
        "git fetch --depth=1 origin && ",
        "make lint > $LOG && ",
        "git config core.bare false && ",
        "git config --remove-section core && ",
        "find docs -name '*.md' | xargs wc -l && ",
    ],
)
@pytest.mark.usefixtures("below_the_gate")
def test_the_guard_round_3_g(tmp_path, monkeypatch, capsys, before):
    """The guard (round 3)."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    command = before + "git push --recurse-submodules=on-demand origin feature"
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny"
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, _off(command), role) == ("allow", ""), role


@pytest.mark.parametrize("with_submodule", [False, True])
@pytest.mark.parametrize("before", ["git config core.bare false && ", "git config --file notes.cfg user.name t && ", "git config -fnotes.cfg core.bare true && "])
def test_a_config_write_that_may_change_which_files_git_reads_fails_closed(tmp_path, monkeypatch, capsys, before, with_submodule):
    """A `git config` of `core.*`, or in a file of its own, counts with
    recursion off too, submodules or none: the guard isn't sure it leaves
    what git reads unchanged."""
    root = _with_submodule(tmp_path) if with_submodule else _clone(tmp_path)
    if not with_submodule:
        _commit(root, "docs/guide.md")
    _fails_closed(monkeypatch, capsys, root, before + "git push origin feature")


@pytest.mark.parametrize("before", ["git config --file .git/config user.name t && ", "git -C sub config --file notes.cfg user.name t && "])
def test_a_config_write_to_a_file_git_may_read_still_counts(subs, monkeypatch, capsys, before):
    """A `--file` git reads, or one the guard can't place, may still turn
    recursion on."""
    command = before + "git push origin feature"
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, (command, d, why)
    assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny"


def _pass_1_a(tmp_path):
    """The guard (pass 1)."""
    root = _clone(tmp_path)
    nested = root / "nested"
    git(tmp_path, "clone", "-q", str(_bare(tmp_path)), str(nested))
    git(nested, "config", "user.email", "t@example.com")
    git(nested, "config", "user.name", "t")
    git(nested, "checkout", "-q", "-b", "feature")
    _commit(nested, CODE)
    git(root, "branch", "-q", "other")
    git(root, "checkout", "-q", "-b", "tmp")
    git(root, "add", "nested")
    _commit(root, "docs/guide.md")
    git(root, "push", "-q", "--no-recurse-submodules", "origin", "HEAD:refs/tags/t", "HEAD:refs/heads/base-g")
    git(root, "checkout", "-q", "feature")
    git(root, "branch", "-q", "-D", "tmp")
    git(root, "update-ref", "-d", "refs/remotes/origin/base-g")
    git(root, "fetch", "-q", "origin", "HEAD")
    return root


@pytest.mark.parametrize(
    "command, setting",
    [
        ("git fetch origin tag t && git push --tags --recurse-submodules=on-demand origin feature", None),
        ("git fetch origin && git push --tags --recurse-submodules=on-demand origin feature", "--tags"),
        ("git fetch origin base-g && git push --recurse-submodules=on-demand origin FETCH_HEAD:refs/heads/other", None),
    ],
)
def test_the_guard_pass_1_a(tmp_path, monkeypatch, capsys, command, setting):
    """The guard (pass 1)."""
    root = _pass_1_a(tmp_path)
    if setting:
        git(root, "config", "remote.origin.tagOpt", setting)
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, root, command, "conductor")
    assert d == "deny" and MINE in why, (command, d, why)
    for role in (None, "conductor"):
        assert MINE not in hook(monkeypatch, capsys, root, _off(command), role)[1], role


def test_the_guard_pass_1_a_too(tmp_path, monkeypatch, capsys):
    """The guard (pass 1)."""
    root = _pass_1_a(tmp_path)
    git(root, "config", "remote.origin.tagOpt", "--tags")
    for command in ("git fetch origin && git push --recurse-submodules=on-demand origin feature", "git fetch --all && git push --recurse-submodules=on-demand origin other"):
        for role in (None, "conductor"):
            assert hook(monkeypatch, capsys, root, command, role) == ("allow", ""), (command, role)


def _pass_2_a(tmp_path):
    """The guard (pass 2)."""
    root = _clone(tmp_path)
    up = tmp_path / "up.git"
    git(tmp_path, "init", "-q", "--bare", str(up))
    git(up, "symbolic-ref", "HEAD", "refs/heads/feature")
    git(root, "remote", "add", "up", str(up))
    git(root, "push", "-q", "up", "origin/main:refs/heads/feature")
    git(root, "fetch", "-q", "up")
    git(root, "branch", "-q", "other", "origin/main")
    nested = root / "nested"
    git(tmp_path, "clone", "-q", str(_bare(tmp_path)), str(nested))
    git(nested, "config", "user.email", "t@example.com")
    git(nested, "config", "user.name", "t")
    _commit(nested, CODE)
    git(nested, "branch", "-q", "up/feature", "HEAD")
    git(nested, "branch", "-q", "other", "HEAD")
    git(root, "checkout", "-q", "-b", "tmp", "origin/main")
    git(root, "add", "nested")
    git(root, "commit", "-qm", "gitlink")
    git(root, "push", "-q", "--no-recurse-submodules", "up", "HEAD:refs/heads/feature")
    git(root, "checkout", "-q", "feature")
    git(root, "branch", "-q", "-D", "tmp")
    git(root, "update-ref", "refs/remotes/up/feature", "origin/main")
    return root, up


@pytest.mark.parametrize(
    "command",
    [
        "git fetch up && git push --recurse-submodules=on-demand origin up/feature:refs/heads/x",
        "git fetch up && git push --recurse-submodules=on-demand origin FETCH_HEAD:refs/heads/x",
        "git fetch {up} && git push --recurse-submodules=on-demand origin FETCH_HEAD:refs/heads/x",
        "git -c remote.up.fetch=+refs/heads/feature:refs/heads/other fetch up && git push --recurse-submodules=on-demand origin other:refs/heads/x",
    ],
)
def test_the_guard_pass_2_a(tmp_path, monkeypatch, capsys, command):
    """The guard (pass 2)."""
    root, up = _pass_2_a(tmp_path)
    command = command.format(up=up)
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, root, command, "conductor")
    assert d == "deny" and MINE in why, (command, d, why)
    for role in (None, "conductor"):
        assert MINE not in hook(monkeypatch, capsys, root, _off(command), role)[1], role


def test_the_guard_pass_2_a_too(tmp_path, monkeypatch, capsys):
    """The guard (pass 2)."""
    root, _ = _pass_2_a(tmp_path)
    for command in ("git fetch up && git push --recurse-submodules=on-demand origin other:refs/heads/x", "git fetch up && git push --recurse-submodules=on-demand origin feature"):
        for role in (None, "conductor"):
            assert hook(monkeypatch, capsys, root, command, role) == ("allow", ""), (command, role)


REC = "printf '[submodule]\\n\\trecurse = true\\n' >> "


@pytest.mark.parametrize(
    "before",
    [
        REC + "hl; ",
        "cp -l gd/config hl2 && " + REC + "hl2 && ",
        "cp -s gd/config hl2 && " + REC + "hl2 && ",
        "cp -fl gd/config hl2 && " + REC + "hl2 && ",
        "cp --link gd/config hl2 && " + REC + "hl2 && ",
    ],
)
def test_the_guard_pass_1_b(subs, monkeypatch, capsys, before):
    """The guard (pass 1)."""
    os.link(subs / ".git" / "config", subs / "hl")
    (subs / "gd").symlink_to(".git")
    command = before + "git push origin feature"
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, subs, command, "conductor")
    assert d == "deny" and MINE in why, (command, d, why)
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, subs, _off(command), role) == ("allow", ""), role


@pytest.mark.parametrize(
    "before",
    [
        "ln hl hl3 && " + REC + "hl3 && ",
        "cp -l hl hl3 && " + REC + "hl3 && ",
        "mv hl hl3 && " + REC + "hl3 && ",
        "cp -r payload/. d/ && ",
    ],
)
def test_the_guard_pass_2_b(subs, monkeypatch, capsys, before):
    """The guard (pass 2)."""
    os.link(subs / ".git" / "config", subs / "hl")
    (subs / "d").mkdir()
    os.link(subs / ".git" / "config", subs / "d" / "hl")
    (subs / "payload").mkdir()
    (subs / "payload" / "hl").write_text((subs / ".git" / "config").read_text() + "[submodule]\n\trecurse = true\n")
    command = before + "git push origin feature"
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, subs, command, "conductor")
    assert d == "deny" and MINE in why, (command, d, why)
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, subs, _off(command), role) == ("allow", ""), role


@pytest.mark.parametrize("before", ["ln docs/guide.md docs/linked.md && ", "mv docs/guide.md docs/moved.md && ", "cp -r docs/. d/ && "])
def test_the_guard_pass_2_b_too(subs, monkeypatch, capsys, before):
    """The guard (pass 2)."""
    (subs / "d").mkdir()
    (subs / "d" / "notes.md").write_text("notes\n")
    _fails_closed(monkeypatch, capsys, subs, before + "git push origin feature")


def test_the_guard_pass_2_b_also(subs, monkeypatch, capsys):
    """The guard (pass 2)."""
    (subs / "d").mkdir()
    os.link(subs / ".git" / "config", subs / "d" / "hl")
    for command in ("rm -r d && git push origin feature", "chmod -R a+r d && git push origin feature", "cp -r docs/. d/ && git push origin feature"):
        _fails_closed(monkeypatch, capsys, subs, command)


def _linked_out(root, tmp_path, sub, name):
    """`.git/<sub>` moved to `<tmp>/<name>` and linked back."""
    inside = root / ".git" / sub
    out = tmp_path / name
    if inside.exists():
        inside.rename(out)
    else:
        out.mkdir()
    inside.symlink_to(out)
    return out


@pytest.mark.parametrize("way", ["remotes", "replace", "info"])
def test_the_guard_pass_2_c(tmp_path, monkeypatch, capsys, way):
    """The guard (pass 2)."""
    on = "git push --recurse-submodules=on-demand origin feature"
    if way == "remotes":
        root = _round_2_b(tmp_path)
        out = _linked_out(root, tmp_path, "refs/remotes/origin", "ro")
        before = f"rm {out}/old && "
    elif way == "replace":
        root, plain, other = _round_1_a(tmp_path, replace=False)
        out = _linked_out(root, tmp_path, "refs/replace", "rr")
        (root / "val").write_text(other + "\n")
        before = f"cp val {out}/{plain} && "
    else:
        root, g = _round_2_a(tmp_path)
        out = _linked_out(root, tmp_path, "info", "inf")
        before = f"cp {g} {out}/grafts && "
    command = before + on
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, root, command, "conductor")
    assert d == "deny" and MINE in why, (command, d, why)
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, _off(command), role) == ("allow", ""), role
    _fails_closed(monkeypatch, capsys, root, f"touch {tmp_path}/notes.md && {on}")


def test_the_guard_pass_2_c_too(subs, monkeypatch, capsys):
    """The guard (pass 2)."""
    command = "git push origin feature 2>push.log"
    assert hook(monkeypatch, capsys, subs, command) == ("allow", "")
    monkeypatch.setattr(guard_mod, "_GIT_DIR_WALK", 1)
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, why
    assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny"


@pytest.mark.parametrize("after", [" 2>rr/old", " >rr/old", " 2>>rr/old"])
def test_the_guard_pass_2_d(tmp_path, monkeypatch, capsys, after):
    """The guard (pass 2)."""
    root = _round_2_b(tmp_path)
    (root / "rr").symlink_to(".git/refs/remotes/origin")
    command = "git push --recurse-submodules=on-demand origin feature" + after
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, root, command, "conductor")
    assert d == "deny" and MINE in why, (command, d, why)
    for c in (_off(command), "git push --recurse-submodules=on-demand origin feature 2>push.log", "git push --recurse-submodules=on-demand origin feature 2>&1 | tail -n 3"):
        for role in (None, "conductor"):
            assert hook(monkeypatch, capsys, root, c, role) == ("allow", ""), (c, role)


@pytest.mark.parametrize("before", [REC + "docs/guide.md; ", "cp -l docs/guide.md docs/linked.md && ", "cp -s guide.md docs/sym.md && "])
def test_the_guard_pass_1_b_too(subs, monkeypatch, capsys, before):
    """The guard (pass 1)."""
    _fails_closed(monkeypatch, capsys, subs, before + "git push origin feature")


@pytest.mark.parametrize(
    "before",
    [
        """python3 -c "open('rec.cfg','w').write('[submodule]\\n\\trecurse = true\\n')"; """,
        """python3 -c "open('rec.cfg', 'a').write('[submodule]\\n\\trecurse = true\\n')" && """,
        """node -e "require('fs').writeFileSync('rec.cfg', '[submodule]\\n\\trecurse = true\\n')" && """,
        """python3 -c "open('notes.txt','w').write('[submodule]\\n\\trecurse = true\\n')"; """,
        """python3 -c "print(open('rec.cfg').read())"; """,
    ],
)
def test_the_guard_pass_1_c(subs, monkeypatch, capsys, before):
    """The guard (pass 1)."""
    git(subs, "config", "include.path", "../rec.cfg")
    _fails_closed(monkeypatch, capsys, subs, before + "git push origin feature")


@pytest.mark.parametrize(
    "before",
    [
        "link gd/config hl && " + REC + "hl && ",
        'link "$(git rev-parse --git-path config)" hl && ' + REC + "hl && ",
        """python3 -c "import os; os.link('gd/config','hl')" && """ + REC + "hl && ",
        """perl -e 'link "gd/config", "hl"' && """ + REC + "hl && ",
        "rsync -a --link-dest={gd} payload/ d/ && " + REC + "d/config && ",
    ],
)
def test_the_guard_pass_3_a(subs, monkeypatch, capsys, before):
    """The guard (pass 3)."""
    (subs / "gd").symlink_to(".git")
    (subs / "payload").mkdir()
    shutil.copy2(subs / ".git" / "config", subs / "payload" / "config")
    command = before.format(gd=subs / "gd") + "git push origin feature"
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, subs, command, "conductor")
    assert d == "deny", (command, d, why)


def test_the_guard_pass_3_b(subs, monkeypatch, capsys):
    """The guard (pass 3)."""
    (subs / "d").mkdir()
    (subs / "d" / "config").symlink_to("../.git/config")
    (subs / "payload").mkdir()
    (subs / "payload" / "config").write_text((subs / ".git" / "config").read_text() + "[submodule]\n\trecurse = true\n")
    command = "cp -r payload/. d/ && git push origin feature"
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, (command, d, why)
    d, why = hook(monkeypatch, capsys, subs, command, "conductor")
    assert d == "deny" and MINE in why, (command, d, why)
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, subs, _off(command), role) == ("allow", ""), role


def test_a_variable_that_changes_what_git_reads_is_asked_with_both_ways_out(tmp_path, monkeypatch, capsys):
    """`HOME` set for the push, in a repository with no submodules, is asked
    (the fallback's cost): its reason says why and both ways out, and the push
    with `--no-recurse-submodules`, or without it, decides as today. A removal
    stays asked too."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    home = tmp_path / "home"
    home.mkdir()
    url = _bare(tmp_path)
    command = f"HOME={home} git push {url} feature"
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why and "the command sets `HOME`, which may change what git reads" in why, why
    assert "push with `--no-recurse-submodules`, or without setting `HOME`" in why, why
    assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny"
    for c in (f"HOME={home} git push --no-recurse-submodules {url} feature", f"git push {url} feature"):
        for role in (None, "conductor"):
            assert hook(monkeypatch, capsys, root, c, role) == ("allow", ""), (c, role)
    os.link(root / ".git" / "config", root / "hl")
    command = "rm hl && git push origin feature"
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, why
    assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny"
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, _off(command), role) == ("allow", ""), role


def test_many_pushes_in_one_command_read_each_part_once(tmp_path, monkeypatch, capsys):
    """300 pushes in one command (`test_many_pushes_in_one_command_stay_within_time`):
    each part is read once for the command, not once for each push, so the
    rule's cost grows with the parts, not with their square."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    calls = {"_write_targets": 0, "_part_git": 0, "_reads_only": 0}
    for name in calls:
        real = getattr(guard_mod, name)

        def counted(*a, _real=real, _name=name, **k):
            calls[_name] += 1
            return _real(*a, **k)

        monkeypatch.setattr(guard_mod, name, counted)
    assert hook(monkeypatch, capsys, root, " && ".join(["git push origin feature"] * 300)) == ("allow", "")
    assert all(n <= 4 * 300 for n in calls.values()), calls


def test_an_extensions_setting_beside_the_push_counts(subs, monkeypatch, capsys):
    """`extensions.*` changes which config files git reads
    (`extensions.worktreeConfig`), recursion on or off."""
    command = "git config extensions.worktreeConfig true && git push origin feature"
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, why
    assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny"


@pytest.mark.parametrize("before", ["git fetch --multiple origin up && ", "git remote set-head origin -a && "])
def test_a_tracking_ref_move_beside_a_push_of_tags_counts(tmp_path, monkeypatch, capsys, before):
    """A fetch of several remotes, or `git remote set-head`, moves only
    remote-tracking refs: beside a push of tags, which may be on them, it
    counts; beside a push of a branch, it doesn't."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    command = before + "git push --tags --recurse-submodules=on-demand origin feature"
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny"
    plain = command.replace("--tags ", "")
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, plain, role) == ("allow", ""), (plain, role)


def test_a_write_to_the_system_config_counts(subs, tmp_path, monkeypatch, capsys):
    """The file `GIT_CONFIG_SYSTEM` names is one git reads."""
    system = tmp_path / "system.cfg"
    system.write_text("")
    command = f"git push origin feature 2>>{system}"
    monkeypatch.delenv("GIT_CONFIG_NOSYSTEM", raising=False)
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, subs, command, role) == ("allow", ""), role
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(system))
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and MINE in why, why
    assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny"


def test_a_push_to_another_repository_decides_as_today(subs, tmp_path, monkeypatch, capsys):
    git(subs, "remote", "add", "other", str(_other_remote(tmp_path)))
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, subs, "git push --recurse-submodules=on-demand other feature", role) == ("allow", "")


# ---------- a ticket session, "any" and unanswered ----------


def test_a_ticket_session_pushes_as_today(subs, monkeypatch, capsys):
    _on(subs, "claude/build-1")
    command = "git push --recurse-submodules=on-demand origin claude/build-1"
    assert hook(monkeypatch, capsys, subs, command, "ticket") == ("allow", "")


@pytest.mark.parametrize("code_writers", ["any", None])
def test_any_and_unanswered_decide_as_today(tmp_path, monkeypatch, capsys, code_writers):
    root = _with_submodule(tmp_path, code_writers)
    git(root, "config", "submodule.recurse", "true")
    calls = []
    real = guard_mod._push_code
    monkeypatch.setattr(guard_mod, "_push_code", lambda *a, **k: calls.append(a) or real(*a, **k))
    for command, _ in ON:
        for role in (None, "conductor"):
            d, why = hook(monkeypatch, capsys, root, command, role)
            assert MINE not in why and "code path" not in why, (command, role, why)
    assert calls == []  # never judged: every decision is the rest of the guard's, as today


# ---------- docs ----------


def _submodules_line() -> str:
    """`docs/enforcement.md`'s Submodules (#420) line under "Who writes code"
    (shared by #1098's test)."""
    doc = _read("docs/enforcement.md")
    rest = doc[doc.index("**Who writes code**") :]
    return rest[rest.index("**Submodules** (#420)") :].partition("\n")[0]


def test_enforcement_doc_says_it():
    line = _submodules_line()
    for phrase in ("`--recurse-submodules`", "`push.recurseSubmodules`", "`submodule.recurse`", "`--no-recurse-submodules`", "conductor"):
        assert phrase in line, phrase


def test_the_architecture_line_says_what_a_push_reads():
    """The `_submodules` line names its caller and says what a push reads
    before it knows whether recursion is on (`_reads_changed`, `_git_files`);
    the helpers' lines name their callers as the code has them."""
    page = (KIT / "docs/architecture/scripts--workflow.md").read_text()
    line = next(x for x in page.splitlines() if x.startswith("- `_submodules`:"))
    assert "The push rule (`_judge_pushes`) reads it only for a push that `_may_recurse` finds recursion on for" in line, line
    assert "whose own `--recurse-submodules` turns recursion off reads nothing more" in line, line
    assert "`_reads_changed`" in line and "once for the command" in line and "`_git_files`" in line, line
    assert "when the push's own redirect writes a file" in line, line
    place = next(x for x in page.splitlines() if x.startswith("- `_place_hit`:"))
    assert "`_writes_git_file`" in place and "`_reads_changed`" not in place, place
    one = next(x for x in page.splitlines() if x.startswith("- `_one_liner_paths`:"))
    assert "`_reads_changed`" not in one, one


def test_changelog_note():
    notes = since_0110()
    line = _sentence(notes, "(#420)")
    assert "submodule" in line, line
    assert "tests/test_guard_code_submodules.py" in notes
