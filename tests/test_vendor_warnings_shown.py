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
