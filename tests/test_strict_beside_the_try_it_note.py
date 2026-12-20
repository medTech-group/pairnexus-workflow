"""#1119: `docs/enforcement.md` §5 says when `workflow doctor --strict` passes
on a project whose Previews group has the "Add try-it links" note: a note
never fails it, but another Previews line beside the note that is a gap or
"can't check" does, the `preview_urls` line among them. The wording is read
through `kit_text._read`, and checked against doctor: for each way a Previews
line beside the note can be a gap or "can't check", `doctor --json --strict`
exits 1, and with that line fine it exits 0. Seam 1 of #34, as
`test_doctor_previews.py` uses it: the CLI, with a temporary checkout."""

import json

import test_doctor_previews
from changelog_notes import entry as entry_of, since_0110
from kit_text import _read
from test_doctor import _doctor, _each_at_once
from test_doctor_previews import (
    DEV, NEW, SENSITIVE_UNSET, URLS_LEFT_OUT, URLS_OFF, URLS_ON, _previews, _section, _too_long_to_open, _with,
)

NOT_TOML = 'name = "notes\n'


def _previews_paragraph() -> str:
    """§5's Previews paragraph, from the kit's own `docs/enforcement.md`."""
    sec = _section(_read("docs/enforcement.md"), "5. Checking the set-up")
    (par,) = [p for p in sec.split("\n\n") if p.startswith("The Previews group")]
    return par


def test_enforcement_says_strict_fails_beside_the_note_when_another_previews_line_is_a_gap_or_cant_check():
    par = _previews_paragraph()
    assert ("is a note offering \"Add try-it links\" (`add_try_it_links`): `--strict` passes beside it only if no other "
            "Previews line, `preview_urls` among them, is a gap or \"can't check\"") in par, par
    # The `preview_urls` line's "can't check", which fails `--strict` as its gap does (#1118, #1122).
    # Only with a config found: with none found, a folder it can't list gives no line (#1122).
    assert "with a config found and none left on, a config it can't read or a folder it can't list is \"can't check\"" in par, par
    assert "so `--strict` passes" not in par, par  # the claim #1115's reviews found wrong


def _strict(tmp_path, roots):
    """`doctor --json --strict` for each root, in both wordings, at once:
    (root, env, exit code, report)."""
    calls = [(root, env) for root in roots for env in (NEW, DEV)]
    done = _each_at_once(tmp_path, _doctor, [(root, ("--json", "--strict"), {"env": env}) for root, env in calls])
    return [(root, env, p.returncode, json.loads(p.stdout)) for (root, env), p in zip(calls, done)]


def test_each_previews_line_beside_the_note_that_is_a_gap_or_cant_check_fails_strict(tmp_path):
    cases = {
        # The `preview_urls` gap: a config leaving Cloudflare's setting on, or turning it on.
        _with(tmp_path, "urls-on", SENSITIVE_UNSET, {"wrangler.toml": URLS_ON}): "gap",
        _with(tmp_path, "urls-left-out", SENSITIVE_UNSET, {"wrangler.toml": URLS_LEFT_OUT}): "gap",
        # "Can't check": the root config that isn't TOML, a config below it that isn't, a folder it can't list.
        _with(tmp_path, "root-unread", SENSITIVE_UNSET, {"wrangler.toml": NOT_TOML}): "cant_check",
        _with(tmp_path, "below-unread", SENSITIVE_UNSET, {"wrangler.toml": URLS_OFF, "apps/api/wrangler.toml": NOT_TOML}): "cant_check",
    }
    unlisted = _with(tmp_path, "unlisted", SENSITIVE_UNSET, {"wrangler.toml": URLS_OFF})
    _too_long_to_open(unlisted, URLS_OFF)
    cases[unlisted] = "cant_check"
    fine = _with(tmp_path, "urls-off", SENSITIVE_UNSET, {"wrangler.toml": URLS_OFF})
    for root, env, code, r in _strict(tmp_path, [*cases, fine]):
        lines = _previews(r)
        note = lines.pop("previews.setup")
        assert note["status"] == "note" and note["offer"] == "add_try_it_links", (root, note)
        # Beside the note the group's only other line is `preview_urls`.
        assert set(lines) == {"previews.preview_urls"}, (root, sorted(lines))
        # Nothing outside the Previews group fails `--strict`, so the exit code is the Previews line's.
        others = [ln for ln in r["lines"] if ln["group"] != "Previews" and ln["status"] in ("gap", "cant_check")]
        assert not others, (root, others)
        want = cases.get(root, "fine")
        assert lines["previews.preview_urls"]["status"] == want, (root, env, lines)
        assert (code, r["strict_ok"]) == ((0, True) if root == fine else (1, False)), (root, env, code, lines)


def test_the_previews_helpers_are_test_doctor_previews_own():
    # Reuse, not copies (`docs/architecture/README.md`).
    for name in ("NEW", "DEV", "SENSITIVE_UNSET", "_previews", "_section"):
        assert globals().get(name) is getattr(test_doctor_previews, name), name


def test_changelog_notes_1119_under_unreleased():
    entry = entry_of("#1119", since_0110())
    assert "`docs/enforcement.md`" in entry and "`--strict`" in entry and "`preview_urls`" in entry, entry
    assert "52,370 to 52,411" in entry and "`VERSION` is unchanged" in entry, entry
    assert "`tests/test_strict_beside_the_try_it_note.py`" in entry, entry
