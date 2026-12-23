"""`workflow`: the kit's command line. Python 3.11+, standard library only.

    workflow profile check
    workflow status [--issues F --prs F | --fetch] [--json]
    workflow doctor [--claude-version VERSION] [--rulesets F] [--repo F] [--environments F] [--runs F] [--checks F] [--prs F] [--org F] [--ci F] [--commits F] [--now TIME] [--json] [--strict]      (what's set up and what isn't; changes nothing)
    workflow protection --rulesets F [--repo F] [--base BRANCH] [--json]
    workflow protection --protect --repo F [--base BRANCH] [--check NAME ...] [--json]
    workflow protection --require-checks F --check NAME [--check NAME ...] [--json]
    workflow protection --merge-queue F --doctor F [--timeout MINUTES] [--json]
    workflow protection --checks-ran F [--statuses F] --rulesets F --repo F [--base BRANCH] [--json]
    workflow version [--fresh] [--json] | --repo | --starter
    workflow ready [--issues F --prs F | --fetch] [--permissions F] [--exclude 1,2] [--only 1,2] [--override 3] [--first 7,5] [--running-area A ...] [--slots N] [--json]
    workflow charter defaults [--unprotected] | validate F [--approved] [--unprotected] [--queue on|off] | markdown F [--tickets 13:area,143:-] [--estimate F] | diff OLD NEW | reuse OLD | pin-plan F | questions [--unprotected] [--queue on|off]
    workflow charter estimate F [--tickets N | 13:area,143:-] [--runs F] [--security 13,143] [--now ISO] [--json]
    workflow charter splice --body F --charter F [--out F] [--tickets 13:area,143:-] [--estimate F]
    workflow state init --charter F --run-id ID [--by-hand N] [--read-through ID] [--queue on|off] | get --body F | put --body F --state F [--out F] | patch --body F --patch F [--out F]
                   | drop --body F --ticket N --head SHA --answer A --out F | queue --body F --queue on|off --out F
    workflow render --template F --ticket F --charter F --slots F --tracking N [--by-hand N] [--out F] [--print]
    workflow comments --file F [--owner LOGIN] [--since-id N]
    workflow merge-check --pr F --files F --commits F --checks F --rulesets F --threads F --reviews F --comments F --permissions F --compare F [--preview F] [--asker LOGIN] [--review-rounds N] [--review-passes N|until-clean] [--small-max-lines N] [--small-max-files N] [--json]
    workflow merge-check ... [--recorded F]      (a pull request of research notes, after the look at a fix: its own changes at that record's commit)
    workflow merge-check --fetch N [any of the files above] [--charter F --check-logs DIR] [--asker LOGIN] [--review-rounds N] [--review-passes N|until-clean] [--small-max-lines N] [--small-max-files N] [--json]
    workflow preview --comments F --checks F --sha SHA [--json] | --fetch N [any of those] [--json]
    workflow briefing verify --file F
    workflow index reads --base REF [--paths P ...] [--json]      (the architecture overview, then the pages a change's files, and the paths given, read; changes nothing)
    workflow index pages [--json]      (every architecture page: its file, Covers: globs, interface and helpers)
    workflow graph cites ID... --issues F --prs F | --fetch [--json]      (what rests on a decision: the passages at origin/<base> and the open issues citing #n or ADR:NNNN; writes nothing but the base branch's fetch)
    workflow research fingerprint URL --page F | --fetch [--saved F --fingerprints F] [--json]      (a page's paragraphs and their SHA-256; writes only the two files given, both or neither)
    workflow research check --note F [--page URL F ...] [--fetch] [--json]      (a note's key sources against their fingerprints; writes nothing)
    workflow research notes [--dir DIR] [--json]      (the research notes marked current)
    workflow research stakes --comments F --permissions F [--issues F] | --fetch [--json]      (every past stakes judgement, one per line)
    workflow research estimate --comments F --permissions F [--issues F] | --fetch [--agents N] [--json]      (a study's agents and rough token count, from past full studies)
    workflow review-record --kind round|pass --round N --commit SHA --reviewers NAMES --clean|--not-clean [--base BRANCH]      (with the hashes of the PR's own changes at SHA)
    workflow review-record --kind round|pass --round N --commit SHA --reviewers NAMES --findings F [--base BRANCH]      (a rule=2 record: its result worked out from the findings file's marks)
    workflow review-record [--kind spec] --round N --body F --reviewers spec,correctness --clean|--not-clean      (a spec's review, keyed to its body's SHA-256)
    workflow review-record --kind research --round 1|2 --commit SHA --reviewers research --clean|--not-clean [--base BRANCH]      (a research check, round 1, or the look at a fix, round 2, on a pull request of research notes; with the hashes)
    workflow review-record --measure --commit SHA [--base BRANCH] [--small-max-lines N] [--small-max-files N]      (the diff against the small threshold; no record)
    workflow hand-off --commit SHA --round N --passes N [--record F] [--tickets 415,416]      (the hand-off comment a session posts on its pull request for a fresh session)
    workflow pr-template [--existing FILE]      (prints the file to write; exits 3 for a folder of templates)
    workflow adopt --owner LOGIN --repo OWNER/NAME --name NAME [--project DIR]      (a copy of the starter made yours)
    workflow evidence [--suite NAME ... | --all] [--base-count N | --base-ref BRANCH] [--fresh] [--allow-dirty]
        (with --base-ref and commands.select_suites, only the suites the changed files need)
    workflow repair
    workflow vendor install|update [--kit DIR] [--mattpocock DIR | --no-mattpocock] [--project DIR] [--adopt] [--strict-pin]
        (--kit defaults to the checkout this CLI runs from: give it when running a project's vendored copy)
    workflow vendor verify [--project DIR] [--strict] | resolve [--keep] PATH [--project DIR]
    workflow hook guard|gate|context|repair      (reads the hook's JSON on stdin)
"""

from __future__ import annotations

import argparse
import json
import contextlib
import io
import os
import re
import shutil
import signal
import time
import subprocess
import sys
import threading
from datetime import date
from pathlib import Path

_STARTED = time.monotonic()  # the guard's time budget counts from here, before the kit's modules load

from . import adopt as adopt_mod
from ._old_python import _drop
from . import architecture as architecture_mod
from . import charter as charter_mod
from . import context as context_mod
from . import doctor as doctor_mod
from . import estimate as estimate_mod
from . import evidence as evidence_mod
from . import fetch as fetch_mod
from . import findings as findings_mod
from . import _old_python, fallback, gitnames
from . import gate as gate_mod
from . import graph as graph_mod
from . import guard as guard_mod
from . import handoff as handoff_mod
from . import issues as issues_mod
from . import merge as merge_mod
from . import own_changes as own_changes_mod
from . import posts as posts_mod
from . import presets as presets_mod
from . import previews as previews_mod
from . import pr_template as pr_template_mod
from . import protection as protection_mod
from . import render as render_mod
from . import repair as repair_mod
from . import research as research_mod
from . import research_records as research_records_mod
from . import reviews as reviews_mod
from . import small as small_mod
from . import roles
from . import state as state_mod
from . import status as status_mod
from . import updates as updates_mod
from . import vendor as vendor_mod
from .profile import PROFILE_PATH, REPO_CONTROL, ProfileError, code_rule, load, missing, project_root, resolve_experience, unreadable

KIT_ROOT = Path(__file__).resolve().parents[2]


_CLOSED = "it is closed"  # standard input's reason, closed


class InputUnreadable(OSError):
    """A file given to a command that can't be read (#687): its OSError's errno,
    reason and file name as they were, so a command that catches OSError words
    it as before; `main` refuses any other in one line (`_read_refusal`).
    Standard input closed, or no path given, has no errno: its text is
    "standard input (-) is closed" or "no path was given", never
    `[Errno None] ...`. A `--issues` or `--prs` file `_issues_file` read but
    can't take (#757) has none either: its text is its reason."""

    def __str__(self) -> str:
        if self.errno is not None:
            return super().__str__()
        return "standard input (-) is closed" if self.filename == "-" and self.strerror == _CLOSED else self.strerror


class InputNotText(UnicodeDecodeError):
    """A file given to a command that isn't UTF-8 text (#687): its decode error
    as it was, and the path given, `main`'s one line as `InputUnreadable`'s."""

    path = ""


def _read(path: str) -> str:
    """A file's text, or standard input's for `-`. A file that can't be read
    raises `InputUnreadable`, one that isn't UTF-8 text `InputNotText`."""
    try:
        if not path:  # `Path("")` is the folder `.`
            raise InputUnreadable(None, "no path was given", "")
        if path == "-":
            if sys.stdin is None:
                raise InputUnreadable(None, _CLOSED, "-")
            return sys.stdin.buffer.read().decode("utf-8")  # its bytes: Python's own reading lets bad ones through
        return Path(path).read_text(encoding="utf-8")
    except InputUnreadable:
        raise
    except OSError as e:
        raise InputUnreadable(e.errno, e.strerror or str(e), path) from e
    except UnicodeDecodeError as e:
        err = InputNotText(e.encoding, e.object, e.start, e.end, e.reason)
        err.path = path
        raise err from e


def _read_refusal(e: InputUnreadable | InputNotText) -> str:
    """`main`'s one line for a file `_read` couldn't read, naming it."""
    path = e.path if isinstance(e, InputNotText) else e.filename
    name = "standard input (-)" if path == "-" else "the file" if not path else f"`{reviews_mod._shown(path, len(str(path)))}`"
    return f"workflow: can't read {name}: " + ("it isn't UTF-8 text" if isinstance(e, InputNotText) else e.strerror)


def _json(path: str):
    return json.loads(_read(path))


def _issues_file(path: str, what: str) -> list[dict]:
    """A `--issues` or `--prs` file (`what`: "issues" or "pull requests"), as
    the GitHub API lists them: a list of objects with a number, or
    `--paginate --slurp`'s pages of them, flattened. A file that isn't JSON,
    or isn't such a list (GitHub's error object, say), raises
    `InputUnreadable` with no errno, so `main` refuses it in one line (#757):
    JSON text read as doctor reads it (`doctor._parse_json`), its reason."""
    value, why = doctor_mod._parse_json(_read(path).removeprefix("﻿"))
    if why:
        raise InputUnreadable(None, why, path)
    why = _not_a_list(value, what, deepest=2, each=lambda x: doctor_mod._number(x) is not None)  # the list, and the pages in it
    if why:
        raise InputUnreadable(None, why, path)
    return _fetch_items(value)


def _stdin_taken(flag: str | None, owner: str) -> str:
    """Why `--<flag>`'s `-` can't be read: standard input (-) is already
    `--<owner>`'s, and can be read once. The one place for these words:
    `_stdin_taken_line`, `_json_inputs` (no flag) and `ready`'s
    `--permissions` give them through it (#794)."""
    why = f"standard input (-) is already --{owner}'s: only one file can be read from it"
    return f"--{flag}: {why}" if flag else why


def _stdin_taken_line(cmd: str, issues_path: str, prs_path: str) -> str | None:
    """The one line `workflow <cmd>` refuses `--issues -` and `--prs -` with
    (#794), or None: standard input can be read once, so `--issues`'s read
    left `--prs` nothing and `_read` said "it is empty". Checked before
    either is read, in `_stdin_taken`'s words."""
    if issues_path == "-" and prs_path == "-":
        return f"workflow {cmd}: {_stdin_taken('prs', 'issues')}"
    return None


def _not_a_list(value, what: str, deepest: int | None = None, each=None) -> str | None:
    """Why `value`, JSON as read, isn't a list of `what` ("issues" or "pull
    requests"), or None: the reason `_issues_file` gives a file (#757) and
    `_fetch` gives each page `gh` gives (#789). A list is one when nothing in
    it, however its lists nest, is anything but an object; with `deepest`,
    its lists nest no deeper than that (as `_fetch_items` counts it), and
    with `each`, every object passes it (a file's whole-number number).
    Any other list is "a list holding something other than" them; anything
    else is named by its kind, GitHub's error object with its message,
    escaped and cut to 80 characters (`reviews._shown`)."""
    if isinstance(value, list):
        try:
            entries = _fetch_items(value, deepest=deepest, only_objects=True)
        except (TooDeep, NotAnObject):
            entries = None
        if entries is not None and (each is None or all(each(x) for x in entries)):
            return None
        kind = f"a list holding something other than {what}"
    elif isinstance(value, dict):
        message = value.get("message")
        kind = "a JSON object" + (f', GitHub\'s message "{reviews_mod._shown(message, 80)}"' if isinstance(message, str) else "")
    else:
        kind = "a string" if isinstance(value, str) else "true or false" if isinstance(value, bool) else "null" if value is None else "a number"
    return f"it isn't a list of {what} (it is {kind})"


def _out(obj) -> None:
    print(json.dumps(obj, indent=2) if not isinstance(obj, str) else obj)


def _escaped(text: str, encoding: str | None) -> str:
    """`text` with each character `encoding` can't take written as Python's
    backslash escape (`\\U0001f600`, `\\u2026`, `\\xe4`), the rest as it is; in
    ASCII, escaped the same way, for no encoding or one Python can't round-trip."""
    try:
        return text.encode(encoding or "ascii", "backslashreplace").decode(encoding or "ascii")
    except (LookupError, UnicodeError):
        return text.encode("ascii", "backslashreplace").decode("ascii")


def _taken(c: str, encoding: str | None, errors: str) -> bool:
    """Whether an output in `encoding` (ASCII for none) with the error handler
    `errors` writes `c` rather than refusing it."""
    try:
        c.encode(encoding or "ascii", errors)
    except (LookupError, UnicodeError):
        return False
    return True


def _write_text(write, stream, text: str):
    """The one rule for a command's text meeting an output that can't take a
    character (#1067): `text` is written as it is, and only where the output
    refuses a character (`UnicodeEncodeError`) is it written again, each
    character the output's encoding with its own error handler refuses through
    `_escaped`, the rest as it is for the handler to write. So an output with
    its own error handler keeps it (`replace` gives `?`, `surrogateescape` the
    raw byte), a strict one gets the escapes, and the command's exit code is
    unchanged. `write` writes to `stream`, whose `encoding` and `errors` name
    what it takes; a text stream encodes the whole text before writing any of
    it, so nothing is written twice."""
    try:
        return write(text)
    except UnicodeEncodeError:
        encoding = getattr(stream, "encoding", None)
        errors = getattr(stream, "errors", None) or "strict"
        return write("".join(c if _taken(c, encoding, errors) else _escaped(c, encoding) for c in text))


def _print_text(text: str, file=None) -> None:
    """Print a command's text through `_write_text`, on any stream: standard
    output inside `main` or not, so a cp1252 or ASCII output never ends the
    command in a traceback (#786), and an output with its own error handler
    keeps it (#1067). A stream that names no encoding takes the text as it is;
    no stream at all (`sys.stdout` None) takes nothing, as with `print`."""
    stream = sys.stdout if file is None else file
    if stream is None:
        return
    _write_text(stream.write, stream, text)
    stream.write("\n")


class _OutputError(Exception):
    """Standard output couldn't be written; its `OSError` is the cause."""


class _Stdout:
    """Standard output while `main` runs a command (#328): text is written
    through `_write_text` (#1067), and a failed write raises `_OutputError`,
    told apart from the command's own `OSError`s; its byte `buffer` too."""

    def __init__(self, stream):
        self._stream = stream

    def __getattr__(self, name):
        return getattr(self._stream, name)

    @property
    def buffer(self):
        return _Stdout(self._stream.buffer)

    def write(self, s):
        return _write_text(lambda t: self._do("write", t), self._stream, s)

    def flush(self):
        return self._do("flush")

    def _do(self, name, *args):
        try:
            return getattr(self._stream, name)(*args)
        except OSError as e:
            raise _OutputError() from e


class _Nowhere(io.TextIOBase):
    """Standard output while `main` runs a command with none (#1066): descriptor
    1 closed at start leaves `sys.stdout` None, and what a command writes, text
    or its byte `buffer`'s bytes, goes nowhere, as `print` already sends it."""

    def writable(self):
        return True

    def write(self, s):
        return len(s)

    @property
    def buffer(self):
        return _NowhereBytes()


class _NowhereBytes(io.RawIOBase):
    """`_Nowhere`'s byte `buffer`."""

    def writable(self):
        return True

    def write(self, b):
        return len(b)


# How deep `_fetch` reads lists: `--paginate --slurp`'s pages of items, as
# `_fetch` wraps them, are three; past this, it isn't what `gh` prints (#788).
# It counts that wrapping list, so `gh`'s own output is read up to 7 deep.
FETCH_DEPTH = 8
# What `_fetch`'s refusals suggest instead.
FETCH_INSTEAD = "fetch them with the GitHub MCP tools and give --issues and --prs files instead"


class FetchUnreadable(SystemExit):
    """`_fetch`'s refusal of output `gh` gave with exit 0 that it can't read
    (#788): `gave`, what it names ("the issues `gh api repos/<repo>/issues`
    gave"), and `why`, for a caller with its own wording (`state join`); as a
    SystemExit, the one `workflow:` line the command prints, exit 1."""

    def __init__(self, gave: str, why: str):
        self.gave, self.why = gave, why
        super().__init__(f"workflow: can't read {gave}: {why} ({FETCH_INSTEAD})")


class GhNotRun(SystemExit):
    """`_fetch`'s refusal when `gh` couldn't be run at all (#857, #809): none
    on the PATH (`fetch.NOT_INSTALLED`), or one the system won't start (`couldn't
    run gh: <why>`), in `fetch.not_run`'s words. `said`, ``can't run `gh api
    repos/<repo>/issues`: <why>``, is there for a caller with its own wording
    (`state join`); as a SystemExit, the one `workflow:` line the command
    prints, exit 1."""

    def __init__(self, said: str):
        self.said = said
        super().__init__(f"workflow: {said} ({FETCH_INSTEAD})")


class TooDeep(ValueError):
    """`_fetch_items` met lists nested deeper than its `deepest`."""


class NotAnObject(ValueError):
    """`_fetch_items` met, with `only_objects`, something that is neither a
    list nor an object."""


def _gave(repo: str, what: str) -> str:
    """What `_fetch` read, as its refusals name it: the repo shown escaped
    (`reviews._shown`), so the line stays one line (#775)."""
    shown = reviews_mod._shown(repo, len(repo))
    return f"the issues `gh api repos/{shown}/issues` gave" if what == "issues" else f"the pull requests `gh api repos/{shown}/pulls` gave"


def _fetch(repo: str, what: str) -> list[dict]:
    """Through `gh api` (the GitHub CLI, or Claude Code's built-in client).

    `--paginate --slurp` gives a list of pages; a client without `--slurp`
    prints the pages one after another, which are decoded one by one. Where a
    cloud session's proxy refuses the next-page link (#568), the pages are
    read one at a time (`fetch.by_page`). The issues list keeps its pull
    requests: readiness resolves a PR blocker by them. Output that isn't
    JSON, holds a number too long or nests lists too deeply raises
    `FetchUnreadable` (#788), with `--slurp` or without: read as JSON with
    `doctor._parse_json`, the reader `_issues_file` uses (an old `gh`'s
    pages one after another with `posts.decode_values`), its pages
    flattened without recursion. Read page by page, only lists nested too
    deeply that Python's own reader can read raise it; that route's other
    refusals are #810's. On every route, output that isn't a list of
    objects, or pages of them, raises it too, with the reason
    `_issues_file` gives a file (`_not_a_list`, #789): `--slurp`'s checked
    whole, as a file is, and each page an old `gh` prints or read one at a
    time on its own. A `gh api … failed` line shows the repo through
    `reviews._shown`, as `_gave` does, here and in `fetch.by_page`'s own
    message, so it stays one line (#792). A `gh` that can't be run (none on
    the PATH, or one the system won't start) raises `GhNotRun` (#857, #809),
    in `fetch.not_run`'s words.
    """
    query = "issues?state=all&per_page=100" if what == "issues" else "pulls?state=open&per_page=100"
    path = f"repos/{repo}/{query}"
    raw, shown = f"repos/{repo}/", f"repos/{reviews_mod._shown(repo, len(repo))}/"

    def failed(why: str) -> SystemExit:
        return SystemExit(f"gh api {shown}{query} failed: {why.replace(raw, shown)[:300]}\nFetch with the GitHub MCP tools instead and pass --issues/--prs files.")

    def by_page() -> list:
        try:
            return fetch_mod.by_page(path)
        except fetch_mod.GhError as e:
            raise failed(str(e)) from None

    def items(pages: list) -> list[dict]:
        """The objects in `pages`, each value as `gh` printed it, once each is
        a list of objects, or pages of them (#789), and its lists nest no
        deeper than `FETCH_DEPTH` (#788)."""
        for page in pages:
            why = _not_a_list(page, "issues" if what == "issues" else "pull requests")
            if why:
                raise FetchUnreadable(_gave(repo, what), why)
        try:
            return _fetch_items(pages, deepest=FETCH_DEPTH)
        except TooDeep:
            raise FetchUnreadable(_gave(repo, what), "it is nested too deeply to read") from None

    def gh(*flags: str) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(["gh", "api", *flags, path], capture_output=True, text=True)
        except OSError as e:
            why = fetch_mod.not_run(e)
            noun = "issues" if what == "issues" else "pulls"
            raise GhNotRun(f"can't run `gh api repos/{reviews_mod._shown(repo, len(repo))}/{noun}`: {why}") from None

    p = gh("--paginate", "--slurp")
    if p.returncode == 0:
        value, why = doctor_mod._parse_json(p.stdout if p.stdout.strip() else "[]")  # no output: no pages
        if why:
            raise FetchUnreadable(_gave(repo, what), why)
        return items([value])  # its pages in one list, checked whole as `_issues_file` checks a file's
    if fetch_mod.numeric_refused(p, path):
        return items(by_page())
    if "slurp" not in (p.stderr + p.stdout).lower():
        raise failed(p.stderr.strip())
    p = gh("--paginate")
    if fetch_mod.numeric_refused(p, path):
        return items(by_page())
    if p.returncode:
        raise failed(p.stderr.strip())
    try:
        pages = posts_mod.decode_values(p.stdout)
    except posts_mod.CommentsError as e:
        raise FetchUnreadable(_gave(repo, what), f"it can't be read ({e})") from None
    return items(pages)


def _unnumbered(items: list[dict], what: str) -> str | None:
    """Why `_fetch`'s `items` (`what`, as the refusal names them) can't be
    read, or None: each needs a whole-number `number` (`doctor._number`), as
    `_issues_file` asks of a file's (#775)."""
    n = sum(doctor_mod._number(x) is None for x in items)
    return f"{what}: {n} of {len(items)} {'has' if n == 1 else 'have'} no whole-number number" if n else None


def _unnumbered_line(repo: str, issues: list[dict], prs: list[dict]) -> str | None:
    """The one `workflow:` line refusing `_fetch`'s issues or pull requests
    from `repo` when any has no whole-number number (`_unnumbered`), the
    issues named first, or None: what `status --fetch` (#775) and `ready
    --fetch` (#790) print on standard error before exiting 1."""
    why = _unnumbered(issues, _gave(repo, "issues")) or _unnumbered(prs, _gave(repo, "pulls"))
    return f"workflow: can't read {why} ({FETCH_INSTEAD})" if why else None


def _fetch_items(values, deepest: int | None = None, only_objects: bool = False) -> list[dict]:
    """The objects in `_fetch`'s pages, in order, however deep the lists nest,
    read without recursion (#788). With `deepest`, lists nested deeper than
    that raise `TooDeep`; with `only_objects`, anything in them that isn't a
    list or an object raises `NotAnObject` (#789), where it is otherwise left
    out."""
    items: list[dict] = []
    done = object()
    stack = [(iter([values]), 0)]  # each list being read, and how deep it is
    while stack:
        it, depth = stack[-1]
        v = next(it, done)
        if v is done:
            stack.pop()
        elif isinstance(v, list):
            if deepest is not None and depth >= deepest:
                raise TooDeep(f"lists nested deeper than {deepest}")
            stack.append((iter(v), depth + 1))
        elif isinstance(v, dict):
            items.append(v)
        elif only_objects:
            raise NotAnObject(f"{type(v).__name__} in the lists")
    return items


# ---------- commands ----------


def cmd_profile(a) -> int:
    from . import profile as profile_mod

    prof = load()
    warnings = profile_mod.check(prof)
    _out({"ok": True, "warnings": warnings, **profile_mod.summary(prof)})
    for w in warnings:
        print(f"warning: {issues_mod.escape_unprintable(w)}", file=sys.stderr)
    return 0


def cmd_ready(a) -> int:
    prof = load(required=False)
    try:
        exclude = issues_mod.parse_numbers(a.exclude)
        only = issues_mod.parse_numbers(a.only) if a.only is not None else None
        overrides = issues_mod.parse_numbers(a.override)
        first = issues_mod.parse_number_list(a.first)
        if only is not None and not only:
            raise ValueError("--only was given no ticket numbers")
    except ValueError as e:
        print(f"workflow ready: {e} (give numbers separated by commas, e.g. 13,#143)", file=sys.stderr)
        return 2
    if a.fetch:
        if not prof:
            raise SystemExit("--fetch needs a profile (project.repo)")
        issues, prs = _fetch(prof.repo, "issues"), _fetch(prof.repo, "pulls")
        refused = _unnumbered_line(prof.repo, issues, prs)  # as `status --fetch` refuses them (#790)
        if refused:
            print(refused, file=sys.stderr)
            return 1
    else:
        if not a.issues or not a.prs:
            raise SystemExit("give --issues and --prs (JSON files, as the GitHub API returns them), or --fetch")
        refused = _stdin_taken_line("ready", a.issues, a.prs)
        if refused:
            print(refused, file=sys.stderr)
            return 1
        issues, prs = _issues_file(a.issues, "issues"), _issues_file(a.prs, "pull requests")  # as `status` reads them (#779)
    # Each field of the wrong type left out, as `status` reads it (#780); a
    # summary's count of the wrong type alone, so a parent stays a parent.
    issues, prs = [status_mod.as_read(i, by_count=True) for i in issues], [status_mod.as_read(p, by_count=True) for p in prs]
    verdicts = issues_mod.readiness(
        issues,
        prs,
        exclude=exclude,
        repo=prof.repo if prof else None,
        areas=list(prof.areas) if prof else None,
        protected=list(prof.protected_paths) if prof else None,
        bar_areas=list(prof.bar_areas) if prof else None,
    )
    if only is not None:
        missing = sorted(only - {v.number for v in verdicts})
        verdicts = [v for v in verdicts if v.number in only]
        for n in missing:
            print(f"workflow ready: #{n} isn't an open ready-for-agent build ticket", file=sys.stderr)
    stdin_for = None if a.fetch else "issues" if a.issues == "-" else "prs" if a.prs == "-" else None
    _note_unreviewed_specs(verdicts, issues, prs, prof.repo if prof else None, a.permissions, stdin_for)
    slots = a.slots if a.slots is not None else (prof.max_parallel if prof else 2)
    running = [r.strip().casefold() for r in a.running_area or [] if r and r.strip()]
    start = issues_mod.startable(verdicts, running, max(0, slots), overrides=overrides, first=first)
    if a.json:
        _out(
            {
                "ready": [v.__dict__ for v in verdicts if v.ready],
                "not_ready": [v.__dict__ for v in verdicts if not v.ready],
                "start_now": [v.number for v in start],
            }
        )
    else:
        # Each title, area, reason and note through `escape_controls`: a
        # control character in one is shown as its escape, so each ticket stays
        # on its own line (#797). Then each line through `escape_surrogates`: a
        # lone surrogate is shown as its escape, never a traceback (#785).
        # Each line printed through `_print_text`: a character the output's
        # encoding can't take is written as its backslash escape (#802).
        esc, ctl = issues_mod.escape_surrogates, issues_mod.escape_controls
        for v in verdicts:
            mark = "READY" if v.ready else "wait "
            why = "" if v.ready else " — " + "; ".join(ctl(r) for r in v.reasons)
            _print_text(esc(f"{mark} #{v.number} [{ctl(v.area or '-')}] {ctl(v.title)}{why}"))
            for note in v.notes:
                _print_text(esc(f"      note: {ctl(note)}"))
        _print_text("start now: " + (", ".join(f"#{v.number}" for v in start) or "nothing"))
    return 0


def _note_unreviewed_specs(verdicts, issues, prs, repo: str | None, permissions_file: str | None, stdin_for: str | None) -> None:
    """`ready`'s note on a ready ticket whose spec has no clean review (#234):
    a spec's comments not carried in the issues file are fetched with `gh`,
    and their authors' permissions come from `--permissions F` or `gh`. Once
    `gh` is missing or times out, it isn't called again: the specs left get
    the "couldn't read" note at once, so `ready` never waits on it spec by spec.
    `stdin_for` names the flag that already read standard input, if any."""
    gh_down: list[str] = []  # why `gh` can't be used any more, once known
    given: list = []  # the --permissions file's (JSON, why it can't be read), read once
    token: dict = {}  # the token's own login and permission, read once (`permissions_of`)

    def gh(what: str, call):
        if gh_down:
            raise issues_mod.SpecReviewsUnread(f"{what}: gh wasn't asked, since an earlier call failed: {gh_down[0]}")
        try:
            return call()
        except fetch_mod.GhError as e:
            down = [m for m in (fetch_mod.NOT_INSTALLED, fetch_mod.TIMED_OUT) if m in str(e)]  # also after a proxy's refusal
            gh_down.extend(down[:1])
            raise issues_mod.SpecReviewsUnread(f"{what}: {e}") from None

    def comments(number: int):
        if not repo:
            raise issues_mod.SpecReviewsUnread("its comments: no project.repo to fetch them from")
        return gh("its comments", lambda: fetch_mod.spec_comments(repo, number))

    def permissions(logins: list[str]):
        if permissions_file is not None:
            if not permissions_file.strip():
                raise issues_mod.SpecReviewsUnread("--permissions was given no file")
            if permissions_file == "-" and stdin_for:
                raise issues_mod.SpecReviewsUnread(_stdin_taken("permissions", stdin_for))
            if not given:  # read as merge-check reads its --permissions
                given.append(_json_inputs(argparse.Namespace(permissions=permissions_file), ["permissions"])["permissions"])
            value, why = given[0]
            if why:
                raise issues_mod.SpecReviewsUnread(f"--permissions: {why}")
            return value
        if not repo:
            raise issues_mod.SpecReviewsUnread("the reviewers' permissions: no project.repo, give --permissions F")
        return gh("the reviewers' permissions (or give --permissions F)", lambda: fetch_mod.permissions_of(repo, logins, token))

    pull_numbers = [p["number"] for p in prs if isinstance(p, dict) and issues_mod.is_whole(p.get("number"))] if isinstance(prs, list) else []
    issues_mod.note_unreviewed_specs(verdicts, issues, repo, comments, permissions, pull_numbers=pull_numbers)


def cmd_status(a) -> int:
    """Where the project stands, for the guided start (`skills/start`), with
    doctor's local gaps (#62): its local checks only, so no network call.
    A Ctrl-C while it runs its checks is a quiet stop, as doctor's (#689):
    the commands it runs through `proc` have their process group killed
    first."""
    try:
        return _status(a)
    except KeyboardInterrupt:
        print("workflow status: stopped", file=sys.stderr)
        return 130


def _status(a) -> int:
    root = project_root()
    prof, error = _read_profile(root)
    issues = prs = None
    if a.fetch:
        if error == REPO_CONTROL:  # refused as `ready --fetch` refuses it (#821)
            print(f"workflow: {error}", file=sys.stderr)
            return 1
        if error:
            print("workflow status: the kit's profile has an error, so issues weren't read (see kit.profile)", file=sys.stderr)
        elif not prof:
            print("workflow status: the kit isn't set up here, so issues weren't read (--fetch needs the profile's project.repo)", file=sys.stderr)
        else:
            issues, prs = _fetch(prof.repo, "issues"), _fetch(prof.repo, "pulls")
            refused = _unnumbered_line(prof.repo, issues, prs)
            if refused:
                print(refused, file=sys.stderr)
                return 1
    elif a.issues or a.prs:
        if not a.issues or not a.prs:
            raise SystemExit("give both --issues and --prs (JSON files, as the GitHub API returns them), or --fetch")
        refused = _stdin_taken_line("status", a.issues, a.prs)
        if refused:
            print(refused, file=sys.stderr)
            return 1
        issues, prs = _issues_file(a.issues, "issues"), _issues_file(a.prs, "pull requests")
    experience = resolve_experience(root, prof.experience if prof else None)
    local = doctor_mod.report(
        doctor_mod.Inputs(root=root, kit_root=KIT_ROOT, profile=prof, profile_error=error, experience=experience, gaps_only=True),
        doctor_mod.LOCAL_CHECKS,
    )
    st = status_mod.snapshot(
        root,
        prof is not None or error is not None,
        issues,
        prs,
        repo=prof.repo if prof else None,
        areas=list(prof.areas) if prof else None,
        protected=list(prof.protected_paths) if prof else None,
        ruleset=prof.ruleset if prof else None,
        experience=experience,
        local_gaps=[ln.as_dict(local.wording) for ln in local.lines if ln.status == "gap"],
        profile_error=error is not None,
    )
    rule = code_rule(root)
    st.code_writers, st.writes_code = rule.code_writers, rule.writes_code()
    kit = updates_mod.check(root, KIT_ROOT) if a.fetch else {"installed": updates_mod.installed(root, KIT_ROOT)}
    if a.json:
        _out({**st.as_dict(), "kit": kit})
    else:
        _print_text(status_mod.text(st))
        _print_text(_kit_line(kit))
    return 0


def _given_file(path: str | None) -> Path | str | None:
    """A file given to doctor: absolute, as the current directory has it;
    `-` (standard input) and an empty path as they are."""
    return path if path in (None, "", "-") else Path(path).absolute()


def _read_profile(root: Path):
    """(the profile, None), or (None, `profile check`'s error) for one that
    can't be used, as doctor reads it; (None, None) with no profile."""
    try:
        return load(root, required=False), None  # `load` words a file it can't read (#829)
    except ProfileError as e:
        return None, str(e)
    except (OSError, ValueError) as e:
        return None, f"{PROFILE_PATH} can't be read ({type(e).__name__})"


def cmd_doctor(a) -> int:
    """What's set up and what isn't, each line with its fix (#34). Exits 0,
    or with --strict 1 on a gap or a line it couldn't check."""
    if [a.rulesets, a.repo, a.environments, a.runs, a.checks, a.prs, a.org, a.ci, a.commits].count("-") > 1:
        print("workflow doctor: only one of --rulesets, --repo, --environments, --runs, --checks, --prs, --org, --ci and --commits can be standard input (-)", file=sys.stderr)
        return 2
    now = doctor_mod.parse_now(a.now)
    if now is None:
        print(f"workflow doctor: --now {a.now!r} isn't a time (give one as 2026-10-25T12:00:00Z)", file=sys.stderr)
        return 2
    root = project_root()
    prof, error = _read_profile(root)
    try:
        r = doctor_mod.report(
            doctor_mod.Inputs(
                root=root,
                kit_root=KIT_ROOT,
                profile=prof,
                profile_error=error,
                experience=resolve_experience(root, prof.experience if prof else None),
                claude_version=a.claude_version,
                rulesets_file=_given_file(a.rulesets),
                repo_file=_given_file(a.repo),
                environments_file=_given_file(a.environments),
                runs_file=_given_file(a.runs),
                checks_file=_given_file(a.checks),
                prs_file=_given_file(a.prs),
                org_file=_given_file(a.org),
                ci_file=_given_file(a.ci),
                commits_file=_given_file(a.commits),
                now=now,
            )
        )
    except KeyboardInterrupt:  # Ctrl-C: a quiet stop (what it ran is already killed)
        print("workflow doctor: stopped", file=sys.stderr)
        return 130
    _out(r.as_dict() if a.json else doctor_mod.text(r, min(100, shutil.get_terminal_size((100, 24)).columns)))
    return 1 if a.strict and not r.strict_ok() else 0


def cmd_protection(a) -> int:
    """The base branch's protection, from GitHub's JSON: the read-back, the
    requests to protect it or require checks, or the checks that ran. Builds and
    prints; sends nothing and writes nothing."""

    def given(path: str, what: str):
        if path == "-" and sys.stdin is None:
            raise protection_mod.ProtectionError(f"the {what} file is standard input (-), and standard input is closed")
        try:
            return protection_mod.loads(_read(path))
        except OSError as e:  # without an errno, no path given: `_read`'s own words
            raise protection_mod.ProtectionError(f"can't read the {what} file {path}: {e.strerror or e}" if e.errno is not None else f"can't read the {what} file: {e}") from e
        except (ValueError, RecursionError) as e:  # ValueError: bad JSON, NaN, bad UTF-8, a number too long
            why = "nested too deeply" if isinstance(e, RecursionError) else str(e)
            raise protection_mod.ProtectionError(f"the {what} file {path} isn't JSON ({why})") from e

    def base_branch() -> str:
        if a.base is not None:
            if not a.base.strip():
                raise protection_mod.ProtectionError("--base was given no branch")
            return a.base
        try:
            prof = load(required=False)
        except ProfileError as e:
            raise protection_mod.ProtectionError(f"{e}; give the base branch with --base") from e
        if not prof:
            raise protection_mod.ProtectionError("the kit isn't set up here, so give the base branch with --base")
        return prof.base_branch

    def settings_file():
        settings = given(a.repo, "repository's settings")
        if not isinstance(settings, dict):
            raise protection_mod.ProtectionError("the repository's settings must be a JSON object, as GET repos/<repo> returns it")
        return settings

    def read_back():
        if a.rulesets is None:
            raise protection_mod.ProtectionError("give the repository's rulesets with --rulesets (a JSON list; [] when there are none)")
        base = base_branch()
        rulesets = given(a.rulesets, "rulesets")
        return protection_mod.check(rulesets, base, settings_file() if a.repo is not None else None)

    def protect():
        if a.rulesets is not None:
            raise protection_mod.ProtectionError("--rulesets doesn't go with --protect")
        if a.repo is None:
            raise protection_mod.ProtectionError("--protect needs the repository's settings with --repo (GET repos/<repo>): its name and default branch")
        reqs = protection_mod.protect(base_branch(), settings_file(), a.check)
        return {"requests": [r.as_dict() for r in reqs]} if a.json else protection_mod.requests_text(reqs)

    def require():
        if a.rulesets is not None or a.repo is not None or a.base is not None:
            raise protection_mod.ProtectionError("--require-checks takes the ruleset alone, without --rulesets, --repo or --base: the ruleset names its own repository and branches")
        req = protection_mod.require_checks(given(a.require_checks, "ruleset"), a.check)
        return {"requests": [req.as_dict()]} if a.json else protection_mod.requests_text([req])

    def queue():
        if a.rulesets is not None or a.repo is not None or a.base is not None:
            raise protection_mod.ProtectionError("--merge-queue takes the ruleset and --doctor alone, without --rulesets, --repo or --base: the ruleset names its own repository and branches")
        if a.doctor is None:
            raise protection_mod.ProtectionError("--merge-queue needs doctor's verdict with --doctor (what `workflow doctor --json` prints)")
        timeout = None
        if a.timeout is not None:
            if not (re.fullmatch(r"[1-9][0-9]{0,2}", a.timeout) and int(a.timeout) <= protection_mod.QUEUE_TIMEOUT_MAX):
                raise protection_mod.ProtectionError(f"--timeout {protection_mod.quote(a.timeout)} isn't whole minutes from 1 to {protection_mod.QUEUE_TIMEOUT_MAX}, as GitHub takes it")
            timeout = int(a.timeout)
        req = protection_mod.merge_queue(given(a.merge_queue, "ruleset"), given(a.doctor, "doctor"), timeout)
        return {"requests": [req.as_dict()]} if a.json else protection_mod.requests_text([req])

    def checks_ran():
        if a.repo is None:
            raise protection_mod.ProtectionError("--checks-ran needs the repository's settings with --repo, so a ruleset on ~DEFAULT_BRANCH counts as requiring its checks")
        runs = given(a.checks_ran, "check runs")
        statuses = given(a.statuses, "statuses") if a.statuses is not None else None
        rep = read_back()
        ran = protection_mod.checks_ran(runs, statuses, rep.required_checks)
        return {"checks": ran, "required": rep.required_checks} if a.json else protection_mod.ran_text(ran, rep.required_checks)

    try:
        files = [f for f in (a.rulesets, a.repo, a.require_checks, a.merge_queue, a.doctor, a.checks_ran, a.statuses) if f is not None]
        if files.count("-") > 1:
            raise protection_mod.ProtectionError("only one of the files can be read from standard input (-)")
        if a.check and not (a.protect or a.require_checks is not None):
            raise protection_mod.ProtectionError("--check goes with --protect or --require-checks")
        if a.statuses is not None and a.checks_ran is None:
            raise protection_mod.ProtectionError("--statuses goes with --checks-ran")
        if (a.doctor is not None or a.timeout is not None) and a.merge_queue is None:
            raise protection_mod.ProtectionError(f"{'--doctor' if a.doctor is not None else '--timeout'} goes with --merge-queue")
        if a.protect:
            out = protect()
        elif a.require_checks is not None:
            out = require()
        elif a.merge_queue is not None:
            out = queue()
        elif a.checks_ran is not None:
            out = checks_ran()
        else:
            rep = read_back()
            out = rep.as_dict() if a.json else protection_mod.text(rep)
        out = out if isinstance(out, str) else json.dumps(out, indent=2)
    except RecursionError:  # input JSON can parse yet be too deep to copy or print
        print("workflow protection: an input file is nested too deeply to be what GitHub returns", file=sys.stderr)
        return 2
    except protection_mod.ProtectionError as e:
        print(f"workflow protection: {e}", file=sys.stderr)
        return 2
    _print_text(out)
    return 0


def _kit_line(kit: dict) -> str:
    have = kit.get("installed")
    if not have:
        here = "unknown (no readable kit_version in .claude/workflow/lock.json, or VERSION)"
        return f"Kit version: {here}" + (f"; the latest release is {kit['latest']}" if kit.get("latest") else "")
    if "latest" not in kit:
        return f"Kit version: {have}"
    if not kit.get("checked", True):
        return f"Kit version: {have} (the update check is off: WORKFLOW_UPDATE_CHECK)"
    if kit.get("update_available"):
        how = "type /plugin update" if kit.get("mode") == "plugin" else "offer the update first"
        return f"Kit version: {have}; {kit['latest']} is out ({how})"
    if kit.get("ahead"):
        return f"Kit version: {have}, ahead of the latest release ({kit['latest']})"
    if kit.get("latest"):
        return f"Kit version: {have} (the latest)"
    return f"Kit version: {have} (couldn't read the latest release)"


def cmd_version(a) -> int:
    """The kit's version here, and whether a newer release is out; or, with
    --repo, only the kit's home on GitHub (with --starter, the starter's), asking
    nothing over the network."""
    if a.repo:
        print(updates_mod.KIT_REPO)
        return 0
    if a.starter:
        print(updates_mod.STARTER_REPO)
        return 0
    prof = load(required=False)
    root = prof.root if prof else project_root()
    kit = updates_mod.check(root, KIT_ROOT, fresh=a.fresh)
    if a.json:
        _out(kit)
    else:
        print(_kit_line(kit))
    return 0


def cmd_charter(a) -> int:
    if a.action == "defaults":
        _out(charter_mod.defaults(profile=load(required=False), protected=_protected(a)))
        return 0
    if a.action == "questions":
        _out(charter_mod.questions(profile=load(required=False), protected=_protected(a), queue=_queue(a)))
        return 0
    if a.action == "reuse":
        old = _json(a.file)
        if not isinstance(old, dict):
            print("workflow: the old charter must be a JSON object", file=sys.stderr)
            return 1
        prof = _page_profile()
        # Light's review is fixed; any other review written out needs the profile's numbers.
        if prof is None and not isinstance(old.get("review"), dict) and old.get("preset") != "light":
            print(
                "note: no profile could be read: the review written out (rounds and UI explorer) is the profile's "
                "defaults; check it in `charter diff`",
                file=sys.stderr,
            )
        _out(charter_mod.reuse(old, prof))
        return 0
    if a.action == "pin-plan":
        c = _json(a.file)
        if not isinstance(c, dict):
            print("workflow: the charter must be a JSON object", file=sys.stderr)
            return 1
        plan = c.get("plan")
        if plan is not None and not (charter_mod._is_int_list(plan) and plan):
            print("workflow: plan must be a non-empty list of issue numbers", file=sys.stderr)
            return 1
        _out(charter_mod.pin_plan(c))
        return 0
    if a.action == "validate":
        c = _json(a.file)
        problems = charter_mod.validate(c, require_approval=a.approved, queue=_queue(a))
        prof = load(required=False)
        # Against the profile only once the charter itself is sound.
        if prof is not None and not problems:
            problems += _against_profile(c, prof, who=a.approved, protected=_protected(a))
        if problems:
            print("The charter has problems:\n- " + "\n- ".join(problems), file=sys.stderr)
            return 1
        if prof is None:
            print("note: no profile found: release steps and waived checks weren't checked, nor the merge mode, the review's explorer or the owner", file=sys.stderr)
        print("ok")
        return 0
    if a.action == "estimate":
        return _charter_estimate(a)
    if a.action == "markdown":
        c = _json(a.file)
        problems = charter_mod.validate(c)
        if problems:
            print("- " + "\n- ".join(problems), file=sys.stderr)
            return 1
        try:
            plan = charter_mod.parse_tickets(a.tickets) if a.tickets else None
        except ValueError as e:
            print(f"workflow: {e}", file=sys.stderr)
            return 2
        try:
            page = charter_mod.to_markdown(c, plan, _page_profile(), _json(a.estimate) if a.estimate else None)
        except (ValueError, OSError) as e:  # a bad estimate, or its file missing
            print(f"workflow charter markdown: {e}", file=sys.stderr)
            return 1
        print(page)
        return 0
    if a.action == "splice":
        c = _json(a.charter)
        problems = charter_mod.validate(c)
        if problems:
            print("The charter has problems:\n- " + "\n- ".join(problems), file=sys.stderr)
            return 1
        try:
            plan = charter_mod.parse_tickets(a.tickets) if a.tickets else None
            est = _json(a.estimate) if a.estimate else None
            page = charter_mod.to_markdown(c, plan, _page_profile(), est)
            new = charter_mod.splice(_read(a.body), page, charter_mod.page_texts(c, plan, est))
        except (ValueError, OSError) as e:
            print(f"workflow charter splice: {e}", file=sys.stderr)
            return 1
        if a.out:
            Path(a.out).write_text(new, encoding="utf-8")
        else:
            print(new)
        return 0
    if a.action == "diff":
        for line in charter_mod.diff(_json(a.file), _json(a.other)):
            print(line)
        return 0
    return 2


def _plan_size(tickets: str | None, c) -> int:
    """`--tickets`: a number, or the plan as `markdown` takes it ("13:area,143:-");
    without it, the charter's plan."""
    if tickets and tickets.strip().isdigit():
        return int(tickets)
    if tickets:
        return len(charter_mod.parse_tickets(tickets))
    plan = c.get("plan") if isinstance(c, dict) else None
    if charter_mod._is_int_list(plan) and plan:
        return len(plan)
    raise ValueError("give --tickets (the number of tickets in the plan, or the plan), or a charter with a plan")


def _charter_estimate(a) -> int:
    try:
        c = _json(a.file)
        now = None
        if a.now:
            now = charter_mod._time(a.now)
            if now is None:
                raise ValueError("--now must be an ISO time with its zone, e.g. 2026-10-13T03:30:00Z")
        security = sorted(issues_mod.parse_numbers(a.security))
        est = estimate_mod.estimate(c, _plan_size(a.tickets, c), _json(a.runs) if a.runs else None, security, _page_profile(), now)
    except (ValueError, OSError, RecursionError) as e:  # an EstimateError, a bad --tickets, a file missing, not JSON or nested too deep
        print(f"workflow charter estimate: {e}", file=sys.stderr)
        return 1
    for n in est["notes"]:
        print(f"note: {n}", file=sys.stderr)
    _out(est if a.json else estimate_mod.text(est))
    return 0


def _load(root: Path | None = None, required: bool = True):
    """`load`, with any `OSError` it still lets through refused in `load`'s
    words (`profile.unreadable`): the callers here that refuse a profile they
    can't read catch `ProfileError` alone. `load` refuses an error from
    asking whether the profile is there itself (`profile.missing`), so #837
    can point these callers back at `load`."""
    try:
        return load(root, required=required)
    except OSError as e:
        raise unreadable(e) from None


def _page_profile():
    """The profile for the one page's size and review, or None when it can't be
    read: a broken profile never stops the page from rendering."""
    try:
        return load(required=False)
    except (ValueError, OSError):  # ProfileError is a ValueError, and `load` words a file it can't read as one (#829)
        return None


def _protected(a) -> bool | None:
    """`--unprotected`: the conductor's read-back (`workflow protection`) found
    the base branch unprotected. Without it, the verdict isn't known here."""
    return False if getattr(a, "unprotected", False) else None


def _queue(a) -> bool | None:
    """`--queue on|off`: whether the base's ruleset requires a merge queue, as
    read at that moment. Without it, the state isn't known here."""
    q = getattr(a, "queue", None)
    return None if q is None else q == "on"


def _against_profile(c: dict, prof, who: bool = True, protected: bool | None = None) -> list[str]:
    """The charter against the profile: release steps, waived checks, auto-merge
    in solo mode and, with `who`, that the profile's project.owner approved and
    amended it."""
    return charter_mod.against_profile(c, prof, who=who, protected=protected)


def _charter_change_problems(old, new) -> list[str]:
    """A put or patch that changes the charter: the checks `charter validate
    --approved` runs against the profile on disk. Removed protection the old
    charter recorded can't be dropped, not even by clearing the charter
    (`charter.dropped_removed_protection`), nor can the rule for build reviewers
    change (`charter.changed_rule`). A state whose charter is unchanged
    isn't checked; a charter that is otherwise unsound is left to `state.put`."""
    c = new.get("charter") if isinstance(new, dict) else None
    was = old.get("charter") if isinstance(old, dict) else None
    if c == was:
        return []
    # Before anything else, so clearing the charter can't drop it either.
    dropped = charter_mod.dropped_removed_protection(was, c)
    if dropped:
        return [dropped]
    rule_change = charter_mod.changed_rule(was, c)  # a run keeps the rule it started with (#382)
    if rule_change:
        return [rule_change]
    if not isinstance(c, dict) or charter_mod.validate(c):
        return []
    try:
        prof = _load(required=False)
    except ProfileError as e:  # `load` words a file it can't read (#829): its words, then this context
        raise ProfileError(f"{e}, so the charter change can't be checked") from None
    if prof is None:
        print("note: no profile found: the charter change wasn't checked against it", file=sys.stderr)
        return []
    return _against_profile(c, prof)


def cmd_state(a) -> int:
    if a.action == "init":
        c = _json(a.charter)
        problems = charter_mod.validate(c, require_approval=True, queue=_queue(a))
        if isinstance(c, dict) and not presets_mod.under_rule(c):
            # A run started on this kit reviews under the rule throughout (#382): one answer, as `rule` may
            # be absent only for a run started before it, never at its start.
            problems = [p for p in problems if p != charter_mod.RULE_MUST_BE] + [charter_mod.NO_RULE_AT_INIT]
        if not problems:
            prof = load(required=False)
            if prof is not None:
                problems += _against_profile(c, prof)
        if problems:
            print("The charter isn't ready:\n- " + "\n- ".join(problems), file=sys.stderr)
            return 1
        s = state_mod.empty(c)
        s["merge_queue"] = _queue(a)
        s["run_id"] = a.run_id
        s["by_hand_issue"] = a.by_hand
        s["comments_read_through"] = a.read_through
        if a.read_through is None:
            print(
                "warning: no --read-through given, so the first check-in will read every comment on the tracking issue "
                "as if new; pass the id of its newest comment (or 0 when it has none)",
                file=sys.stderr,
            )
        if a.issue is not None:
            state_mod.record_issue(project_root(), a.issue)
        _out(s)
        return 0
    body = _read(a.body)
    if a.action == "get":
        s = state_mod.get(body)
        if s is None:
            print("no state block in this body", file=sys.stderr)
            return 1
        _out(s)
        return 0
    if a.action in ("drop", "queue"):
        return _state_record(a, body)
    if a.action == "join":
        return _state_join(a, body)
    if a.action == "joined":
        return _state_joined(a, body)
    if a.action == "put":
        try:
            cur = state_mod.get(body)
        except state_mod.StateError:  # a block that isn't JSON: `put` replaces it
            cur = None
        s = _json(a.state)
    else:  # patch
        cur = state_mod.get(body)
        if cur is None:
            raise SystemExit("no state block to patch; use `state put` first")
        s = state_mod.patch(cur, _json(a.patch))
    # The body and the state's own problems first, then the charter against the profile.
    new = state_mod.put(body, s)
    # A body without its charter section is one the run can't resume from (#324), and a state
    # block inside that section is one the next `charter splice` drops (#1046).
    section = charter_mod.section_problem(new) if a.action == "put" else None
    if section:
        print(f"workflow state: refusing to write the state. The body's charter section is wrong: {section}", file=sys.stderr)
        return 1
    problems = _charter_change_problems(cur, s)
    if problems:
        print("workflow state: refusing to write the state. The charter has problems:\n- " + "\n- ".join(problems), file=sys.stderr)
        return 1
    if a.issue is not None:
        state_mod.record_issue(project_root(), a.issue)
    if a.out:
        Path(a.out).write_text(new, encoding="utf-8")
    else:
        print(new)
    return 0


def _state_record(a, body: str) -> int:
    """`state drop` and `state queue`: decide, print the decision, and write the
    body with it recorded to --out."""
    s = state_mod.get(body)
    if s is None:
        raise state_mod.StateError("no state block in this body; use `state put` first")
    problems = state_mod.validate(s)
    if problems:
        raise state_mod.StateError("the state in this body has problems, so nothing was recorded:\n- " + "\n- ".join(problems))
    if a.action == "drop":
        tickets = s.get("tickets") if isinstance(s.get("tickets"), dict) else {}
        t = tickets.get(str(a.ticket))
        if not isinstance(t, dict):
            raise state_mod.StateError(f"#{a.ticket} isn't one of the run's tickets: add it to the state first")
        said = state_mod.drop(t, a.head, a.answer)
    else:
        said = state_mod.queue_seen(s, _queue(a))
    new = state_mod.put(body, s)
    Path(a.out).write_text(new, encoding="utf-8")
    print(said)
    return 0


def _state_join(a, body: str) -> int:
    """`state join` (#378): record the tickets filed during the run that join it,
    print who joined, who didn't and why, and the `--first` list for `workflow
    ready`, and write the body with the state to --out."""
    s = state_mod.get(body)
    if s is None:
        raise state_mod.StateError("no state block in this body; use `state put` first")
    problems = state_mod.validate(s)
    if problems:  # before any fetch
        raise state_mod.StateError("the state has problems, so nobody joined:\n- " + "\n- ".join(problems))
    instead = "give --issues F and --permissions F in place of --fetch"
    prof = load(required=False) if not a.fetch else None
    if a.fetch:
        prof = load()
        if not prof.repo:
            raise SystemExit(f"workflow state join: --fetch needs the profile's project.repo; {instead}")
        try:
            issues = _fetch(prof.repo, "issues")
        except SystemExit as e:
            why = f"can't read {e.gave}: {e.why}" if isinstance(e, FetchUnreadable) else e.said if isinstance(e, GhNotRun) else str(e.code).splitlines()[0]
            raise SystemExit(f"workflow state join: the open issues couldn't be read ({why}); {instead}") from None
        try:
            perms_raw = fetch_mod.permissions_of(prof.repo, state_mod.authors(s, issues))
        except fetch_mod.GhError as e:
            raise SystemExit(f"workflow state join: the authors' permissions couldn't be read ({e}); {instead}") from None
    else:
        inputs = _json_inputs(a, ["issues", "permissions"])
        for name in ("issues", "permissions"):
            if inputs[name][0] is None:
                raise state_mod.StateError(f"--{name}: {inputs[name][1] or 'the file holds null'}")
        issues, perms_raw = estimate_mod._flatten(inputs["issues"][0]), inputs["permissions"][0]
        # A saved error (`{"message": …}`) or anything else that isn't an issue is never read as "no issues".
        for i in issues:
            if not (isinstance(i, dict) and issues_mod.is_whole(i.get("number"))):
                said = f": {str(i['message'])[:200]}" if isinstance(i, dict) and "message" in i else ""
                raise state_mod.StateError(f"--issues holds something that isn't an issue{said}; fetch the open issues again")
    try:
        perms = merge_mod._permissions(perms_raw)
    except merge_mod.Unreadable as e:
        raise state_mod.StateError(f"--permissions can't be read: {e}") from None
    said = state_mod.join(s, issues, perms, prof.repo if prof else None)
    new = state_mod.put(body, s)
    Path(a.out).write_text(new, encoding="utf-8")
    if a.json:
        _out(said)
        return 0
    for j in said["joined"]:
        print(f"joined #{j['number']} ({j['kind']}, from #{j['from']})")
    for j in said["not_joined"]:
        print(f"not joined #{j['number']} ({j['kind']}, from #{j['from']}): {j['why']}")
    print("first:" + (" " + ",".join(str(n) for n in said["first"]) if said["first"] else ""))
    return 0


def _state_joined(a, body: str) -> int:
    """`state joined` (#378): each joined ticket's fate, for the run report."""
    s = state_mod.get(body)
    if s is None:
        raise state_mod.StateError("no state block in this body")
    out = state_mod.joined(s)
    if a.json:
        _out(out)
        return 0
    if not out:
        print("nothing joined")
    for j in out:
        what = j["status"] or "not started"
        if j["waits_on_source"]:
            what += f"; its source #{j['from']} didn't merge in this run"
        print(f"#{j['number']} ({j['kind']}, from #{j['from']}): {what}")
    return 0


def cmd_render(a) -> int:
    prof = load()
    vals = render_mod.values(prof, _json(a.ticket), _json(a.charter), _json(a.slots), a.tracking, a.by_hand)
    text = render_mod.seal(render_mod.render(_read(a.template), vals))
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    if a.print or not a.out:
        sys.stdout.write(text)
    return 0


def cmd_comments(a) -> int:
    owner = a.owner
    if not owner:
        prof = load(required=False)
        owner = prof.owner if prof else ""
    if not owner:
        print("workflow comments: give --owner (no project.owner in the profile)", file=sys.stderr)
        return 2
    try:
        _out(posts_mod.owner_words(posts_mod.load_comments(_read(a.file)), owner, since_id=a.since_id))
    except posts_mod.CommentsError as e:
        print(
            f"workflow comments: {e}. Give the issue's comments as GitHub returns them: "
            "`gh api --paginate --slurp repos/<repo>/issues/<n>/comments`, or every page of the MCP tool's comments",
            file=sys.stderr,
        )
        return 1
    return 0


def _pr_number(v: str) -> int:
    if not v.isdigit() or int(v) < 1:
        raise argparse.ArgumentTypeError(f"{v!r} isn't a pull request's number")
    return int(v)


def _review_rounds(v: str) -> int:
    if not (re.fullmatch(r"[0-9]{1,2}", v) and int(v) in merge_mod.REVIEW_ROUNDS):
        raise argparse.ArgumentTypeError(f"'{reviews_mod._shown(v, 20)}' isn't a whole number from 1 to 10 (the review rounds allowed, as the briefing or the profile's run.review_rounds gives them)")
    return int(v)


def _review_passes(v: str) -> int | str:
    if v == presets_mod.UNTIL_CLEAN:
        return v
    if not (re.fullmatch(r"[0-9]{1,2}", v) and int(v) in merge_mod.REVIEW_PASSES):
        raise argparse.ArgumentTypeError(f"'{reviews_mod._shown(v, 20)}' isn't a whole number from 0 to 10, or until-clean for no cap: the Correctness passes allowed after the last round, as the briefing or the profile's run.review_passes gives them")
    return int(v)


def _small_max_lines(v: str) -> int:
    if not (re.fullmatch(r"[0-9]{1,4}", v) and int(v) in small_mod.MAX_LINES):
        raise argparse.ArgumentTypeError(f"'{reviews_mod._shown(v, 20)}' isn't a whole number from 1 to 1000 (the small threshold's changed lines, as the briefing or the profile's run.small_max_lines gives them)")
    return int(v)


def _small_max_files(v: str) -> int:
    if not (re.fullmatch(r"[0-9]{1,2}", v) and int(v) in small_mod.MAX_FILES):
        raise argparse.ArgumentTypeError(f"'{reviews_mod._shown(v, 20)}' isn't a whole number from 1 to 50 (the small threshold's changed files, as the briefing or the profile's run.small_max_files gives them)")
    return int(v)


def _json_inputs(a, names, raw=()) -> dict:
    """Each of `names` given as a file (or - for standard input, once): its
    JSON, several values in a row read as a list, `(value, None)`; or
    `(None, why)` when it can't be read. The `raw` names keep their text."""
    inputs: dict = {}
    stdin_for = None
    for name in names:
        path = getattr(a, name, None)
        if path is None:
            continue
        if path == "-":
            if stdin_for is not None:
                inputs[name] = (None, _stdin_taken(None, stdin_for))
                continue
            stdin_for = name
        try:
            text = _read(path).removeprefix("\ufeff")
            if name in raw:
                inputs[name] = (text, None)
                continue
            values = posts_mod.decode_values(text)
            inputs[name] = (values[0], None) if len(values) == 1 else (values, None) if values else (None, f"{path} is empty")
        except OSError as e:  # without an errno, a closed standard input or no path given: its own words
            inputs[name] = (None, f"can't open {path}: {e.strerror or e}" if e.errno is not None else str(e))
        except posts_mod.CommentsError as e:
            inputs[name] = (None, f"{path} isn't JSON ({e})")
        except UnicodeDecodeError:
            inputs[name] = (None, f"{path} isn't UTF-8 text")
        except ValueError as e:  # a closed standard input
            inputs[name] = (None, str(e) if path == "-" else f"can't read {path}")
    return inputs


def cmd_merge_check(a) -> int:
    """Whether the pull request may merge (flow §4), from the files given, and
    with --fetch the rest through `gh api`. Changes nothing, posts nothing, and
    exits 0 whatever it finds: anything it can't read is a reason of its own,
    never "ready"."""
    inputs = _json_inputs(a, [*merge_mod.INPUTS, *merge_mod.WHEN_NEEDED, "charter"], raw=("charter",))  # the charter: JSON, or the tracking issue's body, as merge.charter_from reads it
    prof, profile_error = None, None
    try:
        prof = _load()  # its protected paths and required checks are rules: none found is a reason
    except ProfileError as e:  # `load` words a file it can't read (#829)
        profile_error = str(e)
    root = prof.root if prof else project_root()
    charter = inputs.pop("charter", None)
    if a.fetch is not None:
        wanted = [n for n in merge_mod.INPUTS if n != "preview"]  # the preview is #41's reader's
        if prof is None:
            inputs.update({n: (None, f"not fetched: the profile couldn't be read, so its repository isn't known: give --{n} as a file") for n in wanted if n not in inputs})
        else:
            inputs.update(fetch_mod.merge_inputs(prof.repo, a.fetch, inputs, wanted, asker=None if prof.owner else a.asker))
        pr = inputs.get("pr", (None, None))[0]
        pr = pr[0] if isinstance(pr, list) and len(pr) == 1 else pr
        if isinstance(pr, dict) and pr.get("number") != a.fetch:
            # The other inputs are #<fetch>'s: a --pr file of another pull request, or one that
            # doesn't say which it is, can't go with them.
            said = f"it is #{merge_mod._clean(pr['number'])}" if pr.get("number") is not None else "it doesn't say its number"
            inputs["pr"] = (None, f"{said}, not #{a.fetch} (--fetch)")
        if prof is not None and prof.previews.on and "preview" not in inputs:
            # After the --pr check, so the preview reads the inputs merge-check will.
            inputs["preview"] = _fetched_preview(prof.repo, a.fetch, inputs)
        needed = merge_mod.recorded_commit(inputs, prof) if prof is not None and merge_mod.RECORDED not in inputs else None
        if needed is not None:  # #509: only after the look at a fix on a pull request of research notes
            inputs[merge_mod.RECORDED] = fetch_mod.recorded(prof.repo, *needed)
    logs: dict = {}
    if a.check_logs:
        try:
            logs = {f.name: f.read_text(encoding="utf-8", errors="replace") for f in Path(a.check_logs).iterdir() if f.is_file()}
        except OSError as e:
            print(f"workflow merge-check: can't read --check-logs {a.check_logs}: {e.strerror or e}; no check's log was read", file=sys.stderr)
    role = roles.env_role() if not roles.unrecognised() else None  # waivers want a firm role: see merge.waivers
    level = resolve_experience(root, prof.experience if prof else None).wording_level
    res = merge_mod.evaluate(inputs, prof, profile_error, asker=a.asker, level=level, charter_input=charter, logs=logs, role=role, review_rounds=a.review_rounds, review_passes=a.review_passes,
                              small_max_lines=a.small_max_lines, small_max_files=a.small_max_files)
    _out(res.as_dict() if a.json else merge_mod.text(res))
    return 0


_PREVIEW_NAMES = {"comments": "comments", "checks": "check runs", "sha": "head commit"}


def _fetched_preview(repo: str, number: int, inputs: dict) -> tuple:
    """#117: with previews on, `merge-check --fetch` reads the try-it link
    itself when no --preview is given, through #41's reader, so a check that
    left it out can't say "ready" over a link that didn't build. It reuses
    what merge-check already read (the head, the comments, the check runs)
    and fetches only the rest. Its answer as merge-check's `(value, None)`,
    or `(None, why)`."""
    ctx = merge_mod.Context(inputs, None, None)
    unread = []
    for n, read in (("comments", ctx.comments), ("checks", ctx.checks_ran)):
        try:
            read()  # as merge-check reads it: a file it can't open, or one in the wrong shape
        except merge_mod.Unreadable:
            unread.append(n)
    if unread:  # already merge-check's own reasons: neither fetched again nor read
        return None, f"its {' and '.join(_PREVIEW_NAMES[n] for n in unread)} couldn't be read, as said above"
    have = {n: inputs[n] for n in ("comments", "checks") if n in inputs}
    try:  # the head as merge-check reads it, in any shape its --pr takes
        have["sha"] = (merge_mod._pr(inputs["pr"][0]).head, None) if inputs.get("pr", (None, None))[0] is not None else None
    except merge_mod.Unreadable:
        have["sha"] = None
    if have["sha"] is None or not previews_mod.is_sha(have["sha"][0]):
        del have["sha"]
    got = {**have, **fetch_mod.preview_inputs(repo, number, have)}
    # Each fetch error without the hint `preview_inputs` adds: its flags are `workflow preview`'s.
    why = [f"its {_PREVIEW_NAMES[n]}: {e.removesuffix(', ' + fetch_mod._give(n))}" for n, (_, e) in got.items() if e is not None]
    if why:
        return None, "--fetch couldn't fetch " + "; ".join(why)
    try:
        return previews_mod.read(got["comments"][0], got["checks"][0], got["sha"][0]).as_dict(), None
    except previews_mod.PreviewError as e:
        return None, f"`workflow preview` said: {e}"


def _head(v: str) -> str:
    if not state_mod.is_head(v.lower()):
        raise argparse.ArgumentTypeError(f"'{reviews_mod._shown(v, 50)}' isn't a head commit's full SHA (40 hex characters)")
    return v.lower()


def _issue(v: str) -> int:
    n = state_mod.issue_number(v)
    if n is None:
        raise argparse.ArgumentTypeError(f"'{reviews_mod._shown(v, 50)}' isn't the tracking issue's number, a whole number above 0")
    return n


def _sha(v: str) -> str:
    if not previews_mod.is_sha(v):
        raise argparse.ArgumentTypeError(f"'{reviews_mod._shown(v, 50)}' isn't a commit's SHA (7 to 40 hex characters): give the pull request's head commit")
    return v.lower()


def cmd_preview(a) -> int:
    """`preview`: whether the pull request's try-it link is ready for its head
    commit (#41's reader), from the files given, and with --fetch the rest
    through `gh api`. Changes nothing, posts nothing. Exits 0 with an answer,
    1 when an input can't be read, 2 when one is missing."""
    inputs = _json_inputs(a, ("comments", "checks"))
    if a.sha is not None:
        inputs["sha"] = (a.sha, None)
    give = "give --comments F (the pull request's issue comments), --checks F (its head commit's check runs), as JSON from the GitHub API, and --sha SHA (its head commit)"

    def unread() -> bool:
        said = [(n, why) for n, (_, why) in inputs.items() if why is not None]
        for n, why in said:
            print(f"workflow preview: couldn't read --{n}: {why}", file=sys.stderr)
        return bool(said)

    if unread():  # before asking gh for the rest
        return 1
    missing = [n for n in fetch_mod.PREVIEW_INPUTS if n not in inputs]
    if a.fetch is not None and missing:
        try:
            prof = _load(required=False)
        except ProfileError as e:  # `load` words a file it can't read (#829)
            prof, why = None, f"the profile can't be read ({e})"
        else:
            why = f"there's no profile ({PROFILE_PATH})"
        if prof is None:
            print(f"workflow preview: --fetch needs the profile's project.repo, and {why}: {give}", file=sys.stderr)
            return 2
        inputs.update(fetch_mod.preview_inputs(prof.repo, a.fetch, inputs))
        if unread():
            return 1
        missing = []
    if missing:
        print(f"workflow preview: missing {', '.join('--' + n for n in missing)}: {give}, or --fetch <PR> to read them with gh", file=sys.stderr)
        return 2
    sha = inputs["sha"][0]
    try:
        got = previews_mod.read(inputs["comments"][0], inputs["checks"][0], sha)
    except previews_mod.PreviewError as e:
        print(f"workflow preview: couldn't read --{e.name}: {e}", file=sys.stderr)
        return 1
    _out(got.as_dict() if a.json else previews_mod.text(got, sha))
    return 0


def cmd_graph(a) -> int:
    """`graph cites` (spec #682, #744): each id's citing passages at
    `origin/<base>`, fetched first, and the open issues and pull requests
    citing it, counts first; `--json` the spec's list of objects. A run whose
    state can't be read is named under the list, or on standard error with
    `--json`; a fetch of the base branch that failed is said on standard
    error as it comes, as `small.base_ref`'s other callers do. Exits 0, 1 when it
    can't read what it needs, 2 for an id or inputs it can't take."""
    name = "workflow graph cites"
    try:
        ids = list(dict.fromkeys(graph_mod.parse_id(i) for i in a.ids))
    except graph_mod.BadId as e:
        print(f"{name}: {e}", file=sys.stderr)
        return 2
    if a.fetch and (a.issues or a.prs):
        print(f"{name}: give --fetch or --issues F and --prs F, not both", file=sys.stderr)
        return 2
    if not a.fetch and not (a.issues and a.prs):
        print(f"{name}: give --issues F and --prs F (the issues and the open pull requests, as JSON from the GitHub API), or --fetch", file=sys.stderr)
        return 2
    root = project_root()
    prof = load(root, required=False)
    if not prof:
        print(f"{name}: the kit isn't set up here (no profile), so the base branch isn't known", file=sys.stderr)
        return 1
    if a.fetch:
        try:
            issues = fetch_mod.api(f"repos/{prof.repo}/issues?state=all&per_page=100", paginate=True)
            prs = fetch_mod.api(f"repos/{prof.repo}/pulls?state=open&per_page=100", paginate=True)
        except fetch_mod.GhError as e:
            print(f"{name}: couldn't fetch the issues and pull requests ({str(e)[:300]}): give --issues F and --prs F instead", file=sys.stderr)
            return 1
    else:
        issues, prs = _json(a.issues), _json(a.prs)
    issues, prs = _fetch_items(issues), _fetch_items(prs)
    notes: list[str] = []
    try:
        results, unread = graph_mod.cites(root, prof.base_branch, ids, issues, prs, repo=prof.repo,
                                          sensitive=list(prof.sensitive_patterns), note=lambda t: print(f"{name}: {t}", file=sys.stderr))
    except graph_mod.GraphError as e:
        print(f"{name}: {e}", file=sys.stderr)
        return 1
    notes += unread
    if a.json:
        _out([r.as_dict() for r in results])
        for line in notes:
            print(f"{name}: {line}", file=sys.stderr)
    else:
        print(graph_mod.text(results, notes))
    return 0


def cmd_index(a) -> int:
    """`index`: the architecture documents in docs/architecture/ (spec #611).
    `reads` prints the overview, when it exists, then, in one sorted list, each
    page whose `Covers:` matches a file changed since the merge base with
    --base or a --paths entry, and each page that covers nothing yet; with no
    folder, nothing. `pages` lists every page. Changes nothing. Exits 0, or 1
    (printing no documents) when `reads` can't tell which files changed."""
    root = project_root()
    if a.action == "reads":
        try:
            got = architecture_mod.reads(root, a.base, a.paths or [])
        except architecture_mod.ReadError as e:
            print(f"workflow index reads: {e}", file=sys.stderr)
            return 1
        _unreadable(got.unreadable)
        if a.json:
            _out({"documents": got.documents, "pages": [{"file": f, "matched_by": g} for f, g in got.pages]})
        else:
            for d in got.documents:
                print(d)
        return 0
    pages = architecture_mod.pages(root)
    _unreadable(pages)
    if a.json:
        _out({"pages": [
            {"file": pg.file, "covers": pg.covers, "interface": pg.interface, "helpers": [{"name": n, "what": w} for n, w in pg.helpers]}
            for pg in pages
        ]})
        return 0
    if not pages:
        print(f"No architecture pages in {architecture_mod.DIR}/.")
        return 0
    blocks = []
    for pg in pages:
        lines = [pg.file]
        lines += [f"  Covers: {g}" for g in pg.covers] or ["  (covers nothing yet)"]
        lines.append(f"  Interface: {pg.interface}" if pg.interface else "  Interface: no interface given")
        if pg.helpers:
            lines.append("  Helpers:")
            lines += [f"    - `{n}`: {w}" if w else f"    - `{n}`" for n, w in pg.helpers]
        else:
            lines.append("  Helpers: none")
        blocks.append("\n".join(lines))
    print("\n\n".join(blocks))
    return 0


def _unreadable(pages) -> None:
    for pg in pages:
        if pg.unreadable:
            print(f"workflow index: can't read {pg.file} ({pg.unreadable}); it is listed as covering nothing yet", file=sys.stderr)


def cmd_briefing(a) -> int:
    """`briefing verify`: the session's copy of its briefing against its last line."""
    stated, got = render_mod.seal_of(_read(a.file))
    if stated is None:
        print("no Briefing line")
        return 1
    if stated != got:
        print(f"Briefing changed: expected {stated}, got {got}")
        return 1
    print(f"Briefing {stated} intact")
    return 0


def _research_patterns() -> list[str]:
    """The profile's `[sensitive].patterns`, left out of any page text the
    command prints or writes. No profile: none. A profile that can't be read
    stops the command (exit 1), rather than print text unchecked."""
    try:
        prof = _load(required=False)
    except ProfileError as e:  # `load` words a file it can't read (#829): its words, then this context
        raise ProfileError(f"{e}, so [sensitive].patterns can't be left out") from None
    return list(prof.sensitive_patterns) if prof else []


def _shown(path: Path) -> str:
    """A path as the person gave it, relative to here when it's below here."""
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return str(path)


def cmd_research(a) -> int:
    """`research`: research notes in docs/research/<topic>/ (spec #505), and
    the stakes and token records in issue comments (`stakes`, `estimate`:
    `_research_records`). Its inputs are files, with --fetch for pages or the
    issues. It calls no model and writes nothing but the saved copy and
    fingerprint file `fingerprint` is given.
    Exits 0 with an answer (a source that can't be fetched is an answer for
    `check`), 1 when a page or the note's layout can't be read or a file can't
    be written, 2 when an input is missing."""
    patterns = _research_patterns()
    if a.action == "fingerprint":
        if bool(a.page) == bool(a.fetch):
            print("workflow research fingerprint: give --page F (the page, saved as a file) or --fetch (fetch the link), one of them", file=sys.stderr)
            return 2
        if (a.saved is None) != (a.fingerprints is None):
            print("workflow research fingerprint: give --saved F and --fingerprints F together, so both files come from one fetch, or neither", file=sys.stderr)
            return 2
        if research_mod.leave_out(a.url, patterns)[1]:
            print("workflow research fingerprint: the link holds sensitive data; cite the page by a link without it. Nothing was written.", file=sys.stderr)
            return 1
        writing = a.saved is not None
        if writing:
            why = research_mod.link_problem(a.url)
            if why:
                print(f"workflow research fingerprint: can't write a key source's files for this link ({why}); neither file was written, and nothing was fetched", file=sys.stderr)
                return 1
            bad = research_mod.target_problem(a.saved, a.fingerprints)
            if bad:
                print(f"workflow research fingerprint: can't write {bad[0]} ({bad[1]}); neither file was written, and nothing was fetched", file=sys.stderr)
                return 1
        try:
            raw, ctype = research_mod.read_page(Path(a.page)) if a.page else research_mod.fetch(a.url)
            paras = research_mod.page_paragraphs(raw, ctype)
        except OSError as e:
            print(f"workflow research fingerprint: can't read {a.page} ({e.strerror or e})", file=sys.stderr)
            return 1
        except research_mod.PageError as e:
            how = "fetch" if a.fetch else "read"
            print(f"workflow research fingerprint: can't {how} {a.url}: {e}", file=sys.stderr)
            return 1
        shown, n = [], 0
        for t in paras:
            t, k = research_mod.leave_out(t, patterns)
            shown.append(t)
            n += k
        hashes = [research_mod.digest(t) for t in paras]  # the page as fetched, before anything is left out
        if writing:
            saved, fps = Path(a.saved), Path(a.fingerprints)
            try:  # both or neither, from this one read
                research_mod.write_files(
                    [
                        (saved, research_mod.saved_copy_text(a.url, date.today().isoformat(), shown)),
                        (fps, research_mod.fingerprints_text(a.url, paras)),
                    ]
                )
            except research_mod.WriteError as e:
                if e.kept:  # an old file that couldn't be put back, kept aside, or a new file left: named
                    what = "; ".join(
                        f"{p} was written and couldn't be removed" if old is None else f"{p} couldn't be put back as it was: its old version is kept as {old}"
                        for p, old in e.kept
                    )
                else:
                    what = "neither file was written"
                print(f"workflow research fingerprint: can't write {e.path} ({e.why}); {what}", file=sys.stderr)
                return 1
        if n:
            print(f"workflow research fingerprint: left out {n} match(es) of the profile's [sensitive].patterns; leave out personal details by hand", file=sys.stderr)
        if a.json:
            got = {"url": a.url, "paragraphs": [{"position": i, "hash": h, "text": t} for i, (h, t) in enumerate(zip(hashes, shown), 1)]}
            if writing:
                got.update(saved=_shown(saved), fingerprints=_shown(fps))
            _out(got)
        else:
            print(f"{a.url}: {len(paras)} paragraph(s), each with its position and the SHA-256 of its text as fetched")
            for i, (h, t) in enumerate(zip(hashes, shown), 1):
                print(f"\n{i} {h}\n{t}")
            if writing:
                print(f"\nWrote the saved copy {_shown(saved)} and its fingerprints {_shown(fps)}. Read every paragraph of the saved copy and leave out personal details by hand.")
        return 0

    if a.action == "check":
        try:
            header, sources = research_mod.read_note(Path(a.note))
        except research_mod.LayoutError as e:
            print(f"workflow research check: the note breaks the layout (the `study` skill's \"The folder's layout\"): {e}", file=sys.stderr)
            return 1
        given: dict[str, str] = {}
        for url, f in a.page or []:
            given[url] = f
        missing = [s.url for s in sources if s.url not in given and not a.fetch]
        if missing:
            print(f"workflow research check: missing --page for {', '.join(missing)}: give --page <link> F for each, or --fetch to fetch them", file=sys.stderr)
            return 2
        results = []
        for s in sources:
            row = {"url": s.url, "saved": _shown(s.saved), "fingerprints": _shown(s.fingerprints)}
            try:
                if s.url in given:
                    raw, ctype = research_mod.read_page(Path(given[s.url]))
                else:
                    raw, ctype = research_mod.fetch(s.url)
                live = research_mod.page_paragraphs(raw, ctype)
            except OSError as e:
                print(f"workflow research check: can't read {given[s.url]} ({e.strerror or e})", file=sys.stderr)
                return 1
            except research_mod.PageError as e:
                row.update(result="cant_fetch", why=str(e), new=[], gone=[])
            else:
                row.update(research_mod.compare(s, live, patterns))
            results.append(row)
        if a.json:
            _out({"note": _shown(Path(a.note)), "status": header.status, "sources": results})
            return 0
        lines = [f"{_shown(Path(a.note))}: {len(results)} key source(s)"]
        if header.status != "current":
            lines.append(f"Note: this note isn't current (Status: {header.status}).")
        if not results:
            lines.append("It lists no key sources: nothing to check.")
        elif all(r["result"] == "unchanged" for r in results):
            lines.append("Every key source is unchanged: nothing to read.")
        for r in results:
            if r["result"] == "unchanged":
                lines.append(f"- {r['url']}: unchanged")
            elif r["result"] == "cant_fetch":
                lines.append(f"- {r['url']}: can't fetch ({r['why']})")
            else:
                lines.append(f"- {r['url']}: changed, {len(r['new'])} new paragraph(s) and {len(r['gone'])} gone")
                for p in r["new"]:
                    lines.append(f"  new, paragraph {p['position']} of the live page, sha256 {p['hash']}:\n    {p['text']}")
                for p in r["gone"]:
                    lines.append(f"  gone, paragraph {p['position']} of the saved copy ({r['saved']}), sha256 {p['hash']}:\n    {p['saved_text']}")
        print("\n".join(lines))
        return 0

    if a.action in ("stakes", "estimate"):
        return _research_records(a, patterns)

    base = None if a.dir else project_root()
    root = Path(a.dir) if a.dir else base / "docs/research"

    def where(path: Path) -> str:  # relative to the project's root, as the notes link each other
        if base is not None:
            with contextlib.suppress(ValueError):
                return path.resolve().relative_to(base.resolve()).as_posix()
        return _shown(path)

    current, not_listed = research_mod.notes(root)
    if a.json:
        _out({
            "current": [{**n, "path": where(n["path"])} for n in current],
            "not_listed": [{"path": where(n["path"]), "why": n["why"]} for n in not_listed],
        })
        return 0
    for n in not_listed:
        if n["broken"]:
            print(f"workflow research notes: not listed, its header can't be read: {where(n['path'])}: {n['why']}", file=sys.stderr)
    if not current:
        print(f"No research notes marked current in {where(root)}.")
    for n in current:
        print(f"{where(n['path'])}  (last checked {n['last_checked']}, #{n['issue']}){': ' + n['title'] if n['title'] else ''}")
    return 0


def _research_records(a, patterns: list[str]) -> int:
    """`research stakes` and `research estimate` (#510): the stakes and token
    records in issue comments, from files or with `--fetch`. Writes nothing."""
    name = f"workflow research {a.action}"
    files = [f for f in ("comments", "permissions", "issues") if getattr(a, f) is not None]
    if a.fetch and files:
        print(f"{name}: give --fetch or the files (--comments F --permissions F, and --issues F for the titles), not both", file=sys.stderr)
        return 2
    instead = "give --comments F --permissions F (and --issues F for the titles) in place of --fetch"
    if a.action == "estimate" and a.agents is not None and not re.fullmatch(r"[1-9][0-9]{0,2}", a.agents.strip()):
        print(f"{name}: --agents is how many agents the study will run, a whole number from 1 to {research_records_mod.MAX_AGENTS}", file=sys.stderr)
        return 2
    if a.fetch:
        try:
            prof = load(required=False)
        except ProfileError as e:
            print(f"{name}: {e}", file=sys.stderr)
            return 1
        repo = prof.repo if prof else None
        if not repo:
            print(f"{name}: --fetch needs the profile's project.repo; {instead}", file=sys.stderr)
            return 2
        try:
            issues = fetch_mod._items(fetch_mod.api(f"repos/{repo}/issues?state=all&per_page=100", paginate=True))
            comments = fetch_mod._items(fetch_mod.api(f"repos/{repo}/issues/comments?per_page=100", paginate=True))
            titles = research_records_mod.titles(issues)
            logins: list[str] = []
            for c in research_records_mod.candidates(comments):
                who = posts_mod._login(c)
                if who and who.casefold() not in {x.casefold() for x in logins}:
                    logins.append(who)
            perms = merge_mod._permissions(fetch_mod.permissions_of(repo, logins))
        except (fetch_mod.GhError, research_records_mod.RecordsError, posts_mod.CommentsError, merge_mod.Unreadable) as e:
            print(f"{name}: couldn't read GitHub ({e}); {instead}", file=sys.stderr)
            return 1
    else:
        missing = [f"--{f}" for f in ("comments", "permissions") if getattr(a, f) is None]
        if missing:
            print(f"{name}: missing {' and '.join(missing)}: give --comments F (the issues' comments) and --permissions F "
                  "(their authors' permissions), and --issues F for the titles, or --fetch to read them with gh", file=sys.stderr)
            return 2
        inputs = _json_inputs(a, ["comments", "permissions", "issues"], raw=("comments",))
        for f in files:
            if inputs[f][0] is None:
                print(f"{name}: --{f}: {inputs[f][1] or 'the file holds null'}", file=sys.stderr)
                return 1
        try:
            comments = posts_mod.load_comments(inputs["comments"][0])
        except posts_mod.CommentsError as e:
            print(f"{name}: --comments can't be read: {e}", file=sys.stderr)
            return 1
        try:
            perms = merge_mod._permissions(inputs["permissions"][0])
        except merge_mod.Unreadable as e:
            print(f"{name}: --permissions can't be read: {e.why}", file=sys.stderr)
            return 1
        try:
            titles = research_records_mod.titles(inputs["issues"][0]) if "issues" in inputs else {}
        except research_records_mod.RecordsError as e:
            print(f"{name}: --issues can't be read: {e}", file=sys.stderr)
            return 1
    try:
        got = research_records_mod.read(comments, perms, titles, patterns)
    except (research_records_mod.RecordsError, posts_mod.CommentsError) as e:
        print(f"{name}: {e}", file=sys.stderr)
        return 1
    left_out = got.left_out_stakes if a.action == "stakes" else got.left_out_tokens
    if left_out:
        kind = "a stakes" if a.action == "stakes" else "a token"
        print(f"{name}: left out {left_out} comment{'s' if left_out != 1 else ''} with {kind} record: without the agents' marker, "
              "or posted by an account without write access", file=sys.stderr)
    if a.action == "stakes":
        if a.json:
            _out({"stakes": got.stakes, "left_out": left_out})
        else:
            print("\n".join(research_records_mod.stakes_lines(got.stakes)) if got.stakes else "No stakes records yet.")
        return 0
    e = research_records_mod.estimate(got.tokens, int(a.agents) if a.agents is not None else None)
    if a.json:
        _out({**e, "left_out": left_out})
    else:
        print(research_records_mod.estimate_line(e))
    return 0


def cmd_pr_template(a) -> int:
    """`pr-template`: the pull request template to write, on stdout, and a note on
    stderr. Changes nothing. Exits 3 for a folder of templates (nothing to write)."""
    if a.existing == "":
        print("workflow pr-template: --existing is empty: give the project's template, or leave the flag out", file=sys.stderr)
        return 1
    try:
        r = pr_template_mod.build(KIT_ROOT, Path(a.existing) if a.existing is not None else None)
    except OSError as e:
        print(f"workflow pr-template: can't read {e.filename}: {e.strerror or e}", file=sys.stderr)
        return 1
    except pr_template_mod.TemplateError as e:
        print(f"workflow pr-template: {e}", file=sys.stderr)
        return 1
    if r.note:
        print(r.note, file=sys.stderr)
    if r.text is None:
        return 3
    # Bytes, so the project's own line endings and encoding come through as they are.
    sys.stdout.flush()
    sys.stdout.buffer.write(r.text)
    sys.stdout.buffer.flush()
    return 0


def cmd_adopt(a) -> int:
    """`adopt`: rewrite a copy of the starter's names to the person's own, and
    say what changed. Refused in words (exit 1) with nothing written."""
    if a.project == "":
        print("workflow adopt: --project is empty: give the checkout, or leave the flag out", file=sys.stderr)
        return 1
    root = Path(a.project).resolve() if a.project is not None else project_root()
    try:
        r = adopt_mod.adopt(root, a.owner, a.repo, a.name)
    except adopt_mod.AdoptError as e:
        print(f"workflow adopt: {e}", file=sys.stderr)
        return 1
    print(r.text())
    return 0


def _spec_body(path: str) -> str:
    """The spec's body from --body's file, as the session publishes it; raises
    RecordError, in words, for a file that is missing, can't be read, isn't
    UTF-8 text or is empty."""
    if not path:
        raise reviews_mod.RecordError("give --body a file: the spec's body, exactly as you publish it")
    # The end of a long path, where the file's name is.
    shown = reviews_mod._shown(path, 80) if len(path) <= 80 else "…" + reviews_mod._shown(path[-79:], 79)
    p = Path(path)
    try:
        if not p.exists():
            raise reviews_mod.RecordError(f"--body names no file: `{shown}`")
        if not p.is_file():
            raise reviews_mod.RecordError(f"--body `{shown}` isn't a file: give the file holding the spec's body")
        text = p.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        raise reviews_mod.RecordError(f"--body `{shown}` isn't UTF-8 text: give the spec's body as you publish it") from None
    except OSError as e:
        raise reviews_mod.RecordError(f"--body `{shown}` can't be read: {e.strerror or e}") from None
    if not reviews_mod.plain_body(text):
        raise reviews_mod.RecordError(f"--body `{shown}` {reviews_mod.EMPTY_BODY}")
    return text


def cmd_review_record(a) -> int:
    """`review-record`: the comment a review round, a later Correctness pass, or
    a spec's review round (keyed to its body's SHA-256) posts."""
    # Each flag is a list (`append`), so a repeated one is refused rather than
    # the last silently winning; repeated --reviewers add up.
    for flag in ("kind", "round", "commit", "body", "base", "findings"):
        if len(getattr(a, flag) or []) > 1:
            print(f"workflow review-record: give --{flag} once", file=sys.stderr)
            return 2
    if a.measure:
        return _measure(a)
    if a.small_max_lines is not None or a.small_max_files is not None:
        print("workflow review-record: --small-max-lines and --small-max-files go only with --measure", file=sys.stderr)
        return 2
    one = {flag: (getattr(a, flag) or [None])[0] for flag in ("kind", "round", "commit")}
    path = (a.body or [None])[0]
    if path is not None and not (one["kind"] or "").strip():
        one["kind"] = "spec"  # --body alone (or with an empty --kind) is a spec's review
    reviewers = ",".join(a.reviewers) if a.reviewers else None
    found_path = (a.findings or [None])[0]
    try:
        if path is not None:
            reviews_mod.check_key(one["kind"], one["commit"], body_given=True)
        found = None
        if found_path is not None:
            # --findings (#370): every other flag is checked before the file is read.
            reviews_mod.record(**one, reviewers=reviewers, clean=a.clean, findings=findings_mod.Findings())
            found = findings_mod.from_file(found_path)
        body = None if path is None else _spec_body(path)
        # Checked before any git runs: a refused record is never hashed.
        text = reviews_mod.record(**one, reviewers=reviewers, clean=a.clean, body=body, findings=found)
        if reviews_mod._kind(one["kind"]) in ("round", "pass", "research"):
            hashes = _own_hashes(a, one["commit"].strip().lower())
            text = reviews_mod.record(**one, reviewers=reviewers, clean=a.clean, diff=hashes.diff, lines=hashes.lines, findings=found)
    except (reviews_mod.RecordError, findings_mod.FindingsError) as e:
        print(f"workflow review-record: {e}", file=sys.stderr)
        return 2
    sys.stdout.write(text)
    return 0


def cmd_hand_off(a) -> int:
    """`hand-off` (#371): the comment a session posts on its pull request when
    a fresh session carries the review on."""
    flags = ("commit", "round", "passes", "record", "tickets")
    for flag in flags:
        if len(getattr(a, flag) or []) > 1:
            print(f"workflow hand-off: give --{flag} once", file=sys.stderr)
            return 2
    one = {flag: (getattr(a, flag) or [None])[0] for flag in flags}
    try:
        handoff_mod.checked(one["commit"], one["round"], one["passes"])  # the flags before the file
        tickets = () if one["tickets"] is None else handoff_mod.tickets_from(one["tickets"])
        record = None if one["record"] is None else handoff_mod.last_record(_hand_off_record(one["record"]))
        text = handoff_mod.comment(head=one["commit"], round=one["round"], passes=one["passes"], record=record, tickets=tickets)
    except handoff_mod.HandOffError as e:
        print(f"workflow hand-off: {e}", file=sys.stderr)
        return 2
    sys.stdout.write(text)
    return 0


def _hand_off_record(path: str) -> str:
    """`hand-off --record`'s text, refused in words when it can't be read."""
    p = Path(path)
    try:
        return p.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        raise handoff_mod.HandOffError("--record isn't UTF-8 text: give the record as posted (its record.md)") from None
    except OSError as e:
        raise handoff_mod.HandOffError(f"--record can't be read: {e.strerror or e}") from None


def _own_hashes(a, commit: str) -> own_changes_mod.Hashes:
    """A round's or pass's hashes of its own changes (#258): from the merge base
    of `origin/<base>`, fetched first, to `commit`, never the working head.
    Whatever stops them, they are `unknown`, with a note on standard error:
    the record still counts, and standard output stays the record alone."""
    unknown = f"{own_changes_mod.UNKNOWN} for diff and lines"
    try:
        prof = _load()
    except ProfileError as e:  # `load` words a file it can't read (#829)
        if _given_base(a) is None:
            _record_note(f"couldn't read the profile for the base branch ({e}): {unknown}")
            return own_changes_mod.UNKNOWN_HASHES
        prof = None
    try:
        base, source = _base(a, prof)
        return own_changes_mod.local(prof.root if prof else project_root(), commit, base, _record_note, source)
    except (small_mod.CantMeasure, own_changes_mod.CantHash) as e:
        _record_note(f"can't hash the pull request's own changes: {e}: {unknown}")
        return own_changes_mod.UNKNOWN_HASHES


def _record_note(text: str) -> None:
    print(f"workflow review-record: {text}", file=sys.stderr)


def _given_base(a) -> str | None:
    return (a.base or [None])[0]


def _base(a, prof) -> tuple[str, str]:
    """`review-record`'s base branch, and where it came from, for a name git
    refuses: `--base`, else the profile's."""
    if _given_base(a) is not None:
        return _given_base(a), "--base"
    return prof.base_branch, "the profile's project.base_branch"


def _measure(a) -> int:
    """`review-record --measure` (#257): the commit's counted lines and files
    against the merge base of `origin/<base>`, and whether they are within the
    small threshold, counted as `merge-check` counts them. Writes no record:
    standard output is only the measurement, every note goes to standard error."""
    given = [f"--{f}" for f in ("kind", "round", "body", "reviewers", "findings") if getattr(a, f)] + (["--clean or --not-clean"] if a.clean is not None else [])
    if given:
        print(f"workflow review-record: --measure writes no record: leave out {', '.join(given)}", file=sys.stderr)
        return 2
    commit = (a.commit or [""])[0].strip().lower()
    if not gitnames.is_commit_id(commit):
        print("workflow review-record: --measure needs --commit, the full 40-character SHA to measure (`git rev-parse HEAD`)", file=sys.stderr)
        return 2
    try:
        prof = _load()
    except ProfileError as e:  # `load` words a file it can't read (#829)
        print(f"workflow review-record: can't measure: couldn't read the profile: {e}", file=sys.stderr)
        return 1
    try:
        base, source = _base(a, prof)
        ref = small_mod.base_ref(prof.root, base, _record_note, source)
        changes = small_mod.local_changes(prof.root, commit, ref)
    except small_mod.CantMeasure as e:
        print(f"workflow review-record: can't measure: {e}", file=sys.stderr)
        return 1
    m = small_mod.measure(changes, small_mod.suite_globs(prof), a.small_max_lines or prof.small_max_lines, a.small_max_files or prof.small_max_files)
    print(m.text())
    return 0


def cmd_evidence(a) -> int:
    prof = load()
    root = prof.root
    if a.base_count is not None and a.base_ref:
        print("workflow: give --base-count or --base-ref, not both", file=sys.stderr)
        return 2
    if a.all and a.suite:
        print("workflow: give --all or --suite, not both", file=sys.stderr)
        return 2
    # A bad ref fails before anything runs.
    base_sha = evidence_mod.resolve_ref(root, a.base_ref) if a.base_ref else None
    dirty = evidence_mod.dirty_paths(root) if a.allow_dirty else []
    watch = evidence_mod.TreeWatch()  # the tree as the suites start, and what changed while they ran (#703)
    selection = evidence_mod.Selection(None)
    if base_sha and not a.suite and not a.all:
        selection = evidence_mod.select(prof, root, a.base_ref, base_sha)
    only = a.suite or selection.names
    if only == []:  # no suite needed: nothing runs here or on the base
        sha, results = evidence_mod.checked_head(root, a.allow_dirty), []
    else:
        sha, results = evidence_mod.collect(prof, root, only=only, fresh=a.fresh, allow_dirty=a.allow_dirty, watch=watch)
        dirty = watch.started
    base_count, label, problem, notes = a.base_count, "", "", []
    if a.base_ref and only != []:
        b = evidence_mod.base_count_from_ref(prof, root, a.base_ref, only=only, fresh=a.fresh, sha=base_sha)
        base_count, notes = b.count, b.notes
        label = f"`{a.base_ref}` at `{b.sha[:12]}`"
        if b.problem:
            problem = f"no usable base count from {a.base_ref}: {b.problem}"
    ok, md = evidence_mod.report(
        sha, prof, results, base_count, dirty=dirty, base_label=label, base_problem=problem, base_notes=notes,
        selection=selection, changed=watch.changed,
    )
    print(md)
    return 0 if ok else 1


def cmd_repair(a) -> int:
    prof = load()
    set_up = repair_mod.setup(prof.setup, prof.setup_check, prof.root, repair_mod.HOOK_BUDGET)
    res = repair_mod.run(prof.repair, prof.root)
    text = "\n".join(x for x in (repair_mod.setup_summary(set_up), repair_mod.summary(res)) if x)
    print(text or "no [repair] commands in the profile, and the project's setup is in place")
    return 1 if set_up and set_up[1] else 0


def cmd_vendor(a) -> int:
    project = Path(a.project).resolve() if a.project else project_root()
    if a.action == "verify":
        r = vendor_mod.verify(project)
        _out(r)
        problems = []
        if r["missing"]:
            problems.append("missing: " + ", ".join(r["missing"]))
        if not r["hooks_ok"]:
            problems.append("the kit's hooks aren't all in .claude/settings.json; run `vendor update`")
        if not r["guard_ok"]:
            how = "; ".join(r["guard_differs"]) or (
                "its matcher, or a field of its hook such as timeout, onFailure or command")
            problems.append(
                f"the guard's hook entry in .claude/settings.json differs from the kit's: {how}. "
                "`vendor update` writes the kit's guard back; if this line is still there after the update, "
                "a PreToolUse hook naming the kit's CLI stays until you remove it or move it to another event"
            )
        if r["plugin_also_enabled"]:
            problems.append(f"the {vendor_mod.PLUGIN_KEY} plugin is enabled too: pick one mode")
        if r["conflicts"]:
            problems.append(
                "unresolved conflicts (merge each <file>.new by hand, then `vendor resolve <file>`): " + ", ".join(r["conflicts"])
            )
        if a.strict and r["changed"]:
            problems.append(
                "changed since vendored (`vendor resolve --keep <file>` records a deliberate edit): " + ", ".join(r["changed"])
            )
        if a.strict and r["mattpocock"] == "not_vendored":
            problems.append(vendor_mod.MP_MISSING)
        for x in problems:  # paths from the lock among them: escaped, one line each
            print(f"workflow vendor verify: {issues_mod.escape_unprintable(x)}", file=sys.stderr)
        return 1 if problems else 0
    if a.action == "resolve":
        _out(vendor_mod.resolve(project, a.path, keep=a.keep))
        return 0
    kit = Path(a.kit).resolve() if a.kit else KIT_ROOT
    mp = Path(a.mattpocock).resolve() if a.mattpocock else None
    r = vendor_mod.install(
        kit,
        project,
        mp,
        update=a.action == "update",
        adopt=a.adopt,
        strict_pin=a.strict_pin,
        no_mattpocock=a.no_mattpocock,
    )
    for w in r["warnings"]:  # a hook's command from the settings among them: escaped, one line each
        print(f"warning: {issues_mod.escape_unprintable(w)}", file=sys.stderr)
    # Counts for the routine lists; every path that needs a look in full, the
    # project's own edits kept over the kit's included.
    _out({k: (len(v) if k in ("written", "unchanged") else v) for k, v in r.items()})
    return 0


# ---------- hooks ----------


def _deny_json(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))


def _is_restore(event) -> bool:
    """With the profile missing or invalid, a firm session may still run exactly
    the commands that put the kit back (the vendored hook command allows the
    same when the CLI itself is missing)."""
    if not isinstance(event, dict) or event.get("tool_name") != "Bash":
        return False
    inp = event.get("tool_input")
    cmd = inp.get("command") if isinstance(inp, dict) else None
    return isinstance(cmd, str) and " ".join(cmd.split()) in vendor_mod.RESTORE_COMMANDS


def _role_label(role: str) -> str:
    odd = roles.unrecognised()
    return f"{role} session (WORKFLOW_ROLE={odd!r} isn't a role, so treated as ticket)" if odd else f"{role} session"


# The guard's time budget, 5 seconds under the hook's 30-second timeout: a guard
# still deciding when it runs out is refused in ticket and conductor sessions
# with its own reason, and takes the can't-decide fallback in an attended one,
# with time left to read the event again. A hook that outlasts its timeout
# blocks too (`onFailure: "block"`, #57), but only on Claude Code 2.1.295 or
# later, and with no reason given.
GUARD_BUDGET = float(vendor_mod.GUARD_TIMEOUT - 5)


class _OverBudget(BaseException):
    """Raised when the guard runs out of time. A BaseException, so no
    `except Exception` inside the guard can swallow it."""


@contextlib.contextmanager
def _budget(seconds: float):
    """Raise _OverBudget in the main thread after `seconds` (where the platform has
    SIGALRM; a regex match is interrupted too, since `re` checks for signals)."""
    if not hasattr(signal, "setitimer") or threading.current_thread() is not threading.main_thread():
        yield
        return
    if seconds <= 0:
        raise _OverBudget()

    def over(signum, frame):
        raise _OverBudget()

    previous = signal.getsignal(signal.SIGALRM)
    try:
        signal.signal(signal.SIGALRM, over)
        signal.setitimer(signal.ITIMER_REAL, seconds)
        yield
    finally:
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
        finally:  # even when the alarm goes off here
            signal.signal(signal.SIGALRM, previous)


def _cant_decide(event, why: str, solo: bool | None = None, fixes: str = fallback.FIXES, planning: bool = False) -> int:
    """The can't-decide fallback (`fallback`, #53) in an attended session (or,
    with `planning`, a session `_planning` treats as one): a push
    or a merge is asked, or refused in solo mode or where nobody is asked;
    anything else is left alone. A missing profile (the kit isn't set up) is
    left alone too, as `missing` reads it. Always 0, and never raises: a hook
    that exits non-zero would let the tool run, or, once the hook blocks on
    failure, block them all."""
    try:
        if solo is None:
            root = project_root()
            try:
                if missing(root / PROFILE_PATH):
                    return 0
            except OSError:
                pass  # there, but can't be read: decided as for an invalid one
            solo = fallback.solo(root)
        d = fallback.decide(event, solo, why, fixes)
        if d:
            out = fallback.output(d[0], f"[workflow guard, {_planning_label() if planning else _role_label('attended')}] {d[1]}")
            print(json.dumps(out))
    except Exception:
        pass
    return 0


def _ticket_branch_without_the_kit(event: dict) -> bool:
    """With the profile unreadable, whether the branch matches its
    `run.ticket_branch`, read as the old-Python fallback reads it."""
    try:
        cwd = event.get("cwd")
        return _old_python._firm(os.environ, cwd if isinstance(cwd, str) and cwd else str(project_root()))
    except Exception:
        return False


def _planning(role: str | None, firm: str | None, root=None) -> bool:
    """Whether the can't-decide fallback treats this session as a planning
    session (#342): under `code_writers = "ticket"`, read from a plain line of
    the working tree's profile or the base's (`fallback.ticket_rule`), a
    session that is a ticket session only by its branch (`firm` None) or by a
    WORKFLOW_ROLE that isn't a role. Never one with WORKFLOW_ROLE=ticket, nor
    one without a working tree's profile."""
    if role != "ticket" or (firm is not None and roles.unrecognised() is None):
        return False
    try:
        root = Path(root or project_root())
        # Without a working tree's profile the CLI refuses as before (restore it).
        return (root / PROFILE_PATH).is_file() and fallback.ticket_rule(root)
    except Exception:
        return False


def _role_without_the_kit(event, firm: str | None) -> tuple[str | None, bool]:
    """(the role, whether `_planning` makes it a planning session) where the
    profile can't be read: WORKFLOW_ROLE's, else "ticket" on a branch matching
    `run.ticket_branch` as the old-Python fallback reads it, else None."""
    role = firm or ("ticket" if _ticket_branch_without_the_kit(event if isinstance(event, dict) else {}) else None)
    return role, _planning(role, firm)


def _planning_label() -> str:
    odd = roles.unrecognised()
    why = f"WORKFLOW_ROLE={odd!r} isn't a role" if odd else "WORKFLOW_ROLE isn't set"
    return f'planning session ({why}, and only ticket sessions write code: code_writers = "ticket")'


def _hook_guard(event, raw: str = "") -> int:
    firm = roles.env_role()
    if not isinstance(event, dict):  # malformed: nothing can be checked
        role, planning = _role_without_the_kit({}, firm)
        if role in ("ticket", "conductor") and not planning:
            _deny_json(f"[workflow guard, {_role_label(role)}] the hook's event wasn't a JSON object, so nothing could be checked and this was refused")
            return 0
        return _cant_decide(fallback.read_event(raw), "the hook's event couldn't be read as a JSON object", planning=planning)
    try:
        prof = load(required=False)
    except ProfileError as e:
        role, planning = _role_without_the_kit(event, firm)
        if role in ("ticket", "conductor") and not planning:
            if not _is_restore(event):
                _deny_json(f"[workflow guard, {_role_label(role)}] the profile is invalid, so nothing can be checked: {e}. Fix .claude/workflow/profile.toml in a PR from an attended session, or restore it: git checkout -- .claude/workflow")
            return 0
        print(f"workflow guard hook: the profile is invalid, so the guard can't check anything: {e}", file=sys.stderr)
        return _cant_decide(event, f"the profile is invalid ({e})", planning=planning)
    if prof is None:
        if firm in ("ticket", "conductor") and not _is_restore(event):
            _deny_json(
                f"[workflow guard, {_role_label(firm)}] the workflow profile is missing; nothing can be checked, so this was refused. "
                "Restore it with: git checkout -- .claude/workflow"
            )
        return 0
    root = prof.root
    cwd = Path(event.get("cwd") or root)
    role: str | None = None
    try:
        with _budget(GUARD_BUDGET - (time.monotonic() - _STARTED)):
            # A cwd with no branch (outside the repository, e.g. /tmp) takes the project root's.
            role = roles.role(cwd, prof.ticket_branch, fallback=root)
            d = guard_mod.decide(event, prof, role, root, roles.current_branch(cwd), role_from_env=firm is not None, cwd=event.get("cwd") or None)
    except _OverBudget:
        # A role not read in time is the strictest, unless the rule says that
        # without WORKFLOW_ROLE=ticket no session gets more than a planning session's.
        strictest = role or firm or "ticket"
        planning = _planning(strictest, firm, root)
        role = "attended" if planning else strictest
        label = _planning_label() if planning else _role_label(role)
        # Solo mode refuses what touches the base branch, so a check not finished in time is refused too.
        if role in ("ticket", "conductor") or (role == "attended" and prof.ruleset is False):
            _deny_json(f"[workflow guard, {label}] the guard ran out of time ({GUARD_BUDGET:g} seconds) checking this, so it was refused; split the command, or give it smaller files")
            return 0
        return _cant_decide(
            event,
            f"it ran out of time ({GUARD_BUDGET:g} seconds) checking this",
            prof.ruleset is False,
            "To have it checked, split the command, or give it smaller files.",
            planning=planning,
        )
    except Exception as e:  # fail closed where a person isn't there to notice
        planning = _planning(role or firm, firm, root)
        if not planning and (role in ("ticket", "conductor") or (role is None and firm in ("ticket", "conductor"))):
            _deny_json(f"[workflow guard, {_role_label(role or firm)}] the guard failed ({type(e).__name__}: {e}), so this was refused; rephrase the command more simply")
            return 0
        return _cant_decide(event, f"it failed ({type(e).__name__}: {e})", prof.ruleset is False, planning=planning)
    if d.action == "allow":
        return 0  # never force "allow": the normal permission rules still apply
    reason = f"[workflow guard, {d.label or _role_label(role)}] {d.reason}"
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": d.action,
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    return 0


def _hook_gate(event: dict) -> int:
    prof = load(required=False)
    if prof is None:
        return 0
    root = prof.root
    if roles.role(Path(event.get("cwd") or root), prof.ticket_branch, fallback=root) != "ticket":
        return 0
    reason = gate_mod.decide(event)
    if reason:
        print(json.dumps({"decision": "block", "reason": reason}))
    return 0


def _hook_context(event: dict) -> int:
    prof = load(required=False)
    root = prof.root if prof else project_root()
    files = context_mod.flow_files(root, KIT_ROOT, prof.flow_addendum if prof else "")
    prompt, session = event.get("prompt") or "", event.get("session_id") or ""
    ctx = context_mod.context_for(prompt, session, files)
    role: list[str] = []  # read once, and only when something would be added

    def attended() -> bool:
        if not role:
            role.append(roles.role(root, prof.ticket_branch))
        return role[0] == "attended"

    # A ticket named to the conductor goes to a ticket session, never built
    # by the conductor itself (#308): the line comes first, beside the flow.
    # Only WORKFLOW_ROLE makes a conductor session, so no branch is read.
    if roles.env_role() == "conductor" and context_mod.names_a_ticket(prompt):
        ctx = context_mod.with_conductor_line(ctx)
    # The guided start at the first prompt (marked whatever it was), and its
    # reminder at each later one: attended sessions only, since ticket and
    # conductor sessions start from a briefing or a charter, never from a menu.
    if prof is not None and prof.guided_start:
        nudge = context_mod.start_for(prompt, session) or context_mod.reminder_for(prompt)
        if nudge and not ctx and attended():
            ctx = nudge
    # The glossary, beside whatever came above, at the first prompt of an
    # attended session for someone new to building (unknown counts as new).
    # Its own marker, set at the first prompt whatever it brings. A failure
    # here never costs the flow or the nudge.
    if prof is not None:
        try:
            if context_mod.first_glossary_prompt(session) and attended() and resolve_experience(root, prof.experience).wording_level == "new":
                ctx = context_mod.with_glossary(ctx, context_mod.glossary_file(root, KIT_ROOT))
        except Exception:
            pass
    if ctx:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": ctx}}))
    return 0


def _hook_repair(event: dict) -> int:
    prof = load(required=False)
    if prof is None:
        return 0
    role = roles.role(prof.root, prof.ticket_branch)
    # A newer kit: offered in attended and conductor sessions, never in a
    # ticket session, which stays on the version its run started with. Asked
    # first, in a few seconds at most, so setup keeps the hook's budget.
    note = updates_mod.notice(updates_mod.check_within(prof.root, KIT_ROOT), role) if role != "ticket" else None
    start = time.monotonic()
    # Only in cloud sessions: a laptop's checkout is its owner's to set up.
    cloud = os.environ.get("CLAUDE_CODE_REMOTE") == "true"
    set_up = repair_mod.setup(prof.setup, prof.setup_check, prof.root, repair_mod.HOOK_BUDGET - 60) if cloud else None
    left = int(repair_mod.HOOK_BUDGET - (time.monotonic() - start))
    deadline = max(0, min(repair_mod.DEADLINE, left))
    text = repair_mod.summary(repair_mod.run(prof.repair, prof.root, deadline=deadline)) if prof.repair else ""
    text = "\n".join(x for x in (repair_mod.setup_summary(set_up), text) if x)
    firm = "set by WORKFLOW_ROLE" if roles.env_role() else "from the branch name"
    text = (text + "\n" if text else "") + f"Workflow role of this session: {role} ({firm})."
    if note:
        text += "\n" + note
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    return 0


HOOKS = {"guard": _hook_guard, "gate": _hook_gate, "context": _hook_context, "repair": _hook_repair}


def cmd_hook(a) -> int:
    raw = ""  # the input with undecodable bytes replaced, for the can't-decide fallback
    try:
        data = sys.stdin.buffer.read()
        raw = data.decode("utf-8", "replace")
        event = json.loads(data.decode("utf-8") or "{}")  # the event itself is read strictly
    except (ValueError, RecursionError, OSError, AttributeError):  # AttributeError: no stdin
        event = None
    if a.name != "guard" and not isinstance(event, dict):
        event = {}  # the guard decides what a malformed event means
    try:
        return _hook_guard(event, raw) if a.name == "guard" else HOOKS[a.name](event)
    except _OutputError:
        raise  # standard output's, not the hook's: `main` says it
    except Exception as e:  # a bug in a hook must not stop the session; say so
        if a.name == "guard":
            firm = roles.env_role()
            role, planning = _role_without_the_kit(event, firm)
            if role in ("ticket", "conductor") and not planning:
                _deny_json(f"[workflow guard] the guard failed ({type(e).__name__}: {e}), so this was refused")
                return 0
            print(f"workflow guard hook failed ({type(e).__name__}: {e})", file=sys.stderr)
            why = f"the profile is invalid ({e})" if isinstance(e, ProfileError) else f"it failed ({type(e).__name__}: {e})"
            return _cant_decide(event if isinstance(event, dict) else fallback.read_event(raw), why, planning=planning)
        if isinstance(e, ProfileError):
            print(f"workflow {a.name} hook: the profile is invalid, so the hook did nothing: {e}", file=sys.stderr)
            return 1
        print(f"workflow {a.name} hook failed ({type(e).__name__}: {e}); it did nothing this time", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="workflow", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("profile")
    s.add_argument("action", choices=["check"])
    s.set_defaults(fn=cmd_profile)

    s = sub.add_parser("ready")
    s.add_argument("--issues")
    s.add_argument("--prs")
    s.add_argument("--fetch", action="store_true")
    s.add_argument("--exclude", help="tickets to leave out, e.g. 13,#143")
    s.add_argument("--only", help="consider only these tickets, e.g. 1,2,3")
    s.add_argument("--override", help="tickets that may share an area with a running one, e.g. 5,6")
    s.add_argument("--first", help="tickets to start right after workflow:infra tickets, in this order, e.g. 7,#5")
    s.add_argument("--running-area", action="append")
    s.add_argument("--slots", type=int)
    s.add_argument("--permissions", metavar="F", help="the permissions of those who posted a spec's review records, in any shape merge-check's --permissions takes; else read with `gh api`")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_ready)

    s = sub.add_parser("status", help="where the project stands: what the guided start offers")
    s.add_argument("--issues")
    s.add_argument("--prs")
    s.add_argument("--fetch", action="store_true")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_status)

    s = sub.add_parser("doctor", help="what's set up and what isn't, each line with a one-sentence fix; changes nothing, exits 0 (--strict: 1 on a gap or a line it couldn't check)")
    s.add_argument("--claude-version", metavar="VERSION", help="Claude Code's version, as `claude --version` prints it (wins over running it)")
    s.add_argument("--rulesets", metavar="F", help="the repository's rulesets, each in full (GET repos/<repo>/rulesets/<id>), as `workflow protection` takes them (or -); else read with `gh api`")
    s.add_argument("--repo", metavar="F", help="the repository's settings (GET repos/<repo>): the merge settings and default branch (or -); else read with `gh api`")
    s.add_argument("--environments", metavar="F", help="the account's environments, as list_environments returns them (or -); only a cloud session can list them, so without it the Cloud line can't be checked")
    s.add_argument("--runs", metavar="F", help="the issues labelled workflow:run, as the GitHub API returns them (or -), for whether a run has been made; else read with `gh api`")
    s.add_argument("--checks", metavar="F", help="the base branch's latest commit's check runs and statuses (GET repos/<repo>/commits/<ref>/check-runs and .../status, every page, in one file), as `workflow protection --checks-ran` reads them (or -), for the \"Require these checks\" offer; else read with `gh api`")
    s.add_argument("--prs", metavar="F", help="the open pull requests, as `workflow ready --prs` takes them (or -), for one that adds required checks to the profile; else read with `gh api`")
    s.add_argument("--org", metavar="F", help="the organisation that owns the repository (GET orgs/<owner>; its plan shows only to its owners) (or -), for whether a private repository can have a merge queue; else read with `gh api`")
    s.add_argument("--ci", metavar="F", help="the check runs of the base's last commits and of recent pull requests' heads, with the workflow runs behind them: a JSON list of {\"sha\", \"base\": true|false, \"check_runs\": GET .../commits/<sha>/check-runs, \"workflow_runs\": GET .../actions/runs?head_sha=<sha>} (or -), for the merge_group check and CI's duration; else read with `gh api`")
    s.add_argument("--commits", metavar="F", help="the base branch's commits (GET repos/<repo>/commits?sha=<base>&per_page=100) (or -), for how often it moved in the last 7 days; else read with `gh api`")
    s.add_argument("--now", metavar="TIME", help="the time the 7 days end at (ISO 8601, e.g. 2026-10-25T12:00:00Z); else now")
    s.add_argument("--json", action="store_true", help="every line's group, id, status, message, fix and offer, for skills; and merge_queue: the queue's state, the merge_group check and the signals")
    s.add_argument("--strict", action="store_true", help="exit 1 when any line is a gap or can't be checked; notes never fail it")
    s.set_defaults(fn=cmd_doctor)

    s = sub.add_parser("protection", help="whether the base branch is protected, read back from GitHub's JSON, or the requests to protect it; changes nothing, sends nothing")
    mode = s.add_mutually_exclusive_group()
    mode.add_argument("--protect", action="store_true", help="print the requests that protect the base branch: the ruleset to create, and the merge settings (needs --repo)")
    mode.add_argument("--require-checks", metavar="F", help="print the request that adds --check names to this ruleset (GET repos/<repo>/rulesets/<id>, in full)")
    mode.add_argument("--merge-queue", metavar="F", help="print the request that adds the merge-queue rule to this ruleset (GET repos/<repo>/rulesets/<id>, in full), with \"up to date\" off; refused unless --doctor's merge_group verdict is clean")
    mode.add_argument("--checks-ran", metavar="F", help="the checks that ran on a commit (GET repos/<repo>/commits/<ref>/check-runs), less those --rulesets require")
    s.add_argument("--statuses", metavar="F", help="with --checks-ran: the commit's statuses (GET repos/<repo>/commits/<ref>/statuses)")
    s.add_argument("--check", action="append", default=[], metavar="NAME", help="a check to require (repeat for each)")
    s.add_argument("--doctor", metavar="F", help="with --merge-queue: what `workflow doctor --json` printed (or -), for its merge_group verdict and CI's longest run")
    s.add_argument("--timeout", metavar="MINUTES", help="with --merge-queue: the check timeout the owner chose, 1 to 360 (default: twice CI's longest run on the base, 60 to 360)")
    s.add_argument("--rulesets", help="the repository's rulesets, each in full (GET repos/<repo>/rulesets/<id>), as a JSON list (or -)")
    s.add_argument("--repo", help="the repository's settings (GET repos/<repo>): the merge settings, and the default branch that ~DEFAULT_BRANCH means")
    s.add_argument("--base", help="the base branch (default: the profile's project.base_branch)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_protection)

    s = sub.add_parser("version", help="the kit's version here, and whether a newer release is out")
    s.add_argument("--fresh", action="store_true", help="ask GitHub again rather than the last six hours' answer")
    alone = s.add_mutually_exclusive_group()
    alone.add_argument("--json", action="store_true")
    alone.add_argument("--repo", action="store_true", help="print only the kit's home on GitHub (owner/repo); no network, so --fresh doesn't apply")
    alone.add_argument("--starter", action="store_true", help="print only the starter template's home on GitHub (owner/repo); no network, so --fresh doesn't apply")
    s.set_defaults(fn=cmd_version)

    s = sub.add_parser("charter")
    s.add_argument("action", choices=["defaults", "questions", "validate", "markdown", "diff", "reuse", "pin-plan", "splice", "estimate"])
    s.add_argument("file", nargs="?")
    s.add_argument("other", nargs="?")
    s.add_argument("--approved", action="store_true", help="also require the owner's approval")
    s.add_argument(
        "--unprotected",
        action="store_true",
        help="defaults, questions, validate: the read-back found the base branch unprotected; with project.ruleset true, "
        "that counts as solo mode (removed protection), so auto-merge isn't offered",
    )
    s.add_argument(
        "--tickets",
        help='markdown, splice: the planned tickets in order with their areas, e.g. "13:messages,143:-"; '
        "estimate: that, or just their number (else the charter's plan)",
    )
    s.add_argument("--estimate", metavar="F", help="markdown, splice: `charter estimate --json`'s output, for the one page's Estimate line")
    s.add_argument("--runs", metavar="F", help="estimate: past runs' workflow:run issues, as JSON (as the GitHub API returns them)")
    s.add_argument("--security", help="estimate: the plan's tickets the review panel would give a security review, e.g. 13,143")
    s.add_argument("--now", metavar="ISO", help="estimate: the time to count from (else now)")
    s.add_argument("--json", action="store_true", help="estimate: as JSON")
    s.add_argument(
        "--queue",
        choices=["on", "off"],
        help="questions, validate: whether the base's ruleset requires a merge queue (read now); with it on, no check may be waived",
    )
    s.add_argument("--body", help="splice: the tracking issue's body (a file, or -)")
    s.add_argument("--charter", help="splice: the charter")
    s.add_argument("--out", help="splice: write the new body here (else print it)")
    s.set_defaults(fn=cmd_charter)

    s = sub.add_parser("state")
    s.add_argument("action", choices=["init", "get", "put", "patch", "drop", "queue", "join", "joined"])
    s.add_argument("--body")
    s.add_argument("--charter")
    s.add_argument("--run-id")
    s.add_argument("--by-hand", type=int)
    s.add_argument("--read-through", type=int, help="init: the id of the tracking issue's newest comment (0 for none)")
    s.add_argument(
        "--queue",
        choices=["on", "off"],
        help="init: whether the base's ruleset requires a merge queue at kick-off, recorded to notice a change (with it on, "
        "no check may be waived); queue: whether it does now, printed as unchanged, changed or recorded (with whether the charter's waivers apply)",
    )
    s.add_argument("--ticket", type=int, help="drop: the ticket whose pull request was queued")
    s.add_argument("--head", type=_head, help="drop: the head commit queued, its full SHA")
    s.add_argument(
        "--answer",
        choices=state_mod.DROP_ANSWERS,
        help="drop: GitHub's answer to queueing it; prints in_queue, waiting, merged, retry, requeued, merge_base or needs_human",
    )
    s.add_argument("--issues", metavar="F", help="join: the open issues as the GitHub API lists them (a list, or `--paginate --slurp`'s pages)")
    s.add_argument("--permissions", metavar="F", help="join: the authors' permissions, in any shape merge-check's --permissions takes")
    s.add_argument("--fetch", action="store_true", help="join: read the open issues and their authors' permissions with `gh api`")
    s.add_argument("--json", action="store_true", help="join, joined: print JSON")
    s.add_argument("--state")
    s.add_argument("--patch")
    s.add_argument("--out")
    s.add_argument(
        "--issue",
        type=_issue,
        metavar="N",
        help="init, put: the tracking issue's number, recorded in .workflow/run/issue (git-ignored) for the guard",
    )
    s.set_defaults(fn=cmd_state)

    s = sub.add_parser("render")
    for f in ("--template", "--ticket", "--charter", "--slots"):
        s.add_argument(f, required=True)
    s.add_argument("--tracking", type=int, required=True)
    s.add_argument("--by-hand", type=int)
    s.add_argument("--out", help="write the briefing to this file")
    s.add_argument("--print", action="store_true", help="print the briefing (the default without --out), to pass to create_session as it is")
    s.set_defaults(fn=cmd_render)

    s = sub.add_parser("comments", help="the owner's own words: their comments without the agents' marker")
    s.add_argument("--file", required=True, help="the issue's comments, as JSON from the GitHub API (or -)")
    s.add_argument("--owner", help="the owner's GitHub login (default: the profile's project.owner)")
    s.add_argument("--since-id", type=int, help="only comments with a greater id (the state's comments_read_through)")
    s.set_defaults(fn=cmd_comments)

    s = sub.add_parser(
        "merge-check", allow_abbrev=False, help="whether a pull request may merge under the merge rule (flow §4), from JSON files; changes nothing, posts nothing, exits 0"
    )
    for name, what in merge_mod.INPUTS.items():
        source = {
            "preview": "#41's preview reader: state built, building, failed or none; url; commit",
            "pr": "as JSON from the GitHub API",
            "compare": "as JSON from the GitHub API",
            "threads": "GraphQL's reviewThreads, with totalCount and pageInfo, every page",
        }.get(name, "as JSON from the GitHub API, every page")
        s.add_argument(f"--{name}", metavar="F", help=f"{what} ({source}); a file, or - for standard input")
    s.add_argument(f"--{merge_mod.RECORDED}", metavar="F", help="a pull request of research notes, after the look at a fix: its own changes at that research record's commit (GET repos/<repo>/compare/<base>...<commit>, as JSON from the GitHub API, or its files); read only then; a file, or -")
    s.add_argument("--fetch", metavar="N", type=_pr_number, help="fetch every input not given as a file for pull request N, through `gh api` (the profile's project.repo), and with [previews] on = true read its try-it link (`workflow preview`); a file given wins")
    s.add_argument("--charter", metavar="F", help="the run's approved charter, as JSON, or the tracking issue's body (its run state holds it): the checks it waives (flow §4.1); ignored in an attended session")
    s.add_argument("--check-logs", metavar="DIR", help="a waived check's log, one file per check, named by its check run's id on the head (<id>, <id>.log or <id>.txt; the id is its job's), as `gh run view --log-failed --job <id>` gives its tail")
    s.add_argument("--asker", metavar="LOGIN", help="the GitHub login of whoever asks (the owner gets \"Ready once you've read\" for kit and CI files)")
    s.add_argument("--review-rounds", metavar="N", type=_review_rounds, help="the review rounds allowed, 1 to 10 (default: the profile's run.review_rounds): after the last one, a clean Correctness pass on the head lifts its findings; a run passes the briefing's")
    s.add_argument("--review-passes", metavar="N|until-clean", type=_review_passes, help="the Correctness passes allowed after the last round, 0 to 10, or until-clean for no cap (default: the profile's run.review_passes): with a number, where one more would be needed, the answer is passes_used_up and the owner decides; a run passes the briefing's; no pass cap applies when the latest counted review record is a rule=2 one")
    s.add_argument("--small-max-lines", metavar="N", type=_small_max_lines, help="the small threshold's changed lines outside tests, 1 to 1000 (default: the profile's run.small_max_lines): a review in which no counted round ran Spec counts only within it; a run passes the briefing's")
    s.add_argument("--small-max-files", metavar="N", type=_small_max_files, help="the small threshold's changed files outside tests, 1 to 50 (default: the profile's run.small_max_files)")
    s.add_argument("--json", action="store_true", help="the decision, its reasons and notes, and each check's name and state, as JSON")
    s.set_defaults(fn=cmd_merge_check)

    s = sub.add_parser(
        "preview", allow_abbrev=False, help="whether a pull request's try-it link is ready for its head commit: state, url and commit, from JSON files or --fetch; changes nothing, posts nothing"
    )
    s.add_argument("--comments", metavar="F", help="the pull request's issue comments, as JSON from the GitHub API or the MCP tools, every page; a file, or - for standard input")
    s.add_argument("--checks", metavar="F", help="the head commit's check runs, as JSON from the GitHub API (GET repos/<repo>/commits/<sha>/check-runs), every page; a file, or -")
    s.add_argument("--sha", metavar="SHA", type=_sha, help="the pull request's head commit")
    s.add_argument("--fetch", metavar="N", type=_pr_number, help="read every input not given for pull request N, through `gh api` (the profile's project.repo); a file given wins")
    s.add_argument("--json", action="store_true", help="state, url and commit as JSON: what `workflow merge-check --preview` takes")
    s.set_defaults(fn=cmd_preview)

    s = sub.add_parser("briefing", help="check a ticket session's copy of its briefing against its `Briefing <hash>` line")
    s.add_argument("action", choices=["verify"])
    s.add_argument("--file", required=True, help="the briefing as the session received it (or -)")
    s.set_defaults(fn=cmd_briefing)

    s = sub.add_parser("index", help="the architecture documents in docs/architecture/: which a change reads, and the pages list; changes nothing")
    isub = s.add_subparsers(dest="action", required=True)
    r = isub.add_parser("reads", help="the overview, when it exists, then, in one sorted list, every page whose Covers: matches a file changed since the merge base with --base or a --paths entry, and every page that covers nothing yet; one path per line")
    r.add_argument("--base", required=True, metavar="REF", help="the base branch's ref, e.g. origin/main: the files changed since the branch's merge base with it count, a moved file at both its paths")
    r.add_argument("--paths", nargs="+", action="extend", metavar="P", help="file paths from the project's root to add, e.g. the files a ticket expects to change; they need not exist yet")
    r.add_argument("--json", action="store_true", help='{"documents": [paths], "pages": [{"file", "matched_by": [globs]}]}; a page that covers nothing yet has "matched_by": []')
    r.set_defaults(fn=cmd_index)
    r = isub.add_parser("pages", help="every page, sorted by path: its file, Covers: globs (or covers nothing yet), interface line (or no interface given) and helpers")
    r.add_argument("--json", action="store_true", help='{"pages": [{"file", "covers": [globs], "interface", "helpers": [{"name", "what"}]}]}')
    r.set_defaults(fn=cmd_index)

    s = sub.add_parser("graph", help="the project graph: what rests on a decision; calls no model, writes nothing but the base branch's fetch")
    gsub = s.add_subparsers(dest="action", required=True)
    r = gsub.add_parser("cites", help="each id's citing passages in the base branch's tracked text files at origin/<base>, fetched first, as file:line and sentence grouped by file, and the open issues and pull requests citing it, counts first")
    r.add_argument("ids", nargs="+", metavar="ID", help="#n or ADR:NNNN (a research note's path, like an answer id, isn't read yet)")
    r.add_argument("--issues", metavar="F", help="the issues as the GitHub API lists them, state=all (a list, or --paginate --slurp's pages)")
    r.add_argument("--prs", metavar="F", help="the open pull requests as the GitHub API lists them")
    r.add_argument("--fetch", action="store_true", help="read the issues and open pull requests with gh api, page by page")
    r.add_argument("--json", action="store_true", help='[{"decision", "counts": {"passages", "files", "issues", "built_by", "spec_unsure"}, "passages": [{"file", "line", "sentence", "spec_unsure"}], "issues": [{"number", "kind", "claimed", "sentence", "spec_unsure"}], "built_by": [], "changed_by": []}]')
    r.set_defaults(fn=cmd_graph)

    s = sub.add_parser("research", help="research notes in docs/research/<topic>/: a page's fingerprints, a note's key sources checked against theirs, the notes marked current; past stakes judgements and a study's estimated size; calls no model, writes only the two files fingerprint is given")
    rsub = s.add_subparsers(dest="action", required=True)
    r = rsub.add_parser("fingerprint", help="a page's text, paragraph by paragraph, each with the SHA-256 of its text as fetched")
    r.add_argument("url", help="the page's link, as the note cites it")
    r.add_argument("--page", metavar="F", help="the page, saved as a file (HTML, or plain text)")
    r.add_argument("--fetch", action="store_true", help="fetch the link (http or https only)")
    r.add_argument("--saved", metavar="F", help="write the saved copy here (with --fingerprints): its Source, Accessed and Third-party text lines, then the paragraphs, the profile's [sensitive].patterns left out")
    r.add_argument("--fingerprints", metavar="F", help="write the fingerprint file here (with --saved), named <name>.fingerprints: `url: <link>`, then one `<position> <sha256>` line per paragraph")
    r.add_argument("--json", action="store_true")
    r.set_defaults(fn=cmd_research)
    r = rsub.add_parser("check", help="a note's key sources against their fingerprints, as a set: unchanged, the new paragraphs and the paragraphs gone (each with its hash), or can't fetch")
    r.add_argument("--note", metavar="F", required=True, help="the note, docs/research/<topic>/note.md")
    r.add_argument("--page", metavar=("URL", "F"), nargs=2, action="append", help="a key source's page, saved as a file (repeat for each)")
    r.add_argument("--fetch", action="store_true", help="fetch every key source not given with --page")
    r.add_argument("--json", action="store_true")
    r.set_defaults(fn=cmd_research)
    for action, what in (("stakes", "every past stakes judgement, one per line, in the order given (as GitHub gives them, oldest first)"),
                         ("estimate", "how many agents a study will run and a rough token count, averaged from past full studies' token records, else from the per-agent figure")):
        r = rsub.add_parser(action, help=f"{what}; only agents' comments from accounts with write access count")
        r.add_argument("--comments", metavar="F", help="the issues' comments, as GitHub gives them (GET repos/<repo>/issues/comments, every page)")
        r.add_argument("--permissions", metavar="F", help="their authors' permissions, in any shape merge-check's --permissions takes")
        r.add_argument("--issues", metavar="F", help="the issues, for their titles (GET repos/<repo>/issues?state=all, every page)")
        r.add_argument("--fetch", action="store_true", help="read the issues, their comments and the permissions with gh")
        if action == "estimate":
            r.add_argument("--agents", metavar="N", help="how many agents this study will run, when known (1 to 999)")
        r.add_argument("--json", action="store_true")
        r.set_defaults(fn=cmd_research)
    r = rsub.add_parser("notes", help="the research notes marked `Status: current`")
    r.add_argument("--dir", metavar="DIR", help="the research folder (default: the project's docs/research)")
    r.add_argument("--json", action="store_true")
    r.set_defaults(fn=cmd_research)

    s = sub.add_parser("pr-template", help="print the pull request template to write, with \"In plain words\" at the top; changes nothing")
    s.add_argument("--existing", metavar="FILE", help="the project's template: the headings go above its content (or its .github/PULL_REQUEST_TEMPLATE/ folder)")
    s.set_defaults(fn=cmd_pr_template)

    s = sub.add_parser("adopt", help="make a copy of the starter yours: the profile's owner, name and repo, CODEOWNERS, the Worker's, package's and README's names")
    s.add_argument("--owner", required=True, metavar="LOGIN", help="your GitHub login, without the @")
    s.add_argument("--repo", required=True, metavar="OWNER/NAME", help="the copy's repository on GitHub")
    s.add_argument("--name", required=True, help="the project's name; the Worker and the package get it in lower case with dashes")
    s.add_argument("--project", metavar="DIR", help="the checkout (default: this one)")
    s.set_defaults(fn=cmd_adopt)

    s = sub.add_parser(
        "review-record", allow_abbrev=False, help="the record a review round or a later Correctness pass posts on the pull request, or a spec's review on the spec"
    )
    s.add_argument("--kind", action="append", help="`round`, `pass` for a Correctness pass after the last round, `spec` for a spec's review (the default with --body), or `research` for a research check (round 1) or the look at a fix (round 2) on a pull request of research notes")
    s.add_argument("--round", action="append", help="the round's number; for a pass, the round it follows")
    s.add_argument("--commit", action="append", help="the full SHA the round covered (`git rev-parse HEAD`)")
    s.add_argument("--body", action="append", metavar="FILE", help="a spec's review: the file holding the spec's body as you publish it, in place of --commit; the record names its SHA-256")
    s.add_argument("--reviewers", action="append", help="those that ran, comma-separated: " + ",".join(reviews_mod.REVIEWERS) + "; a spec's review takes " + ",".join(reviews_mod.SPEC_REVIEWERS) + ", or " + reviews_mod.CHECKER + " alone for the one read after the last round; a research record takes " + reviews_mod.RESEARCH_REVIEWER + " alone")
    result = s.add_mutually_exclusive_group()
    result.add_argument("--clean", dest="clean", action="store_true", default=None, help="nothing left to fix")
    result.add_argument("--not-clean", dest="clean", action="store_false", help="the round found something to fix")
    s.add_argument("--findings", action="append", metavar="FILE", help="a round's or pass's findings file (JSON: each finding's mark, mechanism, reproducer and flags, the last review's outcomes, the split flag; `{\"findings\": []}` for none): writes a rule=2 record whose result is worked out from the marks, so no --clean or --not-clean")
    s.add_argument("--measure", action="store_true", help="write no record: print --commit's changed lines and files outside tests, against the merge base of origin/<base>, and whether they are within the small threshold, counted as merge-check counts them")
    s.add_argument("--base", action="append", metavar="BRANCH", help="the base branch, fetched as origin/<base> first (default: the profile's project.base_branch)")
    s.add_argument("--small-max-lines", metavar="N", type=_small_max_lines, help="with --measure: the small threshold's changed lines, 1 to 1000 (default: the profile's run.small_max_lines)")
    s.add_argument("--small-max-files", metavar="N", type=_small_max_files, help="with --measure: the small threshold's changed files, 1 to 50 (default: the profile's run.small_max_files)")
    s.set_defaults(fn=cmd_review_record)

    s = sub.add_parser("hand-off", allow_abbrev=False, help="the hand-off comment a session posts on its pull request, so a fresh session carries the review on")
    s.add_argument("--commit", action="append", help="the full SHA of the head the hand-off covers (`git rev-parse HEAD`)")
    s.add_argument("--round", action="append", help="the review rounds so far (0 for none)")
    s.add_argument("--passes", action="append", help="the Correctness passes so far (0 for none)")
    s.add_argument("--record", action="append", metavar="FILE", help="the last review's record as posted (its record.md, a rule=2 one), from the first round on: its findings that block are the open ones (those marked blocks, and a security problem the change adds marked a ticket to fix it), a security finding shown by its area only")
    s.add_argument("--tickets", action="append", metavar="N,N", help="the tickets filed so far, comma-separated (the record's own are added)")
    s.set_defaults(fn=cmd_hand_off)

    s = sub.add_parser("evidence")
    s.add_argument("--suite", action="append")
    s.add_argument("--all", action="store_true", help="every suite, whatever commands.select_suites says the files need")
    s.add_argument("--base-count", type=int)
    s.add_argument("--base-ref", help="run the same suites on a worktree of this branch for the base count")
    s.add_argument("--fresh", action="store_true")
    s.add_argument("--allow-dirty", action="store_true", help="run on a dirty tree to try a profile (not a proof of the commit)")
    s.set_defaults(fn=cmd_evidence)

    s = sub.add_parser("repair")
    s.set_defaults(fn=cmd_repair)

    # Each vendor action is its own parser, so options go before or after a path.
    s = sub.add_parser("vendor")
    vsub = s.add_subparsers(dest="action", required=True)
    for name in ("install", "update"):
        v = vsub.add_parser(name)
        v.add_argument("--kit")
        v.add_argument("--mattpocock", help="a checkout of mattpocock/skills, at the kit's pinned SHA")
        v.add_argument("--no-mattpocock", action="store_true", help="go without Matt Pocock's skills, deliberately")
        v.add_argument("--project")
        v.add_argument("--adopt", action="store_true")
        v.add_argument("--strict-pin", action="store_true", help="refuse a mattpocock checkout not at the kit's pinned SHA")
        v.set_defaults(fn=cmd_vendor)
    v = vsub.add_parser("verify")
    v.add_argument("--project")
    v.add_argument("--strict", action="store_true")
    v.set_defaults(fn=cmd_vendor)
    v = vsub.add_parser("resolve")
    v.add_argument("path", help="the hand-merged file (or, with --keep, the file with a deliberate local edit)")
    v.add_argument("--project")
    v.add_argument("--keep", action="store_true", help="record a deliberate local edit that has no conflict")
    v.set_defaults(fn=cmd_vendor)

    s = sub.add_parser("hook")
    s.add_argument("name", choices=sorted(HOOKS))
    s.set_defaults(fn=cmd_hook)

    out = sys.stdout
    # argparse's help is written as a command's text is (#1067); with no standard
    # output, argparse writes it as it always has.
    sys.stdout = None if out is None else _Stdout(out)
    try:
        try:
            a = p.parse_args(argv)
        except SystemExit:  # argparse's help, or a usage error
            if sys.stdout is not None:
                sys.stdout.flush()  # help meets a closed pipe here, not at exit
            raise
        if a.cmd == "charter" and a.action in {"validate", "markdown", "diff", "reuse", "pin-plan", "estimate"} and not a.file:
            p.error("give the charter file")
        if a.cmd == "charter" and a.action == "diff" and not a.other:
            p.error("charter diff needs OLD and NEW")
        if a.cmd == "charter" and a.action == "splice" and not (a.body and a.charter):
            p.error("charter splice needs --body and --charter")
        if a.cmd == "state" and a.action == "init" and not (a.charter and a.run_id):
            p.error("state init needs --charter and --run-id")
        if a.cmd == "state" and a.action != "init" and not a.body:
            p.error("give --body (the tracking issue's body, a file or -)")
        if a.cmd == "state" and a.issue is not None and a.action not in ("init", "put"):
            p.error("--issue is for state init and state put")
        if a.cmd == "state" and a.action == "put" and not a.state:
            p.error("state put needs --state")
        if a.cmd == "state" and a.action == "patch" and not a.patch:
            p.error("state patch needs --patch")
        if a.cmd == "state" and a.action == "drop" and (None in (a.ticket, a.head, a.answer) or not a.out):
            p.error("state drop needs --ticket, --head, --answer and --out")
        if a.cmd == "state" and a.action == "queue" and not (a.queue and a.out):
            p.error("state queue needs --queue and --out")
        if a.cmd == "state" and a.action == "join" and not (a.out and (a.fetch or (a.issues and a.permissions))):
            p.error("state join needs --out, and --issues and --permissions (or --fetch)")
        if a.cmd == "state" and a.action == "join" and a.fetch and (a.issues or a.permissions):
            p.error("state join: give --fetch or --issues and --permissions, not both")
        # None: descriptor 1 was closed at start, and the command writes nowhere (#1066).
        sys.stdout = _Stdout(_Nowhere() if out is None else out)
        code = a.fn(a)
        sys.stdout.flush()  # what the buffer holds meets a closed pipe here, not at exit
        return code
    except _OutputError as e:
        _drop(out)  # so the rest isn't written again at exit
        if isinstance(e.__cause__, BrokenPipeError):
            return 141  # 128 + SIGPIPE, as a shell gives a command a closed pipe stopped
        print(f"workflow: couldn't write the output: {e.__cause__.strerror or e.__cause__}", file=sys.stderr)
        return 1
    except (InputUnreadable, InputNotText) as e:
        print(_read_refusal(e), file=sys.stderr)
        return 1
    except (ProfileError, state_mod.StateError, render_mod.RenderError, evidence_mod.EvidenceError, vendor_mod.VendorError) as e:
        print(f"workflow: {e}", file=sys.stderr)
        return 1
    finally:
        sys.stdout = out
