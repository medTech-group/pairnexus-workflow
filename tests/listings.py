"""Run a skill's `gh api … --jq '…'` listing on sample issues, without GitHub.

`build-ticket` §3 gives listings as `gh api` commands with a `--jq` filter
(this ticket's own fix tickets, the "Known defects" issue). A test checks one
by running its filter with `jq` on one page of issues, as the API lists them.
"""

import json
import subprocess


def jq_prints(command: str, issues: list[dict], tmp_path) -> list[str]:
    """The lines the `--jq` filter of `command` prints for `issues`, one page."""
    jq = command.split("--jq '", 1)[1].rsplit("'", 1)[0]
    page = tmp_path / "page.json"
    page.write_text(json.dumps(issues))
    return subprocess.run(["jq", "-r", jq, str(page)], capture_output=True, text=True, check=True).stdout.splitlines()
