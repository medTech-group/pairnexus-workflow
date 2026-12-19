"""#324: `workflow state put` refuses a body without the charter section, and
`state init` and `state put` record the run's issue for the guard (#325).
Seam: `workflow state put` / `state init` through `cli.main`."""

import json
import os
import re
import subprocess
import threading

import pytest

from conftest import KIT
from workflow import charter, cli, state, vendor

BEGIN = charter.SECTION_BEGIN
END = charter.SECTION_END
GOOD = f"# Run: r1\n\n{BEGIN}\n## Run charter\n\n- **Scope:** every ready ticket.\n{END}\n\n<!-- workflow:agent -->\n"


def _charter():
    c = charter.defaults(["deploy staging"])
    c["limits"]["ends_at"] = "2099-10-13T03:30:00Z"
    return c


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    (tmp_path / "s.json").write_text(json.dumps(state.empty(_charter())))
    return tmp_path


def _put(project, body, *extra):
    (project / "body.md").write_text(body)
    return cli.main(["state", "put", "--body", "body.md", "--state", "s.json", "--out", "out.md", *extra])


def _record(project):
    return project / ".workflow/run/issue"


# ---------- the charter section ----------


@pytest.mark.parametrize(
    "body",
    [
        "# Run\n",  # no section at all
        f"# Run\n\n{BEGIN}\n## Run charter\n",  # a begin without an end
        f"# Run\n\n## Run charter\n{END}\n",  # an end without a begin
        f"# Run\n\n{END}\n## Run charter\n{BEGIN}\n",  # out of order
        f"# Run\n\n{BEGIN}\n{BEGIN}\n## Run charter\n{END}\n",  # a doubled begin
        f"# Run\n\n{BEGIN}\n## Run charter\n{END}\n{END}\n",  # a doubled end
        GOOD + GOOD,  # two sections
    ],
    ids=["none", "begin-only", "end-only", "out-of-order", "two-begins", "two-ends", "two-sections"],
)
def test_state_put_refuses_a_body_without_its_charter_section(project, capsys, body):
    assert _put(project, body) == 1
    err = capsys.readouterr().err
    assert err.startswith("workflow state: refusing to write the state."), err
    assert BEGIN in err and END in err, err
    assert not (project / "out.md").exists()


def test_state_put_leaves_an_existing_out_file_as_it_was(project, capsys):
    (project / "out.md").write_text("as it was\n")
    assert _put(project, "# Run\n") == 1
    assert (project / "out.md").read_text() == "as it was\n"


def test_state_put_refuses_before_it_prints_without_out(project, capsys):
    (project / "body.md").write_text("# Run\n")
    assert cli.main(["state", "put", "--body", "body.md", "--state", "s.json"]) == 1
    assert capsys.readouterr().out == ""


def test_state_put_writes_a_well_formed_body_as_before(project, capsys):
    assert _put(project, GOOD) == 0, capsys.readouterr().err
    new = (project / "out.md").read_text()
    assert state.get(new) == state.empty(_charter())
    assert new.startswith(GOOD.rstrip())
    # Written again over its own output, the section and the state stay one each.
    (project / "body.md").write_text(new)
    assert cli.main(["state", "put", "--body", "body.md", "--state", "s.json", "--out", "out.md"]) == 0
    again = (project / "out.md").read_text()
    assert again == new and again.count(BEGIN) == 1 and again.count(state.BEGIN) == 1


def test_charter_splice_and_state_put_refuse_the_same_bodies(project, capsys):
    # One check, shared: what `charter splice` refuses, `state put` refuses.
    for body in ("# Run\n", f"{END}\n{BEGIN}\n"):
        with pytest.raises(charter.SpliceError) as e:
            charter.splice(body, "## Run charter")
        assert _put(project, body) == 1
        assert str(e.value) in capsys.readouterr().err


# ---------- the run's issue ----------


def test_state_put_records_the_runs_issue(project, capsys):
    assert _put(project, GOOD, "--issue", "1037") == 0, capsys.readouterr().err
    assert _record(project).read_text() == "1037\n"
    assert state.recorded_issue(project) == 1037


def test_state_put_records_nothing_without_issue(project, capsys):
    assert _put(project, GOOD) == 0
    assert not _record(project).exists() and state.recorded_issue(project) is None


def test_the_same_number_again_is_a_no_op_and_another_replaces_it(project, capsys):
    assert _put(project, GOOD, "--issue", "1037") == 0
    f = _record(project)
    os.utime(f, ns=(1_000_000_000, 1_000_000_000))
    assert _put(project, GOOD, "--issue", "1037") == 0
    assert f.stat().st_mtime_ns == 1_000_000_000 and f.read_text() == "1037\n"
    assert _put(project, GOOD, "--issue", "1040") == 0
    assert f.read_text() == "1040\n" and state.recorded_issue(project) == 1040


def test_a_refused_body_records_no_issue(project, capsys):
    assert _put(project, "# Run\n", "--issue", "1037") == 1
    assert not _record(project).exists()


def test_a_refused_body_keeps_the_issue_recorded_before(project, capsys):
    assert _put(project, GOOD, "--issue", "1037") == 0
    assert _put(project, "# Run\n", "--issue", "1040") == 1
    assert state.recorded_issue(project) == 1037


@pytest.mark.parametrize("value", ["0", "-3", "abc", "1.5", "", " 12", "12 ", "+12", "012", "1e3", "#12", "9" * 19])
@pytest.mark.parametrize("action", ["put", "init"])
def test_an_issue_that_isnt_a_positive_whole_number_is_refused(project, capsys, value, action):
    (project / "body.md").write_text(GOOD)
    (project / "c.json").write_text(json.dumps(_approved()))
    args = (
        ["state", "put", "--body", "body.md", "--state", "s.json", "--out", "out.md"]
        if action == "put"
        else ["state", "init", "--charter", "c.json", "--run-id", "r1", "--read-through", "0"]
    )
    with pytest.raises(SystemExit) as e:
        cli.main([*args, f"--issue={value}"])
    assert e.value.code == 2
    err = capsys.readouterr().err
    assert "--issue" in err and "a whole number above 0" in err, err
    assert not _record(project).exists() and not (project / "out.md").exists()


# Each other action with what it needs, so `--issue` is the one thing wrong.
OTHER_ACTIONS = {
    "get": [],
    "patch": ["--patch", "p.json"],
    "drop": ["--ticket", "7", "--head", "a" * 40, "--answer", state.DROP_ANSWERS[0], "--out", "out.md"],
    "queue": ["--queue", "on", "--out", "out.md"],
    "join": ["--fetch", "--out", "out.md"],
    "joined": [],
}


@pytest.mark.parametrize("action", sorted(OTHER_ACTIONS))
def test_issue_is_refused_on_the_other_state_actions(project, capsys, action):
    (project / "body.md").write_text(GOOD)
    (project / "p.json").write_text("{}")
    with pytest.raises(SystemExit) as e:
        cli.main(["state", action, "--body", "body.md", *OTHER_ACTIONS[action], "--issue", "12"])
    assert e.value.code == 2
    assert "--issue is for state init and state put" in capsys.readouterr().err
    assert not _record(project).exists() and not (project / "out.md").exists()


def _approved():
    c = _charter()
    c["approved"] = {"by": "o", "at": "2026-10-11T10:00:00Z", "source": "go"}
    return c


def test_state_init_records_the_runs_issue(project, capsys):
    (project / "c.json").write_text(json.dumps(_approved()))
    assert cli.main(["state", "init", "--charter", "c.json", "--run-id", "r1", "--read-through", "0", "--issue", "1037"]) == 0
    out = capsys.readouterr()
    assert state.validate(json.loads(out.out)) == [], out.err
    assert state.recorded_issue(project) == 1037


def test_state_init_with_a_charter_that_isnt_ready_records_nothing(project, capsys):
    (project / "c.json").write_text(json.dumps(_charter()))  # not approved
    assert cli.main(["state", "init", "--charter", "c.json", "--run-id", "r1", "--issue", "1037"]) == 1
    assert not _record(project).exists()


@pytest.mark.parametrize("text", ["", "x\n", "0\n", "-4\n", "12 13\n", "1.5\n", "\xff"])
def test_a_record_that_isnt_a_number_reads_as_none(project, text):
    _record(project).parent.mkdir(parents=True)
    _record(project).write_bytes(text.encode("latin-1"))
    assert state.recorded_issue(project) is None


def test_a_record_that_is_a_folder_reads_as_none(project):
    _record(project).mkdir(parents=True)
    assert state.recorded_issue(project) is None


def test_a_record_that_is_a_pipe_reads_as_none_without_opening_it(project):
    # Read through the kit's shared file read, which never opens a pipe: opened, it would block.
    _record(project).parent.mkdir(parents=True)
    os.mkfifo(_record(project))
    got = []
    reader = threading.Thread(target=lambda: got.append(state.recorded_issue(project)), daemon=True)
    reader.start()
    reader.join(10)
    if reader.is_alive():  # blocked opening the pipe: release it, then fail
        os.close(os.open(_record(project), os.O_WRONLY | os.O_NONBLOCK))
        reader.join(10)
        pytest.fail("recorded_issue opened the pipe and blocked")
    assert got == [None]


def test_a_record_that_cant_be_written_is_refused_and_nothing_written(project, capsys):
    (project / ".workflow").mkdir()
    (project / ".workflow/run").write_text("a file where the folder goes")
    assert _put(project, GOOD, "--issue", "1037") == 1
    err = capsys.readouterr().err
    assert ".workflow/run/issue" in err and "Traceback" not in err, err
    assert not (project / "out.md").exists()


@pytest.mark.parametrize("shape", ["folder", "pipe"])
def test_a_record_that_isnt_a_file_is_refused_and_leaves_nothing_beside_it(project, capsys, shape):
    # Written through the kit's shared writer: a folder or a pipe at the path is refused, no temporary file left.
    run = _record(project).parent
    run.mkdir(parents=True)
    _record(project).mkdir() if shape == "folder" else os.mkfifo(_record(project))
    assert _put(project, GOOD, "--issue", "1037") == 1
    err = capsys.readouterr().err
    refusal = [line for line in err.splitlines() if "can't record the run's issue" in line]
    assert len(refusal) == 1 and ".workflow/run/issue" in refusal[0] and "Traceback" not in err, err
    assert [p.name for p in run.iterdir()] == ["issue"]
    assert not (project / "out.md").exists()


# ---------- git ignores the record ----------


def _ignored(repo, rel):
    return subprocess.run(["git", "check-ignore", "-q", rel], cwd=repo).returncode == 0


def test_the_kits_own_checkout_ignores_the_record():
    assert state.ISSUE_FILE == ".workflow/run/issue"
    assert _ignored(KIT, state.ISSUE_FILE)


def test_a_project_with_the_kits_ignore_line_ignores_the_record(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text(vendor.IGNORE_LINE + "\n")
    assert _ignored(tmp_path, state.ISSUE_FILE)


# ---------- the conductor skill ----------


def _flat(text):
    return re.sub(r"\s+", " ", text)


def _conductor():
    return _flat((KIT / "skills/conductor/SKILL.md").read_text(encoding="utf-8"))


def test_the_conductor_writes_the_body_only_from_the_out_file_with_issue():
    text = _conductor()
    step = text.split("- To write it:", 1)[1].split(" - ", 1)[0]
    assert "--out .workflow/run/body.md --issue <n>`" in step, step
    assert "update the issue with that file, the `--out` file `state put` wrote, never with a body typed into the tool call" in step, step
    assert "`.workflow/run/issue`" in step, step


def test_the_conductor_names_how_to_update_the_issue_from_the_out_file():
    # A session with `gh` sends the file itself; one with only the GitHub MCP tools has no way to
    # send a file, so it gives `issue_write` the file's text, never one of its own.
    text = _conductor()
    step = text.split("- To write it:", 1)[1].split(" - ", 1)[0]
    assert "`gh api -X PATCH repos/<repo>/issues/<n> -F body=@.workflow/run/body.md`" in step, step
    assert "or `issue_write` with that file's exact text" in step, step


def test_the_kick_off_records_the_tracking_issue_with_state_init():
    text = _conductor()
    assert (
        "WF state init --charter charter.json --run-id <id> --by-hand <n> --read-through <id of the newest comment on the "
        "tracking issue, or 0> [--queue <on|off>] --issue <the tracking issue's number>"
    ) in text
    assert "`--issue` records the number of the tracking issue step 7 created" in text


def _body_files(step):
    return re.findall(r"(\S*)body\.md", step)


def test_reading_writing_and_the_kick_off_use_one_body_file():
    # "To read it" saves the body "To write it" then puts the state into, and the kick-off's splices
    # work on that same file: never an older copy written over the body just re-read.
    text = _conductor()
    read = text.split("- To read it:", 1)[1].split(" - To write it:", 1)[0]
    write = text.split("- To write it:", 1)[1].split(" - ", 1)[0]
    created = text.split("7. Create the **tracking issue**", 1)[1].split(" 8. ", 1)[0]
    spliced = text.split("13. Write the state to the issue", 1)[1].split(" 14. ", 1)[0]
    assert "--jq .body > .workflow/run/body.md`" in read and "`WF state get --body .workflow/run/body.md`" in read, read
    for step in (read, write, created, spliced):
        files = _body_files(step)
        assert files and all(f.endswith(".workflow/run/") for f in files), step
