"""#1090: the push rule's submodule check (#420) reads a `-c` of
`push.recurseSubmodules` or `submodule.recurse`, and an empty value, as git
reads them. A `-c` of either key is read after the config files, in order,
the last of the two keys git meets winning, a `-c` key with no `=` true; an
empty value is off for both keys, and `submodule.recurse` with no value at
all is true. `--config-env`, a value the shell spells, a `-c` that brings in
other config (`include.path`) and the `GIT_CONFIG_*` variables still count as
recursion on, so the rule keeps failing closed. A push whose recursion is
off decides as on the base: as the same push in a repository with no
submodules, by what it sends.

Through `workflow hook guard`, run as Claude Code runs it, in temporary git
repositories cloned from a bare remote (`…/acme/demo.git`), the submodule a
clone of that same remote. The commands are data given to the hook; only
the set-up runs."""

import inspect

import pytest

from conftest import KIT, git
from test_guard_code_commits import CODE, _clone, hook
from test_guard_code_pushes import _commit
from test_guard_code_submodules import MINE, _bare, _set, _with_submodule
from workflow import guard as guard_mod
from workflow.profile import load

pytestmark = pytest.mark.usefixtures("_no_user_git_config")

# Recursion turned off by a `-c` or an empty value: (the command, the settings to set first).
OFF = [
    ("git -c submodule.recurse=false push origin feature", ()),
    ("git -c submodule.recurse=false push origin feature", ("submodule.recurse", "true")),
    ("git -c submodule.recurse=false push origin feature", ("push.recurseSubmodules", "on-demand")),
    ("git -c submodule.recurse= push origin feature", ("submodule.recurse", "true")),
    ("git -c submodule.recurse=true -c submodule.recurse=no push origin feature", ()),
    ("git -c SubModule.Recurse=0 push origin feature", ()),
    ("git -c submodule.recurse=Off push origin feature", ("submodule.recurse", "true")),
    ("git -c push.recurseSubmodules=on-demand -c submodule.recurse=false push origin feature", ()),
    ("git -c submodule.recurse=true -c push.recurseSubmodules=no push origin feature", ()),
    ("git -c user.name=t -c submodule.recurse=false push origin feature", ("submodule.recurse", "true")),
    ("git push origin feature", ("submodule.recurse", "")),
    ("git push origin feature", ("push.recurseSubmodules", "")),
    ("git push origin feature", ("push.recurseSubmodules", "", "submodule.recurse", "")),
    # Round 2: a `-c` value the shell can't split into more words, of a key but the two, sets nothing of recursion.
    ("git -c user.name='$X' push origin feature", ()),
    ("git -c 'user.name=$X' push origin feature", ()),
    ("git -c user.name='{a,b}' push origin feature", ()),
    ('git -c "user.name={a,b}" push origin feature', ()),
    ('git -c "user.name=$X" push origin feature', ()),
    ('git -c user.name="$(echo a b)" push origin feature', ()),
    ('git -c user.name="$(git branch --show-current)" push origin feature', ()),
    ("git --config-env='user.name=$X' push origin feature", ()),
    # Round 3: a tilde never makes more words.
    ("git -c http.sslCAInfo=~/ca.pem push origin feature", ()),
    ("git -c submodule.recurse=false push -o ci.skip=~x origin feature", ()),
    # Pass 1: an `env -S` word's quote or lone brace in a value of another key makes no more words.
    ("env -S 'git -c user.name=\"x\" push origin feature'", ()),
    ("env -S 'git -c user.name={x} push origin feature'", ()),
    # Pass 2: env never globs or brace-expands, so a glob character or a brace list in an `env -S` word makes no more words.
    ("env -S 'git -c user.name=github-actions[bot] push origin feature'", ()),
    ("env -S 'git -c user.name=a{b,c} push origin feature'", ()),
]


def _plain(tmp_path):
    """A clone with no submodules, holding a commit outside any code path, as `_with_submodule`'s does."""
    root = _clone(tmp_path, name="plain")
    _commit(root, "docs/guide.md")
    return root


@pytest.mark.parametrize("command, settings", OFF)
@pytest.mark.usefixtures("below_the_gate")
def test_recursion_turned_off_decides_as_on_the_base(tmp_path, monkeypatch, capsys, command, settings):
    """The same push with recursion off decides as today: as the same push
    in a repository with no submodules decides, by what it sends."""
    subs, plain = _with_submodule(tmp_path), _plain(tmp_path)
    for root in (subs, plain):
        _set(root, settings)
    for role in (None, "conductor"):
        want = hook(monkeypatch, capsys, plain, command, role)[0]
        d, why = hook(monkeypatch, capsys, subs, command, role)
        assert d == want and MINE not in why, (command, settings, role, want, d, why)
        if "-c push." not in command:  # else the guard's rule on `-c push.*` refuses it first, as today
            assert role == "conductor" or d == "allow", (command, settings, role, d, why)
    for root in (subs, plain):  # a code commit the outer push sends: refused for its code, as today
        _commit(root, CODE)
    for role in (None, "conductor"):
        want = hook(monkeypatch, capsys, plain, command, role)
        d, why = hook(monkeypatch, capsys, subs, command, role)
        assert d == want[0] == "deny" and MINE not in why, (command, role, want, d, why)
        if "-c push." not in command and role is None:
            assert "code path `src/app.py` (src/**)" in why, why


def test_the_acceptance_cases(tmp_path, monkeypatch, capsys):
    """The ticket's cases, word for word: three decide as on the base; a
    `-c` key with no value and the attached `--config-env` are asked,
    refused in the conductor."""
    subs, plain = _with_submodule(tmp_path), _plain(tmp_path)
    off = "git -c submodule.recurse=false push origin feature"
    assert hook(monkeypatch, capsys, subs, off) == hook(monkeypatch, capsys, plain, off) == ("allow", "")
    git(subs, "config", "submodule.recurse", "true")
    assert hook(monkeypatch, capsys, subs, off) == ("allow", "")
    git(subs, "config", "submodule.recurse", "")
    assert hook(monkeypatch, capsys, subs, "git push origin feature") == ("allow", "")
    for command in ("git -c submodule.recurse push origin feature", "git --config-env=submodule.recurse=R push origin feature"):
        d, why = hook(monkeypatch, capsys, subs, command)
        assert d == "ask" and MINE in why and "push with `--no-recurse-submodules`" in why, (command, d, why)
        assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny", command


def test_a_key_with_no_value_is_told_from_an_empty_one(subs_with_value, monkeypatch, capsys):
    """`git config -z` writes no newline after a key with no value: true for
    `submodule.recurse`, where an empty one is false."""
    root, line, want = subs_with_value
    with open(root / ".git" / "config", "a") as f:
        f.write(f"[submodule]\n\t{line}\n")
    d, why = hook(monkeypatch, capsys, root, "git push origin feature")
    assert d == want and (MINE in why) == (want == "ask"), (line, d, why)


@pytest.fixture(params=[("recurse", "ask"), ("recurse =", "allow"), ('recurse = ""', "allow"), ("recurse = true", "ask")])
def subs_with_value(request, tmp_path):
    return (_with_submodule(tmp_path), *request.param)


def test_a_config_that_follows_the_off_value_counts_as_on(tmp_path, monkeypatch, capsys):
    """A `-c include.path` may set recursion again after the `-c` that turns
    it off, from a file git reads in its place: on, as `_push_recurses`
    reads it, whichever rule asks first (the URL rule, through the hook)."""
    subs = _with_submodule(tmp_path)
    more = tmp_path / "more.gitconfig"
    more.write_text("[submodule]\n\trecurse = true\n")
    url = _bare(tmp_path)
    command = f"git -c submodule.recurse=false -c include.path={more} push {url} feature"
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and "can't tell" in why, (d, why)
    assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny"
    assert hook(monkeypatch, capsys, subs, f"git -c submodule.recurse=false push {url} feature") == ("allow", "")
    p = guard_mod._push_args(["push", "origin", "feature"])
    off = [("-c", "submodule.recurse=false")]
    assert not guard_mod._push_recurses(p, {"submodule.recurse": ["true"]}, off)
    for more in (("-c", f"include.path={more}"), ("-c", "includeIf.onbranch:feature.path=x"), ("-c", "$K=true")):
        assert guard_mod._push_recurses(p, {}, [*off, more]), more
        assert guard_mod._push_recurses(p, {}, [more, *off]), more
    assert not guard_mod._push_recurses(p, {}, [("-c", "include.path=x")])  # no recursion key given: the config decides


@pytest.mark.parametrize(
    "command",
    [
        "git -c submodule.recurse=$OFF push origin feature",
        "git -c submodule.recurse={false,true} push origin feature",
        "git -c submodule.recurse=false -c submodule.recurse=`echo false` push origin feature",
    ],
)
def test_a_value_the_shell_spells_counts_as_on(subs, monkeypatch, capsys, command):
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and "submodule" in why and "--no-recurse-submodules" in why, (command, d, why)
    assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny", command


@pytest.fixture
def subs(tmp_path):
    return _with_submodule(tmp_path)


def test_the_config_pairs_are_read_by_one_parse():
    """`_judge_pushes` and the submodule check read a push's `-c` and
    `--config-env` pairs through `_config_pairs`, in the order git reads
    them, the attached `--config-env=<key>=<var>` among them."""
    glob = ["-C", "x", "-c", "a.b=1", "--config-env=submodule.recurse=R", "--config-env", "c.d=V", "-c", "submodule.recurse"]
    assert guard_mod._config_pairs(glob) == [
        ("-c", "a.b=1"),
        ("--config-env", "submodule.recurse=R"),
        ("--config-env", "c.d=V"),
        ("-c", "submodule.recurse"),
    ]
    assert "_config_pairs(glob)" in inspect.getsource(guard_mod._judge_pushes)
    for f in (guard_mod._judge_pushes, guard_mod._may_recurse, guard_mod._push_recurses):
        src = inspect.getsource(f)
        assert 'startswith("--config-env=")' not in src and 'in ("-c", "--config-env")' not in src, f.__name__


def test_the_include_keys_pattern_is_shared():
    """A `-c` that brings in other config is read through one pattern,
    `_INCLUDE_KEYS`, by `_git_config_problem`, solo mode's push rule and
    `_push_recurses`, rather than each keeping its own copy."""
    assert inspect.getsource(guard_mod).count("include(if)?") == 1
    for f in (guard_mod._git_config_problem, guard_mod._solo_scan, guard_mod._push_recurses):
        assert "_INCLUDE_KEYS.match(" in inspect.getsource(f), f.__name__
    assert guard_mod._INCLUDE_KEYS.match("includeIf.onbranch:x.path=y") and guard_mod._INCLUDE_KEYS.match("Include.path=y")
    assert not guard_mod._INCLUDE_KEYS.match(" include.path=y") and not guard_mod._INCLUDE_KEYS.match("user.include.x=y")
    p = guard_mod._push_args(["push", "origin", "feature"])  # `_push_recurses` reads it after leading whitespace, as before
    assert guard_mod._push_recurses(p, {}, [("-c", "submodule.recurse=false"), ("-c", " include.path=y")])


def test_the_two_include_patterns_say_why_they_differ():
    """`_INCLUDE_PATH` names exactly the keys whose value git reads as a file
    to include; `_INCLUDE_KEYS` is the wider screen for a `-c` key. The page
    and the code say so, so neither reads as a copy of the other."""
    page = (KIT / "docs/architecture/scripts--workflow.md").read_text()
    line = next(x for x in page.splitlines() if x.startswith("- `_INCLUDE_KEYS`:"))
    assert "`_INCLUDE_PATH`" in line and "`_git_files`" in line and "any key of the `include` or `includeIf` sections" in line, line
    src = inspect.getsource(guard_mod)
    for name in ("_INCLUDE_KEYS", "_INCLUDE_PATH"):
        comment = next(x for x in src.splitlines() if x.startswith(f"{name} = re.compile("))
        other = "_INCLUDE_PATH" if name == "_INCLUDE_KEYS" else "_INCLUDE_KEYS"
        assert f"`{other}`" in comment, comment
    assert guard_mod._INCLUDE_KEYS.match("include.x=y") and not guard_mod._INCLUDE_PATH.fullmatch("include.x")
    assert guard_mod._INCLUDE_PATH.fullmatch("includeif.onbranch:x.path") and guard_mod._INCLUDE_PATH.fullmatch("include.path")


def test_the_texts_say_what_counts_as_on():
    """The `_push_recurses` docstring, its page line, `docs/enforcement.md`'s
    Submodules line and the changelog note say what the code counts as on:
    a `-c` or `--config-env` word of any key the shell may split, and, where
    a `-c` or an empty value turns recursion off, any word of the push the
    shell may split; the line names a `-c` key with no `=` too."""
    from changelog_notes import since_0110
    from test_guard_code_submodules import _submodules_line

    split = "any `-c` or `--config-env` word the shell may split into more words"
    off = "where a `-c` or an empty value turns recursion off, any word of the push that isn't plain text"
    line = _submodules_line()
    assert split in line and off in line and "a `-c` key with no `=`" in line, line
    page = (KIT / "docs/architecture/scripts--workflow.md").read_text()
    mine = next(x for x in page.splitlines() if x.startswith("- `_push_recurses`:"))
    assert split in mine and "where a `-c` of either key or an empty value turns recursion off" in mine and "`_may_split`" in mine, mine
    assert "the push's own that isn't plain text (`_plain`" in mine and "a `--config-env` of either key" in mine, mine
    assert "a `--config-env` or a value the shell spells of either key counts as on" not in mine, mine
    assert any(x.startswith("- `_may_split`:") for x in page.splitlines()) and any(x.startswith("- `_plain`:") for x in page.splitlines())
    assert "a `--config-env` of either key" in line and "not a tilde" in line, line
    doc = " ".join(guard_mod._push_recurses.__doc__.split())
    assert "any `-c` or `--config-env` word the shell may split into more words" in doc and "turns it off, any word of git's options or the push's own that isn't plain text" in doc, doc
    notes = since_0110()
    note = notes[notes.index("(#1090)") :].partition("\n\n")[0]
    assert split in note and off in note.replace(", does any word", ", any word") and "is newly asked" in note, note
    assert "Now any `-c`" in note and "A `--config-env` of either key" in note and " still count as recursion on, and so" not in note, note
    assert "`--config-env`, a `-c` value the shell spells, a `-c`" not in note, note


# Round 3: the push rule. (the command, the settings to set first)
PUSH_RULE_3 = [
    ('X=recurse-submodules=on-demand; git -c submodule.recurse=false push "--$X" origin feature', ()),
    ('X=recurse-submodules=on-demand; git push "--$X" origin feature', ("submodule.recurse", "")),
    ('X=recurse-submodules=on-demand; git -c submodule.recurse=false push "--$X" origin feature', ("submodule.recurse", "true")),
    ('X=-recurse-submodules=on-demand; git -c submodule.recurse=false push "-$X" origin feature', ()),
    ('git -c submodule.recurse=false push "--$(echo recurse-submodules=on-demand)" origin feature', ()),
    ('git -c submodule.recurse=false push "--${U:-recurse-submodules=on-demand}" origin feature', ()),
    ('X=recurse-submodules=on-demand; env git -c submodule.recurse=false push "--$X" origin feature', ()),
    ('Y=config-env=submodule.recurse=SHLVL; git -c submodule.recurse=false "--$Y" push origin feature', ()),
    ('Y=config-env=submodule.recurse=SHLVL; git "--$Y" push origin feature', ("submodule.recurse", "")),
    ("X='$(git config submodule.recurse true)'; git -c user.name=\"t${X@P}\" push origin feature", ("submodule.recurse", "")),
    ("git -c $'submodule.recurse=\\u74\\u72\\u75\\u65' push origin feature", ()),
    ("git -c submodule.recurse=false -c $'\\u73ubmodule.recurse=true' push origin feature", ()),
    ("git -c submodule.recurse=false -c $'\\U73ubmodule.recurse=true' push origin feature", ("submodule.recurse", "true")),
    ("git -c $'\\u73ubmodule.recurse=true' push origin feature", ("submodule.recurse", "")),
    ("git push $'--recurse-submodules\\u3don-demand' origin feature", ("submodule.recurse", "")),
    ("git push $'--recurse-submodules\\u3don-demand' origin feature", ("push.recurseSubmodules", "")),
    ("git -c submodule.recurse=false push $'--recurse-submodules\\u3don-demand' origin feature", ()),
    ("env -S 'git -c submodule.recurse=false -c user.name=x\\_-c\\_submodule.recurse=true push origin feature'", ()),
    ("env -S 'git push origin feature --quiet\\_--recurse-submodules=on-demand'", ("submodule.recurse", "")),
    # Pass 1: with no `-c` turning recursion off, an `env -S` word's backslash, or a quote in its key.
    ("env -S 'git -c user.name=x\\_-c\\_submodule.recurse=true push origin feature'", ()),
    ("env -S \"git -c 'submodule.recurse=true' push origin feature\"", ()),
    # Pass 2: an `env -S` word's `$`, which env expands, and a spelled value of either key still count as on.
    ("env -S 'git -c user.name=${X} push origin feature'", ()),
    ("env -S 'git -c submodule.recurse={false,true} push origin feature'", ()),
    # Pass 3: push rule.
    ('env -S "git -c user.name=`cat<f` push origin feature"', ()),
    ("env -S 'git -c user.name='* push origin feature", ()),
]


@pytest.mark.parametrize("command, settings", PUSH_RULE_3)
def test_push_rule_3(subs, monkeypatch, capsys, command, settings):
    """Push rule."""
    _set(subs, settings)
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and "submodule" in why, (command, settings, d, why)
    assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny", (command, settings)


def test_push_rule_3_plain():
    """Push rule."""
    p = guard_mod._push_args(["push", "origin", "feature"])
    off = [("-c", "submodule.recurse=false")]
    assert not guard_mod._push_recurses(p, {}, off)
    for w in ("x\\_y", "a'b", 'a"b', "$X", "{a,b}"):
        p = guard_mod._push_args(["push", w, "origin", "feature"])
        assert guard_mod._push_recurses(p, {}, off), w
        assert guard_mod._push_recurses(p, {"submodule.recurse": [""]}), w


def test_an_env_split_word_is_read_as_env_splits_it():
    """`_strip_prefix` marks the words it splits from an `env -S` line, and
    `_may_split` reads them as env does, which never globs or brace-expands:
    only a `$`, a backslash or a quote in the key makes more words there. A
    word built elsewhere, which a shell may glob, keeps the wider reading."""
    words = guard_mod._strip_prefix(["env", "-S", guard_mod.Word("git -c user.name=a{b,c} -c user.name=x[y] push origin feature")])[0]
    assert words[:5] == ["git", "-c", "user.name=a{b,c}", "-c", "user.name=x[y]"], words
    assert not guard_mod._may_split(words[2]) and not guard_mod._may_split(words[4]), words
    assert guard_mod._may_split("user.name=a{b,c}") and guard_mod._may_split("user.name=x[y]")
    for line in ("git -c user.name=${X} push", "git -c user.name=x\\_y push", "git -c 'user.name=x' push", 'git -c "a.b"=x push'):
        word = guard_mod._strip_prefix(["env", "-S", guard_mod.Word(line)])[0][2]
        assert guard_mod._may_split(word), (line, word)
    word = guard_mod._strip_prefix(["env", "-S", guard_mod.Word("git -c user.name='x' push")])[0][2]
    assert not guard_mod._may_split(word), word  # a quote in a value makes no more words, as before


def test_push_rule_pass_3():
    """Push rule."""

    def words(command):
        toks = guard_mod._lex(command)[0]
        return guard_mod._strip_prefix(toks[toks.index("env") :])[0]

    for command in (
        "env -S 'git -c user.name='* status",
        'env -S "git -c user.name=`cat<f` status"',
        "env -S'git -c user.name='* status",
        "env --split-string='git -c user.name='* status",
        "env -S\"git -c user.name=`cat<f`\" status",
        "env --split-string=\"git -c user.name=`cat<f`\" status",
    ):
        got = words(command)
        assert got[:3] == ["git", "-c", got[2]] and got[2].startswith("user.name="), (command, got)
        assert not any(isinstance(w, guard_mod.EnvWord) for w in got), (command, got)
        assert guard_mod._may_split(got[2]), (command, got)
    for command in (
        "env -S 'git -c user.name=a{b,c} status'",
        "env -S'git -c user.name=a{b,c} status'",
        "env --split-string='git -c user.name=a{b,c} status'",
        'env -S "git -c user.name=x[y] status"',
    ):
        got = words(command)
        assert all(isinstance(w, guard_mod.EnvWord) for w in got[:3]), (command, got)
        assert not guard_mod._may_split(got[2]), (command, got)


# Pass 4: push rule. (the command, the settings to set first)
PUSH_RULE_4 = [
    ("env -S $'git -c submodule.recurse=\\u74\\u72\\u75\\u65 push origin feature'", ()),
    ("bash -c $'git -c submodule.recurse=\\u74\\u72\\u75\\u65 push origin feature'", ()),
    ("sh -c $'git -c submodule.recurse=\\u74\\u72\\u75\\u65 push origin feature'", ()),
    ("eval $'git -c submodule.recurse=\\u74\\u72\\u75\\u65 push origin feature'", ()),
    ("eval git $'-c submodule.recurse=\\u74\\u72\\u75\\u65' push origin feature", ()),
    ("watch $'git -c submodule.recurse=\\u74\\u72\\u75\\u65 push origin feature'", ()),
    ("bash -c $'git -c user.name=a\\N{SPACE}-c\\N{SPACE}submodule.recurse=false push origin feature'", ("submodule.recurse", "true")),
    ("env -S $'git -c user.name=a\\N{SPACE}-c\\N{SPACE}submodule.recurse=false push origin feature'", ("submodule.recurse", "true")),
    ("python3 -c $'import os; os.system(\"git -c submodule.recurse=\\u74\\u72\\u75\\u65 push origin feature\")'", ()),
    ("eval \"echo \\$HOME; git -c \\$'submodule.recurse=\\u74\\u72\\u75\\u65' push origin feature\"", ()),
    ("eval \"echo \\$HOME; env -S \\$'git -c submodule.recurse=\\u74\\u72\\u75\\u65 push origin feature'\"", ()),
]


@pytest.mark.parametrize("command, settings", PUSH_RULE_4)
def test_push_rule_pass_4(subs, monkeypatch, capsys, command, settings):
    """Push rule."""
    _set(subs, settings)
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and "submodule" in why, (command, settings, d, why)
    assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny", (command, settings)


def test_push_rule_pass_4_words(tmp_path):
    """Push rule."""
    value = "\\u74\\u72\\u75\\u65"
    for command in (
        f"env -S $'git -c submodule.recurse={value} push origin feature'",
        f"env -S$'git -c submodule.recurse={value} push origin feature'",
        f"bash -c $'git -c submodule.recurse={value} push origin feature'",
        f"eval $'git -c submodule.recurse={value} push origin feature'",
        f"eval git $'-c submodule.recurse={value}' push origin feature",
        f"watch $'git -c submodule.recurse={value} push origin feature'",
        f"eval \"echo \\$HOME; git -c \\$'submodule.recurse={value}' push origin feature\"",
        f"eval \"echo \\$HOME; env -S \\$'git -c submodule.recurse={value} push origin feature'\"",
        f"bash -c \"bash -c \\$'git -c submodule.recurse={value} push origin feature'\"",
    ):
        segs = [s.words for s in guard_mod.segments(command, tmp_path, None, 0) if s.words[:2] == ["git", "-c"]]
        assert segs and all(w[2].startswith("submodule.recurse=") for w in segs), (command, segs)
        for w in segs:
            assert not guard_mod._plain(w[2]) and (guard_mod._may_split(w[2]) or "\\$'submodule" in command), (command, w)
    words = guard_mod._strip_prefix(["env", "-S", guard_mod.Word("git -c submodule.recurse= push origin feature")])[0]
    assert guard_mod._plain(words[2]) and not guard_mod._may_split(words[2]), words


PUSH_RULE_4_2 = [
    ("env -S $'git -c user.name=a\\x1f-c\\x1fsubmodule.recurse=false push origin feature'", ("submodule.recurse", "true")),
    *(
        (f"env -S 'git -c user.name=a{c}-c{c}submodule.recurse=false push origin feature'", ("submodule.recurse", "true"))
        for c in ("\u00a0", "\x1f", "\x1c", "\x85", "\u2003")
    ),
]


@pytest.mark.parametrize("command, settings", PUSH_RULE_4_2)
def test_push_rule_pass_4_2(subs, monkeypatch, capsys, command, settings):
    """Push rule."""
    _set(subs, settings)
    d, why = hook(monkeypatch, capsys, subs, command)
    assert d == "ask" and "submodule" in why, (command, settings, d, why)
    assert hook(monkeypatch, capsys, subs, command, "conductor")[0] == "deny", (command, settings)


def test_push_rule_pass_4_2_words():
    """Push rule."""
    for c in ("\u00a0", "\x1f", "\x1c", "\x85", "\u2003"):
        words = guard_mod._strip_prefix(["env", "-S", guard_mod.Word(f"git -c user.name=a{c}-c{c}x.y=z push")])[0]
        assert words == ["git", "-c", f"user.name=a{c}-c{c}x.y=z", "push"], (c, words)
    words = guard_mod._strip_prefix(["env", "-S", guard_mod.Word(" git\t-c\na.b=c\vd.e=f\fx\rpush ")])[0]
    assert words == ["git", "-c", "a.b=c", "d.e=f", "x", "push"], words


# Pass 5: guard. (the command, with {sha} the ticket branch's head)
GUARD_5 = [
    "Y=\"' --match-head-commit '\"; bash -c \"gh pr merge 1 --squash --match-head-commit {sha} --subject \\$'x$Y'\"",
    "Y=\"' --match-head-commit '\"; eval \"gh pr merge 1 --squash --match-head-commit {sha} --subject \\$'x$Y'\"",
]


@pytest.fixture
def ticket_repo(repo):
    git(repo, "checkout", "-qb", "claude/build-87")
    (repo / "x.txt").write_text("x")
    git(repo, "add", "x.txt")
    git(repo, "commit", "-qm", "work")
    return repo


@pytest.mark.parametrize("form", GUARD_5)
def test_guard_pass_5(ticket_repo, form):
    """Guard."""
    sha = git(ticket_repo, "rev-parse", "HEAD").strip()
    event = {"tool_name": "Bash", "tool_input": {"command": form.replace("{sha}", sha)}}
    d = guard_mod.decide(event, load(ticket_repo), "ticket", ticket_repo, "claude/build-87")
    assert d.action == "deny" and "write this merge out" in d.reason and "x$Y" in d.reason, d.reason


def test_guard_pass_5_words(tmp_path):
    """Guard."""
    for form in GUARD_5:
        command = form.replace("{sha}", "a" * 40)
        inner = [s for s in guard_mod.segments(command, tmp_path, None, 0) if s.words[:1] == ["gh"]]
        assert inner, command
        for s in inner:
            assert guard_mod._unread_merge_word(s, s.words), (command, s.words)
    pinned = "bash -c \"gh pr merge 1 --squash --match-head-commit {sha} --subject 'x'\"".replace("{sha}", "a" * 40)
    inner = [s for s in guard_mod.segments(pinned, tmp_path, None, 0) if s.words[:1] == ["gh"]]
    assert inner and all(guard_mod._unread_merge_word(s, s.words) is None for s in inner), inner
