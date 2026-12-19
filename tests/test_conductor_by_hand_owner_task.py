"""#336: the conductor labels a run's by-hand issue `owner-task` when it opens
it, so `workflow status` lists it under "Waiting on a person" rather than under
"New issues to sort". Seams: the conductor skill's kick-off text, and
`workflow status` with issues given as a file, through `cli.main`."""

import json

from changelog_notes import KIT, entry, released, released_log, since_0110
from kit_text import _flatten, _read, _sentence
from workflow import cli

CONDUCTOR = "skills/conductor/SKILL.md"
BY_HAND = (KIT / "templates/by-hand-issue.md").read_text(encoding="utf-8").replace("RUN_ID", "2026-12-19-oak")
TRACKING = (KIT / "templates/tracking-issue.md").read_text(encoding="utf-8").replace("RUN_ID", "2026-12-19-oak")


def _kick_off_step(n: int) -> str:
    """The kick-off's numbered step `n`, up to the next one, flattened."""
    text = _read(CONDUCTOR)
    start = text.index(f"\n{n}. Create the **")
    end = text.index(f"\n{n + 1}. ", start)
    return _flatten(text[start:end])


# ---------- the skill's line ----------


def test_the_by_hand_step_labels_the_issue_owner_task():
    step = _kick_off_step(6)
    assert "**by-hand issue**" in step, step
    line = _sentence(step, "`owner-task`")
    assert "Label it `owner-task`" in line, line
    assert "Waiting on a person" in line, line
    assert "New issues to sort" in line, line


def test_the_tracking_step_still_labels_workflow_run_and_links_the_by_hand_issue():
    """Nothing else in the kick-off changes (#336's "Nothing else changes")."""
    step = _kick_off_step(7)
    assert "label `workflow:run`" in step, step
    assert "Then link it from the by-hand issue." in step, step
    assert "owner-task" not in step, step


def test_an_abandoned_kick_off_still_closes_the_by_hand_issue():
    text = _flatten(_read(CONDUCTOR))
    assert "close the tracking and by-hand issues as not planned" in text


# ---------- `workflow status` ----------


def _env(monkeypatch, root):
    monkeypatch.chdir(root)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    monkeypatch.setenv("WORKFLOW_UPDATE_CHECK", "off")
    for k in ("WORKFLOW_EXPERIENCE", "CLAUDE_CONFIG_DIR", "WORKFLOW_ROLE"):
        monkeypatch.delenv(k, raising=False)


def _issue(number, title, body, labels):
    return {"number": number, "title": title, "state": "open", "body": body, "labels": [{"name": l} for l in labels]}


def _status(monkeypatch, capsys, tmp_path, issues, *extra):
    _env(monkeypatch, tmp_path)
    (tmp_path / "issues.json").write_text(json.dumps(issues), encoding="utf-8")
    (tmp_path / "prs.json").write_text("[]", encoding="utf-8")
    code = cli.main(["status", "--issues", "issues.json", "--prs", "prs.json", *extra])
    out = capsys.readouterr()
    assert code == 0, out.err
    return out.out


def _numbers(items):
    return [i["number"] for i in items]


def test_status_lists_the_labelled_by_hand_issue_as_waiting_on_a_person(monkeypatch, capsys, tmp_path):
    issues = [
        _issue(40, "By-hand checks: run 2026-12-19-oak", BY_HAND, ["owner-task"]),
        _issue(41, "Run 2026-12-19-oak", TRACKING, ["workflow:run"]),
    ]
    st = json.loads(_status(monkeypatch, capsys, tmp_path, issues, "--json"))
    assert 40 in _numbers(st["waiting"]), st
    assert 40 not in _numbers(st["to_triage"]), st
    text = _status(monkeypatch, capsys, tmp_path, issues)
    waiting = text.split("Waiting on a person", 1)[1].split("\n\n", 1)[0]
    assert "#40" in waiting, text
    assert "New issues to sort" not in text, text


def test_status_lists_an_unlabelled_by_hand_issue_as_one_to_sort(monkeypatch, capsys, tmp_path):
    """The case the label fixes: opened with no label, it was one to sort."""
    issues = [_issue(40, "By-hand checks: run 2026-12-19-oak", BY_HAND, [])]
    st = json.loads(_status(monkeypatch, capsys, tmp_path, issues, "--json"))
    assert 40 in _numbers(st["to_triage"]), st
    assert 40 not in _numbers(st["waiting"]), st


# ---------- the changelog note ----------


def _check_note_336(note: str) -> None:
    title = _sentence(note, "labels a run's by-hand issue `owner-task`")
    assert "(#336)" in title, title
    why = _sentence(note, "New issues to sort")
    assert "Waiting on a person" in why, why
    _sentence(note, "Nothing else changes")
    words = note[note.index("- **Words read:**"):note.index("- **For projects updating:**")]
    assert "a run goes up by 20 words" in words, words
    assert "`tests/test_words_read.py`" in words, words
    updating = note[note.index("For projects updating"):]
    assert "`VERSION` is unchanged" in updating, updating
    assert "`tests/test_conductor_by_hand_owner_task.py`" in updating, updating


def test_the_changelog_note_336_says_the_by_hand_issue_is_labelled():
    _check_note_336(entry("#336"))
    _check_note_336(entry("#336", since_0110(released_log())))
    assert (KIT / "VERSION").read_text(encoding="utf-8").strip() == released()
