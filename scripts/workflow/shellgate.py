"""The gate in front of the guard's shell reader (#422).

The guard reads a Bash command with its own lexer (`guard._lex`). Each way it
misread a command so that a later command was hidden from every rule was a
form the lexer believed it read correctly. So the gate turns the rule around:
a command is read whole, from start to end, by a strict reader of its own that
knows only a short list of forms, each read here exactly as bash and zsh read
it. Anything it can't place is unsure, and `read` says which form it was and a
plainer way to write it. What it places, it gives back as the simple commands
the shell runs (`Gated.commands`), so the guard can check that its lexer split
the command the same way: two readers that must agree.

The forms, and their limits (anything outside them is unsure):
- words of plain characters, single-quoted text of any content, and
  double-quoted text; backslash escapes (never a backslash-newline inside a
  word); a backslash-newline only between words; braces holding no comma,
  `..`, brace, quote or expansion, which neither shell expands (`stash@{0}`,
  `{}`), never in the command word nor right before `<` or `>`;
- pipes, `&&`, `||`, `;`, line breaks, and the redirects `>`, `>>`, `<`,
  `N>&M` and `N>&-` (a literal target), and heredocs;
- `( … )`, `{ …; }`, `if`, `for … in`, `for (( … ))`, `while`, `case … esac`
  with at least one arm (never inside a `$( … )`), `[[ … ]]` without `<`, `>`,
  `=~`, `( … )`, `&&` or `||`, `(( … ))`, `! …` and `time …`;
- `$NAME`, `${NAME}`, `${#NAME}`, the special parameters `$# $$ $? $@ $* $! $0`
  to `$9`, `${NAME[sub]}`, and `${NAME op word}` with `op` one of `:- - :+ + :? ?
  # ## % %% / // /# /%` and a word of plain characters and quotes,
  never a blank, `$`, brace, bracket, parenthesis or `<`;
- `$( … )` whose text passes the gate on its own, `$(( … ))`, `$[ … ]` and
  `(( … ))` holding names (never `$NAME`), numbers, blanks and operators
  only, a `*` or `?` with a blank on each side;
- `NAME=value`, `NAME[sub]=value`, `export NAME=value`, and arrays
  `NAME=( … )`, one line or several, with no comment inside;
- `cd`, `pushd` and `popd` as a whole command of their own, never behind a
  wrapper, in a pipeline or in text read again, with no option and at most
  one directory (`pushd` with one, `popd` with none);
- a comment after a blank, at a line's start or right after `$(`.

What may change a word (a glob, a brace list, `$…`, a leading `~`): the
command word, and every word of a command not on `SHORT_LIST`, is literal,
except the kit's commit form (`"$(cat <<'EOF' … EOF⏎)"`, fixed text) and a
standalone `NAME=$( … )`. `xargs`, `find -exec … {}`, the commands that set
variables some other way, or change how later text is read, and every builtin
of the shell but the few the gate follows (`_FOLLOWED_BUILTINS`) are unsure. A
word the shell reads a second time (`eval`, `bash -c`, `sh -c`, `env -S`) is
literal and passes the gate itself. A variable's value never holds an
unexpanded `$(`, `${`, `$[` or backtick, and a name used in arithmetic, a
subscript or a `[[ … -eq … ]]` operand is set in the command only from a
number or arithmetic, or never, and is never one the shell sets from text
(`_SHELL_SET`); such an operand is a number or `$NAME`.
"""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field

# Commands with no option that runs a program or reads text as code: their arguments may hold words the shell changes.
SHORT_LIST = frozenset(
    {"ls", "cat", "head", "tail", "wc", "grep", "diff", "cmp", "stat", "du", "file", "echo", "printf", "mkdir", "touch", "rm", "cp", "mv", "[", "test", "pytest"}
)
# Commands that build a command from data, set variables in ways the gate doesn't follow, or change how later text
# is read, and wrappers whose command the gate doesn't follow.
_UNSURE_COMMANDS = {
    "xargs": "`xargs`, which builds a command from its input",
    "parallel": "`parallel`, which builds a command from its input",
    "read": "`read`, which sets a variable from its input",
    "mapfile": "`mapfile`, which sets a variable from its input",
    "readarray": "`readarray`, which sets a variable from its input",
    "getopts": "`getopts`, which sets variables from its words",
    "declare": "`declare`, which sets variables the gate doesn't follow",
    "typeset": "`typeset`, which sets variables the gate doesn't follow",
    "local": "`local`, which sets variables the gate doesn't follow",
    "readonly": "`readonly`, which sets variables the gate doesn't follow",
    "let": "`let`, which reads its words as arithmetic",
    "alias": "`alias`, which changes what a later word runs",
    "shopt": "`shopt`, which changes how the shell reads later text",
    "trap": "`trap`, which runs its text later",
    "function": "a function definition",
    "coproc": "`coproc`",
    "select": "`select`",
    "until": "`until`",
    "enable": "`enable`",
    "sudo": "`sudo`",
    "doas": "`doas`",
    "flock": "`flock`, which runs its command as the gate doesn't follow",
    "watch": "`watch`, which runs its words as a shell command",
    "script": "`script`, which runs its command as the gate doesn't follow",
    "su": "`su`, which runs its command as the gate doesn't follow",
    "runuser": "`runuser`, which runs its command as the gate doesn't follow",
    "fish": "`fish`",
    "busybox": "`busybox`",
    "hash": "`hash`, which changes what a later command word runs",
    "-": "`-`, which zsh runs as a precommand",
    "repeat": "zsh's `repeat`",
    "foreach": "zsh's `foreach`",
    "setopt": "zsh's `setopt`, which changes how the shell reads later text",
    "unsetopt": "zsh's `unsetopt`, which changes how the shell reads later text",
    "emulate": "zsh's `emulate`, which changes how the shell reads later text",
    "zmodload": "zsh's `zmodload`",
    "autoload": "zsh's `autoload`",
}
# Variables that change how the shell itself runs, reads or moves: never set in a command the gate allows.
_SHELL_STATE = frozenset({"BASH_ENV", "ENV", "SHELLOPTS", "BASHOPTS", "CDPATH", "cdpath", "OLDPWD", "PS4", "PROMPT_COMMAND", "BASH_XTRACEFD", "DIRSTACK", "dirstack"})
# … and these, set for the rest of the command, or for `cd` or a shell (as a prefix, `HOME=x git …`, they reach
# only that program, after the shell has read its words).
_SHELL_LATER = frozenset({"GLOBIGNORE", "IFS", "HOME", "PATH", "FPATH", "ZDOTDIR"})
# Variables the shell itself sets from text (a command's last word, an option's value, a line read, a match, the
# command being run): never read in arithmetic, a subscript or a `[[ … -eq … ]]` operand.
_SHELL_SET = frozenset(
    {"_", "OPTARG", "OPTIND", "REPLY", "MAPFILE", "BASH_REMATCH", "BASH_COMMAND", "BASH_EXECUTION_STRING", "BASH_ARGV",
     "BASH_ARGV0", "BASH_SOURCE", "FUNCNAME", "COPROC", "PWD", "OLDPWD", "READLINE_LINE", "COMP_LINE", "COMP_WORDS",
     "MATCH", "match", "reply", "argv", "TRY_BLOCK_ERROR"}
)
# The words that move the shell: one list, the guard's too (`guard._CHANGES_DIR`).
MOVERS = frozenset({"cd", "pushd", "popd", "chdir"})
# bash's builtins, and those that change nothing in the shell (its directory, variables, options, what words run):
# one list, the guard's too (`guard._BUILTINS`).
BUILTINS = frozenset({
    # zsh's too, where its precommand modifiers (`noglob cd …`) and option or variable builtins change the shell.
    "noglob", "nocorrect", "-", "setopt", "unsetopt", "emulate", "zmodload", "autoload", "functions", "integer", "float",
    "print", "chdir", "bindkey", "zstyle", "vared", "pushln", "rehash", "unhash", "zle", "zparseopts", "sched",
    "getln", "zformat", "zregexparse", "strftime", "zstat", "sysread", "disable", "unfunction",
    ".", ":", "[", "alias", "bg", "bind", "break", "builtin", "caller", "cd", "command", "compgen", "complete", "compopt",
    "continue", "declare", "dirs", "disown", "echo", "enable", "eval", "exec", "exit", "export", "false", "fc", "fg",
    "getopts", "hash", "help", "history", "jobs", "kill", "let", "local", "logout", "mapfile", "popd", "printf", "pushd",
    "pwd", "read", "readarray", "readonly", "return", "set", "shift", "shopt", "source", "suspend", "test", "times",
    "trap", "true", "type", "typeset", "ulimit", "umask", "unalias", "unset", "wait", "[[",
})  # fmt: skip
# zsh's other builtins, and those of its modules that load when first named (`zpty`, `zsystem`).
_ZSH_BUILTINS = frozenset({
    "bye", "r", "log", "private", "nameref", "limit", "unlimit", "ttyctl", "whence", "where", "which", "zcompile",
    "cap", "getcap", "setcap", "clone", "echotc", "echoti", "zcurses", "zftp", "zprof", "zpty", "zselect", "zsocket",
    "ztcp", "zsystem", "syserror", "sysopen", "sysseek", "syswrite", "ztie", "zuntie", "zgdbmpath", "pcre_compile",
    "pcre_match", "pcre_study", "zgetattr", "zsetattr", "zdelattr", "zlistattr", "example", "compadd", "compset",
    "compcall", "compctl", "compdescribe", "compfiles", "compgroups", "compquote", "comptags", "comptry", "compvalues",
    "comparguments", "zf_chgrp", "zf_chmod", "zf_chown", "zf_ln", "zf_mkdir", "zf_mv", "zf_rm", "zf_rmdir", "zf_sync",
})  # fmt: skip
# The builtins the gate follows: any other bash or zsh builtin is unsure. Those in `_NUMBER_ONLY` take only a number.
_NUMBER_ONLY = frozenset({"shift", "exit", "return", "break", "continue"})
_FOLLOWED_BUILTINS = MOVERS | _NUMBER_ONLY | {
    "echo", "printf", "test", "[", "true", "false", ":", "pwd", "export", "set", "unset", "eval", ".", "source",
    "command", "builtin", "exec", "type", "which", "wait", "kill", "umask", "times",
}  # fmt: skip
_SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ksh", "mksh", "ash"})
# Wrappers the gate follows: the options taking the next word, the flags, and the words before the command.
_WRAPPERS: dict[str, tuple[frozenset, frozenset, int]] = {
    "nohup": (frozenset(), frozenset(), 0),
    "nice": (frozenset({"-n"}), frozenset(), 0),
    "timeout": (frozenset({"-s", "-k"}), frozenset({"--preserve-status", "--foreground", "-v", "--verbose"}), 1),
    "command": (frozenset(), frozenset({"-p", "-v", "-V"}), 0),
    "builtin": (frozenset(), frozenset(), 0),
    "exec": (frozenset({"-a"}), frozenset({"-c", "-l"}), 0),
    "setsid": (frozenset(), frozenset({"-w", "-f", "-c"}), 0),
    "chronic": (frozenset(), frozenset(), 0),
    "unbuffer": (frozenset(), frozenset(), 0),
    "stdbuf": (frozenset({"-i", "-o", "-e"}), frozenset(), 0),
    "ionice": (frozenset({"-c", "-n"}), frozenset({"-t"}), 0),
}
_RESERVED = frozenset({"if", "then", "elif", "else", "fi", "for", "while", "do", "done", "case", "esac", "in", "{", "}", "!", "[[", "]]", "time", "function", "until", "select", "coproc"})
_PARAM_OPS = (":-", ":+", ":?", "##", "%%", "//", "/#", "/%", "-", "+", "?", "#", "%", "/")
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_PLAIN = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_./,:=+@%^!-]#~")
_OPWORD = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_./,:=+@%^*?#!-")
_ARITH = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_ \t+-*/%<>=!&|^~?:,()")
_ENV_S = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_./,:=+@%^- ")
_WORD_END = frozenset(" \t\n;&|()<>")
_MAX_DEPTH = 40
# Braces bash and zsh leave as they are: no comma, no `..`, no other brace, quote or expansion inside.
_LITERAL_BRACES = re.compile(r"\{(?:[A-Za-z0-9_+:-]|\.(?!\.))*\}")
_COMMIT_START = re.compile(r"\"\$\(cat <<(-?)(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2\n")


class Unsure(Exception):
    """A form the gate can't place: `form` names it, `plainer` says how to write it instead."""

    def __init__(self, form: str, plainer: str):
        super().__init__(form)
        self.form = form
        self.plainer = plainer


@dataclass
class Gated:
    """What `read` gives: `unsure` (the form it couldn't place, or None), and
    the simple commands the shell runs, in the order the guard's lexer puts
    them: each a tuple of its words, each word its text as the shell builds
    it, or None for a word the shell may change. `inner` holds what a command
    runs in turn: `(command, text, reading, runs)`, the command one of
    `commands` (the same object), `text` the text it reads again (`eval`,
    `bash -c`, `env -S`, a heredoc fed to a shell) or None for the command a
    wrapper runs, `reading` its own `Gated`, and `runs` whether the shell runs
    that reading as it is (`env -S`'s split text is run with the words after
    it, given apart). `regions` are the parts holding no command, and `cases`
    which of them are a `case`'s header (`case WORD in`), by index."""

    unsure: Unsure | None = None
    commands: list[tuple] = field(default_factory=list)
    inner: list[tuple] = field(default_factory=list)
    # The text of each part that holds no command (arithmetic, a `for` or `case` header, a case pattern, `[[ … ]]`, an
    # array), whose words the guard's lexer may read as commands of their own.
    regions: list[str] = field(default_factory=list)
    cases: list[int] = field(default_factory=list)

    def reason(self) -> str:
        u = self.unsure
        if u is None:
            return ""
        return (
            f"the guard can't be sure how the shell reads this command: it can't place {u.form} among the forms it reads "
            f"exactly. {u.plainer}"
        )


@dataclass
class _W:
    """A word: its text as the shell builds it (`value`, None when the shell may change it), the text of its quoted
    and escaped parts with every expansion as `\\0` (`static`), whether it is the commit form, and the names it
    reads."""

    value: str | None
    static: str
    names: list[str]
    commit_form: bool = False
    bare: bool = False  # unquoted plain characters only
    raw: str = ""
    arith_only: bool = False  # nothing but one `$(( … ))` or `$[ … ]`
    splits: bool = False  # the shell may make it more words, or none: an unquoted expansion, glob or brace, or `"$@"`


@dataclass
class _Heredoc:
    delim: str
    quoted: bool
    strip: bool  # `<<-`
    nest: int  # the nesting of the line it is on: its body is read at a line break there
    short: bool = False  # it feeds a command on the short list: an unquoted body may hold expansions
    code: bool = False  # it feeds a shell, which runs it
    owner: tuple | None = None  # the command it feeds


# The options whose value the kit's commit form may be (`git commit`'s message, `gh`'s body and title), and the flags
# taking no value that may come right before one: anything else there may take the option as its own value.
_MESSAGE_OPTIONS = {"git": re.compile(r"-m|--message|-[anqsv]+m"), "gh": re.compile(r"--body|-b|--title|-t")}
_FLAGS = {
    "git": re.compile(r"-[anqsv]+|--all|--quiet|--signoff|--no-verify|--verbose|--allow-empty"),
    "gh": re.compile(r"--squash|--merge|--rebase|--delete-branch|-d|--draft|--fill|--auto"),
}


def _message_value(name: str, words: list["_W"], k: int) -> bool:
    """The commit form at `words[k]` is the value of a message, body or title option: `git commit`'s `-m` (`-am`)
    or `--message`, `gh`'s `--body`, `-b`, `--title` or `-t`, never after `--`, right after the command's own words,
    a value, or a flag taking none."""
    values = [w.value for w in words]
    if k < 2 or "--" in values[:k] or name == "git" and values[1] != "commit":
        return False
    opt, before = words[k - 1], words[k - 2]
    if opt.value is None or not _MESSAGE_OPTIONS[name].fullmatch(opt.value):
        return False
    if before.commit_form:
        return True
    return before.value is not None and (not before.value.startswith("-") or bool(_FLAGS[name].fullmatch(before.value)))


def mover_unsure(where: str) -> Unsure:
    return Unsure(f"`cd`, `pushd`, `popd` or `chdir` {where}", "Change directory with `cd DIR` as a command of its own: `cd DIR && …`.")


def _plain_word(form: str) -> Unsure:
    return Unsure(form, "Write the word literally, with the value itself in place of the variable, glob or brace list.")


def _system_path(path: str) -> bool:
    """`path`, normalised (`/./dev`, and a leading `//`, folded), is under `/dev` or `/proc`, where a script may be the
    shell's own input."""
    p = posixpath.normpath(path)
    if p.startswith("//"):
        p = "/" + p.lstrip("/")
    return p in ("/dev", "/proc") or p.startswith(("/dev/", "/proc/"))


# An operand of `[[ … -eq … ]]` and the like: a number, `$NAME` or `${NAME}`, quoted or not, or a special parameter
# the shell sets to a number.
_ARITH_OPERAND = re.compile(r'-?[0-9]+|(?P<q>"?)\$(?:[A-Za-z_][A-Za-z0-9_]*|\{[A-Za-z_][A-Za-z0-9_]*\}|[#?$!])(?P=q)')
# `[`'s and `test`'s operators: one taking one operand, and one taking two.
_UNARY = frozenset("! -a -b -c -d -e -f -g -h -k -n -p -r -s -t -u -w -x -z -G -L -N -O -S".split())
_BINARY = frozenset("= == != < > -eq -ne -lt -le -gt -ge -nt -ot -ef".split())


def _test_v() -> Unsure:
    return Unsure("`-v` or `-R` in a test, which reads its operand again as a subscript", "Test the variable with `[ -n \"${NAME+x}\" ]`.")


def _test(values: list, splits: list) -> None:
    """`[`'s and `test`'s words: never `-v` or `-R`; and a word the shell may change only as an operand whose place a
    literal operator fixes (`[ "$x" ]`, `[ -n "$x" ]`, `[ "$a" = "$b" ]`), never one the shell may split."""
    args, sp = values[1:], splits[1:]
    if values[0].rsplit("/", 1)[-1] == "[" and args and args[-1] == "]":
        args, sp = args[:-1], sp[:-1]
    if any(a in ("-v", "-R") for a in args):
        raise _test_v()
    if all(a is not None for a in args):
        return
    if any(sp):
        raise Unsure("a word the shell may split in a test", 'Quote the variable in the test: `"$x"`.')
    n = len(args)
    if not (n == 1 or n == 2 and args[0] in _UNARY or n == 3 and args[1] in _BINARY):
        raise Unsure("a test whose operator the shell may change", 'Write the test\'s operator literally, with one quoted variable on each side: `[ -n "$x" ]`, `[ "$a" = "$b" ]`.')


def _printf(values: list) -> None:
    """`printf`'s words, behind a wrapper too: never an option (`-v`, which sets a variable), nor a format the shell
    may change."""
    rest = values[1:]
    if rest and rest[0] == "-v":
        raise Unsure("`printf -v`, which sets a variable", "Set the variable with `NAME=$(printf …)`.")
    if rest and rest[0] == "--":
        rest = rest[1:]
    if not rest or rest[0] is None or rest[0].startswith("-"):
        raise _plain_word("`printf` with an option or a format the shell may change")


class _Reader:
    def __init__(self, s: str, depth: int = 0, in_subst: bool = False):
        self.s = s
        self.i = 0
        self.n = len(s)
        self.in_subst = in_subst
        self.cmds: list[tuple] = []
        self.line_cmd = 0  # where the last simple command on this line was put: a heredoc's substitutions go before it
        self.pending: list[_Heredoc] = []
        self.nest = depth
        self.start = 0  # where this text starts: a `#` there starts a comment
        self.kinds: dict[str, str] = {}  # name -> "num" or "text": how the command sets it
        self.piped = 0  # how many pipes feed the command being read: its input may be another command's output
        self.inner: list[tuple] = []  # `Gated.inner`
        self.regions: list[str] = []  # `Gated.regions`
        self.cases: list[int] = []  # `Gated.cases`
        self.waiting: list[tuple] = []  # what the command being read runs in turn, until it is put in `cmds`
        self.arith_names: set[str] = set()
        self.movers = 0  # how many commands that move the shell were read
        self.again_text = False  # text the shell reads a second time
        self.fd0: list[str] = []  # the redirects that may give the simple command being read its input: a heredoc's is "heredoc"

    # ---------- characters ----------

    def at(self, k: int = 0) -> str:
        j = self.i + k
        return self.s[j] if j < self.n else ""

    def starts(self, t: str) -> bool:
        return self.s.startswith(t, self.i) and self.i + len(t) <= self.n

    def eof(self) -> bool:
        return self.i >= self.n

    def blank(self) -> None:
        while self.i < self.n:
            c = self.s[self.i]
            if c in " \t":
                self.i += 1
            elif self.starts("\\\n"):
                if self.pending:
                    raise Unsure("a backslash-newline on a heredoc's line", "Write the heredoc's line on one line.")
                self.i += 2
            else:
                return

    def comment_place(self) -> bool:
        """A `#` at self.i starts a comment: at the text's start (a `$(`'s too), after a blank, or after a line break
        that isn't a backslash-newline."""
        if self.i == self.start:
            return True
        prev = self.s[self.i - 1]
        if prev in " \t":
            return True
        if prev != "\n":
            return False
        k = self.i - 2
        while k >= self.start and self.s[k] == "\\":
            k -= 1
        return (self.i - 2 - k) % 2 == 0

    def comment(self) -> bool:
        if self.at() != "#":
            return False
        if not self.comment_place():
            raise Unsure("a `#` right after an operator or a backslash-newline", "Put a blank before a comment, at the end of a line.")
        j = self.s.find("\n", self.i)
        self.i = self.n if j < 0 or j > self.n else j
        return True

    def newline(self) -> None:
        """The line break at self.i, a separator: then the bodies of the heredocs pending."""
        self.i += 1
        if self.pending:
            if any(p.nest != self.nest for p in self.pending):
                raise Unsure("a line break inside a construct on a heredoc's line", "Close every quote, group and expansion on the heredoc's own line.")
            self.bodies()

    def gaps(self) -> None:
        """Blanks, comments and line breaks between commands."""
        while True:
            self.blank()
            if self.comment():
                continue
            if self.at() == "\n":
                self.newline()
                continue
            return

    # ---------- heredocs ----------

    def bodies(self) -> None:
        pend, self.pending = self.pending, []
        for hd in pend:
            delim, strip = hd.delim, hd.strip
            start = self.i
            while True:
                if self.i >= self.n:
                    raise Unsure(f"a heredoc with no line `{delim}` to end it", f"End the heredoc with a line holding only `{delim}`.")
                e = self.s.find("\n", self.i)
                e = self.n if e < 0 or e > self.n else e
                line = self.s[self.i : e]
                bare = line.lstrip("\t") if strip else line
                if bare == delim:
                    body_end = self.i
                    self.i = e + 1 if e < self.n else self.n
                    break
                if self.in_subst and bare.startswith(delim) and bare[len(delim) :] == ")" and len(pend) == 1:
                    body_end = self.i
                    self.i += len(line) - len(bare) + len(delim)
                    break
                if line.endswith("\\"):
                    raise Unsure("a heredoc line ending in a backslash", "Leave the backslash off the end of the heredoc's lines.")
                self.i = e + 1
                if e >= self.n:
                    raise Unsure(f"a heredoc with no line `{delim}` to end it", f"End the heredoc with a line holding only `{delim}`.")
            if hd.code:
                if not hd.quoted and re.search(r"[$`\\]", self.s[start:body_end]):
                    raise Unsure("an unquoted heredoc fed to a shell", "Quote the heredoc's delimiter (`<<'EOF'`).")
                self.again(self.s[start:body_end], "the shell fed the heredoc", owner=hd.owner)
            elif not hd.quoted:
                self.body_expansions(start, body_end, hd.short)

    def body_expansions(self, start: int, end: int, here: bool) -> None:
        """An unquoted heredoc's body: the shell expands `$…` and `$( … )` in it."""
        saved_i, saved_n = self.i, self.n
        self.i, self.n = start, end
        names: list[str] = []
        try:
            while self.i < self.n:
                c = self.s[self.i]
                if c == "\\":
                    nx = self.at(1)
                    if nx == "\n" or nx == "":
                        raise Unsure("a backslash-newline in a heredoc", "Leave the backslash off the end of the heredoc's lines.")
                    self.i += 2
                    continue
                if c == "`":
                    raise Unsure("a backtick substitution", "Use `$( … )`.")
                if c == "$":
                    if not here:
                        raise Unsure("an expansion in a heredoc fed to a command not on the gate's short list", "Quote the heredoc's delimiter (`<<'EOF'`), so its body is fixed text.")
                    mark = len(self.cmds)
                    self.dollar(names, quoted=True, body=True)
                    # the guard's lexer puts a heredoc's substitutions before the line's last command
                    new = self.cmds[mark:]
                    del self.cmds[mark:]
                    self.cmds[self.line_cmd : self.line_cmd] = new
                    self.line_cmd += len(new)
                    continue
                self.i += 1
        finally:
            self.i, self.n = saved_i, saved_n
        self.arith_check_names(names, reads=True)

    def heredoc(self, strip: bool) -> None:
        self.blank()
        j = self.i
        quoted = False
        if self.at() == "'":
            k = self.s.find("'", j + 1)
            if k < 0 or k >= self.n:
                raise Unsure("an unclosed quote", "Close the quote.")
            delim = self.s[j + 1 : k]
            quoted = True
            self.i = k + 1
        elif self.at() == '"':
            k = self.s.find('"', j + 1)
            if k < 0 or k >= self.n:
                raise Unsure("an unclosed quote", "Close the quote.")
            delim = self.s[j + 1 : k]
            quoted = True
            self.i = k + 1
        else:
            m = _NAME.match(self.s, j)
            delim = m.group(0) if m and m.end() <= self.n else ""
            self.i = j + len(delim)
        if not re.fullmatch(r"[A-Za-z0-9_]+", delim or "") or (self.at() and self.at() not in _WORD_END):
            raise Unsure("a heredoc delimiter that isn't a plain word", "Write the delimiter as a plain word, `EOF` or `'EOF'`.")
        self.pending.append(_Heredoc(delim, quoted, strip, self.nest))

    # ---------- the grammar ----------

    def deeper(self) -> None:
        self.nest += 1
        if self.nest > _MAX_DEPTH:
            raise Unsure(f"nesting deeper than {_MAX_DEPTH} levels", "Split the command into simpler ones.")

    def reserved(self) -> str | None:
        """The reserved word at self.i, if one is there as a whole word."""
        m = re.compile(r"\[\[|]]|[{}!]|[a-z]+").match(self.s, self.i)
        if not m or m.end() > self.n:
            return None
        w = m.group(0)
        if w not in _RESERVED:
            return None
        nxt = self.s[m.end()] if m.end() < self.n else ""
        if nxt and nxt not in _WORD_END:
            return None
        return w

    def program(self, stop: str = "") -> None:
        self.gaps()
        self.list_(stops=frozenset(), until=stop)
        self.gaps()
        if stop:
            if self.at() != stop:
                raise Unsure("an unclosed `$(`", "Close the substitution.")
            return
        if not self.eof():
            raise Unsure(f"`{self.at()}` where a command should start", "Write the command more simply.")
        if self.pending:
            raise Unsure("a heredoc with no body", "End the heredoc's line with a line break, then its body.")

    def list_(self, stops: frozenset, until: str = "", arms: bool = False) -> int:
        """Commands separated by `;` and line breaks, to a reserved word in `stops`, a `)` or `}` that closes, `;;`
        in a case arm, or the end."""
        count = 0
        while True:
            self.gaps()
            if self.eof():
                return count
            c = self.at()
            if c == ")" or (until and c == until):
                return count
            r = self.reserved()
            if r in stops:
                return count
            if self.starts(";;"):
                if arms:
                    return count
                raise Unsure("`;;` outside a case arm", "Write the `case` with its arms on their own.")
            self.and_or()
            count += 1
            self.blank()
            self.comment()
            if self.starts(";;"):
                if arms:
                    return count
                raise Unsure("`;;` outside a case arm", "Write the `case` with its arms on their own.")
            if self.starts(";&") or self.starts(";;&"):
                raise Unsure("a case arm ending `;&`", "End each arm with `;;`.")
            if self.at() == ";":
                self.i += 1
                continue
            if self.at() == "\n":
                self.newline()
                continue
            if self.starts("&>"):
                raise Unsure("`&>` or `&>>` (both outputs to one file)", "Write `>file 2>&1`, or `>>file 2>&1` to add to the file.")
            if self.at() == "&":
                raise Unsure("`&` (running a command in the background)", "Run it in the foreground, or with the tool's own way to run in the background.")
            return count

    def and_or(self) -> None:
        self.pipeline()
        while True:
            self.blank()
            if self.starts("&&") or self.starts("||"):
                self.i += 2
                self.gaps()
                self.pipeline()
                continue
            return

    def pipeline(self) -> None:
        self.blank()
        movers = self.movers
        r = self.reserved()
        if r in ("!", "time"):
            self.i += len(r)
            if self.at() not in (" ", "\t"):
                raise Unsure(f"`{r}` glued to what follows", f"Put a blank after `{r}`.")
            self.blank()
            if self.at() == "-":
                raise Unsure(f"`{r}` with an option", f"Leave the option off `{r}`.")
        self.command()
        while True:
            self.blank()
            if self.starts("|&"):
                raise Unsure("`|&`", "Write `2>&1 |`.")
            if self.at() == "|" and not self.starts("||"):
                if self.movers != movers:
                    raise mover_unsure("in a pipeline")
                self.i += 1
                self.gaps()
                self.piped += 1
                self.command()
                self.piped -= 1
                continue
            return

    def command(self) -> None:
        self.blank()
        r = self.reserved()
        if self.starts("(("):
            self.arith_command()
        elif self.at() == "(":
            self.i += 1
            self.deeper()
            movers = self.movers  # a `cd` inside a `( … )` subshell never moves the calling shell
            self.list_(frozenset())
            self.movers = movers
            self.gaps()
            if self.at() != ")":
                raise Unsure("an unclosed `(`", "Close the group.")
            self.i += 1
            self.nest -= 1
        elif r == "{":
            self.i += 1
            self.deeper()
            if self.list_(frozenset({"}"})) == 0:
                raise Unsure("an empty `{ }` group", "Leave the group out.")
            if self.reserved() != "}":
                raise Unsure("an unclosed `{`", "Close the group with `; }`.")
            self.i += 1
            self.nest -= 1
        elif r == "if":
            self.if_()
        elif r == "for":
            self.for_()
        elif r == "while":
            self.while_()
        elif r == "case":
            self.case_()
        elif r == "[[":
            self.test_()
        elif r is not None and r not in ("}",):
            raise Unsure(f"`{r}` where a command should start", "Write the command more simply.")
        elif r == "}":
            raise Unsure("`}` where a command should start", "Write the command more simply.")
        else:
            self.simple()
            return
        self.redirects_after()

    def redirects_after(self) -> None:
        """The redirects after a group, loop or block: never its input, which a shell inside may read as commands."""
        while True:
            self.blank()
            if re.compile(r"[0-9]*<").match(self.s, self.i):
                raise Unsure("an input redirect (`<` or `<<`) on a group, loop or block", "Give the input to the command inside that reads it.")
            if not self.redirect():
                return

    def keyword(self, w: str) -> None:
        self.gaps()
        if self.reserved() != w:
            raise Unsure(f"a block without its `{w}`", f"Write the block with its `{w}`.")
        self.i += len(w)
        if w in ("then", "do", "else", "in") and self.at() not in (" ", "\t", "\n"):
            raise Unsure(f"`{w}` glued to what follows", f"Put a blank after `{w}`.")

    def body(self, stops: frozenset) -> None:
        if self.list_(stops) == 0:
            raise Unsure("an empty block", "Give the block a command.")

    def if_(self) -> None:
        self.i += 2
        self.need_blank("if")
        self.deeper()
        self.body(frozenset({"then"}))
        self.keyword("then")
        self.body(frozenset({"elif", "else", "fi"}))
        while True:
            self.gaps()
            r = self.reserved()
            if r == "elif":
                self.i += 4
                self.body(frozenset({"then"}))
                self.keyword("then")
                self.body(frozenset({"elif", "else", "fi"}))
                continue
            if r == "else":
                self.keyword("else")
                self.body(frozenset({"fi"}))
            self.keyword("fi")
            break
        self.nest -= 1

    def need_blank(self, w: str) -> None:
        if w in ("if", "while") and self.starts("(("):
            return  # `if((…))`: bash ends the word and reads arithmetic
        if self.at() not in (" ", "\t"):
            raise Unsure(f"`{w}` glued to what follows", f"Put a blank after `{w}`.")

    def while_(self) -> None:
        self.i += 5
        self.need_blank("while")
        self.deeper()
        self.body(frozenset({"do"}))
        self.keyword("do")
        self.body(frozenset({"done"}))
        self.keyword("done")
        self.nest -= 1

    def for_(self) -> None:
        start = self.i
        self.i += 3
        self.need_blank("for")
        self.blank()
        self.deeper()
        if self.starts("(("):
            self.i += 2
            self.arith(end="))", parts=3)
        else:
            m = _NAME.match(self.s, self.i)
            if not m or m.end() > self.n or (m.end() < self.n and self.s[m.end()] not in " \t"):
                raise Unsure("a `for` loop without a plain name", "Write `for NAME in …; do …; done`.")
            name = m.group(0)
            self.i = m.end()
            self.blank()
            if self.reserved() != "in":
                raise Unsure("a `for` loop without `in`", "Write `for NAME in …; do …; done`.")
            self.i += 2
            words: list[_W] = []
            while True:
                self.blank()
                if self.at() in (";", "\n") or self.eof():
                    break
                if self.at() == "#":
                    raise Unsure("a comment in a loop's word list", "Put the comment on its own line.")
                words.append(self.word())
            kind = "num" if words and all(w.value is not None and re.fullmatch(r"-?[0-9]+", w.value) for w in words) else "text"
            self.set_kind(name, kind)
            self.check_values(words)
        self.regions.append(self.s[start : self.i])
        self.blank()
        if self.at() == ";":
            self.i += 1
        self.keyword("do")
        self.body(frozenset({"done"}))
        self.keyword("done")
        self.nest -= 1

    def case_(self) -> None:
        if self.in_subst:
            raise Unsure("a `case` inside `$( … )`", "Run the `case` on its own, outside the substitution.")
        start = self.i
        self.i += 4
        self.need_blank("case")
        self.blank()
        self.deeper()
        w = self.word()
        self.check_values([w])
        self.blank()
        if self.reserved() != "in":
            raise Unsure("a `case` without `in`", "Write `case WORD in PATTERN) …;; esac`.")
        self.i += 2
        self.cases.append(len(self.regions))
        self.regions.append(self.s[start : self.i])
        arms = 0
        while True:
            self.gaps()
            if self.reserved() == "esac":
                if not arms:
                    raise Unsure("a `case` with no arm", "Give the `case` an arm, or leave it out.")
                self.i += 4
                break
            start = self.i
            if self.at() == "(":
                self.i += 1
            while True:
                self.blank()
                self.pattern()
                self.blank()
                if self.at() == "|":
                    self.i += 1
                    continue
                if self.at() != ")":
                    raise Unsure("a case pattern without its `)`", "Write each pattern as `PATTERN)`.")
                self.i += 1
                break
            self.regions.append(self.s[start : self.i])
            arms += 1
            self.list_(frozenset({"esac"}), arms=True)
            self.gaps()
            if self.starts(";;"):
                self.i += 2
                continue
            if self.reserved() != "esac":
                raise Unsure("a case arm without `;;`", "End each arm with `;;`.")
        self.nest -= 1

    def pattern(self) -> None:
        start = self.i
        while not self.eof():
            c = self.at()
            if c in " \t\n|)":
                break
            if c == "'":
                k = self.s.find("'", self.i + 1)
                if k < 0 or k >= self.n:
                    raise Unsure("an unclosed quote", "Close the quote.")
                self.i = k + 1
            elif c == '"':
                k = self.s.find('"', self.i + 1)
                if k < 0 or k >= self.n or re.search(r"[$`\\]", self.s[self.i + 1 : k]):
                    raise Unsure("a case pattern with an expansion", "Write the pattern with plain characters and quotes.")
                self.i = k + 1
            elif c == "\\" and self.at(1) not in ("", "\n"):
                self.i += 2
            elif c in _PLAIN or c in "*?[":
                self.i += 1
            else:
                raise Unsure("a case pattern with an expansion or a group", "Write the pattern with plain characters, globs and quotes.")
        word = self.s[start : self.i]
        if not word or word == "esac" or word.startswith("#"):
            raise Unsure("a case pattern the gate can't read", "Write the pattern with plain characters, globs and quotes.")

    def test_(self) -> None:
        start = self.i
        self.i += 2
        self.need_blank("[[")
        words: list[_W] = []
        while True:
            self.blank()
            if self.eof() or self.at() == "\n":
                raise Unsure("an unclosed `[[`", "Close the test with `]]` on the same line.")
            if self.reserved() == "]]":
                self.i += 2
                break
            if self.starts("&&") or self.starts("||"):
                # the guard's lexer splits the test there, and reads what follows as a command
                raise Unsure("`&&` or `||` inside `[[ … ]]`", "Write each test in its own `[[ … ]]`, joined with `&&` or `||`.")
            if self.at() in "()<>;|&#":
                raise Unsure(f"`{self.at()}` inside `[[ … ]]`", "Use `[ … ]`, or write the test without it.")
            words.append(self.word())
        for k, w in enumerate(words):
            if w.raw in ("=~",):
                raise Unsure("`=~` inside `[[ … ]]`", "Match with `grep`, or `case`.")
            if w.raw in ("-v", "-R"):
                raise _test_v()
            if w.raw in ("-eq", "-ne", "-lt", "-le", "-gt", "-ge"):
                for o in (words[k - 1] if k else None, words[k + 1] if k + 1 < len(words) else None):
                    if o is not None:
                        if not _ARITH_OPERAND.fullmatch(o.raw):
                            raise Unsure(f"`{o.raw[:40]}` beside `{w.raw}` in `[[ … ]]`", "Write a number or `$NAME` on each side.")
                        self.arith_check_names(o.names, reads=True)
        self.check_values(words)
        self.regions.append(self.s[start : self.i])

    def arith_command(self) -> None:
        self.i += 2
        self.arith(end="))")

    def arith(self, end: str, parts: int = 1) -> None:
        """Arithmetic from self.i to its `end`: names, numbers, blanks and operators only."""
        depth = 0
        seps = 0
        start = self.i
        names: list[str] = []
        while True:
            if self.eof():
                raise Unsure("unclosed arithmetic", "Close the arithmetic on the same line.")
            if depth == 0 and self.starts(end):
                break
            c = self.at()
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth < 0:
                    raise Unsure("arithmetic that may be read as a group of commands", "Write the arithmetic with balanced parentheses, or put a blank between `( (`.")
            elif c == ";" and parts > 1 and depth == 0:
                seps += 1
            elif c == "$":
                # the guard's lexer reads arithmetic's words as commands, and `$n` as a variable command word
                raise Unsure("a `$` in arithmetic", "Write the name without `$` in arithmetic: `$(( n + 1 ))`.")
            elif c not in _ARITH:
                raise Unsure(f"`{c}` in arithmetic", "Use names, numbers, blanks and operators in arithmetic.")
            self.i += 1
        if seps != parts - 1:
            raise Unsure("a `for (( … ))` without its two `;`", "Write `for (( i = 0; i < n; i++ ))`.")
        text = self.s[start : self.i]
        if any(set(t) - set("*?=") for t in text.split() if "*" in t or "?" in t):
            # the guard's lexer reads arithmetic's words as commands, and `2*8` as a glob
            raise Unsure("a `*` or `?` in arithmetic without a blank on each side", "Put a blank on each side of `*` and `?` in arithmetic: `$(( 2 * 8 ))`.")
        self.regions.append(text)
        self.i += len(end)
        for m in re.finditer(r"[0-9][A-Za-z0-9_]*|[A-Za-z_][A-Za-z0-9_]*", text):
            if not m.group(0)[0].isdigit():
                names.append(m.group(0))
        assigned = {m.group(1) for m in re.finditer(r"([A-Za-z_][A-Za-z0-9_]*)\s*(?:[-+*/%&|^]|<<|>>)?=(?!=)", text)}
        assigned |= {m.group(1) for m in re.finditer(r"([A-Za-z_][A-Za-z0-9_]*)\s*(?:\+\+|--)", text)}
        assigned |= {m.group(1) for m in re.finditer(r"(?:\+\+|--)\s*([A-Za-z_][A-Za-z0-9_]*)", text)}
        self.arith_check_names(names, reads=True)
        for a in assigned:
            self.set_kind(a, "num")

    last_redirect = 0  # where the last redirect read started

    def redirect(self) -> bool:
        """A redirect at self.i, read; False when there is none."""
        self.last_redirect = self.i
        m = re.compile(r"[0-9]*(?=[<>])").match(self.s, self.i)
        if not m or m.end() >= self.n:
            return False
        j = m.end()
        fd = int(m.group(0)) if m.group(0) else None
        if self.s.startswith("<<<", j):
            raise Unsure("a here-string (`<<<`)", "Pipe the text in with `printf '%s\\n' … |`.")
        if self.s.startswith("<<", j):
            strip = self.s.startswith("<<-", j)
            self.i = j + (3 if strip else 2)
            self.heredoc(strip)
            if not fd:
                self.fd0.append("heredoc")
            return True
        if re.compile(r"<[0-9]*-[0-9]*>").match(self.s, j):
            raise Unsure("`<…-…>`, which zsh reads as a numeric glob", "Quote it, or put blanks around a redirect.")
        if self.s.startswith(">(", j) or self.s.startswith("<(", j):
            raise Unsure("a process substitution (`<( … )` or `>( … )`)", "Write the output to a file first, and read the file.")
        for op in (">&", "<&"):
            if self.s.startswith(op, j):
                t = re.compile(r"[0-9]+|-").match(self.s, j + 2)
                if not t or t.end() > self.n or (t.end() < self.n and self.s[t.end()] not in _WORD_END):
                    raise Unsure(f"`{op}` to something other than a descriptor", "Redirect to a file with `>` and a descriptor with `2>&1`.")
                self.i = t.end()
                if not fd:
                    self.fd0.append(op)
                return True
        for op in (">>", ">|", "&>", "<>", ">", "<"):
            if self.s.startswith(op, j):
                if op in (">|", "<>"):
                    raise Unsure(f"`{op}`", "Use `>` or `<`.")
                if fd == 0 or fd is None and op == "<":
                    self.fd0.append(op)
                self.i = j + len(op)
                self.blank()
                if self.at() in _WORD_END or self.eof():
                    raise Unsure(f"`{op}` with no file", "Name the file after the redirect.")
                w = self.word()
                if w.value is None:
                    raise _plain_word("a redirect to a word the shell may change")
                return True
        return False

    stdin_given = False  # the simple command being read has a heredoc or a `<` file

    def simple(self) -> None:
        self.fd0 = []
        mark = len(self.pending)
        prefixed: list[str] = []  # the names assigned before the command word
        words: list[_W] = []
        assigns: list[_W] = []
        array = False
        while True:
            self.blank()
            if self.eof() or self.at() in "\n;&|)":
                break
            if self.at() == "#":
                if not words and not assigns:
                    break
                self.comment()
                break
            if self.at() == "(":
                raise Unsure("a `(` glued to a word, or after a command's words", "Put the group at the start of a command, or quote the `(`.")
            if self.redirect():
                self.stdin_given = self.stdin_given or bool(re.match(r"[0-9]*<", self.s[self.last_redirect : self.last_redirect + 4]))
                continue
            if not words:
                m = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)(\[[A-Za-z0-9_]*\])?\+?=").match(self.s, self.i)
                if m and m.end() <= self.n:
                    if m.group(2):
                        sub = m.group(2)[1:-1]
                        if not sub:
                            raise Unsure("an empty subscript", "Write the subscript.")
                        if _NAME.fullmatch(sub):
                            self.arith_check_names([sub], reads=True)
                    name = m.group(1)
                    self.i = m.end()
                    if self.at() == "(":
                        self.array(name, m.start())
                        array = True
                        continue
                    if self.at() in _WORD_END or self.eof():
                        v = _W("", "", [])
                        v.value = ""
                    else:
                        v = self.word()
                    self.set_kind(name, "num" if (v.value is not None and re.fullmatch(r"-?[0-9]+", v.value)) or v.arith_only else "text", prefix=True)
                    prefixed.append(name)
                    self.check_values([v])
                    v.value = None if v.value is None else m.group(0) + v.value
                    assigns.append(v)
                    continue
            words.append(self.word())
        if not words and not assigns and not array:
            if self.pending:
                return
            raise Unsure(f"`{self.at() or 'the end'}` where a command should start", "Write the command more simply.")
        first = words[0].value if words else None
        if not words or first is None or first.rsplit("/", 1)[-1] in MOVERS | _SHELLS:
            for name in prefixed:
                self.set_kind(name, "text" if self.kinds.get(name) == "text" else "num")
        self.check_command(words, assigns)
        self.stdin_given = False
        self.fd0 = []
        values = [w.value for w in words]
        cmd = tuple([a.value for a in assigns] + [None if w.commit_form else w.value for w in words])
        for hd in self.pending[mark:]:
            hd.short = self.on_short_list(values)
            hd.code = any(v is not None and v.rsplit("/", 1)[-1] in _SHELLS for v in values)
            hd.owner = cmd
        if words or assigns:
            self.line_cmd = len(self.cmds)
            self.cmds.append(cmd)
            self.inner += [(cmd, *w) for w in self.waiting]
        self.waiting = []

    def array(self, name: str, start: int) -> None:
        self.i += 1
        words: list[_W] = []
        while True:
            while self.at() in (" ", "\t", "\n"):
                if self.at() == "\n" and self.pending:
                    raise Unsure("a line break inside a construct on a heredoc's line", "Close every quote, group and expansion on the heredoc's own line.")
                self.i += 1
            if self.eof():
                raise Unsure("an unclosed array", "Close the array with `)`.")
            if self.at() == ")":
                self.i += 1
                break
            if self.at() == "#":
                raise Unsure("a comment inside an array", "Put the comment on a line of its own, before the array.")
            if self.at() in _WORD_END:
                raise Unsure(f"`{self.at()}` inside an array", "Quote the array's words.")
            words.append(self.word())
        if self.at() and self.at() not in _WORD_END:
            raise Unsure("a word glued to an array's `)`", "Put a blank after the array.")
        self.set_kind(name, "num" if words and all(w.value is not None and re.fullmatch(r"-?[0-9]+", w.value) for w in words) else "text")
        self.check_values(words)
        self.regions.append(self.s[start : self.i])

    # ---------- words ----------

    def word(self) -> _W:
        """A word from self.i to its end."""
        start = self.i
        out: list[str] = []
        static: list[str] = []
        names: list[str] = []
        changes = False
        bare = True
        first = True
        arith_only = False
        splits = False
        braces = False
        end = self.commit_form()
        if end is not None:
            self.i = end
            self.cmds.append(("cat",))  # the substitution's own command
            return _W(None, "\0", [], commit_form=True, raw=self.s[start:end])
        while not self.eof():
            c = self.at()
            if c in _WORD_END:
                if c == "(" and (out or changes):
                    raise Unsure("a `(` glued to a word", "Put a blank before the `(`, or quote it.")
                break
            if c == "\\":
                nx = self.at(1)
                if nx == "" or nx == "\n":
                    raise Unsure("a backslash-newline inside a word", "Put the word on one line.")
                if not nx.isascii() or (not nx.isprintable() and nx != "\t"):
                    raise Unsure("an escaped character outside plain ASCII", "Quote it with single quotes.")
                out.append(nx)
                static.append(nx)
                bare = False
                self.i += 2
            elif c == "'":
                k = self.s.find("'", self.i + 1)
                if k < 0 or k >= self.n:
                    raise Unsure("an unclosed quote", "Close the quote.")
                if self.pending and "\n" in self.s[self.i : k]:
                    raise Unsure("a line break inside a construct on a heredoc's line", "Close every quote, group and expansion on the heredoc's own line.")
                out.append(self.s[self.i + 1 : k])
                static.append(self.s[self.i + 1 : k])
                bare = False
                self.i = k + 1
            elif self.starts("$'"):
                raise Unsure("`$'…'` quoting", "Use single quotes, with the characters themselves.")
            elif self.starts('$"'):
                raise Unsure("`$\"…\"` quoting", "Use double quotes.")
            elif c == '"':
                bare = False
                q = self.i
                v = self.dquoted(names, static)
                if v is None:
                    changes = True
                    splits = splits or "@" in self.s[q : self.i]
                else:
                    out.append(v)
            elif c == "`":
                raise Unsure("a backtick substitution", "Use `$( … )`.")
            elif c == "$":
                bare = False
                arith_only = first and (self.starts("$((") or self.starts("$["))
                changes = splits = True
                static.append("\0")
                self.dollar(names, quoted=False)
                if arith_only and not (self.eof() or self.at() in _WORD_END):
                    arith_only = False
            elif c == "[" and self.i == start and (self.at(1) == "" or self.at(1) in _WORD_END):
                out.append(c)  # `[` alone, the test command: no glob without its `]`
                static.append(c)
                self.i += 1
            elif c in "*?[":
                changes = splits = True
                bare = False
                static.append(c)
                self.i += 1
            elif c == "{" and (m := _LITERAL_BRACES.match(self.s, self.i)) and m.end() <= self.n:
                out.append(m.group(0))  # no comma and no `..`: neither bash nor zsh expands it (`stash@{0}`)
                static.append(m.group(0))
                bare = False
                braces = True
                self.i = m.end()
            elif c in "{}":
                changes = splits = braces = True
                bare = False
                static.append(c)
                self.i += 1
            elif c == "~" and (not out or (self.s[self.i - 1] in "=:" and self.i - 1 >= start)):
                changes = splits = True
                bare = False
                static.append(c)
                self.i += 1
            elif c == "#" and self.i == start:
                raise Unsure("a `#` at a word's start", "Put a blank before a comment.")
            elif c in _PLAIN:
                out.append(c)
                static.append(c)
                self.i += 1
            else:
                raise Unsure("a character outside plain ASCII, or a control character", "Quote it with single quotes.")
            first = False
        if self.i == start:
            raise Unsure(f"`{self.at() or 'the end'}` where a word should be", "Write the command more simply.")
        raw = self.s[start : self.i]
        if braces and self.at() in ("<", ">"):
            raise Unsure("a word with braces right before `<` or `>`", "Put a blank before the redirect, or quote the braces.")
        if raw in ("{", "}"):
            raise Unsure("a lone brace, which zsh may read as a group's end", "Quote it: `'}'`.")
        if raw.startswith("="):
            changes = splits = True  # zsh's `=cmd`, the path of `cmd`
        w = _W(None if changes else "".join(out), "".join(static), names, bare=bare and not changes, raw=raw, splits=splits)
        w.arith_only = arith_only and raw.startswith("$") and (raw.startswith("$((") or raw.startswith("$["))
        return w

    def commit_form(self) -> int | None:
        """The kit's commit form at self.i, `"$(cat <<'EOF'⏎…⏎EOF⏎)"`: the index after it, or None when it isn't
        there. Its body is fixed text, ended by the first line that is its delimiter (or the delimiter and `)"`)."""
        m = _COMMIT_START.match(self.s, self.i)
        if not m or m.end() > self.n or not m.group(2):
            return None
        strip, delim, k = bool(m.group(1)), m.group(3), m.end()
        while k < self.n:
            e = self.s.find("\n", k)
            e = self.n if e < 0 or e > self.n else e
            full = self.s[k:e]
            line = full.lstrip("\t") if strip else full
            k += len(full) - len(line)
            if line == delim:
                end = e + 3
                if self.s.startswith(')"', e + 1) and end <= self.n and (end == self.n or self.s[end] in _WORD_END):
                    return end
                return None
            if line.startswith(delim) and ")" in line[len(delim) :]:
                end = k + len(delim) + 2
                if line.startswith(delim + ')"') and end <= self.n and (end == self.n or self.s[end] in _WORD_END):
                    return end
                return None
            k = e + 1
        return None

    def dquoted(self, names: list[str], static: list[str]) -> str | None:
        """A double-quoted string from self.i: its text, or None when it holds an expansion."""
        self.i += 1
        out: list[str] = []
        changes = False
        while True:
            if self.eof():
                raise Unsure("an unclosed quote", "Close the quote.")
            c = self.at()
            if c == '"':
                self.i += 1
                return None if changes else "".join(out)
            if c == "\\":
                nx = self.at(1)
                if nx == "\n":
                    raise Unsure("a backslash-newline inside double quotes", "Put the quoted text on one line, or use single quotes.")
                if nx in '$`"\\':
                    out.append(nx)
                    static.append(nx)
                    self.i += 2
                else:
                    out.append(c)
                    static.append(c)
                    self.i += 1
                continue
            if c == "`":
                raise Unsure("a backtick substitution", "Use `$( … )`.")
            if c == "$":
                nx = self.at(1)
                if nx in ('"', " ", "\t", "\n"):
                    out.append(c)
                    static.append(c)
                    self.i += 1
                    continue
                changes = True
                static.append("\0")
                self.dollar(names, quoted=True)
                continue
            if c == "\n" and self.pending:
                raise Unsure("a line break inside a construct on a heredoc's line", "Close every quote, group and expansion on the heredoc's own line.")
            out.append(c)
            static.append(c)
            self.i += 1

    def dollar(self, names: list[str], quoted: bool, body: bool = False) -> None:
        """An expansion at self.i (`$…`)."""
        if self.starts("$(("):
            self.i += 3
            self.arith(end="))")
            return
        if self.starts("$("):
            self.substitution()
            return
        if self.starts("$["):
            self.i += 2
            self.arith(end="]")
            return
        if self.starts("${"):
            self.param(names)
            return
        nx = self.at(1)
        if nx and nx in "#$?@*!0123456789":
            if nx in "@*0123456789":
                names.append("$" + nx)
            self.i += 2
            return
        m = _NAME.match(self.s, self.i + 1)
        if m and m.end() <= self.n:
            names.append(m.group(0))
            self.i = m.end()
            return
        if body and (nx in ("", " ", "\t", "\n")):
            self.i += 1
            return
        raise Unsure("a `$` the gate can't read", "Write `$NAME` or `${NAME}`, or quote the `$` with single quotes.")

    def substitution(self) -> None:
        """`$( … )`: its text passes the gate on its own."""
        start = self.i + 2
        inner = self.child(self.s, in_subst=True)
        inner.i, inner.n, inner.start = start, self.n, start
        inner.regions, inner.cases = self.regions, self.cases
        inner.program(stop=")")
        if self.pending and "\n" in self.s[start : inner.i]:
            raise Unsure("a line break inside a construct on a heredoc's line", "Close every quote, group and expansion on the heredoc's own line.")
        self.cmds += inner.cmds
        self.inner += inner.inner
        self.i = inner.i + 1

    def param(self, names: list[str]) -> None:
        """`${ … }`: the forms on the list only."""
        self.i += 2
        if self.at() == "#":
            self.i += 1
            m = _NAME.match(self.s, self.i)
            if not m or m.end() > self.n:
                raise Unsure("a `${#…}` the gate can't read", "Write `${#NAME}`.")
            names.append(m.group(0))
            self.i = m.end()
            self.subscript(names)
            if self.at() != "}":
                raise Unsure("a `${#…}` the gate can't read", "Write `${#NAME}`.")
            self.i += 1
            return
        m = _NAME.match(self.s, self.i) or re.compile(r"[0-9]").match(self.s, self.i)
        if not m or m.end() > self.n:
            raise Unsure("the expansion `${" + self.s[self.i : self.i + 1] + "…}`", "Use `$NAME`, `${NAME}` or `${NAME:-default}`.")
        names.append(m.group(0) if not m.group(0).isdigit() else "$" + m.group(0))
        self.i = m.end()
        self.subscript(names)
        if self.at() == "}":
            self.i += 1
            return
        if self.starts(":=") or self.at() == "=":
            raise Unsure("`${NAME:=word}` or `${NAME=word}`, which sets a variable", "Set it with `NAME=${NAME:-word}`.")
        op = next((o for o in _PARAM_OPS if self.starts(o)), None)
        if op is None:
            raise Unsure("the expansion `${NAME" + self.at() + "…}`", "Use `$NAME`, `${NAME}`, `${NAME:-default}`, `${NAME#prefix}` or `${NAME%suffix}`.")
        self.i += len(op)
        while True:
            if self.eof():
                raise Unsure("an unclosed `${`", "Close the expansion.")
            c = self.at()
            if c == "}":
                self.i += 1
                return
            if c == "\\":
                nx = self.at(1)
                if nx == "" or nx == "\n" or not nx.isascii() or not nx.isprintable():
                    raise Unsure("a backslash-newline in `${ … }`", "Write the expansion on one line.")
                self.i += 2
            elif c == "'":
                k = self.s.find("'", self.i + 1)
                if k < 0 or k >= self.n or re.search(r"[\"}\\`$\n]", self.s[self.i + 1 : k]):
                    raise Unsure("a quote in `${ … }` that bash and zsh may end differently", "Write the default without quotes, or set it in a variable first.")
                self.i = k + 1
            elif c == '"':
                k = self.s.find('"', self.i + 1)
                if k < 0 or k >= self.n or any(ch not in _OPWORD and ch not in " '" for ch in self.s[self.i + 1 : k]):
                    raise Unsure("a quoted string in `${ … }` holding more than plain characters", "Write the default without quotes, or set it in a variable first.")
                self.i = k + 1
            elif c in _OPWORD:
                self.i += 1
            else:
                raise Unsure(f"`{c}` inside `${{ … }}`", "Write the expansion with plain characters only, or set the value in a variable first.")

    def subscript(self, names: list[str]) -> None:
        if self.at() != "[":
            return
        m = re.compile(r"\[(@|\*|[0-9]+|\$?([A-Za-z_][A-Za-z0-9_]*))\]").match(self.s, self.i)
        if not m or m.end() > self.n:
            raise Unsure("a subscript the gate can't read", "Write the subscript as a number, a name, `@` or `*`.")
        if m.group(2):
            self.arith_check_names([m.group(2)], reads=True)
        self.i = m.end()

    # ---------- variables ----------

    def set_kind(self, name: str, kind: str, prefix: bool = False) -> None:
        if name in _SHELL_STATE or name in _SHELL_LATER and not prefix:
            raise Unsure(f"setting `{name}`, which changes how the shell runs", f"Leave `{name}` as it is.")
        if self.kinds.get(name) != "text":
            self.kinds[name] = kind
        if kind == "text" and name in self.arith_names:
            raise Unsure(f"`{name}`, used in arithmetic, a subscript or a `[[ … -eq … ]]` test, and set in the command from text", f"Set `{name}` from a number, or write the value itself in the arithmetic.")

    def arith_check_names(self, names: list[str], reads: bool) -> None:
        for nm in names:
            if nm.startswith("$"):
                if nm[1:] in ("@", "*") or nm[1:].isdigit():
                    raise Unsure("a positional parameter in arithmetic", "Write the number itself in the arithmetic.")
                continue
            if nm in _SHELL_SET:
                raise Unsure(f"`{nm}`, which the shell sets from text, used in arithmetic, a subscript or a `[[ … -eq … ]]` test", "Write the value itself in the arithmetic.")
            self.arith_names.add(nm)
            if self.kinds.get(nm) == "text":
                raise Unsure(f"`{nm}`, used in arithmetic, a subscript or a `[[ … -eq … ]]` test, and set in the command from text", f"Set `{nm}` from a number, or write the value itself in the arithmetic.")

    def check_values(self, words: list[_W]) -> None:
        for w in words:
            if re.search(r"\$[({\[]|`", w.static):
                raise Unsure("a value holding `$(`, `${`, `$[` or a backtick the shell leaves as text", "Leave the text out of the value, or write it in a file.")

    # ---------- commands ----------

    def on_short_list(self, values: list) -> bool:
        if not values or values[0] is None:
            return False
        name = values[0]
        if name in SHORT_LIST:
            return True
        return name in ("python3", "python") and values[1:3] == ["-m", "pytest"]

    def check_command(self, words: list[_W], assigns: list[_W]) -> None:
        if not words:
            return
        values = [w.value for w in words]
        name = values[0]
        if name is None or "{" in words[0].raw or "}" in words[0].raw:
            raise _plain_word("a command word the shell may change")
        if name in _RESERVED:
            raise Unsure(f"`{name}` where a command should start", "Write the block in full, or the command more simply.")
        if self.on_short_list(values):
            if name == "printf":
                _printf(values)
            if name in ("[", "test"):
                _test(values, [w.splits for w in words])
            return
        for a in assigns:
            if a.value is None:
                raise _plain_word(f"an assignment the shell may change before `{name}`")
        for k, w in enumerate(words):
            if w.commit_form and name not in ("git", "gh"):
                raise _plain_word("the commit form (`\"$(cat <<'EOF' … EOF)\"`) in a command other than `git` or `gh`")
            if w.commit_form and not _message_value(name, words, k):
                raise Unsure(
                    "the commit form (`\"$(cat <<'EOF' … EOF)\"`) anywhere but as `git commit -m`'s message or `gh`'s `--body` or `--title`",
                    "Give the commit form only right after `git commit -m`, or `gh`'s `--body` or `--title`.",
                )
            if w.value is None and not w.commit_form:
                raise _plain_word(f"a word the shell may change (`{w.raw[:40]}`) in `{name}`, a command not on the gate's short list")
        if any(w.commit_form for w in words):
            return
        self.check_run(values, words)

    def check_run(self, values: list, words: list[_W], depth: int = 0) -> None:
        """A command whose words are all literal: what it runs."""
        if depth > 8:
            raise Unsure("wrappers nested too deep", "Run the command without the wrappers.")
        name = values[0]
        if name is None:
            return
        base = name.rsplit("/", 1)[-1]
        if name in _RESERVED:
            raise Unsure(f"`{name}` after a wrapper", "Leave the wrapper out.")
        if base in _UNSURE_COMMANDS:
            raise Unsure(_UNSURE_COMMANDS[base], _UNSURE_PLAINER.get(base, "Write the command more simply."))
        if name in BUILTINS | _ZSH_BUILTINS and name not in _FOLLOWED_BUILTINS:
            raise Unsure(f"the shell's `{name}`, a builtin the gate doesn't follow", "Leave the builtin out, or do what it does with a command on the gate's list.")
        if base in MOVERS:
            self.mover(values, name, depth)
            return
        if name in _NUMBER_ONLY and any(not re.fullmatch(r"[0-9]+", v) for v in values[1:]):
            raise Unsure(f"`{name}` with a word other than a number", f"Give `{name}` a number, or nothing.")
        if base in ("python3", "python") and values[1:3] == ["-m", "pytest"]:
            return
        if base == "printf":
            _printf(values)
            return
        if base in ("[", "test"):
            _test(values, [False] * len(values))
            return
        if base == "unset":
            if any("[" in v for v in values[1:]):
                raise Unsure("`unset` with a subscript, which the shell reads again", "Unset the whole variable: `unset NAME`.")
            return
        if base == "set":
            for v in values[1:]:
                if v is None or not re.fullmatch(r"[-+][euxvo]+|pipefail|errexit|nounset|xtrace", v):
                    raise Unsure("`set` with more than its options", "Leave `set --` out, and name the values where they are used.")
            return
        if base == "export":
            for v in values[1:]:
                if v is None or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(=.*)?", v, re.S):
                    raise Unsure("`export` with more than `NAME=value`", "Write `export NAME=value`.")
                if "=" in v:
                    nm, val = v.split("=", 1)
                    self.set_kind(nm, "num" if re.fullmatch(r"-?[0-9]+", val) else "text")
                    if re.search(r"\$[({\[]|`", val):
                        raise Unsure("a value holding `$(`, `${`, `$[` or a backtick the shell leaves as text", "Leave the text out of the value, or write it in a file.")
            return
        if base == "find":
            if any(v in ("-exec", "-execdir", "-ok", "-okdir") for v in values) and any("{}" in (v or "") for v in values):
                raise Unsure("`find -exec` with `{}`, which builds a command from the files it finds", "List the files with `find`, then run the command on them by name.")
            k = 0
            while k < len(values):
                if values[k] in ("-exec", "-execdir", "-ok", "-okdir"):
                    j = k + 1
                    while j < len(values) and values[j] not in (";", "+"):
                        j += 1
                    if j > k + 1:
                        self.check_run(values[k + 1 : j], [], depth + 1)
                    k = j
                k += 1
            return
        if base in (".", "source"):
            script = values[1] if len(values) > 1 else None
            if self.stdin_given or self.piped or script is None or script == "-" or _system_path(script):
                raise Unsure(f"`{base}` reading its commands from its input", "Write the commands in the command itself.")
            return
        if base == "eval":
            self.again(" ".join(values[1:]), "eval")
            return
        if base in _SHELLS:
            self.shell(values)
            return
        if base == "env":
            self.env(values, depth)
            return
        if base in _WRAPPERS:
            takes, flags, positionals = _WRAPPERS[base]
            k = 1
            while k < len(values) and values[k].startswith("-"):
                v = values[k]
                if v == "--":
                    k += 1
                    break
                if v in takes:
                    k += 2
                elif v in flags:
                    k += 1
                elif any(v.startswith(t + "=") for t in ("--signal", "--kill-after", "--adjustment")):
                    k += 1
                else:
                    raise Unsure(f"`{base}` with the option `{v}`", f"Run the command without `{base}`, or write its options apart (`-n 5`).")
            k += positionals
            if base == "exec" and k >= len(values) and self.stdin_given:
                raise Unsure("`exec` giving the shell itself an input", "Give the input to the command that reads it.")
            if k < len(values):
                if not (base == "command" and {"-v", "-V"} & set(values[1:k])):
                    self.waiting.append((None, Gated(None, [tuple(values[k:])]), True))
                self.check_run(values[k:], words[k:], depth + 1)
            return

    def mover(self, values: list, name: str, depth: int) -> None:
        """`cd`, `pushd` or `popd` as a whole simple command of its own: never behind a wrapper, in text read again or
        in a pipeline, with no option and at most one directory (`pushd` with one, `popd` with none)."""
        if depth or name not in ("cd", "pushd", "popd") or self.again_text:
            raise mover_unsure("run by a wrapper, by another shell, or by its path")
        if self.piped:
            raise mover_unsure("in a pipeline")
        args = values[1:]
        if len(args) > (0 if name == "popd" else 1) or name == "pushd" and not args or any(a.startswith(("-", "+")) for a in args):
            raise mover_unsure("with an option or more than one directory")
        self.movers += 1

    def child(self, text: str, in_subst: bool = False) -> "_Reader":
        """A reader for text inside this one, sharing its variables and its nesting."""
        inner = _Reader(text, self.nest + 1, in_subst=in_subst)
        if inner.nest > _MAX_DEPTH:
            raise Unsure(f"nesting deeper than {_MAX_DEPTH} levels", "Split the command into simpler ones.")
        inner.kinds = self.kinds
        inner.arith_names = self.arith_names
        inner.piped = self.piped
        return inner

    def again(self, text: str, what: str, owner: tuple | None = None, runs: bool = True) -> None:
        """Text the shell reads a second time: it passes the gate on its own. Its reading goes in `inner`, with the
        command that reads it (`owner`, or the command being read)."""
        inner = self.child(text)
        inner.again_text = True
        try:
            inner.program()
        except Unsure as u:
            raise Unsure(f"{u.form}, in the text `{what}` runs", u.plainer) from None
        entry = (text, Gated(None, inner.cmds, inner.inner, inner.regions, inner.cases), runs)
        if owner is None:
            self.waiting.append(entry)
        else:
            self.inner.append((owner, *entry))

    def shell(self, values: list) -> None:
        k = 1
        code = stdin = False
        while k < len(values) and values[k].startswith("-") and values[k] != "-":
            v = values[k]
            if v in ("--login", "--norc", "--noprofile", "--posix"):
                k += 1
                continue
            if v == "--":
                k += 1
                break
            if v == "-o" and k + 1 < len(values):
                k += 2
                continue
            if not re.fullmatch(r"-[cexulisv]+", v):
                raise Unsure(f"`{values[0]}` with the option `{v}`", f"Run `{values[0]} -c '…'` with its options apart.")
            code = code or "c" in v
            stdin = stdin or "s" in v
            k += 1
        if code:
            if k >= len(values):
                raise Unsure(f"`{values[0]} -c` with no command", "Give the command after `-c`.")
            self.again(values[k], f"{values[0]} -c")
            return
        script = values[k] if k < len(values) else None
        reads = script is None or script == "-" or stdin
        if self.piped or script is not None and (self.stdin_given or _system_path(script)) or reads and self.fd0 != ["heredoc"]:
            raise Unsure(f"`{values[0]}` reading its commands from its input", f"Run `{values[0]} -c '…'` with the commands written out.")

    def env(self, values: list, depth: int) -> None:
        k = 1
        split: list[str] = []
        while k < len(values):
            v = values[k]
            if v in ("-i", "--ignore-environment", "-"):
                k += 1
            elif v in ("-u", "-C"):
                k += 2
            elif re.fullmatch(r"--(unset|chdir)=.+", v):
                k += 1
            elif v in ("-S", "--split-string") or v.startswith("--split-string="):
                text = values[k + 1] if v in ("-S", "--split-string") and k + 1 < len(values) else v.partition("=")[2]
                k += 2 if v in ("-S", "--split-string") else 1
                if any(ch not in _ENV_S for ch in text):
                    raise Unsure("`env -S` text holding more than plain characters and blanks", "Write the command after `env` as words of its own.")
                split = text.split()
                self.again(text, "env -S", runs=False)
            elif v == "--":
                k += 1
                break
            elif v.startswith("-"):
                raise Unsure(f"`env` with the option `{v}`", "Write `env`'s options apart and in full, or run the command without `env`.")
            else:
                break
        names = []
        while k < len(values) and re.match(r"[A-Za-z_][A-Za-z0-9_]*=", values[k]):
            names.append(values[k].partition("=")[0])
            self.set_kind(names[-1], "text", prefix=True)
            k += 1
        if names and (k >= len(values) or values[k].rsplit("/", 1)[-1] in MOVERS | _SHELLS):
            for name in names:
                self.set_kind(name, "text")
        rest = split + values[k:]
        if rest:
            self.waiting.append((None, Gated(None, [tuple(rest)]), True))
            self.check_run(rest, [], depth + 1)


_UNSURE_PLAINER = {
    "xargs": "Run the command on the files by name (`grep x a.py b.py`), or in a `for` loop.",
    "parallel": "Run the commands one by one.",
    "read": "Set the variable with `NAME=$( … )`.",
    "mapfile": "Set the variable with `NAME=( … )`.",
    "readarray": "Set the variable with `NAME=( … )`.",
    "getopts": "Set the variable with `NAME=value`.",
    "declare": "Set the variable with `NAME=value`.",
    "typeset": "Set the variable with `NAME=value`.",
    "local": "Set the variable with `NAME=value`.",
    "readonly": "Set the variable with `NAME=value`.",
    "let": "Use `(( … ))`.",
    "alias": "Write the command in full.",
    "shopt": "Leave the shell's options as they are.",
    "trap": "Run the command where it is needed.",
}


def read(command: str) -> Gated:
    """The gate's reading of a whole command: `Gated.unsure` names the first form it can't place, if any; else
    `Gated.commands` are the simple commands it read."""
    r = _Reader(command)
    try:
        r.program()
    except Unsure as u:
        return Gated(u, r.cmds, r.inner, r.regions, r.cases)
    except RecursionError:
        return Gated(Unsure("nesting too deep", "Split the command into simpler ones."), [])
    except Exception as e:  # anything the gate didn't foresee fails closed
        return Gated(Unsure(f"a form the gate failed to read ({type(e).__name__})", "Write the command more simply."), [])
    return Gated(None, r.cmds, r.inner, r.regions, r.cases)
