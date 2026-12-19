"""`vendor update` tells the kit's hooks from a project's by the whole command
the kit writes (#1056, split out of #333): a project's own hook that calls the
kit's CLI survives, on every event, every command a kit version wrote stays
the kit's under any hook name `_HOOK_NAME` takes out (ASCII letters, digits,
`.`, `_` or `-`), and on `PreToolUse` a hook naming the kit's CLI that isn't
the kit's guard, a hand-edited one too, is reported by `vendor verify`, never
left beside the kit's with verify passing. Through
`workflow vendor …` (`cli.main`), in a temporary project."""

import json
import re
import shlex
import time
from pathlib import Path

import pytest
from changelog_notes import entry, released, updating
from conftest import run_vendor
from test_doctor import _line, _prof, _project
from test_vendor_evidence import kit, mattpocock, proj  # noqa: F401  (fixtures)

from workflow import architecture, cli, doctor, guard, vendor
from workflow.guard import matches

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ".claude/settings.json"
CLI = f"$CLAUDE_PROJECT_DIR/{vendor.HOOK_TAG}"
DIFFERS = "the guard's hook entry in .claude/settings.json differs from the kit's"
# Every hook command a kit version wrote, gathered from the kit's history by
# `fixtures/kit_hooks/gather.py`.
WRITTEN = json.loads((ROOT / "tests/fixtures/kit_hooks/commands.json").read_text(encoding="utf-8"))


def _install(kit, mattpocock, proj):
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0


def _update(kit, mattpocock, proj):
    assert run_vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0


def _settings(project) -> dict:
    return json.loads((project / SETTINGS).read_text())


def _write_settings(project, settings: dict) -> None:
    (project / SETTINGS).write_text(json.dumps(settings, indent=2))


def _verify(proj, capsys) -> tuple[int, dict, str]:
    capsys.readouterr()
    code = run_vendor("verify", project=proj)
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
    # The CLI's other commands, with a variable for an argument.
    ("Stop", f'python3 "{CLI}" ready --exclude "$SKIP" --json'),
    ("Stop", f'python3 "{CLI}" status --issues "$ISSUES" --json'),
    ("Stop", f'python3 "{CLI}" state get "$KEY" --json'),
    ("Stop", f'CLI="{CLI}"; python3 "$CLI" ready --project "$CLAUDE_PROJECT_DIR" --json'),
    ("Stop", f'python3 "{CLI}" comments "$PR" --json'),
    ("Stop", f'python3 "{CLI}" render docs/*.md'),
    # The project's own step before or after the call: `find -exec`, `sh -c`,
    # `xargs`, a pipe into a shell, `git hook run`, a path from `$(…)`.
    ("Stop", f'find . -name "*.py" -exec ruff check {{}} + ; python3 "{CLI}" status'),
    ("Stop", f'"$(git rev-parse --show-toplevel)/lint.sh" && python3 "{CLI}" status'),
    ("Stop", f"sh -c 'npm test' && python3 \"{CLI}\" status"),
    ("Stop", f"find . -name '*.sh' -exec shellcheck {{}} + && python3 \"{CLI}\" status"),
    ("Stop", f"git ls-files '*.py' | xargs ruff check && python3 \"{CLI}\" status"),
    ("Stop", f'python3 "{CLI}" status | bash "$CLAUDE_PROJECT_DIR/scripts/notify.sh"'),
    ("Stop", f'git -C "$CLAUDE_PROJECT_DIR" hook run pre-commit; python3 "{CLI}" status'),
    ("Stop", f'find docs -newer "{CLI}" -exec wc -l {{}} \\;'),
    ("SessionStart", f'"$(git rev-parse --show-toplevel)/{vendor.HOOK_TAG}" status'),
    ("PostToolUse", f'find . -maxdepth 0 -exec python3 "{CLI}" status \\;'),
    ("UserPromptSubmit", f'for s in status ready; do python3 "{CLI}" $s; done'),
]


@pytest.mark.parametrize("event,command", OWN)
@pytest.mark.parametrize("beside_the_kits", [False, True])
def test_a_project_hook_calling_the_kits_cli_survives_update(mattpocock, kit, proj, capsys, event, command, beside_the_kits):
    """#333's first criterion: a project hook whose command contains the kit's
    CLI path survives `vendor update`, on every event, in an entry of its own
    or beside a kit hook in the kit's entry; the kit's own entries are still
    replaced. Verify passes after the update, but on `PreToolUse`, where a
    hook decides a tool call: there it takes the hook for the guard and
    reports it."""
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
    if event == "PreToolUse":
        assert code == 1 and r["hooks_ok"] and r["guard_ok"] is False
        assert len([l for l in err.splitlines() if DIFFERS in l]) == 1
    else:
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


@pytest.mark.parametrize("folder", ["/\u0000", "/\ud800"], ids=["null-byte", "lone-surrogate"])
def test_a_hook_that_goes_to_a_folder_no_path_can_name_is_the_projects(mattpocock, kit, proj, capsys, tmp_path, folder):
    """`cd` to a folder with a null byte or a lone surrogate in its name, both
    valid in JSON: verify, update and doctor read the hook as the project's,
    with no traceback."""
    own = _hook(f'cd "{folder}" && python3 "{CLI}" status')
    _install(kit, mattpocock, proj)
    s = _settings(proj)
    s["hooks"]["Stop"].append({"hooks": [own]})
    _write_settings(proj, s)
    code, r, err = _verify(proj, capsys)
    assert code == 0 and r["hooks_ok"] and r["guard_ok"] is True, err
    _update(kit, mattpocock, proj)
    assert {"hooks": [own]} in _settings(proj)["hooks"]["Stop"]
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


# ---------- a hand-edited guard is reported until it is removed ----------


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


def _reported_until_removed(kit, mattpocock, proj, capsys, entry: dict) -> None:
    """`entry` on PreToolUse, in place of the kit's guard or beside it:
    verify fails on it, in one line; the update keeps it and writes the kit's
    guard beside it, and verify still fails on it; once it is removed by
    hand, verify passes."""
    code, r, err = _verify(proj, capsys)
    assert code == 1 and r["guard_ok"] is False
    assert len([l for l in err.splitlines() if DIFFERS in l]) == 1
    _update(kit, mattpocock, proj)
    after = _settings(proj)
    assert after["hooks"]["PreToolUse"] == [entry, *vendor.KIT_HOOKS["PreToolUse"]]
    assert doctor._hook_differences(after)
    code, r, err = _verify(proj, capsys)
    assert code == 1 and r["hooks_ok"] and r["guard_ok"] is False
    assert len([l for l in err.splitlines() if DIFFERS in l]) == 1
    after["hooks"]["PreToolUse"].remove(entry)
    _write_settings(proj, after)
    code, r, err = _verify(proj, capsys)
    assert code == 0 and r["guard_ok"] is True, err


@pytest.mark.parametrize("edit", EDITS)
def test_a_hand_edited_guard_is_reported_until_it_is_removed(mattpocock, kit, proj, capsys, edit):
    """The kit's guard edited by hand in its entry: a hook of the project's
    that names the kit's CLI, so the update keeps it (#333's first
    criterion); on PreToolUse it is taken for the guard, so verify reports it
    until it is removed, never leaving it beside the kit's with verify
    passing."""
    _install(kit, mattpocock, proj)
    s = _settings(proj)
    (entry,) = s["hooks"]["PreToolUse"]
    edited = edit(entry["hooks"][0]["command"])
    assert edited != _guard_command()
    entry["hooks"][0]["command"] = edited
    _write_settings(proj, s)
    _reported_until_removed(kit, mattpocock, proj, capsys, entry)


@pytest.mark.parametrize("edit", EDITS)
def test_a_hand_edited_guard_beside_the_kits_is_reported_until_it_is_removed(mattpocock, kit, proj, capsys, edit):
    """A second, edited guard in an entry of its own beside the kit's guard as
    the kit writes it: never left there with verify passing."""
    _install(kit, mattpocock, proj)
    s = _settings(proj)
    second = json.loads(json.dumps(vendor.KIT_HOOKS["PreToolUse"][0]))
    second["hooks"][0]["command"] = edit(second["hooks"][0]["command"])
    s["hooks"]["PreToolUse"].append(second)
    _write_settings(proj, s)
    _reported_until_removed(kit, mattpocock, proj, capsys, second)
    assert _settings(proj)["hooks"]["PreToolUse"] == vendor.KIT_HOOKS["PreToolUse"]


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
    f'S=hook; for F in "{CLI}"; do python3 -B "$F" "$S" guard; done',
    f'F="{CLI}"; G=$F; S=hook; python3 -B "$G" "$S" guard',
    f'set -- "{CLI}"; S=hook; python3 -B "$1" "$S" guard',
    f"""python3 -B -c 'import os,runpy;runpy.run_path(os.environ.get("CLAUDE_PROJECT_DIR")+"/{vendor.HOOK_TAG}",run_name="__main__");pass' hook guard""",
    f"""python3 -c 'import os,sys; sys.exit(os.system("python3 -B {CLI} hook guard") >> 8)'""",
    f"""awk 'BEGIN{{exit system("python3 -B {CLI} hook guard")}}'""",
    f"""git -c 'alias.g=!python3 -B "{CLI}" hook guard' g""",
    f"""trap 'python3 -B "{CLI}" hook guard' EXIT""",
    f"""alias g='python3 -B "{CLI}" hook guard'\ng""",
    f"""F="{CLI}"; : $'\\'; python3 -B "$F" hook guard #'""",
    f'F="{CLI}"; "case" x; python3 -B "$F" hook guard',
    f'F="{CLI}"; command case x; python3 -B "$F" hook guard',
    f'F="{CLI}"; \\case x; python3 -B "$F" hook guard',
    f'F="{CLI}"; x=1 case; python3 -B "$F" hook guard',
    f'F="{CLI}"; sh "${{F%.py}}/fallback.sh"',
    f'F="{CLI}"; . "${{F%.py}}/fallback.sh"',
    f'F="{CLI}"; exec sh "${{F%.py}}/fallback.sh"',
    f'cd "$(dirname "{CLI}")" && python3 -B -c "from workflow import cli; cli.main();" hook guard',
    f'ln -sf "{CLI}" /tmp/w.py; python3 -B /tmp/w.py hook guard',
    f'for F in "{CLI}"; do python3 $F $S guard; done',
    f'set -- hook guard; for F in "{CLI}"; do python3 "$F" "$@"; done',
]


@pytest.mark.parametrize("command", HOOKS, ids=[f"hooks-{n}" for n in range(1, len(HOOKS) + 1)])
@pytest.mark.parametrize("in_place", [False, True])
def test_hooks(mattpocock, kit, proj, capsys, command, in_place):
    """Hooks."""
    assert not vendor._is_kit_hook(_hook(command))
    _install(kit, mattpocock, proj)
    s = _settings(proj)
    second = json.loads(json.dumps(vendor.KIT_HOOKS["PreToolUse"][0]))
    second["hooks"][0]["command"] = command
    if in_place:
        s["hooks"]["PreToolUse"] = [second]
    else:
        s["hooks"]["PreToolUse"].append(second)
    _write_settings(proj, s)
    _reported_until_removed(kit, mattpocock, proj, capsys, second)


def test_a_command_too_deeply_nested_for_a_shell_reader_is_read_all_the_same():
    """Nothing reads what a command runs, so no command is too deep to read:
    the update keeps it, and on PreToolUse it is taken for the guard."""
    command = "$(" * 3000 + CLI
    assert not vendor._is_kit_hook(_hook(command))
    s = vendor.merge_hooks({})
    s["hooks"]["PreToolUse"].append({"hooks": [_hook(command)]})
    assert not vendor.kit_hooks_in(s)["PreToolUse"].hooks_match


def test_the_rule_reads_no_shell_and_keeps_no_copy_of_the_guards_tests(monkeypatch):
    """Which hooks are the kit's is told by the whole command alone: neither
    `_is_kit_hook` nor `kit_hooks_in` reads what a command runs, through the
    guard's reader (`guard.segments`) or a test of their own (an assignment,
    a shell or `source`)."""
    read = []

    def segments(command, *args, **kwargs):
        read.append(command)
        return real(command, *args, **kwargs)

    real = guard.segments
    monkeypatch.setattr(guard, "segments", segments)
    for command in [c for _, c in OWN] + GUARD_CALLS + HOOKS:
        vendor._is_kit_hook(_hook(command))
        s = vendor.merge_hooks({})
        s["hooks"]["PreToolUse"].append({"hooks": [_hook(command)]})
        vendor.kit_hooks_in(s)
    assert read == []
    for gone in ("_assignment", "_may_run_the_guard", "_may_be_cli", "_names_cli", "NOT_GUARD", "_words", "_args"):
        assert not hasattr(vendor, gone), gone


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


# The rule itself, both sides: a hook is the kit's only when its command is
# one a kit version wrote; every other hook is the project's and is kept, on
# every event, whether or not it calls the kit's CLI's `hook`. On PreToolUse,
# where a hook decides a tool call, one that names the kit's CLI is taken for
# the guard all the same, so verify reports it; on any other event it isn't.
GUARD_CALLS = [
    f'F="{CLI}"; sh -c \'python3 "$F" hook guard\'',
    f'F="{CLI}"; O="$(python3 -B "$F" hook guard)"; printf "%s" "$O"',
    f'python3 "{CLI}" hook 2>/dev/null guard',
    f'for F in "{CLI}"; do python3 "$F" hook guard; done',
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


def test_the_kits_command_under_any_hook_name_is_the_kits():
    """Each of the CLI's hook names, and ones it doesn't have: the kit's
    command, as this kit or an earlier one wrote it, is the kit's whatever
    its hook's name."""
    for name in [*cli.HOOKS, "old", "nosuch"]:
        assert vendor._is_kit_hook(_hook(vendor.hook_command(name))), name
    assert vendor._is_kit_hook(_hook(f'python3 "{CLI}" hook nosuch'))


@pytest.mark.parametrize("command", GUARD_CALLS + NOT_GUARD_CALLS + [c for _, c in OWN])
def test_a_hook_naming_the_cli_is_kept_and_on_pretooluse_taken_for_the_guard(command):
    assert not vendor._is_kit_hook(_hook(command))
    s = vendor.merge_hooks({})
    s["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": [_hook(command)]})
    s["hooks"]["Stop"].append({"hooks": [_hook(command)]})
    s["hooks"]["PostToolUse"] = [{"hooks": [_hook(command)]}]
    merged = vendor.merge_hooks(s)
    for ev in ("PreToolUse", "Stop", "PostToolUse"):
        assert [h for e in merged["hooks"][ev] for h in e["hooks"] if h["command"] == command] == [_hook(command)], ev
    got = vendor.kit_hooks_in(s)
    assert not got["PreToolUse"].hooks_match
    assert got["Stop"].same and got["Stop"].hooks_match
    assert "PostToolUse" not in got


def test_a_guard_edited_to_stop_calling_the_kits_cli_is_the_projects(mattpocock, kit, proj, capsys):
    """The guard's call taken out (the CLI's path gone): it no longer names
    the kit, so it is the project's own hook, kept beside the kit's guard,
    and verify passes: on PreToolUse only a hook naming the kit's CLI is
    taken for the guard."""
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
    project hook that calls the kit's CLI: it keeps it, and on `PreToolUse`
    such a hook is taken for the guard until it is removed or moved."""
    settings = vendor.merge_hooks({})
    hook = settings["hooks"]["PreToolUse"][0]["hooks"][0]
    hook["command"] = "timeout 5 " + hook["command"]
    root = _project(tmp_path, profile=_prof(f'experience = "{experience}"\nruleset = true\n'), settings=settings)
    line = _line(tmp_path, root, "kit.hooks")
    assert line["status"] == "gap"
    fix = " ".join(line["fix"].split())
    # The hook names it gives are the ones `_HOOK_NAME` takes out (#1086).
    assert "every hook whose command is one a kit version wrote (under any hook name of ASCII letters, digits, `.`, `_` or `-`)" in fix
    assert "so one the update keeps differs until" in fix
    assert "keeps every other hook, the project's own hooks that call the kit's CLI too" in fix
    assert "A hook on `PreToolUse` that names the kit's CLI is taken for the guard" in fix
    assert "to another event" in fix
    assert "may run" not in fix and "drops" not in fix and "removes any other hook" not in fix


# ---------- the docs ----------


def test_the_changelog_note_says_what_update_does():
    note = entry("#1056")
    assert "## Unreleased" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").split(note)[0]
    line = updating("#1056")
    assert "`VERSION` is unchanged" in line
    assert "tests/test_vendor_project_hooks.py" in line
    assert (ROOT / "VERSION").read_text().strip() == released()


def test_the_changelog_note_says_what_a_project_with_a_hand_edited_kit_hook_does():
    """A project that edited a kit hook by hand has something to do, so the
    list says what, never "nothing to do"."""
    line = updating("#1056")
    assert "nothing to do" not in line
    assert "remove your edited one" in line and "by hand" in line
    assert "if it isn't wanted" not in line


# Each part of the rule, as the docs name it: what the update replaces and
# keeps, and what verify takes for the guard.
RULE_PARTS = [
    "every hook whose command is one a kit version wrote", "under any hook name of ASCII letters, digits, `.`, `_` or `-`",
    "every other hook", "on every event", "`PreToolUse`",
    "a hook decides a tool call", "names the kit's CLI", "taken for the guard", "isn't the kit's guard as the kit writes it",
    "`vendor verify` fails",
]


def test_the_docs_say_what_is_taken_for_the_guard():
    """install.md's hooks line, #1056's changelog note and the architecture
    page's `_is_kit_hook` line say what the update replaces and keeps and
    what verify takes for the guard, each part of the rule, so a project's
    own hook kept, replaced or reported is never a surprise."""
    for gone in ("may run", "`sh -c`", "`xargs`", "nested too deeply"):
        assert gone not in entry("#1056").split("\n\n")[0], gone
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
        # `_HOOK_NAME` takes out only such a name: `hook gärd` is kept (#1086).
        assert "whatever its hook's name" not in text, where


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
