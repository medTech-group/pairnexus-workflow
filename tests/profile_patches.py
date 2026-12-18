"""Patches that get an awkward `project.repo` past the profile, for a test that
checks what a later step does with any repo it is given (#1045).

`profile.parse` checks a repo three ways, in this order: exactly one `/`
(its own check, never patched), no control character (`issues.has_control`,
through `issues.CC`, #821), and GitHub's `owner/name` (`profile.REPO`, #327).
"""

import re

from workflow import issues as issues_mod
from workflow import profile as profile_mod


def past_the_profile(monkeypatch) -> None:
    """Patch `issues.CC` and `profile.REPO`, so `profile.parse` takes any repo
    with exactly one `/`, as before #327: a control character, a backtick,
    U+202E, an empty owner or name (`acme/`, `/demo`, `/`). Its one-`/` check
    still refuses `acme`, `acme/de/mo` and `""`."""
    monkeypatch.setattr(issues_mod, "CC", re.compile(r"(?!)"))  # matches nothing: no control character
    monkeypatch.setattr(profile_mod, "REPO", re.compile(r"[^/]*/[^/]*"))  # any owner/name with one `/`
