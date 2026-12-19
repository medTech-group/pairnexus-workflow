"""`vendor update` tells the kit's hooks from a project's by the whole command
the kit writes (#1056, split out of #333): a project's own hook that calls the
kit's CLI survives, every command a kit version wrote stays the kit's whatever
its hook's name, and a hand-edited guard is written back, never left beside
the kit's. Through `workflow vendor …` (`cli.main`), in a temporary project."""

import json
import re
import shlex
import time
from pathlib import Path

import pytest
from changelog_notes import entry, released
from test_doctor import _line, _prof, _project
from test_vendor_evidence import kit, mattpocock, proj  # noqa: F401  (fixtures)

from workflow import architecture, cli, guard, vendor
from workflow.guard import matches

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ".claude/settings.json"
CLI = f"$CLAUDE_PROJECT_DIR/{vendor.HOOK_TAG}"
DIFFERS = "the guard's hook entry in .claude/settings.json differs from the kit's"
# Every hook command a kit version wrote, gathered from the kit's history by
# `fixtures/kit_hooks/gather.py`.
WRITTEN = json.loads((ROOT / "tests/fixtures/kit_hooks/commands.json").read_text(encoding="utf-8"))


def _vendor(*args, project) -> int:
    return cli.main(["vendor", *args, "--project", str(project)])


def _install(kit, mattpocock, proj):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0


def _update(kit, mattpocock, proj):
    assert _vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0


def _settings(project) -> dict:
    return json.loads((project / SETTINGS).read_text())


def _write_settings(project, settings: dict) -> None:
    (project / SETTINGS).write_text(json.dumps(settings, indent=2))


def _verify(proj, capsys) -> tuple[int, dict, str]:
    capsys.readouterr()
    code = _vendor("verify", project=proj)
    out = capsys.readouterr()
    return code, json.loads(out.out), out.err


def _hook(command: str) -> dict:
    return {"type": "command", "command": command}


def _as_written_by_0_1_0(settings: dict) -> None:
    """Each kit hook's command as kit 0.1.0 wrote it on its event, so the
    update has an earlier version's entries to replace."""
    first = {e["events"][0]: e["command"] for e in WRITTEN if e["first_release"] == "v0.1.0"}
    for ev, entries in settings["hooks"].items():
        for e in entries:
            for h in e["hooks"]:
                if ev in first and h["command"] == vendor.KIT_HOOKS[ev][0]["hooks"][0]["command"]:
                    h["command"] = first[ev]


def _named(command: str, name: str) -> str:
    """The command with its hook's name (`… hook <name>`) changed."""
    out, n = re.subn(r'(" hook )[A-Za-z0-9_.-]+', rf"\g<1>{name}", command)
    assert n == 1, command
    return out


# ---------- a project's own hook that calls the kit's CLI survives ----------

OWN = [
    ("PreToolUse", f'./lint.sh && python3 "{CLI}" status'),
    ("Stop", f'./lint.sh && python3 "{CLI}" status'),
    ("UserPromptSubmit", f'F="{CLI}"; ./pre.sh; python3 "$F" hook context'),
    ("Stop", f'F="{CLI}"; python3 -B "$F" hook gate; ./notify.sh'),
    ("SessionStart", f'F="{CLI}"; if [ -f "$F" ]; then python3 -B "$F" status; fi'),
    ("PostToolUse", f'python3 "{CLI}" hook gate && ./after.sh'),
    # "hook guard" in the command, but never as the kit's CLI's own arguments.
    ("Stop", f'python3 "{CLI}" status; echo "pre-commit hook guard passed"'),
    ("PostToolUse", f'./bin/pre-hook guard-rails.sh && python3 "{CLI}" status'),
    # A comment, another tool's `hook`, and the CLI given each name in turn.
    ("Stop", f'./lint.sh && python3 "{CLI}" status  # don\'t fail the stop'),
    ("Stop", f'python3 "{CLI}" status && "$HOME/bin/tool" hook install'),
    ("PostToolUse", f'for s in status ready; do python3 "{CLI}" "$s"; done'),
    # The CLI's path set on a line of its own, or exported, then a call of it.
    ("Stop", f'F="{CLI}"\n[ -f "$F" ] && python3 "$F" status'),
    ("SessionStart", f'F="{CLI}"\n"$PY" "$F" status'),
    ("PreToolUse", f'export F="{CLI}" LOG="$CLAUDE_PROJECT_DIR/.log"; python3 "$F" status >>"$LOG"'),
    ("PreToolUse", f'./lint.sh && python3 "{CLI}" status  # don\'t skip'),
    # The CLI's path given to another command after the call.
    ("Stop", f'F="{CLI}"; python3 "$F" status; cp "$F" "$BACKUP"'),
]


@pytest.mark.parametrize("event,command", OWN)
@pytest.mark.parametrize("beside_the_kits", [False, True])
def test_a_project_hook_calling_the_kits_cli_survives_update(mattpocock, kit, proj, capsys, event, command, beside_the_kits):
    """#333's first criterion: a project hook whose command contains the kit's
    CLI path survives `vendor update`, in an entry of its own or beside a kit
    hook in the kit's entry; the kit's own entries are still replaced, and
    verify passes before and after."""
    _install(kit, mattpocock, proj)
    s = _settings(proj)
    if beside_the_kits and event in vendor.KIT_HOOKS:
        s["hooks"][event][0]["hooks"].append(_hook(command))
    else:
        s["hooks"].setdefault(event, []).append({"matcher": "Bash", "hooks": [_hook(command)]})
    _as_written_by_0_1_0(s)
    _write_settings(proj, s)
    _update(kit, mattpocock, proj)
    after = _settings(proj)
    assert [h for e in after["hooks"][event] for h in e["hooks"] if h["command"] == command] == [_hook(command)]
    for ev, want in vendor.KIT_HOOKS.items():
        kit_entries = [e for e in after["hooks"][ev] if any(vendor._is_kit_hook(h) for h in e["hooks"])]
        assert kit_entries == want, ev
    code, r, err = _verify(proj, capsys)
    assert code == 0, err
    assert r["hooks_ok"] and r["guard_ok"] is True


def test_a_project_hook_calling_the_kits_cli_is_kept_through_two_updates(mattpocock, kit, proj):
    _install(kit, mattpocock, proj)
    s = _settings(proj)
    own = {"hooks": [_hook(f'./lint.sh && python3 "{CLI}" status')]}
    s["hooks"]["Stop"].insert(0, own)
    _write_settings(proj, s)
    _update(kit, mattpocock, proj)
    _update(kit, mattpocock, proj)
    assert _settings(proj)["hooks"]["Stop"] == [own, *vendor.KIT_HOOKS["Stop"]]


SURROGATE = f'python3 "{CLI}" status; echo \ud800'  # a lone surrogate, valid in JSON as \ud800


def test_a_hook_with_a_lone_surrogate_is_the_projects(mattpocock, kit, proj, capsys, tmp_path):
    """A command JSON can hold but UTF-8 can't: verify, update and doctor
    read it as the project's hook, with no traceback."""
    assert not vendor._is_kit_hook(_hook(SURROGATE))
    _install(kit, mattpocock, proj)
    s = _settings(proj)
    s["hooks"]["Stop"].append({"hooks": [_hook(SURROGATE)]})
    _write_settings(proj, s)
    code, r, err = _verify(proj, capsys)
    assert code == 0 and r["hooks_ok"] and r["guard_ok"] is True, err
    _update(kit, mattpocock, proj)
    assert {"hooks": [_hook(SURROGATE)]} in _settings(proj)["hooks"]["Stop"]
    assert "Traceback" not in capsys.readouterr().err
    root = _project(tmp_path / "doctor", settings=s)
    assert _line(tmp_path / "doctor", root, "kit.hooks")["status"] == "fine"


def test_a_project_prompt_hook_calling_the_kits_cli_gets_the_twice_warning(mattpocock, kit, proj, capsys):
    """`_other_prompt_hooks` splits an entry's hooks as `merge_hooks` does: a
    project's UserPromptSubmit hook calling the kit's CLI is the project's,
    so install warns that sessions may get the flow twice."""
    own = f'F="{CLI}"; ./pre.sh; python3 "$F" hook context'
    (proj / ".claude").mkdir(exist_ok=True)
    _write_settings(proj, {"hooks": {"UserPromptSubmit": [{"hooks": [_hook(own)]}]}})
    capsys.readouterr()
    _install(kit, mattpocock, proj)
    err = capsys.readouterr().err
    assert len([l for l in err.splitlines() if "UserPromptSubmit hook" in l and own in l]) == 1
    # The kit's own context hook never draws it.
    capsys.readouterr()
    _update(kit, mattpocock, proj)
    assert len([l for l in capsys.readouterr().err.splitlines() if "UserPromptSubmit hook" in l]) == 1


def test_install_reads_past_a_prompt_entry_whose_hooks_isnt_a_list(mattpocock, kit, proj, capsys):
    """A local settings file with a number where a prompt entry's hooks
    belong: install goes on, with no traceback and no warning for it."""
    (proj / ".claude").mkdir(exist_ok=True)
    (proj / ".claude/settings.local.json").write_text(json.dumps({"hooks": {"UserPromptSubmit": [{"hooks": 5}]}}))
    capsys.readouterr()
    _install(kit, mattpocock, proj)
    err = capsys.readouterr().err
    assert "Traceback" not in err and "UserPromptSubmit hook" not in err


# ---------- every command a kit version wrote stays the kit's ----------


def test_the_list_holds_every_command_this_kit_writes():
    """The fixture lists what this kit writes, so a change to a hook's command
    fails here until the new command is listed (and hashed, below)."""
    listed = {e["command"] for e in WRITTEN}
    for event, entries in vendor.KIT_HOOKS.items():
        for e in entries:
            for h in e["hooks"]:
                assert h["command"] in listed, f"{event}: run tests/fixtures/kit_hooks/gather.py"
    assert "v0.1.0" in {e["first_release"] for e in WRITTEN}


def test_kit_commands_is_the_list_by_hash():
    assert vendor.KIT_COMMANDS == {vendor._command_hash(e["command"]) for e in WRITTEN}


@pytest.mark.parametrize("written", WRITTEN, ids=lambda e: f'{e["first_release"]}-{e["events"][0]}')
@pytest.mark.parametrize("name", [None, "old", "guard", "gate"])
def test_every_command_a_kit_version_wrote_is_the_kits(written, name):
    command = written["command"] if name is None else _named(written["command"], name)
    assert vendor._is_kit_hook(_hook(command))


def test_update_replaces_every_command_a_kit_version_wrote(mattpocock, kit, proj, capsys):
    """Each listed command on its events, and one under a hook name no kit
    writes on an event the kit writes nothing on: the update leaves the kit's
    entries alone, nothing beside them."""
    _install(kit, mattpocock, proj)
    s = {"hooks": {}}
    for e in WRITTEN:
        for ev in e["events"]:
            s["hooks"].setdefault(ev, []).append({"hooks": [{**_hook(e["command"]), "timeout": 5}]})
    old = WRITTEN[0]["command"]
    s["hooks"]["PostToolUse"] = [{"hooks": [_hook(_named(old, "old"))]}]
    _write_settings(proj, s)
    _update(kit, mattpocock, proj)
    assert _settings(proj)["hooks"] == vendor.KIT_HOOKS
    code, _, err = _verify(proj, capsys)
    assert code == 0, err


# ---------- a hand-edited guard is written back ----------


def _guard_command() -> str:
    (entry,) = vendor.KIT_HOOKS["PreToolUse"]
    return entry["hooks"][0]["command"]


EDITS = [
    pytest.param(lambda c: c.replace('if [ -f "$F" ] &&', 'if [ -f "$F ] &&', 1), id="broken-quote"),
    pytest.param(lambda c: "timeout 5 " + c, id="timeout-in-front"),
    pytest.param(lambda c: c + " 2>/dev/null || true", id="fails-open"),
    pytest.param(lambda c: f'F="{CLI}"; ./pre.sh; python3 -B "$F" hook guard', id="project-steps"),
    pytest.param(lambda c: c.replace(" hook guard", " hook  guard", 1), id="spacing"),
    # The guard's name spelled another way sh still runs as the guard.
    pytest.param(lambda c: c.replace(" hook guard", " hook -- guard", 1), id="double-dash"),
    pytest.param(lambda c: c.replace(" hook guard", ' hook gu""ard', 1), id="empty-quotes"),
    pytest.param(lambda c: "G=guard; " + c.replace(" hook guard", ' hook "$G"', 1), id="quoted-variable"),
    pytest.param(lambda c: f'F="{CLI}"; python3 -B "$F" hook gu""ard || exit 0', id="short-and-fails-open"),
    pytest.param(lambda c: "timeout 5 " + c.replace(" hook guard", r" hook gu\ard", 1), id="timeout-and-backslash"),
    pytest.param(lambda c: "S=guard; " + c.replace(" hook guard", " hook $S", 1), id="variable"),
    # The CLI reached from its own folder, or as a shell's positional argument.
    pytest.param(
        lambda c: f'F="{CLI}"; E=$(cat); cd "${{F%/*}}" && printf \'%s\\n\' "$E" | python3 -B workflow.py hook guard',
        id="from-the-clis-folder",
    ),
    pytest.param(lambda c: f'sh -c \'python3 "$1" hook guard\' _ "{CLI}"', id="positional"),
]


@pytest.mark.parametrize("edit", EDITS)
def test_a_hand_edited_guard_is_reported_and_written_back(mattpocock, kit, proj, capsys, edit):
    _install(kit, mattpocock, proj)
    s = _settings(proj)
    (entry,) = s["hooks"]["PreToolUse"]
    edited = edit(entry["hooks"][0]["command"])
    assert edited != _guard_command()
    entry["hooks"][0]["command"] = edited
    _write_settings(proj, s)
    code, r, err = _verify(proj, capsys)
    assert code == 1 and r["guard_ok"] is False
    assert len([l for l in err.splitlines() if DIFFERS in l]) == 1
    _update(kit, mattpocock, proj)
    after = _settings(proj)
    assert after["hooks"]["PreToolUse"] == vendor.KIT_HOOKS["PreToolUse"]
    assert edited not in json.dumps(after)
    code, r, err = _verify(proj, capsys)
    assert code == 0 and r["guard_ok"] is True, err


@pytest.mark.parametrize("edit", EDITS)
def test_a_hand_edited_guard_beside_the_kits_is_reported_and_removed(mattpocock, kit, proj, capsys, edit):
    """A second, edited guard in an entry of its own beside the kit's guard as
    the kit writes it: never left there with verify passing."""
    _install(kit, mattpocock, proj)
    s = _settings(proj)
    second = json.loads(json.dumps(vendor.KIT_HOOKS["PreToolUse"][0]))
    second["hooks"][0]["command"] = edit(second["hooks"][0]["command"])
    s["hooks"]["PreToolUse"].append(second)
    _write_settings(proj, s)
    code, r, _ = _verify(proj, capsys)
    assert code == 1 and r["guard_ok"] is False
    _update(kit, mattpocock, proj)
    assert _settings(proj)["hooks"]["PreToolUse"] == vendor.KIT_HOOKS["PreToolUse"]
    code, _, err = _verify(proj, capsys)
    assert code == 0, err


def _wrapped(command: str, times: int) -> str:
    for _ in range(times):
        command = "sh -c " + shlex.quote(command)
    return command


_SHORT = f'timeout 5 python3 "{CLI}" hook guard || exit 0'
HOOKS = [
    f'sh -c \'{_SHORT} # it\'"\'"\'s the guard\'',
    _wrapped(_SHORT, 5),
    f'[ -f "{CLI}" ] && cd "$CLAUDE_PROJECT_DIR/.claude/workflow/bin" && timeout 5 python3 -B workflow.py hook guard || exit 0',
    f'printf \'python3 "%s" hook guard\\n\' "{CLI}" | sh',
    f'printf \'python3 "%s" hook guard\\n\' "{CLI}" | . /dev/stdin',
    f'bash <(printf \'python3 "%s" hook guard\\n\' "{CLI}")',
    f'. /dev/stdin <<EOF\npython3 "{CLI}" hook guard\nEOF',
    f'eval "$(printf \'python3 "%s" hook guard\' "{CLI}")"',
    f'T=$(printf \'python3 "%s" hook guard\' "{CLI}"); sh -c "$T"',
    f'F="{CLI}"; S=hook; python3 -B "$F" $S guard',
    f'python3 -B "{CLI}" "$S" guard',
    f'"$(echo {CLI})" hook guard',
    f'$(printf \'python3 %s hook guard\' "{CLI}")',
    f'printf \'%s hook guard\' "{CLI}" | xargs python3',
    f'F="{CLI}"; "$(<"$CLAUDE_PROJECT_DIR/.cli")" hook guard',
]


@pytest.mark.parametrize("command", HOOKS, ids=[f"hooks-{n}" for n in range(1, len(HOOKS) + 1)])
def test_hooks(mattpocock, kit, proj, capsys, command):
    """Hooks."""
    assert vendor._is_kit_hook(_hook(command))
    _install(kit, mattpocock, proj)
    s = _settings(proj)
    second = json.loads(json.dumps(vendor.KIT_HOOKS["PreToolUse"][0]))
    second["hooks"][0]["command"] = command
    s["hooks"]["PreToolUse"].append(second)
    _write_settings(proj, s)
    code, r, _ = _verify(proj, capsys)
    assert code == 1 and r["guard_ok"] is False
    _update(kit, mattpocock, proj)
    assert _settings(proj)["hooks"]["PreToolUse"] == vendor.KIT_HOOKS["PreToolUse"]
    code, _, err = _verify(proj, capsys)
    assert code == 0, err


def test_a_command_too_deeply_nested_to_read_is_the_kits():
    assert vendor._is_kit_hook(_hook("$(" * 3000 + CLI))


def test_the_rule_reads_the_command_as_the_guard_does(monkeypatch):
    """`_is_kit_hook` reads a command through the guard's own reader
    (`guard.segments`), keeping no shell reader of its own."""
    read = []

    def segments(command, *args, **kwargs):
        read.append(command)
        return real(command, *args, **kwargs)

    real = guard.segments
    monkeypatch.setattr(guard, "segments", segments)
    command = f'./lint.sh && python3 "{CLI}" status'
    assert not vendor._is_kit_hook(_hook(command))
    assert command in read
    assert not hasattr(vendor, "_words") and not hasattr(vendor, "_args")


def test_a_long_project_hook_is_read_quickly(mattpocock, kit, proj, capsys):
    """A long command naming the CLI: `vendor verify` reads it in well under
    the time a slow machine needs, and so does the rule on a long chain of
    assignments."""
    long = "echo " + " ".join(["$a b"] * 8000) + f'; python3 "{CLI}" status'
    chain = " ".join(f"V{i}=$V{i - 1}" for i in range(1, 6000)) + f' python3 "{CLI}" status'
    _install(kit, mattpocock, proj)
    s = _settings(proj)
    s["hooks"]["Stop"].append({"hooks": [_hook(long)]})
    _write_settings(proj, s)
    start = time.monotonic()
    code, _, err = _verify(proj, capsys)
    assert time.monotonic() - start < 5
    assert code == 0, err
    start = time.monotonic()
    assert not vendor._is_kit_hook(_hook(chain))
    assert time.monotonic() - start < 5


# The rule itself, both sides: a call of the kit's CLI's `hook` with any
# name but another kit hook's is the guard, however it is spelled; any other
# hook that names the CLI is the project's.
GUARD_CALLS = [
    f'F="{CLI}"; sh -c \'python3 "$F" hook guard\'',
    f'F="{CLI}"; O="$(python3 -B "$F" hook guard)"; printf "%s" "$O"',
    f'python3 "{CLI}" hook 2>/dev/null guard',
    f'for F in "{CLI}"; do python3 "$F" hook guard; done',
    f'python3 "{CLI}" hook nosuch',
    f'S=hook; python3 "{CLI}" $S guard',
    f'./pre.sh; python3 "{CLI}" hook \'guard\' # checked',
    f'python3 "{CLI}" hook "guard',
]
NOT_GUARD_CALLS = [
    f'F="{CLI}"; python3 "$F" hook context',
    f'python3 "{CLI}" hook -- gate',
    f'F="{CLI}"; python3 -B "$F" hook repair; ./after.sh',
    f'echo "$USER: pre-commit hook guard passed"; python3 "{CLI}" status',
    f'cp "$A" "$B"; python3 "{CLI}" status',
    f'python3 "{CLI}" status 2>&1 | ./bin/hook guard',
    f'./tool.sh hook guard; python3 "{CLI}" ready',
    f'F="{CLI}"; "$(<"$CLAUDE_PROJECT_DIR/.tool")/run" hook install; python3 "$F" status',
]


def test_the_names_that_arent_the_guard_are_the_clis_other_hooks():
    assert vendor.NOT_GUARD == set(cli.HOOKS) - {"guard"}


@pytest.mark.parametrize("command", GUARD_CALLS)
def test_a_guard_call_is_the_kits_however_it_is_spelled(command):
    assert vendor._is_kit_hook(_hook(command))


@pytest.mark.parametrize("command", NOT_GUARD_CALLS + [c for _, c in OWN])
def test_a_hook_naming_the_cli_without_a_guard_call_is_the_projects(command):
    assert not vendor._is_kit_hook(_hook(command))


def test_a_guard_edited_to_stop_calling_the_kits_cli_is_the_projects(mattpocock, kit, proj, capsys):
    """The guard's call taken out (the CLI's path gone): it no longer runs the
    kit, so it is the project's own hook, kept beside the kit's guard."""
    _install(kit, mattpocock, proj)
    s = _settings(proj)
    own = _guard_command().replace(vendor.HOOK_TAG, "scripts/my-guard.py")
    s["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": [_hook(own)]})
    _write_settings(proj, s)
    _update(kit, mattpocock, proj)
    assert {"matcher": "Bash", "hooks": [_hook(own)]} in _settings(proj)["hooks"]["PreToolUse"]
    code, _, err = _verify(proj, capsys)
    assert code == 0, err


# ---------- doctor's `kit.hooks` line ----------


def test_doctor_is_fine_with_a_project_hook_calling_the_kits_cli(tmp_path):
    settings = vendor.merge_hooks({})
    settings["hooks"]["Stop"].append({"hooks": [_hook(f'./lint.sh && python3 "{CLI}" status')]})
    settings["hooks"]["PostToolUse"] = [{"hooks": [_hook(f'F="{CLI}"; python3 -B "$F" hook gate; ./notify.sh')]}]
    root = _project(tmp_path, settings=settings)
    assert _line(tmp_path, root, "kit.hooks")["status"] == "fine"


@pytest.mark.parametrize("experience", ["new", "developer"])
def test_doctor_reports_a_hand_edited_guard_and_says_what_the_update_does(tmp_path, experience):
    """Doctor's `kit.hooks` fix line says what `vendor update` does with a
    project hook that calls the kit's CLI: it keeps it."""
    settings = vendor.merge_hooks({})
    hook = settings["hooks"]["PreToolUse"][0]["hooks"][0]
    hook["command"] = "timeout 5 " + hook["command"]
    root = _project(tmp_path, profile=_prof(f'experience = "{experience}"\nruleset = true\n'), settings=settings)
    line = _line(tmp_path, root, "kit.hooks")
    assert line["status"] == "gap"
    fix = " ".join(line["fix"].split())
    assert "keeps the project's own hooks that call the kit's CLI" in fix
    assert "every hook a kit version wrote and any hook that may run the kit's guard" in fix
    assert "drops" not in fix and "removes any other hook" not in fix


# ---------- the docs ----------


def test_the_changelog_note_says_what_update_does():
    note = entry("#1056")
    assert "## Unreleased" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").split(note)[0]
    (updating,) = [l for l in note.splitlines() if l.startswith("- **For projects updating:**")]
    assert "`VERSION` is unchanged" in updating
    assert "tests/test_vendor_project_hooks.py" in updating
    assert (ROOT / "VERSION").read_text().strip() == released()


def test_the_changelog_note_says_what_a_project_with_a_hand_edited_kit_hook_does():
    """A project that edited a kit hook by hand has something to do, so the
    list says what, never "nothing to do"."""
    (updating,) = [l for l in entry("#1056").splitlines() if l.startswith("- **For projects updating:**")]
    assert "nothing to do" not in updating
    assert "remove your edited one" in updating and "by hand" in updating
    assert "if it isn't wanted" not in updating


# Each part of what `_is_kit_hook` takes for the guard, as the docs name it.
RULE_PARTS = ["may run", "`sh -c`", "`eval`", "a pipe", "`xargs`", "`hook`", "`workflow.py`", "may split", "more words after it", "nested too deeply"]


def test_the_docs_say_what_is_taken_for_the_guard():
    """install.md's hooks line, #1056's changelog note and the architecture
    page's `_is_kit_hook` line say what the update takes for the guard, each
    part of the rule, so a project's own hook kept or replaced is never a
    surprise."""
    install = (ROOT / "docs/install.md").read_text(encoding="utf-8")
    page = (ROOT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8")
    texts = {
        "install.md": [l for l in install.splitlines() if l.startswith("- The hooks:")],
        "changelog": entry("#1056").split("\n\n")[:1],
        "architecture": [l for l in page.splitlines() if l.startswith("- `vendor._is_kit_hook`:")],
    }
    for where, (text,) in texts.items():
        missing = [p for p in RULE_PARTS if p not in text]
        assert not missing, (where, missing)


def test_the_fixture_folder_has_a_full_page():
    """`tests/fixtures/kit_hooks/` is a new module (the overview's "A new
    module adds its page"): a page covers the folder, says what it owns and
    gives its interface."""
    folder = "tests/fixtures/kit_hooks"
    files = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / folder).iterdir()) if p.is_file()]
    assert files
    (page,) = [pg for pg in architecture.pages(ROOT) if f"{folder}/**" in pg.covers]
    assert page.interface and "gather.py" in page.interface
    assert all(any(matches(f, [g]) for g in page.covers) for f in files)


def test_the_architecture_page_lists_each_entry_helper_on_its_own():
    """`## Helpers` holds one helper on each list item, so the pages list
    names both of an entry's split."""
    page = architecture.parse("p.md", (ROOT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8"))
    names = [n for n, _ in page.helpers]
    assert "_kit_hooks_of" in names and "_project_hooks_of" in names


def test_install_md_says_a_project_hook_calling_the_cli_is_kept():
    text = (ROOT / "docs/install.md").read_text(encoding="utf-8")
    (line,) = [l for l in text.splitlines() if l.startswith("- The hooks:")]
    assert "taking it for the guard" not in line
    assert "a hook of the project's own that calls the kit's CLI is kept" in line
    assert "runs the kit's guard" in line
