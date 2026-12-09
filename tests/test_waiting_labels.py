"""#922: `workflow ready` and `workflow status` read one set of the labels that
mean a ticket waits on a person (`issues.WAITING_LABELS`), so they can't drift
apart on what "waiting" means. Through `issues.readiness` and
`status.snapshot`, the two commands' pure seams, and the module's source for
the copy that must not come back."""

import ast
from pathlib import Path

from workflow import issues, status

STATUS_PY = Path(status.__file__)


def _issue(n, labels):
    return {
        "number": n,
        "title": f"t{n}",
        "labels": [{"name": x} for x in labels],
        "body": "Area: start\n\n## Blocked by\n\nNone",
        "state": "open",
    }


def _ready(issue_list):
    return {v.number: v for v in issues.readiness(issue_list, [], repo="acme/demo", areas=["start"])}


def _snap(tmp_path, issue_list):
    return status.snapshot(tmp_path, True, issue_list, [], repo="acme/demo", areas=["start"])


def test_one_set_holds_the_waiting_labels_needs_info_among_them():
    assert issues.WAITING_LABELS == issues.HUMAN_LABELS | {issues.NEEDS_INFO_LABEL}
    assert "needs-info" in issues.WAITING_LABELS


def test_ready_and_status_both_read_the_one_set(tmp_path, monkeypatch):
    # A label added to the one set is waiting in both commands: neither keeps its own copy.
    monkeypatch.setattr(issues, "WAITING_LABELS", issues.WAITING_LABELS | {"on-hold"})
    held = _issue(4, ["on-hold", "ready-for-agent"])
    v = _ready([held])
    assert v[4].ready is False and "labelled on-hold" in v[4].reasons
    st = _snap(tmp_path, [held])
    assert [i.number for i in st.waiting] == [4] and st.waiting[0].detail == "on-hold"
    assert 4 not in {i.number for i in st.ready}


def test_a_ticket_labelled_needs_info_and_ready_for_agent_waits_in_both(tmp_path):
    half = _issue(5, ["needs-info", "ready-for-agent"])
    v = _ready([half])
    assert v[5].ready is False and v[5].reasons == ["labelled needs-info"]
    st = _snap(tmp_path, [half])
    assert 5 in {i.number for i in st.waiting} and 5 not in {i.number for i in st.ready}


def test_status_keeps_no_copy_of_the_set():
    src = STATUS_PY.read_text(encoding="utf-8")
    tree = ast.parse(src)
    literals = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    assert "needs-info" not in literals
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert "HUMAN_LABELS" not in names and "NEEDS_INFO_LABEL" not in names
    assert "WAITING_LABELS" in names


def test_the_set_is_listed_on_the_architecture_page():
    page = (Path(__file__).resolve().parents[1] / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8")
    helpers = page.split("## Helpers", 1)[1].split("\n## ", 1)[0]
    assert "- `WAITING_LABELS`: in `issues.py`" in helpers
