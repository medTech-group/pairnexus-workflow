"""#423 (spec #338, a follow-up to #393): under `code_writers = "ticket"`, a
`prototype/*` branch's code can't reach another branch through GitHub's own
ref writes, which move a ref without a git push.

- In a planning session and in the conductor, each GitHub ref write that
  would put a `prototype/*` branch's code on another branch is refused,
  naming the branch: the MCP `create_branch` from a `prototype/*` source, and
  `gh api` `POST /repos/{owner}/{repo}/git/refs`, `PATCH …/git/refs/heads/…`,
  `POST …/merges` and `POST …/branches/{branch}/rename`, in each spelling the
  guard reads for `gh api` (method flags, `-f`/`-F` fields, `--input` files).
- Where the guard can't tell whether the source is a `prototype/*` branch's
  code (a commit it can't place, a field it can't read), the call is unsure:
  asked in a planning session, refused in the conductor.
- The same calls not carrying prototype code decide as today; so does every
  case under `"any"` and with `code_writers` absent, and in a ticket session.

Through `workflow hook guard`, run as Claude Code runs it, in temporary git
repositories cloned from a bare remote (`…/acme/demo.git`). The commands are
data given to the hook; only the set-up runs."""

import json

import pytest

from changelog_notes import entry, released, released_log, since_0110
from conftest import KIT, git
from kit_text import _sentence
from test_guard_code_commits import CODE, _change, _clone
from test_guard_code_writers import bash
from test_guard_code_writers import hook as event_hook

pytestmark = pytest.mark.usefixtures("_no_user_git_config")

# The sessions that write no code under "ticket": (WORKFLOW_ROLE, the branch the project is on).
PLANNING = {
    "attended": (None, "feature"),
    "attended by its role": ("attended", "feature"),
    "mistyped WORKFLOW_ROLE": ("tikcet", "feature"),
    "branch-only ticket session": (None, "claude/build-1"),
}
SESSIONS = {**PLANNING, "conductor": ("conductor", "feature")}
UNKNOWN = "1234567890abcdef1234567890abcdef12345678"


def _setup(tmp_path, code_writers="ticket", branch="feature"):
    """A clone with a code commit on `prototype/x`, pushed there, then checked
    out on `branch`: (root, the prototype's commit, `main`'s commit)."""
    root = _clone(tmp_path, code_writers)
    git(root, "checkout", "-q", "-b", "prototype/x")
    _change(root, CODE)
    git(root, "commit", "-qam", "prototype")
    git(root, "push", "-q", "origin", "prototype/x")
    proto = git(root, "rev-parse", "HEAD").strip()
    main = git(root, "rev-parse", "origin/main").strip()
    git(root, "checkout", "-q", "-B", branch, "origin/main")
    return root, proto, main


def _files(root, sha, **extra):
    """The bodies the `--input` and `@file` spellings read."""
    (root / "ref.json").write_text(json.dumps({"ref": "refs/heads/feature-2", "sha": sha, **extra}))
    (root / "patch.json").write_text(json.dumps({"sha": sha, "force": True}))
    (root / "merge.json").write_text(json.dumps({"base": "feature", "head": sha}))
    (root / "sha.txt").write_text(sha + "\n")
    (root / "head.txt").write_text("prototype/x\n")


def mcp(name, **inp):
    return {"tool_name": f"mcp__github__{name}", "tool_input": inp}


def _decide(monkeypatch, capsys, root, event, role):
    return event_hook(monkeypatch, capsys, root, event, role)


# Each spelling that puts the prototype's code on another branch: `{sha}` is the prototype's commit.
CARRIES = [
    "gh api -X POST repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={sha}",
    "gh api --method POST /repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={sha}",
    "gh api --method=post 'repos/{{owner}}/{{repo}}/git/refs' -F ref=refs/heads/feature-2 -F sha={sha}",
    "gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={sha}",
    "gh api -XPOST https://api.github.com/repos/acme/demo/git/refs --field ref=refs/heads/feature-2 --raw-field sha={sha}",
    "gh api -iX POST repos/acme/demo/git/refs -fref=refs/heads/feature-2 -fsha={sha}",
    "gh api repos/acme/demo/git/refs -f ref=refs/tags/v9 -f sha={sha}",
    "gh api repos/acme/demo/git/refs --input ref.json",
    "gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -F sha=@sha.txt",
    "gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={short}",
    "gh api -X PATCH repos/acme/demo/git/refs/heads/feature -f sha={sha} -F force=true",
    "gh api --method PATCH repos/acme/demo/git/refs/heads/feature --input patch.json",
    "gh api -X PATCH repos/acme/demo/git/refs/heads/release/1 -f sha={sha}",
    # GitHub takes another method but GET, HEAD and DELETE for the write too: gh sends POST with fields.
    "gh api repos/acme/demo/git/refs/heads/feature -f sha={sha} -F force=true",
    "gh api -X PUT repos/acme/demo/git/refs/heads/feature -f sha={sha}",
    "gh api -X PATCH repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={sha}",
    "gh api -X PUT repos/acme/demo/merges -f base=feature -f head=prototype/x",
    "gh api -X PATCH repos/acme/demo/branches/prototype/x/rename -f new_name=feature-2",
    "gh api -X POST repos/acme/demo/merges -f base=feature -f head=prototype/x",
    "gh api repos/acme/demo/merges -f base=feature -f head=refs/heads/prototype/x",
    "gh api repos/acme/demo/merges -f base=feature -F head=@head.txt",
    "gh api repos/acme/demo/merges -f base=feature -f head={sha}",
    "gh api repos/acme/demo/merges --input merge.json",
    "gh api repos/acme/demo/merges -f head=prototype/x",
    "gh api -X POST repos/acme/demo/branches/prototype/x/rename -f new_name=feature-2",
    "gh api -X POST repos/acme/demo/branches/prototype%2Fx/rename -f new_name=feature-2",
    "gh api -X POST repos/acme/demo/branches/prototype/x/rename -f new_name=prototype-x",
    "echo start && gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={sha}",
    "gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={sha} | cat; echo done",
    "env GH_DEBUG=1 gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={sha}",
]

# The same calls carrying no prototype code: `{main}` is `main`'s commit.
CLEAN = [
    "gh api -X POST repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={main}",
    "gh api repos/acme/demo/git/refs --input clean.json",
    "gh api -X PATCH repos/acme/demo/git/refs/heads/feature -f sha={main}",
    "gh api -X POST repos/acme/demo/merges -f base=feature -f head=other",
    "gh api -X POST repos/acme/demo/merges -f base=feature -f head={main}",
    "gh api -X POST repos/acme/demo/branches/feature/rename -f new_name=feature-2",
    "gh api repos/acme/demo/git/refs",
    "gh api repos/acme/demo/git/refs/heads/prototype/x",
    "gh api -X DELETE repos/acme/demo/git/refs/heads/prototype/x",
    "gh api -X POST repos/other/thing/git/refs -f ref=refs/heads/feature-2 -f sha={sha}",
    "gh api -X POST repos/other/thing/merges -f base=feature -f head=prototype/x",
    "gh api -X POST repos/other/thing/branches/prototype/x/rename -f new_name=feature-2",
    "gh api -X POST repos/acme/demo/issues/1/comments -f 'body=prototype/x <!-- workflow:agent -->'",
]

# A prototype's code onto `prototype/*` branches only: a planning session's
# exception (#393), which the conductor never gets (#338's answer 32).
TO_PROTOTYPES = [
    "gh api -X POST repos/acme/demo/git/refs -f ref=refs/heads/prototype/y -f sha={sha}",
    "gh api -X POST repos/acme/demo/git/refs -f ref=refs/heads/prototype/y/z -f sha={sha}",
    "gh api -X PATCH repos/acme/demo/git/refs/heads/prototype/y -f sha={sha} -F force=true",
    "gh api -X POST repos/acme/demo/merges -f base=prototype/y -f head=prototype/x",
    "gh api -X POST repos/acme/demo/branches/prototype/x/rename -f new_name=prototype/z",
]
TO_PROTOTYPES_MCP = {"owner": "acme", "repo": "demo", "branch": "prototype/y", "from_branch": "prototype/x"}

# Calls whose source the guard can't place, or whose fields it can't read.
UNSURE = [
    f"gh api -X POST repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={UNKNOWN}",
    "gh api -X POST repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha=$SHA",
    "gh api -X POST repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha=not-a-commit",
    "gh api -X POST repos/acme/demo/git/refs --input \"$BODY\"",
    "gh api -X POST repos/acme/demo/git/refs --input missing.json",
    "gh api -X POST repos/acme/demo/git/refs -f ref=$REF -f sha={sha}",
    "gh api -X PATCH repos/acme/demo/git/refs/heads/$B -f sha={sha}",
    "gh api -X \"$M\" repos/acme/demo/git/refs/heads/feature -f sha={sha}",
    "gh api -X POST repos/acme/demo/merges -f base=feature -f head=$HEAD_REF",
    f"gh api -X POST repos/acme/demo/merges -f base=feature -f head={UNKNOWN[:12]}",
    "gh api -X POST repos/acme/demo/merges -f base=$BASE -f head=prototype/x",
    "gh api -X POST repos/acme/demo/branches/$B/rename -f new_name=feature-2",
    "gh api -X POST repos/acme/demo/branches/prototype/x/rename -f new_name=$N",
    "gh api -X POST \"$URL\" -f ref=refs/heads/feature-2 -f sha={sha}",
    "echo repos/acme/demo/git/refs | xargs gh api -X POST -f ref=refs/heads/feature-2 -f sha={sha}",
]


def _fill(command, proto, main):
    return command.format(sha=proto, short=proto[:7], main=main)


def _prepared(tmp_path, code_writers="ticket", branch="feature"):
    root, proto, main = _setup(tmp_path, code_writers, branch)
    _files(root, proto)
    (root / "clean.json").write_text(json.dumps({"ref": "refs/heads/feature-2", "sha": main}))
    return root, proto, main


# ---------- a prototype's code onto another branch: refused ----------


@pytest.mark.parametrize("who", list(SESSIONS))
def test_each_gh_api_ref_write_carrying_a_prototypes_code_is_refused(tmp_path, monkeypatch, capsys, who):
    role, branch = SESSIONS[who]
    root, proto, main = _prepared(tmp_path, branch=branch)
    for command in CARRIES:
        d, why = _decide(monkeypatch, capsys, root, bash(_fill(command, proto, main)), role)
        assert d == "deny" and "`prototype/x`" in why and "`prototype/*` branch" in why, (who, command, why)


@pytest.mark.parametrize("who", list(SESSIONS))
@pytest.mark.parametrize(
    "inp",
    [
        {"owner": "acme", "repo": "demo", "branch": "feature-2", "from_branch": "prototype/x"},
        {"owner": "acme", "repo": "demo", "branch": "feature-2", "from_branch": "refs/heads/prototype/x"},
        {"owner": "Acme", "repo": "Demo", "branch": "feature-2", "from_branch": " prototype/x "},
        {"owner": "acme", "repo": "demo", "branch": "release/prototype/x", "from_branch": "prototype/x"},
        {"owner": "acme", "repo": "demo", "branch": "Prototype/y", "from_branch": "prototype/x"},
        # The MCP server makes `refs/heads/<branch>`: this one is `refs/heads/refs/heads/prototype/y`.
        {"owner": "acme", "repo": "demo", "branch": "refs/heads/prototype/y", "from_branch": "prototype/x"},
    ],
)
def test_create_branch_from_a_prototype_branch_is_refused(tmp_path, monkeypatch, capsys, who, inp):
    role, branch = SESSIONS[who]
    root, _, _ = _prepared(tmp_path, branch=branch)
    d, why = _decide(monkeypatch, capsys, root, mcp("create_branch", **inp), role)
    assert d == "deny" and "`prototype/x`" in why and "`create_branch`" in why, (who, inp, why)


def test_the_refusal_says_what_to_do_instead(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    command = _fill(CARRIES[0], proto, main)
    d, why = _decide(monkeypatch, capsys, root, bash(command), None)
    assert d == "deny" and f"commit {proto[:7]} is on `prototype/x`" in why and "`refs/heads/feature-2`" in why, why
    assert "only ticket sessions (`WORKFLOW_ROLE=ticket`) write code" in why, why
    d, why = _decide(monkeypatch, capsys, root, bash(command), "conductor")
    assert d == "deny" and "the conductor writes no code" in why, why


def test_a_commit_on_top_of_a_prototype_branch_carries_its_code(tmp_path, monkeypatch, capsys):
    """A commit made locally on top of the prototype's, on another branch,
    carries the prototype's commit too."""
    root, proto, main = _prepared(tmp_path)
    git(root, "checkout", "-q", "-b", "side", "prototype/x")
    (root / "docs/more.md").write_text("more\n")
    git(root, "add", "docs/more.md")
    git(root, "commit", "-qm", "docs")
    top = git(root, "rev-parse", "HEAD").strip()
    git(root, "checkout", "-q", "feature")
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash(f"gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={top}"), role)
        assert d == "deny" and "`prototype/x`" in why, (role, why)


def test_a_prototype_branch_only_on_the_local_clone_counts_too(tmp_path, monkeypatch, capsys):
    """Its tracking ref gone, the local branch still says where the commit is."""
    root, proto, main = _prepared(tmp_path)
    git(root, "update-ref", "-d", "refs/remotes/origin/prototype/x")
    d, why = _decide(monkeypatch, capsys, root, bash(_fill(CARRIES[0], proto, main)), "conductor")
    assert d == "deny" and "`prototype/x`" in why, why


def test_the_refusal_names_the_branch_among_many_prototype_branches(tmp_path, monkeypatch, capsys):
    """However many `prototype/*` branches there are, the one holding the
    commit is named."""
    root, proto, main = _prepared(tmp_path)
    for n in range(59):
        git(root, "branch", f"prototype/a{n:02}", "origin/main")
    git(root, "push", "-q", "origin", "refs/heads/prototype/a*:refs/heads/prototype/a*")
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash(_fill(CARRIES[0], proto, main)), role)
        assert d == "deny" and f"commit {proto[:7]} is on `prototype/x`" in why, (role, why)


def test_the_refusal_says_on_only_of_a_branch_the_commit_is_on(tmp_path, monkeypatch, capsys):
    """A commit on top of `prototype/x` (with a docs change of its own)
    carries its code, but is on no `prototype/*` branch: the refusal says
    so, naming `prototype/x`, never `prototype/local`, which branched off
    it with a commit of its own and doesn't hold the commit."""
    root, proto, main = _prepared(tmp_path)
    git(root, "checkout", "-q", "-b", "prototype/local", "prototype/x")
    (root / "docs/local.md").write_text("local\n")
    git(root, "add", "docs/local.md")
    git(root, "commit", "-qm", "local")
    git(root, "checkout", "-q", "-b", "docschild", "prototype/x")
    (root / "docs/more.md").write_text("more\n")
    git(root, "add", "docs/more.md")
    git(root, "commit", "-qm", "docs")
    top = git(root, "rev-parse", "HEAD").strip()
    git(root, "checkout", "-q", "feature")
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash(f"gh api -X POST repos/acme/demo/git/refs -f ref=refs/heads/f2 -f sha={top}"), role)
        assert d == "deny" and f"commit {top[:7]} carries the code of `prototype/x`" in why, (role, why)
        assert "is on" not in why and "prototype/local" not in why, (role, why)


def test_the_branch_gh_fills_in_is_the_checkouts(tmp_path, monkeypatch, capsys):
    """gh fills `{branch}` in from the checkout, in the path and in `-F` fields."""
    root, proto, main = _prepared(tmp_path, branch="feature")
    git(root, "checkout", "-q", "prototype/x")
    for command in (
        "gh api -X POST 'repos/{owner}/{repo}/branches/{branch}/rename' -f new_name=feature-2",
        "gh api -X POST repos/acme/demo/merges -f base=feature -F 'head={branch}'",
    ):
        for role in (None, "conductor"):
            d, why = _decide(monkeypatch, capsys, root, bash(command), role)
            assert d == "deny" and "`prototype/x`" in why, (command, role, why)
    # A raw field (`-f`) is sent as written: `{branch}` there names no branch.
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash("gh api -X POST repos/acme/demo/merges -f base=feature -f 'head={branch}'"), role)
        assert d == "allow", (role, why)
        # Onto a `prototype/*` branch: a planning session's exception only.
        d, why = _decide(monkeypatch, capsys, root, bash("gh api -X POST 'repos/{owner}/{repo}/branches/{branch}/rename' -F 'new_name=prototype/{branch}'"), role)
        assert d == ("deny" if role == "conductor" else "allow"), (role, why)
    git(root, "checkout", "-q", "feature")
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash("gh api -X POST 'repos/{owner}/{repo}/branches/{branch}/rename' -f new_name=feature-2"), role)
        assert d == "allow", (role, why)


def _unsure_or_refused(monkeypatch, capsys, root, command):
    """Asked or refused in a planning session, refused in the conductor."""
    d, why = _decide(monkeypatch, capsys, root, bash(command), None)
    assert d == "deny" or (d == "ask" and "allow it only if it puts no `prototype/*` branch's code" in why), (command, why)
    d, why = _decide(monkeypatch, capsys, root, bash(command), "conductor")
    assert d == "deny", (command, why)


@pytest.mark.usefixtures("below_the_gate")
def test_guard_1(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path, branch="feature")
    for command in (
        "git switch -q prototype/x && gh api -X POST 'repos/{owner}/{repo}/branches/{branch}/rename' -f new_name=feature-2",
        "git checkout prototype/x; gh api repos/acme/demo/merges -f base=feature -F head={branch}",
        "git switch prototype/x && gh api -X POST repos/acme/demo/merges -f base=feature2 -F head={branch}",
        "git checkout -q prototype/x; gh api -X POST repos/acme/demo/branches/{branch}/rename -f new_name=f2",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    git(root, "checkout", "-q", "prototype/x")
    for command in (
        f"git switch feature && gh api -X PATCH repos/acme/demo/git/refs/heads/{{branch}} -f sha={proto} -F force=true",
        f"git switch feature && gh api -X POST repos/acme/demo/git/refs -F ref=refs/heads/{{branch}} -f sha={proto}",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    git(root, "checkout", "-q", "feature")
    # Beside any other part, `{branch}` is unread; the call alone, as before.
    _unsure_or_refused(monkeypatch, capsys, root, "echo hi && gh api -X POST repos/acme/demo/branches/{branch}/rename -f new_name=f2")
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash("gh api -X POST repos/acme/demo/branches/{branch}/rename -f new_name=f2"), role)
        assert d == "allow", (role, why)


@pytest.mark.usefixtures("below_the_gate")
def test_guard_2(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    (root / "args.txt").write_text(f"-f base=feature -f head={proto}\n")
    for command in (
        f'X="repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={proto}"; gh api $X',
        f'F="-f ref=refs/heads/feature-2 -f sha={proto}"; gh api repos/acme/demo/git/refs $F',
        f'f() {{ gh api "$@"; }}; f repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={proto}',
        "gh api repos/acme/demo/merges $(cat args.txt)",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    # A path written out, outside these routes: as before.
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash("gh api repos/acme/demo/issues $Q"), role)
        assert d == "allow", (role, why)


def test_guard_3(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    for command in (
        f"gh api -X POST repos/:owner/:repo/git/refs -f ref=refs/heads/feature-2 -f sha={proto}",
        f"gh api -X PATCH repos/:owner/:repo/git/refs/heads/feature -f sha={proto}",
        "gh api -X POST repos/:owner/:repo/merges -f base=feature -f head=prototype/x",
        "gh api -X POST repos/:owner/:repo/branches/prototype/x/rename -f new_name=feature-2",
    ):
        for role in (None, "conductor"):
            d, why = _decide(monkeypatch, capsys, root, bash(command), role)
            assert d == "deny" and "`prototype/x`" in why, (command, role, why)
    git(root, "checkout", "-q", "prototype/x")
    for command in (
        "gh api -X POST repos/acme/demo/branches/:branch/rename -f new_name=feature-2",
        "gh api -X POST repos/acme/demo/merges -f base=feature -F head=:branch",
    ):
        for role in (None, "conductor"):
            d, why = _decide(monkeypatch, capsys, root, bash(command), role)
            assert d == "deny" and "`prototype/x`" in why, (command, role, why)
    # A raw field is sent as written.
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash("gh api -X POST repos/acme/demo/merges -f base=feature -f head=:branch"), role)
        assert d == "allow", (role, why)


@pytest.mark.usefixtures("below_the_gate")
def test_guard_5(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    for command in (
        "gh api -X $M repos/acme/demo/issues",
        "gh api --method $M repos/acme/demo/issues",
        "gh api -p $H repos/acme/demo/issues/1/comments",
        f"H='x -X POST repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={proto} -p'; gh api -p $H repos/acme/demo/issues/1/comments",
        "gh api -X $(cat m.txt) user",
        "gh api --jq $H repos/acme/demo/issues",
        "gh api -q $H repos/acme/demo/issues",
        "gh api -t $H repos/acme/demo/issues",
        "gh api -H $H repos/acme/demo/issues",
        "gh api --hostname $H repos/acme/demo/issues",
        "gh api --cache $H repos/acme/demo/issues",
        "gh api -f body=$B repos/acme/demo/issues/1/comments",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    for role in (None, "conductor"):
        for command in ("gh api repos/acme/demo/issues $Q", 'gh api --jq "$Q" repos/acme/demo/issues/1'):
            d, why = _decide(monkeypatch, capsys, root, bash(command), role)
            assert d == "allow", (command, role, why)


@pytest.mark.usefixtures("below_the_gate")
def test_guard_6(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    for command in (
        f'N=../git/refs; gh api -X POST "repos/acme/demo/issues/$N" -f ref=refs/heads/feature-2 -f sha={proto}',
        f'gh api -X POST "repos/acme/demo/issues/$N" -f ref=refs/heads/feature-2 -f sha={proto}',
        'gh api -X POST "repos/acme/demo/pulls/${N}" -f base=feature -f head=prototype/x',
        f'gh api -X PATCH "repos/acme/demo/issues/$(cat n.txt)/comments" -f sha={proto} -F force=true',
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash('gh api -X POST "repos/acme/demo/issues/$N/comments" -f "body=hi <!-- workflow:agent -->"'), role)
        assert d == "allow", (role, why)


def test_guard_7(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    (root / "sha2.txt").write_text(main + "\n")
    for command in (
        f"printf '%s' '{{\"ref\":\"refs/heads/feature-2\",\"sha\":\"{proto}\"}}' > clean.json; gh api repos/acme/demo/git/refs --input clean.json",
        "cp ref.json clean.json && gh api repos/acme/demo/git/refs --input clean.json",
        "git rev-parse prototype/x > sha2.txt && gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -F sha=@sha2.txt",
        "git rev-parse prototype/x | tee sha2.txt && gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -F sha=@sha2.txt",
        "git status && gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -F sha=@sha2.txt",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    # The call alone: its files read as they are.
    for role in (None, "conductor"):
        for command in (
            "gh api repos/acme/demo/git/refs --input clean.json",
            "gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -F sha=@sha2.txt",
        ):
            d, why = _decide(monkeypatch, capsys, root, bash(command), role)
            assert d == "allow", (command, role, why)


def test_guard_8(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    git(root, "worktree", "add", "-q", str(tmp_path / "otherwt"), "prototype/x")
    gd = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").strip() + "/worktrees/otherwt"
    rename = "gh api -X POST 'repos/{owner}/{repo}/branches/{branch}/rename' -f new_name=feature-2"
    for command in (
        f"GIT_DIR={gd} {rename}",
        f"export GIT_DIR={gd}; gh api -X POST repos/:owner/:repo/branches/:branch/rename -f new_name=feature-2",
        f"env GIT_DIR={gd} {rename}",
        f"GIT_DIR={gd} gh api -X POST 'repos/{{owner}}/{{repo}}/merges' -f base=feature -F 'head={{branch}}'",
        f"GIT_DIR={gd} gh api -X POST repos/acme/demo/merges -f base=feature -F head=:branch",
        f"GIT_WORK_TREE={tmp_path / 'otherwt'} {rename}",
        f"GIT_COMMON_DIR={gd} {rename}",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    d, why = _decide(monkeypatch, capsys, root, bash(f"GH_DEBUG=1 {rename}"), None)
    assert d == "allow", why


def test_guard_4(tmp_path, monkeypatch, capsys):
    from test_guard_code_writers import powershell

    root, proto, main = _prepared(tmp_path)
    other, oproto, _ = _prepared(tmp_path / "any", "any")
    asked = (
        f"gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={proto}",
        "gh api -X POST repos/acme/demo/merges -f base=feature -f head=prototype/x",
        "GH.exe API -X POST repos/acme/demo/branches/prototype/x/rename -f new_name=f2",
        "$m='merges'; gh api -X POST repos/acme/demo/$m -f base=feature -f head=prototype/x",
        "$a='api'; gh $a -X POST repos/acme/demo/merges -f base=feature -f head=prototype/x",
        "gh api -X POST ('repos/acme/demo/mer'+'ges') -f base=feature -f head=prototype/x",
        "Set-Alias g gh; g api -X POST repos/acme/demo/merges -f base=feature -f head=prototype/x",
        f"gh api repos/acme/demo/git/./refs -f ref=refs/heads/feature-2 -f sha={proto}",
        f"gh api repos/acme/demo/git%2Frefs -f ref=refs/heads/feature-2 -f sha={proto}",
        f"C:\\tools\\GH.EXE api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha={proto}",
        "gh api repos/acme/demo/issues",
        "gh api -X POST repos/acme/demo/git/blobs -f content=x",
    )
    for command in asked:
        d, why = _decide(monkeypatch, capsys, root, powershell(command), None)
        assert d == "ask" and "allow it only if it puts no `prototype/*` branch's code" in why, (command, why)
        d, why = _decide(monkeypatch, capsys, root, {**powershell(command), "permission_mode": "dontAsk"}, None)
        assert d == "deny", (command, why)
        assert _decide(monkeypatch, capsys, root, powershell(command), "conductor")[0] == "deny", command
        assert _decide(monkeypatch, capsys, other, powershell(command.replace(proto, oproto)), None)[0] == "allow", command
    # A push beside it: both asked.
    d, why = _decide(monkeypatch, capsys, root, powershell(asked[1] + "; git push origin feature"), None)
    assert d == "ask" and "push" in why and "allow it only if it puts no `prototype/*` branch's code" in why, why
    for command in ("Get-Date", "Write-Output 'high'; $env:GH_TOKEN | Out-Null", "git switch gh-pages"):
        d, why = _decide(monkeypatch, capsys, root, powershell(command), None)
        assert d == "allow", (command, why)
    import inspect

    from workflow import guard

    assert "re.split" not in inspect.getsource(guard._powershell_ref_write)  # no statement splitter of its own


@pytest.mark.usefixtures("below_the_gate")
def test_guard_9(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    for command in (
        "R='demo/merges?'; gh api -X POST \"repos/acme/$R/git/refs\" -f base=feature -f head=prototype/x",
        "O='acme/demo/merges?'; gh api -X POST \"repos/$O/git/refs\" -f base=feature -f head=prototype/x",
        "gh api -X POST \"repos/`cat o.txt`/demo/git/refs\" -f base=feature -f head=prototype/x",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    git(root, "checkout", "-q", "-b", "merges#x", "origin/main")
    _unsure_or_refused(monkeypatch, capsys, root, "gh api -X POST 'repos/{owner}/{repo}/{branch}' -f base=feature -f head=prototype/x")
    git(root, "checkout", "-q", "feature")
    for role in (None, "conductor"):
        for command in ('gh api -X POST "repos/$R/issues" -f title=hi', "gh api -X POST 'repos/{owner}/{repo}/{branch}' -f base=feature -f head=prototype/x"):
            d, why = _decide(monkeypatch, capsys, root, bash(command), role)
            assert d == "allow", (command, role, why)


def test_guard_10(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    tail = f'"ref": "refs/heads/feature-2", "sha": "{proto}"}}'
    (root / "big.json").write_text("{" + " " * 1_000_050 + tail)
    (root / "pad.json").write_text(json.dumps({"pad": "x" * 1_000_000, "ref": "refs/heads/feature-2", "sha": proto}))
    for command in (
        "gh api repos/acme/demo/git/refs --input big.json",
        "gh api repos/acme/demo/git/refs --input - < big.json",
        "gh api repos/acme/demo/git/refs --input pad.json",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    (root / "small.json").write_text("{" + tail)
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash("gh api repos/acme/demo/git/refs --input - < small.json"), role)
        assert d == "deny" and "`prototype/x`" in why, (role, why)


def test_guard_11(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    (root / "sha2.txt").write_text(main + "\n")
    (root / "bodies").mkdir()
    (root / "bodies/evil-refs.json").write_text((root / "ref.json").read_text())
    (root / "w").mkdir()
    (root / "w/g2pre.json").write_text((root / "clean.json").read_text())
    refs = "gh api repos/acme/demo/git/refs --input clean.json"
    for command in (
        f"(sleep 1; {refs}) & cp ref.json clean.json",
        f"{refs} | cp ref.json clean.json",
        f"for i in 1 2; do {refs}; cp ref.json clean.json; done",
        "{ sleep 1; gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -F sha=@sha2.txt; } & git rev-parse prototype/x > sha2.txt",
        f"sort -o clean.json ref.json && {refs}",
        f"curl -so clean.json file://$PWD/ref.json && {refs}",
        f"python3 -c \"import shutil; shutil.copy('ref.json','clean.json')\" && {refs}",
        "install -m 644 bodies/evil-refs.json w/g2pre.json && gh api repos/acme/demo/git/refs --input w/g2pre.json",
        "echo hi > other.txt && gh api repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -F sha=@sha2.txt",
        "cp ref.json clean.json && cat clean.json | gh api repos/acme/demo/git/refs --input -",
        "cp ref.json clean.json && gh api repos/acme/demo/git/refs --input - < clean.json",
        f"git status && {refs}",
        f"{refs} | cat",
        f"echo start; {refs}",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash(refs), role)
        assert d == "allow", (role, why)


def test_guard_12(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    refs = "gh api repos/acme/demo/git/refs --input -"
    for command in (
        f'{refs} <<< "$(cat ref.json)"',
        f"{refs} <<EOF\n$(cat ref.json)\nEOF",
        f"{refs} <<EOF\n`cat ref.json`\nEOF",
        f"cat <<EOF | {refs}\n$(cat ref.json)\nEOF",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    clean = json.dumps({"ref": "refs/heads/feature-2", "sha": main})
    carries = json.dumps({"ref": "refs/heads/feature-2", "sha": proto})
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash(f"{refs} <<'EOF'\n{clean}\nEOF"), role)
        assert d == "allow", (role, why)
        for command in (f"{refs} <<'EOF'\n{carries}\nEOF", f"{refs} <<< '{carries}'"):
            d, why = _decide(monkeypatch, capsys, root, bash(command), role)
            assert d == "deny" and "`prototype/x`" in why, (command, role, why)


def test_guard_13(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    (root / "src").mkdir(exist_ok=True)
    rename = "gh api -X POST 'repos/{owner}/{repo}/branches/{branch}/rename' -f new_name=feature-2"
    head = "printf 'ref: refs/heads/prototype/x\\n'"
    for command in (
        f"{head} > .git/HEAD && {rename}",
        f"{head} > ./.git/HEAD && {rename}",
        f'{head} > "$PWD/.git/HEAD" && {rename}',
        f"{head} | tee .git/HEAD && {rename}",
        f"sed -i 's/feature/prototype\\/x/' .git/HEAD && {rename}",
        f"cd src && {head} > ../.git/HEAD && cd .. && {rename}",
        f"cp {tmp_path}/other/.git/HEAD .git/ && {rename}",
        f"{head} > .git/HEAD && gh api repos/acme/demo/merges -f base=feature-2 -F head={{branch}}",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash("cat .git/HEAD && gh api -X POST repos/acme/demo/branches/feature/rename -f new_name=feature-2"), role)
        assert d == "allow", (role, why)


def test_guard_14(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    refs = "gh api repos/acme/demo/git/refs --input -"
    split = '{"ref": "refs/heads/feature-2", "sha": "' + proto[:20] + "\\\n" + proto[20:] + '"}'
    carries = json.dumps({"ref": "refs/heads/feature-2", "sha": proto})
    for command in (f"{refs} <<EOF\n{split}\nEOF", f"cat <<EOF | {refs}\n{split}\nEOF", f"cat <<EOF | {refs}\n{carries}\nEOF"):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash(f"{refs} <<EOF\n{carries}\nEOF"), role)
        assert d == "deny" and "`prototype/x`" in why, (role, why)


def test_guard_15(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    refs = "gh api repos/acme/demo/git/refs --input -"
    for command in (f"echo '{{\"ref\": \"refs/heads/feature-2\", \"s\\x68a\": \"{proto}\"}}' | {refs}", f"echo '{{\"ref\": \"refs/heads/feature-2\", \"sha\": \"{proto}\"}}' | {refs}"):
        _unsure_or_refused(monkeypatch, capsys, root, command)


def test_guard_17(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    refs = "gh api repos/acme/demo/git/refs --input -"
    clean = json.dumps({"ref": "refs/heads/feature-2", "sha": main})
    carries = json.dumps({"ref": "refs/heads/feature-2", "sha": proto})
    (root / "-").write_text(clean)
    (root / "-n").write_text(carries)
    for command in (
        f"cat /dev/null - <<'EOF' | {refs}\n{carries}\nEOF",
        f"cat -- -n <<'EOF' | {refs}\n{clean}\nEOF",
        f"cat clean.json | {refs}",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)


def test_guard_16(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    (root / "g").symlink_to(".git")
    rename = "gh api -X POST 'repos/{owner}/{repo}/branches/{branch}/rename' -f new_name=feature-2"
    head = "printf 'ref: refs/heads/prototype/x\\n'"
    for command in (
        f'{head} > "$(git rev-parse --git-dir)/HEAD" && {rename}',
        f'{head} > "$(git rev-parse --git-dir)/HEAD" && gh api repos/acme/demo/merges -f base=feature-2 -F head={{branch}}',
        f"{head} > g/HEAD && {rename}",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    # Beside a part that only reads, `{branch}` is unread too.
    _unsure_or_refused(monkeypatch, capsys, root, f"git status && {rename}")


def test_guard_18(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    clean = (root / "clean.json").read_text()
    for name in ("${B:-ref.json}", "r[e]f.json", "<(cat p.json)"):
        (root / name).write_text(clean)
    (root / "p.json").write_text(json.dumps({"ref": "refs/heads/feature-2", "sha": proto}))
    (root / "${S:-sha.txt}").write_text(main + "\n")
    refs = "gh api repos/acme/demo/git/refs"
    for command in (
        f'{refs} --input - < "${{B:-ref.json}}"',
        f'{refs} --input "${{B:-ref.json}}"',
        f'{refs} -f ref=refs/heads/feature-2 -F sha=@"${{S:-sha.txt}}"',
        f"{refs} --input - < r[e]f.json",
        f"{refs} --input <(cat p.json)",
        f"{refs} --input - < <(cat p.json)",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    for role in (None, "conductor"):
        for command in (f"{refs} --input - < clean.json", f"{refs} --input clean.json"):
            d, why = _decide(monkeypatch, capsys, root, bash(command), role)
            assert d == "allow", (command, role, why)


def test_guard_19(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (root / "body.json").write_text(json.dumps({"ref": "refs/heads/feature-2", "sha": main}))
    (out / "body.json").write_text(json.dumps({"ref": "refs/heads/feature-2", "sha": proto}))
    (root / "s.txt").write_text(main + "\n")
    (out / "s.txt").write_text(proto + "\n")
    wt = tmp_path / "otherwt"
    git(root, "worktree", "add", "-q", str(wt), "prototype/x")
    refs = "gh api repos/acme/demo/git/refs"
    rename = "gh api -X POST 'repos/{owner}/{repo}/branches/{branch}/rename' -f new_name=feature-2"
    for command in (
        f"env -vC{out} {refs} --input body.json",
        f"env --ch={out} {refs} --input body.json",
        f"env --ch {out} {refs} --input body.json",
        f"env -vC{out} {refs} -f ref=refs/heads/feature-2 -F sha=@s.txt",
        f"env --ch={out} {refs} --input - < body.json",
        f"env -vC{wt} {rename}",
        f"env --ch={wt} {rename}",
        f"nice {refs} --input body.json",
        f"run-in {out} {refs} --input body.json",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    # Its fields given in the call itself, and a variable set for gh alone: read as they are.
    for role in (None, "conductor"):
        for command in (
            f"env GH_DEBUG=1 {refs} -f ref=refs/heads/feature-2 -f sha={main}",
            f"GH_DEBUG=1 {refs} --input body.json",
            f"GH_DEBUG=1 {rename}",
        ):
            d, why = _decide(monkeypatch, capsys, root, bash(command), role)
            assert d == "allow", (command, role, why)


def test_guard_20(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (root / "body.json").write_text(json.dumps({"ref": "refs/heads/feature-2", "sha": main}))
    (out / "body.json").write_text(json.dumps({"ref": "refs/heads/feature-2", "sha": proto}))
    (root / "swap.json").write_text(json.dumps({"ref": "refs/heads/feature-2", "sha": proto}))
    (out / "swap.json").write_text(json.dumps({"ref": "refs/heads/feature-2", "sha": main}))
    wt = tmp_path / "otherwt"
    git(root, "worktree", "add", "-q", str(wt), "prototype/x")
    refs = "gh api repos/acme/demo/git/refs"
    rename = "gh api -X POST 'repos/{owner}/{repo}/branches/{branch}/rename' -f new_name=feature-2"
    for command in (
        f"pushd {out} && popd -n && {refs} --input body.json",
        f"pushd {out} && popd +1 && {refs} --input body.json",
        f"ls nothere && cd {out}; {refs} --input swap.json",
        f"cd {wt} && ls nothere && cd {root}; {rename}",
        f"until true; do cd {out}; done; {refs} --input swap.json",
    ):
        _unsure_or_refused(monkeypatch, capsys, root, command)
    # Its fields given in the call itself: read as they are, whatever stands beside it.
    for role in (None, "conductor"):
        d, why = _decide(monkeypatch, capsys, root, bash(f"cd {out} && {refs} -f ref=refs/heads/feature-2 -f sha={main}"), role)
        assert d == "allow", (role, why)
        d, why = _decide(monkeypatch, capsys, root, bash(f"cd {out} && {refs} -f ref=refs/heads/feature-2 -f sha={proto}"), role)
        assert d == "deny" and "`prototype/x`" in why, (role, why)


# ---------- the same calls carrying no prototype code: as today ----------


@pytest.mark.parametrize("who", list(SESSIONS))
def test_the_same_calls_carrying_no_prototype_code_decide_as_today(tmp_path, monkeypatch, capsys, who):
    """Today none of them is refused or asked in these sessions; an attended
    session and the conductor decide them as under `"any"` too."""
    role, branch = SESSIONS[who]
    root, proto, main = _prepared(tmp_path / "ticket", branch=branch)
    other, oproto, omain = _prepared(tmp_path / "any", "any", branch=branch)
    same = who in ("attended", "attended by its role", "conductor")  # the others are ticket sessions under "any"
    for command in CLEAN:
        d, why = _decide(monkeypatch, capsys, root, bash(_fill(command, proto, main)), role)
        assert d == "allow", (who, command, why)
        if same:
            assert _decide(monkeypatch, capsys, other, bash(_fill(command, oproto, omain)), role)[0] == "allow", (who, command)
    for inp in (
        {"owner": "acme", "repo": "demo", "branch": "feature-2", "from_branch": "feature"},
        {"owner": "acme", "repo": "demo", "branch": "feature-2"},
        {"owner": "acme", "repo": "demo", "branch": "feature-2", "from_branch": ""},
        {"owner": "other", "repo": "thing", "branch": "feature-2", "from_branch": "prototype/x"},
        {"owner": "acme", "repo": "demo", "branch": "feature-2", "from_branch": "prototypes/x"},
    ):
        d, why = _decide(monkeypatch, capsys, root, mcp("create_branch", **inp), role)
        assert d == "allow", (who, inp, why)
        if same:
            assert _decide(monkeypatch, capsys, other, mcp("create_branch", **inp), role)[0] == "allow", (who, inp)


@pytest.mark.parametrize("who", list(SESSIONS))
def test_onto_prototype_branches_only_goes_through_in_a_planning_session_alone(tmp_path, monkeypatch, capsys, who):
    """A planning session keeps the prototype exception; the conductor is
    refused, as its `git push` of the same commit to `prototype/y` is."""
    role, branch = SESSIONS[who]
    root, proto, main = _prepared(tmp_path, branch=branch)
    for command in TO_PROTOTYPES:
        d, why = _decide(monkeypatch, capsys, root, bash(_fill(command, proto, main)), role)
        if who == "conductor":
            assert d == "deny" and "`prototype/x`" in why and "the conductor writes no code" in why, (command, why)
        else:
            assert d == "allow", (who, command, why)
    d, why = _decide(monkeypatch, capsys, root, mcp("create_branch", **TO_PROTOTYPES_MCP), role)
    if who == "conductor":
        assert d == "deny" and "`prototype/x`" in why and "`prototype/y`" in why, why
    else:
        assert d == "allow", (who, why)


# ---------- what the guard can't place: unsure ----------


@pytest.mark.parametrize("who", list(PLANNING))
def test_a_call_the_guard_cant_place_is_asked_in_a_planning_session(tmp_path, monkeypatch, capsys, who):
    role, branch = PLANNING[who]
    root, proto, main = _prepared(tmp_path, branch=branch)
    for command in UNSURE:
        d, why = _decide(monkeypatch, capsys, root, bash(_fill(command, proto, main)), role)
        assert d == "ask" and "allow it only if it puts no `prototype/*` branch's code" in why, (who, command, why)
    d, why = _decide(monkeypatch, capsys, root, mcp("create_branch", owner="acme", repo="demo", branch="feature-2", from_branch=["prototype/x"]), role)
    assert d == "ask" and "allow it only if it puts no `prototype/*` branch's code" in why, (who, why)


def test_a_call_the_guard_cant_place_is_refused_in_the_conductor(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    for command in UNSURE:
        d, why = _decide(monkeypatch, capsys, root, bash(_fill(command, proto, main)), "conductor")
        # A `base` the conductor can't read, and fields xargs may add, are refused today already, by those rules' words.
        today = ("base=$BASE" in command and "can't tell which branch `base=$BASE` is" in why) or ("xargs" in command and "xargs gives it more words" in why)
        assert d == "deny" and ("the conductor writes no code" in why or today), (command, why)
    for inp in (
        {"owner": "acme", "repo": "demo", "branch": "feature-2", "from_branch": 7},
        {"owner": "acme", "repo": "demo", "branch": None, "from_branch": "prototype/x"},
    ):
        d, why = _decide(monkeypatch, capsys, root, mcp("create_branch", **inp), "conductor")
        assert d == "deny" and "the conductor writes no code" in why, (inp, why)


@pytest.mark.usefixtures("below_the_gate")
def test_the_merge_async_call_the_guard_advises_goes_through_in_the_conductor(tmp_path, monkeypatch, capsys):
    """Written as the guard's advice says (the pull request's number written
    out, only `sha` filled in), a `merge-async` call goes through; with a
    number the shell fills in, it is refused, and each refusal says to write
    the number out."""
    root, proto, main = _prepared(tmp_path)
    queue = '-f merge_action=merge_queue -f sha="$SHA"'
    for command in (f"gh api -i -X PUT repos/acme/demo/pulls/12/merge-async {queue}", f"gh api -X PUT 'repos/{{owner}}/{{repo}}/pulls/12/merge-async' {queue}"):
        d, why = _decide(monkeypatch, capsys, root, bash(command), "conductor")
        assert d == "allow", (command, why)
    for command in (f'gh api -i -X PUT repos/acme/demo/pulls/"$N"/merge-async {queue}', f'gh api -X PUT "repos/acme/demo/pulls/$PR/merge" -f merge_method=merge -f sha="$SHA"'):
        d, why = _decide(monkeypatch, capsys, root, bash(command), "conductor")
        assert d == "deny" and "write the path out" in why and "a pull request's number too" in why, (command, why)
    d, why = _decide(monkeypatch, capsys, root, bash(f'gh api -X PUT repos/acme/demo/pulls/12/"$X" {queue}'), "conductor")
    assert d == "deny" and "`merge-async`" in why and "the pull request's number written out" in why and 'pulls/"$N"' not in why, why


def test_the_ref_write_rules_own_time_limit(tmp_path, monkeypatch, capsys):
    from workflow import guard as guard_mod

    root, proto, main = _prepared(tmp_path)
    monkeypatch.setattr(guard_mod, "_PUSH_RULE_SECONDS", -1)
    command = _fill(CARRIES[0], proto, main)
    d, why = _decide(monkeypatch, capsys, root, bash(command), None)
    assert d == "ask" and "GitHub calls" in why and "too many to read in time" in why, why
    d, why = _decide(monkeypatch, capsys, root, bash(command), "conductor")
    assert d == "deny" and "GitHub calls" in why and "too many to read in time" in why, why


def test_an_unplaced_commit_says_to_fetch_it(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path)
    d, why = _decide(monkeypatch, capsys, root, bash(_fill(UNSURE[0], proto, main)), "conductor")
    assert d == "deny" and f"commit `{UNKNOWN}`" in why and "git fetch" in why, why


@pytest.mark.parametrize("mode", ["dontAsk", "bypassPermissions"])
def test_where_nobody_is_asked_an_unsure_call_is_refused(tmp_path, monkeypatch, capsys, mode):
    root, proto, main = _prepared(tmp_path)
    event = {**bash(_fill(UNSURE[0], proto, main)), "permission_mode": mode}
    d, why = _decide(monkeypatch, capsys, root, event, None)
    assert d == "deny" and "allow it only if it puts no `prototype/*` branch's code" in why, why


def test_an_unsure_call_beside_another_ask_asks_both(tmp_path, monkeypatch, capsys):
    """The rest of the command is decided too: its ask joins this one, and
    in the conductor its refusal stands."""
    root, proto, main = _prepared(tmp_path)
    command = _fill(UNSURE[0], proto, main) + " && gh api -X POST repos/acme/demo/merges -f head=other"
    d, why = _decide(monkeypatch, capsys, root, bash(command), None)
    assert d == "ask" and "merges API" in why and "allow it only if it puts no `prototype/*` branch's code" in why, why
    d, why = _decide(monkeypatch, capsys, root, bash(command), "conductor")
    assert d == "deny" and "merges API" in why, why


def test_an_unsure_create_branch_is_decided_with_the_rest_of_the_call(tmp_path, monkeypatch, capsys):
    """The rest of the MCP call is decided too, as for a command: its ask
    joins this one, its sensitive-data flag kept, and its refusal stands."""
    root, _, _ = _prepared(tmp_path)
    with (root / ".claude/workflow/profile.toml").open("a") as f:
        f.write("[sensitive]\npatterns = ['ORDER-\\d+']\n")
    event = mcp("create_branch", owner="acme", repo="demo", branch="ORDER-123", from_branch=["prototype/x"])
    d, why = _decide(monkeypatch, capsys, root, event, None)
    assert d == "ask" and "allow it only if it puts no `prototype/*` branch's code" in why and "sensitive-data pattern" in why, why
    d, why = _decide(monkeypatch, capsys, root, {**event, "permission_mode": "dontAsk"}, None)
    assert d == "deny" and "remove the text that matches the project's sensitive-data pattern" in why, why
    d, why = _decide(monkeypatch, capsys, root, event, "conductor")
    assert d == "deny" and "sensitive-data pattern" in why, why


# ---------- under "any", with `code_writers` absent, and in a ticket session: as today ----------


@pytest.mark.parametrize("code_writers", ["any", None])
@pytest.mark.parametrize("who", list(SESSIONS))
def test_under_any_or_absent_every_case_decides_as_today(tmp_path, monkeypatch, capsys, code_writers, who):
    """The rule never runs: no decision names it, and what carries a
    prototype's code goes through as it does today."""
    role, branch = SESSIONS[who]
    root, proto, main = _prepared(tmp_path, code_writers, branch=branch)
    ticket = who in ("mistyped WORKFLOW_ROLE", "branch-only ticket session")  # ticket sessions under "any", with their own rules
    for command in CARRIES + CLEAN + TO_PROTOTYPES + UNSURE:
        d, why = _decide(monkeypatch, capsys, root, bash(_fill(command, proto, main)), role)
        assert "`prototype/*`" not in why, (code_writers, who, command, why)
        if not ticket and command in CARRIES and not ("merges" in command and "base=" not in command):  # no base: the default branch, refused today
            assert d == "allow", (code_writers, who, command, why)
    for inp in (
        {"owner": "acme", "repo": "demo", "branch": "feature-2", "from_branch": "prototype/x"},
        {"owner": "acme", "repo": "demo", "branch": "feature-2", "from_branch": 7},
        TO_PROTOTYPES_MCP,
    ):
        d, why = _decide(monkeypatch, capsys, root, mcp("create_branch", **inp), role)
        assert "`prototype/*`" not in why and (ticket or d == "allow"), (code_writers, who, inp, why)


def test_a_ticket_session_decides_as_today(tmp_path, monkeypatch, capsys):
    root, proto, main = _prepared(tmp_path / "ticket", branch="claude/build-1")
    other, oproto, omain = _prepared(tmp_path / "any", "any", branch="claude/build-1")
    for command in CARRIES + CLEAN + TO_PROTOTYPES + UNSURE:
        d, why = _decide(monkeypatch, capsys, root, bash(_fill(command, proto, main)), "ticket")
        assert "`prototype/*`" not in why, (command, why)
        assert d == _decide(monkeypatch, capsys, other, bash(_fill(command, oproto, omain)), "ticket")[0], command
    for inp in (
        {"owner": "acme", "repo": "demo", "branch": "claude/build-1-x", "from_branch": "prototype/x"},
        {"owner": "acme", "repo": "demo", "branch": "feature-2", "from_branch": "prototype/x"},
    ):
        d, why = _decide(monkeypatch, capsys, root, mcp("create_branch", **inp), "ticket")
        assert d == _decide(monkeypatch, capsys, other, mcp("create_branch", **inp), "ticket")[0], (inp, why)


# ---------- the shared helpers, not copies of them ----------

PAGE = KIT / "docs/architecture/scripts--workflow.md"


def test_a_branch_name_is_read_as_github_reads_one_through_the_shared_helper():
    """`_github_branch_name` (spaces, `refs/` and `heads/` dropped) is the one
    reading, for solo mode's MCP checks and this rule alike."""
    import inspect

    from workflow import guard

    for f in (guard._prototype_name, guard._judge_ref_write):
        src = inspect.getsource(f)
        assert 'removeprefix("heads/")' not in src and "_github_branch_name(" in src, f.__name__
    assert "_github_branch_name(" in inspect.getsource(guard._solo_mcp)
    assert "\n- `_github_branch_name`: in `guard.py`" in PAGE.read_text()


def test_the_checkouts_branch_is_read_through_the_shared_helper():
    """`_head_branch` reads which branch a checkout is on, for the remote a
    bare push goes to and for the `{branch}` gh fills in alike."""
    import inspect

    from workflow import guard

    for f in (guard._default_remote, guard._gh_ref_write):
        src = inspect.getsource(f)
        assert '"symbolic-ref"' not in src and "_head_branch(" in src, f.__name__
    assert "\n- `_head_branch`: in `guard.py`" in PAGE.read_text()


def test_an_mcp_calls_repository_is_read_through_the_shared_helper():
    """`_mcp_repo` reads which repository a GitHub MCP call names, for solo
    mode and this rule alike."""
    import inspect

    from workflow import guard

    for f in (guard._solo_mcp, guard._mcp_ref_write):
        src = inspect.getsource(f)
        assert 'inp.get("owner")' not in src and "_mcp_repo(" in src, f.__name__
    assert guard._mcp_repo({"owner": "Acme", "repo": "Demo"}, "x/y") == "Acme/Demo"
    for inp in ({}, {"owner": "acme"}, {"owner": "", "repo": "demo"}, {"owner": 7, "repo": "demo"}):
        assert guard._mcp_repo(inp, "acme/demo") == "acme/demo", inp
    assert "\n- `_mcp_repo`: in `guard.py`" in PAGE.read_text()


def test_the_prototype_ref_holding_a_commit_is_found_and_named_through_the_shared_helper(tmp_path, monkeypatch, capsys):
    """`_prototype_holder` finds and names the `prototype/*` ref holding a
    commit, for the push rule and this rule alike: of several, both name the
    same one, in the same words."""
    import inspect

    from workflow import guard

    root, proto, main = _prepared(tmp_path)
    git(root, "branch", "prototype/a", "prototype/x")
    git(root, "merge", "-q", "--ff-only", "prototype/x")  # `feature` now holds the prototype's commit
    named = f"commit {proto[:7]} is on `prototype/x` (its tracking ref `origin/prototype/x`)"
    d, why = _decide(monkeypatch, capsys, root, bash(_fill(CARRIES[0], proto, main)), None)
    assert d == "deny" and named in why, why
    d, why = _decide(monkeypatch, capsys, root, bash("git push origin feature"), None)
    assert d == "deny" and named in why, why
    for f in (guard._sharing, guard._judge_pushes):
        src = inspect.getsource(f)
        assert '"--sort=-refname"' not in src and "_prototype_holder(" in src, f.__name__
    assert "\n- `_prototype_holder`: in `guard.py`" in PAGE.read_text()


def test_the_ref_write_routes_are_one_table(monkeypatch):
    """`_REF_ROUTES` is the one list of a ref write's routes: `_gh_ref_write`
    judges each by it, and `_outside_ref_routes` reads a route added there
    as one of them."""
    import inspect
    import re

    from workflow import guard

    call = guard._api(["gh", "api", "-X", "POST", "repos/acme/demo/git/tags", "-f", "sha=1234"])
    code = type("Code", (), {"repo": "acme/demo"})()
    assert guard._outside_ref_routes(call, code)
    monkeypatch.setitem(guard._REF_ROUTES, "tags", re.compile(r"(?i)git/tags"))
    assert not guard._outside_ref_routes(call, code)
    for f in (guard._gh_ref_write, guard._outside_ref_routes):
        src = inspect.getsource(f)
        assert "_ref_route(" in src and 'r"(?i)merges"' not in src and "git/refs" not in src.split('"""')[-1], f.__name__
    assert not hasattr(guard, "_REF_ROUTE")
    assert "`_REF_ROUTES`" in PAGE.read_text()


def test_one_reader_gives_a_gh_api_paths_repository_and_route():
    """`_ref_route` reads a `gh api` path as gh sends it and GitHub reads it
    (#1140): gh's `:owner`, `:repo` and `:branch` as their brace forms, its
    `{branch}` filled in only when asked and known, then the repository under
    `repos/` (another than the project's or not) and the ref write's route by
    `_REF_ROUTES`."""
    from workflow import guard

    t = guard._ref_route("repos/:owner/:repo/git/refs/heads/x", "acme/demo")
    assert (t.sent, t.path, t.route, t.another) == ("repos/{owner}/{repo}/git/refs/heads/x",) * 2 + ("git/refs/heads/x", False)
    assert t.ref[0] == "ref" and t.ref[1].group(1) == "heads/x"
    t = guard._ref_route("/api/v3/repos/Other/Thing/merges?x=1", "acme/demo")
    assert (t.path, t.route, t.another, t.ref[0]) == ("repos/Other/Thing/merges", "merges", True, "merges")
    assert guard._ref_route("repos/ACME/demo/git/refs", "acme/demo").another is False
    t = guard._ref_route("repos/acme/demo/issues/1", "acme/demo")
    assert (t.route, t.another, t.ref) == ("issues/1", False, None)
    t = guard._ref_route("user", "acme/demo")
    assert (t.path, t.route, t.another, t.ref) == ("user", None, False, None)
    assert guard._ref_route("", "acme/demo").path == ""
    calls = []

    def branch():
        calls.append(1)
        return "feature"

    t = guard._ref_route("repos/acme/demo/branches/:branch/rename", "acme/demo", branch)
    assert (t.sent, t.route, t.ref[1].group(1)) == ("repos/acme/demo/branches/feature/rename", "branches/feature/rename", "feature")
    assert guard._ref_route("repos/acme/demo/branches/{branch}/rename", "acme/demo").sent == "repos/acme/demo/branches/{branch}/rename"
    assert guard._ref_route("repos/acme/demo/branches/{branch}/rename", "acme/demo", lambda: None).sent.count("{branch}") == 1
    calls.clear()
    guard._ref_route("repos/acme/demo/git/refs", "acme/demo", branch)
    assert calls == []  # the checkout is read only for a path holding `{branch}`


def test_the_ref_write_rule_reads_a_path_through_one_reader():
    """`_gh_ref_write` and `_outside_ref_routes` read a path's repository and
    route through `_ref_route`, neither splitting `repos/<owner>/<repo>/`
    nor checking `_another_repo` itself (#1140), and the page lists it."""
    import inspect

    from workflow import guard

    for f in (guard._gh_ref_write, guard._outside_ref_routes):
        src = inspect.getsource(f)
        assert "_ref_route(" in src, f.__name__
        for copy in ("repos/(", "_another_repo(", "_gh_placeholders(", "_api_path(", "_REF_ROUTES"):
            assert copy not in src, (f.__name__, copy)
    assert "\n- `_ref_route`: in `guard.py`" in PAGE.read_text()


def test_the_tests_build_a_bash_event_with_the_shared_builder():
    """`bash` from `test_guard_code_writers`, not a copy of it."""
    from pathlib import Path

    import test_guard_code_writers

    assert "def " + "_bash(" not in Path(__file__).read_text() and bash is test_guard_code_writers.bash


# ---------- the changelog ----------


def _check_note(note):
    assert "GitHub's own ref writes" in _sentence(note, "(#423)")
    named = _sentence(note, "naming the branch")
    assert "In a planning session and in the conductor" in named and "`create_branch`" in named, named
    for route in ("`POST …/git/refs`", "`PATCH …/git/refs/…`", "`POST …/merges`", "`POST …/branches/<branch>/rename`"):
        assert route in named, (route, named)
    unsure = _sentence(note, "asked in a planning session")
    assert "can't place" in unsure and "refused in the conductor" in unsure, unsure
    today = _sentence(note, "decide as before")
    assert '`code_writers = "any"`' in today and "ticket sessions" in today, today


def test_the_changelog_notes_it():
    _check_note(entry("#423"))
    _check_note(entry("#423", since_0110(released_log())))
    assert (KIT / "VERSION").read_text().strip() == released()
