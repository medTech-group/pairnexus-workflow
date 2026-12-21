"""#422 (split from #393): the guard's shell reader never hides a later
command from every rule.

Where the reader can't be sure how the shell splits the text (a `#` the
shell may read as part of a word, a quote inside a double-quoted `${…}` or
inside `$[…]`, a `$` before a backslash-newline), the command is unsure:
asked in an attended session, refused in a ticket or conductor session, unless
a reading refuses it. Where it can be sure, it reads as the shell does: a `"…"`
inside a double-quoted `${…}`, `$$`, a backslash in `${…}`, a substitution's
own text (which moves nothing outside it), a substitution in a later `case`
pattern, a redirect after `esac` (#417), and arithmetic (`(( … ))`, `$(( … ))`,
`$[ … ]`), where `<<` is a shift, never a heredoc (#418).

Through `workflow hook guard`, run as Claude Code runs it, in temporary git
repositories cloned from a bare remote (`…/acme/demo.git`), on a branch that
isn't `prototype/*`. The detector of a hidden command is a commit carrying a
code path under `code_writers = "ticket"` (refused in a planning session on
any branch), or a push to the base (asked in an attended session). The
commands are data given to the hook; only the set-up runs."""

import pytest

from changelog_notes import entry
from conftest import git
from test_guard_code_commits import CODE, _change, _clone, hook

pytestmark = pytest.mark.usefixtures("_no_user_git_config")

COMMIT = "git commit -am x"  # carries the code path once `_change` has changed it
CARRIES = "carries the code path"
BASE = "main"
PUSH = "git push origin HEAD:" + BASE  # a push to the base, asked in an attended session
TO_BASE = "the base branch `main`"
UNSURE = "the guard can't be sure"  # where a comment starts, or how the shell reads the command (the gate)


def _judged(monkeypatch, capsys, root, command, role=None):
    """The commit in `command` is seen: refused, or the whole command unsure
    (asked in an attended session); never let through."""
    _change(root, CODE)
    d, why = hook(monkeypatch, capsys, root, command, role)
    assert d == "deny" and CARRIES in why or d in ("ask", "deny") and UNSURE in why, (command, d, why)
    return d, why


# ---------- #419's findings: each hidden-command case is judged ----------

# The cases, by #419's finding: a later commit each would otherwise hide on any branch. Each is refused for the
# commit it carries (the reader reads it as the shell does), or unsure (asked here, refused in a ticket or
# conductor session).
HIDDEN = {
    # 70: a `#` inside a glob group (zsh's, bash's extglob) starts no comment.
    "70 glob group": ["echo (src|#); {c}", "echo @(src|#); {c}", "echo (src|#) (lib|#); {c}"],
    # 72: a real comment in a glued `(` group (an array's, bash's `time -p (…)`): a quote in it hides nothing.
    "72 comment in a group": [
        "A=(\n  x  # don't\n)\n{c}",
        "time -p (\n  make  # don't\n); {c}",
        "A=(\n  x  # see (1\n)\necho y # it's\n{c}",
        "echo (a|#) don't\n{c}",
    ],
    # 73: each reading from the same directory, and a quote in zsh's reading may run past the line.
    "73 both readings": [
        "cd {root}; time -p ( cd /tmp; true # (\n); {c}",
        "cd {root}; time -p ( cd /tmp; true # case 2\n); {c}",
        "pushd /tmp; time -p ( true # popd\n); popd; {c}",
        'echo (src|#) "\necho "; {c}',
        "echo A=(src|#)(N); {c}",
        "echo `echo (src|#); {c}`",
    ],
    # 75: a substitution's own text moves nothing outside it, however it opens or closes.
    "75 substitution's text": [
        "cd /tmp; ( cd {root}; echo `)`; {c} )",
        "cd {root}; pushd /tmp >/dev/null; echo $(popd); popd; {c}",
    ],
    # 78: a substitution in a later `case` pattern; zsh's reading reaches a heredoc's substitutions.
    "78 case pattern": [
        "case a in x) true;; $({c})) true;; esac",
        "cat <<EOF\n$(echo (src|#)(N); {c})\nEOF",
        "cat <<EOF\n`echo (src|#)(N); {c}`\nEOF",
        '"B=1" A=(src|#)(N); {c}',
        "\\typeset A=(src|#)(N); {c}",
        "<<EOF A=(x)\nhi\nEOF\n{c}",
    ],
    # 81: whatever the word before a glued group, a `#` in it is read as zsh reads it too.
    "81 any word before": [
        "A''=1 B=(src|#)(N); {c}",
        "A\\B=1 B=(src|#)(N); {c}",
        'A"B"=1 B=(src|#)(N); {c}',
        "<(true)A=1 B=(src|#)(N); {c}",
        "A[[]=(src|#)(N); {c}",
        "A=(src|#)(N); {c}",
    ],
    # 82: a `#` right after an operator zsh keeps in a word: a group's `)`, its numeric glob `<->`.
    "82 after a group": ["echo (src)#(N); {c}", "echo <->#(N); {c}", "echo <->(src|#)(N); {c}"],
    # 84: a `#` after a backslash-newline, a real comment's quote fooling zsh's reading, `${x:-a #}`.
    "84 unsure hashes": [
        "true;# it's\necho (src|#)(N); {c} # '",
        "A=(\n x # it's\n)\necho (src|#)(N); {c} # '",
        "echo (src)\\\n#(N); {c}",
        "echo <->\\\n#(N); {c}",
        "cat <<EOF\n$(echo (src)\\\n#(N); {c})\nEOF",
        "echo ${x:-a #}; {c}",
        "sh -c 'echo ${x:-a #}; {c}'",
    ],
    # 85: a `"…"` inside a double-quoted `${…}` is a string of its own.
    "85 nested string": ['echo "${x:-"a #"}"; {c}', "echo \"${x:-'\"'}\"; {c}; echo \"'\""],
    # 87: `$$` is the pid, a backslash in `${…}` escapes any character, `$\⏎(` and a quote in `$[…]` are unsure.
    "87 pid, escapes": [
        'echo "$${"; {c}; echo "}"',
        "echo \"${x:-\\}\"'\"}\"; {c}; echo \"'\"",
        "echo \"$$(x '\";{c};echo \"')\"",
        "echo \"$[ \"'\" ]\"; {c}; echo \"'\"",
        'echo "$\\\n({c})"',
        "echo $\\\n{x:-a #}; {c}",
        "echo $$(a #); {c}",
    ],
}


@pytest.mark.parametrize("finding", list(HIDDEN))
def test_each_hidden_command_case_is_judged(tmp_path, monkeypatch, capsys, finding):
    """#419's findings 70 to 87: the later commit is refused or the command
    unsure, in every session, never let through."""
    root = _clone(tmp_path)
    for case in HIDDEN[finding]:
        command = case.replace("{root}", str(root)).replace("{c}", COMMIT)
        _judged(monkeypatch, capsys, root, command)
        for role in ("ticket", "conductor"):
            _change(root, CODE)
            d, why = hook(monkeypatch, capsys, root, command.replace(COMMIT, PUSH), role)
            assert d == "deny", (finding, command, role, why)


def test_a_push_hidden_after_a_comment_in_a_group_is_judged_as_any(tmp_path, monkeypatch, capsys):
    """Seen, so judged as any push to the base; a `"…"` in a double-quoted
    `${…}` hides nothing either."""
    root = _clone(tmp_path)
    for command in ("A=(\n  x  # don't\n)\n" + PUSH, 'echo "${x:-"b"}"; ' + PUSH):
        d, why = hook(monkeypatch, capsys, root, command)
        assert d == "ask" and TO_BASE in why, (command, why)


@pytest.mark.parametrize(
    "command",
    [
        "A=(\n  x  # the first\n)",
        "local A=(\n  x  # don't\n)",
        "true;# x\ngit status",
        "echo ${x:-a #}; " + PUSH,
        "echo \"${x:-'\"'}\"; " + PUSH + "; echo \"'\"",
        "echo \"$[ \"'\" ]\"; " + PUSH + "; echo \"'\"",
        "echo \"$\\\n(" + PUSH + ')"',
        "echo $(( 1 \\+ 1 )); " + PUSH,
    ],
)
def test_where_the_reader_cant_be_sure_the_command_is_unsure(tmp_path, monkeypatch, capsys, command):
    """Asked in an attended session (saying why), refused in a ticket or
    conductor session."""
    root = _clone(tmp_path)
    d, why = hook(monkeypatch, capsys, root, command)
    assert d == "ask" and UNSURE in why, (command, d, why)
    for role in ("ticket", "conductor"):
        d, why = hook(monkeypatch, capsys, root, command, role)
        assert d == "deny", (command, role, why)
    d, why = hook(monkeypatch, capsys, root, "true;# x\ngit status", "ticket")
    assert d == "deny" and UNSURE in why, why


def test_a_refusal_a_reading_reaches_stands(tmp_path, monkeypatch, capsys):
    """Unsure, but a reading already refuses it: the refusal, not the ask."""
    root = _clone(tmp_path)
    _change(root, CODE)
    for command in ("echo ${x:-a #}; " + COMMIT, "echo (src)#(N); " + COMMIT):
        d, why = hook(monkeypatch, capsys, root, command)
        assert d == "deny" and CARRIES in why, (command, why)


# ---------- #417 and #418 ----------


@pytest.mark.parametrize(
    "command",
    [
        "case x in x) echo '{}';; esac > .claude/settings.json",
        "case x in x) echo '{}'; esac >> .claude/settings.json",
        "case x in\n  x) echo '{}' ;;\nesac > .claude/settings.json",
        "case $(echo x) in x) :;; esac 2> .claude/settings.json",
    ],
)
def test_a_redirect_after_esac_is_read(tmp_path, monkeypatch, capsys, command):
    """#417: the write a redirect after `esac` makes is judged, as any
    redirect: a protected path refused in a ticket session, a code path in a
    planning session under `code_writers = "ticket"`."""
    root = _clone(tmp_path)
    d, why = hook(monkeypatch, capsys, root, command, "ticket")
    assert d == "deny" and ".claude/settings.json" in why, (command, why)
    d, why = hook(monkeypatch, capsys, root, command.replace(".claude/settings.json", CODE))
    assert d == "deny" and CODE in why, (command, why)


@pytest.mark.parametrize(
    "command",
    [
        "cd /tmp; ( cd {root}; case x in (esac) :;; esac; {c} )",
        "cd /tmp; ( cd {root}; case x in x|esac) :;; esac; {c} )",
        "cd /tmp; ( cd {root}; case x in (x|esac) :;; esac; {c} )",
        "cd /tmp; ( cd {root}; case x in (esac) :;; x) {c};; esac )",
    ],
)
def test_a_case_pattern_esac_ends_no_case(tmp_path, monkeypatch, capsys, command):
    """`esac` after a pattern's `(` or `|` is a pattern, as bash reads it:
    the case goes on, and the commit is judged where it runs. At a
    pattern's start it still ends the case (#417's tests)."""
    root = _clone(tmp_path)
    _judged(monkeypatch, capsys, root, command.replace("{root}", str(root)).replace("{c}", COMMIT))


@pytest.mark.parametrize(
    "command",
    [
        '(( x <<"true" ))\n{c}\ntrue',
        "(( x << true ))\n{c}\ntrue",
        "! (( x <<true ))\n{c}\ntrue",
        "if (( x <<true )); then :; fi\n{c}\ntrue",
        'for (( i = 0; i <<"true"; i++ )); do :; done\n{c}\ntrue',
        'echo $(( x <<"true" ))\n{c}\ntrue',
        'echo "$(( x <<"true" ))"\n{c}\ntrue',
        'echo $[ x <<"true" ]\n{c}\ntrue',
        "echo $(( $(echo 1) <<true ))\n{c}\ntrue",
        "coproc (( x <<true ))\n{c}\ntrue",
        "f() (( x <<true ))\n{c}\ntrue",
        "(\\\n( x <<true ))\n{c}\ntrue",
        "echo $(\\\n( x <<true ))\n{c}\ntrue",
    ],
)
def test_a_shift_in_arithmetic_is_no_heredoc(tmp_path, monkeypatch, capsys, command):
    """#418: in `(( … ))`, `$(( … ))` and `$[ … ]`, `<<` is a shift, so the
    lines after it are judged."""
    root = _clone(tmp_path)
    _judged(monkeypatch, capsys, root, command.replace("{c}", COMMIT))
    d, why = hook(monkeypatch, capsys, root, command.replace("{c}", PUSH))
    assert d == "ask" and TO_BASE in why, (command, why)


@pytest.mark.parametrize(
    "command",
    [
        "if((1<<EOF)); then :; fi\n{c}\nEOF",
        "while((0<<EOF)); do :; done\n{c}\nEOF",
        "until((1<<EOF)); do :; done\n{c}\nEOF",
        "if true; then :; elif((1<<EOF)); then :; fi\n{c}\nEOF",
        "!((0<<EOF))\n{c}\nEOF",
        "while true; do((0<<EOF)); done\n{c}\nEOF",
        "if true; then((1<<EOF)); fi\n{c}\nEOF",
        "if true; then :; else((1<<EOF)); fi\n{c}\nEOF",
        "time((1<<EOF))\n{c}\nEOF",
        "{((1<<EOF)); }\n{c}\nEOF",
        "echo((1<<EOF))\n{c}\nEOF",
        '"if"((1<<EOF))\n{c}\nEOF',
    ],
)
def test_arithmetic_glued_to_a_word_is_read(tmp_path, monkeypatch, capsys, command):
    """A `((` right after a reserved word is arithmetic, as bash reads it;
    after any other word, unsure: either way the lines after it are judged."""
    root = _clone(tmp_path)
    _judged(monkeypatch, capsys, root, command.replace("{c}", COMMIT))
    for role in ("ticket", "conductor"):
        d, why = hook(monkeypatch, capsys, root, command.replace("{c}", PUSH), role)
        assert d == "deny", (command, role, why)


def test_arithmetic_glued_to_a_reserved_word_stays_allowed_and_any_other_is_unsure(tmp_path, monkeypatch, capsys):
    root = _clone(tmp_path)
    for command in ("if((1 < 2)); then echo y; fi", "while((0)); do :; done"):
        assert hook(monkeypatch, capsys, root, command, "ticket") == ("allow", ""), command
    for command in ("echo((1 < 2))", "x=1 if((1 < 2)); then :; fi"):
        d, why = hook(monkeypatch, capsys, root, command)
        assert d == "ask" and UNSURE in why, (command, d, why)


@pytest.mark.parametrize(
    "command",
    [
        "echo ${x:0<<EOF }\n{c}\nEOF",
        "echo ${x:-<<EOF}\n{c}\nEOF",
        "echo ${x/<<EOF /}\n{c}\nEOF",
        "echo ${a[1<<EOF ]}\n{c}\nEOF",
        "echo $[ ${x:-<<EOF} ]\n{c}\nEOF",
        "(( ${x:-<<EOF} ))\n{c}\nEOF",
    ],
)
def test_1124_is_judged(tmp_path, monkeypatch, capsys, command):
    """#1124: the guard's shell reader judges the later command, in every
    session."""
    root = _clone(tmp_path)
    _judged(monkeypatch, capsys, root, command.replace("{c}", COMMIT))
    for role in ("ticket", "conductor"):
        d, why = hook(monkeypatch, capsys, root, command.replace("{c}", PUSH), role)
        assert d == "deny", (command, role, why)


@pytest.mark.parametrize(
    "command",
    [
        "cat <<EOF\n$\\\n({c})\nEOF",
        "cat <<EOF\n$\\\n\\\n({c})\nEOF",
        "cat <<EOF\n$\\\n(\\\n({c}) )\nEOF",
        "cat <<EOF\n$\\\n(( $({c}) ))\nEOF",
        "cat <<EOF\n`git \\\n{c-}`\nEOF",
        "cat <<-EOF\n\t$\\\n({c})\n\tEOF",
    ],
)
def test_1125_is_judged(tmp_path, monkeypatch, capsys, command):
    """#1125: the guard's shell reader judges the command, in every
    session."""
    root = _clone(tmp_path)
    _judged(monkeypatch, capsys, root, command.replace("{c}", COMMIT).replace("{c-}", COMMIT[4:]))
    for role in ("ticket", "conductor"):
        d, why = hook(monkeypatch, capsys, root, command.replace("{c}", PUSH).replace("{c-}", PUSH[4:]), role)
        assert d == "deny", (command, role, why)


def test_a_substitution_in_arithmetic_is_read(tmp_path, monkeypatch, capsys):
    root = _clone(tmp_path)
    for command in ("(( $(" + COMMIT + ") ))", "echo $(( `" + COMMIT + "` + 1 ))", "echo $[ $(" + COMMIT + ") ]"):
        _judged(monkeypatch, capsys, root, command)


@pytest.mark.parametrize(
    "command",
    ["echo $[ a[1] <<true ]\n{c}\ntrue", "echo \"$[ a[1] \"'\" ]\"; {c}; echo \"'\""],
)
def test_a_bracket_nested_in_arithmetic_is_read(tmp_path, monkeypatch, capsys, command):
    """A `[` inside `$[ … ]` opens a bracket its `]` closes, so the `$[` is
    still open after it: a `<<` there is a shift, a quote there unsure."""
    root = _clone(tmp_path)
    _judged(monkeypatch, capsys, root, command.replace("{c}", COMMIT))
    for role in ("ticket", "conductor"):
        d, why = hook(monkeypatch, capsys, root, command.replace("{c}", PUSH), role)
        assert d == "deny", (command, role, why)


def test_a_redirect_after_arithmetic_is_read(tmp_path, monkeypatch, capsys):
    root = _clone(tmp_path)
    d, why = hook(monkeypatch, capsys, root, "(( x = 1 )) > .claude/settings.json", "ticket")
    assert d == "deny" and ".claude/settings.json" in why, why


def test_nested_subshells_are_no_arithmetic(tmp_path, monkeypatch, capsys):
    """`((…) …)` where the first `)` isn't followed by another is two
    subshells, as bash and zsh read it."""
    root = _clone(tmp_path)
    for command in ("((echo a) && " + COMMIT + ")", "((true); " + COMMIT + ")"):
        _judged(monkeypatch, capsys, root, command)


# ---------- everyday commands stay allowed ----------

EVERYDAY = [
    "git commit -m \"$(cat <<'EOF'\nfix(scope): the reader (#422)\n\nIt's read as the shell reads it.\nEOF\n)\"",
    "git commit -m \"$(cat <<'EOF'\nfix(scope): x\nEOF)\"",
    'git commit -m "fix(scope): x"',
    "git status  # fix(scope)",
    "make # note",
    "echo hi # it's\ngit status",
    "# a note first\ngit status",
    "echo a\\\\\n# note\ngit status",
    "x=$(# list the files\nls)",
    "echo $#",
    "echo ${#x}",
    "echo ${x##*/} ${x#y}",
    "curl -s https://example.com/p#frag",
    "git log --format=%H#",
    "printf '%s\\n' \"#\"",
    'echo "${NAME:-\'anon\'}"',
    "echo \"${x//\\'/}\" $$ \"$$\"",
    "echo $${x # note\ngit status",
    'echo "$[ 1 + 2 ]" "it\'s"',
    'echo "${x:-"default"}"',
    "{ (echo x); }",
    "{ (cd docs && ls); }",
    "! (true)",
    "time (true)",
    "(echo x) > docs/out.md",
    "files=(\n  a.py\n  b.py\n)\necho \"${files[@]}\"",
    "files=(a.py b.py); echo \"${files[@]}\"",
    "(( n = 1 << 2 )); echo $(( n + 1 )) $[ n * 2 ]",
    "for (( i = 0; i < 3; i++ )); do echo $i; done",
    "case x in x) echo hi;; esac > docs/out.md",
    "cat <<EOF\nhello $(date)\nEOF",
]


@pytest.mark.parametrize("command", EVERYDAY)
def test_everyday_commands_stay_allowed(tmp_path, monkeypatch, capsys, command):
    root = _clone(tmp_path)
    for role in (None, "ticket", "conductor"):
        d, why = hook(monkeypatch, capsys, root, command, role)
        assert d == "allow", (role, command, why)


# ---------- one pass ----------


def test_the_command_is_read_in_one_pass(tmp_path, monkeypatch, capsys):
    """However many glob groups or comments a line holds, the command is
    lexed a few times as a whole, never once per group."""
    from workflow import guard as guard_mod

    root = _clone(tmp_path)
    command = "echo " + "(a|#) " * 2000 + "; " + COMMIT
    real, whole = guard_mod._lex, []

    def counting(s, *args, **kwargs):
        if len(s) == len(command):
            whole.append(1)
        return real(s, *args, **kwargs)

    monkeypatch.setattr(guard_mod, "_lex", counting)
    _judged(monkeypatch, capsys, root, command)
    assert 0 < len(whole) < 20, len(whole)


def _lines_read(command):
    """How many lines of the guard's readers (its lexer and the gate) run to
    read `command`: a count, never a time, so it can't fail by chance."""
    import sys
    from pathlib import Path as _P

    from workflow import guard as guard_mod

    count = [0]

    def tracer(frame, event, arg):
        if not frame.f_code.co_filename.endswith(("guard.py", "shellgate.py")):
            return None

        def local(frame, event, arg):
            if event == "line":
                count[0] += 1
            return local

        return local

    sys.settrace(tracer)
    try:
        guard_mod._gate(command)
        guard_mod.segments(command, _P("."))
    finally:
        sys.settrace(None)
    return count[0]


def _linear(unit, n, *, head="", tail=""):
    """Reading `unit` four times as often takes at most about four times the lines: never a rescan per unit."""
    small = _lines_read(head + unit * n + tail)
    large = _lines_read(head + unit * (4 * n) + tail)
    assert large <= 6 * small, (unit[:20], small, large)


def test_arithmetic_is_read_in_one_pass(tmp_path, monkeypatch, capsys):
    """Many arithmetic expansions in one line are read, each once."""
    root = _clone(tmp_path)
    _judged(monkeypatch, capsys, root, "echo " + "$(( 1 << 2 )) $[ 3 ] " * 2000 + "; " + COMMIT)
    _linear("$(( 1 << 2 )) $[ 3 ] ", 100, head="echo ", tail="; " + COMMIT)


@pytest.mark.parametrize(
    "command,unit",
    [('echo "' + "$[" * 20000 + '"; {c}', "$["), ("if " * 10000 + "x" + " (a)" * 10000 + "; {c}", None)],
)
def test_a_long_command_is_read_in_time(tmp_path, monkeypatch, capsys, command, unit):
    """Each `$[` in a double-quoted string and each `(` is read once, never
    by reading the rest of the command or of its words again."""
    root = _clone(tmp_path)
    _judged(monkeypatch, capsys, root, command.replace("{c}", COMMIT))
    if unit:
        _linear(unit, 200, head='echo "', tail='"; ' + COMMIT)
    else:
        small = _lines_read("if " * 200 + "x" + " (a)" * 200 + "; " + COMMIT)
        large = _lines_read("if " * 800 + "x" + " (a)" * 800 + "; " + COMMIT)
        assert large <= 6 * small, (small, large)


def test_strings_nested_deep_in_a_double_quoted_parameter_are_read(tmp_path, monkeypatch, capsys):
    """However deep the `"${x:-"…"}"` nesting, the string is read to its end
    and the commit after it judged."""
    root = _clone(tmp_path)
    for n in (3, 1000, 5000):
        command = "echo " + '"${x:-' * n + '"a"' + '}"' * n + "; " + COMMIT
        d, why = _judged(monkeypatch, capsys, root, command)
        assert CARRIES in why, (n, why)


def test_on_a_prototype_branch_a_qualifier_only_zsh_s_reading_shows_keeps_no_exception(tmp_path, monkeypatch, capsys):
    """On a `prototype/*` branch, a `#` zsh may read as a word's leaves the
    command unsure, whatever the first reading shows."""
    root = _clone(tmp_path)
    git(root, "checkout", "-q", "-b", "prototype/x")
    _change(root, CODE)
    d, why = hook(monkeypatch, capsys, root, "touch 1#; echo <->#(e:'git checkout -q main':); " + COMMIT)
    assert d != "allow", why


def test_the_changelog_notes_it():
    text = entry("#422")
    assert "#417" in text and "#418" in text and "#1124" in text and "#1125" in text, text
    assert "asked in an attended session" in text and "asked in a planning session" not in text, text
