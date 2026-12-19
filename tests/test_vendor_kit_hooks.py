"""Vendoring keeps a project's own hooks, checks the guard's hook entry in
full, and needs no `git` (#333). Through `workflow vendor …` (`cli.main`), in a
temporary project."""

import json
import os
import shutil

import pytest
from test_vendor_evidence import kit, mattpocock, proj  # noqa: F401  (fixtures)

from workflow import cli, vendor

SETTINGS = ".claude/settings.json"
CLI_PATH = f'"$CLAUDE_PROJECT_DIR/{vendor.HOOK_TAG}"'
# A project's own hooks that call the kit's CLI after their own step.
OWN_STOP = f"./scripts/notify.sh && python3 {CLI_PATH} status"
OWN_PRE = f'F={CLI_PATH}; ./lint.sh && python3 -B "$F" status'
OWN_PROMPT = f"python3 {CLI_PATH} status --json > /dev/null; exit 0"
# A project's own hooks that run a kit hook's call among steps of their own:
# none is a command a kit version wrote, so each is the project's.
OWN_AROUND = [
    ("Notification", f'F={CLI_PATH}; ./scripts/pre.sh; python3 "$F" hook context'),
    ("Stop", f'F={CLI_PATH}; python3 -B "$F" hook gate; ./scripts/notify.sh'),
    ("Stop", f"""F={CLI_PATH}; echo 'run "$F" hook gate by hand'"""),
    ("Stop", f'F={CLI_PATH}; python3 "$F" status # "$F" hook gate'),
    ("SubagentStop", f'F={CLI_PATH}; python3 -B "$F" hook repair || echo failed >> log.txt'),
]


def _vendor(*args, project) -> int:
    return cli.main(["vendor", *args, "--project", str(project)])


def _settings(project) -> dict:
    return json.loads((project / SETTINGS).read_text())


def _write_settings(project, settings: dict) -> None:
    (project / SETTINGS).write_text(json.dumps(settings, indent=2))


def _commands(settings: dict, event: str) -> list[str]:
    return [h["command"] for e in settings["hooks"].get(event, []) for h in e["hooks"]]


def _kit_entries(settings: dict) -> dict:
    return {
        ev: [e for e in entries if any(vendor._is_kit_hook(h) for h in e["hooks"])]
        for ev, entries in settings["hooks"].items()
        if any(vendor._is_kit_hook(h) for e in entries for h in e["hooks"])
    }


# ---------- a project hook that calls the kit's CLI survives `vendor update` ----------


def test_update_keeps_a_project_hook_that_calls_the_kits_cli(mattpocock, kit, proj):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    s["hooks"]["Stop"].append({"hooks": [{"type": "command", "command": OWN_STOP}]})
    s["hooks"]["PreToolUse"].insert(0, {"matcher": "Bash", "hooks": [{"type": "command", "command": OWN_PRE}]})
    # One in the same entry as a kit hook: only the kit's is taken out of it.
    s["hooks"]["UserPromptSubmit"][0]["hooks"].append({"type": "command", "command": OWN_PROMPT})
    _write_settings(proj, s)

    assert _vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    after = _settings(proj)
    assert _commands(after, "Stop").count(OWN_STOP) == 1
    assert _commands(after, "PreToolUse").count(OWN_PRE) == 1
    assert _commands(after, "UserPromptSubmit").count(OWN_PROMPT) == 1
    # The kit's own entries are replaced, once each, as this kit writes them.
    assert _kit_entries(after) == vendor.KIT_HOOKS
    assert {"matcher": "Bash", "hooks": [{"type": "command", "command": OWN_PRE}]} in after["hooks"]["PreToolUse"]
    assert _vendor("verify", project=proj) == 0


def test_update_replaces_the_kits_earlier_hook_commands(mattpocock, kit, proj):
    """Commands earlier kit versions wrote are still the kit's: replaced, never kept beside the new ones."""
    old_guard = f'python3 {CLI_PATH} hook guard'
    old_gate = f'F={CLI_PATH}; [ -f "$F" ] || exit 0; python3 "$F" hook gate'
    old_context = f'F={CLI_PATH}; if [ -f "$F" ]; then exec python3 -B "$F" hook context; fi; exit 0'
    old_repair = f'F={CLI_PATH}; if [ -f "$F" ]; then exec python3 -B "$F" hook repair; fi; exit 0'
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    _write_settings(
        proj,
        {
            "hooks": {
                "PreToolUse": [{"matcher": "Bash|Edit", "hooks": [{"type": "command", "command": old_guard, "timeout": 15}]}],
                "Stop": [{"hooks": [{"type": "command", "command": old_gate, "timeout": 15}, {"type": "command", "command": OWN_STOP}]}],
                "UserPromptSubmit": [{"hooks": [{"type": "command", "command": old_context, "timeout": 10}]}],
                "SessionStart": [{"matcher": "startup|resume", "hooks": [{"type": "command", "command": old_repair, "timeout": 300}]}],
            }
        },
    )
    assert _vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    after = _settings(proj)
    assert _kit_entries(after) == vendor.KIT_HOOKS
    assert after["hooks"]["Stop"][0] == {"hooks": [{"type": "command", "command": OWN_STOP}]}
    for old in (old_guard, old_gate, old_context, old_repair):
        assert all(old not in _commands(after, ev) for ev in after["hooks"])


@pytest.mark.parametrize("event, own", OWN_AROUND)
def test_update_keeps_a_project_hook_that_runs_a_kit_hook_among_its_own_steps(mattpocock, kit, proj, event, own):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    s["hooks"].setdefault(event, []).append({"hooks": [{"type": "command", "command": own}]})
    _write_settings(proj, s)
    assert _vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    after = _settings(proj)
    assert _commands(after, event).count(own) == 1
    assert _kit_entries(after) == vendor.KIT_HOOKS


@pytest.mark.parametrize("own", [OWN_STOP, OWN_PRE, OWN_PROMPT, f"echo {vendor.HOOK_TAG}", *(c for _, c in OWN_AROUND)])
def test_a_command_that_only_mentions_the_cli_is_the_projects(own):
    assert not vendor._is_kit_hook({"type": "command", "command": own})


@pytest.mark.parametrize("sub", ["guard", "gate", "context", "repair"])
def test_the_kits_own_commands_are_the_kits(sub):
    # A change to hook_command adds its new commands to vendor.KIT_COMMANDS.
    assert vendor._is_kit_hook({"type": "command", "command": vendor.hook_command(sub)})
    assert vendor._is_kit_hook({"type": "command", "command": f"python3 {CLI_PATH} hook {sub}"})


def test_update_replaces_a_kit_hook_this_version_doesnt_write(mattpocock, kit, proj):
    """A kit hook of a name this version doesn't write is still the kit's: update takes it out."""
    stale = f"python3 {CLI_PATH} hook old"
    assert vendor._is_kit_hook({"type": "command", "command": stale})
    assert vendor._is_kit_hook({"type": "command", "command": vendor.hook_command("old")})
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    s["hooks"]["PostToolUse"] = [{"hooks": [{"type": "command", "command": stale}]}]
    _write_settings(proj, s)
    assert _vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    after = _settings(proj)
    assert "PostToolUse" not in after["hooks"]
    assert _kit_entries(after) == vendor.KIT_HOOKS


def test_verify_doesnt_count_a_project_hook_that_calls_the_cli_as_the_guard(mattpocock, kit, proj, capsys):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    s["hooks"]["PreToolUse"] = [{"matcher": "Bash", "hooks": [{"type": "command", "command": OWN_PRE}]}]
    _write_settings(proj, s)
    capsys.readouterr()
    assert _vendor("verify", project=proj) == 1
    assert "the kit's hooks aren't all in .claude/settings.json" in capsys.readouterr().err


# ---------- `vendor verify` compares the guard's entry in full ----------


def _guard(settings: dict) -> dict:
    (entry,) = _kit_entries(settings)["PreToolUse"]
    (hook,) = entry["hooks"]
    return hook


@pytest.mark.parametrize(
    "change, words",
    [
        (lambda h: h.update(timeout=15), "timeout is 15 seconds (the kit writes 30)"),
        (lambda h: h.pop("timeout"), "has no timeout (the kit writes 30)"),
        (lambda h: h.update(onFailure="continue"), 'onFailure is "continue" (the kit writes "block")'),
        (lambda h: h.pop("onFailure"), 'has no onFailure (the kit writes "block")'),
        (lambda h: h.update(command=f"python3 {CLI_PATH} hook guard"), "command isn't the one this kit writes"),
        (lambda h: h.update(timeout="30"), 'timeout is "30" (the kit writes 30)'),
        (lambda h: h.update({"async": True}), 'it has "async", which the kit doesn\'t write'),
        (lambda h: h.pop("type"), 'it has no "type" (the kit writes "command")'),
        (lambda h: h.update(type="prompt"), 'its "type" is "prompt" (the kit writes "command")'),
    ],
)
def test_verify_reports_a_guard_entry_that_differs(mattpocock, kit, proj, capsys, change, words):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    change(_guard(s))
    _write_settings(proj, s)
    capsys.readouterr()
    assert _vendor("verify", project=proj) == 1
    out = capsys.readouterr()
    assert any(words in d for d in json.loads(out.out)["guard_differs"])
    assert "the guard's hook entry in .claude/settings.json differs from the kit's" in out.err
    assert words in out.err and "run `vendor update`" in out.err
    # `vendor update` writes it back as the kit does, and verify passes.
    assert _vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    capsys.readouterr()
    assert _vendor("verify", project=proj) == 0
    assert json.loads(capsys.readouterr().out)["guard_differs"] == []


def test_verify_reports_a_guard_matcher_that_differs(mattpocock, kit, proj, capsys):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    _kit_entries(s)["PreToolUse"][0]["matcher"] = "Bash"
    _write_settings(proj, s)
    capsys.readouterr()
    assert _vendor("verify", project=proj) == 1
    assert 'matcher is "Bash"' in capsys.readouterr().err


def test_verify_passes_a_guard_that_matches(mattpocock, kit, proj, capsys):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    # The project's own hook beside the guard, in its entry, takes nothing from it.
    s = _settings(proj)
    _kit_entries(s)["PreToolUse"][0]["hooks"].append({"type": "command", "command": "mine.sh"})
    _write_settings(proj, s)
    capsys.readouterr()
    assert _vendor("verify", project=proj) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["hooks_ok"] and r["guard_differs"] == []


def test_verify_reports_a_weaker_second_guard(mattpocock, kit, proj, capsys):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    weak = json.loads(json.dumps(vendor.KIT_HOOKS["PreToolUse"][0]))
    del weak["hooks"][0]["onFailure"]
    s["hooks"]["PreToolUse"].append(weak)
    _write_settings(proj, s)
    capsys.readouterr()
    assert _vendor("verify", project=proj) == 1
    assert 'has no onFailure (the kit writes "block")' in capsys.readouterr().err


def test_verify_reports_on_an_entry_whose_hooks_isnt_a_list(mattpocock, kit, proj, capsys):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    s["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": 5})
    _write_settings(proj, s)
    capsys.readouterr()
    assert _vendor("verify", project=proj) == 0
    out = capsys.readouterr()
    assert "Traceback" not in out.err
    assert json.loads(out.out)["guard_differs"] == []


def test_verify_words_a_value_from_the_settings_escaped(mattpocock, kit, proj, capsys):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    _guard(s)["onFailure"] = "\x1b[2Jblock"
    _write_settings(proj, s)
    capsys.readouterr()
    assert _vendor("verify", project=proj) == 1
    err = capsys.readouterr().err
    assert "\x1b" not in err and '"\\u001b[2Jblock"' in err


# ---------- `vendor install` without `git` ----------


@pytest.fixture
def no_git(tmp_path, monkeypatch):
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))


def test_install_without_git_records_the_commit_as_unknown(kit, proj, capsys, no_git):
    assert _vendor("install", "--kit", str(kit), "--no-mattpocock", project=proj) == 0
    out = capsys.readouterr()
    assert "Traceback" not in out.err
    lock = json.loads((proj / vendor.LOCK).read_text())
    assert lock["kit_sha"] is None
    assert _vendor("update", "--kit", str(kit), "--no-mattpocock", project=proj) == 0
    assert _vendor("verify", project=proj) == 0


@pytest.fixture
def hung_git(tmp_path, monkeypatch):
    """A `git` first on the PATH that never answers, and a short wait for it."""
    stub = tmp_path / "hung-bin"
    stub.mkdir()
    (stub / "git").write_text("#!/bin/sh\nexec sleep 30\n")
    (stub / "git").chmod(0o755)
    monkeypatch.setenv("PATH", f"{stub}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setattr(vendor, "GIT_TIMEOUT", 0.2)


def test_install_with_a_hung_git_records_the_commit_as_unknown(kit, proj, capsys, hung_git):
    assert _vendor("install", "--kit", str(kit), "--no-mattpocock", project=proj) == 0
    assert "Traceback" not in capsys.readouterr().err
    assert json.loads((proj / vendor.LOCK).read_text())["kit_sha"] is None


def test_install_without_git_with_mattpocock_warns_in_one_line(mattpocock, kit, proj, capsys, no_git):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    err = capsys.readouterr().err
    assert "Traceback" not in err
    (line,) = [l for l in err.splitlines() if "mattpocock checkout" in l]
    assert "git isn't on the PATH" in line
    assert json.loads((proj / vendor.LOCK).read_text())["mattpocock_sha"] is None


def _pin_warning(err: str) -> str:
    (line,) = [l for l in err.splitlines() if "mattpocock checkout" in l]
    return line


def test_a_hung_git_with_mattpocock_says_git_didnt_answer(mattpocock, kit, proj, capsys, hung_git):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    line = _pin_warning(capsys.readouterr().err)
    assert "git didn't answer within 0.2 seconds" in line
    assert "not a git checkout" not in line and "isn't on the PATH" not in line


def test_a_mattpocock_folder_that_isnt_a_checkout_says_so(mattpocock, kit, proj, capsys):
    shutil.rmtree(mattpocock / ".git")
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    line = _pin_warning(capsys.readouterr().err)
    assert "not a git checkout" in line
    assert "didn't answer" not in line and "isn't on the PATH" not in line
