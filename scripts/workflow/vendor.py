"""Install the kit into a project as committed files: the vendored mode.

Cloud sessions load a repo's own `.claude/skills`, `.claude/agents` and the hooks
in `.claude/settings.json`, but don't install plugins. So a project used for
unattended runs carries a copy:

    .claude/skills/<kit and mattpocock skills>/
    .claude/agents/<reviewer agents>.md
    .claude/workflow/bin/            the `workflow` CLI the hooks call
    .claude/workflow/{flow.md, docs/, templates/, LICENSE}
    .claude/workflow/lock.json       versions and a hash of every file written
    .claude/settings.json            the kit's hooks, merged with the project's own

`install` refuses a project that also enables the plugin (one mode per
project). Everything is checked before anything is written: a file already
there that isn't the kit's stops the install (unless --adopt), with every such
file listed. `verify` compares the files with the lock. `update` replaces files
the project hasn't changed, keeps the project's edit where the kit didn't change
the file, and writes `<file>.new` beside any both changed, listing them as
conflicts to merge by hand; `resolve <path>` records the hand merge, and
`resolve --keep <path>` a deliberate local edit with no conflict (still a
conflict when the kit later changes that file). A file the kit drops that the
project edited is kept, and recorded as orphaned in the lock. `verify` fails on
missing files, missing hooks and unresolved conflicts (and, with --strict, on
changed files and Matt Pocock's skills left out without --no-mattpocock).

The lock (`files`: the hash of each file as written or resolved; `merged`: for a
resolved file, the kit version merged in; `conflicts`: the kit version each
unresolved conflict offers; `orphaned`: the kit version each kept orphan came
from; `kept`: the hash of each deliberate local edit) gives update a three-way
view: the project's file, the kit version it came from (`merged`, else
`files`), and the kit's new version. A file is edited when it differs from the
kit version it came from, so a conflict resolved by taking the kit's version
unchanged updates cleanly next time.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from pathlib import Path

from . import _old_python, proc

LOCK = Path(".claude/workflow/lock.json")
SETTINGS = Path(".claude/settings.json")
SETTINGS_LOCAL = Path(".claude/settings.local.json")
HOOK_TAG = ".claude/workflow/bin/workflow.py"
PLUGIN_KEY = "pairnexus-workflow@pairnexus"
MP_PLUGIN = "mattpocock-skills"
MP_NOTICE = Path(".claude/skills/LICENSE-mattpocock-skills")
GUARD_TIMEOUT = 30  # seconds; the CLI's GUARD_BUDGET is 5 under it
GUARD_MATCHER = "Bash|Monitor|PowerShell|Edit|Write|MultiEdit|NotebookEdit|mcp__.*[Gg]it[Hh]ub.*"
SKIP_DOCS = {"flow.md", "proposal.md", "quickstart.md", "spike.md"}
IGNORE_LINE = ".workflow/"
IGNORE_LINES = {
    ".workflow/": {".workflow", ".workflow/", "/.workflow", "/.workflow/"},
    "__pycache__/": {"__pycache__", "__pycache__/", "/__pycache__/", "**/__pycache__", "**/__pycache__/", "*.pyc", "*.py[cod]"},
}
MP_MISSING = (
    "the Matt Pocock skills (tdd, code-review, to-spec, …) aren't vendored; build-ticket and review-panel need them. "
    "Pass --mattpocock <a checkout of mattpocock/skills>, or --no-mattpocock to go without them deliberately"
)
# Directories the kit owns as a whole: files there it doesn't ship are left from an earlier copy.
OWNED_DIRS = (".claude/workflow/bin/workflow", ".claude/workflow/docs", ".claude/workflow/templates")


class VendorError(RuntimeError):
    pass


def _hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _settings(project: Path, rel: Path = SETTINGS) -> dict:
    f = project / rel
    if not f.exists():
        return {}
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise VendorError(f"{f} is not valid JSON: {e}") from e
    if not isinstance(data, dict):
        raise VendorError(f"{f} must hold a JSON object")
    return data


MISSING_KIT_REASON = (
    f"the workflow kit is missing from this checkout ({HOOK_TAG}); restore it with: git checkout -- .claude/workflow"
)
# What the guard still allows with the kit missing: exactly these Bash commands.
RESTORE_COMMANDS = ("git checkout -- .claude/workflow", "git restore .claude/workflow")


NO_PYTHON_REASON = (
    "python3 could not run the workflow kit (it is missing or failing, or the kit failed: an invalid profile, "
    "a broken checkout), so nothing can be checked; check python3 --version (3.11 or newer is needed) and "
    "python3 .claude/workflow/bin/workflow.py profile check, then start a new session"
)
UNREADABLE_KIT_REASON = (
    "the workflow kit is in this checkout but cannot be read, so nothing can be checked; make the kit "
    "readable again, then start a new session"
)
# All three go into single-quoted sh strings.
assert "'" not in NO_PYTHON_REASON + MISSING_KIT_REASON + UNREADABLE_KIT_REASON

# WORKFLOW_ROLE, trimmed and lower-cased as roles.env_role reads it.
_ROLE = (
    """R=$(printf '%s' "${WORKFLOW_ROLE:-}" | tr '[:upper:]' '[:lower:]' """
    """| sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//'); """
)
# A value that isn't a role is a ticket session, as roles.env_role reads it,
# but only by a mistake: W says so. Only a plain name counts, since sed trims
# less than Python's strip (a no-break space, a leading newline): "ticket"
# with one is ticket to the CLI, and stays refused here.
_MISTYPED = 'W=; case "$R" in ""|ticket|conductor|attended|*[!a-z0-9_-]*) ;; *) W=1;; esac; '
# With WORKFLOW_ROLE unset and the kit set up, or there but unreadable (U):
# the project directory's branch matching the profile's run.ticket_branch (its
# first `ticket_branch = "…"` line, as _old_python reads it, read only when
# the profile is a regular file, or its default otherwise) means a ticket session, only by its branch
# (W). Without Python the event's cwd can't be read, so a worktree's own
# branch isn't seen.
_BRANCH = (
    'P="$CLAUDE_PROJECT_DIR/.claude/workflow/profile.toml"; '
    'if [ -z "$R" ] && { [ -f "$P" ] || [ -n "$U" ]; }; then '
    'B=$(git -C "$CLAUDE_PROJECT_DIR" rev-parse --abbrev-ref HEAD 2>/dev/null); '
    """T=; if [ -f "$P" ]; then T=$(sed -n 's/^[[:space:]]*ticket_branch[[:space:]]*=[[:space:]]*["'"'"']\\([^"'"'"']*\\)["'"'"'].*/\\1/p' "$P" 2>/dev/null | head -n 1); fi; """
    f'case "$B" in HEAD|"") ;; ${{T:-{_old_python.DEFAULT_TICKET_BRANCH}}}) R=ticket; W=1;; esac; fi; '
)
# Under code_writers = "ticket" (`fallback.sh --ticket-rule`, #342), a session
# that is a ticket session only by its branch or a mistyped WORKFLOW_ROLE gets
# the attended fallback, as a planning session.
_PLANNING = (
    'if [ -n "$W" ] && [ -f "${F%.py}/fallback.sh" ] && [ "$(sh "${F%.py}/fallback.sh" --ticket-rule </dev/null)" = ticket ]; '
    'then R=attended; fi; '
)
# The CLI not found because the deepest part of its path that is there is a
# folder that can't be searched or a link that can't be followed is not a
# missing kit: U says so, and the hook then refuses every tool to a
# ticket or conductor session (with WORKFLOW_ROLE unset, a branch matching
# run.ticket_branch as _BRANCH reads it, or a branch that can't be read) and
# asks about every tool otherwise, without the planning fallback. A path that
# is simply absent, under a folder that can be searched or under a file, stays
# a missing kit.
_UNREADABLE = (
    'U=; if [ ! -f "$F" ]; then X=$F; '
    'while [ -n "$X" ] && [ ! -e "$X" ] && [ ! -L "$X" ]; do case "$X" in */*) X=${X%/*};; *) X=;; esac; done; '
    'if { [ -L "$X" ] && [ ! -e "$X" ]; } || { [ -d "$X" ] && [ ! -x "$X" ]; }; then U=1; fi; fi; '
)


PLUGIN_CLI = "${CLAUDE_PLUGIN_ROOT}/scripts/workflow.py"
# The plugin has no profile check to point to: it says only what python3 needs.
PLUGIN_NO_PYTHON_REASON = (
    "python3 could not run the workflow kit (it is missing or failing, or the kit failed), so nothing can be checked and a push "
    "or a merge is asked first (refused in solo mode or where nobody is asked); check python3 --version (3.11 or newer is needed), then start a new session"
)
BROKEN_KIT_REASON = (
    "The workflow kit is broken (python3 could not run it, and its fallback.sh is missing), so the guard cannot check "
    "anything and asks about every tool. Restore the kit (a vendored project: git checkout -- .claude/workflow; the "
    "plugin: reinstall it) and check python3 --version (3.11 or newer), then start a new session."
)
assert "'" not in PLUGIN_NO_PYTHON_REASON + BROKEN_KIT_REASON


def hook_command(sub: str, plugin: bool = False) -> str:
    """The kit's hook command, run by Claude Code with sh: a vendored
    project's (the CLI under $CLAUDE_PROJECT_DIR), or with `plugin` the
    plugin's (the CLI under ${CLAUDE_PLUGIN_ROOT}). The CLI's directory holds
    the kit's package, `fallback.sh` included, in both.

    With the CLI there and `python3` on the PATH: `python3 -B` runs it (-B: no
    __pycache__ in the checkout); on a Python older than 3.11 the entry point
    hands the hook to `_old_python`, which fails closed too (#22).
    With the CLI missing (a session deleted it, a bad checkout):
    - the guard fails closed when WORKFLOW_ROLE is set to anything but
      `attended` (ticket, conductor, or an unrecognised value, which the CLI
      treats as ticket): it prints a deny decision, except for exactly
      `git checkout -- .claude/workflow` or `git restore .claude/workflow`, so
      the session can put the kit back. The event comes on stdin (hook commands
      get no $CLAUDE_TOOL_INPUT), so python3 reads it; without python3, every
      tool is denied and the owner restores the kit by hand;
    - with WORKFLOW_ROLE unset or `attended`, and for every other hook, it
      exits 0 silently (python3 on a missing file exits 2, which on PreToolUse
      would block every tool, unexplained).
    With the CLI there but `python3` missing or failing (a stub, a shim with no
    version, a broken checkout: a non-zero exit, which the hook command
    catches, since with `onFailure: "block"` it would block the tool, #57), the guard denies every tool to
    a ticket or conductor session (WORKFLOW_ROLE, or with it unset a branch
    matching the profile's run.ticket_branch), and an attended session gets
    the can't-decide fallback without Python (`fallback.sh`, #56): a push or a
    merge is asked, or refused in solo mode and where nobody is asked. Under
    `code_writers = "ticket"` (`fallback.sh --ticket-rule`, #342), a session
    that is a ticket session only by its branch, or by a WORKFLOW_ROLE that
    isn't a role, gets that fallback too, as a planning session. An
    attended session's guard always exits 0. SessionStart says so to everyone
    (#22).
    With the kit there but unreadable, so that the CLI isn't found, the guard
    refuses every tool to a ticket or conductor session (with WORKFLOW_ROLE
    unset, a branch matching run.ticket_branch, or one that can't be read) and
    asks about every tool otherwise; it never reads as a missing kit. The CLI
    itself exits 0 whenever it has decided, so a non-zero exit means it
    couldn't.

    The plugin is for attended work only: without a working python3 its guard
    never refuses every tool, and runs the fallback whatever WORKFLOW_ROLE
    says (an old python3 still reads the role, as the CLI does)."""
    cli = PLUGIN_CLI if plugin else f"$CLAUDE_PROJECT_DIR/{HOOK_TAG}"
    if sub not in ("guard", "repair"):
        return (
            f'F="{cli}"; '
            f'if [ -f "$F" ] && command -v python3 >/dev/null 2>&1; then exec python3 -B "$F" hook {sub}; fi; exit 0'
        )
    if sub == "repair":
        reason = PLUGIN_NO_PYTHON_REASON if plugin else NO_PYTHON_REASON
        told = json.dumps({"systemMessage": f"Workflow kit: {reason}."}, separators=(",", ":"))
        return (
            f'F="{cli}"; '
            f'if [ -f "$F" ] && command -v python3 >/dev/null 2>&1; then python3 -B "$F" hook repair && exit 0; fi; '
            f"if [ -f \"$F\" ]; then printf '%s\\n' '{told}'; fi; exit 0"
        )
    # The event is read once, so the fallback still has it after python3 failed.
    run = (
        f'F="{cli}"; E=$(cat); '
        'if [ -f "$F" ] && command -v python3 >/dev/null 2>&1; then '
        """O=$(printf '%s\\n' "$E" | python3 -B "$F" hook guard) && { [ -z "$O" ] || printf '%s\\n' "$O"; exit 0; }; fi; """
    )
    def decide(decision: str, reason: str) -> str:
        return json.dumps(_old_python._decision(decision, reason), separators=(",", ":"))

    # With fallback.sh missing too (a partial copy of the kit), every tool is asked.
    broken = decide("ask", BROKEN_KIT_REASON)
    fallback = (
        """if [ -f "$F" ] && [ -f "${F%.py}/fallback.sh" ]; then printf '%s\\n' "$E" | sh "${F%.py}/fallback.sh"; """
        f"""elif [ -f "$F" ]; then printf '%s\\n' '{broken}'; fi; exit 0"""
    )
    if plugin:
        return run + fallback

    def deny(reason: str) -> str:
        return decide("deny", reason)

    restore = (
        "import json,sys;e=json.load(sys.stdin);i=e.get('tool_input') or {};"
        "c=i.get('command') if e.get('tool_name')=='Bash' and isinstance(i,dict) else None;"
        f"sys.exit(0 if isinstance(c,str) and ' '.join(c.split()) in {RESTORE_COMMANDS!r} else 1)"
    ).replace("'", '"')
    return (
        run
        + _ROLE
        + _MISTYPED
        + _UNREADABLE
        + 'if [ -f "$F" ] || [ -n "$U" ]; then ' + _BRANCH + 'fi; '
        + 'if [ -n "$U" ]; then if [ -z "$R" ] && [ -z "$B" ]; then R=ticket; fi; '
        + 'if [ -z "$R" ] || [ "$R" = attended ]; then '
        + f"printf '%s\\n' '{decide('ask', UNREADABLE_KIT_REASON + '.')}'; "
        + f"else printf '%s\\n' '{decide('deny', 'Refused: ' + UNREADABLE_KIT_REASON + '.')}'; fi; exit 0; fi; "
        + 'if [ -f "$F" ]; then ' + _PLANNING + 'fi; '
        + 'if [ -z "$R" ] || [ "$R" = attended ]; then ' + fallback + '; fi; '
        + f"if [ -f \"$F\" ]; then printf '%s\\n' '{deny('Refused: ' + NO_PYTHON_REASON + '.')}'; exit 0; fi; "
        + f"""if command -v python3 >/dev/null 2>&1 && printf '%s\\n' "$E" | python3 -c '{restore}' 2>/dev/null; then exit 0; fi; """
        + f"printf '%s\\n' '{deny(MISSING_KIT_REASON)}'"
    )


def _hook(sub: str, matcher: str | None = None, timeout: int = 30, plugin: bool = False,
          on_failure: str | None = None) -> dict:
    hook: dict = {"type": "command", "command": hook_command(sub, plugin), "timeout": timeout}
    if on_failure:
        hook["onFailure"] = on_failure
    entry: dict = {"hooks": [hook]}
    if matcher:
        entry["matcher"] = matcher
    return entry


def _kit_hooks(plugin: bool = False) -> dict:
    """The guard blocks the tool when its hook times out, can't start or prints
    invalid output (`onFailure`, Claude Code 2.1.295 or later; older versions
    ignore the field, #54), with 30 seconds for a large tree or a slow laptop
    (#57). The other hooks keep the default, `continue`: blocking a Stop on
    failure would loop, and blocking a prompt would lose it."""
    return {
        "PreToolUse": [_hook("guard", GUARD_MATCHER, GUARD_TIMEOUT, plugin, on_failure="block")],
        "Stop": [_hook("gate", None, 15, plugin)],
        "UserPromptSubmit": [_hook("context", None, 10, plugin)],
        "SessionStart": [_hook("repair", "startup|resume", 600, plugin)],
    }


KIT_HOOKS = _kit_hooks()


def plugin_hooks() -> dict:
    """The plugin's hooks file (`hooks/hooks.json`): the same hooks as a
    vendored project's settings, rooted at the plugin's directory (#56). A
    test checks the file against this; to write it again, run
    `python3 -c "import json,sys; sys.path.insert(0, 'scripts'); from workflow import vendor; print(json.dumps(vendor.plugin_hooks(), indent=2))" > hooks/hooks.json`."""
    return {"hooks": _kit_hooks(plugin=True)}


# A hook is the kit's when its whole command is one a kit version wrote to a
# vendored project's settings (#333), with any hook name in the kit's call: a
# kit hook of a name this version doesn't write is still the kit's, and a
# project's own hook that runs the CLI, or a kit hook's call among steps of its
# own, is never. `_shape` puts `<name>` for the hook's name; KIT_COMMANDS holds
# the SHA-256 of each shape, the kit version that wrote it and its hooks beside
# it. A change to `hook_command` adds its new shapes here and removes none
# (a test fails until it does), so `vendor update` still replaces every earlier
# version's hooks.
_KIT_CALL = re.compile(r'("\$F"|' + re.escape(f'"$CLAUDE_PROJECT_DIR/{HOOK_TAG}"') + r") hook [A-Za-z0-9_-]+")
KIT_COMMANDS = frozenset({
    "c1700009c369c2ab3d8849a82872e8e0708e308bd80196305fda0d171456da09",  # 0.1.0: context, gate, guard, repair
    "702cad64d4f7c233f64a784aabe45f8e28cbcc77f8ba440a92fdfd89b62f1804",  # 0.1.0: context, gate, guard, repair
    "f8b0ef06d1a0e43f4989a99985afec6b055c6854dec15dbe30eebf5f7fa85f55",  # 0.1.0 to 0.1.6: guard
    "c62679693aa0101078cef2aad614b443f6afb2d6ed6fe4835aca9d4cace49728",  # 0.1.0 to 0.1.8: context, gate, repair
    "6d969a4564997185bd1ac15f4736b49144b855cc9f31eb4eaa2f9a357335b54c",  # 0.1.8: guard
    "9a44727a04c27a00b0c49d28da70c7a77689a0d6f1446017ec9dbac77f4ce4bc",  # 0.1.8 to 0.1.26: context, gate
    "b898492f908e5680bbac71849002a2fcfb8b55a83225942ce058524d7d69416d",  # 0.1.8: repair
    "ee7423bf81b152bc2a8a17428b509ff2371cfe7adb54ef121c6eb1d22c06356e",  # 0.1.8: guard
    "361fc158bf4b7bb30d47e1e24708c05bda669069b9119c3c5d2f1338a1c74486",  # 0.1.8: repair
    "4d5de0bc1653ef56fd3a647515aa3740d75e10a32531052d18de11fcd33dfd1a",  # 0.1.8: guard
    "3b2451ea25883264286013d5364237bf082b03ee03ec62de838053b1f85ad2f8",  # 0.1.8: repair
    "d236bb88f2aa628c13bb5f9f7aaa52f252814f059cde7ef92fb9225be027cf83",  # 0.1.10: guard
    "b9f7ad7afae9d4b549a1d70f2312da2f26e563e9ec76a7a592b2abd13b32e63d",  # 0.1.10 to 0.1.26: repair
    "cd4f56bb2be56ae3e406e79f1093ee5c4e5234881ad696e39c017b8f46ef3610",  # 0.1.10: guard
    "7342ff77866f6ff7ab5b14234ed163143f18eddb0e77d3a4a4afc8ffb5940fda",  # 0.1.10 to 0.1.11: guard
    "f804960d5cf4f75fac04ef054c71c32c7dc91d4a8cf146b5c059094d9ddf15e7",  # 0.1.16: guard
    "539f6716238cbcca3854cad3cdd49d13cf7f9373467b3add7bcaa8d900562101",  # 0.1.16: guard
    "aaf70c0a49c9b7fab5a5b3b5efaa8677262434902d8bc1541530deac50da6130",  # 0.1.22: guard
    "bce75ad2dbb34ee22b23f3d8afffe443bc32a769603af3c8a98e26b9ba5a7b81",  # 0.1.22: guard
    "42c724323253315010c6098bcda8e171b4c862d751c3f065d6e3b48f643d46ff",  # 0.1.22: guard
    "0f63858bf888fe699e0683eb0ac392c39b542ea11351b50164b2f2b8649f3c0b",  # 0.1.22: guard
    "6ce163138409ddf5d05ba4f2ac9e3f0158afd95d14e95dbb1b4ed720a2ef5660",  # 0.1.22 to 0.1.26: guard
})


def _shape(command: str) -> str:
    return _KIT_CALL.sub(r"\1 hook <name>", command)


def _is_kit_hook(h: dict) -> bool:
    """Whether a hook is one the kit wrote, this version or an earlier one: its
    whole command is a kit version's, not merely the CLI's path in it."""
    c = h.get("command")
    return isinstance(c, str) and hashlib.sha256(_shape(c.strip()).encode("utf-8")).hexdigest() in KIT_COMMANDS


def _check_hooks(settings: dict) -> None:
    if not isinstance(settings, dict):
        raise VendorError(f"{SETTINGS} must hold a JSON object")
    hooks = settings.get("hooks", {})
    if not isinstance(hooks, dict):
        raise VendorError(f'{SETTINGS}: "hooks" must be an object of event -> list of entries')
    for event, entries in hooks.items():
        if not isinstance(entries, list):
            raise VendorError(f"{SETTINGS}: hooks.{event} must be a list of entries")
        for i, e in enumerate(entries):
            if not isinstance(e, dict) or not isinstance(e.get("hooks"), list):
                raise VendorError(f'{SETTINGS}: hooks.{event}[{i}] must be an object with a "hooks" list')
            for j, h in enumerate(e["hooks"]):
                if not isinstance(h, dict):
                    raise VendorError(f"{SETTINGS}: hooks.{event}[{i}].hooks[{j}] must be an object")


def merge_hooks(settings: dict) -> dict:
    """The project's settings with the kit's hooks replacing any earlier kit hooks.
    Only the kit's commands are taken out of an entry; an entry is dropped only
    when that leaves it empty."""
    _check_hooks(settings)
    out = json.loads(json.dumps(settings))
    hooks = out.setdefault("hooks", {})
    for event in list(hooks):
        kept = []
        for entry in hooks[event]:
            mine = [h for h in entry["hooks"] if not _is_kit_hook(h)]
            if len(mine) == len(entry["hooks"]):
                kept.append(entry)
            elif mine:
                kept.append({**entry, "hooks": mine})
        hooks[event] = kept
    for event, entries in KIT_HOOKS.items():
        hooks.setdefault(event, []).extend(json.loads(json.dumps(entries)))
    for event in [e for e, v in hooks.items() if not v]:
        del hooks[event]
    return out


def _walk(src: Path, symlinks: list[str] | None):
    """Regular files under src, sorted; symlinks are skipped and noted, never followed."""
    for d, dirs, names in os.walk(src, followlinks=False):
        here = Path(d)
        for name in sorted(dirs):
            if (here / name).is_symlink() and symlinks is not None:
                symlinks.append(str(here / name))
        dirs[:] = sorted(x for x in dirs if x != "__pycache__" and not (here / x).is_symlink())
        for name in sorted(names):
            f = here / name
            if f.is_symlink():
                if symlinks is not None:
                    symlinks.append(str(f))
                continue
            if name.endswith(".pyc") or not f.is_file():
                continue
            yield f


def looks_like_kit(kit: Path) -> bool:
    return (kit / "skills").is_dir() and (kit / "scripts/workflow.py").is_file()


def plan(kit: Path, mattpocock: Path | None, symlinks: list[str] | None = None) -> dict[str, Path]:
    """Destination (relative to the project) -> source file."""
    if not looks_like_kit(kit):
        raise VendorError(f"{kit} doesn't look like the kit (no skills/ and scripts/workflow.py); pass --kit <the kit's checkout>")
    files: dict[str, Path] = {}

    def add_tree(src: Path, dst: str):
        for f in sorted(_walk(src, symlinks)):
            files[f"{dst}/{f.relative_to(src).as_posix()}"] = f

    for skill in sorted((kit / "skills").iterdir()):
        if skill.is_symlink():
            if symlinks is not None:
                symlinks.append(str(skill))
            continue
        if (skill / "SKILL.md").exists():
            add_tree(skill, f".claude/skills/{skill.name}")
    for agent in sorted((kit / "agents").glob("*.md")):
        files[f".claude/agents/{agent.name}"] = agent
    add_tree(kit / "scripts/workflow", ".claude/workflow/bin/workflow")
    files[".claude/workflow/bin/workflow.py"] = kit / "scripts/workflow.py"
    files[".claude/workflow/flow.md"] = kit / "docs/flow.md"
    for d in sorted((kit / "docs").glob("*.md")):
        if d.name not in SKIP_DOCS:
            files[f".claude/workflow/docs/{d.name}"] = d
    add_tree(kit / "templates", ".claude/workflow/templates")
    if (kit / "LICENSE").is_file():
        files[".claude/workflow/LICENSE"] = kit / "LICENSE"  # MIT: the notice travels with the copy
    if mattpocock:
        root = mattpocock.resolve()
        mf = mattpocock / ".claude-plugin/plugin.json"
        try:
            manifest = json.loads(mf.read_text())
        except (OSError, json.JSONDecodeError) as e:
            raise VendorError(f"{mf} can't be read ({e}); pass --mattpocock <a checkout of mattpocock/skills>") from e
        for rel in manifest.get("skills") or []:
            src = (mattpocock / rel).resolve()
            if not src.is_relative_to(root):
                raise VendorError(f"mattpocock skill {rel!r} resolves to {src}, outside the checkout {root}")
            if not (src / "SKILL.md").exists():
                raise VendorError(f"mattpocock skill {rel} has no SKILL.md")
            if (kit / "skills" / src.name).exists():
                continue  # the kit's own skill of that name wins
            add_tree(src, f".claude/skills/{src.name}")
        files[MP_NOTICE.as_posix()] = mattpocock / "LICENSE"
    return files


GIT_TIMEOUT = 30  # seconds, for `git rev-parse HEAD` in a checkout


def _git_sha(path: Path) -> tuple[str | None, str]:
    """The checkout's commit, or None and why, from what running `git` gave:
    it couldn't start (none on the PATH), didn't answer in GIT_TIMEOUT, or
    failed (not a git checkout). The lock records the commit as unknown rather
    than the command ending in a traceback (#333)."""
    done = proc.run(["git", "rev-parse", "HEAD"], cwd=path, timeout=GIT_TIMEOUT)
    if not done.started:
        return None, "git isn't on the PATH or won't start"
    if done.timed_out:
        return None, f"git didn't answer within {GIT_TIMEOUT} seconds"
    if done.code != 0:
        return None, "not a git checkout, or git can't read its commit"
    return done.out.decode("utf-8", errors="replace").strip(), ""


def pinned_mattpocock_sha(kit: Path) -> str | None:
    """The SHA the kit's marketplace pins the mattpocock-skills plugin at."""
    f = kit / ".claude-plugin/marketplace.json"
    try:
        data = json.loads(f.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    for p in data.get("plugins") or []:
        if isinstance(p, dict) and p.get("name") == MP_PLUGIN and isinstance(p.get("source"), dict):
            return p["source"].get("sha")
    return None


def read_lock(project: Path) -> dict | None:
    f = project / LOCK
    if not f.exists():
        return None
    try:
        lock = json.loads(f.read_text())
    except json.JSONDecodeError as e:
        raise VendorError(f"{f} is not valid JSON: {e}") from e
    if not isinstance(lock, dict) or not isinstance(lock.get("files"), dict):
        raise VendorError(f"{f} has no files map; restore it from git")
    return lock


def _write_lock(project: Path, lock: dict) -> None:
    (project / LOCK).parent.mkdir(parents=True, exist_ok=True)
    (project / LOCK).write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _ensure_ignored(project: Path) -> list[str]:
    """Add `.workflow/` (the evidence and run scratch) and `__pycache__/` (the hooks
    run `python3 -B`, but other scripts may not) to .gitignore; the lines added."""
    f = project / ".gitignore"
    text = f.read_text(encoding="utf-8") if f.exists() else ""
    have = {l.strip() for l in text.splitlines()}
    add = [line for line, forms in IGNORE_LINES.items() if not have & forms]
    if not add:
        return []
    if text and not text.endswith("\n"):
        text += "\n"
    f.write_text(text + "".join(l + "\n" for l in add), encoding="utf-8")
    return add


def _other_prompt_hooks(project: Path) -> list[str]:
    """The commands of UserPromptSubmit hooks that aren't the kit's."""
    out = []
    for rel in (SETTINGS, SETTINGS_LOCAL):
        hooks = _settings(project, rel).get("hooks")
        entries = hooks.get("UserPromptSubmit") if isinstance(hooks, dict) else None
        for e in entries if isinstance(entries, list) else []:
            for h in (e.get("hooks") if isinstance(e, dict) else None) or []:
                if isinstance(h, dict) and not _is_kit_hook(h):
                    out.append(f"{h.get('command') or h.get('type') or '?'} (in {rel})")
    return out


def _stale(project: Path, files: dict[str, Path], known: set[str]) -> list[str]:
    """Files in directories the kit owns (each of its skills, and the CLI, docs and
    templates) that it doesn't ship and the lock doesn't know: left from an
    earlier copy. Reported, never deleted."""
    dirs = set(OWNED_DIRS)
    for dst in files:
        parts = dst.split("/")
        if len(parts) > 3 and parts[:2] == [".claude", "skills"]:
            dirs.add("/".join(parts[:3]))
    out = []
    for d in sorted(dirs):
        root = project / d
        if not root.is_dir():
            continue
        for f in _walk(root, None):
            rel = f.relative_to(project).as_posix()
            if rel not in files and rel not in known and not rel.endswith(".new"):
                out.append(rel)
    return sorted(out)


def _clash_message(clashes: list[str]) -> list[str]:
    by_skill: dict[str, list[str]] = {}
    other: list[str] = []
    for dst in clashes:
        parts = dst.split("/")
        if len(parts) > 3 and parts[:2] == [".claude", "skills"]:
            by_skill.setdefault(parts[2], []).append(dst)
        else:
            other.append(dst)
    out = []
    for name, paths in by_skill.items():
        out.append(
            f"a skill of the same name already exists in .claude/skills/{name}/: rename the project's skill "
            f"directory, or pass --adopt to replace it ({', '.join(paths)})"
        )
    for dst in other:
        out.append(f"{dst} already exists and isn't the kit's: rename or move the project's file, or pass --adopt to replace it")
    return out


def install(
    kit: Path,
    project: Path,
    mattpocock: Path | None,
    update: bool = False,
    adopt: bool = False,
    strict_pin: bool = False,
    no_mattpocock: bool = False,
) -> dict:
    for rel in (SETTINGS, SETTINGS_LOCAL):
        if (_settings(project, rel).get("enabledPlugins") or {}).get(PLUGIN_KEY):
            raise VendorError(
                f"{rel} enables the {PLUGIN_KEY} plugin: pick one mode per project. "
                "Remove the plugin from enabledPlugins to vendor, or don't vendor."
            )
    settings = _settings(project)
    lock = read_lock(project)
    if lock and not update:
        raise VendorError("the kit is already vendored here; use `workflow vendor update`")
    if update and not lock:
        raise VendorError("nothing to update: the kit isn't vendored here yet")
    lock = lock or {}
    if mattpocock is not None and no_mattpocock:
        raise VendorError("give --mattpocock or --no-mattpocock, not both")
    if update and lock.get("mattpocock_sha") and mattpocock is None and not no_mattpocock:
        raise VendorError(
            f"the lock records Matt Pocock's skills (at {lock['mattpocock_sha']}); "
            "pass --mattpocock <checkout at SHA> so the update keeps them instead of removing them"
        )
    if not looks_like_kit(kit):
        raise VendorError(f"{kit} doesn't look like the kit (no skills/ and scripts/workflow.py); pass --kit <the kit's checkout>")
    warnings: list[str] = []
    if mattpocock:
        mp_state = "vendored"
    elif no_mattpocock or (update and lock.get("mattpocock_skills") == "declined"):
        mp_state = "declined"
    else:
        mp_state = "not_vendored"
        warnings.append(MP_MISSING)
    for cmd in _other_prompt_hooks(project):
        warnings.append(
            f"the project's settings already have a UserPromptSubmit hook, {cmd}: if it also puts the flow in "
            "context, sessions get it twice; remove it once the kit's context hook replaces it"
        )
    mp_sha = None
    if mattpocock:
        mp_sha, why = _git_sha(mattpocock)
        pinned = pinned_mattpocock_sha(kit)
        if pinned and mp_sha != pinned:
            warnings.append(
                f"the mattpocock checkout is at {mp_sha or f'an unknown commit ({why})'}, "
                f"but the kit pins {pinned} (.claude-plugin/marketplace.json)"
            )
    if strict_pin and warnings:
        raise VendorError(warnings[0] + "; check out the pinned SHA, or drop --strict-pin")

    # ---- plan everything; write nothing until it all checks out ----
    new_settings = merge_hooks(settings)
    symlinks: list[str] = []
    files = plan(kit, mattpocock, symlinks)
    old_files: dict[str, str] = dict(lock.get("files", {}))
    merged: dict[str, str] = dict(lock.get("merged", {}))
    pending: dict[str, str] = dict(lock.get("conflicts", {}))
    orphaned: dict[str, str] = dict(lock.get("orphaned", {}))
    keeps: dict[str, str] = dict(lock.get("kept", {}))
    missing = [f"{dst} (from {src})" for dst, src in files.items() if not src.is_file()]
    if missing:
        raise VendorError("the kit is missing files it should ship: " + "; ".join(missing))

    writes: list[str] = []  # to copy over
    conflicts: list[str] = []
    unchanged: list[str] = []
    kept: list[str] = []  # the project's edit, which the kit didn't change
    adopted: list[str] = []
    clashes: list[str] = []
    new_hash: dict[str, str] = {}
    for dst, src in files.items():
        target = project / dst
        h = new_hash[dst] = _hash(src)
        if not target.exists():
            writes.append(dst)
            continue
        cur = _hash(target)
        if cur == h:
            unchanged.append(dst)
            continue
        if dst in old_files:
            # The kit version the file came from: what a resolve merged in, else as written.
            kit_base = merged.get(dst, old_files[dst])
            edited = cur != kit_base
        elif dst in orphaned:
            kit_base, edited = orphaned[dst], cur != orphaned[dst]
        else:
            if adopt:
                adopted.append(dst)
                writes.append(dst)
            else:
                clashes.append(dst)
            continue
        if not edited:
            writes.append(dst)
        elif h == kit_base:
            kept.append(dst)
        else:
            conflicts.append(dst)
    if clashes:
        raise VendorError(
            "nothing was written: these are already in the project and aren't the kit's:\n- "
            + "\n- ".join(_clash_message(clashes))
        )

    removed: list[str] = []
    orphans: list[str] = []
    for dst, h in old_files.items():
        if dst in files:
            continue
        t = project / dst
        if not t.exists():
            continue
        if _hash(t) == merged.get(dst, h):
            removed.append(dst)
        else:
            orphans.append(dst)
    for dst, h in list(orphaned.items()):
        if dst in files:
            continue
        t = project / dst
        if not t.exists():
            del orphaned[dst]
        elif _hash(t) == h:
            removed.append(dst)

    stale = _stale(project, files, set(old_files) | set(orphaned)) if adopt else []

    # ---- write ----
    for dst in writes:
        target = project / dst
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(files[dst], target)
    for dst in conflicts:
        target = project / dst
        shutil.copyfile(files[dst], target.with_name(target.name + ".new"))
    # A <file>.new left from an earlier update whose file has no conflict now.
    for dst in set(files) | set(old_files) | set(orphaned) | set(pending):
        if dst in conflicts or dst + ".new" in files:
            continue
        stale_new = (project / dst).with_name(Path(dst).name + ".new")
        if stale_new.is_file() and not stale_new.is_symlink():
            stale_new.unlink()
    for dst in removed:
        (project / dst).unlink()
        orphaned.pop(dst, None)
    for dst in orphans:
        orphaned[dst] = merged.get(dst, old_files[dst])
    (project / SETTINGS).parent.mkdir(parents=True, exist_ok=True)
    (project / SETTINGS).write_text(json.dumps(new_settings, indent=2) + "\n", encoding="utf-8")
    ignored = _ensure_ignored(project)

    lock_files: dict[str, str] = {}
    new_merged: dict[str, str] = {}
    new_pending: dict[str, str] = {}
    new_keeps: dict[str, str] = {}
    # A deliberate edit to a file the kit dropped stays recorded while the file
    # is unchanged, so it is still kept if the kit adds the file back unchanged.
    for dst in orphaned:
        if dst not in files and dst in keeps and (project / dst).exists() and _hash(project / dst) == keeps[dst]:
            new_keeps[dst] = keeps[dst]
    for dst in files:
        if dst in kept or dst in conflicts:
            lock_files[dst] = old_files.get(dst) or orphaned[dst]
            if dst in merged:
                new_merged[dst] = merged[dst]
            if dst in conflicts:
                new_pending[dst] = new_hash[dst]
            elif dst in keeps and _hash(project / dst) == keeps[dst]:
                new_keeps[dst] = keeps[dst]  # still the deliberate edit, and the kit didn't change it
        else:
            lock_files[dst] = _hash(project / dst)
        orphaned.pop(dst, None)
    version = (kit / "VERSION").read_text().strip() if (kit / "VERSION").exists() else "unknown"
    new_lock = {
        "kit_version": version,
        "kit_sha": _git_sha(kit)[0],
        "mattpocock_sha": mp_sha if mattpocock else None,
        "mattpocock_skills": mp_state,
        "files": lock_files,
        "merged": new_merged,
        "conflicts": new_pending,
        "orphaned": orphaned,
        "kept": new_keeps,
    }
    _write_lock(project, new_lock)
    return {
        "version": version,
        "written": [d for d in writes if d not in adopted],
        "adopted": adopted,
        "unchanged": unchanged,
        "kept": kept,
        "conflicts": conflicts,
        "removed": removed,
        "orphaned": orphans,
        "stale": stale,
        "symlinks_skipped": symlinks,
        "gitignore_added": ignored,
        "warnings": warnings,
    }


def resolve(project: Path, path: str, keep: bool = False) -> dict:
    """A hand-merged conflict: record the file as the project's, with the kit
    version merged in, and delete <path>.new, so update stops reporting it.

    With keep: a deliberate local edit to a vendored file with no conflict,
    recorded as `kept` so `verify --strict` passes for it. Update leaves it while
    the kit doesn't change the file, and reports a conflict when it does."""
    lock = read_lock(project)
    if not lock:
        raise VendorError("the kit isn't vendored here (no .claude/workflow/lock.json)")
    p = Path(path)
    if p.is_absolute():
        try:
            p = p.resolve().relative_to(project.resolve())
        except ValueError:
            raise VendorError(f"{path} isn't inside the project {project}") from None
    dst = p.as_posix().removesuffix(".new")
    target = project / dst
    new = target.with_name(target.name + ".new")
    pending = lock.setdefault("conflicts", {})
    if dst not in lock["files"]:
        raise VendorError(f"{dst} isn't one of the kit's files in the lock")
    if not target.exists():
        raise VendorError(f"{dst} doesn't exist; restore it, or run `vendor update` again")
    if keep:
        if dst in pending or new.exists():
            raise VendorError(f"{dst} has a conflict: merge {dst}.new into it and run `vendor resolve {dst}`")
        cur = _hash(target)
        if cur == lock["files"][dst]:
            raise VendorError(f"{dst} is as the lock records it: there is no local edit to keep")
        lock.setdefault("kept", {})[dst] = cur
        _write_lock(project, lock)
        return {"kept": dst}
    kit_version = pending.pop(dst, None) or (_hash(new) if new.exists() else None)
    if kit_version is None:
        raise VendorError(
            f"{dst} has no conflict to resolve (no {dst}.new and none in the lock); "
            f"to keep a local edit, `vendor resolve --keep {dst}`"
        )
    lock["files"][dst] = _hash(target)
    lock.setdefault("merged", {})[dst] = kit_version
    (lock.get("kept") or {}).pop(dst, None)
    _write_lock(project, lock)
    if new.exists():
        new.unlink()
    return {"resolved": dst}


def _shown(v) -> str:
    """A value read from the settings, as JSON in ASCII: a control character or
    an escape sequence in it is printed escaped, never raw."""
    return json.dumps(v)


def _guard_differences(hooks: dict) -> list[str]:
    """How each kit hook on PreToolUse (the guard) differs from the entry this
    kit writes, one phrase each: its matcher and every field of the hook, its
    `timeout` and `onFailure` among them (#333). The guard blocking on a timeout
    is a safety rule ("The guard never fails open"), so a weaker entry is
    reported, not only a missing one. The project's own hooks beside it in its
    entry are left out."""
    want_entry = KIT_HOOKS["PreToolUse"][0]
    want = want_entry["hooks"][0]
    out = []
    entries = hooks.get("PreToolUse")
    for e in entries if isinstance(entries, list) else []:
        if not isinstance(e, dict) or not isinstance(e.get("hooks"), list):
            continue
        for h in e["hooks"]:
            if not isinstance(h, dict) or not _is_kit_hook(h):
                continue
            if e.get("matcher") != want_entry["matcher"]:
                out.append(f"its matcher is {_shown(e.get('matcher'))} (the kit writes {_shown(want_entry['matcher'])})")
            for key in ("timeout", "onFailure"):
                if key not in h:
                    out.append(f"it has no {key} (the kit writes {_shown(want[key])})")
                elif h[key] != want[key]:
                    unit = " seconds" if key == "timeout" and type(h[key]) in (int, float) else ""
                    out.append(f"its {key} is {_shown(h[key])}{unit} (the kit writes {_shown(want[key])})")
            if h.get("command") != want["command"]:
                out.append("its command isn't the one this kit writes")
            for key in sorted(set(h) | set(want)):
                if key in ("timeout", "onFailure", "command"):
                    continue
                if key not in want:
                    out.append(f"it has {_shown(key)}, which the kit doesn't write")
                elif key not in h:
                    out.append(f"it has no {_shown(key)} (the kit writes {_shown(want[key])})")
                elif h[key] != want[key]:
                    out.append(f"its {_shown(key)} is {_shown(h[key])} (the kit writes {_shown(want[key])})")
    return out


def verify(project: Path) -> dict:
    lock = read_lock(project)
    if not lock:
        raise VendorError("the kit isn't vendored here (no .claude/workflow/lock.json)")
    missing, changed, kept = [], [], []
    keeps = lock.get("kept") or {}
    for dst, h in lock["files"].items():
        t = project / dst
        if not t.exists():
            missing.append(dst)
            continue
        cur = _hash(t)
        if cur == h:
            continue
        if keeps.get(dst) == cur:
            kept.append(dst)
        else:
            changed.append(dst)
    settings = _settings(project)
    hooks = settings.get("hooks") if isinstance(settings.get("hooks"), dict) else {}
    hooks_ok = all(
        any(
            _is_kit_hook(h)
            for e in (hooks.get(ev) or [])
            if isinstance(e, dict)
            for h in (e.get("hooks") or [])
            if isinstance(h, dict)
        )
        for ev in KIT_HOOKS
    )
    plugin_too = any(
        (_settings(project, rel).get("enabledPlugins") or {}).get(PLUGIN_KEY) for rel in (SETTINGS, SETTINGS_LOCAL)
    )
    mp = lock.get("mattpocock_skills") or ("vendored" if lock.get("mattpocock_sha") else "not_vendored")
    return {
        "version": lock.get("kit_version"),
        "missing": missing,
        "changed": changed,
        "kept": kept,
        "mattpocock": mp,
        "conflicts": sorted(lock.get("conflicts") or {}),
        "orphaned": sorted(lock.get("orphaned") or {}),
        "hooks_ok": hooks_ok,
        "guard_differs": _guard_differences(hooks),
        "plugin_also_enabled": bool(plugin_too),
    }
