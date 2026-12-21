"""#909: a ticket session marks its draft pull request ready for review.

`build-ticket` opens the pull request as a draft after round 1 and marks it
ready once `merge-check` gives no review reason. REST's pull-request update
ignores `draft`, and the one REST route that marks it ready is the session
route `POST repos/<repo>/pulls/<n>/ccr/ready_for_review`. The guard allows it
on the same terms as the other pull-request writes on its list (this
repository only), and no other `ccr/` route is widened.

Seam: the guard's decision on a command, as `tests/test_guard.py` and
`tests/test_guard_own_merge.py` test it; and `build-ticket`'s draft step.
"""

import re

import pytest

from changelog_notes import entry
from conftest import KIT
from workflow.guard import decide


def bash(cmd):
    return {"tool_name": "Bash", "tool_input": {"command": cmd}}


def ticket(profile, tmp_path, cmd):
    return decide(bash(cmd), profile, "ticket", tmp_path, "claude/build-12")


@pytest.mark.parametrize(
    "cmd",
    [
        "gh api -X POST repos/acme/demo/pulls/12/ccr/ready_for_review",
        "gh api --method POST repos/acme/demo/pulls/12/ccr/ready_for_review",
        "gh api -X POST repos/{owner}/{repo}/pulls/12/ccr/ready_for_review",
        "gh api -X POST /repos/acme/demo/pulls/12/ccr/ready_for_review",
    ],
)
@pytest.mark.usefixtures("below_the_gate")
def test_a_ticket_session_may_mark_a_pull_request_ready_for_review(profile, tmp_path, cmd):
    d = ticket(profile, tmp_path, cmd)
    assert d.action == "allow", d.reason


@pytest.mark.parametrize(
    "route",
    ["ccr/convert_to_draft", "ccr/anything_else", "ccr/review_threads", "ccr/ready_for_review/x", "ccr/ready_for_reviews"],
)
def test_no_other_ccr_route_is_widened(profile, tmp_path, route):
    d = ticket(profile, tmp_path, f"gh api -X POST repos/acme/demo/pulls/12/{route}")
    assert d.action == "deny"
    assert "may only write issues, comments, labels and pull requests" in d.reason


@pytest.mark.parametrize(
    "route",
    ["ccr/ready_for_review", "ccr/auto_merge", "requested_reviewers"],
)
def test_another_repository_is_refused_as_the_other_pull_request_writes_are(profile, tmp_path, route):
    d = ticket(profile, tmp_path, f"gh api -X POST repos/acme/other/pulls/12/{route}")
    assert d.action == "deny"
    assert "only to this repository (`acme/demo`)" in d.reason


def _flat(text):
    return re.sub(r"\s+", " ", text)


def test_build_tickets_draft_step_names_the_rest_route():
    text = (KIT / "skills/build-ticket/SKILL.md").read_text(encoding="utf-8")
    step = _flat(text.split("**The pull request opens as a draft after round 1:**", 1)[1].split("\n- **", 1)[0])
    assert "`update_pull_request` with `draft: false`" in step
    assert "`gh api -X POST repos/<repo>/pulls/<PR>/ccr/ready_for_review`" in step


def test_the_changelog_notes_it_under_unreleased():
    note = entry("#909")
    assert "ccr/ready_for_review" in note
    assert "`VERSION` is unchanged" in note
