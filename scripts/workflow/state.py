"""The run's state: a small JSON block in the tracking issue's body.

The conductor is its only writer. Narrative goes in comments; the block holds
only what the conductor needs to resume: the charter, each ticket's status,
the outward-changes ledger and the owner's lists. `get` reads it out of a body;
`put` writes it back into the body (adding it when absent) after validating
it, and refuses a body over GitHub's limit. In the block, `<` and the backtick
are written as JSON \\u escapes, so no string can close the fence or comment; a
body with two blocks, or half of one, is refused rather than guessed at.

Optional: `wake_trigger`, the id of the poke-only routine that wakes the
conductor when a ticket session ends (`trig_…`), deleted when the run stops.
Optional: `estimate`, the estimate the owner approved (`charter estimate
--json`'s output), so a resumed conductor can splice the one page with it.
Optional: `merge_queue`, whether the ruleset required a merge queue on the base
when last seen (`state init --queue`, then `queue_seen` at each change), used
only to notice a change; null when not known.
Optional: `wind_down`, why the run winds down for good (#349: a session that
wasn't a ticket session, so every other would fail the same way).

A ledger entry naming a revert (`"what": "revert"`, or any entry with a
`revert` field) gives the reverted commit's full SHA in `revert`: the guard's
commit and push rule (#341) lets the conductor revert only a commit the ledger
records the owner allowing (#338, answer 40).

Optional: `joined`, the tickets that joined the run as they were filed (#378,
spec #412 "Runs"): tickets to fix old bugs, tickets to fix late findings and
split tickets, keyed by issue number, each `{"from": <the ticket it was filed
from>, "kind": "old"|"late"|"split"}`, with `"waits": true` when its blockers
(as `workflow ready` reads them) name that ticket. `join` decides who joins; `joined` tells
each one's fate for the run report.

With the queue on, `drop` decides each answer GitHub gives to queueing a
ticket's pull request (#243), and keeps on the ticket what it needs: the heads
seen in the queue with their drops (`queue_heads`), the `failed` answers per
head (`queue_failed`), whether the base was merged in (`base_merged`) and the
last decision (`queue_result`).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import charter as charter_mod
from . import issues as issues_mod
from . import profile as profile_mod

BEGIN = "<!-- workflow-state:begin (written by the conductor; edit only through `workflow state`) -->"
END = "<!-- workflow-state:end -->"
_BLOCK = re.compile(r"<!-- workflow-state:begin[^>]*-->\s*```json\s*(.*?)\s*```\s*<!-- workflow-state:end -->", re.S)

BODY_LIMIT = 65_536
# `carry-on`: not clean at the run's end time, handed on to the next run (#380).
TICKET_STATUSES = {"queued", "running", "in-review", "merged", "needs-human", "set-aside", "skipped", "carry-on"}
RUN_STATUSES = {"running", "stopping", "stopped"}


class StateError(ValueError):
    pass


def empty(charter: dict | None = None) -> dict:
    return {
        "version": 1,
        "run_id": None,
        "charter": charter,
        "tickets": {},
        "overrides": [],
        "ledger": [],
        "for_owner": [],
        "by_hand_issue": None,
        "stopped": None,
        # The newest tracking-issue comment the conductor has read (its id), or
        # None before the first check-in: the owner's comments after it are new.
        "comments_read_through": None,
        "kickoff_tickets": [],
        "ci_minutes_at_start": None,
        "merge_queue": None,
        "status": "running",
    }


def _int(v) -> bool:
    return issues_mod.is_whole(v)


def _iso(v) -> bool:
    return charter_mod._time(v) is not None


_HEAD = re.compile(r"[0-9a-f]{40}")  # as merge-check reads a head

# What `drop` takes: GitHub's answer to `PUT pulls/<n>/merge-async` with
# `merge_action: merge_queue`, as #243 names them, and what it prints.
DROP_ANSWERS = ("202-enqueued", "202-pending", "200-waiting", "200-merged", "409", "failed", "refused")
DROP_RESULTS = {"in_queue", "waiting", "merged", "retry", "requeued", "merge_base", "needs_human"}
FAILED_LIMIT = 3


def is_head(v) -> bool:
    """A full commit SHA in lower case."""
    return isinstance(v, str) and bool(_HEAD.fullmatch(v))


def _counts(v) -> bool:
    return isinstance(v, dict) and all(is_head(k) and _int(n) and n >= 0 for k, n in v.items())


# Optional ticket fields and their checks.
TICKET_FIELDS = {
    "pr": (lambda v: _int(v) and v > 0, "an issue number"),
    "rounds": (lambda v: _int(v) and v >= 0, "a whole number"),
    "attempts": (lambda v: _int(v) and v >= 0, "a whole number"),
    "stopped_head": (lambda v: isinstance(v, str) and bool(v.strip()), "a commit SHA"),
    "area": (lambda v: isinstance(v, str) and bool(v.strip()), "an area name"),
    "started_at": (_iso, "an ISO time with its zone"),
    "merged_at": (_iso, "an ISO time with its zone"),
    # When a row first marked it `merged` or `in-review` since its `started_at` (#672): with no note from its session
    # yet, the conductor keeps the session for its evidence report at most 180 minutes from then ("Keeping a session
    # for its evidence report").
    "settled_at": (_iso, "an ISO time with its zone"),
    # When the conductor asked the owner a question on this needs-human ticket in this run.
    "asked_at": (_iso, "an ISO time with its zone"),
    # When the conductor saw its pull request at `passes_used_up` with its own profile unreadable, so
    # whether it is at the cap couldn't be told; step 2 looks again at each check-in until the profile reads.
    "cap_unknown_at": (_iso, "an ISO time with its zone"),
    # The hash on the last line of the briefing it was sent (`Briefing <hash>`).
    "briefing": (lambda v: isinstance(v, str) and bool(re.fullmatch(r"[0-9a-f]{12}", v)), "the briefing's 12-character hash"),
    # The merge queue (`drop`): each head seen in it, with its drops; `failed` answers per head.
    "queue_heads": (_counts, "an object of commit SHAs and whole numbers"),
    "queue_failed": (_counts, "an object of commit SHAs and whole numbers"),
    "base_merged": (lambda v: isinstance(v, bool), "true or false"),
    "queue_result": (lambda v: isinstance(v, str) and v in DROP_RESULTS, "one of " + ", ".join(sorted(DROP_RESULTS))),
    # The pull request's head when the owner's "also #<n>" asked for a code fix (#361): it is held, never merged,
    # queued or armed, until a commit carrying the fix is pushed and reviewed.
    "requeued_head": (is_head, "a full commit SHA in lower case"),
}


def validate(s: Any) -> list[str]:
    p: list[str] = []
    if not isinstance(s, dict):
        return ["state must be a JSON object"]
    if s.get("version") != 1:
        p.append("version must be 1")
    if s.get("charter") is not None:
        p += [f"charter: {x}" for x in charter_mod.validate(s["charter"])]
    t = s.get("tickets")
    if not isinstance(t, dict):
        p.append("tickets must be an object keyed by issue number")
    else:
        for k, v in t.items():
            if not k.isdigit():
                p.append(f"tickets key {k!r} must be an issue number")
            if not isinstance(v, dict) or not isinstance(v.get("status"), str) or v["status"] not in TICKET_STATUSES:
                p.append(f"tickets[{k}].status must be one of {sorted(TICKET_STATUSES)}")
                continue
            for f, (ok, what) in TICKET_FIELDS.items():
                if f in v and v[f] is not None and not ok(v[f]):
                    p.append(f"tickets[{k}].{f} must be {what}")
    for key in ("overrides", "ledger", "for_owner", "kickoff_tickets"):
        if not isinstance(s.get(key, []), list):
            p.append(f"{key} must be a list")
    kt = s.get("kickoff_tickets") or []
    if isinstance(kt, list) and not all(_int(x) and x > 0 for x in kt):
        p.append("kickoff_tickets must be a list of issue numbers")
    crt = s.get("comments_read_through")
    if crt is not None and not (_int(crt) and crt >= 0):
        p.append("comments_read_through must be a comment id (a whole number) or null")
    ci = s.get("ci_minutes_at_start")
    if ci is not None and (isinstance(ci, bool) or not isinstance(ci, (int, float)) or ci < 0):
        p.append("ci_minutes_at_start must be a number of minutes or null")
    wt = s.get("wake_trigger")
    if wt is not None and not (isinstance(wt, str) and re.fullmatch(r"trig_\w+", wt.strip())):
        p.append("wake_trigger must be the wake routine's trigger id (trig_…) or null")
    est = s.get("estimate")
    if est is not None and not (isinstance(est, dict) and isinstance(est.get("line"), str) and isinstance(est.get("basis"), str)):
        p.append("estimate must be `workflow charter estimate --json`'s output or null")
    if s.get("merge_queue") is not None and not isinstance(s["merge_queue"], bool):
        p.append("merge_queue must be true, false or null")
    jn = s.get("joined")
    if jn is not None:
        if not isinstance(jn, dict):
            p.append("joined must be an object keyed by issue number")
        else:
            for k, v in jn.items():
                if not _NUMBER.fullmatch(k):
                    p.append(f"joined key {k!r} must be an issue number, in ASCII digits with no leading zero")
                if not (
                    isinstance(v, dict) and _int(v.get("from")) and v["from"] > 0 and v.get("kind") in FIX_KINDS
                    and set(v) <= {"from", "kind", "waits"} and isinstance(v.get("waits", False), bool)
                ):
                    p.append(f"joined[{k}] must be {{\"from\": <an issue number>, \"kind\": one of {', '.join(FIX_KINDS)}, \"waits\": true or false, optional}}")
    wd = s.get("wind_down")
    if wd is not None and not (isinstance(wd, str) and wd.strip()):
        p.append("wind_down must be why the run winds down (words) or null")
    if "status" in s and not (isinstance(s["status"], str) and s["status"] in RUN_STATUSES):
        p.append(f"status must be one of {sorted(RUN_STATUSES)}")
    for i, e in enumerate(s.get("ledger") or []):
        if not isinstance(e, dict) or not e.get("what") or not e.get("at") or not e.get("grant"):
            p.append(f"ledger[{i}] needs what, at and grant (the charter line or owner message allowing it)")
        if isinstance(e, dict) and (str(e.get("what")).strip().lower() == "revert" or "revert" in e) and not is_head(e.get("revert")):
            p.append(f"ledger[{i}].revert must be the full commit SHA of the change reverted, in lower case")
    return p


RECOVER = (
    "edit the issue body so it has exactly one block between the markers, "
    "or delete both to start again from `state init`"
)
_BEGIN_MARK = "<!-- workflow-state:begin"
_END_MARK = "<!-- workflow-state:end -->"
# Either marker inside the charter section is refused (`charter.section_problem`, #1046).
MARKERS = (_BEGIN_MARK, _END_MARK)


def _find(body: str) -> re.Match | None:
    """The one state block, None when the body has none, a StateError when it's ambiguous."""
    body = body or ""
    begins, ends = body.count(_BEGIN_MARK), body.count(_END_MARK)
    if begins == 0 and ends == 0:
        return None
    if begins > 1 or ends > 1:
        raise StateError(f"the body has {max(begins, ends)} state blocks, so which one is current is unclear: {RECOVER}")
    if begins != ends:
        which = "a begin marker without an end" if begins else "an end marker without a begin"
        raise StateError(f"the body has {which}: {RECOVER}")
    m = _BLOCK.search(body)
    if not m:
        raise StateError(f"the body has state markers but no ```json block between them: {RECOVER}")
    return m


def _dump(state: dict) -> str:
    """JSON that can't close the code fence or the HTML comment around it: `<` and
    the backtick are written as \\u escapes (json.loads reads both forms)."""
    return json.dumps(state, indent=1, sort_keys=True).replace("<", "\\u003c").replace("`", "\\u0060")


def get(body: str) -> dict | None:
    m = _find(body)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError as e:
        raise StateError(f"the state block is not valid JSON: {e}; {RECOVER}") from e


def put(body: str, state: dict) -> str:
    problems = validate(state)
    if problems:
        raise StateError("refusing to write an invalid state:\n- " + "\n- ".join(problems))
    block = f"{BEGIN}\n```json\n{_dump(state)}\n```\n{END}"
    body = body or ""
    m = _find(body)
    if m:
        new = body[: m.start()] + block + body[m.end() :]
    else:
        new = (body.rstrip() + "\n\n" + block + "\n").lstrip()
    if len(new) > BODY_LIMIT - 1024:
        raise StateError(
            f"the body would be {len(new)} characters, too close to GitHub's {BODY_LIMIT}; "
            "move narrative to comments and finished tickets to the run report"
        )
    return new


# The run's tracking issue, recorded where the guard reads it (#324, #325): its
# number and a newline, under the project's git-ignored `.workflow/`.
ISSUE_FILE = ".workflow/run/issue"


def issue_number(text: Any) -> int | None:
    """The number written as `text`, when it is a whole number above 0 written
    one way only (digits, no sign, space or leading zero, at most 18), else None."""
    return int(text) if isinstance(text, str) and _NUMBER.fullmatch(text) else None


def recorded_issue(root: Path) -> int | None:
    """The run's issue recorded under `root`, None when there is none or the
    file can't be read as one number."""
    text, _ = profile_mod.read_file(Path(root) / ISSUE_FILE)  # never raises, nor opens a folder or a pipe
    return None if text is None else issue_number(text.removesuffix("\n"))


def record_issue(root: Path, number: int) -> None:
    """Record `number` as the run's issue under `root`: nothing written when it
    is recorded already, else the file replaced. A StateError when it can't be."""
    if recorded_issue(root) == number:
        return
    from . import research as research_mod  # the kit's file writer; here, so the guard reading the record never loads it

    try:
        research_mod.write_files([(Path(root) / ISSUE_FILE, f"{number}\n")])
    except research_mod.WriteError as e:
        raise StateError(f"can't record the run's issue in {ISSUE_FILE}: {e.why}") from None


FIX_KINDS = ("old", "late", "split")
# The machine line a ticket session ends a filed ticket with (`build-ticket` §3), in exactly the form its
# listing scans for; the last one in a body is the ticket's own, since a body may quote another's above it.
FIX_LINE = re.compile(r"<!-- workflow:fix-ticket from=([0-9]+) kind=(" + "|".join(FIX_KINDS) + r") -->")
# A ticket number has at most 18 digits, as `issues.parse_number_list` reads one: a last line whose `from`
# is longer is no machine line (never a quoted one above it), and never reaches `int()`, which refuses
# past 4,300 digits (Python 3.11) and would stop every ticket joining.
_MAX_DIGITS = 18
_MAX_NUMBER = 10**_MAX_DIGITS
_OWNER_LABELS = ("owner-task", "ready-for-human")
_NUMBER = re.compile(r"[1-9][0-9]{0,%d}" % (_MAX_DIGITS - 1))  # an issue number as a key, written one way only


def fix_line(body: Any) -> tuple[int, str] | None:
    """(from, kind) from the body's last machine line, or None without one
    (or when its `from` is past 18 digits, leading zeros aside)."""
    found = FIX_LINE.findall(body) if isinstance(body, str) else []
    if not found:
        return None
    digits, kind = found[-1]
    digits = digits.lstrip("0") or "0"
    return (int(digits), kind) if len(digits) <= _MAX_DIGITS else None


def _candidates(issues: Any) -> list[tuple[dict, int, str]]:
    """(issue, from, kind) for each open issue, not a pull request, with a machine line."""
    out = []
    for i in issues if isinstance(issues, list) else []:
        if not (isinstance(i, dict) and _int(i.get("number")) and 0 < i["number"] < _MAX_NUMBER) or "pull_request" in i:
            continue
        if not isinstance(i.get("state"), str) or i["state"].lower() != "open":
            continue
        line = fix_line(i.get("body"))
        if line:
            out.append((i, *line))
    return sorted(out, key=lambda x: x[0]["number"])


def _author(issue: dict) -> str:
    user = issue.get("user")
    login = user.get("login") if isinstance(user, dict) else None
    return login if isinstance(login, str) else ""


def authors(s: dict, issues: Any) -> list[str]:
    """The authors whose permission `join` needs: those of the open tickets
    whose machine line names a ticket of the run or another such ticket.
    Raises StateError for a state with problems."""
    problems = validate(s)
    if problems:
        raise StateError("the state has problems, so nobody joined:\n- " + "\n- ".join(problems))
    cands = _candidates(issues)
    known = {k for k in (s.get("tickets") or {})} | {k for k in (s.get("joined") or {})} | {str(i["number"]) for i, _, _ in cands}
    seen: dict[str, str] = {}
    for i, src, _ in cands:
        login = _author(i)
        if login and str(src) in known:
            seen.setdefault(login.casefold(), login)
    return sorted(seen.values(), key=str.casefold)


def join(s: dict, issues: Any, perms: dict[str, str], repo: str | None = None) -> dict:
    """Record on `s` (changed in place) the open tickets that join the run:
    labelled `ready-for-agent`, not an owner task (`owner-task`,
    `ready-for-human`), not excluded by the charter's scope, by an author with
    write, maintain or admin permission in `perms` (login, casefolded, to
    permission), whose last machine line names a ticket of the run: one in its
    `tickets`, or one that joined (so a joined ticket's own fix tickets join
    too). Labels are read without case, as `workflow ready` reads them. A
    ticket already in `tickets` is of the run already. Whether it is ready to
    start is `workflow ready`'s, so a ticket that joined stays joined. Each
    record keeps `waits` when the ticket's blockers name its source, read as
    `workflow ready` reads them (`repo`, the profile's owner/repo, makes
    `owner/repo#n` and issue URLs this repository's).

    Returns `joined` (those that joined now), `not_joined` (those naming a
    ticket of the run that didn't join, with why) and `first`: every joined
    ticket not yet in `tickets`, in number order, for `workflow ready --first`."""
    problems = validate(s)
    if problems:
        raise StateError("the state has problems, so nobody joined:\n- " + "\n- ".join(problems))
    tickets = s.get("tickets") or {}
    record = dict(s.get("joined") or {})
    c = s.get("charter") if isinstance(s.get("charter"), dict) else {}
    excluded = set((c.get("scope") or {}).get("exclude") or [])
    cands = _candidates(issues)
    new, refused, decided = [], {}, set()
    grew = True
    while grew:  # a source may itself join further down the list
        grew = False
        for i, src, kind in cands:
            n = i["number"]
            if n in decided or str(n) in tickets or str(n) in record:
                continue
            if str(src) not in tickets and str(src) not in record:
                continue
            decided.add(n)
            labels = issues_mod.labels_of(i)
            login = _author(i)
            owner = [x for x in _OWNER_LABELS if x in labels]
            if owner:
                why = f"labelled {owner[0]}: an owner task never joins"
            elif issues_mod.READY_LABEL not in labels:
                why = f"not labelled {issues_mod.READY_LABEL}"
            elif n in excluded:
                why = "excluded by the charter's scope"
            elif not login:
                why = "its author can't be read"
            elif login.casefold() not in perms:
                why = f"`{login}`'s permission wasn't given"
            elif perms[login.casefold()] not in ("admin", "maintain", "write"):
                why = f"`{login}` has no write access"
            else:
                entry = {"from": src, "kind": kind}
                if src in issues_mod.blockers_of(i.get("body"), repo):
                    entry["waits"] = True
                record[str(n)] = entry
                new.append({"number": n, **entry})
                grew = True
                continue
            refused[n] = {"number": n, "from": src, "kind": kind, "why": why}
    if record:
        s["joined"] = record
    return {
        "joined": new,
        "not_joined": [refused[n] for n in sorted(refused)],
        "first": sorted(int(k) for k in record if k not in tickets),
    }


def joined(s: dict) -> list[dict]:
    """Each joined ticket's fate, in number order, for the run report: its
    `status` in the run's tickets (None when it never started), its source's
    (None when the source isn't among them), and `waits_on_source`: it never
    started, it waits on its source (`waits`) and its source didn't merge in
    the run. Raises StateError for a state with problems."""
    problems = validate(s)
    if problems:
        raise StateError("the state has problems:\n- " + "\n- ".join(problems))
    tickets = s.get("tickets") or {}

    def status(n) -> str | None:
        t = tickets.get(str(n))
        return t.get("status") if isinstance(t, dict) else None

    out = []
    for k, v in sorted((s.get("joined") or {}).items(), key=lambda kv: int(kv[0])):
        mine, theirs = status(k), status(v["from"])
        out.append({"number": int(k), "from": v["from"], "kind": v["kind"], "status": mine, "source_status": theirs,
                    "waits_on_source": mine is None and bool(v.get("waits")) and theirs != "merged"})
    return out


def drop(ticket: dict, head: str, answer: str) -> str:
    """What to do with one answer to queueing the ticket's pull request at
    `head` (a full SHA), recorded on `ticket`, which is changed in place:
    - `200-merged` is `merged`; `200-waiting` ("already in a merge queue") is
      `waiting`, never a drop;
    - a head is in the queue from the first answer that shows it there: its
      first `202-enqueued` (`in_queue`) or a `200-waiting`;
    - a later `202-enqueued` of a head in the queue is a drop: the first on that
      head `requeued`, a second `merge_base` (the base is then counted as merged
      in), and any once the base was merged in `needs_human`, whatever the head;
    - `202-pending`, `409`, `refused` and `failed` are `retry`, never drops; the
      third `failed` on one head is `needs_human`."""
    if not is_head(head):
        raise StateError(f"the head must be a full commit SHA in lower case, not {head!r}")
    if answer not in DROP_ANSWERS:
        raise StateError(f"the answer must be one of {', '.join(DROP_ANSWERS)}, not {answer!r}")
    heads = dict(ticket.get("queue_heads") or {})
    if answer == "200-merged":
        result = "merged"
    elif answer == "200-waiting":
        heads.setdefault(head, 0)
        result = "waiting"
    elif answer == "202-enqueued":
        if head not in heads:
            heads[head] = 0
            result = "in_queue"
        else:
            heads[head] += 1
            if ticket.get("base_merged"):
                result = "needs_human"
            elif heads[head] == 1:
                result = "requeued"
            else:
                result = "merge_base"
                ticket["base_merged"] = True
    elif answer == "failed":
        failed = dict(ticket.get("queue_failed") or {})
        failed[head] = failed.get(head, 0) + 1
        ticket["queue_failed"] = failed
        result = "needs_human" if failed[head] >= FAILED_LIMIT else "retry"
    else:
        result = "retry"
    if heads:
        ticket["queue_heads"] = heads
    ticket["queue_result"] = result
    return result


def queue_seen(state: dict, on: bool) -> str:
    """The merge queue's state seen now against the one recorded, in words that
    start `unchanged`, `changed` or `recorded` (when none was), and recorded on
    `state`, which is changed in place, so a change is reported once. When the
    charter waives checks, a change (or a first sighting) says whether they
    apply: not while the queue is on."""
    was = state.get("merge_queue")
    state["merge_queue"] = on
    word = {True: "on", False: "off"}
    if was == on:
        return f"unchanged: the merge queue is {word[on]}"
    if was is None:
        said = f"recorded: the merge queue is {word[on]}"
    else:
        said = f"changed: the merge queue is now {word[on]} (it was {word[was]})"
    c = state.get("charter")
    m = c.get("merge") if isinstance(c, dict) else None
    if isinstance(m, dict) and m.get("waived_checks"):
        if on:
            said += "; the charter's waived checks no longer apply"
        elif was is not None:
            said += "; the charter's waived checks apply again"
    return said


def _approved(state: Any) -> bool:
    c = state.get("charter") if isinstance(state, dict) else None
    return isinstance(c, dict) and c.get("approved") is not None


def patch(current: dict, change: Any) -> dict:
    """The state with a merge patch applied, its charter validated again. A
    charter that was approved must still be approved after the patch: a patch
    can't unapprove a running run (amendments change it instead)."""
    new = merge_patch(current, change)
    if _approved(current):
        if not _approved(new):
            raise StateError(
                "the patch would leave the run's charter unapproved; a running run's charter changes only by "
                "amendments, and stopping it is `status`"
            )
        problems = charter_mod.validate(new["charter"])
        if problems:
            raise StateError("the patched charter has problems:\n- " + "\n- ".join(problems))
    return new


def merge_patch(target: Any, patch: Any) -> Any:
    """RFC 7386 JSON merge patch."""
    if not isinstance(patch, dict):
        return patch
    if not isinstance(target, dict):
        target = {}
    out = dict(target)
    for k, v in patch.items():
        if v is None:
            out.pop(k, None)
        else:
            out[k] = merge_patch(out.get(k), v)
    return out
