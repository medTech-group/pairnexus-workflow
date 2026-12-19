"""#870: a security problem in terminal output. Its details stay with the owner.

Seam: the command through `cli.main`."""

import json

import pytest

from test_vendor_evidence import kit, mattpocock, proj  # noqa: F401  (fixtures)

from workflow import cli, vendor

ESC, CR, NL = chr(0x1B), chr(0x0D), chr(0x0A)
ODD = f"run{ESC}[2K{CR}warning: forged{NL}NEXT.sh"
ODD_SHOWN = "run\\u001b[2K\\rwarning: forged\\nNEXT.sh"


def _hook(command):
    return {"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": command}]}]}}


def _run(capsys, *argv):
    capsys.readouterr()
    code = cli.main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


def _lines(err):
    lines = err.split(NL)
    assert lines[-1] == "", repr(err)  # ends with one newline
    return lines[:-1]


def _install(capsys, kit, proj, mattpocock, *more, action="install"):
    return _run(capsys, "vendor", action, "--kit", str(kit), "--project", str(proj), "--mattpocock", str(mattpocock), *more)


@pytest.mark.parametrize("rel", [vendor.SETTINGS, vendor.SETTINGS_LOCAL])
@pytest.mark.parametrize("action", ["install", "update"])
def test_a_hook_command_in_a_warning_stays_on_one_line(capsys, mattpocock, kit, proj, rel, action):
    if action == "update":
        vendor.install(kit, proj, mattpocock)
    (proj / rel).write_text(json.dumps(_hook(ODD)))
    code, out, err = _install(capsys, kit, proj, mattpocock, action=action)
    assert code == 0, err
    assert ESC not in err and CR not in err
    lines = _lines(err)
    warned = json.loads(out)["warnings"]
    assert len(lines) == len(warned), lines  # no extra line from the command
    assert all(ln.startswith("warning: ") and ln.isprintable() for ln in lines), lines
    said = [ln for ln in lines if "UserPromptSubmit" in ln]
    assert len(said) == 1 and f"{ODD_SHOWN} (in {rel})" in said[0], said


def test_an_ordinary_warning_reads_as_before(capsys, mattpocock, kit, proj):
    (proj / vendor.SETTINGS).write_text(json.dumps(_hook(".claude/hooks/flow-context.sh")))
    code, out, err = _install(capsys, kit, proj, mattpocock)
    assert code == 0, err
    assert _lines(err) == [f"warning: {w}" for w in json.loads(out)["warnings"]]
    assert "warning: the project's settings already have a UserPromptSubmit hook, .claude/hooks/flow-context.sh (in .claude/settings.json): " in err


def test_strict_pin_refuses_with_the_command_escaped(capsys, mattpocock, kit, proj):
    (proj / vendor.SETTINGS_LOCAL).write_text(json.dumps(_hook(ODD)))
    code, out, err = _install(capsys, kit, proj, mattpocock, "--strict-pin")
    assert code == 1 and not out
    assert ESC not in err and CR not in err
    lines = _lines(err)
    assert len(lines) == 1 and lines[0].startswith("workflow: ") and ODD_SHOWN in lines[0], lines
    assert "drop --strict-pin" in lines[0]


def test_verify_shows_the_locks_paths_escaped(capsys, mattpocock, kit, proj):
    vendor.install(kit, proj, mattpocock)
    lock_file = proj / ".claude/workflow/lock.json"
    lock = json.loads(lock_file.read_text())
    lock["files"][ODD] = "0" * 64
    lock["conflicts"] = {ODD: "0" * 64}
    lock_file.write_text(json.dumps(lock))
    code, out, err = _run(capsys, "vendor", "verify", "--project", str(proj))
    assert code == 1
    assert ESC not in err and CR not in err
    lines = _lines(err)
    assert len(lines) == 2 and all(ln.startswith("workflow vendor verify: ") and ln.isprintable() for ln in lines), lines
    assert f"missing: {ODD_SHOWN}" in lines[0] and ODD_SHOWN in lines[1]


def _refused(capsys, *argv):
    code, out, err = _run(capsys, *argv)
    assert code == 1 and not out, err
    assert ESC not in err and CR not in err
    lines = _lines(err)
    assert lines[0].startswith("workflow: ") and all(ln.isprintable() for ln in lines), lines
    return lines


def test_a_settings_hook_event_in_a_refusal_stays_on_one_line(capsys, kit, proj):
    (proj / vendor.SETTINGS).write_text(json.dumps({"hooks": {ODD: "not a list"}}))
    lines = _refused(capsys, "vendor", "install", "--kit", str(kit), "--project", str(proj), "--no-mattpocock")
    assert lines == [f"workflow: .claude/settings.json: hooks.{ODD_SHOWN} must be a list of entries"]


def test_the_locks_mattpocock_commit_in_a_refusal_stays_on_one_line(capsys, mattpocock, kit, proj):
    vendor.install(kit, proj, mattpocock)
    lock_file = proj / vendor.LOCK
    lock = json.loads(lock_file.read_text())
    lock["mattpocock_sha"] = ODD
    lock_file.write_text(json.dumps(lock))
    lines = _refused(capsys, "vendor", "update", "--kit", str(kit), "--project", str(proj))
    assert len(lines) == 1 and f"the lock records Matt Pocock's skills (at {ODD_SHOWN}); " in lines[0], lines


def test_a_mattpocock_skill_path_in_a_refusal_stays_on_one_line(capsys, mattpocock, kit, proj):
    (mattpocock / "skills" / ODD).mkdir()
    (mattpocock / ".claude-plugin/plugin.json").write_text(json.dumps({"skills": ["./skills/" + ODD]}))
    lines = _refused(capsys, "vendor", "install", "--kit", str(kit), "--project", str(proj), "--mattpocock", str(mattpocock))
    assert lines == [f"workflow: mattpocock skill ./skills/{ODD_SHOWN} has no SKILL.md"]


def test_a_clash_refusal_keeps_its_own_lines_with_each_name_escaped(capsys, mattpocock, kit, proj):
    (mattpocock / "skills" / ODD).mkdir()
    (mattpocock / "skills" / ODD / "SKILL.md").write_text("odd")
    (mattpocock / ".claude-plugin/plugin.json").write_text(json.dumps({"skills": ["./skills/" + ODD]}))
    (proj / ".claude/skills" / ODD).mkdir(parents=True)
    (proj / ".claude/skills" / ODD / "SKILL.md").write_text("the project's own")
    lines = _refused(capsys, "vendor", "install", "--kit", str(kit), "--project", str(proj), "--mattpocock", str(mattpocock))
    assert lines == [
        "workflow: nothing was written: these are already in the project and aren't the kit's:",
        f"- a skill of the same name already exists in .claude/skills/{ODD_SHOWN}/: rename the project's skill "
        f"directory, or pass --adopt to replace it (.claude/skills/{ODD_SHOWN}/SKILL.md)",
    ]


def test_a_path_given_to_resolve_in_a_refusal_stays_on_one_line(capsys, mattpocock, kit, proj):
    vendor.install(kit, proj, mattpocock)
    lines = _refused(capsys, "vendor", "resolve", ODD, "--project", str(proj))
    assert lines == [f"workflow: {ODD_SHOWN} isn't one of the kit's files in the lock"]


def test_ordinary_refusals_read_as_before(capsys, mattpocock, kit, proj):
    (proj / vendor.SETTINGS).write_text(json.dumps({"hooks": {"PreToolUse": "not a list"}}))
    lines = _refused(capsys, "vendor", "install", "--kit", str(kit), "--project", str(proj), "--no-mattpocock")
    assert lines == ["workflow: .claude/settings.json: hooks.PreToolUse must be a list of entries"]
    (proj / vendor.SETTINGS).unlink()
    (proj / ".claude/skills/tdd").mkdir(parents=True)
    (proj / ".claude/skills/tdd/SKILL.md").write_text("the project's own tdd")
    (proj / ".claude/agents").mkdir()
    (proj / ".claude/agents/correctness-reviewer.md").write_text("mine")
    lines = _refused(capsys, "vendor", "install", "--kit", str(kit), "--project", str(proj), "--mattpocock", str(mattpocock))
    assert lines == [
        "workflow: nothing was written: these are already in the project and aren't the kit's:",
        "- a skill of the same name already exists in .claude/skills/tdd/: rename the project's skill "
        "directory, or pass --adopt to replace it (.claude/skills/tdd/SKILL.md)",
        "- .claude/agents/correctness-reviewer.md already exists and isn't the kit's: rename or move the "
        "project's file, or pass --adopt to replace it",
    ]
