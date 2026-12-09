"""#234: `workflow ready` notes a ticket whose parent spec has no clean review
for its current body, and `next`, `start` and the conductor's kick-off show
it. Through `cli.main`, fed issue JSON and the fake `gh` (#232's seam 2), and
the kit's text (seam 3).

#898 splits it in two: "no review has read its current body" for a spec whose
current body has no record from an account with write access, and today's
"has no clean review" only for a not-clean record posted before the second
cutoff (`SPEC_FINDINGS_SINCE`). A not-clean record from on or after it gives
no note: its open findings hold their tickets (`needs-info`) instead."""

import json
import re
from datetime import timedelta

import pytest

import fake_gh
from changelog_notes import since_0110
from conftest import KIT
from workflow import cli
from workflow.issues import SPEC_FINDINGS_SINCE, SPEC_REVIEW_SINCE
from workflow.reviews import record

SPEC_BODY = "## Problem Statement\r\n\r\nThe notes list shows the oldest note first.\r\n"
NOTE = "spec #10 has no clean review: check it before building"
UNREAD_BODY = "spec #10: no review has read its current body"
UNREAD = "spec #10: couldn't read its reviews"
PERM = "repos/acme/demo/collaborators/{}/permission"


def _day(offset: int) -> str:
    return (SPEC_REVIEW_SINCE + timedelta(days=offset)).isoformat()


def _posted(offset: int, time: str = "10:00:00Z") -> str:
    """A comment's time, `offset` days from the second cutoff (#898)."""
    return f"{(SPEC_FINDINGS_SINCE + timedelta(days=offset)).isoformat()}T{time}"


def spec(number=10, created=None, body=SPEC_BODY, comments=None, **kw) -> dict:
    out = {
        "number": number,
        "title": "Spec: newest note first",
        "state": "open",
        "labels": [{"name": "spec"}, {"name": "ready-for-agent"}],
        "body": body,
        "created_at": created or f"{_day(0)}T00:00:00Z",
        "sub_issues_summary": {"total": 1, "completed": 0},
        "comments": [] if comments is None else comments,
    }
    out.update(kw)
    return out


def ticket(number=11, section="## Parent\n\n#10 (newest note first)", labels=("ready-for-agent",), **kw) -> dict:
    out = {
        "number": number,
        "title": f"Ticket {number}",
        "state": "open",
        "labels": [{"name": l} for l in labels],
        "body": f"Area: notes\n\n{section}\n\n## Blocked by\n\nNone",
        "created_at": f"{_day(0)}T01:00:00Z",
        "comments": 0,
    }
    out.update(kw)
    return out


def comment(text: str, login="owner", cid=1, at="2026-12-01T10:00:00Z") -> dict:
    return {"id": cid, "user": {"login": login}, "body": text, "created_at": at}


def spec_record(clean=True, body=SPEC_BODY, round=1) -> str:
    return record(kind="spec", round=round, body=body, reviewers="spec,correctness", clean=clean)


def perm(login: str, permission: str) -> dict:
    return {"permission": permission, "user": {"login": login}}


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / ".claude/workflow").mkdir(parents=True)
    (tmp_path / ".claude/workflow/profile.toml").write_text(
        '[project]\nname = "demo"\nrepo = "acme/demo"\n[areas]\nnotes = ["src/notes/**"]\n'
    )
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    return tmp_path


def run_ready(project, capsys, issues, *extra) -> dict:
    (project / "issues.json").write_text(json.dumps(issues))
    (project / "prs.json").write_text("[]")
    assert cli.main(["ready", "--issues", str(project / "issues.json"), "--prs", str(project / "prs.json"), "--json", *extra]) == 0
    out = json.loads(capsys.readouterr().out)
    return {v["number"]: v for v in out["ready"] + out["not_ready"]}


def routes_asked(gh) -> list[str]:
    """The routes asked for, without their query strings."""
    return [p.split("?", 1)[0] for p in gh.paths()]


def owner_can_write(tmp_path, monkeypatch, extra=None):
    routes = {PERM.format("owner"): perm("owner", "admin"), PERM.format("visitor"): perm("visitor", "read")}
    routes.update(extra or {})
    return fake_gh.install(tmp_path, monkeypatch, routes)


# ---------- the note ----------


def test_a_post_cutoff_spec_with_no_record_notes_its_ticket_which_stays_ready(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch)
    v = run_ready(project, capsys, [spec(), ticket()])
    assert v[11]["ready"] is True and v[11]["reasons"] == []
    assert v[11]["notes"] == [UNREAD_BODY]
    assert routes_asked(gh) == []  # comments carried, and no record to ask about


def test_a_clean_record_for_the_current_body_from_a_writer_gives_no_note(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    # Written from the body with `\n` endings; GitHub gives it back with `\r\n`.
    v = run_ready(project, capsys, [spec(comments=[comment(spec_record(body=SPEC_BODY.replace("\r\n", "\n")))]), ticket()])
    assert v[11]["ready"] is True and v[11]["notes"] == []


def test_a_cloud_sessions_footer_on_the_published_body_gives_no_note(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    # Reviewed without the footer; published from a cloud session, which appends it.
    published = SPEC_BODY + "\r\n\r\n---\r\n_Generated by [Claude Code](https://claude.ai/code)_"
    v = run_ready(project, capsys, [spec(body=published, comments=[comment(spec_record(body=SPEC_BODY))]), ticket()])
    assert v[11]["ready"] is True and v[11]["notes"] == []
    # Another change beside it still gives the note.
    edited = published.replace("oldest", "newest")
    assert run_ready(project, capsys, [spec(body=edited, comments=[comment(spec_record(body=SPEC_BODY))]), ticket()])[11]["notes"] == [UNREAD_BODY]


def test_only_a_not_clean_record_gives_the_note(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    v = run_ready(project, capsys, [spec(comments=[comment(spec_record(clean=False))]), ticket()])
    assert v[11]["notes"] == [NOTE]


def test_the_latest_record_counts_oldest_first_whatever_order_they_come_in(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    clean = comment(spec_record(round=2), cid=2, at="2026-12-02T10:00:00Z")
    dirty = comment(spec_record(clean=False), cid=1, at="2026-12-01T10:00:00Z")
    assert run_ready(project, capsys, [spec(comments=[clean, dirty]), ticket()])[11]["notes"] == []
    later_dirty = comment(spec_record(clean=False, round=2), cid=3, at="2026-12-03T10:00:00Z")
    assert run_ready(project, capsys, [spec(comments=[later_dirty, clean]), ticket()])[11]["notes"] == [NOTE]


def test_a_clean_record_for_an_older_body_gives_the_note(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    old = comment(spec_record(body="## Problem Statement\n\nAn earlier draft.\n"))
    v = run_ready(project, capsys, [spec(comments=[old]), ticket()])
    assert v[11]["notes"] == [UNREAD_BODY]


def test_a_clean_record_from_an_account_without_write_access_gives_the_note(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch)
    v = run_ready(project, capsys, [spec(comments=[comment(spec_record(), login="visitor")]), ticket()])
    assert v[11]["notes"] == [UNREAD_BODY]
    assert routes_asked(gh) == [PERM.format("visitor")]


def test_an_account_github_doesnt_know_counts_as_without_write_access(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)  # no route for "stranger": gh answers 404
    v = run_ready(project, capsys, [spec(comments=[comment(spec_record(), login="stranger")]), ticket()])
    assert v[11]["notes"] == [UNREAD_BODY]


def test_a_writers_clean_record_counts_beside_a_visitors_later_one(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    mine = comment(spec_record(), cid=1, at="2026-12-01T10:00:00Z")
    theirs = comment(spec_record(clean=False, round=2), login="visitor", cid=2, at="2026-12-02T10:00:00Z")
    assert run_ready(project, capsys, [spec(comments=[mine, theirs]), ticket()])[11]["notes"] == []


def test_a_spec_created_before_the_cutoff_gives_no_note(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch)
    v = run_ready(project, capsys, [spec(created=f"{_day(-1)}T23:59:59Z", comments=3), ticket()])
    assert v[11]["ready"] is True and v[11]["notes"] == []
    assert routes_asked(gh) == []  # never fetched


def test_a_ticket_with_no_parent_spec_gives_no_note(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch)
    plain = {**spec(), "labels": [{"name": "enhancement"}], "title": "Newest note first", "sub_issues_summary": None}
    v = run_ready(project, capsys, [ticket(section=""), ticket(12, section="## Parent\n\n#10"), plain])
    assert v[11]["notes"] == [] and v[12]["notes"] == []  # no parent; a parent that isn't a spec
    assert routes_asked(gh) == []


def test_the_sub_issue_link_names_the_parent_too(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    issues = [
        spec(),
        ticket(11, section="", parent_issue_url="https://api.github.com/repos/acme/demo/issues/10"),
        ticket(12, section="", parent={"number": 10, "repository": "acme/demo"}),
        ticket(13, section="", parent_issue_url="https://api.github.com/repos/other/lib/issues/10"),
    ]
    v = run_ready(project, capsys, issues)
    assert v[11]["notes"] == [UNREAD_BODY] and v[12]["notes"] == [UNREAD_BODY]
    assert v[13]["notes"] == []  # another repository's #10 isn't this spec


def test_the_note_never_changes_readiness_and_a_waiting_ticket_gets_none(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch, {"repos/acme/demo/issues/10/comments": fake_gh.pages([])})
    v = run_ready(project, capsys, [spec(comments=2), ticket(labels=("ready-for-agent", "needs-human"))])
    assert v[11]["ready"] is False and v[11]["notes"] == []
    assert routes_asked(gh) == []  # not fetched for a ticket that isn't ready


# ---------- the two notes (#898) ----------


def test_a_not_clean_record_from_on_or_after_the_second_cutoff_gives_no_note(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    for at in (_posted(0, "00:00:00Z"), _posted(3)):
        v = run_ready(project, capsys, [spec(comments=[comment(spec_record(clean=False), at=at)]), ticket()])
        assert v[11]["ready"] is True and v[11]["reasons"] == [] and v[11]["notes"] == [], at


def test_the_second_cutoff_day_is_read_in_utc(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    # 02:00 at +05:00 on the cutoff day is the day before in UTC; 22:00 at -05:00 the day before is the cutoff day.
    before = comment(spec_record(clean=False), at=_posted(0, "02:00:00+05:00"))
    on = comment(spec_record(clean=False), at=_posted(-1, "22:00:00-05:00"))
    assert run_ready(project, capsys, [spec(comments=[before]), ticket()])[11]["notes"] == [NOTE]
    assert run_ready(project, capsys, [spec(comments=[on]), ticket()])[11]["notes"] == []


def test_a_not_clean_record_from_before_the_second_cutoff_keeps_todays_note(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    old = comment(spec_record(clean=False), cid=1, at=_posted(-1, "23:59:59Z"))
    v = run_ready(project, capsys, [spec(comments=[old]), ticket()])
    assert v[11]["ready"] is True and v[11]["notes"] == [NOTE]
    # A later record for the same body, clean or not, posted on or after it lifts the note:
    # the one round under the new rule.
    for clean in (True, False):
        new = comment(spec_record(clean=clean, round=4), cid=2, at=_posted(1))
        assert run_ready(project, capsys, [spec(comments=[old, new]), ticket()])[11]["notes"] == [], clean
    # A later one from before the cutoff doesn't.
    still_old = comment(spec_record(clean=False, round=4), cid=2, at=_posted(-1, "23:59:59Z"))
    assert run_ready(project, capsys, [spec(comments=[old, still_old]), ticket()])[11]["notes"] == [NOTE]


def test_a_not_clean_record_whose_time_cant_be_read_keeps_todays_note(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    for at in (None, "", "yesterday"):
        c = comment(spec_record(clean=False), at=at)
        assert run_ready(project, capsys, [spec(comments=[c]), ticket()])[11]["notes"] == [NOTE], at


def test_a_spec_whose_current_body_has_no_record_says_no_review_has_read_it(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    never = run_ready(project, capsys, [spec(), ticket()])
    assert never[11]["ready"] is True and never[11]["reasons"] == [] and never[11]["notes"] == [UNREAD_BODY]
    # Edited since its records: they are for another body, clean or not, old or new.
    for clean, at in ((True, _posted(1)), (False, _posted(1)), (False, _posted(-5))):
        older = comment(spec_record(clean=clean, body="## Problem Statement\n\nAn earlier draft.\n"), at=at)
        v = run_ready(project, capsys, [spec(comments=[older]), ticket()])
        assert v[11]["ready"] is True and v[11]["notes"] == [UNREAD_BODY], (clean, at)


def test_a_record_for_the_current_body_from_an_account_without_write_access_doesnt_count(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    for clean, at in ((True, _posted(1)), (False, _posted(1)), (False, _posted(-1))):
        theirs = comment(spec_record(clean=clean), login="visitor", at=at)
        v = run_ready(project, capsys, [spec(comments=[theirs]), ticket()])
        assert v[11]["ready"] is True and v[11]["notes"] == [UNREAD_BODY], (clean, at)
    # Beside a writer's old not-clean record, a visitor's new one doesn't lift today's note.
    mine = comment(spec_record(clean=False), cid=1, at=_posted(-1))
    theirs = comment(spec_record(round=4), login="visitor", cid=2, at=_posted(1))
    assert run_ready(project, capsys, [spec(comments=[mine, theirs]), ticket()])[11]["notes"] == [NOTE]


def test_old_specs_and_unreadable_comments_are_as_before(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch, {"repos/acme/demo/issues/10/comments": fake_gh.reply(exit=1, stderr="gh: Server Error (HTTP 500)")})
    old = run_ready(project, capsys, [spec(created=f"{_day(-1)}T12:00:00Z"), ticket()])
    assert old[11]["notes"] == []
    unread = run_ready(project, capsys, [spec(comments=2), ticket()])
    assert len(unread[11]["notes"]) == 1 and unread[11]["notes"][0].startswith(UNREAD)


def test_a_ticket_held_by_the_planning_review_isnt_ready_and_status_lists_it_waiting(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    section = (
        "## Parent\n\n#10 (newest note first)\n\n## Planning review\n\n"
        "Held back by spec #10's planning review: settled through `/start`, not by triage\n\n"
        "- Open: a contradiction with ADR 0002 about the notes' order, touching criterion 2.\n"
    )
    held = ticket(12, section=section, labels=("needs-info",))
    issues = [spec(comments=[comment(spec_record(clean=False), at=_posted(1))]), ticket(), held]
    v = run_ready(project, capsys, issues)
    assert 12 not in v  # not listed as ready, nor as blocked
    assert v[11]["ready"] is True and v[11]["notes"] == []  # the spec's other tickets may be built
    monkeypatch.chdir(project)
    monkeypatch.setenv("WORKFLOW_UPDATE_CHECK", "off")
    assert cli.main(["status", "--issues", str(project / "issues.json"), "--prs", str(project / "prs.json"), "--json"]) == 0
    st = json.loads(capsys.readouterr().out)
    waiting = {i["number"]: i for i in st["waiting"]}
    assert 12 in waiting and "needs-info" in waiting[12]["detail"]


def test_a_half_held_ticket_still_labelled_ready_for_agent_isnt_ready(project, capsys, tmp_path, monkeypatch):
    # A hold whose label swap stopped halfway: `needs-info` added, `ready-for-agent` not yet taken off.
    owner_can_write(tmp_path, monkeypatch)
    section = (
        "## Parent\n\n#10 (newest note first)\n\n## Planning review\n\n"
        "Held back by spec #10's planning review: settled through `/start`, not by triage\n\n"
        "- Open: x\n"
    )
    half = ticket(14, section=section, labels=("needs-info", "ready-for-agent"))
    issues = [spec(comments=[comment(spec_record(clean=False), at=_posted(0))]), ticket(), half]
    v = run_ready(project, capsys, issues)
    assert v[14]["ready"] is False and "labelled needs-info" in v[14]["reasons"]
    # The spec's other tickets may still be built.
    assert v[11]["ready"] is True and v[11]["reasons"] == [] and v[11]["notes"] == []
    monkeypatch.chdir(project)
    monkeypatch.setenv("WORKFLOW_UPDATE_CHECK", "off")
    assert cli.main(["status", "--issues", str(project / "issues.json"), "--prs", str(project / "prs.json"), "--json"]) == 0
    st = json.loads(capsys.readouterr().out)
    assert 14 in {i["number"] for i in st["waiting"]} and 14 not in {i["number"] for i in st["ready"]}
    assert 11 in {i["number"] for i in st["ready"]}


# ---------- where the comments come from ----------


def test_comments_in_the_issues_json_are_used_without_gh(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch)
    v = run_ready(project, capsys, [spec(comments=[comment(spec_record())]), ticket(), ticket(12)])
    assert v[11]["notes"] == [] and v[12]["notes"] == []
    assert routes_asked(gh) == [PERM.format("owner")]  # once, for both tickets: no comments fetched


def test_without_them_they_are_fetched_through_gh_once_per_spec(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch, {"repos/acme/demo/issues/10/comments": fake_gh.pages([comment(spec_record())])})
    v = run_ready(project, capsys, [spec(comments=1), ticket(), ticket(12)])
    assert v[11]["notes"] == [] and v[12]["notes"] == []
    assert routes_asked(gh) == ["repos/acme/demo/issues/10/comments", PERM.format("owner")]


def test_a_spec_with_no_comments_is_not_fetched(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch)
    v = run_ready(project, capsys, [spec(comments=0), ticket()])
    assert v[11]["notes"] == [UNREAD_BODY]
    assert routes_asked(gh) == []


def test_only_parent_specs_of_ready_tickets_are_fetched(project, capsys, tmp_path, monkeypatch):
    routes = {
        "repos/acme/demo/issues/10/comments": fake_gh.pages([]),
        "repos/acme/demo/issues/20/comments": fake_gh.pages([]),
    }
    gh = owner_can_write(tmp_path, monkeypatch, routes)
    issues = [spec(comments=1), spec(20, comments=1), ticket(), ticket(21, section="## Parent\n\n#20", labels=("ready-for-agent", "owner-task"))]
    v = run_ready(project, capsys, issues)
    assert v[11]["notes"] == [UNREAD_BODY] and v[21]["notes"] == []
    assert routes_asked(gh) == ["repos/acme/demo/issues/10/comments"]


def test_only_fetches_for_the_tickets_asked_about(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch, {"repos/acme/demo/issues/20/comments": fake_gh.pages([])})
    issues = [spec(comments=1), spec(20, comments=1), ticket(), ticket(21, section="## Parent\n\n#20")]
    v = run_ready(project, capsys, issues, "--only", "21")
    assert set(v) == {21} and v[21]["notes"] == ["spec #20: no review has read its current body"]
    assert routes_asked(gh) == ["repos/acme/demo/issues/20/comments"]


def test_permissions_given_as_a_file_need_no_gh(project, capsys, tmp_path, monkeypatch):
    fake_gh.without_gh(tmp_path, monkeypatch)
    (project / "perms.json").write_text(json.dumps({"owner": "write"}))
    issues = [spec(comments=[comment(spec_record())]), ticket()]
    assert run_ready(project, capsys, issues, "--permissions", str(project / "perms.json"))[11]["notes"] == []
    issues = [spec(comments=[comment(spec_record(), login="visitor")]), ticket()]
    assert run_ready(project, capsys, issues, "--permissions", str(project / "perms.json"))[11]["notes"] == [UNREAD_BODY]


# ---------- what can't be read ----------


def test_comments_that_cant_be_fetched_say_so(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch, {"repos/acme/demo/issues/10/comments": fake_gh.reply(exit=1, stderr="gh: Server Error (HTTP 500)")})
    notes = run_ready(project, capsys, [spec(comments=2), ticket()])[11]["notes"]
    assert len(notes) == 1 and notes[0].startswith(UNREAD) and "HTTP 500" in notes[0]


def test_without_gh_unfetched_comments_say_so(project, capsys, tmp_path, monkeypatch):
    fake_gh.without_gh(tmp_path, monkeypatch)
    v = run_ready(project, capsys, [spec(comments=2), ticket()])
    assert v[11]["ready"] is True
    assert len(v[11]["notes"]) == 1 and v[11]["notes"][0].startswith(UNREAD)


def test_comments_in_a_shape_that_cant_be_read_say_so(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    notes = run_ready(project, capsys, [spec(comments=[{"nothing": "here"}]), ticket()])[11]["notes"]
    assert len(notes) == 1 and notes[0].startswith(UNREAD)


def test_permissions_that_cant_be_read_say_so(project, capsys, tmp_path, monkeypatch):
    fake_gh.install(tmp_path, monkeypatch, {PERM.format("owner"): fake_gh.reply(exit=1, stderr="gh: Server Error (HTTP 502)")})
    notes = run_ready(project, capsys, [spec(comments=[comment(spec_record())]), ticket()])[11]["notes"]
    assert len(notes) == 1 and notes[0].startswith(UNREAD) and "HTTP 502" in notes[0]
    fake_gh.without_gh(tmp_path, monkeypatch)
    notes = run_ready(project, capsys, [spec(comments=[comment(spec_record())]), ticket()])[11]["notes"]
    assert len(notes) == 1 and notes[0].startswith(UNREAD)


def test_a_proxy_that_refuses_the_route_gives_the_tokens_own_permission(project, capsys, tmp_path, monkeypatch):
    refused = fake_gh.reply(exit=1, stderr="gh: not permitted through this proxy (HTTP 403)")
    routes = {
        PERM.format("owner"): refused,
        PERM.format("visitor"): refused,
        "user": {"login": "owner"},
        "repos/acme/demo": {"permissions": {"admin": True, "push": True, "pull": True}},
    }
    fake_gh.install(tmp_path, monkeypatch, routes)
    assert run_ready(project, capsys, [spec(comments=[comment(spec_record())]), ticket()])[11]["notes"] == []
    v = run_ready(project, capsys, [spec(comments=[comment(spec_record(), login="visitor")]), ticket()])
    assert v[11]["notes"] == [UNREAD_BODY]  # anyone else's can't be shown: no write access


def test_the_text_output_shows_the_note(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    (project / "issues.json").write_text(json.dumps([spec(), ticket()]))
    (project / "prs.json").write_text("[]")
    assert cli.main(["ready", "--issues", str(project / "issues.json"), "--prs", str(project / "prs.json")]) == 0
    out = capsys.readouterr().out
    assert "READY #11 [notes]" in out and f"note: {UNREAD_BODY}" in out


# ---------- the kit's text ----------


def _read(rel: str) -> str:
    return (KIT / rel).read_text(encoding="utf-8")


def test_next_shows_the_note_beside_the_ticket_it_offers():
    text = _read("skills/next/SKILL.md")
    assert "spec #<n> has no clean review: check it before building" in text
    assert "couldn't read its reviews" in text
    pick = text.split("## 2. Pick one", 1)[1].split("\n## 3.", 1)[0]
    assert "has no clean review" in pick and "never a block" in pick


def test_start_shows_the_note_beside_a_ready_ticket():
    text = _read("skills/start/SKILL.md")
    assert "spec #<n> has no clean review: check it before building" in text
    assert "WF ready --fetch --only <n>" in text


def test_the_conductors_kick_off_lists_tickets_of_unreviewed_specs():
    text = _read("skills/conductor/SKILL.md")
    work = text.split("**The work**", 1)[1].split("**Capacity**", 1)[0]
    assert "spec #<n> has no clean review: check it before building" in work
    plan = text.split("3. **The plan.**", 1)[1].split("\nThen:", 1)[0]
    assert "**Tickets of an unreviewed spec.**" in plan
    assert plan.index("**Tickets naming a protected path.**") < plan.index("**Tickets of an unreviewed spec.**")
    unreviewed = plan.split("**Tickets of an unreviewed spec.**", 1)[1]
    assert '"Keep it / Exclude it"' in unreviewed
    # The owner's say covers the whole spec, and tickets unblocked mid-run too.
    assert "all the spec's open tickets in `scope.exclude`" in unreviewed and "the blocked ones too" in unreviewed
    assert "name it, with its note, in that check-in's comment" in unreviewed
    assert "whose `## Parent` names it" in unreviewed


def test_the_shared_utc_day_reader_is_listed_on_its_page():
    # The overview's "Reuse, not copies": both cutoffs read a day through one helper, listed in its page.
    page = _read("docs/architecture/scripts--workflow.md")
    helpers = page.split("\n## Helpers\n", 1)[1].split("\n## ", 1)[0]
    item = re.search(r"^- `_utc_day`: in `issues\.py`.*$", helpers, re.M)
    assert item, "no `_utc_day` item under ## Helpers"
    assert "`_created_on`" in item.group(0) and "`_posted_since`" in item.group(0)


def test_the_changelog_notes_it_and_version_is_not_bumped():
    notes = since_0110()
    assert "#234" in notes and "has no clean review: check it before building" in notes
    assert "SPEC_REVIEW_SINCE" in notes
    released = re.findall(r"^## (\d+\.\d+\.\d+)$", _read("CHANGELOG.md"), re.M)
    assert _read("VERSION").strip() == released[0]


# ---------- odd inputs, and each lookup made once ----------


def test_a_spec_with_no_readable_creation_date_counts_as_new(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    for created in (None, "yesterday"):
        s = spec()
        s.pop("created_at") if created is None else s.update(created_at=created)
        assert run_ready(project, capsys, [s, ticket()])[11]["notes"] == [UNREAD_BODY]
    # A date at the calendar's edge, which GitHub never gives: no traceback.
    v = run_ready(project, capsys, [spec(created="0001-01-01T00:00:00+14:00"), ticket()])
    assert v[11]["ready"] is True and v[11]["notes"] == [UNREAD_BODY]


def test_a_spec_body_that_isnt_text_is_noted_not_a_traceback(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    for body in (None, 12345, ["a"]):
        v = run_ready(project, capsys, [spec(body=body, comments=[comment(spec_record())]), ticket()])
        assert v[11]["ready"] is True and v[11]["notes"] == [UNREAD_BODY]


def test_each_login_is_looked_up_once_across_specs(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch)
    issues = [spec(comments=[comment(spec_record())]), spec(20, comments=[comment(spec_record())]), ticket(), ticket(21, section="## Parent\n\n#20")]
    v = run_ready(project, capsys, issues)
    assert v[11]["notes"] == [] and v[21]["notes"] == []
    assert routes_asked(gh) == [PERM.format("owner")]


def test_a_refusing_proxy_reads_the_tokens_permission_once_per_login(project, capsys, tmp_path, monkeypatch):
    refused = fake_gh.reply(exit=1, stderr="gh: not permitted through this proxy (HTTP 403)")
    routes = {PERM.format("owner"): refused, "user": {"login": "owner"}, "repos/acme/demo": {"permissions": {"push": True}}}
    gh = fake_gh.install(tmp_path, monkeypatch, routes)
    issues = [spec(comments=[comment(spec_record())]), spec(20, comments=[comment(spec_record())]), ticket(), ticket(21, section="## Parent\n\n#20")]
    assert [v["notes"] for v in run_ready(project, capsys, issues).values() if v["number"] in (11, 21)] == [[], []]
    assert routes_asked(gh) == [PERM.format("owner"), "user", "repos/acme/demo"]


def test_comments_on_two_pages_are_all_read(project, capsys, tmp_path, monkeypatch):
    first = comment(spec_record(clean=False), cid=1, at="2026-12-01T10:00:00Z")
    second = comment(spec_record(round=2), cid=2, at="2026-12-02T10:00:00Z")
    owner_can_write(tmp_path, monkeypatch, {"repos/acme/demo/issues/10/comments": fake_gh.pages([first], [second])})
    assert run_ready(project, capsys, [spec(comments=2), ticket()])[11]["notes"] == []


def test_a_parent_in_another_repository_or_given_oddly_is_no_parent(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch)
    issues = [
        spec(),
        ticket(11, section="", parent={"number": 10, "repository": "other/lib"}),
        ticket(12, section="## Parent\n\nother/lib#10 (their spec), follows #10"),
        ticket(13, section="", parent={"number": True, "repository": "acme/demo"}),
        {**spec(1), "title": "Spec: one"},
    ]
    v = run_ready(project, capsys, issues)
    assert v[11]["notes"] == [] and v[12]["notes"] == [] and v[13]["notes"] == []
    assert routes_asked(gh) == []


def test_without_a_profile_both_sub_issue_links_agree(project, capsys, tmp_path, monkeypatch):
    (project / ".claude/workflow/profile.toml").unlink()
    fake_gh.without_gh(tmp_path, monkeypatch)
    issues = [
        spec(),
        ticket(11, section="", parent={"number": 10, "repository": {"full_name": "acme/demo"}}),
        ticket(12, section="", parent_issue_url="https://api.github.com/repos/acme/demo/issues/10"),
    ]
    v = run_ready(project, capsys, issues)
    assert v[11]["notes"] == [UNREAD_BODY] and v[12]["notes"] == [UNREAD_BODY]
    notes = run_ready(project, capsys, [spec(comments=1), ticket()])[11]["notes"]
    assert len(notes) == 1 and notes[0].startswith(UNREAD) and "project.repo" in notes[0]


def test_a_permissions_file_that_cant_be_used_says_which(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch)
    issues = [spec(comments=[comment(spec_record())]), ticket()]
    (project / "broken.json").write_text("{not json")
    (project / "odd.json").write_text(json.dumps({"owner": "boss"}))
    for path, said in ((project / "missing.json", "can't open"), (project / "broken.json", "isn't JSON"), (project / "odd.json", "the reviewers' permissions")):
        notes = run_ready(project, capsys, issues, "--permissions", str(path))[11]["notes"]
        assert len(notes) == 1 and notes[0].startswith(UNREAD) and said in notes[0], notes
    for empty in ("", " "):
        notes = run_ready(project, capsys, issues, "--permissions", empty)[11]["notes"]
        assert notes == ["spec #10: couldn't read its reviews (--permissions was given no file)"]
    assert routes_asked(gh) == []  # an empty --permissions is still the file asked for, never gh


def test_once_gh_times_out_it_isnt_called_again(project, capsys, monkeypatch):
    from workflow import fetch

    calls = []

    def slow(repo, number):
        calls.append(number)
        raise fetch.GhError(fetch.TIMED_OUT)

    monkeypatch.setattr(fetch, "spec_comments", slow)
    issues = [spec(comments=1), spec(20, comments=1), ticket(), ticket(21, section="## Parent\n\n#20")]
    v = run_ready(project, capsys, issues)
    assert calls == [10]
    assert v[11]["notes"] == [f"spec #10: couldn't read its reviews (its comments: {fetch.TIMED_OUT})"]
    assert v[21]["notes"] == [f"spec #20: couldn't read its reviews (its comments: gh wasn't asked, since an earlier call failed: {fetch.TIMED_OUT})"]


def test_a_failed_lookup_is_asked_again_for_the_next_spec_never_taken_as_none(project, capsys, tmp_path, monkeypatch):
    gh = fake_gh.install(tmp_path, monkeypatch, {PERM.format("owner"): fake_gh.reply(exit=1, stderr="gh: Server Error (HTTP 502)")})
    issues = [spec(comments=[comment(spec_record())]), spec(20, comments=[comment(spec_record())]), ticket(), ticket(21, section="## Parent\n\n#20")]
    v = run_ready(project, capsys, issues)
    assert all(len(v[n]["notes"]) == 1 and v[n]["notes"][0].startswith("spec #") and "HTTP 502" in v[n]["notes"][0] for n in (11, 21))
    assert routes_asked(gh) == [PERM.format("owner")] * 2


def test_a_login_in_two_cases_is_one_person_looked_up_once(project, capsys, tmp_path, monkeypatch):
    gh = fake_gh.install(tmp_path, monkeypatch, {PERM.format("owner"): perm("Owner", "admin")})
    both = [comment(spec_record(clean=False), login="owner", cid=1), comment(spec_record(round=2), login="Owner", cid=2, at="2026-12-02T10:00:00Z")]
    issues = [spec(comments=both), spec(20, comments=[comment(spec_record(), login="OWNER")]), ticket(), ticket(21, section="## Parent\n\n#20")]
    v = run_ready(project, capsys, issues)
    assert v[11]["notes"] == [] and v[21]["notes"] == []
    assert routes_asked(gh) == [PERM.format("owner")]  # as first posted


def test_a_refusing_proxy_reads_the_tokens_own_permission_once_per_run(project, capsys, tmp_path, monkeypatch):
    refused = fake_gh.reply(exit=1, stderr="gh: not permitted through this proxy (HTTP 403)")
    routes = {PERM.format("owner"): refused, PERM.format("alice"): refused, "user": {"login": "owner"}, "repos/acme/demo": {"permissions": {"push": True}}}
    gh = fake_gh.install(tmp_path, monkeypatch, routes)
    issues = [spec(comments=[comment(spec_record())]), spec(20, comments=[comment(spec_record(), login="alice")]), ticket(), ticket(21, section="## Parent\n\n#20")]
    v = run_ready(project, capsys, issues)
    assert v[11]["notes"] == [] and v[21]["notes"] == ["spec #20: no review has read its current body"]
    assert routes_asked(gh) == [PERM.format("owner"), "user", "repos/acme/demo", PERM.format("alice")]


def test_a_permissions_timeout_stops_later_fetches_too(project, capsys, monkeypatch):
    from workflow import fetch

    fetched = []

    def slow(repo, logins, token=None):
        raise fetch.GhError(f"gh: not permitted through this proxy (HTTP 403); then the token's own permission: {fetch.TIMED_OUT}")

    monkeypatch.setattr(fetch, "permissions_of", slow)
    monkeypatch.setattr(fetch, "spec_comments", lambda repo, n: fetched.append(n) or [])
    issues = [spec(comments=[comment(spec_record())]), spec(20, comments=1), ticket(), ticket(21, section="## Parent\n\n#20")]
    v = run_ready(project, capsys, issues)
    assert fetched == []
    assert all(len(v[n]["notes"]) == 1 and fetch.TIMED_OUT in v[n]["notes"][0] for n in (11, 21))


def test_the_permissions_file_is_read_once_as_merge_check_reads_it(project, capsys, tmp_path, monkeypatch):
    fake_gh.without_gh(tmp_path, monkeypatch)
    reads = []
    real = cli._json_inputs
    monkeypatch.setattr(cli, "_json_inputs", lambda *a, **kw: reads.append(1) or real(*a, **kw))
    pages = json.dumps([{"login": "alice", "permissions": {"pull": True}}]) + json.dumps([{"login": "owner", "permissions": {"push": True}}])
    (project / "perms.json").write_text("﻿" + pages, encoding="utf-8")  # two pages in a row, with a byte order mark
    issues = [spec(comments=[comment(spec_record())]), spec(20, comments=[comment(spec_record(), login="alice")]), ticket(), ticket(21, section="## Parent\n\n#20")]
    v = run_ready(project, capsys, issues, "--permissions", str(project / "perms.json"))
    assert v[11]["notes"] == [] and v[21]["notes"] == ["spec #20: no review has read its current body"]
    assert reads == [1]


def test_a_parent_missing_from_the_issue_list_says_so(project, capsys, tmp_path, monkeypatch):
    gh = owner_can_write(tmp_path, monkeypatch)
    pr = {"number": 10, "title": "A pull request", "state": "closed", "pull_request": {"merged_at": "2026-12-01T00:00:00Z"}}
    v = run_ready(project, capsys, [ticket(), ticket(12, section="## Parent\n\n#30")])
    assert v[11]["ready"] is True and v[11]["notes"] == ["spec #10: couldn't read its reviews (#10 isn't in the issue list)"]
    assert v[12]["notes"] == ["spec #30: couldn't read its reviews (#30 isn't in the issue list)"]
    assert run_ready(project, capsys, [ticket(), pr])[11]["notes"] == []  # a pull request is no spec
    assert routes_asked(gh) == []


def test_the_cutoff_day_is_read_in_utc(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    # 02:00 at +05:00 on the cutoff day is the day before in UTC; 22:00 at -05:00 the day before is the cutoff day.
    assert run_ready(project, capsys, [spec(created=f"{_day(0)}T02:00:00+05:00"), ticket()])[11]["notes"] == []
    assert run_ready(project, capsys, [spec(created=f"{_day(-1)}T22:00:00-05:00"), ticket()])[11]["notes"] == [UNREAD_BODY]


def test_permissions_on_standard_input_already_read_say_so(project, capsys, tmp_path, monkeypatch):
    import io

    fake_gh.without_gh(tmp_path, monkeypatch)
    issues = [spec(comments=[comment(spec_record())]), spec(20, comments=[comment(spec_record())]), ticket(), ticket(21, section="## Parent\n\n#20")]
    (project / "prs.json").write_text("[]")
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(json.dumps(issues).encode()), encoding="utf-8"))
    assert cli.main(["ready", "--issues", "-", "--prs", str(project / "prs.json"), "--json", "--permissions", "-"]) == 0
    out = json.loads(capsys.readouterr().out)
    notes = {v["number"]: v["notes"] for v in out["ready"]}
    for n, s in ((11, 10), (21, 20)):
        assert notes[n] == [f"spec #{s}: couldn't read its reviews (--permissions: standard input (-) is already --issues's: only one file can be read from it)"]


def test_a_bad_permissions_read_gives_the_same_reason_for_every_spec(project, capsys, tmp_path, monkeypatch):
    import io

    fake_gh.without_gh(tmp_path, monkeypatch)
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO("{not json".encode()), encoding="utf-8"))
    issues = [spec(comments=[comment(spec_record())]), spec(20, comments=[comment(spec_record())]), ticket(), ticket(21, section="## Parent\n\n#20")]
    v = run_ready(project, capsys, issues, "--permissions", "-")
    assert "- isn't JSON" in v[11]["notes"][0] and "- isn't JSON" in v[21]["notes"][0]


def test_a_parent_listed_only_among_the_pull_requests_is_no_spec(project, capsys, tmp_path, monkeypatch):
    owner_can_write(tmp_path, monkeypatch)
    (project / "issues.json").write_text(json.dumps([ticket()]))
    (project / "prs.json").write_text(json.dumps([{"number": 10, "state": "open", "body": "A change"}]))
    assert cli.main(["ready", "--issues", str(project / "issues.json"), "--prs", str(project / "prs.json"), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ready"][0]["notes"] == []


def test_permissions_on_standard_input_already_read_by_prs_say_so(project, capsys, tmp_path, monkeypatch):
    import io

    fake_gh.without_gh(tmp_path, monkeypatch)
    (project / "issues.json").write_text(json.dumps([spec(comments=[comment(spec_record())]), ticket()]))
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO("[]".encode()), encoding="utf-8"))
    assert cli.main(["ready", "--issues", str(project / "issues.json"), "--prs", "-", "--json", "--permissions", "-"]) == 0
    notes = json.loads(capsys.readouterr().out)["ready"][0]["notes"]
    assert notes == ["spec #10: couldn't read its reviews (--permissions: standard input (-) is already --prs's: only one file can be read from it)"]


def test_a_pull_request_numbered_true_is_no_pull_request(project, capsys, tmp_path, monkeypatch):
    """Never read as pull request #1: through `--fetch` it is refused in one
    line before any note is read, as `status --fetch` refuses it (#790), and
    a `--prs` file holding one is refused too (#779, `test_ready_issues_file.py`)."""
    routes = {
        "repos/acme/demo/issues": fake_gh.pages([ticket(section="## Parent\n\n#1")]),
        "repos/acme/demo/pulls": fake_gh.pages([{"number": True, "state": "open", "body": ""}]),
    }
    owner_can_write(tmp_path, monkeypatch, routes)
    assert cli.main(["ready", "--fetch", "--json"]) == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.strip().splitlines() == [
        "workflow: can't read the pull requests `gh api repos/acme/demo/pulls` gave: 1 of 1 has no whole-number number"
        " (fetch them with the GitHub MCP tools and give --issues and --prs files instead)"
    ]


def test_under_fetch_standard_input_is_free_for_the_permissions(project, capsys, tmp_path, monkeypatch):
    import io

    routes = {"repos/acme/demo/issues": fake_gh.pages([spec(comments=[comment(spec_record())]), ticket()]), "repos/acme/demo/pulls": fake_gh.pages([])}
    gh = fake_gh.install(tmp_path, monkeypatch, routes)
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(json.dumps({"owner": "admin"}).encode()), encoding="utf-8"))
    assert cli.main(["ready", "--fetch", "--issues", "-", "--json", "--permissions", "-"]) == 0
    assert json.loads(capsys.readouterr().out)["ready"][0]["notes"] == []
    assert not [p for p in routes_asked(gh) if "permission" in p]
