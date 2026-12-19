"""Doctor masks credentials in `gh`'s error text before it reaches a report
(#326): the guard's masks (a URL's `user:password@`, a token variable's value,
an `Authorization`/`Bearer` header) and GitHub's token shapes on their own,
through one masking function the guard and doctor share, applied before the
text is cut to length. Seam: `workflow doctor` with a fake `gh` that fails, as
doctor's other tests run it. The tokens here are made up."""

import pytest

from test_doctor import _bin, _doctor, _lines, _report, gh_routes
from test_doctor_github import _protected

from workflow import doctor, guard, masks

# GitHub's token shapes: `ghp_` and the rest with 36 characters, a fine-grained
# `github_pat_` with 82.
TOKENS = {
    "ghp_": "ghp_" + "Ab1Cd2Ef3Gh4Ij5Kl6Mn7Op8Qr9St0Uv1Wx2Y",
    "gho_": "gho_" + "Zz9Yy8Xx7Ww6Vv5Uu4Tt3Ss2Rr1Qq0Pp9Oo8N",
    "ghu_": "ghu_" + "Mm1Nn2Oo3Pp4Qq5Rr6Ss7Tt8Uu9Vv0Ww1Xx2Y",
    "ghs_": "ghs_" + "Ll0Kk9Jj8Ii7Hh6Gg5Ff4Ee3Dd2Cc1Bb0Aa9Z",
    "ghr_": "ghr_" + "Qa2Ws3Ed4Rf5Tg6Yh7Uj8Ik9Ol0Pz1Xc2Vb3N",
    "github_pat_": "github_pat_" + "11ABCDEFG0" + "a1B2c3D4e5F6g7H8i9J0" * 3 + "_" + "k1L2m3N4o5P",
}

# (the error text `gh` prints, the secret in it that must never be shown)
CASES = [
    *((f"gh: Bad credentials for {tok} (HTTP 403)", tok) for tok in TOKENS.values()),
    ("gh: fetch https://someone:Pa55w0rdHere@github.com/acme/demo.git failed (HTTP 403)", "Pa55w0rdHere"),
    ("gh: GH_TOKEN=n0tAReal-Value123 was refused (HTTP 403)", "n0tAReal-Value123"),
    ("gh: request with Authorization: token Xy7Secret9Value refused (HTTP 403)", "Xy7Secret9Value"),
    ("gh: request with Authorization: Bearer Bz4Secret8Value refused (HTTP 403)", "Bz4Secret8Value"),
]
IDS = [*(f"token {k}" for k in TOKENS), "url credentials", "token variable", "authorization header", "bearer header"]


def _failing_gh(stderr):
    import fake_gh

    routes = gh_routes()
    routes["repos/acme/demo/rulesets"] = fake_gh.reply(exit=1, stderr=stderr)
    return routes


def _squashed(text):
    """The text with all its whitespace taken out, so a token the text report
    wrapped over two lines is still found."""
    return "".join(text.split())


@pytest.mark.parametrize("stderr, secret", CASES, ids=IDS)
def test_a_failing_gh_never_shows_a_credential_in_the_json_report(tmp_path, stderr, secret):
    path = _bin(tmp_path, gh=_failing_gh(stderr))
    for experience in ("developer", "new"):
        r = _report(tmp_path, _protected(tmp_path / experience), path=path, env={"WORKFLOW_EXPERIENCE": experience})
        ln = _lines(r)["github.ruleset"]
        assert ln["status"] == "cant_check", ln
        if experience == "developer":
            assert "…" in ln["message"], ln  # the error text is still shown, masked
        for line in r["lines"]:
            for value in line.values():
                assert secret not in str(value), line


@pytest.mark.parametrize("stderr, secret", CASES, ids=IDS)
def test_a_failing_gh_never_shows_a_credential_in_the_text_report(tmp_path, stderr, secret):
    p = _doctor(tmp_path, _protected(tmp_path), path=_bin(tmp_path, gh=_failing_gh(stderr)), env={"WORKFLOW_EXPERIENCE": "developer"})
    assert p.returncode == 0, p.stderr
    assert "HTTP 403" in p.stdout
    assert secret not in _squashed(p.stdout + p.stderr)


@pytest.mark.parametrize("kind", list(TOKENS))
def test_a_token_across_the_cut_is_masked(tmp_path, kind):
    tok = TOKENS[kind]
    # The token starts a few characters before the 120th, so a cut before
    # masking would leave its start in the report.
    stderr = "gh: HTTP 403 " + "x" * 90 + " " + tok
    assert stderr.index(tok) + len(kind) + 2 < 120 < stderr.index(tok) + len(tok)
    r = _report(tmp_path, _protected(tmp_path), path=_bin(tmp_path, gh=_failing_gh(stderr)), env={"WORKFLOW_EXPERIENCE": "developer"})
    msg = _lines(r)["github.ruleset"]["message"]
    assert "x" * 50 in msg, msg  # the text is still there
    assert tok[: len(kind) + 2] not in msg and kind not in msg, msg


def test_a_url_password_across_the_cut_is_masked(tmp_path):
    stderr = "gh: HTTP 403 " + "x" * 90 + " https://someone:Pa55w0rdHereAndMore@github.com/acme/demo.git"
    r = _report(tmp_path, _protected(tmp_path), path=_bin(tmp_path, gh=_failing_gh(stderr)), env={"WORKFLOW_EXPERIENCE": "developer"})
    msg = _lines(r)["github.ruleset"]["message"]
    assert "Pa55" not in msg and "someone" not in msg, msg


def test_error_text_without_secrets_reads_as_before(tmp_path):
    stderr = "gh: Resource not accessible by integration (HTTP 403)"
    r = _report(tmp_path, _protected(tmp_path), path=_bin(tmp_path, gh=_failing_gh(stderr)), env={"WORKFLOW_EXPERIENCE": "developer"})
    assert stderr in _lines(r)["github.ruleset"]["message"]


# ---------- the one masking function ----------


@pytest.mark.parametrize("stderr, secret", CASES, ids=IDS)
def test_mask_hides_each_shape(stderr, secret):
    shown = masks.mask(stderr)
    assert secret not in shown and "…" in shown


# A token variable's value with no GitHub token shape, so only the token
# variable's mask can hide it: quoted with a space in it, after `=` with spaces
# round it, shell's and PowerShell's.
VARIABLES = [
    "$env:API_KEY = 'n0tAReal Value'; git status",
    '$env:GH_TOKEN = "n0tAReal Value"; git status',
    "$env:API_KEY='n0tAReal Value'; git status",
    'GH_TOKEN= "n0tAReal Value"',
    "GH_TOKEN= 'n0tAReal Value'",
    'GH_TOKEN="n0tAReal Value"',
    "API_KEY = n0tARealValue",
]


@pytest.mark.parametrize("text", VARIABLES)
def test_mask_hides_a_token_variables_value_of_any_shape(text):
    shown = masks.mask(text)
    assert "n0tAReal" not in shown and "Value" not in shown and "…" in shown, shown
    if "git status" in text:
        assert shown.endswith("; git status"), shown


# What can stand straight before a token in `gh`'s error text: a colour code,
# whose `m` is a letter, and encoded bytes in a URL.
GLUED = {"colour": "\x1b[31m", "encoded =": "a%3D", "encoded space": "Bearer%20", "encoded = after a name": "access_token%3D"}


@pytest.mark.parametrize("kind", list(TOKENS))
@pytest.mark.parametrize("before", list(GLUED.values()), ids=list(GLUED))
def test_mask_hides_a_whole_token_glued_to_the_text_before_it(before, kind):
    tok = TOKENS[kind]
    shown = masks.mask(f"gh: GET /x?q={before}{tok}\x1b[0m refused (HTTP 403)")
    assert tok[len(kind):] not in shown and kind not in shown, repr(shown)
    assert f"{before}…" in shown, repr(shown)


@pytest.mark.parametrize("text", ["gh: no branch laughs_x or weighs_more", "gh: no branch fix-nighr_fix", "gh: see xghp_abc123 and docghs_Notes"])
def test_mask_leaves_a_short_token_shape_glued_to_a_word(text):
    """A word that holds a token's start after a letter is shown as it is,
    unless it is as long as a whole token."""
    assert masks.mask(text) == text


@pytest.mark.parametrize("kind", list(TOKENS))
@pytest.mark.parametrize("before", list(GLUED.values()), ids=list(GLUED))
def test_doctor_never_shows_a_token_glued_to_the_text_before_it(tmp_path, before, kind):
    tok = TOKENS[kind]
    stderr = f"gh: GET https://api.github.com/x?q={before}{tok}\x1b[0m refused (HTTP 403)"
    start = tok[len(kind):][:12]  # within the 120-character cut, for every shape
    assert stderr.index(start) + len(start) < 120
    path = _bin(tmp_path, gh=_failing_gh(stderr))
    for experience in ("developer", "new"):
        r = _report(tmp_path, _protected(tmp_path / experience), path=path, env={"WORKFLOW_EXPERIENCE": experience})
        assert _lines(r)["github.ruleset"]["status"] == "cant_check"
        for line in r["lines"]:
            for value in line.values():
                assert start not in str(value), line
        p = _doctor(tmp_path, _protected(tmp_path / f"{experience}-text"), path=path, env={"WORKFLOW_EXPERIENCE": experience})
        assert p.returncode == 0, p.stderr
        assert start not in _squashed(p.stdout + p.stderr)


def test_mask_leaves_plain_text_and_is_idempotent():
    plain = "gh: Not Found (HTTP 404) for repos/acme/demo/rulesets; see ghp_ docs and github_pattern"
    assert masks.mask(plain) == plain
    for stderr, _ in CASES:
        once = masks.mask(stderr)
        assert masks.mask(once) == once


def test_the_guard_and_doctor_share_the_one_function():
    """No second copy: the guard's hand command and doctor's `gh` text mask
    through `masks.mask`, and neither keeps the regexes of its own."""
    import inspect

    assert "masks.mask(" in inspect.getsource(guard._hand_command)
    assert "masks.mask(" in inspect.getsource(doctor._scrubbed)
    for mod in (guard, doctor):
        for name in ("_URL_CREDENTIALS", "_SECRET_VARS", "_SECRET_HEADERS"):
            assert not hasattr(mod, name), (mod.__name__, name)


def test_a_url_password_across_the_first_cut_is_masked(tmp_path):
    """Doctor keeps the last three lines of a failing command's error, cut to
    600 characters, before it shows the last line: masking comes before that
    cut too, so a URL whose `@` falls past it shows none of its password."""
    last = "gh: HTTP 403 " + "x" * 50 + " https://someone:Pa55w0rdHereAndMore@github.com/acme/demo.git"
    stderr = "a" * 300 + "\n" + "b" * 200 + "\n" + last
    assert stderr.index("Pa55") < 600 < stderr.index("@github")
    r = _report(tmp_path, _protected(tmp_path), path=_bin(tmp_path, gh=_failing_gh(stderr)), env={"WORKFLOW_EXPERIENCE": "developer"})
    msg = _lines(r)["github.ruleset"]["message"]
    assert "x" * 50 in msg, msg
    assert "Pa55" not in msg and "someone" not in msg, msg


def test_the_page_with_the_masking_rule_covers_doctor():
    """The architecture page's rule that masking comes before the cut binds
    doctor's `_run` and `_scrubbed`, so the page covers `doctor.py`: a later
    change to doctor is pointed to the rule."""
    from conftest import KIT

    lines = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8").splitlines()
    (rule,) = [line for line in lines if line.startswith("- `masks.py`: text is masked before")]
    assert "doctor" in rule and "`_run`" in rule
    assert "Covers: scripts/workflow/doctor.py" in lines
    covers = [line for line in lines if line.startswith("Covers: ")]
    assert covers == sorted(covers)


# ---------- doctor, round 2 ----------

# (the error text `gh` prints, the secret in it that must never be shown)
DOCTOR_HEADERS = [
    ("gh: request with Authorization: S3cretValueX9q refused (HTTP 403)", "S3cretValueX9q"),
    ("gh: Authorization:S3cretValueX9q (HTTP 403)", "S3cretValueX9q"),
    ("gh: request with Authorization: OnlyLettersSecret refused (HTTP 403)", "OnlyLettersSecret"),
    ("gh: request with Authorization: Negotiate Ng9SecretValue refused (HTTP 403)", "Ng9SecretValue"),
    ("gh: request with Authorization: S3cretValueX9q\nrefused (HTTP 403)", "S3cretValueX9q"),
]
# The same, with three more.
DOCTOR_HEADERS_KEPT = [
    ("gh: request with Authorization: token Xy7Secret9Value refused (HTTP 403)", "Xy7Secret9Value"),
    ("gh: request with Authorization: Bearer Bz4Secret8Value refused (HTTP 403)", "Bz4Secret8Value"),
    ("gh: request with Authorization: Basic QmFzaWM6U2VjcmV0== refused (HTTP 403)", "QmFzaWM6U2VjcmV0"),
    *DOCTOR_HEADERS,
]


@pytest.mark.parametrize("stderr, secret", DOCTOR_HEADERS_KEPT, ids=[f"doctor {n}" for n in range(len(DOCTOR_HEADERS_KEPT))])
def test_doctor_mask_round_2_headers(stderr, secret):
    shown = masks.mask(stderr)
    assert secret not in shown and "Authorization:" in shown and "…" in shown, repr(shown)
    assert "(HTTP 403)" in shown, repr(shown)
    assert masks.mask(shown) == shown


@pytest.mark.parametrize("stderr, secret", DOCTOR_HEADERS, ids=[f"doctor {n}" for n in range(len(DOCTOR_HEADERS))])
def test_doctor_reports_round_2_headers(tmp_path, stderr, secret):
    path = _bin(tmp_path, gh=_failing_gh(stderr))
    for experience in ("developer", "new"):
        r = _report(tmp_path, _protected(tmp_path / experience), path=path, env={"WORKFLOW_EXPERIENCE": experience})
        assert _lines(r)["github.ruleset"]["status"] == "cant_check"
        for line in r["lines"]:
            for value in line.values():
                assert secret not in str(value), line
        p = _doctor(tmp_path, _protected(tmp_path / f"{experience}-text"), path=path, env={"WORKFLOW_EXPERIENCE": experience})
        assert p.returncode == 0, p.stderr
        assert secret not in _squashed(p.stdout + p.stderr)


def test_doctor_round_2_headers_in_the_guard(tmp_path):
    from test_guard_solo_github import API, act, on_disk

    r = act(on_disk(tmp_path, False), f"curl -X DELETE -H 'Authorization: S3cretValueX9q x' {API}/rulesets/42").reason
    assert "S3cretValueX9q" not in r and f"{API}/rulesets/42" in r, r


PAIRS = [(a, b) for a in TOKENS for b in TOKENS]


@pytest.mark.parametrize("before", ["", "m", "gh: x ", "\x1b[31m"], ids=["bare", "m", "words", "colour"])
@pytest.mark.parametrize("first, second", PAIRS, ids=[f"doctor {n}" for n in range(len(PAIRS))])
def test_doctor_mask_round_2_tokens(before, first, second):
    a, b = TOKENS[first], TOKENS[second]
    shown = masks.mask(f"{before}{a}{b} (HTTP 403)")
    for tok, kind in ((a, first), (b, second)):
        body = tok[len(kind):]
        for i in range(0, len(body) - 8, 4):
            assert body[i : i + 8] not in shown, repr(shown)
    assert shown.endswith(" (HTTP 403)") and masks.mask(shown) == shown, repr(shown)


def test_doctor_mask_round_2_tokens_after_a_dash():
    body = "11ABCDEFG0a1B2c3D4e5F6g7H8i9J0"
    assert body not in masks.mask(f"x -gho_github_pat_{body}")


DOCTOR_TOKENS = [
    ("\x1b[31m", "ghs_", "ghu_"),
    ("", "ghp_", "gho_"),
    ("m", "ghp_", "github_pat_"),
]


@pytest.mark.parametrize("before, first, second", DOCTOR_TOKENS, ids=[f"doctor {n}" for n in range(len(DOCTOR_TOKENS))])
def test_doctor_reports_round_2_tokens(tmp_path, before, first, second):
    a, b = TOKENS[first], TOKENS[second]
    stderr = f"gh: bad {before}{a}{b} (HTTP 403)"
    start = b[len(second):][:12]  # within the 120-character cut
    assert stderr.index(start) + len(start) < 120
    path = _bin(tmp_path, gh=_failing_gh(stderr))
    for experience in ("developer", "new"):
        r = _report(tmp_path, _protected(tmp_path / experience), path=path, env={"WORKFLOW_EXPERIENCE": experience})
        assert _lines(r)["github.ruleset"]["status"] == "cant_check"
        for line in r["lines"]:
            for value in line.values():
                assert start not in str(value), line
        p = _doctor(tmp_path, _protected(tmp_path / f"{experience}-text"), path=path, env={"WORKFLOW_EXPERIENCE": experience})
        assert p.returncode == 0, p.stderr
        assert start not in _squashed(p.stdout + p.stderr)


# ---------- round 3 ----------


def test_the_guards_authorization_header_mask_keeps_the_scheme_word(tmp_path):
    """The guard's command to run by hand reads as before: a known scheme word
    stays, so whoever runs it knows what to put back; only the value is `…`."""
    from test_guard_solo_github import API, act, on_disk

    solo = on_disk(tmp_path, False)
    r = act(solo, f"curl -X DELETE -H 'Authorization: token abc123' {API}/rulesets/42").reason
    assert "Authorization: token …" in r and "abc123" not in r, r
    r = act(solo, f'curl -X DELETE -H "Authorization: Bearer $GITHUB_TOKEN" {API}/rulesets/42').reason
    assert "Authorization: Bearer …" in r and "GITHUB_TOKEN" not in r, r


@pytest.mark.parametrize(
    "text, shown",
    [
        ("curl -H 'Authorization: Basic QmFzaWM6U2VjcmV0==' x", "curl -H 'Authorization: Basic …' x"),
        ('git -c http.extraHeader="Authorization: Bearer tok_abcdef123456" fetch', 'git -c http.extraHeader="Authorization: Bearer …" fetch'),
        ("curl -H 'authorization: TOKEN abc123' x", "curl -H 'authorization: TOKEN …' x"),
    ],
)
def test_the_authorization_header_mask_keeps_a_known_scheme_word(text, shown):
    assert masks.mask(text) == shown
    assert masks.mask(shown) == shown


# (the text, the secret in it that must never be shown)
GUARD_HEADERS = [
    ("curl -H 'Authorization: Token2 S3cretVal' https://api.github.com/x", "S3cretVal"),
    ("curl -H 'Authorization: api_key S3cretVal' https://api.github.com/x", "S3cretVal"),
]


@pytest.mark.parametrize("text, secret", GUARD_HEADERS, ids=[f"guard {n}" for n in range(len(GUARD_HEADERS))])
def test_guard_mask_round_3_headers(tmp_path, text, secret):
    from test_guard_solo_github import API, act, on_disk

    shown = masks.mask(text)
    assert secret not in shown and "Authorization: …" in shown and "https://api.github.com/x" in shown, repr(shown)
    assert masks.mask(shown) == shown
    cmd = text.replace("https://api.github.com/x", f"{API}/rulesets/42").replace("curl ", "curl -X DELETE ")
    r = act(on_disk(tmp_path, False), cmd).reason
    assert secret not in r and f"{API}/rulesets/42" in r, r


DOCTOR_HEADERS_3 = [
    ("gh: request with Authorization: OAuth2 S3cretValueX9q refused (HTTP 403)", "S3cretValueX9q"),
    ("gh: request with Authorization: AWS4-HMAC-SHA256 Credential=… Signature=SigSecret123 refused (HTTP 403)", "SigSecret123"),
    (
        "gh: Authorization: AWS4-HMAC-SHA256 Credential=AKIDEXAMPLE/20150830/us-east-1/iam/aws4_request, "
        "SignedHeaders=host;x-amz-date, Signature=5d672d79c15b13162d9279b0855cfba6 (HTTP 403)",
        "5d672d79c15b",
    ),
    ("gh: request with Authorization: SCRAM-SHA-256 data=ScramSecret99 refused (HTTP 403)", "ScramSecret99"),
]


@pytest.mark.parametrize("stderr, secret", DOCTOR_HEADERS_3, ids=[f"doctor {n}" for n in range(len(DOCTOR_HEADERS_3))])
def test_doctor_mask_round_3_headers(stderr, secret):
    shown = masks.mask(stderr)
    assert secret not in shown and "Authorization: …" in shown and "(HTTP 403)" in shown, repr(shown)
    assert masks.mask(shown) == shown


@pytest.mark.parametrize("stderr, secret", DOCTOR_HEADERS_3[:1] + DOCTOR_HEADERS_3[3:], ids=["doctor 0", "doctor 3"])
def test_doctor_reports_round_3_headers(tmp_path, stderr, secret):
    path = _bin(tmp_path, gh=_failing_gh(stderr))
    for experience in ("developer", "new"):
        r = _report(tmp_path, _protected(tmp_path / experience), path=path, env={"WORKFLOW_EXPERIENCE": experience})
        assert _lines(r)["github.ruleset"]["status"] == "cant_check"
        for line in r["lines"]:
            for value in line.values():
                assert secret not in str(value), line
        p = _doctor(tmp_path, _protected(tmp_path / f"{experience}-text"), path=path, env={"WORKFLOW_EXPERIENCE": experience})
        assert p.returncode == 0, p.stderr
        assert secret not in _squashed(p.stdout + p.stderr)


# (the text, the secret in it that must never be shown)
DOCTOR_CONFIG = [
    ("http.https://github.com/.extraheader=AUTHORIZATION: basic eC1hY2Nlc3MtdG9rZW46c2VjcmV0", "eC1hY2Nlc3MtdG9rZW46c2VjcmV0"),
    ("git -c http.extraheader=Authorization: token S3cretX9 fetch", "S3cretX9"),
    ("git -c http.extraheader=AUTHORIZATION:basic S3cretX9 fetch", "S3cretX9"),
    ('git -c "http.extraheader=AUTHORIZATION: basic S3cretX9" fetch', "S3cretX9"),
    ("git -c http.extraheader=Authorization:S3cretX9 fetch", "S3cretX9"),
    ("git -c http.extraheader=Bearer S3cretValueX9q fetch", "S3cretValueX9q"),
    ("git -c http.extraheader=S3cretValueX9q fetch", "S3cretValueX9q"),
]


@pytest.mark.parametrize("text, secret", DOCTOR_CONFIG, ids=[f"doctor {n}" for n in range(len(DOCTOR_CONFIG))])
def test_doctor_mask_round_3_config(text, secret):
    shown = masks.mask(text)
    assert secret not in shown and "…" in shown, repr(shown)
    assert masks.mask(shown) == shown
    if text.endswith(" fetch") and "Authorization:S3cretX9" not in text:  # a known scheme word: the rest reads as before
        assert shown.endswith(" fetch"), repr(shown)


DOCTOR_CONFIG_REPORTED = [
    ("gh: git -c http.extraheader=AUTHORIZATION: basic eC1hY2Nlc3MtdG9rZW46U2VjcmV0VmFsdWU5OQ failed (HTTP 403)", "eC1hY2Nlc3MtdG9rZW46U2VjcmV0VmFsdWU5OQ"),
    ("gh: git -c http.extraheader=Authorization: token S3cretValueX9q failed (HTTP 403)", "S3cretValueX9q"),
    ("gh: git -c http.extraheader=Bearer S3cretValueX9q failed (HTTP 403)", "S3cretValueX9q"),
    ("gh: git -c http.https://github.com/.extraheader=AUTHORIZATION: basic eC1hY2Nlc3MtdG9rZW46U2Vj failed (HTTP 403)", "eC1hY2Nlc3MtdG9rZW46U2Vj"),
]


@pytest.mark.parametrize("stderr, secret", DOCTOR_CONFIG_REPORTED, ids=[f"doctor {n}" for n in range(len(DOCTOR_CONFIG_REPORTED))])
def test_doctor_reports_round_3_config(tmp_path, stderr, secret):
    path = _bin(tmp_path, gh=_failing_gh(stderr))
    for experience in ("developer", "new"):
        r = _report(tmp_path, _protected(tmp_path / experience), path=path, env={"WORKFLOW_EXPERIENCE": experience})
        assert _lines(r)["github.ruleset"]["status"] == "cant_check"
        for line in r["lines"]:
            for value in line.values():
                assert secret not in str(value), line
        p = _doctor(tmp_path, _protected(tmp_path / f"{experience}-text"), path=path, env={"WORKFLOW_EXPERIENCE": experience})
        assert p.returncode == 0, p.stderr
        assert secret not in _squashed(p.stdout + p.stderr)
