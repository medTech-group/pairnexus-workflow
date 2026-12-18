"""Masking credentials in text the kit shows.

`mask` is the kit's one masking function (#326): the guard masks the command it
asks someone to run by hand with it, and doctor masks every piece of `gh` text
it reports with it, before cutting that text to length, so a token cut in half
is still masked. Each credential becomes `…`:

- a URL's `user:password@` (`https://…@github.com/…`);
- a token variable's value (`GH_TOKEN=…`, `$env:API_KEY = …`);
- an `Authorization:` or `Bearer` header's value, and git's `extraheader=`;
- GitHub's token shapes on their own: `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`
  and `github_pat_` followed by their characters.

Masking text already masked changes nothing.
"""

from __future__ import annotations

import re

# A URL's user:password@ (or a token as the user).
_URL_CREDENTIALS = re.compile(r"(?<=://)[^/\s@'\"]+@")
# A token variable's value, quoted or not, shell's and PowerShell's.
_SECRET_VARS = re.compile(r"(?i)\b(\w*(?:TOKEN|SECRET|PASSWORD|PASSWD|API_KEY|CREDENTIALS?)\w*)([ \t]+=[ \t]*|=(?:[ \t]+(?=['\"]))?)(?:'[^']*'|\"[^\"]*\"|\S+)")
# A header's value: `Authorization: [scheme] <value>`, `Bearer <value>`, git's `extraheader=<value>`.
# A known scheme word stays (`Authorization: token …`), so whoever runs the
# guard's command by hand knows what to put back. Any other first word becomes
# `…` with the word after it (one a credential can start with: not `(HTTP 403)`,
# nor on the next line) and any `name=value` words after those. A value
# already `…` is left as it is. A header after git's `extraheader=` is masked
# as that header.
_SCHEMES = r"(?:token|bearer|basic|digest|negotiate)"
_VALUE = r"[^\s\"']+"
_SECRET_HEADERS = re.compile(
    rf"(?i)(?:(authorization:\s*)(?:({_SCHEMES}\s+){_VALUE}"
    rf"|(?!…){_VALUE}(?:[ \t]+[\w$.~+/-][^\s\"']*)?(?:[ \t]+[\w-]+=[^\s\"']*)*)"
    rf"|(bearer\s+|extraheader=(?![\"']?(?:authorization:|bearer\s))){_VALUE})"
)
# GitHub's token shapes, wherever they stand: a classic or app token
# (`ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`) and a fine-grained one (`github_pat_`),
# however many of their characters are there; and one with at least 30 of
# them, whatever stands straight before it (a colour code's `m`, an encoded
# byte), while a short one after a letter or digit is a word's part, shown.
_GH_CHAR = r"(?:(?!gh[pousr]_|github_pat_)[A-Za-z0-9])"
_GITHUB_TOKENS = re.compile(
    rf"(?<![A-Za-z0-9])(?:gh[pousr]_{_GH_CHAR}+|github_pat_[A-Za-z0-9_]+)"
    rf"|gh[pousr]_{_GH_CHAR}{{30,}}|github_pat_[A-Za-z0-9_]{{30,}}"
)


def mask(text: str) -> str:
    """`text` with each credential in it as `…`."""
    text = _URL_CREDENTIALS.sub("…@", text)
    text = _SECRET_VARS.sub(r"\1\2…", text)
    text = _SECRET_HEADERS.sub(r"\1\2\3…", text)
    return _GITHUB_TOKENS.sub("…", text)
