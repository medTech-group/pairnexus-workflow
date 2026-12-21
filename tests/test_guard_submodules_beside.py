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
from test_guard_code_submodules import MINE, PUSH, _bare, _fails_closed, _off, _submodules_line, _with_submodule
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
    "a git command that moves no ref and writes no push setting (`git add`)": "git add docs && {push}",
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
    ("a second remote without `--multiple`", "git fetch origin upstream && {push}"),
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

# Its words for the parts an earlier push rule decides, whatever the push's option: (the words, the command, the
# decision outside the conductor, that rule's reason). A push setting is any part that rule's own list names (its
# "When it can't tell" line), so the cases are examples of it, not the line's list.
SETTING = "writes a push setting, one that may change where the push goes or what it sends"
WHERE, WHAT = "which can change where it goes", "which can change where it goes or what it sends"
EARLIER = [
    ("makes or finishes commits (`git commit`)", "git commit -m x && {push}", "deny", "run the push in a command of its own"),
    ("only moves a ref (`git checkout -b`", "git checkout -b x && {push}", "ask", "runs `git checkout -b`, which can change what it sends"),
    ("a fetch naming a destination", "git fetch origin main:refs/heads/y && {push}", "ask", "runs `git fetch origin`, which can change what it sends"),
    (SETTING, "git config remote.origin.pushurl ../elsewhere.git && {push}", "ask", f"runs `git config remote.origin.pushurl`, {WHERE}"),
    (SETTING, "git config url.../elsewhere.git.pushInsteadOf ../ && {push}", "ask", f"runs `git config url.../elsewhere.git.pushInsteadOf`, {WHERE}"),
    ("`git config include.path`", "git config include.path x.cfg && {push}", "ask", f"runs `git config include.path`, {WHERE}"),
    (SETTING, "git config push.default current && {push}", "ask", f"runs `git config push.default`, {WHAT}"),
    (SETTING, "git config branch.feature.remote origin && {push}", "ask", f"runs `git config branch.feature.remote`, {WHAT}"),
    ("a branch's `pushRemote`", "git config branch.feature.pushRemote origin && {push}", "ask", f"runs `git config branch.feature.pushRemote`, {WHAT}"),
    (SETTING, "git remote add other ../elsewhere.git && {push}", "ask", f"runs `git remote add`, {WHAT}"),
    ("`git remote remove`", "git remote remove upstream && {push}", "ask", f"runs `git remote remove`, {WHAT}"),
    (SETTING, "git remote set-url origin ../elsewhere.git && {push}", "ask", f"runs `git remote set-url`, {WHAT}"),
    ("a `git config` it can't read", "git config --bogus x y && {push}", "ask", f"runs `git config --bogus`, {WHERE}"),
]

# Its words for a push setting written that the push-setting rule passes over for a push given `project.repo`'s URL
# and what it sends, with a command for each: (the words, the command).
PASSED_OVER = [
    ("`git config push.default`", "git config push.default current && {push}"),
    ("a branch's `remote` or `pushRemote`", "git config branch.feature.remote origin && {push}"),
    ("a branch's `remote` or `pushRemote`", "git config branch.feature.pushRemote origin && {push}"),
    ("`git remote add`", "git remote add other ../elsewhere.git && {push}"),
    ("`remove`", "git remote remove upstream && {push}"),
    ("`set-url`", "git remote set-url origin ../elsewhere.git && {push}"),
]
# And those that may send a push given a URL elsewhere, which stay that rule's for such a push too: (the words, the
# command).
NOT_PASSED_OVER = [
    ("`remote.*`", "git config remote.origin.pushurl ../elsewhere.git && {push}"),
    ("`url.*`", "git config url.../elsewhere.git.pushInsteadOf ../ && {push}"),
    ("include key", "git config include.path x.cfg && {push}"),
    ("or one it can't read", "git config --bogus x y && {push}"),
]
# The line's two lists, each right after the words it gives examples of: the settings passed over, then those that
# stay that rule's.
PASSED = "each one (`git config push.default`, a branch's `remote` or `pushRemote`, `git remote add`, `remove`, `set-url` and the rest)"
KEPT = "but those that may send a push given a URL elsewhere (a `git config` of a `remote.*`, `url.*` or include key, or one it can't read)"

# Its words for a push that, beside a part that moves only remote-tracking refs, is asked with recursion on and no
# submodules: one that may send tags, or a source but a local branch, a tag or `HEAD`.
SENDS = {
    "`--tags`": "git push --recurse-submodules=on-demand --tags origin",
    "`--mirror`": "git push --recurse-submodules=on-demand --mirror origin",
    "`:`": "git push --recurse-submodules=on-demand origin :",
    "a `refs/…*` pattern": "git push --recurse-submodules=on-demand origin 'refs/heads/*:refs/heads/*'",
    "a source but a local branch, a tag or `HEAD`": "git push --recurse-submodules=on-demand origin origin/main:refs/heads/x",
}
# And the sources that one doesn't move, beside which the guard looks for submodules: none here.
FIXED = {
    "a local branch": ON,
    "a tag": "git push --recurse-submodules=on-demand origin v1",
    "`HEAD`": "git push --recurse-submodules=on-demand origin HEAD",
}

# Its words for the push's own options that turn recursion off, each a way out.
WAYS_OUT = ["--no-recurse-submodules", "--recurse-submodules=no", "--recurse-submodules=check"]

# Its words for the parts that count as nothing, recursion off, submodules or none.
NOTHING = {
    "A read (as the revert rule counts them": "git status; echo done && {push}",
    "a `git config` of a setting no push rule reads (`user.name`)": "git config user.name t && {push}",
    "with recursion off, a fetch or another push": "git fetch --depth=1 origin && {push} && git push origin feature:refs/heads/other",
}


def test_the_line_names_each_kind_of_part_and_both_ways_out():
    beside = _beside()
    for phrase in [*UNSURE, *(p for p, *_ in EARLIER), *(p for p, _ in PASSED_OVER), *(p for p, _ in NOT_PASSED_OVER), *(p for p, _ in MOVES), *REPOS, *TRACKING, *SENDS, *FIXED, *NOTHING]:
        assert phrase in beside, phrase
    for phrase in (
        "refused in the conductor",
        "(`--no-recurse-submodules`, `--recurse-submodules=no` or `check`)",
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
@pytest.mark.usefixtures("below_the_gate")
def test_a_part_the_guard_cant_be_sure_of_makes_it_asked(tmp_path, monkeypatch, capsys, phrase, submodules):
    """Recursion off, submodules or none: asked, refused in the conductor;
    with `--no-recurse-submodules`, as any other push."""
    root = _with_submodule(tmp_path) if submodules else _clone(tmp_path)
    if not submodules:
        _commit(root, "docs/guide.md")
    _fails_closed(monkeypatch, capsys, root, UNSURE[phrase].format(push=PUSH))


def test_the_line_leaves_to_the_earlier_push_rules_the_parts_they_decide():
    """A part that makes commits, moves a ref or writes a push setting is
    decided by its own push rule first, whatever the push's option: the
    line says so, points at that rule's own list rather than keeping a copy
    of it, and no longer counts them among this rule's parts."""
    beside = _beside()
    for phrase in (
        "no earlier push rule decides, which decides first, whatever the push's option",
        "the push is refused (#394, below)",
        "it is asked as one the guard can't tell about, with that rule's reason",
        "Which parts those are, for each push, is that rule's own list (\"When it can't tell\" what a push sends, below), not this line's",
        "a push setting written that the push-setting rule passes over: for a push given `project.repo`'s URL and what it sends, which that rule judges whatever the remote and push settings say, each one (",
        f"{PASSED} {KEPT}.",
    ):
        assert phrase in beside, phrase
    passed, kept = beside[beside.index(PASSED) :][: len(PASSED)], beside[beside.index(KEPT) :][: len(KEPT)]
    for phrase, _ in PASSED_OVER:  # each example sits in its own list, never in the other
        assert phrase in passed and phrase not in kept, phrase
    for phrase, _ in NOT_PASSED_OVER:
        assert phrase in kept and phrase not in passed, phrase
    assert "another git command" not in beside and "a `git config` of a push setting (`remote.*`, `url.*`, `push.default`), of `core.*`" not in beside, beside
    assert "(a `git config` of `remote.*`, `url.*`, `push.default` or a branch's `remote`" not in beside, beside  # no copy of its keys
    # The list it points at names the settings and `git remote` writes the earlier rule reads.
    doc = kit_text._read("docs/enforcement.md")
    theirs = next(x for x in doc.splitlines() if x.startswith("- **When it can't tell** what a push to `project.repo` sends"))
    for phrase in ("include key", "a branch's `remote` or `pushRemote`", "`git remote add`, `set-url` and the rest", "Settings that may rewrite a URL make any push can't-tell"):
        assert phrase in theirs, phrase


@pytest.mark.parametrize("phrase, command, decision, reason", EARLIER)
def test_a_part_an_earlier_push_rule_decides(tmp_path, monkeypatch, capsys, phrase, command, decision, reason):
    """In a repository with submodules, recursion on, off or turned off by
    the push's own option: that rule's decision and reason, never this
    rule's; refused in the conductor."""
    root = _with_submodule(tmp_path)
    for push in (PUSH, ON, _off(PUSH)):
        full = command.format(push=push)
        d, why = hook(monkeypatch, capsys, root, full)
        assert d == decision and reason in why and MINE not in why, (full, d, why)
        assert hook(monkeypatch, capsys, root, full, "conductor")[0] == "deny", full


@pytest.mark.parametrize("phrase, command", PASSED_OVER)
def test_a_push_setting_the_push_setting_rule_passes_over(tmp_path, monkeypatch, capsys, phrase, command):
    """Beside a push given `project.repo`'s URL and what it sends, a push
    setting written that the push-setting rule passes over makes it asked
    by this rule, refused in the conductor; with `--no-recurse-submodules`,
    as any other push."""
    root = _with_submodule(tmp_path)
    command = command.format(push=f"git push {_bare(tmp_path)} feature")
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why, (command, d, why)
    assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny", command
    assert hook(monkeypatch, capsys, root, _off(command)) == ("allow", ""), _off(command)


@pytest.mark.parametrize("phrase, command", NOT_PASSED_OVER)
def test_a_setting_that_may_send_a_push_given_a_url_elsewhere_is_not_passed_over(tmp_path, monkeypatch, capsys, phrase, command):
    """Beside a push given `project.repo`'s URL and what it sends, a setting
    that may send it elsewhere stays the earlier rule's, whatever the
    push's option: asked with that rule's reason, refused in the conductor."""
    root = _with_submodule(tmp_path)
    for push in (f"git push {_bare(tmp_path)} feature", f"git push --no-recurse-submodules {_bare(tmp_path)} feature"):
        full = command.format(push=push)
        d, why = hook(monkeypatch, capsys, root, full)
        assert d == "ask" and "which can change where it goes" in why and MINE not in why, (full, d, why)
        assert hook(monkeypatch, capsys, root, full, "conductor")[0] == "deny", full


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


def test_a_config_of_push_recurse_submodules_turns_it_on(tmp_path, monkeypatch, capsys):
    """The same beside `git config push.recurseSubmodules on-demand`, the
    reason naming it (the conductor is refused that `git config` anyway)."""
    command = "git config push.recurseSubmodules on-demand && " + PUSH
    root = _with_submodule(tmp_path / "with")
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why and "`git config push.recurseSubmodules`, may turn submodule recursion on" in why, why
    assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny"
    assert hook(monkeypatch, capsys, root, _off(command)) == ("allow", "")
    root = _clone(tmp_path / "without")
    _commit(root, "docs/guide.md")
    assert hook(monkeypatch, capsys, root, command) == ("allow", "")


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


@pytest.mark.parametrize("push", list(SENDS.values()), ids=list(SENDS))
@pytest.mark.parametrize("phrase", list(TRACKING))
def test_beside_one_a_push_of_tags_or_another_source_is_asked(tmp_path, monkeypatch, capsys, phrase, push):
    """With recursion on and no submodules, beside a part that moves only
    remote-tracking refs: a push that may send tags, or of a source but a
    local branch, a tag or `HEAD`, is asked, refused in the conductor."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    command = TRACKING[phrase].format(push=push)
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and MINE in why and "may move the refs git reads to find them" in why, (command, d, why)
    assert hook(monkeypatch, capsys, root, command, "conductor")[0] == "deny", command


@pytest.mark.parametrize("push", list(FIXED.values()), ids=list(FIXED))
@pytest.mark.parametrize("phrase", list(TRACKING))
def test_beside_one_a_push_of_a_branch_a_tag_or_head_looks_for_submodules(tmp_path, monkeypatch, capsys, phrase, push):
    """With recursion on and no submodules, beside a part that moves only
    remote-tracking refs, a push of a local branch, a tag or `HEAD` goes
    through: the guard finds no submodule in what its refs reach."""
    root = _clone(tmp_path)
    _commit(root, "docs/guide.md")
    git(root, "tag", "v1")
    command = TRACKING[phrase].format(push=push)
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, command, role) == ("allow", ""), (command, role)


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
    for option in WAYS_OUT:  # each of the push's own options that turns recursion off
        off = command.replace("git push ", f"git push {option} ")
        for role in (None, "conductor"):
            assert hook(monkeypatch, capsys, root, off, role) == ("allow", ""), (off, role)
    for role in (None, "conductor"):
        assert hook(monkeypatch, capsys, root, _off(command), role) == ("allow", ""), role
        assert hook(monkeypatch, capsys, root, PUSH, role) == ("allow", ""), role


def test_changelog_note():
    note = entry("#1098", since_0110(kit_text._read("CHANGELOG.md")))
    for phrase in ("`npm test`", "`--no-recurse-submodules`", "a command of its own", "remote-tracking", "`--depth`", "conductor"):
        assert phrase in note, phrase
    assert "`VERSION` is unchanged" in note and "tests/test_guard_submodules_beside.py" in note, note
    # As the line has them: a git command that moves no ref, and the earlier push rules deciding first.
    assert "a git command that moves no ref and writes no push setting, such as `git add`" in note and "another git command" not in note, note
    assert "decided first by the push rules that already read it, `--no-recurse-submodules` or not" in note, note
    # Not for a push given `project.repo`'s URL and what it sends: there a push setting those rules pass over is this
    # rule's, asked for its own reason unless the push turns recursion off; one that may send it elsewhere is theirs.
    assert "Which parts those are is those rules' own list" in note, note
    assert "A push given `project.repo`'s URL and what it sends is the exception" in note, note
    assert "so a part that writes one, such as `git config push.default` or `git remote add`, is this rule's" in note, note
    assert "makes it asked unless it has `--no-recurse-submodules`" in note and "a `url.*` setting, is still theirs" in note, note
    # The same name as the line's: a redirect to `/dev/null` counts as nothing.
    assert "a redirect but to `/dev/null`" in note and "a wrapper or a redirect." not in note, note
    # As the line has them: a `git config` that counts, one that counts as nothing, and a recursion key set by another
    # part turning recursion on.
    assert "a `git config` of `core.*` or `extensions.*` or with `--file`" in note, note
    assert "a `git config` of a setting no push rule reads, such as `user.name`," in note and "of another setting" not in note, note
    assert "Another part's `git config` of `push.recurseSubmodules` or `submodule.recurse` turns recursion on." in note, note
