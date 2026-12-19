"""#1051: `workflow charter splice` never writes a body whose charter section
holds a charter or state marker. The one page copies the charter's own text
as written (its approval, amendments, accepted gaps, stop conditions, outside
changes, waived checks and release steps), and so do the `--tickets` areas and
the `--estimate` line and warnings; a marker in any of them would leave a body
the next splice and `state put` refuse. Splice refuses it before writing,
naming the place that holds the marker.
Seam: `workflow charter splice` through `cli.main`."""

import json

import pytest

from workflow import charter, cli, state

BEGIN = charter.SECTION_BEGIN
END = charter.SECTION_END
MARKS = [*state.MARKERS, BEGIN, END]


def _charter():
    c = charter.defaults(["deploy staging"])
    c["limits"]["ends_at"] = "2099-10-13T03:30:00Z"
    return c


def _state():
    s = state.empty(_charter())
    s["run_id"] = "2026-12-19-r1"
    return s


def _estimate(**over):
    return {"line": "about 6 hours", "basis": "from 4 earlier runs", "warnings": ["one ticket has no area"]} | over


@pytest.fixture
def project(tmp_path, monkeypatch):
    from conftest import KIT

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    (tmp_path / "s.json").write_text(json.dumps(_state()))
    (tmp_path / "charter.json").write_text(json.dumps(_charter()))
    (tmp_path / "estimate.json").write_text(json.dumps(_estimate()))
    # The template, with its state block below the charter section, as a run writes it.
    (tmp_path / "body.md").write_text((KIT / "templates/tracking-issue.md").read_text())
    assert cli.main(["state", "put", "--body", "body.md", "--state", "s.json", "--out", "body.md"]) == 0
    return tmp_path


def _marked(place, text):
    """(a valid charter, `--tickets`, the estimate) with `text` in `place`, and the words naming it."""
    c, tickets, est = _charter(), "13:messages,143:-", _estimate()
    if place == "amendment.change":
        c["amendments"] = [{"at": "2026-12-18T11:00:00Z", "by": "owner", "change": text, "source": "comment"}]
        name = "amendments[0].change"
    elif place == "amendment.by":
        c["amendments"] = [{"at": "2026-12-18T11:00:00Z", "by": text, "change": "two at once", "source": "comment"}]
        name = "amendments[0].by"
    elif place == "amendment.source":
        c["amendments"] = [{"at": "2026-12-18T11:00:00Z", "by": "owner", "change": "two at once", "source": text}]
        name = "amendments[0].source"
    elif place == "approved.source":
        c["approved"] = {"by": "owner", "at": "2026-12-18T11:00:00Z", "source": text}
        name = "approved.source"
    elif place == "approved.by":
        c["approved"] = {"by": text, "at": "2026-12-18T11:00:00Z", "source": "go"}
        name = "approved.by"
    elif place == "accepted_gaps":
        c["accepted_gaps"] = ["no ruleset", text]
        name = "accepted_gaps[1]"
    elif place == "stop_run_on":
        c["stop_run_on"] = [text]
        name = "stop_run_on[0]"
    elif place == "outward.allowed":
        c["outward"]["allowed"] = [text]
        name = "outward.allowed[0]"
    elif place == "merge.waived_checks":
        c["merge"] = {"mode": "session", "waived_checks": [text]}
        name = "merge.waived_checks[0]"
    elif place == "release.steps":
        c["release"]["steps"] = ["deploy staging", text]
        name = "release.steps[1]"
    elif place == "tickets":
        tickets = f"13:messages,143:{text}"
        name = "#143"
    elif place == "estimate.line":
        est = _estimate(line=text)
        name = "line"
    elif place == "estimate.basis":
        est = _estimate(basis=text)
        name = "basis"
    else:
        est = _estimate(warnings=["one ticket has no area", text])
        name = "warnings[1]"
    assert charter.validate(c) == [], charter.validate(c)
    return c, tickets, est, name


PLACES = [
    "amendment.change", "amendment.by", "amendment.source", "approved.source", "approved.by",
    "accepted_gaps", "stop_run_on", "outward.allowed", "merge.waived_checks", "release.steps",
    "tickets", "estimate.line", "estimate.basis", "estimate.warnings",
]
# Where the refusal sends the reader: the charter's text, a `--tickets` area or the `--estimate`.
WHERE = {"tickets": "--tickets", "estimate.line": "--estimate", "estimate.basis": "--estimate", "estimate.warnings": "--estimate"}


def _splice(project, charter_file="charter.json", tickets="13:messages,143:-", out="out.md"):
    args = ["charter", "splice", "--body", "body.md", "--charter", charter_file, "--tickets", tickets]
    return cli.main([*args, "--estimate", "estimate.json", "--out", out])


@pytest.mark.parametrize("place", PLACES)
@pytest.mark.parametrize("mark", MARKS)
def test_splice_refuses_a_marker_copied_onto_the_page(project, capsys, mark, place):
    body = (project / "body.md").read_text()
    c, tickets, est, name = _marked(place, f"move the block below {mark} by hand")
    (project / "marked.json").write_text(json.dumps(c))
    (project / "estimate.json").write_text(json.dumps(est))
    capsys.readouterr()

    assert _splice(project, "marked.json", tickets) == 1
    err = capsys.readouterr().err
    assert err.startswith("workflow charter splice: "), err
    # It names the place that holds the marker, and where that is.
    assert name in err and WHERE.get(place, "the charter's") in err, err
    # The state markers come from `state.MARKERS`, and the section's own are named too.
    assert all(m in err for m in MARKS), err
    assert not (project / "out.md").exists()
    assert (project / "body.md").read_text() == body

    # `--out` set to the body file itself: still nothing written.
    assert _splice(project, "marked.json", tickets, out="body.md") == 1
    assert (project / "body.md").read_text() == body

    # A clean charter splices as before, and the state still reads back.
    (project / "estimate.json").write_text(json.dumps(_estimate()))
    capsys.readouterr()
    assert _splice(project) == 0, capsys.readouterr().err
    out = (project / "out.md").read_text()
    assert state.get(out) == _state()
    assert charter.section_problem(out) is None


def test_the_acceptance_case_an_amendment_holding_the_state_end_marker(project, capsys):
    body = (project / "body.md").read_text()
    c, tickets, _, _ = _marked("amendment.change", "keep <!-- workflow-state:end --> out")
    (project / "marked.json").write_text(json.dumps(c))
    assert _splice(project, "marked.json", tickets) == 1
    err = capsys.readouterr().err
    assert "the charter's `amendments[0].change`" in err, err
    assert not (project / "out.md").exists() and (project / "body.md").read_text() == body
    assert _splice(project) == 0, capsys.readouterr().err
    assert state.get((project / "out.md").read_text()) == _state()


def test_every_place_holding_a_marker_is_named(project, capsys):
    c, _, _, _ = _marked("stop_run_on", f"a {END} here")
    c["accepted_gaps"] = [f"and {state.MARKERS[0]} there"]
    (project / "marked.json").write_text(json.dumps(c))
    (project / "estimate.json").write_text(json.dumps(_estimate(basis=f"{BEGIN}")))
    assert _splice(project, "marked.json", f"13:{END}") == 1
    err = capsys.readouterr().err
    for name in ("stop_run_on[0]", "accepted_gaps[0]", "#13", "basis"):
        assert name in err, err
    assert not (project / "out.md").exists()


def test_a_marker_in_text_the_page_never_shows_is_not_refused(project, capsys):
    # The estimate's other fields aren't copied onto the page: the body stays sound, so splice writes it.
    (project / "estimate.json").write_text(json.dumps(_estimate(note=f"{END}")))
    assert _splice(project) == 0, capsys.readouterr().err
    out = (project / "out.md").read_text()
    assert charter.section_problem(out) is None and state.get(out) == _state()


def test_the_splice_alone_names_the_places_a_marker_can_come_from():
    # Without the texts it came from, the refusal still says plainly where to look.
    body = f"# Run\n\n{BEGIN}\nold\n{END}\n"
    with pytest.raises(charter.SpliceError) as e:
        charter.splice(body, f"## Run charter\n- {state.MARKERS[1]}")
    msg = str(e.value)
    assert "the charter's text, a `--tickets` area or the `--estimate`" in msg, msg
    assert all(m in msg for m in MARKS), msg


def test_estimate_warnings_nested_deep_splice_as_on_the_base(project, capsys):
    # The page shows only the warnings that are text, so a list nested deep inside `warnings`
    # (here around a marker the page never shows) is never read, and the splice writes the body.
    depth = next(d for d in (5000, 3000, 2000, 1500, 1200, 1000, 900, 800, 700, 600) if _parses(d))
    deep = "[" * depth + f'"{END}"' + "]" * depth
    est = json.dumps(_estimate(warnings=["one ticket has no area", "DEEP"])).replace('"DEEP"', deep)
    (project / "estimate.json").write_text(est)
    assert _splice(project) == 0, capsys.readouterr().err
    out = (project / "out.md").read_text()
    assert "one ticket has no area" in out
    assert charter.section_problem(out) is None and state.get(out) == _state()


def _parses(depth):
    try:
        json.loads("[" * depth + "]" * depth)
    except RecursionError:
        return False
    return True


def test_the_page_and_the_refusal_read_the_estimate_through_one_helper(monkeypatch):
    # One reading of the estimate's shown texts: the page's lines and the names the refusal
    # gives both come from `_estimate_texts`, so the two never read it differently.
    est = _estimate(warnings=["one ticket has no area", 7, "two share a file"])
    assert charter._estimate_texts(est) == [
        ("line", "about 6 hours"), ("basis", "from 4 earlier runs"),
        ("warnings[0]", "one ticket has no area"), ("warnings[2]", "two share a file"),
    ]
    assert charter._estimate_texts(None) == [] and charter._estimate_texts({"line": 3}) == []
    texts = [("line", "L"), ("basis", "B"), ("warnings[4]", "W")]
    monkeypatch.setattr(charter, "_estimate_texts", lambda e: texts)
    assert charter._estimate_lines({}) == ["- **Estimate:** L; B.", "  - W"]
    assert charter.page_texts({}, None, {}) == [
        ("the `--estimate`'s `line`", "L"), ("the `--estimate`'s `basis`", "B"), ("the `--estimate`'s `warnings[4]`", "W"),
    ]
    # Without a line or a basis that is text, it is still not an estimate.
    monkeypatch.setattr(charter, "_estimate_texts", lambda e: [("line", "L")])
    with pytest.raises(ValueError):
        charter._estimate_lines({})
