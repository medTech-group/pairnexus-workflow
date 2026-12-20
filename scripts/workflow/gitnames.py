"""What git names, read the one way: a full commit id, and the variables that
name which repository git reads.

`is_commit_id` checks that a text is a full commit id (#1093): 40 hex digits
(SHA-1), and, with `sha256`, 64 (SHA-256); lower case, as git prints one, and,
with `any_case`, upper case too. Each reader says what it accepts, so a reader
that took only SHA-1, or only lower case, still does. The kit's modules that
read a full commit id check through it (`vendor`, `guard`, `doctor`,
`handoff`, `merge`, `reviews`, and, since #1161, `state` and `cli`) rather
than a pattern of their own. `previews.is_sha`, which takes a short id, is
another check, and the release gate's script, outside the kit, keeps its own
pattern (#1162).
`GIT_REPO_ENV` is the one set of the git variables that name which repository
git reads (#1100): `vendor` leaves them out of the environment it runs git in,
and the guard reads a command that sets one as reading another repository.

It imports nothing from the kit, so every module can import it.
"""

from __future__ import annotations

import re

# The four checks, each written out in ASCII ranges, with no flag that could
# change which characters a range takes.
_IDS = {
    (False, False): re.compile(r"[0-9a-f]{40}"),
    (True, False): re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}"),
    (False, True): re.compile(r"[0-9a-fA-F]{40}"),
    (True, True): re.compile(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}"),
}

GIT_REPO_ENV = frozenset({"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"})


def is_commit_id(text, *, sha256: bool = False, any_case: bool = False) -> bool:
    """Whether `text` is a full commit id: a string of 40 hex digits, or 64
    with `sha256`, in lower case, or either case with `any_case`. Nothing
    else is: no space or line break around it, no other digits, no bytes."""
    return isinstance(text, str) and _IDS[bool(sha256), bool(any_case)].fullmatch(text) is not None
