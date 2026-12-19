"""Gather every hook command a kit version wrote into a project's settings
(#1056), for `commands.json` beside this file.

It reads the kit's own history: each commit that changed anything under
`scripts/` on any branch fetched, and every release tag, through
`git archive`, then imports that commit's `workflow.vendor` in a separate
`python3 -I` and asks it for the hooks it writes (`_kit_hooks()`, or
`KIT_HOOKS` in versions without it). It needs the full history
(`git fetch --unshallow`, `git fetch --tags`), and takes a few minutes.

    python3 tests/fixtures/kit_hooks/gather.py > tests/fixtures/kit_hooks/commands.json

Each entry gives the command as written, the events it was written on, and
the first release tag that wrote it (or `null`, for a command no release
wrote, only a commit on the way to one), oldest first.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ASK = (
    "import json,sys;sys.path.insert(0,'scripts');from workflow import vendor as v;"
    "h=v._kit_hooks() if hasattr(v,'_kit_hooks') else v.KIT_HOOKS;"
    "print(json.dumps({ev:[k['command'] for e in es for k in e['hooks']] for ev,es in h.items()}))"
)


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def _written(commit: str) -> dict[str, list[str]]:
    """The commands the kit at `commit` writes, by event; {} where it can't say."""
    d = tempfile.mkdtemp()
    try:
        tar = subprocess.run(["git", "-C", str(ROOT), "archive", commit, "scripts"], capture_output=True)
        if tar.returncode:
            return {}
        subprocess.run(["tar", "-x", "-C", d], input=tar.stdout, check=True)
        r = subprocess.run(
            [sys.executable, "-I", "-c", ASK], cwd=d, capture_output=True, text=True,
            env={"PATH": os.environ.get("PATH", ""), "HOME": d},
        )
        return json.loads(r.stdout) if r.returncode == 0 else {}
    finally:
        shutil.rmtree(d)


def _version(tag: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", tag))


def main() -> int:
    tags = sorted(_git("tag", "--list", "v*").split(), key=_version)
    commits = _git("rev-list", "--all", "--full-history", "--reverse", "--", "scripts/").split()
    found: dict[str, dict] = {}
    for tag in tags:
        for event, cmds in _written(tag).items():
            for cmd in cmds:
                e = found.setdefault(cmd, {"command": cmd, "events": [], "first_release": tag})
                if event not in e["events"]:
                    e["events"].append(event)
    for commit in commits:
        for event, cmds in _written(commit).items():
            for cmd in cmds:
                e = found.setdefault(cmd, {"command": cmd, "events": [], "first_release": None})
                if event not in e["events"]:
                    e["events"].append(event)
    order = {t: i for i, t in enumerate(tags)}
    out = sorted(found.values(), key=lambda e: (e["first_release"] is None, order.get(e["first_release"], 0)))
    json.dump(out, sys.stdout, indent=1)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
