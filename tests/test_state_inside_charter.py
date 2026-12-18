"""#1046: a tracking issue's body whose state block sits inside the charter
section is refused by `workflow charter splice` and `workflow state put`
alike, through the shared `charter.section_problem`, since splicing the
charter replaces everything between its markers and would drop the run's state.
Seam: `workflow charter splice` / `workflow state put` through `cli.main`."""

import json

import pytest

from workflow import charter, cli, state

BEGIN = charter.SECTION_BEGIN
END = charter.SECTION_END


def _charter():
    c = charter.defaults(["deploy staging"])
    c["limits"]["ends_at"] = "2099-10-13T03:30:00Z"
    return c


def _state():
    s = state.empty(_charter())
    s["run_id"] = "2026-12-18-r1"
    return s


def _block():
    """The state block as `state put` writes it."""
    return state.put("", _state()).strip()


def _bodies():
    block = _block()
    sb, se = state.BEGIN, state.END
    return {
        # After an owner's hand edit: the whole block between the charter markers.
        "inside": f"# Run: r1\n\n{BEGIN}\n## Run charter\n\n{block}\n{END}\n",
        "inside-first": f"# Run: r1\n\n{BEGIN}\n{block}\n## Run charter\n{END}\n",
        # Half in, half out: the splice would cut it in two.
        "begins-inside": f"# Run: r1\n\n{BEGIN}\n## Run charter\n{block.split(se)[0]}{END}\n{se}\n",
        "ends-inside": f"# Run: r1\n\n{block.split(se)[0]}{BEGIN}\n## Run charter\n{se}\n{END}\n",
    } | {"begin-marker-only": f"# Run\n\n{BEGIN}\n{sb}\n{END}\n", "end-marker-only": f"# Run\n\n{BEGIN}\n{se}\n{END}\n"}


INSIDE = sorted(_bodies())


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    (tmp_path / "s.json").write_text(json.dumps(_state()))
    (tmp_path / "charter.json").write_text(json.dumps(_charter()))
    return tmp_path


def _splice(project, body, *extra):
    (project / "body.md").write_text(body)
    return cli.main(["charter", "splice", "--body", "body.md", "--charter", "charter.json", "--out", "out.md", *extra])


def _put(project, body):
    (project / "body.md").write_text(body)
    return cli.main(["state", "put", "--body", "body.md", "--state", "s.json", "--out", "out.md"])


# ---------- refused ----------


@pytest.mark.parametrize("name", INSIDE)
def test_charter_splice_refuses_a_state_block_inside_the_charter_section(project, capsys, name):
    assert _splice(project, _bodies()[name]) == 1
    err = capsys.readouterr().err
    assert err.startswith("workflow charter splice: "), err
    assert "state block" in err and "inside the charter section" in err, err
    assert not (project / "out.md").exists()


@pytest.mark.parametrize("name", ["inside", "inside-first"])
def test_state_put_refuses_a_state_block_inside_the_charter_section(project, capsys, name):
    assert _put(project, _bodies()[name]) == 1
    err = capsys.readouterr().err
    assert err.startswith("workflow state: refusing to write the state."), err
    assert "state block" in err and "inside the charter section" in err, err
    assert not (project / "out.md").exists()


def test_a_refused_splice_leaves_an_existing_out_file_as_it_was(project, capsys):
    (project / "out.md").write_text("as it was\n")
    assert _splice(project, _bodies()["inside"]) == 1
    assert (project / "out.md").read_text() == "as it was\n"


def test_a_refused_splice_over_its_own_body_leaves_the_state_in_it(project, capsys):
    # The kick-off splices with --out the body file itself: refused, the file and its state stay.
    body = _bodies()["inside"]
    (project / "body.md").write_text(body)
    args = ["charter", "splice", "--body", "body.md", "--charter", "charter.json", "--out", "body.md"]
    assert cli.main(args) == 1
    assert (project / "body.md").read_text() == body
    assert state.get(body) == _state()


def test_a_refused_splice_prints_nothing_without_out(project, capsys):
    (project / "body.md").write_text(_bodies()["inside"])
    assert cli.main(["charter", "splice", "--body", "body.md", "--charter", "charter.json"]) == 1
    assert capsys.readouterr().out == ""


def test_splice_and_state_put_refuse_it_in_the_same_words(project, capsys):
    # One check, shared: `section_problem`'s words, in both refusals.
    body = _bodies()["inside"]
    problem = charter.section_problem(body)
    assert problem and "inside the charter section" in problem
    with pytest.raises(charter.SpliceError) as e:
        charter.splice(body, "## Run charter")
    assert str(e.value) == problem
    assert _put(project, body) == 1
    assert problem in capsys.readouterr().err
    assert _splice(project, body) == 1
    assert problem in capsys.readouterr().err


def test_the_refusal_says_how_to_put_it_right(project, capsys):
    assert _splice(project, _bodies()["inside"]) == 1
    err = capsys.readouterr().err
    assert END in err and "workflow-state" in err, err


# ---------- written as before ----------


@pytest.mark.parametrize("where", ["below", "above"])
def test_a_state_block_outside_the_section_is_spliced_and_kept(project, capsys, where):
    block = _block()
    section = f"{BEGIN}\n## Old charter\n{END}"
    body = f"# Run: r1\n\n{section}\n\n{block}\n" if where == "below" else f"# Run: r1\n\n{block}\n\n{section}\n"
    assert _splice(project, body) == 0, capsys.readouterr().err
    new = (project / "out.md").read_text()
    assert "Old charter" not in new and state.get(new) == _state()
    assert charter.section_problem(new) is None


@pytest.mark.parametrize("where", ["below", "above"])
def test_state_put_writes_a_state_block_outside_the_section_as_before(project, capsys, where):
    block = _block()
    section = f"{BEGIN}\n## Run charter\n{END}"
    body = f"# Run: r1\n\n{section}\n\n{block}\n" if where == "below" else f"# Run: r1\n\n{block}\n\n{section}\n"
    assert _put(project, body) == 0, capsys.readouterr().err
    new = (project / "out.md").read_text()
    assert new == body and state.get(new) == _state()


def test_state_put_then_splice_on_the_template_keeps_the_state(project, capsys):
    # The kick-off's order: the template, the state put, then the charter spliced in again.
    from conftest import KIT

    (project / "body.md").write_text((KIT / "templates/tracking-issue.md").read_text())
    args = ["state", "put", "--body", "body.md", "--state", "s.json", "--out", "body.md"]
    assert cli.main(args) == 0, capsys.readouterr().err
    assert _splice(project, (project / "body.md").read_text()) == 0, capsys.readouterr().err
    assert state.get((project / "out.md").read_text()) == _state()


# ---------- a marker in the charter's own text ----------

MARKS = [*state.MARKERS, BEGIN, END]


def _with_mark(mark, field):
    """A valid charter whose own text, copied onto the one page as written, holds `mark`."""
    c = _charter()
    text = f"move the block below {mark}"
    if field == "amendment":
        c["amendments"] = [{"at": "2026-12-18T11:00:00Z", "by": "owner", "change": text, "source": "comment"}]
    elif field == "approval":
        c["approved"] = {"by": "owner", "at": "2026-12-18T11:00:00Z", "source": text}
    else:
        c["accepted_gaps"] = [text]
    assert charter.validate(c) == [], charter.validate(c)
    return c


def _template_with_state(project, capsys):
    from conftest import KIT

    (project / "body.md").write_text((KIT / "templates/tracking-issue.md").read_text())
    args = ["state", "put", "--body", "body.md", "--state", "s.json", "--out", "body.md"]
    assert cli.main(args) == 0, capsys.readouterr().err
    capsys.readouterr()
    return (project / "body.md").read_text()


@pytest.mark.parametrize("field", ["amendment", "approval", "gaps"])
@pytest.mark.parametrize("mark", MARKS)
def test_splice_refuses_a_charter_whose_text_holds_a_marker(project, capsys, mark, field):
    # Splice never writes a body its own check would then refuse: the run's state stays mendable.
    body = _template_with_state(project, capsys)
    (project / "marked.json").write_text(json.dumps(_with_mark(mark, field)))
    args = ["charter", "splice", "--body", "body.md", "--charter", "marked.json", "--out", "out.md"]
    assert cli.main(args) == 1
    err = capsys.readouterr().err
    assert err.startswith("workflow charter splice: ") and "the charter's text" in err, err
    assert not (project / "out.md").exists()
    assert (project / "body.md").read_text() == body
    assert _splice(project, body) == 0, capsys.readouterr().err
    assert state.get((project / "out.md").read_text()) == _state()
