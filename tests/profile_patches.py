"""Getting an awkward `project.repo` past the profile, for a test that checks
what the code does with any repo it is given.

The profile refuses a control character in `project.repo` since #821, through
`issues.has_control`, and any repo GitHub wouldn't name since #327, through
`profile.REPO`. Neither patch lets past a repo without exactly one `/`:
`profile.parse` refuses it before either check (#1042).
"""

import re

from workflow import issues as issues_mod
from workflow import profile as profile_mod


def past_the_control_check(monkeypatch) -> None:
    """`issues.CC` matches nothing, so `issues.has_control` passes every text."""
    monkeypatch.setattr(issues_mod, "CC", re.compile(r"(?!)"))


def past_the_profile(monkeypatch) -> None:
    """Both of the profile's checks on `project.repo` pass any `owner/name`
    with one `/`, as before #821 and #327."""
    past_the_control_check(monkeypatch)
    monkeypatch.setattr(profile_mod, "REPO", re.compile(r"[^/]+/[^/]+"))
