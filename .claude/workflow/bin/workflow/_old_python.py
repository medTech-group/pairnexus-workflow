"""The kit's hooks, and `workflow doctor`, on a Python older than 3.11 (#22, #61).

The kit needs Python 3.11 (tomllib), but `python3` on a person's own machine
is often older (macOS's is 3.9). The entry point used to exit 1 there, which
Claude Code reads as a hook error and then runs the tool anyway: every hook
failed open. `scripts/workflow.py` hands an old Python to this module instead,
which fails closed where the kit would:
- `hook guard`: a ticket or conductor session (WORKFLOW_ROLE set to anything
  but `attended`, or with it unset and the kit set up, a branch matching the
  profile's `run.ticket_branch`, read roughly) is refused every tool; an
  attended session gets the can't-decide fallback (`fallback`, #53): a push or
  a merge is asked, or refused in solo mode and in a mode where nobody is
  asked, and everything else is left alone. Under `code_writers = "ticket"`
  (`fallback.ticket_rule`, #342), a session that is a ticket session only by
  its branch, or by a WORKFLOW_ROLE that isn't a role, gets that fallback too,
  as a planning session;
- `hook repair` (SessionStart): says what is wrong and how to fix it;
- `hook gate` and `hook context`: nothing (nothing to check without the kit);
- `doctor`: a short report (#61): the `python3` running it as a gap with its
  fix, and every other line the full doctor gives as `cant_check` until
  `python3` is 3.11 or newer, with the full doctor's ids, groups, flags, JSON
  and `--strict`;
- anything else: says what it needs and exits 1.

Keep it to the standard library (and the kit's `fallback` and `modes`, which
keep to it too) and to syntax Python 3.7 reads (a test checks): it runs on
exactly the interpreters the rest of the kit can't. It never raises: an error
refuses the tool when WORKFLOW_ROLE is firm, and doctor still gives its gap.
"""

import argparse
import collections
import datetime
import errno
import fnmatch
import json
import os
import pathlib
import posixpath
import re
import shutil
import stat
import subprocess
import sys
import textwrap

NEEDS = "3.11"
DEFAULT_TICKET_BRANCH = "claude/build-*"
_TICKET_BRANCH = re.compile(r"""^\s*ticket_branch\s*=\s*["']([^"']+)["']""", re.M)


def _branch(where):
    if not where:
        return None
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=where,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True, timeout=5,
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    b = out.stdout.strip()
    return b if out.returncode == 0 and b and b != "HEAD" else None


def _ticket_branch(root):
    """The profile's run.ticket_branch, or None when the kit isn't set up (the
    CLI never takes a role from the branch without a profile). Read through
    `_profile_text`: a profile that is there but can't be read gives the
    default, as the kit refuses it as an invalid profile."""
    try:
        text = _profile_text(root)
    except (OSError, ValueError, TypeError):
        return None
    if text is None:
        return None
    m = _TICKET_BRANCH.search(text)
    return m.group(1) if m else DEFAULT_TICKET_BRANCH


def _env_firm(env):
    """True or False when WORKFLOW_ROLE decides, else None."""
    role = (env.get("WORKFLOW_ROLE") or "").strip().lower()
    return (role != "attended") if role else None


def _firm(env, cwd):
    """True for a ticket or conductor session, as roles.role decides it."""
    firm = _env_firm(env)
    if firm is not None:
        return firm
    root = env.get("CLAUDE_PROJECT_DIR") or cwd
    pattern = _ticket_branch(root)
    b = (_branch(cwd) or _branch(root)) if pattern else None
    return bool(b) and fnmatch.fnmatchcase(b, pattern)


def _env_ticket_or_conductor(env):
    """True when WORKFLOW_ROLE itself says ticket or conductor."""
    return (env.get("WORKFLOW_ROLE") or "").strip().lower() in ("ticket", "conductor")


def _refused(env, cwd):
    """True when every tool is refused: a ticket or conductor session, but
    under `code_writers = "ticket"` not one that is a ticket session only by
    its branch or by a WORKFLOW_ROLE that isn't a role (#342)."""
    if not _firm(env, cwd):
        return False
    if _env_ticket_or_conductor(env):
        return True
    from . import fallback  # as in _guard

    return not fallback.ticket_rule(env.get("CLAUDE_PROJECT_DIR") or cwd)


def _needs(version):
    return "workflow needs Python {} or newer (for tomllib); python3 here is {}\n".format(NEEDS, version)


def _problem(version):
    return (
        "the workflow kit needs Python {} or newer and `python3` here is {}, so its hooks can't check "
        "anything. Install Python {}+ (python.org, Homebrew or your package manager) so that `python3` "
        "runs it, then start a new session"
    ).format(NEEDS, version, NEEDS)


def _decision(decision, reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": reason}}


def _guard(event, firm, version, root=None):
    if firm:
        return _decision("deny", "Refused: " + _problem(version) + ".")
    from . import fallback  # here, inside main's try: a ticket session's refusal never depends on it

    why = "`python3` here is {} and the kit needs Python {} or newer".format(version, NEEDS)
    fixes = "To fix it: install Python {}+ (python.org, Homebrew or your package manager) so that `python3` runs it, then start a new session.".format(NEEDS)
    d = fallback.decide(event, fallback.solo(root) if root else False, why, fixes)
    return _decision(*d) if d else None


def _repair(firm, version):
    if firm:
        ctx = (
            "The workflow kit can't run in this session: " + _problem(version) + ". This is a ticket or "
            "conductor session, so every tool is refused until it can. Stop and tell the owner."
        )
    else:
        ctx = (
            "The workflow kit can't run in this session: " + _problem(version) + ". Its guard, checks and "
            "Stop gate are off; pushes and merges ask first. Tell the person before doing workflow work."
        )
    return {"systemMessage": "Workflow kit: " + _problem(version) + ".", "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}}


def main(argv, stdin_text=None, env=None, version=None, cwd=None):
    env = os.environ if env is None else env
    version = version or "{}.{}.{}".format(*sys.version_info[:3])
    if argv and argv[0] == "doctor":
        return _doctor(argv[1:], env, version, cwd)
    if len(argv) < 2 or argv[0] != "hook":
        sys.stderr.write(_needs(version))
        return 1
    sub = argv[1]
    if sub not in ("guard", "repair"):
        return 0
    try:
        out = _hook(sub, stdin_text, env, version, cwd)
    except Exception:  # never exit non-zero: Claude Code would run the tool
        out = None
        if sub == "guard" and _env_firm(env):
            out = _decision("deny", "Refused: " + _problem(version) + ".")
    if out is not None:
        print(json.dumps(out))
    return 0


def _hook(sub, stdin_text, env, version, cwd):
    if sub == "guard" and _env_ticket_or_conductor(env):  # nothing to read: every tool is refused
        return _guard(None, True, version)
    from . import fallback  # here, inside main's try, as in _guard

    text = sys.stdin.buffer.read().decode("utf-8", "replace") if stdin_text is None else stdin_text
    event = fallback.read_event(text) if text.strip() else {}
    here = event.get("cwd") if isinstance(event, dict) and isinstance(event.get("cwd"), str) else None
    where = here or (str(cwd) if cwd else os.getcwd())
    refused = _refused(env, where)
    if sub != "guard":
        return _repair(refused, version)
    return _guard(event, refused, version, env.get("CLAUDE_PROJECT_DIR") or where)


# ---------- `workflow doctor`'s short report (#61) ----------
#
# The full doctor (doctor.py) needs 3.11. Here it gives the lines the full
# doctor gives when nothing is wrong, by their ids and groups: `python3` as a
# gap, every other line `cant_check` until `python3` is 3.11 or newer. A test
# on the supported Python compares them with the full doctor's lines, so a
# line added there is added here too.

_DOCTOR_GROUPS = ("Your computer", "The kit", "GitHub", "Cloud", "Previews")
_DOCTOR_STATUSES = ("gap", "cant_check", "note", "fine")
_DOCTOR_LABELS = {"gap": "gap", "cant_check": "can't check", "note": "note", "fine": "fine"}


class _Words(collections.namedtuple("_Words", "new developer")):
    """A message or fix in both wordings, as doctor.Words."""

    def pick(self, wording):
        return self.developer if wording == "developer" else self.new


# Every line but `computer.python3`, in the full doctor's check order: its
# group, its id, the install mode it is given in (None: both; in the other
# mode the full doctor gives it only when something is wrong; "wrangler": only
# where the full doctor gives a Previews line, as `_previews_line` tells it
# from the profile's text: in a project with a Wrangler config at its root or
# below it, found through `wrangler_configs` as the full doctor finds them,
# the one below it counting only with a profile that doesn't load or that
# lists `[sensitive]` patterns, or with a `[previews]` section in its profile,
# #1144. A known difference: a text read can't always tell whether the
# profile loads, so for a config only below the root, a profile whose text
# reads as loading but that TOML or the profile's check refuses (a key or a
# table given twice, a value the check refuses but `project.repo`, read through
# the check's own `REPO`, #1148) gives the full doctor's line and not this one;
# "architecture": only with a `docs/architecture/` folder, #615; "overview":
# only in plugin mode with a profile whose `project.rules`, read as text,
# doesn't list the architecture overview, #639), and what it checks.
_DOCTOR_LINES = (
    ("Your computer", "computer.claude_code", None, _Words("which version of Claude Code you have", "Claude Code's version")),
    ("The kit", "kit.profile", None, _Words("the kit's profile (.claude/workflow/profile.toml)", "`profile check`")),
    ("The kit", "kit.hooks", "vendored", _Words("the kit's hooks", "Kit hooks in .claude/settings.json")),
    ("The kit", "kit.plugin", "plugin", _Words("whether the kit's plugin is turned on for this project", "Whether the plugin is enabled")),
    ("The kit", "kit.vendor", "vendored", _Words("whether the kit's copy in this project is as the kit wrote it", "`vendor verify`")),
    ("The kit", "kit.experience", None, _Words("the project's default for how much you know about building", "project.experience")),
    ("The kit", "kit.ruleset", None, _Words("whether the project means its main branch to be protected", "project.ruleset")),
    ("The kit", "kit.code_writers", None, _Words("who writes code in this project", "guard.code_writers")),
    ("The kit", "kit.architecture.missing", "overview", _Words("whether the project has its architecture overview", "The architecture overview")),
    ("The kit", "kit.architecture.uncovered", "architecture", _Words("which code no architecture page describes", "Uncovered code")),
    ("The kit", "kit.architecture.unmatched", "architecture", _Words("whether each architecture page's `Covers:` lines match files",
                                                                    "Pages' `Covers:` matches")),
    ("The kit", "kit.architecture.no_covers", "architecture", _Words("whether each architecture page has a `Covers:` line", "Pages' `Covers:` lines")),
    ("GitHub", "github.ruleset", None, _Words("whether the main branch is protected on GitHub", "The base branch's ruleset")),
    ("GitHub", "github.required_checks", None, _Words("whether GitHub requires the checks the kit's profile lists", "Required checks")),
    ("GitHub", "github.up_to_date", None, _Words("whether pull requests must be up to date with the main branch", '"Require branches to be up to date"')),
    ("GitHub", "github.approvals", None, _Words("how many approvals GitHub requires", "Required approvals")),
    ("GitHub", "github.code_owner_review", None, _Words("whether GitHub requires a review from the code owners", '"Require review from Code Owners"')),
    ("GitHub", "github.linear_history", None, _Words("whether GitHub requires a straight-line history", '"Require linear history"')),
    ("GitHub", "github.merge_commits", None, _Words("whether GitHub allows merge commits", "Merge commits allowed")),
    ("GitHub", "github.auto_merge", None, _Words("whether GitHub allows auto-merge", "Auto-merge allowed")),
    ("GitHub", "github.codeowners", None, _Words("whether CODEOWNERS asks you to review changes to the kit and CI", "CODEOWNERS for /.claude/ and /.github/workflows/")),
    ("Cloud", "cloud.environments", None, _Words("the two cloud environments for unattended runs", "The cloud environments")),
    ("Cloud", "cloud.contents", None, _Words("what the cloud environments hold", "Environment contents")),
    ("Previews", "previews.setup", "wrangler", _Words("the project's try-it links", "Previews")),
)
# The Wrangler configs `wrangler_configs` looks for, and the folders it never
# goes into besides hidden ones. Doctor names them from here (#1117).
WRANGLER_TOML = "wrangler.toml"
WRANGLER_JSON = ("wrangler.json", "wrangler.jsonc")
WRANGLER_SKIPPED = ("node_modules",)
# A `[previews]` table anywhere, or, above the first table, `previews = {…}` or
# `previews.on = …` (below it, a `previews` key is another table's, an area's).
_PREVIEWS_TABLE = re.compile(r"^[ \t]*\[[ \t]*[\"']?previews[\"']?[ \t]*[\].]", re.M)
_PREVIEWS_KEY = re.compile(r"^[ \t]*[\"']?previews[\"']?[ \t]*[.=]", re.M)
_FIRST_TABLE = re.compile(r"^[ \t]*\[", re.M)
# The hex digits of a TOML `\uXXXX` and `\UXXXXXXXX` escape naming a Unicode
# scalar value, as TOML needs: not a surrogate, nor above U+10FFFF (#1144).
_U4 = r"(?![dD][89a-fA-F])[0-9A-Fa-f]{4}"
_U8 = r"(?!0000[dD][89a-fA-F])(?:000[0-9A-Fa-f]|0010)[0-9A-Fa-f]{4}"
# A TOML key that needs no quotes, the one copy (#1150): the bare part of
# `_KEY`, and doctor's `BARE_KEY`, which names it from here and quotes a
# Wrangler environment's name in a fix when it isn't one (#1121).
_BARE_KEY = r"[A-Za-z0-9_-]+"
BARE_KEY = re.compile(_BARE_KEY)
# The profile's text read as TOML, roughly (`_statements`, #1144): a key
# (bare, or quoted), dotted, and each of its parts; a table's header, `[t]` or
# `[[t]]`; `key =`; a line holding nothing, or only a comment; the spaces
# between values, with line breaks in an array; and a control character TOML
# refuses anywhere (all but a tab, and a line break's, `\n` or `\r\n`).
_KEY = "(?:" + _BARE_KEY + r"""|"(?:[^"\\\n]|\\(?:[btnfr"\\]|u""" + _U4 + "|U" + _U8 + r"""))*"|'[^'\n]*')"""
_KEY_PART = re.compile(_KEY)
_DOTTED = _KEY + r"(?:[ \t]*\.[ \t]*" + _KEY + r")*"
_LINE_END = r"[ \t]*(?:#[^\n]*)?\r?(?=\n|$)"
_HEADER = re.compile(r"[ \t]*(?:\[\[[ \t]*(?P<array>" + _DOTTED + r")[ \t]*\]\]|\[[ \t]*(?P<table>" + _DOTTED + r")[ \t]*\])"
                     + _LINE_END)
_ASSIGN = re.compile(r"[ \t]*(?P<key>" + _DOTTED + r")[ \t]*=[ \t]*")
_NOTHING = re.compile(_LINE_END)
_SPACE = re.compile(r"[ \t]*")
_SPACE_LINES = re.compile(r"[ \t\r\n]*")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]|\r(?!\n)")
# A TOML value that isn't a string, an array or an inline table, in the order
# tomllib tries them (#1144): a date, with a time after it or not; a time; a
# number; inf or nan; a bool.
_TIME = r"(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](?:\.[0-9]+)?"
_BARE = re.compile(
    r"(?P<year>[0-9]{4})-(?P<month>0[1-9]|1[0-2])-(?P<day>0[1-9]|[12][0-9]|3[01])"
    r"(?:[Tt ]" + _TIME + r"(?:[Zz]|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])?)?"
    r"|" + _TIME
    + r"|0(?:x[0-9A-Fa-f](?:_?[0-9A-Fa-f])*|b[01](?:_?[01])*|o[0-7](?:_?[0-7])*)"
    r"|[+-]?(?:0|[1-9](?:_?[0-9])*)(?:\.[0-9](?:_?[0-9])*)?(?:[eE][+-]?[0-9](?:_?[0-9])*)?"
    r"|[+-]?(?:inf|nan)|true|false")
# A TOML basic string's escapes (#1144): a short one, `\uXXXX`, `\UXXXXXXXX`
# (`_U4`, `_U8`), and a multi-line string's line-ending backslash, which drops
# the line break and the whitespace after it.
_ESCAPE = re.compile(r"\\(?:([btnfr\"\\])|u(" + _U4 + ")|U(" + _U8 + r")|([ \t]*\r?\n[ \t\r\n]*))")
_SHORT_ESCAPES = {"b": "\b", "t": "\t", "n": "\n", "f": "\f", "r": "\r", '"': '"', "\\": "\\"}
# A GitHub login, and `owner/name` as GitHub names a repository: the profile's
# check of `project.repo`, and `workflow adopt`'s `--repo` and `--owner` (#327).
# The one copy, in Python 3.7's syntax, so the short report's text read of the
# profile (`_loads`) reads `project.repo` as the check does: `profile.py` names
# them from here and keeps none of its own (#1148).
_LOGIN = r"(?=.{1,39}/|.{1,39}$)[A-Za-z0-9](?:-?[A-Za-z0-9])*"
LOGIN = re.compile("^" + _LOGIN + "$")
REPO = re.compile("^" + _LOGIN + r"/(?!\.\.?$)(?!.*\.[Gg][Ii][Tt]$)[A-Za-z0-9._-]{1,100}$")  # `x.git` is a clone URL's ending
# The architecture documents (architecture.DIR and OVERVIEW, which this module
# can't import), and `rules = [...]` in the profile's [project] table.
_ARCH_DIR = "docs/architecture"
_OVERVIEW = _ARCH_DIR + "/README.md"
_PROJECT_TABLE = re.compile(r"^[ \t]*\[[ \t]*[\"']?project[\"']?[ \t]*\][ \t]*(?:#.*)?$", re.M)
_RULES = re.compile(r"^[ \t]*[\"']?rules[\"']?[ \t]*=[ \t]*\[", re.M)
# The files a session hands the full doctor: taken here, and not read.
_DOCTOR_FILES = ("rulesets", "repo", "environments", "runs", "checks", "prs", "org", "ci", "commits")
_EXPERIENCE_LEVELS = ("new", "developer")
_EXPERIENCE_FILE_MAX = 200  # bytes, as profile.py reads it


class _Refused(Exception):
    """argparse's exit (help, or arguments it refuses), as an exit code."""

    def __init__(self, code):
        Exception.__init__(self, code)
        self.code = code


class _Parser(argparse.ArgumentParser):
    """Its writes guarded as 3.11's are, and its exits returned."""

    def _print_message(self, message, file=None):
        try:
            (file or sys.stderr).write(message)
        except (AttributeError, OSError):
            pass

    def error(self, message):
        if sys.stderr is not None:  # else print_usage falls back to stdout, the report's
            self.print_usage(sys.stderr)
        self.exit(2, "{}: error: {}\n".format(self.prog, message))

    def exit(self, status=0, message=None):
        if message:
            _say(message)
        _flush()
        raise _Refused(status)


def _doctor_parser():
    """cli.py's doctor parser, flag for flag. The files are taken, not read."""
    p = _Parser(prog="workflow doctor", description=(
        "What's set up and what isn't; changes nothing. With python3 older than {0} it gives a short report: "
        "python3 as a gap, and every other line as can't check until python3 is {0} or newer.").format(NEEDS))
    p.add_argument("--claude-version", metavar="VERSION", help="Claude Code's version (not read until python3 is {}+)".format(NEEDS))
    for flag in _DOCTOR_FILES:
        p.add_argument("--" + flag, metavar="F", help="as the full doctor takes it (not read until python3 is {}+)".format(NEEDS))
    p.add_argument("--now", metavar="TIME", help="as the full doctor takes it (not read until python3 is {}+)".format(NEEDS))
    p.add_argument("--json", action="store_true", help="every line's group, id, status, message, fix and offer, for skills")
    p.add_argument("--strict", action="store_true", help="exit 1 when any line is a gap or can't be checked (here, always)")
    return p


def _doctor(args, env, version, cwd):
    """`workflow doctor` on an old Python: exit 0, or 1 with --strict (there
    is always a gap); 2 for arguments the full doctor refuses. Never raises:
    a report that fails still gives the gap, and output that can't be
    written still exits as --strict says."""
    try:
        a = _doctor_parser().parse_args(args)
    except _Refused as e:
        return e.code
    except Exception:  # argparse itself failing: the flags as plainly given
        a = argparse.Namespace(json="--json" in args, strict="--strict" in args, **dict.fromkeys(_DOCTOR_FILES))
    if [getattr(a, f) for f in _DOCTOR_FILES].count("-") > 1:
        _say("workflow doctor: only one of --rulesets, --repo, --environments, --runs, --checks, --prs, --org, --ci and --commits can be standard input (-)\n")
        return 2
    try:
        r = _doctor_report(_doctor_root(env, cwd), env, version)
    except Exception:  # advice never ends in a traceback
        r = _doctor_report(None, env, version)  # reads no file
    try:
        print(json.dumps(r, indent=2) if a.json else _doctor_text(r, min(100, shutil.get_terminal_size((100, 24)).columns)))
        sys.stdout.flush()
    except Exception as e:  # a closed pipe, a full disk
        _drop(sys.stdout)
        _say("workflow doctor: couldn't write the report ({})\n".format(type(e).__name__))
    return 1 if a.strict and not r["strict_ok"] else 0


def _say(text):
    try:
        sys.stderr.write(text)
        sys.stderr.flush()
    except Exception:  # no stderr either
        _drop(sys.stderr)


def _flush():
    try:
        sys.stdout.flush()
    except Exception:
        _drop(sys.stdout)


def _drop(stream):
    """Point a stream that can't be written at the null device, so the
    unwritten rest isn't flushed again at exit (which would exit 120). No
    stream (its descriptor was closed at start) has nothing to flush."""
    if stream is None:
        return
    try:
        null = os.open(os.devnull, os.O_WRONLY)
        os.dup2(null, stream.fileno())
        os.close(null)
    except Exception:  # an in-memory stream, or no file descriptors left
        pass


def _doctor_root(env, cwd):
    """CLAUDE_PROJECT_DIR, else the nearest folder holding .git, else the
    current one (profile.project_root)."""
    if env.get("CLAUDE_PROJECT_DIR"):
        return env["CLAUDE_PROJECT_DIR"]
    here = os.path.realpath(str(cwd) if cwd else os.getcwd())
    d = here
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        up = os.path.dirname(d)
        if up == d:
            return here
        d = up


def _level(value):
    if not isinstance(value, str):
        return None
    v = value.strip().lstrip("\ufeff").strip().lower()
    return v if v in _EXPERIENCE_LEVELS else None


def _experience_file(root):
    """The level in .workflow/experience, read as profile.py reads it, or None.
    Opened without waiting, and read only when it is a regular file, so a pipe
    never blocks."""
    try:
        f = _open_file(os.path.join(root, ".workflow", "experience"), "rb")
        if f is None:
            return None
        with f:
            data = f.read(_EXPERIENCE_FILE_MAX + 1)
        if len(data) > _EXPERIENCE_FILE_MAX:
            return None
        lines = data.decode("utf-8").strip().splitlines()
    except (OSError, ValueError, TypeError):  # UnicodeDecodeError is a ValueError
        return None
    return _level(lines[0]) if len(lines) == 1 else None


def _open_file(path, mode="r", **kwargs):
    """`path` opened as `open(path, mode, **kwargs)` opens it, or None when it
    isn't a file. Its errors are the caller's. `_experience_file` and
    `_profile_text` read through it."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        f = open(fd, mode, **kwargs)
        fd = None
        return f
    finally:
        if fd is not None:
            os.close(fd)


def _experience(root, env):
    """(level, source): WORKFLOW_EXPERIENCE, else the local file, else unknown.
    The profile's default isn't read: that needs tomllib."""
    lvl = _level(env.get("WORKFLOW_EXPERIENCE"))
    if lvl:
        return lvl, "environment"
    lvl = _experience_file(root) if root else None
    return (lvl, "local file") if lvl else (None, "unknown")


def _has_previews(root):
    """The profile has a `[previews]` section, read as text: tomllib needs 3.11."""
    path = os.path.join(root, ".claude", "workflow", "profile.toml")
    if not os.path.isfile(path):
        return False
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except (OSError, ValueError):
        return False
    first = _FIRST_TABLE.search(text)
    return bool(_PREVIEWS_TABLE.search(text) or _PREVIEWS_KEY.search(text[:first.start()] if first else text))


# The errors that say a path isn't there. Any other error asking for it means
# it may be there but can't be read.
NOT_FOUND = frozenset({errno.ENOENT, errno.ENOTDIR, errno.ELOOP})


def missing(path):
    """Whether `path` isn't there: True when asking fails with an error saying
    so (`NOT_FOUND`) or the path can't name a file (a NUL in it), False when
    it is there, and any other `OSError` raised, as a path that is there but
    can't be read. The one copy of the check: `profile` gives it on, and
    `profile.load`, `cli._cant_decide` and `_profile_text` ask through it."""
    try:
        os.stat(path)
    except OSError as e:
        if e.errno in NOT_FOUND:
            return True
        raise
    except ValueError:
        return True
    return False


def _profile_text(root, strict=False):
    """The profile's text, its bytes that aren't UTF-8 read as U+FFFD and a
    byte-order mark left out; "" when it is there but isn't a regular file
    (a directory, or a pipe, never opened) or can't be read, and when `missing`
    raises; None with no profile. With `strict`, as the kit reads it: "" for
    bytes that aren't UTF-8, and a byte-order mark kept (#1144)."""
    path = os.path.join(root, ".claude", "workflow", "profile.toml")
    try:
        if missing(path):
            return None
    except OSError:
        return ""
    if not os.path.isfile(path):
        return ""
    try:
        f = _open_file(path, encoding="utf-8", errors="strict" if strict else "replace")
        if f is None:
            return ""
        with f:
            text = f.read()
        return text if strict else text.lstrip("\ufeff")
    except (OSError, ValueError, TypeError):
        return ""


def wrangler_configs(root):
    """The Wrangler configs in the checkout at `root`, as POSIX paths from
    it, and the folders it couldn't list (permission denied, a path too long
    to open), as paths from it too, since they may hold one (#1122): the
    root's first, then each folder below it, in order, the JSON ones first in
    each folder. Hidden folders (a name starting with `.`) and
    `WRANGLER_SKIPPED` are never searched, and a link to a folder is never
    followed. A config that isn't a regular file counts (a folder, a broken
    link), to be named. The one walk (#1117): the short report's Previews
    line and the full doctor's (`doctor._wrangler_configs`) read through it.
    A loop over its own list of folders, never `os.walk`, which recurses
    before Python 3.12, so a deep tree never exhausts the stack."""
    found, unlisted = [], []

    def from_root(parts, *names):  # a folder's names from the root (and a name in it) as a POSIX path
        return pathlib.PurePosixPath(*parts, *names).as_posix()

    def is_folder(entry):  # as os.walk sorts an entry: a link to a folder is one, an error isn't
        try:
            return entry.is_dir()
        except OSError:
            return False

    # The folders still to list, the next one last, each with its names from
    # the root, so a path from it never needs the current folder (#1117).
    left = [(os.fspath(root), ())]
    while left:
        folder, parts = left.pop()
        try:
            with os.scandir(folder) as entries:
                here = {e.name: is_folder(e) for e in entries}
        except OSError:
            unlisted.append(from_root(parts))
            continue
        found.extend(from_root(parts, n) for n in WRANGLER_JSON + (WRANGLER_TOML,) if n in here)
        below = sorted(n for n, d in here.items() if d and not n.startswith(".") and n not in WRANGLER_SKIPPED)
        left.extend((os.path.join(folder, n), parts + (n,)) for n in reversed(below)
                    if not os.path.islink(os.path.join(folder, n)))
    return found, unlisted


def _overview_unlisted(root):
    """A set-up project whose profile's `project.rules`, read as text, doesn't
    list the architecture overview. The full doctor decides by this too when
    it can't load the profile (#639), so the two reports always agree there."""
    text = _profile_text(root)
    return text is not None and not _lists_overview(text)


def _lists_overview(text):
    """The profile's `project.rules`, read as text, lists the architecture
    overview (a `#heading` and a leading `./` left out), as doctor reads it."""
    m = _PROJECT_TABLE.search(text)
    if not m:
        return False
    start = m.end()
    following = _FIRST_TABLE.search(text, start)
    body = text[start:following.start() if following else len(text)]
    rules = _RULES.search(body)
    if not rules:
        return False
    for rule in _array_strings(body, rules.end()) or ():
        part = rule.partition("#")[0].strip()
        if part and posixpath.normpath(part) == _OVERVIEW:
            return True
    return False


def _previews_line(root):
    """Whether the full doctor gives a Previews line in the checkout at
    `root`, as far as the profile's text can tell (#1144), the configs found
    through `wrangler_configs`: with a Wrangler config at the root, or a
    `[previews]` section (a path from `_statements` starting with it, a
    table's header, dotted keys or an inline table, when the profile's text
    reads as TOML, else `_has_previews`' read); and with a config only below
    the root, when the profile doesn't load (`_loads`), where the full
    doctor's line waits on it, or lists `[sensitive]` patterns, where its
    `preview_urls` line reads each config. A folder it couldn't list, with no
    config found, counts for nothing, as in the full doctor. Never raises."""
    configs = wrangler_configs(root)[0]
    if any("/" not in c for c in configs):
        return True
    text = _profile_text(root, strict=True)
    values = _statements(text) if text else None
    if _has_previews(root) if values is None else any(path[:1] == ("previews",) for path, _ in values):
        return True
    if not configs:
        return False
    return not _loads(text) or _lists_patterns(text)


def _loads(text):
    """Whether a profile with this text (`_profile_text`'s, read strictly)
    loads, as far as a text read can tell (#1144): it is there, as UTF-8 with
    no byte-order mark, reads as TOML (`_statements`), and gives a
    `project.name` that isn't empty and a `project.repo` the profile's own
    check takes (`REPO`, #1148), in a [project] table, as dotted keys or in an
    inline table. A key or a table given twice, or another value the check
    refuses, it can't see: the known difference the `_DOCTOR_LINES` comment
    names. Never raises."""
    if not text or text.startswith("\ufeff"):
        return False
    values = _statements(text)
    if values is None:
        return False
    got = dict((path, _value(text, at)) for path, at in values if path in (("project", "name"), ("project", "repo")))
    name, repo = got.get(("project", "name")), got.get(("project", "repo"))
    return isinstance(name, str) and bool(name) and isinstance(repo, str) and bool(REPO.fullmatch(repo))


def _lists_patterns(text):
    """The profile's `sensitive.patterns`, read as TOML roughly
    (`_statements`), in a [sensitive] table, as dotted keys or in an inline
    table, lists a pattern: a string that isn't empty, or an array holding a
    string, as `profile.parse` reads it."""
    values = _statements(text or "") or ()
    return any(path == ("sensitive", "patterns") and bool(_value(text, at)) for path, at in values)


def _statements(text):
    """The values in `text` read as TOML, roughly, without tomllib (#1144),
    each as its key's full path and where it starts: its table's path (from
    the header above it, `[[t]]`'s with None after it), then its own dotted
    key's, quoted parts read, and an inline table's keys followed into
    (`_value_end`); and each table's header, as its path and None. None when
    it doesn't read as TOML: it holds a control character TOML refuses
    (`_CONTROL`), or a line outside a value holds more than nothing (or only
    a comment), a table's header or `key = value`, each value reading as TOML
    reads one (`_value_end`), with at most a comment after it on its line.
    What only parsing sees (a key or a table given twice, a value of the
    wrong type) it misses. Never raises."""
    if _CONTROL.search(text):
        return None
    out, table, at, n = [], (), 0, len(text)
    while at < n:
        m = _NOTHING.match(text, at)
        if not m:
            m = _HEADER.match(text, at)
            if m:
                table = _key_path(m.group("table") or m.group("array"))
                out.append((table, None))
                table += () if m.group("table") else (None,)
        if m:
            at = m.end() + 1
            continue
        m = _ASSIGN.match(text, at)
        end = _value_end(text, m.end(), table + _key_path(m.group("key")), out) if m else -1
        m = _NOTHING.match(text, end) if end >= 0 else None
        if not m:
            return None
        at = m.end() + 1
    return out


def _key_path(key):
    """A dotted TOML key (`_DOTTED`'s) as the tuple of its parts, a quoted
    part read: `a . "b c"` is ("a", "b c")."""
    return tuple(_basic(p[1:-1]) if p[0] == '"' else p[1:-1] if p[0] == "'" else p for p in _KEY_PART.findall(key))


def _value(text, at):
    """The TOML value that starts at `at`: a string's text (`_string`), an
    array's strings (`_array_strings`), else None, as for a table's header
    (`at` None, `_statements`')."""
    if at is None:
        return None
    c = text[at]
    if c in "\"'":
        end = _string_end(text, at)
        return _string(text, at, end) if end >= 0 else None
    return _array_strings(text, at + 1) if c == "[" else None


def _value_end(text, at, path=(), out=None):
    """Where the TOML value that starts at `at` ends, as TOML reads it, or -1
    when it doesn't read as one (#1144): a string (`_string_end`); a date, a
    time, a number, inf, nan or a bool (`_BARE`'s, a date a day of the
    calendar); an array, its values split by commas, one after the last
    allowed, across lines, a comment in it skipped (`_comment_end`); or an
    inline table, its `key = value`s split by commas on its one line, none
    after the last. Each value in an array or an inline table is read the
    same way. With `out`, it adds to it the value, as (`path`, where it
    starts), and, for an inline table, each of its keys' values, followed
    into, their full paths after `path`; an array's values it doesn't. A
    loop, never recursion, so a deep array or inline table never exhausts
    the stack."""
    def skip(at, lines):  # past spaces and tabs, and in an array (`lines`) line breaks and comments too
        while True:
            at = (_SPACE_LINES if lines else _SPACE).match(text, at).end()
            if not lines or not text.startswith("#", at):
                return at
            at = _comment_end(text, at)

    def key(at, path):  # past an inline table's `key =` at `at`, and its key's full path; -1 for none
        m = _ASSIGN.match(text, at)
        return (m.end(), path + _key_path(m.group("key"))) if m else (-1, path)

    def bare(at):  # past a value `_BARE` reads at `at`, a date a day of the calendar; -1 for none
        m = _BARE.match(text, at)
        try:
            if m and m.group("year"):
                datetime.date(int(m.group("year")), int(m.group("month")), int(m.group("day")))
        except ValueError:
            return -1
        return m.end() if m else -1

    open_, arrays = [], 0  # the arrays and inline tables around `at`, innermost last: (`[` or `{`, its key's path)
    while at >= 0:
        # A value starts at `at`, its key's full path `path`.
        c = text[at:at + 1]
        if out is not None and not arrays:
            out.append((path, at))
        if c in ("[", "{"):
            at = skip(at + 1, c == "[")
            if not text.startswith("]" if c == "[" else "}", at):
                open_.append((c, path))
                arrays += c == "["
                if c == "{":
                    at, path = key(at, path)
                continue
            at += 1
        elif c in ('"', "'"):
            at = _string_end(text, at)
        else:
            at = bare(at)
        # A value ends at `at`: each array or inline table it ends closes, or goes on after a comma.
        while at >= 0 and open_:
            b, path = open_[-1]
            at = skip(at, b == "[")
            if text.startswith(",", at):
                at = skip(at + 1, b == "[")
                if b == "{":
                    at, path = key(at, path)
                    break
                if not text.startswith("]", at):  # a comma after an array's last value allowed
                    break
            elif not text.startswith("]" if b == "[" else "}", at):
                return -1
            at += 1
            open_.pop()
            arrays -= b == "["
        else:
            return at
    return -1


def _string_end(text, at, lenient=False):
    """Where the TOML string whose quote is at `at` ends, after its closing
    quotes, as TOML reads it: a basic string's escapes (`_ESCAPE`'s), and a
    multi-line string's last quotes (up to two) before the three; -1 when it
    doesn't end, a one-line string meets its line's end, or a basic string
    holds an escape TOML doesn't know, which, with `lenient`, it skips
    instead, its backslash and the character after it. The one read
    of a string's end (#1144): `_value_end`, `_array_strings` and `_value`
    read through it."""
    c, n = text[at], len(text)
    quote = c * 3 if text.startswith(c * 3, at) else c
    j = at + len(quote)
    while not text.startswith(quote, j):
        if j >= n or (len(quote) == 1 and text[j] == "\n"):
            return -1
        if c == '"' and text[j] == "\\":
            m = _ESCAPE.match(text, j)
            if m and not (len(quote) == 1 and m.group(4)):
                j = m.end()
            elif lenient:
                j += 2
            else:
                return -1
            continue
        j += 1
    j += len(quote)
    extra = 0
    while len(quote) == 3 and extra < 2 and text.startswith(c, j):  # a string's last quotes, before the three
        j, extra = j + 1, extra + 1
    return j


def _comment_end(text, at):
    """Where the comment whose `#` is at `at` ends: at its line break, or the
    text's end. `_value_end` and `_array_strings` skip one through it."""
    end = text.find("\n", at)
    return len(text) if end < 0 else end


def _array_strings(text, at):
    """The strings in the TOML array whose `[` ends at `at`: `#` comments
    outside strings skipped (`_comment_end`), each string ending where
    `_string_end` says, an escape TOML doesn't know skipped (its `lenient`),
    and the array ending at the first `]` outside a string. A basic string's
    escapes read as JSON reads them, the string kept as written when one
    isn't JSON's (`_string`'s `lenient`), as `_lists_overview` read
    `project.rules` before #1144; what changed is where a multi-line string
    ends, now as TOML reads it: after an escaped quote, and after its last
    quotes before the three. None when it doesn't end, or a string in it
    doesn't, since the full doctor can't read such a profile either."""
    out = []
    i, n = at, len(text)
    while i < n:
        c = text[i]
        if c == "]":
            return out
        if c == "#":
            i = _comment_end(text, i)
        elif c in "\"'":
            end = _string_end(text, i, lenient=True)
            if end < 0:
                return None
            out.append(_string(text, i, end, lenient=True))
            i = end
        else:
            i += 1
    return None


def _string(text, at, end, lenient=False):
    """The text of the TOML string from its quote at `at` to `end`
    (`_string_end`'s): a multi-line one's first line break left out, a basic
    one's escapes read (`_basic`); with `lenient` (`_array_strings`'), read
    as JSON reads them instead, the string kept as written when one isn't
    JSON's, as `_lists_overview` read `project.rules` before #1144."""
    c = text[at]
    three = text.startswith(c * 3, at)
    raw = text[at + 3:end - 3] if three else text[at + 1:end - 1]
    if three:
        raw = raw[2:] if raw.startswith("\r\n") else raw[1:] if raw.startswith("\n") else raw
    if c != '"':
        return raw
    if not lenient:
        return _basic(raw)
    try:
        return json.loads('"' + raw + '"', strict=False)
    except ValueError:
        return raw


def _basic(raw):
    """A TOML basic string's text, its escapes read as TOML reads them
    (`_ESCAPE`'s, #1144), one TOML doesn't know kept as written."""
    def read(m):
        short, code = m.group(1), m.group(2) or m.group(3)
        if short:
            return _SHORT_ESCAPES[short]
        return chr(int(code, 16)) if code else ""
    return _ESCAPE.sub(read, raw)


def _doctor_line(group, id_, status, message, fix, wording):
    return {"group": group, "id": id_, "status": status, "message": message.pick(wording), "fix": fix.pick(wording), "offer": None}


def _doctor_order(lines):
    """As doctor.order: grouped, the group with the most serious line first
    (ties in group order), the most serious line first within a group."""
    rank = _DOCTOR_STATUSES.index
    groups = {}
    for ln in lines:
        groups.setdefault(ln["group"], []).append(ln)
    for g in groups.values():
        g.sort(key=lambda ln: rank(ln["status"]))  # stable: check order within a status
    names = sorted(groups, key=lambda g: (min(rank(ln["status"]) for ln in groups[g]), _DOCTOR_GROUPS.index(g)))
    return [ln for g in names for ln in groups[g]]


def _doctor_report(root, env, version):
    """The report as the full doctor's `--json` gives it. With no root it
    reads no file: experience from the environment alone, and the vendored
    mode's lines."""
    level, source = _experience(root, env)
    wording = level or "new"
    plugin = bool(root) and not os.path.exists(os.path.join(root, ".claude", "workflow", "lock.json"))
    mode = "plugin" if plugin else "vendored"
    wrangler = bool(root) and _previews_line(root)
    architecture = bool(root) and os.path.isdir(os.path.join(root, _ARCH_DIR))
    overview = bool(root) and plugin and _overview_unlisted(root)
    until = "until `python3` is {} or newer".format(NEEDS)
    lines = [_doctor_line("Your computer", "computer.python3", "gap", _Words(
        "The Python running this check (`python3`) is version {}, but the kit needs {} or newer, so its hooks fall back to a "
        "simpler mode and this check gives only a short report.".format(version, NEEDS),
        "`python3` here is {}; the kit needs {}+ (the hooks run their fallback, and doctor gives this short report).".format(version, NEEDS),
    ), _Words(
        "Install Python {} or newer (from python.org, or `brew install python` on a Mac), then open a new terminal, "
        "start a new Claude session and run this check again with `python3`.".format(NEEDS),
        "Put Python {}+ first on the PATH as `python3`, start a new session, then rerun doctor with it.".format(NEEDS),
    ), wording)]
    for group, id_, only_in, what in _DOCTOR_LINES:
        if only_in in (None, mode) or (only_in == "wrangler" and wrangler) or (only_in == "architecture" and architecture) \
                or (only_in == "overview" and overview):
            lines.append(_doctor_line(group, id_, "cant_check", _Words(
                "Can't check {} {}.".format(what.new, until),
                "{} unchecked {}.".format(what.developer, until),
            ), _Words(
                "First install a newer Python (see the Python line), then run this check again.",
                "Needs computer.python3 fixed first.",
            ), wording))
    lines = _doctor_order(lines)
    counts = {s: sum(ln["status"] == s for ln in lines) for s in _DOCTOR_STATUSES}
    return {
        "experience": {"level": level, "source": source, "default": None},
        "wording": wording,
        "counts": counts,
        "strict_ok": not (counts["gap"] or counts["cant_check"]),
        "lines": lines,
        "merge_queue": None,
    }


def _wrap(text, width, first, rest):
    return textwrap.wrap(text, width, initial_indent=first, subsequent_indent=rest, break_long_words=False, break_on_hyphens=False)


def _plural(n, status):
    return "{} {}".format(n, _DOCTOR_LABELS[status]) + ("s" if n != 1 and status in ("gap", "note") else "")


def _doctor_text(r, width=100):
    """As doctor.text shows it (no line here has an offer)."""
    c = r["counts"]
    width = max(40, width)
    out = _wrap("Workflow doctor: " + ", ".join(_plural(c[s], s) for s in _DOCTOR_STATUSES if c[s] or s == "gap"), width, "", "")
    group = None
    for ln in r["lines"]:
        if ln["group"] != group:
            group = ln["group"]
            out += ["", group]
        out += _wrap(ln["message"], width, "  [{}] ".format(_DOCTOR_LABELS[ln["status"]]), " " * 6)
        if ln["fix"]:
            out += _wrap(ln["fix"], width, " " * 6 + ("Next: " if ln["status"] in ("note", "fine") else "Fix: "), " " * 8)
    return "\n".join(out)
