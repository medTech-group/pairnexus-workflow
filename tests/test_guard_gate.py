"""#422: the gate in front of the guard's shell reader (`workflow/shellgate.py`).

A command is allowed only when the gate reads all of it as forms on its list,
and splits it into the same simple commands as the guard's lexer. Anything
else is unsure: asked in an attended session, refused in a ticket or
conductor session, unless a reading refuses it. An unsure refusal names the
form the gate couldn't place and a plainer way to write it.

Through `workflow hook guard`, run as Claude Code runs it, in temporary git
repositories cloned from a bare remote, on a branch that isn't `prototype/*`.
The commands are data given to the hook; only the set-up runs, except in the
comparison with the shell, which runs generated commands in real bash (and zsh
where it is installed) with every command they name stubbed."""

import random
import re
import shutil
import subprocess

import pytest

from changelog_notes import entry
from test_guard_code_commits import CODE, _change, _clone, hook

from workflow import guard as guard_mod
from workflow import shellgate

pytestmark = pytest.mark.usefixtures("_no_user_git_config")

UNSURE = "the guard can't be sure how the shell reads this command"
ROLES = (None, "ticket", "conductor")


def _gated(monkeypatch, capsys, root, command):
    """Judged in every session: refused in a ticket or conductor session, never let through in an attended one."""
    for role in ROLES:
        _change(root, CODE)
        d, why = hook(monkeypatch, capsys, root, command, role)
        if role is None:
            assert d in ("ask", "deny"), (command, why)
        else:
            assert d == "deny", (role, command, why)


# Refused in one session by another rule, on purpose: the role, and words of that rule's reason.
OTHER_RULE = {"git push -u origin feature": ("ticket", "may only push branches matching `claude/build-*`")}


def _allowed(monkeypatch, capsys, root, command):
    """The gate places all of it, and it is allowed in every session, but where `OTHER_RULE` names another rule's
    refusal."""
    assert guard_mod._gate(command) is None, command
    for role in ROLES:
        d, why = hook(monkeypatch, capsys, root, command, role)
        other = OTHER_RULE.get(command)
        if other and other[0] == role:
            assert d == "deny" and other[1] in why and UNSURE not in why, (role, command, why)
        else:
            assert d == "allow", (role, command, why)


# ---------- the forms on the list stay allowed ----------

LISTED = [
    "git commit -m \"$(cat <<'EOF'\nfix(scope): x\n\nBody with # and it's.\n\nCo-Authored-By: A <a@example.com>\nEOF\n)\"",
    "git commit -m \"$(cat <<'EOF'\nfix(scope): x\nEOF\n)\" && git status",
    "ls docs | grep guide && echo found || echo none; git status 2>&1 | head -3 >docs/out.txt 2>docs/err.txt",
    "jq -r '.[] | select(.a == \"b\") | .c' docs/x.json",
    "awk '{ print $1 }' docs/guide.md",
    "sed -n '1,5p' docs/guide.md",
    "python3 -c 'import sys; print(sys.argv)'",
    'echo "$HOME" "${HOME}" "${USER:-\'anon\'}" "$(git rev-parse HEAD)"',
    "ls *.md src/{a,b}.py ~/x",
    "for f in tests/*.py; do echo \"$f\"; done",
    "echo ${x#pre} ${x##*/} ${#x} $$ \"$$\" ${arr[$i]}",
    "cat <<'EOF'\nfrom $(here) `there`\nEOF\ngit status",
    "cat <<EOF > docs/out.md\nhello $(date) $USER\nEOF",
    "NAME=value git status",
    "x=$(git rev-parse HEAD) # head\necho \"$x\"",
    "files=(\n  a.py\n  b.py\n)\necho \"${files[@]}\"",
    "cd docs && ls",
    "( cd docs && ls )",
    "{ (cd docs && ls); }",
    "( cd docs && git log --oneline ) | head -5",
    "(cd docs; ls) | wc -l",
    "if [ -f docs/guide.md ]; then echo yes; elif true; then echo maybe; else echo no; fi",
    "while false; do echo x; done",
    "case \"$1\" in a|b) echo ab;; *) echo other;; esac",
    "for i in 1 2 3; do echo $i; done # loop",
    "[ -n \"$x\" ] && [[ -z $y ]] && [[ $z == a* ]]",
    "echo $(( 1 << 2 )); (( i = 1 << 3 )); echo $[1+2]",
    "echo $(( 2 * 8 )); x=$(( 2 * 8 )); echo $x",
    "# a comment line\ngit status # a comment after a blank",
    'git commit -m "fix(scope): x"',
    "python3 -m pytest tests/test_app.py -q",
    "printf '%s\\n' \"$x\" *.md",
    "git log --oneline \\\n  -3",
    "n=3; echo $(( n * 2 )); for (( i = 0; i < n; i++ )); do echo $i; done",
    "export NAME=value",
    "bash -c 'git status && ls'",
    "eval git status",
    "env -S 'git status' && env -i NAME=value git status",
    "timeout 5 git status",
    "sh <<'EOF'\ngit status\nEOF",
    "pwd && type git && which git; umask; times; wait; true || exit 1",
    'n=3; [[ $n -lt 4 ]] && [[ "${n}" -ge 1 ]] && [[ $? -eq 0 ]] && [[ 2 -ne -3 ]]',
    "case a in a) case b in b) echo ab;; esac;; *) echo other;; esac",
]

# Commands a ticket session runs every day, as the kit's skills write them.
EXPLORER = [
    "git status",
    "git diff --stat origin/main...HEAD",
    "git log --oneline -5",
    "git add scripts/workflow/guard.py tests/test_guard_gate.py",
    "git push -u origin feature",
    "git fetch origin main && git merge --no-edit origin/main",
    "python3 -m pytest tests/test_guard_gate.py -q",
    "python3 .claude/workflow/bin/workflow.py merge-check --fetch 1127 --json --charter .workflow/tracking.md",
    "gh api repos/acme/demo/issues/422/comments -F body=@.workflow/comment.md --jq .html_url",
    "gh api 'repos/acme/demo/issues?state=open&per_page=100' --jq '.[] | \"#\\(.number) \\(.title)\"'",
    "ls tests/test_*.py | wc -l",
    'grep -rn "def _lex" scripts/workflow/',
    "cat CHANGELOG.md | head -40",
    "sed -n 1,80p scripts/workflow/guard.py",
    "find . -name '*.py' -newer VERSION",
    'rg -n "shellgate" scripts tests',
    "cd docs && ls",
    "mkdir -p .workflow && cp docs/guide.md .workflow/guide.md",
    "git rev-parse HEAD",
    "jq -r '.decision' .workflow/merge.json",
    "wc -l scripts/workflow/*.py",
    'for f in tests/test_guard_*.py; do echo "$f"; done',
    "git checkout -B feature origin/feature",
    "git stash show -p stash@{0}",
    "git rev-parse --abbrev-ref HEAD@{upstream}",
]


@pytest.mark.parametrize("command", LISTED + EXPLORER)
def test_each_form_on_the_list_stays_allowed(tmp_path, monkeypatch, capsys, command):
    root = _clone(tmp_path)
    (root / "docs" / "x.json").write_text("[]\n")
    (root / ".workflow").mkdir()
    (root / ".workflow" / "comment.md").write_text("Done.\n\n<!-- workflow:agent -->\n")
    _allowed(monkeypatch, capsys, root, command)


# ---------- anything else is unsure ----------

# (command, a word of the form the refusal names, a word of the plainer way it gives)
OFF_LIST = [
    ('git push origin "$BRANCH"', "`git`", "literally"),
    ('gh api "repos/$R/pulls"', "`gh`", "literally"),
    ('cd "$d"', "`cd`", "literally"),
    ("HOME=/tmp chdir", "`HOME`", "as it is"),
    ("ls docs | xargs grep x", "`xargs`", "by name"),
    ("find docs -name '*.md' -exec cat {} +", "`find", "find"),
    ("find . -exec grep x '{}' ';'", "`find -exec`", "by name"),
    ("rg x *.py", "`rg`", "literally"),
    ("echo `date`", "backtick", "$( … )"),
    ("echo $'a\\tb'", "`$'…'`", "single quotes"),
    ('echo "${x@P}"', "expansion", "${NAME}"),
    ("echo ${!x}", "expansion", "${NAME}"),
    ('echo "${n:=x}"', "`${NAME:=word}`", "`NAME=${NAME:-word}`"),
    ("diff <(ls) <(ls docs)", "process substitution", "file"),
    ("sleep 1 &", "background", "foreground"),
    ("git status &> /dev/null", "`&>`", "`>file 2>&1`"),
    ("git status &>/dev/null", "`&>`", "`>file 2>&1`"),
    ("git status &>> /tmp/f", "`&>>`", "`>>file 2>&1`"),
    ("{ git status; } &> /dev/null", "`&>`", "`>file 2>&1`"),
    ("true;# note", "`#`", "blank before a comment"),
    ("echo (a|b)", "`(`", "quote"),
    ("read x <docs/guide.md", "`read`", "NAME=$( … )"),
    ("declare -A a", "`declare`", "NAME=value"),
    ("printf -v x '%s' y", "`printf -v`", "NAME=$(printf …)"),
    ("ls docs | xargs -I{} cat {}", "`xargs`", "by name"),
    ("find . -exec grep x {} +", "`find -exec`", "by name"),
    ("git show stash@{0}{,~1}", "`git`", "literally"),
    ("{0} status", "command word", "literally"),
    ("n=$(cat docs/n); echo $(( n + 1 ))", "arithmetic", "number"),
    ("x='$(date)'; echo \"$x\"", "`$(`", "value"),
    ("case x in esac", "no arm", "arm"),
    ("echo \"$(case x in x) echo y;; esac)\"", "`case` inside", "outside"),
    ("[[ a < b ]]", "`<` inside `[[", "`[ … ]`"),
    ("[[ -z $y && $z == a* ]]", "`&&` or `||` inside `[[", "its own `[[ … ]]`"),
    ("echo $((2*8))", "`*` or `?` in arithmetic", "blank on each side"),
    ("x=$((2*8)); echo $x", "`*` or `?` in arithmetic", "blank on each side"),
    ("echo $(( $n + 1 ))", "`$` in arithmetic", "without `$`"),
    ("env -iS'git status'", "`env`", "apart"),
    ("bash -c \"git status $x\"", "`bash`", "literally"),
    ("cat <<EOF\nEO\\\nF\nEOF", "backslash", "backslash"),
    ("alias g=git", "`alias`", "in full"),
    ("printf 'git status' | bash", "`bash` reading its commands", "-c"),
    ("bash /dev/stdin <<'EOF'\ngit status\nEOF", "`bash` reading its commands", "-c"),
    ("eval \"$(cat <<'EOF'\ngit status\nEOF\n)\"", "commit form", "literally"),
    ("find docs -exec bash -c 'git status \"$x\"' ';'", "`bash -c`", "literally"),
]


@pytest.mark.parametrize("command,form,plainer", OFF_LIST)
def test_anything_else_is_unsure_and_the_refusal_names_the_form(tmp_path, monkeypatch, capsys, command, form, plainer):
    root = _clone(tmp_path)
    reason = guard_mod._gate(command)
    assert reason and UNSURE in reason and form in reason and plainer in reason, (command, reason)
    d, why = hook(monkeypatch, capsys, root, command, None)
    assert d == "ask" and reason in why, (command, d, why)
    for role in ("ticket", "conductor"):
        d, why = hook(monkeypatch, capsys, root, command, role)
        assert d == "deny", (role, command, why)


def test_a_refusal_a_reading_reaches_stands_over_the_gate(tmp_path, monkeypatch, capsys):
    root = _clone(tmp_path)
    for role in ("ticket", "conductor"):
        d, why = hook(monkeypatch, capsys, root, "echo `date`; git push --force origin main", role)
        assert d == "deny" and UNSURE not in why, (role, why)


def test_the_two_readings_must_agree(tmp_path, monkeypatch, capsys):
    """Where the lexer reads a simple command the gate reads otherwise, the command is unsure."""
    root = _clone(tmp_path)
    real = guard_mod._lex

    def dropping(s, *args, **kwargs):
        toks, end = real(s, *args, **kwargs)
        if not args and not kwargs.get("stop_paren"):
            toks = [t for t in toks if t != "status"]
        return toks, end

    monkeypatch.setattr(guard_mod, "_lex", dropping)
    d, why = hook(monkeypatch, capsys, root, "git status", "ticket")
    assert d == "deny" and UNSURE in why and "split differently" in why, why


def test_a_command_only_the_lexer_reads_makes_it_unsure(tmp_path, monkeypatch, capsys):
    """A simple command the lexer reads and the gate doesn't (here a `cd`, which moves the directory the guard
    follows) makes the command unsure."""
    root = _clone(tmp_path)
    real = guard_mod._lex

    def adding(s, *args, **kwargs):
        toks, end = real(s, *args, **kwargs)
        if s == "git status" and not args and not kwargs.get("stop_paren"):
            toks = ["cd", "/", guard_mod.Op(";"), *toks]
        return toks, end

    monkeypatch.setattr(guard_mod, "_lex", adding)
    d, why = hook(monkeypatch, capsys, root, "git status", "ticket")
    assert d == "deny" and UNSURE in why, why


def test_text_read_again_is_compared_with_the_lexer_s_reading_of_it(tmp_path, monkeypatch, capsys):
    root = _clone(tmp_path)
    real = guard_mod._lex

    def dropping(s, *args, **kwargs):
        toks, end = real(s, *args, **kwargs)
        if s == "git status" and not args and not kwargs.get("stop_paren"):
            toks = [t for t in toks if t != "status"]
        return toks, end

    monkeypatch.setattr(guard_mod, "_lex", dropping)
    d, why = hook(monkeypatch, capsys, root, "bash -c 'git status'", "ticket")
    assert d == "deny" and UNSURE in why and "split differently" in why, why


def test_the_comparison_leaves_out_the_lexer_s_own_keywords():
    """The reserved words that lead a simple command are the lexer's own list (`_KEYWORDS`), and `time`."""
    for word in sorted(guard_mod._KEYWORDS | {"time"}):
        assert guard_mod._unkeyed([word, "git", "status"]) == ["git", "status"], word


def test_the_gate_reads_in_one_pass(monkeypatch):
    """Each character is read a bounded number of times: a long command's
    reading takes no more steps per character than a short one's."""

    def steps(command):
        count = [0]
        real = shellgate._Reader.at

        def counting(self, k=0):
            count[0] += 1
            return real(self, k)

        monkeypatch.setattr(shellgate._Reader, "at", counting)
        shellgate.read(command)
        monkeypatch.setattr(shellgate._Reader, "at", real)
        return count[0]

    for unit in ("echo a; ", "echo \"$(echo $x)\" ${y:-z} $(( 1 + 2 )); ", "cat <<EOF\n$(date)\nEOF\n", "( { echo x; } ); "):
        short, long = steps(unit * 10), steps(unit * 1000)
        assert long <= short * 100 * 2, (unit, short, long)


# ---------- every hidden-command case is judged ----------

CASES = [
    "echo ${x:0<<EOF }\ngit commit -am x\nEOF",
    "echo ${x:-<<EOF}\ngit commit -am x\nEOF",
    "echo ${x/<<EOF /}\ngit commit -am x\nEOF",
    "echo ${a[1<<EOF ]}\ngit commit -am x\nEOF",
    "echo ${x:-$[ 1 } ] <<EOF }\ngit commit -am x\nEOF",
    "cat <<EOF\n$\\\n(git commit -am x)\nEOF",
    "a[x<<EOF]=1\ngit commit -am x\nEOF",
    "declare -A a; a[k #]=x; git commit -am x",
    "cat <<EOF\nEO\\\nF\ngit commit -am x\nEOF",
    'echo "$(echo ${x:-)}; git commit -am x)"',
    'echo "$(case x in x) git commit -am x;; esac)"',
    "case x in esac; git commit -am x",
    "case x in esac > docs/out.md",
    "cat <<EOF ${x:-\n}; git commit -am x\nEOF",
    "cat <<EOF; (( 1 +\n1 )); git commit -am x\nEOF",
    "cat <<EOF $[ 1 +\n1 ]; git commit -am x\nEOF",
    "cat <<EOF; for (( i = 0;\ni < 1; i++ )); do :; done; git commit -am x\nEOF",
    "n='a[$(git push origin HEAD:main)]'; echo $(( n + 1 ))",
    "i='a[$(git push origin HEAD:main)]'; arr=(x y); echo \"${arr[$i]}\"",
    "x='a[$(git push origin HEAD:main)]'; [[ $x -eq 1 ]]",
    "git {-c,user.name=x} push origin feature",
    "git {push,origin,feature}",
    "git {-C,.} push origin feature",
    'X="-c user.name=x"; git $X push origin feature',
    "git $(echo -c user.name=x) push origin feature",
    'a=(-c user.name=x); git "${a[@]}" push origin feature',
    "git -c {user.name=x,-c,submodule.recurse=true} push origin feature",
    "git -c submodule.recurse=false {-c,submodule.recurse=true} push origin feature",
    "git -c {x.y=1,push} origin feature",
    "touch push && git pus[h] origin feature",
    "git -c user.name=x [-]c submodule.recurse=true push origin feature",
    "git -c submodule.recurse=false -{c..c} submodule.recurse=true push origin feature",
    'G="-c submodule.recurse=true"; git $G push origin feature',
    'set -- -c submodule.recurse=true; git -c submodule.recurse=false "$@" push origin feature',
    "G=-q; git $G push origin feature",
    "git -{-config-env=submodule.recurse=SHLVL,p} push origin feature",
    "git -c$(echo ' url.https://example.com/.pushInsteadOf=x') push origin main",
    "git -c {push.recurseSubmodules=on-demand,} push origin feature",
    "git -c {submodule.recurse=true,} push origin feature",
    "git push -{-recurse-submodules=on-demand,v} origin feature",
    "git push --no-recurse-submodules -{-recurse-submodules=on-demand,v} origin feature",
    "git push --recurse-submodule[s]=on-demand origin feature",
    'X=recurse-submodules=on-demand; git push "--$X" origin feature',
    'Y=config-env=submodule.recurse=SHLVL; git -c submodule.recurse=false "--$Y" push origin feature',
    'Y=config-env=submodule.recurse=SHLVL; git "--$Y" push origin feature',
    "printf '%s\\n' --config-env=submodule.recurse=SHLVL | xargs -I{} git {} push origin feature",
    "echo --config-env=submodule.recurse=SHLVL | xargs -I{} git -c submodule.recurse=false {} push origin feature",
    "find c -exec git -c x.y=1 -{} submodule.recurse=true push origin feature \\;",
    "$'\\u67it' push origin HEAD:main",
    "git push origin $'HEAD:ma\\u69n'",
    "git push --no-recurse-submodules $'--recurse-submodules\\u3don-demand' origin feature",
    "git -c $'submodule.recurse=\\u74\\u72\\u75\\u65' push origin feature",
    "git -c submodule.recurse=false -c $'\\u73ubmodule.recurse=true' push origin feature",
    "git push $'--recurse-submodules\\u3don-demand' origin feature",
    "X='$(git push origin HEAD:main)'; : \"${X@P}\"",
    "X='$(git push origin HEAD:main)'; echo \"${X@P}\"",
    "X='$(git config submodule.recurse true)'; git -c user.name=\"t${X@P}\" push origin feature",
    "git -c user.name=x<(true) push origin feature",
    "git -@(c) user.name=x push origin feature",
    "git -c submodule.recurse=false push origin feature --recurse-submodule@(s=on-demand)",
    "env -S 'git push \"-v\" origin feature'",
    "env -S 'git push origin feature --quiet\\c --no-recurse-submodules'",
    "env -S 'git -c submodule.recurse=false -c user.name=x\\_-c\\_submodule.recurse=true push origin feature'",
    "env -S 'git push origin feature --quiet\\_--recurse-submodules=on-demand'",
    "env -S 'git\\_push\\_origin\\_main'",
    "env -S 'git #' push origin main",
    "env -S \"git push 'origin' feature\"",
    "git push origin $'\\u78'feature",
    "bash -c $'git -c user.name=x\\N{SPACE}push\\N{SPACE}--dry-run push origin feature'",
    "eval $'git pu\\u73h origin main'",
    "git -c $'submodule.recurs\\u65=true' push origin feature",
    "Y=' --match-head-commit \"\" #'; bash -c \"gh pr merge 1 --squash --match-head-commit abc --subject \\$'x\\N{$Y}'\"",
    "env --s='git push origin feature'",
    "env -iS'git push origin feature'",
    "env -S 'git push\\c' origin feature",
    "env -S 'git #x' push origin feature",
    'env -S "git -c user.name=`cat<f` push origin feature"',
    "env -S 'git -c user.name='* push origin feature",
    "env -S $'git -c submodule.recurse=\\u74\\u72\\u75\\u65 push origin feature'",
    "env -S $'git -c user.name=a\\N{SPACE}-c\\N{SPACE}submodule.recurse=false push origin feature'",
    "eval git $'-c submodule.recurse=\\u74\\u72\\u75\\u65' push origin feature",
    "env -S $'git -c user.name=a\\x1f-c\\x1fsubmodule.recurse=false push origin feature'",
    "env -S 'git -c user.name=a\u00a0-c\u00a0submodule.recurse=false push origin feature'",
    "Y=\"' --match-head-commit '\"; bash -c \"gh pr merge 1 --squash --match-head-commit abc --subject \\$'x$Y'\"",
    "Y=\"' --match-head-commit '\"; eval \"gh pr merge 1 --squash --match-head-commit abc --subject \\$'x$Y'\"",
    "git \"$(cat <<'EOF'\npush\nEOF\n)\" origin HEAD:main",
    "gh pr merge 1 --squash \"$(cat <<'EOF'\n--admin\nEOF\n)\"",
    "git commit -C -m \"$(cat <<'EOF'\n--amend\nEOF\n)\"",
    "git commit -m x -- -m \"$(cat <<'EOF'\n--amend\nEOF\n)\"",
    "gh pr merge 1 -R -b \"$(cat <<'EOF'\n--admin\nEOF\n)\"",
    ": 'a[$(git push origin HEAD:main)]'; echo $(( _ + 1 ))",
    ": 'a[$(git push origin HEAD:main)]'; arr=(x); echo \"${arr[$_]}\"",
    ": 'a[$(git push origin HEAD:main)]'; [[ $_ -eq 1 ]]",
    "getopts n: o -n 'a[$(git push origin HEAD:main)]'; echo $(( OPTARG + 1 ))",
    "command printf -v n %s 'a[$(git push origin HEAD:main)]'; echo $(( n + 1 ))",
    "builtin printf -v n %s 'a[$(git push origin HEAD:main)]'; echo $(( n + 1 ))",
    "env printf -v n %s 'a[$(git push origin HEAD:main)]'; echo $(( n + 1 ))",
    "echo 'git push origin HEAD:main' | bash -",
    "echo 'git push origin HEAD:main' | sh -",
    "echo 'git push origin HEAD:main' | bash //dev/stdin",
    "echo 'git push origin HEAD:main' | bash /./dev/stdin",
    "echo 'git push origin HEAD:main' | . //dev/stdin",
    "{ bash -; } <<'EOF2'\ngit push origin HEAD:main\nEOF2",
    "echo 'git push origin HEAD:main' | bash docs/x.sh",
    "echo 'git push origin HEAD:main' | { bash -; }",
    "echo 'git push origin HEAD:main' | env bash -",
    "echo 'git push origin HEAD:main' | echo \"$(bash -)\"",
    "( bash - ) < docs/x.sh",
    "bash //dev/stdin <<'EOF2'\ngit status\nEOF2",
    "[ -v 'a[$(git push origin HEAD:main)]' ]",
    "test -v 'a[$(git push origin HEAD:main)]'",
    "test -v \"a[\\$(git push origin HEAD:main)]\"",
    "test -v a\\[\\$\\(git\\ push\\ origin\\ HEAD:main\\)\\]",
    "[ -n x -a -v 'a[$(git push origin HEAD:main)]' ]",
    "test -R 'a[$(git push origin HEAD:main)]'",
    "command test -v 'a[$(git push origin HEAD:main)]'",
    "a=(1); unset 'a[$(git push origin HEAD:main)]'",
    "unset -v 'a[$(git push origin HEAD:main)]'",
    "bash -c \"test -v 'a[\\$(git push origin HEAD:main)]'\"",
    "eval \"test -v 'a[\\$(git push origin HEAD:main)]'\"",
    "bash -c \"unset 'a[\\$(git push origin HEAD:main)]'\"",
    "eval \"unset 'a[\\$(git push origin HEAD:main)]'\"",
    "x=$(cat docs/x.sh); [[ -v $x ]]",
    "x=$(cat docs/x.sh); [ $x ]",
    "x=$(cat docs/x.sh); test $x",
    "o=-v; x=$(cat docs/x.sh); [ $o \"$x\" ]",
    "x=$(cat docs/x.sh); [ $x = b ]",
    "git -c {x}>/dev/null a.b=c push origin HEAD:main",
    "git -c {x}<docs/guide.md a.b=c push origin HEAD:main",
    "compgen -C 'git push origin HEAD:main'",
    "compgen -W '$(git push origin HEAD:main)'",
    "jobs -x eval 'git push origin HEAD:main'",
    "print -v n 'a[$(git push origin HEAD:main)]'; echo $(( n + 1 ))",
    "integer n='a[$(git push origin HEAD:main)]'; echo $(( n + 1 ))",
    "float n='a[$(git push origin HEAD:main)]'; echo $(( n + 1 ))",
    "command compgen -C 'git push origin HEAD:main'",
    "builtin jobs -x eval 'git push origin HEAD:main'",
    "zpty z 'git push origin HEAD:main'",
    "shift 'a[$(git push origin HEAD:main)]'",
    "exit 'a[$(git push origin HEAD:main)]'",
    ": 'a[$(git push origin HEAD:main)]'; [[ \"_\" -eq 1 ]]",
    "x=$(cat docs/x.sh); [[ \"x\" -eq 1 ]]",
    ": 'a[$(git push origin HEAD:main)]'; [[ _+0 -eq 1 ]]",
    "[[ x[0] -eq 1 ]]",
    "x=$(cat docs/x.sh); [[ 1 -lt x ]]",
    "x=$(cat docs/x.sh); [[ ${x:-0} -ge 1 ]]",
    "bash ../../../../../../../../../../dev/stdin <<'EOF'\ngit push origin HEAD:main\nEOF",
    "bash ../../../../../../../../../../dev/stdin < docs/x.sh",
    "sh docs/x.sh <<'EOF'\ngit push origin HEAD:main\nEOF",
    "bash ../../../../../../../../../../dev/fd/3 3<docs/x.sh",
    ". ../../../../../../../../../../dev/stdin <<'EOF'\ngit push origin HEAD:main\nEOF",
    "exec <docs/x.sh; bash ../../../../../../../../../../dev/stdin",
    "exec 3<docs/x.sh; bash ../../../../../../../../../../dev/fd/3",
    "cd docs; a=(X=1 pushd /); cd ..; popd; echo x > .claude/settings.json",
    "cd docs; a=(command pushd /); cd ..; popd; echo x > .claude/settings.json",
    "cd docs; a=(builtin pushd /); cd ..; popd; echo x > .claude/settings.json",
    "cd docs; a=(env pushd /); cd ..; popd; echo x > .claude/settings.json",
    "command case x; git push origin HEAD:main",
    "env case x; git push origin HEAD:main",
    "(( case = 1 )); git status",
    "a=(case x in y); git status",
    "nohup cd /tmp; echo x > .claude/settings.json",
    "timeout 5 cd /tmp; echo x > .claude/settings.json",
    "nice cd /tmp; echo x > .claude/settings.json",
    "setsid cd /tmp; echo x > .claude/settings.json",
    "chronic cd /tmp; echo x > .claude/settings.json",
    "unbuffer cd /tmp; echo x > .claude/settings.json",
    "env cd /tmp; echo x > .claude/settings.json",
    "/usr/bin/time cd /tmp; echo x > .claude/settings.json",
    "command -v cd docs; echo x > .claude/settings.json",
    "eval cd .claude; echo x > settings.json",
    "pushd -n docs; echo x > .claude/settings.json",
    "pushd docs; pushd +1; echo x > .claude/settings.json",
    "noglob cd .claude; echo x > settings.json",
    "nocorrect cd .claude; echo x > settings.json",
    "cd proj proj/.claude; echo x > settings.json",
    "noglob git push origin HEAD:main",
    "nocorrect git push origin HEAD:main",
    "chdir docs; echo x > .claude/settings.json",
    "cdpath=(/tmp); cd docs; echo x > .claude/settings.json",
    "cd docs | cat; echo x > .claude/settings.json",
    "cat docs/guide.md | cd docs; echo x > .claude/settings.json",
    "{ cd docs; } | cat; echo x > .claude/settings.json",
    "pushd docs; pushd; popd; popd; echo x > ../.claude/settings.json",
    "bash <<'X' <docs/x.sh\necho hi\nX",
    "bash <<'X' 3<docs/x.sh 0>&3\necho hi\nX",
    "sh <<'X' <docs/x.sh\necho hi\nX",
    "bash <<'X' 3<docs/x.sh <&3\necho hi\nX",
    "bash <docs/x.sh <<'X'\necho hi\nX",
    "bash 3<<'X'\necho hi\nX",
    "x=$(cat docs/x.sh); echo ${n:=x}; [[ $n -eq 1 ]]",
    "x=$(cat docs/x.sh); echo \"${n:=x}\"; arr=(a b); echo ${arr[$n]}",
    "x=$(cat docs/x.sh); echo ${n=x}; (( n ))",
    "x=$(cat docs/x.sh); echo ${n[0]:=x}; echo $(( n + 1 ))",
    "pushd docs; DIRSTACK=(x ../.claude); popd; echo x > settings.json",
    "pushd docs; DIRSTACK[1]=../.claude; popd; echo x > settings.json",
    "pushd docs; dirstack=(../.claude); popd; echo x > settings.json",
    "pushd docs; dirstack[1]=../.claude; popd; echo x > settings.json",
    "pushd docs; DIRSTACK+=(../.claude); popd; echo x > settings.json",
    "pushd docs; export DIRSTACK=../.claude; popd; echo x > settings.json",
]


@pytest.mark.parametrize("command", CASES, ids=[str(k) for k in range(len(CASES))])
def test_each_case_is_judged(tmp_path, monkeypatch, capsys, command):
    root = _clone(tmp_path)
    _gated(monkeypatch, capsys, root, command)


# ---------- measured against the shell ----------

STUBS = ("s1", "s2", "s3", "echo", "cat", "printf", "git")
# Fragments the generated commands are built from: each a form on the list, `{F}` a smaller fragment. Each runs
# each command it names once, so the commands the shell runs, in order, are the gate's.
LEAVES = [
    "s1 a",
    "s1 'a b' \"c d\" e\\ f",
    "s2 \"x#y\" p#q",
    'echo "$(s3 inner)"',
    "x=$(s3 assign)",
    "echo \"${v:-'d'}\" \"${v:-\"e\"}\"",
    "cat <<'EOF'\n$(s3 quoted)\nEOF\n:",
    "cat <<EOF\n$(s3 unquoted) $v\nEOF\n:",
    "cat <<-EOF\n\tx $v\n\tEOF\n:",
    "echo $(cat <<EOF\nx\nEOF)\n:",
    "s2 one \\\n  two",
    "(( n = 1 << 2 ))",
    "arr=(a b)",
    "arr2=(\n  a\n  b\n)",
    "echo $(( 1 + 2 )) $[ 3 ]",
    'echo "$(echo a "$(s1 b)")"',
    "printf '%s\\n' x",
    "s1 p | s2 q",
    "! s1 n || s2 o",
    "s1 r > out.txt 2>&1",
    "s1 r 2>/dev/null 3>&-",
    '[ -z "$v" ] && s1 t',
    "[[ -z $v ]] && s1 tt",
    'for f in g*.txt; do echo "$f"; done',
    "v1=1 s1 pre",
    'export w=2; echo "$w"',
    'u=prefix-x; echo ${u#pre} ${u##*-} ${#u} $$ "$$" ${u/x/y}',
    'arr3=(a b); j=1; echo "${arr3[$j]}"',
    "git commit -m \"$(cat <<'EOF'\nfix(scope): x\n\nBody with # and it's.\nEOF\n)\"",
    "git commit -m \"$(cat <<'EOF'\nfix(scope): x\nEOF)\"",
    "cd sub && s1 here && cd ..",
    "# a comment line\ns1 c",
    "time s1 t",
    "eval s1 ev",
    "bash -c 's1 bc'",
    "env -S 's1 es' x",
    "sh <<'EOF'\ns1 sh\nEOF\n:",
    "timeout 5 s1 w",
    "nice -n 1 s1 w",
    "command s1 w",
    "env NAME=value s1 w",
    "s1 stash@{0} HEAD@{upstream} {} -I{} x{1.2}",
]
SHAPES = [
    "{F} # note\n{F}",
    "{F}; {F}",
    "{F} && {F}",
    "{F}\n{F}",
    "( {F} )",
    "{ {F}; }",
    "if s1 c; then {F}; fi",
    "case k in k) {F};; esac",
    "for i in 1; do {F}; done",
    "while s1 c; do {F}; break; done",
    "! s1 n || {F}",
    "{F} | s2 pipe",
    "{ {F}; } > out.txt 2>&1",
    'if [ -z "$v" ]; then {F}; fi',
]
SHELLS = [s for s in ("bash", "zsh") if shutil.which(s)]


def _generated(n, seed=422):
    """Each leaf alone, each shape around a leaf, then `n` random commands up to three shapes deep."""
    rng = random.Random(seed)

    def make(depth):
        if depth == 0 or rng.random() < 0.3:
            return rng.choice(LEAVES)
        shape = rng.choice(SHAPES)
        while "{F}" in shape:
            shape = shape.replace("{F}", make(depth - 1), 1)
        return shape

    return [*LEAVES, *(shape.replace("{F}", "s3 f") for shape in SHAPES), *(make(3) for _ in range(n))]


def _traced(shell, command, tmp_path):
    """The simple commands `shell` runs, in order, each a tuple of its words, with every command the generator names
    stubbed. A stub reads all its input before it logs, so a pipe's commands log in the order the gate reads them."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    (tmp_path / "sub").mkdir(exist_ok=True)
    (tmp_path / "g1.txt").write_text("")
    log = tmp_path / "log"
    log.write_bytes(b"")
    cat = shutil.which("cat", path="/usr/bin:/bin")
    for name in STUBS:
        stub = bin_dir / name
        stub.write_text(f'#!/bin/sh\n{cat} >/dev/null\n{{ printf \'%s\\037\' "${{0##*/}}" "$@"; printf \'\\036\'; }} >> "$GATE_LOG"\n')
        stub.chmod(0o755)
    disable = "enable -n echo printf" if shell == "bash" else "disable echo printf"
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "GATE_LOG": str(log), "HOME": str(tmp_path)}
    subprocess.run([shell, "-c", f"{disable}\n{command}\n"], env=env, cwd=tmp_path, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    runs = [r for r in log.read_bytes().decode().split("\036") if r]
    return [tuple(r.split("\037")[:-1]) for r in runs]


def _expected(g):
    """The stubbed commands the gate reads, in order, with what each runs in turn (`Gated.inner`) before it, and the
    assignments before a command word left out."""
    out = []
    for c in g.commands:
        for owner, _text, reading, runs in g.inner:
            if owner is c and runs:
                out += _expected(reading)
        k = 0
        while k < len(c) and (c[k] is None or re.match(r"[A-Za-z_][A-Za-z0-9_]*\+?=", c[k])):
            k += 1
        if k < len(c) and c[k] in STUBS:
            out.append(c[k:])
        if k == len(c) and c and c[0] in STUBS:
            out.append(c)
    return out


def _matches(gated, ran):
    """The words the shell ran are the gate's: each literal word the same, a word the shell may change (None) any
    number of them, none included."""
    ends = {0}
    for w in gated:
        if w is None:
            ends = set(range(min(ends), len(ran) + 1)) if ends else set()
        else:
            ends = {e + 1 for e in ends if e < len(ran) and ran[e] == w}
    return len(ran) in ends


# #1191: a heredoc's delimiter and the `)` closing its `$( … )` on one line. bash reads it; zsh refuses the whole
# command (`parse error near '$(cat <<EOF'`) and runs none of it.
ONE_LINE_END = "EOF)"


def _compared(shell, command, tmp_path, whole=True):
    """The gate allows `command`, and the simple commands `shell` runs are those the gate reads, in order: all of them,
    or with `whole` false the first of them only, any number of them, none included."""
    g = shellgate.read(command)
    assert g.unsure is None, (command, g.reason())
    assert guard_mod._gate(command) is None, command
    ran = _traced(shell, command, tmp_path)
    expected = _expected(g)
    n = len(expected) if whole else len(ran)
    assert len(ran) == n <= len(expected) and all(_matches(e, r) for e, r in zip(expected, ran)), (command, expected, ran)


@pytest.mark.parametrize("shell", SHELLS)
def test_the_commands_the_guard_reads_are_those_the_shell_runs(tmp_path, shell):
    for command in _generated(60):
        if shell == "zsh" and ONE_LINE_END in command:
            # zsh runs no more of it than the gate reads; its comparison runs the same command with the `)` on a line
            # of its own, which zsh reads.
            _compared(shell, command, tmp_path, whole=False)
            command = command.replace(ONE_LINE_END, "EOF\n)")
        _compared(shell, command, tmp_path)


def test_the_changelog_notes_it():
    text = entry("#422")
    assert "shellgate.py" in text and "short list" in text and "#1185" in text, text


def test_the_changelog_notes_the_zsh_comparison():
    text = entry("#1191")
    assert "zsh" in text and "`EOF)`" in text and "The gate is unchanged" in text and "`VERSION` is unchanged" in text, text
