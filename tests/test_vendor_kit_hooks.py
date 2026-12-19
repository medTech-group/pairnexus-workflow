"""Vendoring checks the guard's hook entry in full and needs no `git` (#333).
Through `workflow vendor …` (`cli.main`), in a temporary project."""

import json
import os
import shutil

import pytest
from test_vendor_evidence import kit, mattpocock, proj  # noqa: F401  (fixtures)

from workflow import cli, vendor

SETTINGS = ".claude/settings.json"
CLI_PATH = f'"$CLAUDE_PROJECT_DIR/{vendor.HOOK_TAG}"'


def _vendor(*args, project) -> int:
    return cli.main(["vendor", *args, "--project", str(project)])


def _settings(project) -> dict:
    return json.loads((project / SETTINGS).read_text())


def _write_settings(project, settings: dict) -> None:
    (project / SETTINGS).write_text(json.dumps(settings, indent=2))


def _kit_entries(settings: dict) -> dict:
    return {
        ev: [e for e in entries if any(vendor._is_kit_hook(h) for h in e["hooks"])]
        for ev, entries in settings["hooks"].items()
        if any(vendor._is_kit_hook(h) for e in entries for h in e["hooks"])
    }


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
