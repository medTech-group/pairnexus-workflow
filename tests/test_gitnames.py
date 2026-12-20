"""One check for a full commit id and one set of the git variables that name
which repository git reads, in `scripts/workflow/gitnames.py` (#1093, #1100).

Before, `vendor`, `guard`, `doctor`, `handoff`, `merge` and `reviews` each kept
a copy of the commit id check, each accepting a little differently, and
`vendor` and `guard` each kept the set of variables. Each module still accepts
what it did: the shared check takes `sha256` (64 hex digits as well as 40) and
`any_case` (upper case as well as lower) rather than widening one module's
check to another's. Seams: `gitnames.is_commit_id` and `GIT_REPO_ENV`, and each
module's own reader of a commit id (`vendor._git_commit`, the guard's decision
on a pinned merge or `merge-async` call, doctor's `_base_ref`,
`handoff.checked`, `merge._sha` and `reviews.record`). #1161 moved the three
copies left the same way: `state.is_head`, `review-record --measure`'s check in
`cli`, and the guard's reader of a merge or revert in progress
(`_heads_in_progress`, once `_OBJECT_NAME`).
"""

import inspect
import os
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from changelog_notes import entry
from conftest import stub_git
from test_guard_own_merge import BRANCH, bash, head, mcp, ticket  # noqa: F401  (the fixture)
from test_small_review import checkout, git  # noqa: F401  (checkout is a fixture)
from workflow import cli, doctor, gitnames, guard, handoff, merge, reviews, state, vendor
from workflow.guard import decide
from workflow.profile import load

KIT = Path(__file__).resolve().parents[1]
PAGE = KIT / "docs/architecture/scripts--workflow.md"
SHA1, SHA256 = "0123456789abcdef" * 2 + "01234567", "0123456789abcdef" * 4
MODULES = (vendor, guard, doctor, handoff, merge, reviews, state, cli)


# ---------- the shared check ----------


@pytest.mark.parametrize(
    ("text", "sha256", "any_case", "ok"),
    [
        (SHA1, False, False, True),
        (SHA1, True, False, True),
        (SHA256, False, False, False),
        (SHA256, True, False, True),
        (SHA1.upper(), False, False, False),
        (SHA1.upper(), False, True, True),
        ("aB" * 20, False, True, True),
        (SHA256.upper(), True, False, False),
        (SHA256.upper(), True, True, True),
        (SHA256.upper(), False, True, False),
    ],
)
def test_what_the_check_accepts_is_chosen_by_its_parameters(text, sha256, any_case, ok):
    assert gitnames.is_commit_id(text, sha256=sha256, any_case=any_case) is ok


@pytest.mark.parametrize(
    "text",
    [
        "",
        SHA1[:-1],
        SHA1 + "0",
        SHA256[:-1],
        SHA256 + "0",
        SHA1[:-1] + "g",
        SHA1 + "\n",
        " " + SHA1,
        SHA1[:-1] + "\u0661",  # an Arabic-Indic digit one: a digit to `\d`, never to the check
        SHA1[:-1] + "\uff41",  # a full-width "a"
        SHA1[:-1] + "\u212a",  # the Kelvin sign, which a case-blind `k` matches
        None,
        40,
        b"0" * 40,
    ],
)
@pytest.mark.parametrize(("sha256", "any_case"), [(False, False), (True, True)])
def test_anything_else_is_no_commit_id(text, sha256, any_case):
    assert gitnames.is_commit_id(text, sha256=sha256, any_case=any_case) is False


def test_the_check_is_sha1_and_lower_case_unless_widened():
    assert gitnames.is_commit_id(SHA1) and not gitnames.is_commit_id(SHA256) and not gitnames.is_commit_id(SHA1.upper())


def test_the_git_variables_naming_a_repository():
    assert gitnames.GIT_REPO_ENV == frozenset({"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"})
    assert isinstance(gitnames.GIT_REPO_ENV, frozenset)  # no reader can change it for another


# ---------- no copies left ----------


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.__name__)
def test_no_module_keeps_a_copy(module):
    for name in ("_SHA", "_COMMIT_ID", "_GIT_REPO_ENV", "_HEAD", "_OBJECT_NAME"):
        assert not hasattr(module, name), f"{module.__name__}.{name}"
    src = inspect.getsource(module)
    # Patterns that find an id inside a longer text (a status's URL, a compare
    # URL) are searches, not the check; `reviews._SHA256` is a spec body's
    # SHA-256 digest, not a commit id.
    kept = {
        merge: [r'r"/statuses/([0-9a-fA-F]{40})\b"', r'r"\.\.\.(?:[^/.:]+:)?([0-9a-fA-F]{40})(?=$|[?#])"'],
        reviews: [r'_SHA256 = re.compile(r"[0-9a-f]{64}")'],
    }.get(module, [])
    for pattern in kept:
        assert src.count(pattern) == 1, pattern
        src = src.replace(pattern, "")
    assert not re.search(r"\{40\}|\{64\}|\{24\}", src), module.__name__
    assert "gitnames.is_commit_id(" in src


def test_vendor_and_the_guard_read_the_one_set_of_variables():
    assert "gitnames.GIT_REPO_ENV" in inspect.getsource(vendor._git_commit)
    src = inspect.getsource(guard)
    assert src.count("gitnames.GIT_REPO_ENV") == 4
    the_set = re.compile(r'\{\s*"GIT_DIR",\s*"GIT_WORK_TREE",\s*"GIT_COMMON_DIR"\s*\}')
    assert not the_set.search(src) and not the_set.search(inspect.getsource(vendor))


# ---------- each module accepts what it did ----------


def test_vendor_reads_a_lower_case_sha1_or_sha256_commit(tmp_path, monkeypatch):
    """`vendor._git_commit`: SHA-1 or SHA-256, lower case only, as git prints it."""
    folder = tmp_path / "checkout"
    folder.mkdir()
    for n, printed in enumerate([SHA1, SHA256, SHA1.upper(), SHA1[:-1], SHA256 + "0", SHA256.upper()]):
        (tmp_path / f"git{n}").mkdir()
        monkeypatch.setenv("PATH", stub_git(tmp_path / f"git{n}", f"echo {printed}"))
        got = (printed, None) if n < 2 else (None, f"`git rev-parse HEAD` printed no commit id: {vendor._shown(printed)}")
        assert vendor._git_commit(folder) == got, printed


def test_vendor_leaves_out_each_variable_naming_a_repository(tmp_path, monkeypatch):
    """What `vendor._git_commit` passes on to git: none of `GIT_REPO_ENV`."""
    seen = tmp_path / "env.txt"
    monkeypatch.setenv("PATH", stub_git(tmp_path, f"env > {seen}\necho {SHA1}"))
    for var in gitnames.GIT_REPO_ENV:
        monkeypatch.setenv(var, str(tmp_path / "elsewhere"))
    monkeypatch.setenv("GIT_INDEX_FILE", "kept")
    assert vendor._git_commit(tmp_path) == (SHA1, None)
    names = {line.split("=", 1)[0] for line in seen.read_text().splitlines()}
    assert not names & gitnames.GIT_REPO_ENV and "GIT_INDEX_FILE" in names


def _decide(root, event, role):
    return decide(event, load(root), role, root, BRANCH)


@pytest.mark.parametrize("pin", ["{head}", "{HEAD}", "a" * 64, "A" * 64])
def test_the_guard_takes_a_merge_pin_of_either_length_and_any_case(ticket, pin):  # noqa: F811
    """The guard's pin check: SHA-1 or SHA-256, either case, as before."""
    pin = pin.format(head=head(ticket), HEAD=head(ticket).upper())
    d = _decide(ticket, mcp("merge_pull_request", pullNumber=12, expectedHeadSha=pin), "ticket")
    assert "full commit sha that `git rev-parse HEAD` prints" not in d.reason
    if pin.lower() == head(ticket):
        assert d.action == "allow", d.reason


@pytest.mark.parametrize("pin", ["a" * 39, "a" * 41, "g" * 40, "a" * 63, "a" * 65])
def test_the_guard_refuses_a_merge_pin_that_is_no_commit_id(ticket, pin):  # noqa: F811
    d = _decide(ticket, mcp("merge_pull_request", pullNumber=12, expectedHeadSha=pin), "ticket")
    assert d.action == "deny" and "full commit sha that `git rev-parse HEAD` prints" in d.reason


@pytest.mark.parametrize(("pin", "ok"), [("A" * 64, True), ("aB" * 20, True), ("a" * 39, False), ("a" * 65, False)])
def test_the_guard_reads_a_queued_pin_outside_a_ticket_session_the_same_way(ticket, pin, ok):  # noqa: F811
    cmd = f"gh api -i -X PUT repos/acme/demo/pulls/12/merge-async -f merge_action=merge_queue -f sha={pin}"
    d = _decide(ticket, bash(cmd), "conductor")
    assert ("pin this `merge-async` call to the head you checked" in d.reason) is not ok, d.reason


@pytest.mark.parametrize(("out", "got"), [(SHA1, SHA1), ("aB" * 20, "aB" * 20), (SHA256, None), (SHA1[:-1], None)])
def test_doctor_reads_the_base_as_a_sha1_of_either_case(monkeypatch, out, got):
    """Doctor's `_base_ref`: SHA-1 only, either case, as before."""
    monkeypatch.setattr(doctor, "_run", lambda i, argv, *a, **k: doctor.Ran("ok", out=out + "\n"))
    assert doctor._base_ref(SimpleNamespace(profile=SimpleNamespace(base_branch="main"))) == got


@pytest.mark.parametrize(("sha", "ok"), [(SHA1, True), (SHA1.upper(), True), (SHA256, False), (SHA1[:-1], False)])
def test_a_hand_off_takes_a_sha1_of_either_case(sha, ok):
    """`handoff.checked`: SHA-1 only, read lower-cased, as before."""
    if ok:
        assert handoff.checked(sha, 1, 0).head == SHA1
    else:
        with pytest.raises(handoff.HandOffError, match="full 40-character SHA"):
            handoff.checked(sha, 1, 0)


@pytest.mark.parametrize(("v", "got"), [(SHA1, SHA1), (SHA1.upper(), SHA1), (SHA256, None), ("", None), (None, None), (1, None)])
def test_merge_check_reads_a_sha1_of_either_case_lower_cased(v, got):
    """`merge._sha`: SHA-1 only, lower-cased, as before."""
    assert merge._sha(v) == got


@pytest.mark.parametrize(("sha", "ok"), [(SHA1, True), (SHA1.upper(), True), (SHA256, False), (SHA1 + "0", False)])
def test_a_review_record_takes_a_sha1_of_either_case(sha, ok):
    """`reviews.record`: a round's commit is SHA-1 only, read lower-cased, as before."""
    if ok:
        assert f"commit={SHA1}" in reviews.record(kind="round", round=1, commit=sha, reviewers="correctness", clean=True)
    else:
        with pytest.raises(reviews.RecordError, match="full 40-character SHA"):
            reviews.record(kind="round", round=1, commit=sha, reviewers="correctness", clean=True)


@pytest.mark.parametrize(
    ("v", "ok"),
    [(SHA1, True), (SHA1.upper(), False), ("aB" * 20, False), (SHA256, False), (SHA1[:-1], False), (SHA1 + "\n", False), (None, False), (1, False)],
)
def test_state_reads_a_head_as_a_lower_case_sha1(v, ok):
    """`state.is_head`: SHA-1 only, lower case only, as before (#1161)."""
    assert state.is_head(v) is ok


@pytest.mark.parametrize("sha", [SHA256, SHA1[:-1], SHA1 + "0", SHA1[:-1] + "g", ""])
def test_measure_refuses_a_commit_that_is_no_sha1(sha, capsys):
    """`review-record --measure`: SHA-1 only, read lower-cased, as before (#1161)."""
    assert cli.main(["review-record", "--measure", "--commit", sha]) == 2
    assert "--measure needs --commit, the full 40-character SHA" in capsys.readouterr().err


def test_measure_takes_a_sha1_of_either_case(checkout, capsys):
    os.environ["CLAUDE_PROJECT_DIR"] = str(checkout)  # restored by the fixture's monkeypatch
    sha = git(checkout, "rev-parse", "HEAD")
    for given in (sha, sha.upper(), f" {sha}\n"):
        code = cli.main(["review-record", "--measure", "--commit", given])
        out, err = capsys.readouterr()
        assert code == 0, err
        assert "within the small threshold" in out


@pytest.mark.parametrize(
    ("written", "got"),
    [
        (SHA1 + "\n", [SHA1]),
        (SHA256 + "\n", [SHA256]),
        (f"{SHA1}\n{SHA256}\n", [SHA1, SHA256]),
        (SHA1.upper() + "\n", []),
        (SHA256.upper() + "\n", []),
        (SHA1[:-1] + "\n", []),
        ("0" * 50 + "\n", []),
        (f"{SHA1}\n{SHA1[:-1]}\n", []),
        ("", []),
    ],
)
@pytest.mark.parametrize("name", ["MERGE_HEAD", "REVERT_HEAD"])
def test_the_guard_reads_a_merge_or_revert_in_progress_as_lower_case_sha1_or_sha256(tmp_path, written, got, name):
    """The guard's `_heads_in_progress`: lower-case SHA-1 or SHA-256, as git
    writes one, as before (#1161)."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    (tmp_path / ".git" / name).write_text(written)
    assert guard._heads_in_progress(str(tmp_path), [], name) == got


# ---------- the page and the changelog ----------


def test_the_page_lists_both_helpers():
    text = PAGE.read_text(encoding="utf-8")
    assert "\nCovers: scripts/workflow/gitnames.py\n" in text
    for name in ("is_commit_id", "GIT_REPO_ENV"):
        line = next(l for l in text.splitlines() if l.startswith(f"- `{name}`: in `gitnames.py`"))
        for reader in ("`vendor`", "`guard`"):
            assert reader in line, (name, reader)
    line = next(l for l in text.splitlines() if l.startswith("- `is_commit_id`: in `gitnames.py`"))
    for reader in ("`doctor`", "`handoff`", "`merge`", "`reviews`", "`state`", "`cli`", "`is_head`", "`--measure`", "_heads_in_progress", "`sha256`", "`any_case`", "#1093", "#1161"):
        assert reader in line, reader
    # The release gate's script keeps a pattern of its own (#1162), so the
    # line never says it is the only check.
    assert "one check" not in line.lower() and "the kit's one" not in line.lower(), line
    assert "#1100" in next(l for l in text.splitlines() if l.startswith("- `GIT_REPO_ENV`: in `gitnames.py`"))


def test_the_changelog_note_names_both_tickets():
    note = entry("#1093, #1100")
    assert "`VERSION` is unchanged" in note and "tests/test_gitnames.py" in note


def test_the_changelog_note_for_the_copies_left():
    note = entry("#1161")
    for name in ("`state.is_head`", "`--measure`", "`_OBJECT_NAME`", "`is_commit_id`", "tests/test_gitnames.py"):
        assert name in note, name
    assert "`VERSION` is unchanged" in note


def test_the_module_says_which_check_is_not_its_own():
    """`gitnames`' docstring no longer calls it the one check: the release
    gate's script keeps its own (#1162)."""
    doc = gitnames.__doc__
    assert "the one check" not in doc
    for name in ("`state`", "`cli`", "`guard`", "#1162", "`previews.is_sha`"):
        assert name in doc, name
