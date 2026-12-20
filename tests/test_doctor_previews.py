"""#115: `workflow doctor`'s Previews group (#41's doctor lines) and the
`add_try_it_links` offer. Seam 1 of #34, as #58's tests use it: the CLI, with
a temporary checkout, its profile and its Wrangler config, and the fake
`python3`, `claude` and `gh` of test_doctor.py."""

import inspect
import json
import os
import re
import shutil
import time
import tomllib
import types

from changelog_notes import since_0110
from conftest import KIT
from test_doctor import HEALTHY, RUN, _doctor, _each_at_once, _entries, _lines, _project, _report, _unchanged_after_doctor
from test_doctor_old_python import _old_report
from workflow import doctor, profile, vendor

NEW = {"WORKFLOW_EXPERIENCE": "new"}
DEV = {"WORKFLOW_EXPERIENCE": "developer"}
PAGE = KIT / "docs/previews.md"
SENSITIVE = '[sensitive]\ndescription = "phone numbers"\npatterns = ["\\\\b\\\\d{3}-\\\\d{3}-\\\\d{4}\\\\b"]\n'
ON = HEALTHY + "[previews]\non = true\n"
OFF = HEALTHY + "[previews]\non = false\n"
# A notes app's Wrangler config, with the block and without it.
WITH_BLOCK = 'name = "notes"\nmain = "src/index.ts"\nworkers_dev = false\npreview_urls = true\n\n[previews]\n'
NO_BLOCK = 'name = "notes"\nmain = "src/index.ts"\nworkers_dev = false\n'
JSONC = '// the notes app\n{\n  "name": "notes",\n  "workers_dev": false,\n  "previews": {}\n}\n'


def _with(tmp_path, name, profile=HEALTHY, files=None, vendored=True, page=True):
    """A checkout under tmp_path/name with `profile` and `files` (name:
    text) at its root. With `page`, a vendored one has the page where `vendor
    install` puts it."""
    root = _project(tmp_path / name, profile=profile, vendored=vendored)
    for rel, text in (files or {}).items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    if vendored and page:
        (root / ".claude/workflow/docs").mkdir(parents=True)
        shutil.copy(PAGE, root / ".claude/workflow/docs/previews.md")
    return root


def _previews(report):
    return {ln["id"]: ln for ln in report["lines"] if ln["group"] == "Previews"}


def _reports(tmp_path, calls):
    """`--json` reports for each (root, args, env) at once."""
    return _each_at_once(tmp_path, _report, [(root, args, {"env": env}) for root, args, env in calls])


def _both(tmp_path, root, *args):
    """The report in both wordings."""
    return _reports(tmp_path, [(root, args, NEW), (root, args, DEV)])


# ---------- with `[previews] on = true`: the `[previews]` block ----------


def test_on_with_no_previews_block_in_wrangler_toml_is_a_gap_and_with_it_fine(tmp_path):
    without = _with(tmp_path, "without", ON, {"wrangler.toml": NO_BLOCK})
    with_ = _with(tmp_path, "with", ON, {"wrangler.toml": WITH_BLOCK})
    new, dev, ok_new, ok_dev = _reports(tmp_path, [(without, (), NEW), (without, (), DEV), (with_, (), NEW), (with_, (), DEV)])
    for r in (new, dev):
        line = _previews(r)["previews.setup"]
        assert line["status"] == "gap", line
        assert "`[previews]`" in line["message"] and "wrangler.toml" in line["message"]
        # The fix names the page and the failure Cloudflare shows without the block.
        assert "`.claude/workflow/docs/previews.md`" in line["fix"] and "step 6" in line["fix"]
        assert "missing a `previews` block" in line["fix"]
        assert line["offer"] is None
        assert r["strict_ok"] is False
    for key in ("message", "fix"):  # worded by experience
        assert _previews(new)["previews.setup"][key] != _previews(dev)["previews.setup"][key]
    for r in (ok_new, ok_dev):
        line = _previews(r)["previews.setup"]
        assert line["status"] == "fine", line
        assert line["fix"] == "" and line["offer"] is None
        assert r["strict_ok"] is True, r["lines"]


def test_on_with_no_previews_block_is_a_gap_in_the_text_report_too(tmp_path):
    without = _with(tmp_path, "without", ON, {"wrangler.toml": NO_BLOCK})
    with_ = _with(tmp_path, "with", ON, {"wrangler.toml": WITH_BLOCK})
    gap, fine = _each_at_once(tmp_path, _doctor, [(without, (), {"env": NEW}), (with_, ("--strict",), {"env": NEW})])
    assert gap.returncode == 0, gap.stderr
    out = gap.stdout.splitlines()
    assert "Previews" in out
    assert any(e.startswith("[gap]") and "`[previews]`" in e and "Fix:" in e and "docs/previews.md" in e for e in _entries(gap.stdout)), gap.stdout
    assert fine.returncode == 0, fine.stdout
    assert any(e.startswith("[fine]") and "`[previews]`" in e for e in _entries(fine.stdout)), fine.stdout


def test_on_with_no_wrangler_config_at_all_is_a_gap(tmp_path):
    root = _with(tmp_path, "none", ON)
    for r in _both(tmp_path, root):
        line = _previews(r)["previews.setup"]
        assert line["status"] == "gap", line
        assert "wrangler.toml" in line["message"] and "root" in line["message"]
        assert "wrangler.json or wrangler.jsonc" in line["message"] or "(`wrangler.toml`)" in line["message"]
        # It searched the folders below the root too, so it never says only "at the root" (#331).
        assert "at the project's root" not in line["message"] and "at the root," not in line["message"]
        assert "below" in line["message"], line
        assert "docs/previews.md" in line["fix"] and "missing a `previews` block" in line["fix"]


def test_a_previews_key_that_isnt_a_block_is_a_gap(tmp_path):
    root = _with(tmp_path, "key", ON, {"wrangler.toml": 'name = "notes"\npreviews = true\n'})
    line = _previews(_report(tmp_path, root))["previews.setup"]
    assert line["status"] == "gap", line


def test_a_wrangler_toml_that_isnt_toml_or_isnt_a_file_cant_be_checked(tmp_path):
    bad = _with(tmp_path, "bad", ON, {"wrangler.toml": 'name = "notes\n[previews\n'})
    folder = _with(tmp_path, "folder", ON)
    (folder / "wrangler.toml").mkdir()
    dangling = _with(tmp_path, "dangling", ON)
    (dangling / "wrangler.toml").symlink_to(dangling / "nowhere.toml")
    calls = [(root, (), env) for root in (bad, folder, dangling) for env in (NEW, DEV)]
    for (root, _, env), r in zip(calls, _reports(tmp_path, calls)):
        line = _previews(r)["previews.setup"]
        assert line["status"] == "cant_check", (root, line)
        assert "wrangler.toml" in line["message"] and line["fix"]
        # Only a file that isn't TOML is told to read as TOML.
        assert ("TOML" in line["fix"]) == (root == bad), (root, line)
        if env == NEW:
            assert "line " not in line["message"]  # the parser's detail is the developer's


def test_the_block_check_reads_its_wrangler_toml_through_the_one_reader(tmp_path, monkeypatch):
    # "Reuse, not copies": the `[previews]` block check and the `preview_urls` line share `_wrangler_data`.
    from workflow.profile import Experience

    i = doctor.Inputs(root=tmp_path, kit_root=KIT, profile=None, profile_error=None, experience=Experience(None, "unknown"))
    read = []

    def fake(i_, rel):
        read.append(rel)
        return ({"previews": {}}, None) if rel == "apps/web/wrangler.toml" else (None, doctor.Words("it isn't valid TOML", "it isn't valid TOML (x)"))

    monkeypatch.setattr(doctor, "_wrangler_data", fake)
    assert doctor._previews_block(i, "the page", ["apps/web/wrangler.toml"]).status == "fine"
    assert read == ["apps/web/wrangler.toml"]
    line = doctor._previews_block(i, "the page", ["wrangler.toml"])
    assert line.status == "cant_check" and "TOML" in line.fix.new and "(x)" in line.message.developer, line
    assert "(x)" not in line.message.new


# ---------- `wrangler.json` and `wrangler.jsonc` ----------


def test_wrangler_json_or_jsonc_cant_be_checked_with_a_fix_naming_the_key(tmp_path):
    json_root = _with(tmp_path, "json", ON, {"wrangler.json": json.dumps({"name": "notes", "previews": {}})})
    jsonc_root = _with(tmp_path, "jsonc", ON, {"wrangler.jsonc": JSONC})
    # Beside a wrangler.toml, Wrangler reads the JSON one first, so the TOML one can't settle it.
    both = _with(tmp_path, "both", ON, {"wrangler.toml": WITH_BLOCK, "wrangler.json": "{}"})
    calls = [(root, (), env) for root in (json_root, jsonc_root, both) for env in (NEW, DEV)]
    reports = _reports(tmp_path, calls)
    for (root, _, env), r in zip(calls, reports):
        line = _previews(r)["previews.setup"]
        assert line["status"] == "cant_check", (root, line)
        name = "wrangler.jsonc" if root == jsonc_root else "wrangler.json"
        assert name in line["message"], line
        assert '"previews"' in line["fix"] and "docs/previews.md" in line["fix"], line


# ---------- `[sensitive]` patterns: `access` ----------


def test_sensitive_patterns_with_on_and_access_not_true_is_a_gap(tmp_path):
    no_access = _with(tmp_path, "no-access", HEALTHY + SENSITIVE + "[previews]\non = true\n", {"wrangler.toml": WITH_BLOCK})
    access_false = _with(tmp_path, "access-false", HEALTHY + SENSITIVE + "[previews]\non = true\naccess = false\n", {"wrangler.toml": WITH_BLOCK})
    calls = [(root, (), env) for root in (no_access, access_false) for env in (NEW, DEV)]
    for r in _reports(tmp_path, calls):
        line = _previews(r)["previews.access"]
        assert line["status"] == "gap", line
        assert "Access" in line["message"] and "`access = true`" in line["message"] + line["fix"]
        assert "docs/previews.md" in line["fix"] and "step 7" in line["fix"]
        # Without Access, the profile alone changes nothing on Cloudflare: the links go off there too.
        assert "`preview_urls = false`" in line["fix"] and "Preview URLs off" in line["fix"]
        # With Access, the links go on in the Wrangler config too (step 7).
        assert "`preview_urls = true`" in line["fix"]
        # `profile check` refuses that profile too, and says so on its own line.
        assert _lines(r)["kit.profile"]["status"] == "gap"


def test_a_profile_refused_for_access_with_no_wrangler_config_still_says_so(tmp_path):
    root = _with(tmp_path, "no-config", HEALTHY + SENSITIVE + "[previews]\non = true\n")
    p = _previews(_report(tmp_path, root))
    assert p["previews.access"]["status"] == "gap", p
    assert "previews.setup" not in p  # nothing to wait on the profile for: no Wrangler config


def test_a_profile_refused_for_another_reason_first_shows_no_access_gap(tmp_path):
    # `profile check` names the first mistake it finds; the Access line repeats only that refusal.
    root = _with(tmp_path, "other", HEALTHY + '[ui]\nexplorer = "nope"\n' + SENSITIVE + "[previews]\non = true\n", {"wrangler.toml": WITH_BLOCK})
    r = _report(tmp_path, root)
    assert "ui.explorer" in _lines(r)["kit.profile"]["message"]
    assert "previews.access" not in _previews(r)
    assert _previews(r)["previews.setup"]["status"] == "cant_check"


def test_sensitive_patterns_with_on_and_access_true_relies_on_the_owners_word(tmp_path):
    root = _with(tmp_path, "access", HEALTHY + SENSITIVE + "[previews]\non = true\naccess = true\n", {"wrangler.toml": WITH_BLOCK})
    for r in _both(tmp_path, root):
        p = _previews(r)
        assert p["previews.setup"]["status"] == "fine", p
        assert p["previews.access"]["status"] == "fine", p
        assert "can't check" in p["previews.access"]["message"]
        assert r["strict_ok"] is True, r["lines"]


def test_sensitive_patterns_without_previews_on_say_nothing_about_access(tmp_path):
    off = _with(tmp_path, "off", HEALTHY + SENSITIVE + "[previews]\non = false\n", {"wrangler.toml": NO_BLOCK})
    none = _with(tmp_path, "none", HEALTHY + SENSITIVE, {"wrangler.toml": NO_BLOCK})
    for r in _reports(tmp_path, [(off, (), NEW), (none, (), NEW)]):
        assert "previews.access" not in _previews(r), r["lines"]


# ---------- `preview_urls` on a sensitive project with previews off (#331) ----------
#
# Wrangler's docs: with `preview_urls` left out, "Wrangler does not change an
# existing setting", and a new Worker's follows `workers_dev`: so only
# `preview_urls = false` keeps a sensitive project's pull requests off public links.

SENSITIVE_OFF = HEALTHY + SENSITIVE + "[previews]\non = false\n"
SENSITIVE_UNSET = HEALTHY + SENSITIVE  # no [previews] section at all
URLS_ON = 'name = "notes"\nmain = "src/index.ts"\nworkers_dev = false\npreview_urls = true\n'
URLS_OFF = 'name = "notes"\nmain = "src/index.ts"\nworkers_dev = false\npreview_urls = false\n'
URLS_LEFT_OUT = 'name = "notes"\nmain = "src/index.ts"\nworkers_dev = false\n'


def _urls(report):
    return _previews(report).get("previews.preview_urls")


def test_preview_urls_true_with_previews_off_on_a_sensitive_project_is_a_gap_naming_the_file(tmp_path):
    off = _with(tmp_path, "off", SENSITIVE_OFF, {"wrangler.toml": URLS_ON})
    unset = _with(tmp_path, "unset", SENSITIVE_UNSET, {"wrangler.toml": URLS_ON})
    calls = [(root, (), env) for root in (off, unset) for env in (NEW, DEV)]
    reports = _reports(tmp_path, calls)
    for (root, _, env), r in zip(calls, reports):
        line = _urls(r)
        assert line is not None and line["status"] == "gap", (root, r["lines"])
        assert "`wrangler.toml`" in line["message"] and "preview_urls" in line["message"], line
        assert "`preview_urls = false`" in line["fix"] and "docs/previews.md" in line["fix"], line
        assert "Access" in line["fix"] and "step 7" in line["fix"], line
        assert line["offer"] is None
        assert r["strict_ok"] is False
    for key in ("message", "fix"):  # worded by experience
        assert _urls(reports[0])[key] != _urls(reports[1])[key]


def test_preview_urls_false_on_the_same_project_is_no_gap(tmp_path):
    off = _with(tmp_path, "off", SENSITIVE_OFF, {"wrangler.toml": URLS_OFF})
    unset = _with(tmp_path, "unset", SENSITIVE_UNSET, {"wrangler.toml": URLS_OFF})
    calls = [(root, ("--strict",), env) for root in (off, unset) for env in (NEW, DEV)]
    for (root, _, _), r in zip(calls, _reports(tmp_path, calls)):
        line = _urls(r)
        assert line is not None and line["status"] == "fine", (root, r["lines"])
        assert "`wrangler.toml`" in line["message"] and line["fix"] == ""
        assert [ln for ln in r["lines"] if ln["group"] == "Previews" and ln["status"] == "gap"] == []
        assert r["strict_ok"] is True, r["lines"]


def test_preview_urls_left_out_is_left_to_wranglers_default_and_a_gap(tmp_path):
    root = _with(tmp_path, "left-out", SENSITIVE_OFF, {"wrangler.toml": URLS_LEFT_OUT})
    for r in _both(tmp_path, root):
        line = _urls(r)
        assert line["status"] == "gap", line
        assert "`wrangler.toml`" in line["message"], line
        assert "`preview_urls = false`" in line["fix"]


def test_an_environment_leaving_preview_urls_on_is_a_gap(tmp_path):
    on = URLS_OFF + '\n[env.staging]\nname = "notes-staging"\npreview_urls = true\n\n[env.live]\nname = "notes-live"\n'
    other = URLS_OFF + '\n[env.x]\npreview_urls = "false"\n'  # only `false` is false
    roots = (_with(tmp_path, "env", SENSITIVE_OFF, {"wrangler.toml": on}), _with(tmp_path, "other", SENSITIVE_OFF, {"wrangler.toml": other}))
    calls = [(root, (), env) for root in roots for env in (NEW, DEV)]
    for (root, _, _), r in zip(calls, _reports(tmp_path, calls)):
        line = _urls(r)
        assert line["status"] == "gap" and "`wrangler.toml`" in line["message"], (root, line)
    # An environment that sets nothing inherits the top's `false`.
    quiet = _with(tmp_path, "quiet", SENSITIVE_OFF, {"wrangler.toml": URLS_OFF + '\n[env.live]\nname = "notes-live"\n'})
    assert _urls(_report(tmp_path, quiet))["status"] == "fine"


# ---------- #1121: what each config named does with `preview_urls`, in its own notation ----------


def test_the_gap_says_what_leaves_preview_urls_on_at_each_configs_top(tmp_path):
    # `true`, left out (Wrangler then keeps Cloudflare's setting), or another value: a string `"false"` is never `false`.
    files = {"wrangler.toml": URLS_ON, "apps/a/wrangler.toml": URLS_LEFT_OUT,
             "apps/b/wrangler.toml": URLS_OFF.replace("= false", '= "false"'),
             "apps/c/wrangler.json": json.dumps({"name": "c", "preview_urls": True}),
             "apps/d/wrangler.jsonc": '{"name": "d", "preview_urls": "false",}',
             "apps/e/wrangler.json": json.dumps({"name": "e"})}
    root = _with(tmp_path, "tops", SENSITIVE_OFF, files)
    new, dev = (_urls(r) for r in _both(tmp_path, root))
    for line in (new, dev):
        assert line["status"] == "gap", line
    msg = new["message"]
    assert "`wrangler.toml` says `preview_urls = true`" in msg, msg
    assert ("`apps/a/wrangler.toml` leaves `preview_urls` out, so Wrangler leaves the setting on Cloudflare as it is"
            in msg), msg
    assert "`apps/b/wrangler.toml` sets `preview_urls` to something other than `false`" in msg, msg
    # A JSON config's setting is worded as JSON writes it.
    assert '`apps/c/wrangler.json` says `"preview_urls": true`' in msg, msg
    assert '`apps/d/wrangler.jsonc` sets `"preview_urls"` to something other than `false`' in msg, msg
    assert '`apps/e/wrangler.json` leaves `"preview_urls"` out' in msg, msg
    assert "turns" not in msg, msg  # only `true` turns it on, and only an environment's is worded so
    msg = dev["message"]
    assert "`wrangler.toml` (`preview_urls = true`)" in msg, msg
    assert "`apps/a/wrangler.toml` (no `preview_urls`: Wrangler keeps Cloudflare's setting" in msg, msg
    assert "`apps/b/wrangler.toml` (`preview_urls` not false)" in msg, msg
    assert '`apps/c/wrangler.json` (`"preview_urls": true`)' in msg, msg
    assert '`apps/d/wrangler.jsonc` (`"preview_urls"` not false)' in msg, msg
    assert '`apps/e/wrangler.json` (no `"preview_urls"`' in msg, msg


def test_each_environment_is_worded_by_its_value_in_its_configs_notation(tmp_path):
    # Round 1 of #1115: an environment's `"false"` (a string) was worded as turning it on, and a JSON
    # config's environment was named in TOML's notation.
    toml = _with(tmp_path, "toml", SENSITIVE_OFF, {"wrangler.toml": URLS_OFF + (
        '\n[env.x]\npreview_urls = "false"\n\n[env.y]\npreview_urls = true\n\n[env.z]\npreview_urls = false\n\n[env.w]\nname = "w"\n')})
    data = {"preview_urls": False, "env": {"live": {"preview_urls": True}, "beta": {"preview_urls": "false"},
                                           "off": {"preview_urls": False}, "quiet": {"name": "q"}}}
    json_ = _with(tmp_path, "json", SENSITIVE_OFF, {"wrangler.json": json.dumps(data)})
    t_new, t_dev, j_new, j_dev = (_urls(r) for r in _reports(tmp_path, [(toml, (), NEW), (toml, (), DEV), (json_, (), NEW), (json_, (), DEV)]))
    for line in (t_new, t_dev, j_new, j_dev):
        assert line["status"] == "gap", line
    msg = t_new["message"]
    assert "turns `preview_urls` on in the environment `[env.y]`" in msg, msg
    assert "sets `preview_urls` to something other than `false` in the environment `[env.x]`" in msg, msg
    assert "on in the environment `[env.x]`" not in msg, msg
    for line in (t_new, t_dev):  # the top says `false`: not named; an environment saying `false` or nothing isn't either
        assert "says `preview_urls = true`" not in line["message"] and "(`preview_urls = true`" not in line["message"], line
        assert "[env.z]" not in line["message"] and "[env.w]" not in line["message"], line
    assert "`[env.y]`: `preview_urls = true`" in t_dev["message"] and "`[env.x]`: `preview_urls` not false" in t_dev["message"], t_dev
    # A JSON config names its environments as JSON does, never as TOML's tables.
    for line in (j_new, j_dev):
        assert "[env." not in line["message"], line
        for name in ("off", "quiet"):
            assert f'"{name}"' not in line["message"], line
    msg = j_new["message"]
    assert 'turns `"preview_urls"` on in the environment `"env": {"live": …}`' in msg, msg
    assert 'sets `"preview_urls"` to something other than `false` in the environment `"env": {"beta": …}`' in msg, msg
    assert 'on in the environment `"env": {"beta": …}`' not in msg, msg
    msg = j_dev["message"]
    assert '`"env": {"live": …}`: `"preview_urls": true`' in msg and '`"env": {"beta": …}`: `"preview_urls"` not false' in msg, msg
    assert t_new["message"] != t_dev["message"] and j_new["message"] != j_dev["message"]  # worded by experience


def test_a_toml_environment_name_that_isnt_a_bare_key_is_quoted(tmp_path):
    # Round 2 of #1115: `[env.a.b]` would be another table, and `[env.my env]` and `[env.]` aren't TOML.
    text = URLS_OFF + "".join(f'\n[env.{key}]\npreview_urls = true\n' for key in ('"a.b"', '"my env"', '""', 'ok-1_A', '"q\\"t"', '"bq`x"'))
    root = _with(tmp_path, "quoted", SENSITIVE_OFF, {"wrangler.toml": text})
    for line in (_urls(r) for r in _both(tmp_path, root)):
        msg = line["message"]
        for shown in ('`[env."a.b"]`', '`[env."my env"]`', '`[env.""]`', "`[env.ok-1_A]`", '`[env."q\\"t"]`', '`[env."bq\\u0060x"]`'):
            assert shown in msg, (shown, msg)
        assert "[env.a.b]" not in msg and "[env.my env]" not in msg and "[env.]" not in msg, msg


def test_a_backtick_in_a_json_environment_name_is_written_u0060(tmp_path):
    # Round 1 of #1121: as in TOML, so the name stays in its code span.
    root = _with(tmp_path, "tick", SENSITIVE_OFF,
                 {"wrangler.json": json.dumps({"preview_urls": False, "env": {"bq`x": {"preview_urls": True}}})})
    for line in (_urls(r) for r in _both(tmp_path, root)):
        assert '`"env": {"bq\\u0060x": …}`' in line["message"], line


def test_an_environment_name_holding_a_control_character_is_escaped_once(tmp_path):
    # Round 2 of #1115: a JSON name holding a control character showed a literal backslash (escaped twice).
    # Round 1 of #1121: one past U+FFFF that can't be printed (a tag, a private-use one) is TOML's `\UXXXXXXXX`,
    # never JSON's surrogate pair, which TOML can't read back.
    wide = ("a\\U000E0067b", "\\U000F0000", "tag\\U000E0067")
    # One that can be printed (an emoji) shows as it is.
    text = URLS_OFF + "".join(f'\n[env."{k}"]\npreview_urls = true\n' for k in ("a\\u001bb\\tc", "x\U0001F600") + wide)
    toml = _with(tmp_path, "toml", SENSITIVE_OFF, {"wrangler.toml": text})
    json_ = _with(tmp_path, "json", SENSITIVE_OFF,
                  {"wrangler.json": json.dumps({"preview_urls": False, "env": {"a\x1bb\tc\\d\"e\u200bf": {"preview_urls": True},
                                                            "tag\U000E0067": {"preview_urls": True}}})})
    t_new, t_dev, j_new, j_dev = (_urls(r) for r in _reports(tmp_path, [(toml, (), NEW), (toml, (), DEV), (json_, (), NEW), (json_, (), DEV)]))
    for line in (t_new, t_dev):
        assert '`[env."a\\u001bb\\tc"]`' in line["message"], line
        for k in wide:
            assert f'`[env."{k}"]`' in line["message"], (k, line)
        assert '`[env."x\U0001F600"]`' in line["message"], line
        # Each table it names reads back as the config's own environment.
        shown = re.findall(r"`(\[env\.[^`]*\])`", line["message"])
        assert sorted(k for s in shown for k in tomllib.loads(s + "\nx = 1")["env"]) == sorted(tomllib.loads(text)["env"]), line
    for line in (j_new, j_dev):
        assert '`"env": {"a\\u001bb\\tc\\\\d\\"e\\u200bf": …}`' in line["message"], line
        assert '`"env": {"tag\\udb40\\udc67": …}`' in line["message"], line  # JSON's own notation for it
    for line in (t_new, t_dev, j_new, j_dev):
        assert "\\\\u" not in line["message"] and "\x1b" not in line["message"] and "\\^" not in line["message"], line


def test_the_fix_names_environments_in_the_notation_of_the_configs_it_names(tmp_path):
    # Round 2 of #1115: the developer fix said "`[env.*]` included" for a JSON-only config.
    toml = _with(tmp_path, "toml", SENSITIVE_OFF, {"wrangler.toml": URLS_ON})
    json_ = _with(tmp_path, "json", SENSITIVE_OFF, {"wrangler.json": json.dumps({"preview_urls": True})})
    both = _with(tmp_path, "both", SENSITIVE_OFF, {"apps/a/wrangler.toml": URLS_ON, "apps/b/wrangler.jsonc": '{"preview_urls": true}'})
    # A JSON config that is off isn't named, so the fix keeps to TOML's notation.
    toml_named = _with(tmp_path, "toml-named", SENSITIVE_OFF,
                       {"wrangler.toml": URLS_ON, "apps/b/wrangler.json": json.dumps({"preview_urls": False})})
    calls = [(root, (), env) for root in (toml, json_, both, toml_named) for env in (NEW, DEV)]
    got = dict(zip([(root, env["WORKFLOW_EXPERIENCE"]) for root, _, env in calls], (_urls(r) for r in _reports(tmp_path, calls))))
    for root in (toml, toml_named):
        for env in ("new", "developer"):
            fix = got[root, env]["fix"]
            assert "[env.*]" in fix and "`preview_urls = false`" in fix, fix
            assert '"env"' not in fix and '"preview_urls"' not in fix, fix
    for env in ("new", "developer"):
        fix = got[json_, env]["fix"]
        assert "[env." not in fix and "`preview_urls = false`" not in fix, fix
        assert '`"preview_urls": false`' in fix and '`"env"`' in fix, fix
        fix = got[both, env]["fix"]
        assert "[env.*]" in fix and '`"env"`' in fix and "`preview_urls = false`" in fix and '`"preview_urls": false`' in fix, fix
    for root in (toml, json_, both):
        assert got[root, "new"]["fix"] != got[root, "developer"]["fix"]


def test_preview_urls_is_read_in_json_and_jsonc_configs(tmp_path):
    on_json = _with(tmp_path, "on-json", SENSITIVE_OFF, {"wrangler.json": json.dumps({"name": "notes", "preview_urls": True})})
    off_json = _with(tmp_path, "off-json", SENSITIVE_OFF, {"wrangler.json": json.dumps({"name": "notes", "preview_urls": False})})
    # JSONC: comments of both kinds, a `//` inside a string, and trailing commas.
    jsonc = ('// the notes app\n{\n  "name": "notes", /* the Worker */\n  "main": "https://x//y.ts",\n'
             '  "preview_urls": false,\n  "env": {"live": {"name": "notes-live",},},\n}\n')
    off_jsonc = _with(tmp_path, "off-jsonc", SENSITIVE_OFF, {"wrangler.jsonc": jsonc})
    on_jsonc = _with(tmp_path, "on-jsonc", SENSITIVE_OFF, {"wrangler.jsonc": jsonc.replace('"preview_urls": false', '"preview_urls": true')})
    calls = [(root, (), NEW) for root in (on_json, off_json, off_jsonc, on_jsonc)]
    a, b, c, d = _reports(tmp_path, calls)
    assert _urls(a)["status"] == "gap" and "`wrangler.json`" in _urls(a)["message"], _urls(a)
    assert _urls(b)["status"] == "fine", _urls(b)
    assert _urls(c)["status"] == "fine", _urls(c)
    assert _urls(d)["status"] == "gap" and "`wrangler.jsonc`" in _urls(d)["message"], _urls(d)


def test_a_jsonc_config_cut_off_in_a_string_is_read_in_one_pass():
    # 80 KB cut off inside a string of escaped quotes: well under a second, not one scan to the end per quote.
    text = '{"vars": {"CONFIG": "' + '\\"' * 40_000 + "\n"
    start = time.monotonic()
    out = doctor._jsonc_text(text)
    assert time.monotonic() - start < 1, "the JSONC reader scans the text more than once"
    assert out == text  # inside a string, nothing is touched
    # Trailing commas still go, after a comment too, but never inside a string.
    assert json.loads(doctor._jsonc_text('{"a": [1, 2, /* x */ ],\n "b": ",}", // y\n}')) == {"a": [1, 2], "b": ",}"}


def test_a_config_that_cant_be_read_for_preview_urls_cant_be_checked(tmp_path):
    # #1118: never counted as saying `false`, and never passed over: "can't check", naming it and why.
    bad = _with(tmp_path, "bad", SENSITIVE_OFF, {"wrangler.toml": 'name = "notes\n'})
    bad_json = _with(tmp_path, "bad-json", SENSITIVE_OFF, {"wrangler.jsonc": '{"name": '})
    beside_off = _with(tmp_path, "beside-off", SENSITIVE_OFF, {"wrangler.toml": URLS_OFF, "apps/api/wrangler.toml": "x = \n"})
    calls = [(root, (), env) for root in (bad, bad_json, beside_off) for env in (NEW, DEV)]
    named = {bad: ("`wrangler.toml`", "it isn't valid TOML"), bad_json: ("`wrangler.jsonc`", "it isn't valid JSON"),
             beside_off: ("`apps/api/wrangler.toml`", "it isn't valid TOML")}
    reports = _reports(tmp_path, calls)
    for (root, _, env), r in zip(calls, reports):
        line = _urls(r)
        assert line is not None and line["status"] == "cant_check", (root, r["lines"])
        name, why = named[root]
        assert f"{name} ({why}" in line["message"] and "preview_urls" in line["message"], line
        assert name in line["fix"] and "`preview_urls = false`" in line["fix"], line
        assert "docs/previews.md" in line["fix"] and "step 7" in line["fix"], line
        assert line["offer"] is None and r["strict_ok"] is False
    assert "`wrangler.toml`" not in _urls(reports[4])["message"], _urls(reports[4])  # the one that reads isn't named
    # The parser's detail is the developer's; the new wording keeps to plain words.
    assert "(at line" in _urls(reports[1])["message"] and "(at line" not in _urls(reports[0])["message"], reports[:2]
    for key in ("message", "fix"):  # worded by experience
        assert _urls(reports[0])[key] != _urls(reports[1])[key]


def test_the_cant_check_says_it_or_them_through_doctors_one_helper(tmp_path):
    one = _with(tmp_path, "one", SENSITIVE_OFF, {"apps/a/wrangler.toml": "x=\n"})
    two = _with(tmp_path, "two", SENSITIVE_OFF, {"apps/a/wrangler.toml": "x=\n", "apps/b/wrangler.json": "{"})
    o_new, o_dev, t_new, t_dev = (_urls(r) for r in _reports(tmp_path, [(one, (), NEW), (one, (), DEV), (two, (), NEW), (two, (), DEV)]))
    for line in (o_new, o_dev, t_new, t_dev):
        assert line["status"] == "cant_check", line
        assert "docs/previews.md" in line["fix"] and "step 7" in line["fix"], line
    assert "`apps/a/wrangler.toml` so Cloudflare can read it " in o_new["fix"], o_new
    assert "`apps/a/wrangler.toml`, `apps/b/wrangler.json` so Cloudflare can read them " in t_new["fix"], t_new
    for line in (t_new, t_dev):  # each named, with why
        assert "`apps/a/wrangler.toml` (it isn't valid TOML" in line["message"], line
        assert "`apps/b/wrangler.json` (it isn't valid JSON" in line["message"], line
    assert "this Wrangler config" in o_new["message"] and "these Wrangler configs" in t_new["message"], (o_new, t_new)
    # Chosen by count only through `_s`, never an inline choice (#1115's round 2).
    src = inspect.getsource(doctor._preview_urls_line)
    assert not re.search(r"""['"](?:it|them)['"]\s+if\b""", src) and "_s(len(unread), 'it', 'them')" in src


def test_a_config_that_cant_be_read_is_named_beside_the_gap(tmp_path):
    # One that reads with `preview_urls` on: still the gap, its message naming the one it couldn't read, and why.
    one = _with(tmp_path, "beside-on", SENSITIVE_OFF, {"wrangler.toml": URLS_ON, "apps/api/wrangler.toml": "x = \n"})
    two = _with(tmp_path, "beside-two", SENSITIVE_OFF,
                {"wrangler.toml": URLS_ON, "apps/api/wrangler.toml": "x = \n", "apps/web/wrangler.jsonc": "{"})
    o_new, o_dev, t_new, t_dev = (_urls(r) for r in _reports(tmp_path, [(one, (), NEW), (one, (), DEV), (two, (), NEW), (two, (), DEV)]))
    for line in (o_new, o_dev, t_new, t_dev):
        assert line["status"] == "gap", line
        assert "`wrangler.toml`" in line["message"] and "`apps/api/wrangler.toml` (it isn't valid TOML" in line["message"], line
        assert "`apps/api/wrangler.toml`" not in line["fix"], line  # the fix is the gap's: `preview_urls = false` where it's on
    for line in (t_new, t_dev):
        assert "`apps/web/wrangler.jsonc` (it isn't valid JSON" in line["message"], line
    assert "to check it too." in o_new["message"] and "to check them too." in t_new["message"], (o_new, t_new)
    assert o_new["message"] != o_dev["message"]


def test_preview_urls_is_left_alone_without_sensitive_patterns_or_with_previews_on(tmp_path):
    plain = _with(tmp_path, "plain", HEALTHY + "[previews]\non = false\n", {"wrangler.toml": URLS_ON})
    on = _with(tmp_path, "on", HEALTHY + SENSITIVE + "[previews]\non = true\naccess = true\n", {"wrangler.toml": WITH_BLOCK})
    for r in _reports(tmp_path, [(plain, (), NEW), (on, (), NEW)]):
        assert _urls(r) is None, r["lines"]


# ---------- Wrangler configs below the root (#331) ----------


def test_a_config_only_in_a_subdirectory_is_found_and_read(tmp_path):
    urls = _with(tmp_path, "urls", SENSITIVE_OFF, {"apps/web/wrangler.toml": URLS_ON})
    block = _with(tmp_path, "block", ON, {"apps/web/wrangler.toml": WITH_BLOCK})
    no_block = _with(tmp_path, "no-block", ON, {"apps/web/wrangler.toml": NO_BLOCK})
    a, b, c = _reports(tmp_path, [(urls, (), NEW), (block, (), NEW), (no_block, (), DEV)])
    assert _urls(a)["status"] == "gap" and "`apps/web/wrangler.toml`" in _urls(a)["message"], _urls(a)
    assert _previews(b)["previews.setup"]["status"] == "fine" and "apps/web/wrangler.toml" in _previews(b)["previews.setup"]["message"]
    assert _previews(c)["previews.setup"]["status"] == "gap" and "apps/web/wrangler.toml" in _previews(c)["previews.setup"]["message"]


def test_the_add_try_it_links_upgrade_is_named_only_beside_a_config_at_the_root(tmp_path):
    # upgrade-setup's "Add try-it links" needs a Wrangler config at the root, and stops without one.
    below = _with(tmp_path, "below", HEALTHY, {"apps/web/wrangler.jsonc": JSONC})
    at_root = _with(tmp_path, "at-root", HEALTHY, {"wrangler.toml": NO_BLOCK, "apps/web/wrangler.jsonc": JSONC})
    off_below = _with(tmp_path, "off-below", OFF, {"apps/web/wrangler.toml": NO_BLOCK})
    off_at_root = _with(tmp_path, "off-at-root", OFF, {"wrangler.toml": NO_BLOCK})
    urls_below = _with(tmp_path, "urls-below", SENSITIVE_UNSET, {"apps/web/wrangler.toml": URLS_ON})
    urls_at_root = _with(tmp_path, "urls-at-root", SENSITIVE_UNSET, {"wrangler.toml": URLS_ON})
    roots = (below, at_root, off_below, off_at_root, urls_below, urls_at_root)
    calls = [(root, (), env) for root in roots for env in (NEW, DEV)]
    got = {}
    for (root, _, env), r in zip(calls, _reports(tmp_path, calls)):
        got[root, env["WORKFLOW_EXPERIENCE"]] = _previews(r)
    for env in ("new", "developer"):
        # No section, a config only below the root: no offer, and no line, as before #331.
        assert "previews.setup" not in got[below, env], got[below, env]
        line = got[at_root, env]["previews.setup"]
        assert line["status"] == "note" and line["offer"] == "add_try_it_links" and "`wrangler.toml`" in line["message"], line
        # Turned off: the fix names the upgrade only beside a root config.
        assert "Add try-it links" not in got[off_below, env]["previews.setup"]["fix"], got[off_below, env]
        assert "Add try-it links" in got[off_at_root, env]["previews.setup"]["fix"], got[off_at_root, env]
        # The `preview_urls` gap: Access, for try-it links, only where the upgrade can run.
        assert "previews.setup" not in got[urls_below, env] and got[urls_below, env]["previews.preview_urls"]["status"] == "gap"
        assert "Access" not in got[urls_below, env]["previews.preview_urls"]["fix"], got[urls_below, env]
        assert got[urls_at_root, env]["previews.setup"]["offer"] == "add_try_it_links"
        assert "Access" in got[urls_at_root, env]["previews.preview_urls"]["fix"], got[urls_at_root, env]


def test_a_config_inside_node_modules_or_a_hidden_folder_is_not_found(tmp_path):
    files = {"node_modules/wrangler/templates/wrangler.toml": URLS_ON, "apps/web/node_modules/x/wrangler.json": "{}",
             ".git/wrangler.toml": URLS_ON, "apps/.cache/wrangler.jsonc": "{}"}
    plain = _with(tmp_path, "plain", HEALTHY, files)
    sensitive = _with(tmp_path, "sensitive", SENSITIVE_UNSET, files)
    on = _with(tmp_path, "on", ON, files)
    a, b, c = _reports(tmp_path, [(plain, (), NEW), (sensitive, (), NEW), (on, (), NEW)])
    assert _previews(a) == {} and _previews(b) == {}, (a["lines"], b["lines"])
    line = _previews(c)["previews.setup"]
    assert line["status"] == "gap" and "below" in line["message"], line  # the "no config" gap


def test_the_root_config_is_the_one_the_block_check_reads_and_every_config_is_read_for_preview_urls(tmp_path):
    # A root config reports as before, whatever is below it.
    root = _with(tmp_path, "root", ON, {"wrangler.toml": WITH_BLOCK, "apps/web/wrangler.toml": NO_BLOCK})
    line = _previews(_report(tmp_path, root))["previews.setup"]
    assert line["status"] == "fine" and "apps/web" not in line["message"], line
    # A JSON config below it neither: the block check reads only the root's folder.
    json_below = _with(tmp_path, "json-below", ON, {"wrangler.toml": WITH_BLOCK, "apps/web/wrangler.jsonc": JSONC})
    for r in _both(tmp_path, json_below):
        line = _previews(r)["previews.setup"]
        assert line["status"] == "fine" and "wrangler.toml" in line["message"], line
        assert "apps/web" not in line["message"], line
    # Every Worker's config can make public links: each is read for `preview_urls`.
    many = _with(tmp_path, "many", SENSITIVE_OFF, {"wrangler.toml": URLS_OFF, "apps/web/wrangler.toml": URLS_OFF,
                                                   "apps/api/wrangler.jsonc": '{"name": "api"}'})
    line = _urls(_report(tmp_path, many))
    assert line["status"] == "gap" and "`apps/api/wrangler.jsonc`" in line["message"], line
    assert "apps/web" not in line["message"] and "`wrangler.toml`" not in line["message"], line


def test_an_unclosed_comment_or_a_config_below_the_root_that_isnt_a_file_cant_be_checked(tmp_path):
    unclosed = _with(tmp_path, "unclosed", SENSITIVE_OFF, {"wrangler.jsonc": '{"preview_urls": false /* x'})
    # Whole JSON before it: only the unclosed `/*` keeps it from reading.
    after = _with(tmp_path, "after", SENSITIVE_OFF, {"wrangler.jsonc": '{"preview_urls": false} /* x'})
    folder = _with(tmp_path, "folder", SENSITIVE_OFF)
    (folder / "apps/web/wrangler.toml").mkdir(parents=True)
    dangling = _with(tmp_path, "dangling", SENSITIVE_OFF)
    (dangling / "apps/web").mkdir(parents=True)
    (dangling / "apps/web/wrangler.toml").symlink_to(dangling / "apps/web/nowhere.toml")
    why = {unclosed: "it isn't valid JSON", after: "it isn't valid JSON", folder: "it isn't a file",
           dangling: "it links to a file that isn't there"}
    calls = [(root, (), env) for root in (unclosed, after, folder, dangling) for env in (NEW, DEV)]
    for (root, _, _), r in zip(calls, _reports(tmp_path, calls)):
        line = _urls(r)
        assert line is not None and line["status"] == "cant_check", (root, r["lines"])
        name = "`wrangler.jsonc`" if root in (unclosed, after) else "`apps/web/wrangler.toml`"
        assert f"{name} ({why[root]}" in line["message"] and name in line["fix"], line


def test_a_link_to_a_folder_is_never_followed(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "wrangler.toml").write_text(URLS_ON)
    sensitive = _with(tmp_path, "sensitive", SENSITIVE_UNSET)
    on = _with(tmp_path, "on", ON)
    for root in (sensitive, on):
        (root / "apps").mkdir()
        (root / "apps/link").symlink_to(outside, target_is_directory=True)
    a, b = _reports(tmp_path, [(sensitive, (), NEW), (on, (), NEW)])
    assert _previews(a) == {}, a["lines"]
    line = _previews(b)["previews.setup"]
    assert line["status"] == "gap" and "below" in line["message"] and "apps/link" not in line["message"], line  # the "no config" gap


def test_with_no_root_config_and_several_folders_holding_one_the_block_cant_be_checked(tmp_path):
    # Which of them Cloudflare builds can't be told from the checkout: never `fine` on one folder's word.
    one = _with(tmp_path, "one", ON, {"apps/api/wrangler.toml": NO_BLOCK, "apps/web/wrangler.toml": WITH_BLOCK})
    other = _with(tmp_path, "other", ON, {"apps/api/wrangler.toml": WITH_BLOCK, "apps/web/wrangler.toml": NO_BLOCK})
    calls = [(root, (), env) for root in (one, other) for env in (NEW, DEV)]
    for (root, _, _), r in zip(calls, _reports(tmp_path, calls)):
        line = _previews(r)["previews.setup"]
        assert line["status"] == "cant_check", (root, line)
        assert "`apps/api`" in line["message"] and "`apps/web`" in line["message"], line
        assert "`[previews]`" in line["fix"] and "docs/previews.md" in line["fix"] and "step 6" in line["fix"], line
        assert r["strict_ok"] is False


def _too_long_to_open(root, text, name="d" * 200):
    """Folders named `name` below `root` nested until their path is past what
    the system opens (`PATH_MAX`), the last holding a `wrangler.toml` of
    `text`: a folder doctor can't list, even as root, since a folder with no
    read permission can still be listed there (#1122). Made one level at a
    time from the folder above, which opens by its short name. The folder
    doctor can't list, from `root`."""
    most = os.pathconf(root, "PC_PATH_MAX") if hasattr(os, "pathconf") else 4096
    rel, fd = [], os.open(root, os.O_RDONLY)
    try:
        while len(str(root)) + len(rel) * (len(name) + 1) <= most + len(name):
            os.mkdir(name, dir_fd=fd)
            below = os.open(name, os.O_RDONLY, dir_fd=fd)
            os.close(fd)
            fd = below
            rel.append(name)
        out = os.open(doctor.WRANGLER_TOML, os.O_WRONLY | os.O_CREAT, 0o644, dir_fd=fd)
        os.write(out, text.encode())
        os.close(out)
    finally:
        os.close(fd)
    for k in range(1, len(rel) + 1):  # the first folder whose full path is too long to open
        if len(str(root)) + k * (len(name) + 1) >= most:
            return "/".join(rel[:k])
    raise AssertionError("never past PATH_MAX")


def test_a_folder_that_cant_be_listed_is_never_passed_over_as_holding_no_config(tmp_path):
    # #1122: a folder doctor can't search may hold a config leaving preview links on, so `preview_urls` is never fine.
    calls, folders = [], {}
    for text in (URLS_ON, URLS_OFF):
        root = _with(tmp_path, f"deep-{text.split()[-1]}", SENSITIVE_OFF, {"wrangler.toml": URLS_OFF})
        folders[root] = _too_long_to_open(root, text)
        calls += [(root, (), env) for env in (NEW, DEV)]
    reports = _reports(tmp_path, calls)
    for (root, _, env), r in zip(calls, reports):
        line = _urls(r)
        assert line is not None and line["status"] == "cant_check", (env, r["lines"])
        # The folder it couldn't search is named, on one line, cut in its middle as a long path is.
        shown = doctor._shown_middle(folders[root])
        assert f"`{shown}`" in line["message"] and "…" in shown and "\n" not in line["message"], line
        assert "preview_urls" in line["message"] and "`wrangler.toml`" in line["fix"] and "step 7" in line["fix"], line
        assert r["strict_ok"] is False
    for key in ("message", "fix"):  # worded by experience
        assert _urls(reports[0])[key] != _urls(reports[1])[key]
    # With every folder listed, the line is as #331 leaves it: a gap naming the config that's on, fine when each is off.
    on = _with(tmp_path, "listed-on", SENSITIVE_OFF, {"wrangler.toml": URLS_OFF, "apps/web/wrangler.toml": URLS_ON})
    off = _with(tmp_path, "listed-off", SENSITIVE_OFF, {"wrangler.toml": URLS_OFF, "apps/web/wrangler.toml": URLS_OFF})
    a, b = _reports(tmp_path, [(on, (), NEW), (off, (), NEW)])
    assert _urls(a)["status"] == "gap" and "`apps/web/wrangler.toml`" in _urls(a)["message"], _urls(a)
    assert _urls(b)["status"] == "fine", _urls(b)
    # A config that's on still makes the gap beside a folder it couldn't search; one that can't be read leaves the folder's line.
    gap = _with(tmp_path, "deep-gap", SENSITIVE_OFF, {"wrangler.toml": URLS_ON})
    unread = _with(tmp_path, "deep-unread", SENSITIVE_OFF, {"wrangler.toml": 'name = "notes\n'})
    for root in (gap, unread):
        _too_long_to_open(root, URLS_OFF)
    c, d, e = _reports(tmp_path, [(gap, (), NEW), (unread, (), DEV), (unread, (), NEW)])
    assert _urls(c)["status"] == "gap" and "`wrangler.toml`" in _urls(c)["message"], _urls(c)
    # #1118: the folder's line, naming the config it couldn't read too, in both wordings, and its fix.
    for line in (_urls(d), _urls(e)):
        assert line["status"] == "cant_check", line
        assert "`…/d" in line["message"] and "`wrangler.toml` (it isn't valid TOML" in line["message"], line
        assert "step 7" in line["fix"], line
    assert "to check it too." in _urls(e)["message"], _urls(e)
    assert "correct `wrangler.toml` so Cloudflare can read it " in _urls(e)["fix"], _urls(e)
    assert "Make `wrangler.toml` readable" in _urls(d)["fix"], _urls(d)
    # With two folders it couldn't search, the line names the first it met and counts the other.
    two = _with(tmp_path, "deep-two", SENSITIVE_OFF, {"wrangler.toml": URLS_OFF})
    first, _ = _too_long_to_open(two, URLS_ON, "a" * 200), _too_long_to_open(two, URLS_OFF, "b" * 200)
    new, dev = (_urls(r) for r in _both(tmp_path, two))
    for line in (new, dev):
        assert line["status"] == "cant_check" and f"`{doctor._shown_middle(first)}`" in line["message"], line
    assert "(and 1 more folder)" in new["message"] and "(+1)" not in new["message"], new
    assert "(+1)" in dev["message"] and "more folder" not in dev["message"], dev


def test_a_folder_that_cant_be_listed_with_no_config_found_gives_no_line_as_its_page_says(tmp_path):
    # #1122: the `cant_check` comes only beside a config doctor found; with none found there's no `preview_urls` line.
    root = _with(tmp_path, "deep-only", SENSITIVE_OFF)
    _too_long_to_open(root, URLS_ON)
    assert _urls(_report(tmp_path, root)) is None
    page = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8")
    line = next(ln for ln in page.splitlines() if ln.startswith("- `_wrangler_configs`:"))
    assert "when it found a config" in line and "with none found, there's no `preview_urls` line" in line, line


def test_a_folders_odd_name_is_shown_on_one_line(tmp_path):
    root = _with(tmp_path, "odd", SENSITIVE_OFF, {"a`b\nc/wrangler.toml": URLS_ON})
    line = _urls(_report(tmp_path, root))
    assert line["status"] == "gap", line
    assert "\n" not in line["message"] and "a`b" not in line["message"] and "a'b" in line["message"], line


# ---------- a Wrangler config, no `[previews]` section: the offer ----------


def test_a_wrangler_config_with_no_previews_section_is_a_note_offering_add_try_it_links(tmp_path):
    toml_root = _with(tmp_path, "toml", HEALTHY, {"wrangler.toml": NO_BLOCK})
    jsonc_root = _with(tmp_path, "jsonc", HEALTHY, {"wrangler.jsonc": JSONC})
    calls = [(root, ("--strict",), env) for root in (toml_root, jsonc_root) for env in (NEW, DEV)]
    results = _each_at_once(tmp_path, _doctor, [(root, ("--json", *args), {"env": env}) for root, args, env in calls])
    for p in results:
        assert p.returncode == 0, p.stdout  # --strict passes: a note never fails it
        r = json.loads(p.stdout)
        line = _previews(r)["previews.setup"]
        assert line["status"] == "note", line
        assert line["offer"] == "add_try_it_links"
        assert "docs/previews.md" in line["fix"]
        assert '"Add try-it links"' in line["fix"]  # the upgrade that takes them through it (#116)
        assert r["strict_ok"] is True


def test_the_offer_shows_in_the_text_report(tmp_path):
    root = _with(tmp_path, "toml", HEALTHY, {"wrangler.toml": NO_BLOCK})
    p = _doctor(tmp_path, root, "--strict", env=NEW)
    assert p.returncode == 0, p.stdout
    assert any(e.startswith("[note]") and "Next:" in e and "Claude can offer: Add try-it links" in e for e in _entries(p.stdout)), p.stdout


def test_previews_turned_off_in_the_profile_is_a_note_with_no_offer(tmp_path):
    # Turned off on purpose (a sensitive project without Access, say): never a nag.
    off = _with(tmp_path, "off", OFF, {"wrangler.toml": NO_BLOCK})
    empty = _with(tmp_path, "empty", HEALTHY + "[previews]\n")
    calls = [(root, ("--strict",), env) for root in (off, empty) for env in (NEW, DEV)]
    for (root, _, _), r in zip(calls, _reports(tmp_path, calls)):
        line = _previews(r)["previews.setup"]
        assert line["status"] == "note", line
        assert "`on = true`" in line["message"] and "`on = false`" not in line["message"]
        assert line["offer"] is None
        assert "docs/previews.md" in line["fix"]
        # The upgrade (#116) is named only where it can run: beside a Wrangler config.
        assert ('"Add try-it links"' in line["fix"]) == (root == off), (root, line["fix"])
        assert r["strict_ok"] is True


def test_the_profile_tells_previews_never_set_up_from_turned_off(tmp_path):
    def previews(text):
        (tmp_path / ".claude/workflow").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".claude/workflow/profile.toml").write_text(text)
        return profile.load(tmp_path).previews

    assert previews(HEALTHY).section is False
    assert previews(HEALTHY + "[previews]\n").section is True
    assert previews(OFF).section is True and previews(OFF).on is False


def test_the_offer_is_the_add_try_it_links_upgrade():
    assert doctor.OFFERS["add_try_it_links"] == "Add try-it links"


# ---------- nothing to say ----------


def test_no_wrangler_config_and_no_section_shows_no_previews_line(tmp_path):
    root = _with(tmp_path, "plain", HEALTHY)
    j, p = _each_at_once(tmp_path, _doctor, [(root, ("--json",), {"env": NEW}), (root, (), {"env": NEW})])
    assert _previews(json.loads(j.stdout)) == {}
    assert "Previews" not in p.stdout.splitlines()


def test_a_wrangler_config_in_a_project_not_set_up_waits_on_the_set_up(tmp_path):
    root = _with(tmp_path, "unset", None, {"wrangler.toml": NO_BLOCK})
    line = _previews(_report(tmp_path, root))["previews.setup"]
    assert line["status"] == "cant_check" and line["offer"] is None, line


def test_a_wrangler_config_only_below_the_root_waits_on_the_set_up_too(tmp_path):
    # Which lines it gets (the `[previews]` block, `preview_urls`) depends on the profile, so it waits on it as a root config does.
    unset = _with(tmp_path, "unset", None, {"apps/web/wrangler.toml": NO_BLOCK})
    unread = _with(tmp_path, "unread", "x = \n", {"apps/web/wrangler.toml": NO_BLOCK})
    none = _with(tmp_path, "none", None, {"node_modules/x/wrangler.toml": NO_BLOCK})
    calls = [(root, (), env) for root in (unset, unread, none) for env in (NEW, DEV)]
    for (root, _, env), r in zip(calls, _reports(tmp_path, calls)):
        if root == none:  # no config found: no line, as before #331
            assert _previews(r) == {}, r["lines"]
            continue
        line = _previews(r)["previews.setup"]
        assert line["status"] == "cant_check" and line["offer"] is None and line["fix"], line
        if env is NEW:
            assert line["message"].endswith("can be read." if root == unread else "is set up."), line


# ---------- the page the fixes link ----------


def test_the_fixes_link_the_page_and_the_link_resolves(tmp_path):
    vendored = _with(tmp_path, "vendored", ON, {"wrangler.toml": NO_BLOCK})
    plugin = _with(tmp_path, "plugin", ON, {"wrangler.toml": NO_BLOCK}, vendored=False)
    v_new, v_dev, p_new, p_dev = _reports(tmp_path, [(vendored, (), NEW), (vendored, (), DEV), (plugin, (), NEW), (plugin, (), DEV)])
    # Vendored: the page's path from the project's root, where `vendor install` puts it.
    files = vendor.plan(KIT, None)
    for r in (v_new, v_dev):
        fix = _previews(r)["previews.setup"]["fix"]
        rel = re.search(r"`([^`]*previews\.md)`", fix).group(1)
        assert rel == ".claude/workflow/docs/previews.md"
        assert files[rel] == PAGE and (vendored / rel).is_file()
    # The plugin: the kit's own page, by its full path.
    for r in (p_new, p_dev):
        fix = _previews(r)["previews.setup"]["fix"]
        assert f"the kit's `docs/previews.md` (`{PAGE}`)" in fix
        assert PAGE.is_file()
    # The step and the section the fixes send the reader to are on the page.
    text = PAGE.read_text(encoding="utf-8")
    assert "\n6. **The Wrangler config: a `[previews]` block" in text and "\n7. **For a project with sensitive data**" in text
    assert "\n## When a build fails\n" in text and "missing a `previews` block" in text


# ---------- doctor changes nothing ----------


def test_nothing_in_the_checkout_changes(tmp_path):
    roots = [_with(tmp_path, "a", ON, {"wrangler.toml": NO_BLOCK}), _with(tmp_path, "b", HEALTHY, {"wrangler.jsonc": JSONC}),
             _with(tmp_path, "c", HEALTHY + SENSITIVE + "[previews]\non = true\n", {"wrangler.toml": WITH_BLOCK})]
    _unchanged_after_doctor(tmp_path, [(root, ("--json",), {}) for root in roots])


# ---------- old Python's short report ----------


def test_old_pythons_short_report_names_the_previews_line_only_with_a_wrangler_config_or_a_section(tmp_path):
    with_config = _with(tmp_path, "with", HEALTHY, {"wrangler.toml": NO_BLOCK}, page=False)
    jsonc = _with(tmp_path, "jsonc", HEALTHY, {"wrangler.jsonc": JSONC}, page=False)
    section = _with(tmp_path, "section", ON, page=False)
    inline = _with(tmp_path, "inline", "previews = { on = false }\n" + HEALTHY, page=False)  # above the first table
    dangling = _with(tmp_path, "dangling", HEALTHY, page=False)
    (dangling / "wrangler.toml").symlink_to(dangling / "nowhere.toml")
    quoted = _with(tmp_path, "quoted", HEALTHY + "['previews']\non = false\n", page=False)
    plain = _with(tmp_path, "plain", HEALTHY, page=False)
    # An area named `previews` is a key of [areas], not a section (as in the kit's own profile).
    area = _with(tmp_path, "area", HEALTHY + "[areas]\npreviews = []\n", page=False)
    for root in (with_config, jsonc, section, inline, dangling, quoted):
        line = {ln["id"]: ln for ln in _old_report(root)["lines"]}["previews.setup"]
        assert line["group"] == "Previews" and line["status"] == "cant_check", line
    for root in (plain, area):
        assert "previews.setup" not in {ln["id"] for ln in _old_report(root)["lines"]}, root


def test_old_pythons_short_report_names_the_previews_line_for_apps_web_wrangler_toml_as_the_full_doctor_does(tmp_path):
    # #1114, #1144: no `[previews]` section, and the only Wrangler config is `apps/web/wrangler.toml`. Without a
    # profile, and with `[sensitive]` patterns, the full doctor gives a Previews line, and so does the short report.
    roots = [_with(tmp_path, name, text, {"apps/web/wrangler.toml": NO_BLOCK}, page=False)
             for name, text in (("unset", None), ("sensitive", HEALTHY + SENSITIVE))]
    for root, full in zip(roots, _reports(tmp_path, [(root, (), NEW) for root in roots])):
        assert _previews(full), (root, full["lines"])
        line = {ln["id"]: ln for ln in _old_report(root)["lines"]}["previews.setup"]
        assert line["group"] == "Previews" and line["status"] == "cant_check", (root, line)


def test_old_pythons_short_report_finds_no_config_in_node_modules_or_a_hidden_folder_or_through_a_link(tmp_path):
    # #1114: where the full doctor finds no config, neither does the short report, even with no profile, where it
    # would give the line for one it found.
    outside = _with(tmp_path, "outside", HEALTHY, {"web/wrangler.toml": NO_BLOCK}, page=False)
    roots = [_with(tmp_path, "modules", None, {"node_modules/pkg/wrangler.toml": NO_BLOCK}, page=False),
             _with(tmp_path, "hidden", None, {".hidden/wrangler.toml": NO_BLOCK, "apps/.cache/wrangler.json": "{}"}, page=False),
             _with(tmp_path, "linked", None, {"apps/README.md": "the apps\n"}, page=False)]
    (roots[2] / "apps/web").symlink_to(outside / "web", target_is_directory=True)
    for root, full in zip(roots, _reports(tmp_path, [(root, (), NEW) for root in roots])):
        assert _previews(full) == {}, (root, full["lines"])
        assert "previews.setup" not in {ln["id"] for ln in _old_report(root)["lines"]}, root


# The profiles the full doctor's Previews line depends on for a Wrangler config only below the root (#1144), each
# with whether it gives one: the profile's text, its bytes as written, or "folder" for a folder where it goes.
BELOW_THE_ROOT = {
    "no profile": (None, True),
    "a folder": ("folder", True),
    "TOML that doesn't parse": ("[project\n", True),
    "a key with no value": ("x = \n", True),
    "an unquoted string": (HEALTHY.replace('name = "demo"', "name = demo"), True),
    "an unclosed string": (HEALTHY + '[ui]\nexplorer = "none\n', True),
    "an unclosed array": (HEALTHY + '[areas]\nweb = ["apps/**"\n', True),
    "a byte that isn't UTF-8": (HEALTHY.encode() + b"# \xff\n", True),
    "a byte-order mark": (b"\xef\xbb\xbf" + HEALTHY.encode(), True),
    "only blank lines": ("\n\n", True),
    "no project name": (HEALTHY.replace('name = "demo"\n', ""), True),
    "a repo that isn't owner/repo": (HEALTHY.replace('repo = "acme/demo"', 'repo = "demo"'), True),
    "loads with no section": (HEALTHY, False),
    "loads with comments, quoted keys and multi-line values": (HEALTHY.replace('[ci]\n', '# the checks\n[ "ci" ] # CI\n"none" = false\n') + (
        '[areas]\nweb = [\n  "apps/**", # the app\n  \'docs/**\',\n]\n[ui]\nnotes = """\nOne\n"two"\n"""\n'
        "[[release.steps]]\nname = 'tag'\nrun = \"git tag\"\n"), False),
    "a [previews] section": (OFF, True),
    "previews on": (ON, True),
    "[sensitive] patterns": (HEALTHY + SENSITIVE, True),
    "[sensitive] with no patterns": (HEALTHY + '[sensitive]\ndescription = "none yet"\npatterns = []\n', False),
    "[sensitive] patterns as a string": (HEALTHY + '[sensitive]\npatterns = "secret"\n', True),
    "[sensitive] patterns as an empty string": (HEALTHY + '[sensitive]\npatterns = ""\n', False),
    "[sensitive] as dotted keys": ('sensitive.description = "p"\nsensitive . "patterns" = ["x"]\n' + HEALTHY, True),
    "[sensitive] as an inline table": ('sensitive = { description = "p", patterns = ["x"] }\n' + HEALTHY, True),
    "[sensitive] as an inline table with no patterns": ('sensitive = { description = "p", patterns = [] }\n' + HEALTHY, False),
    "a multi-line project name": (HEALTHY.replace('name = "demo"', 'name = """demo"""'), False),
    "an escaped quote in the project name": (HEALTHY.replace('name = "demo"', 'name = "de\\"mo"'), False),
    "an escape in the repo": (HEALTHY.replace('repo = "acme/demo"', 'repo = "acme\\u002Fdemo"'), False),
    "a long escape in the repo": (HEALTHY.replace('repo = "acme/demo"', 'repo = "acme\\U0000002fdemo"'), False),
    "an escape TOML doesn't know in the repo": (HEALTHY.replace('repo = "acme/demo"', 'repo = "acme\\/demo"'), True),
    "a table's header inside a multi-line string": (HEALTHY.replace('name = "demo"\n', 'flow_addendum = """\n[see] the notes\n"""\nname = "demo"\n'), False),
    "[project] as dotted keys": ('project.name = "demo"\nproject.repo = "acme/demo"\nproject.owner = "someone"\n' + RUN
                                 + '[ci]\nrequired_checks = ["tests"]\n', False),
    "[project] as an inline table": ('project = { name = "demo", repo = "acme/demo", owner = "someone", experience = "new", '
                                     'ruleset = true }\n' + RUN + '[ci]\nrequired_checks = ["tests"]\n', False),
    "[project] as an array of tables": (HEALTHY.replace("[project]", "[[project]]"), True),
    # TOML that doesn't parse inside a value: a text read tells it apart, so the short report gives the line too.
    "two strings in an array with no comma": (HEALTHY.replace('["tests"]', '["tests" "lint"]'), True),
    "a bare word in an array": (HEALTHY.replace('["tests"]', "[tests]"), True),
    "two commas in an array": (HEALTHY.replace('["tests"]', '["tests",,]'), True),
    "a trailing comma in an inline table": (('project = { name = "demo", repo = "acme/demo", owner = "someone", }\n' + RUN
                                             + '[ci]\nrequired_checks = ["tests"]\n'), True),
    "a key with no value in an inline table": (('project = { name = "demo", repo = "acme/demo", owner }\n' + RUN
                                                + '[ci]\nrequired_checks = ["tests"]\n'), True),
    "an inline table across lines": (HEALTHY + "x = {\n}\n", True),
    "a comment in an inline table": (HEALTHY + "x = { a = 1 # c\n}\n", True),
    "two keys on one line": (HEALTHY + "x = 1 y = 2\n", True),
    "a number with letters after it": (HEALTHY.replace("ruleset = true", "ruleset = 1abc"), True),
    "a bool with a word after it": (HEALTHY.replace("ruleset = true", "ruleset = true x"), True),
    "a number with a string after it": (HEALTHY.replace("ruleset = true", 'ruleset = 1"x"'), True),
    "a date that isn't a day": (HEALTHY + "x = 2026-02-30\n", True),
    "a control character in a comment": (HEALTHY + "# \x01\n", True),
    "a delete character in a string": (HEALTHY.replace('owner = "someone"', 'owner = "some\x7fone"'), True),
    "a carriage return alone": (HEALTHY + "# a\rb\n", True),
    "a surrogate escape in the project name": (HEALTHY.replace('name = "demo"', 'name = "\\uD800"'), True),
    "a surrogate escape in a key": (HEALTHY + '"\\uDFFF" = 1\n', True),
    # The section, read as TOML reads it from a profile that reads as TOML: a header in a string isn't one, and a
    # section in any form TOML allows is.
    "a [previews] header inside a multi-line string": (
        HEALTHY.replace('name = "demo"\n', 'flow_addendum = """\n[previews]\n"""\nname = "demo"\n'), False),
    "a [previews] header inside a string in another table": (HEALTHY + '[ui]\nnotes = """\n[previews]\n"""\n', False),
    "a [previews] header inside a literal string": (HEALTHY + "[ui]\nnotes = '''\n[previews]\n'''\n", False),
    "[previews] as dotted keys after a table's header in a string": (
        'project.name = "demo"\nproject.repo = "acme/demo"\nproject.owner = "someone"\nproject.flow_addendum = """\n[x]\n"""\n'
        'previews.on = false\n' + RUN + '[ci]\nrequired_checks = ["tests"]\n', True),
    "[previews] with an escape in its header": (HEALTHY + '["\\u0070reviews"]\non = false\n', True),
    "[previews] as an inline table with an escape in its key": ('"\\u0070reviews" = { on = false }\n' + HEALTHY, True),
    "[previews] as an empty inline table": ("previews = {}\n" + HEALTHY, True),
    "an empty [previews] table": (HEALTHY + "[previews]\n", True),
    # `project.repo` read through the profile's own check, `_old_python.REPO` (#1148): a repo it refuses doesn't load.
    "a repo whose owner starts with a hyphen": (HEALTHY.replace('repo = "acme/demo"', 'repo = "-a/b"'), True),
    "a repo ending in .git": (HEALTHY.replace('repo = "acme/demo"', 'repo = "acme/demo.git"'), True),
    "a repo named ..": (HEALTHY.replace('repo = "acme/demo"', 'repo = "acme/.."'), True),
    "a repo whose owner is too long": (HEALTHY.replace('repo = "acme/demo"', 'repo = "%s/demo"' % ("a" * 40)), True),
    "a repo with a line break at its end": (HEALTHY.replace('repo = "acme/demo"', 'repo = "acme/demo\\n"'), True),
    "a repo with a dot and a hyphen in its name": (HEALTHY.replace('repo = "acme/demo"', 'repo = "ac-me/my.demo-2"'), False),
}
# The known differences (#1144), named in `_old_python`'s comment, the architecture page and the changelog: a profile
# whose text reads as loading that TOML or the profile's check refuses (but for `project.repo`, which the text read
# reads through the check's own `REPO`, #1148). Each with whether the full doctor gives a
# Previews line, and whether the short report does.
KNOWN_DIFFERENCES = {
    "a key given twice": (HEALTHY + '[ui]\nexplorer = "none"\nexplorer = "none"\n', True, False),
    "a table given twice": (HEALTHY + "[ci]\nnone = false\n", True, False),
    "a value the profile's check refuses": (HEALTHY + '[ui]\nexplorer = "nope"\n', True, False),
}


def _below(tmp_path, name, profile):
    """A checkout whose only Wrangler config is `apps/web/wrangler.toml`, with `profile` (BELOW_THE_ROOT's)."""
    root = _with(tmp_path, name, profile if isinstance(profile, str) and profile != "folder" else None,
                 {"apps/web/wrangler.toml": NO_BLOCK}, page=False)
    where = root / ".claude/workflow/profile.toml"
    if profile == "folder":
        where.mkdir()
    elif isinstance(profile, bytes):
        where.write_bytes(profile)
    return root


def test_old_pythons_short_report_gives_the_previews_line_for_a_config_below_the_root_exactly_when_the_full_doctor_does(tmp_path):
    # #1144: both reports on each checkout. They agree, but where a text read can't tell whether the profile loads.
    cases = {name: (text, line, line) for name, (text, line) in BELOW_THE_ROOT.items()}
    cases.update(KNOWN_DIFFERENCES)
    roots = {name: _below(tmp_path, "case%d" % k, text) for k, (name, (text, _, _)) in enumerate(cases.items())}
    fulls = _reports(tmp_path, [(root, (), NEW) for root in roots.values()])
    for (name, root), full in zip(roots.items(), fulls):
        _, in_full, in_short = cases[name]
        line = {ln["id"]: ln for ln in _old_report(root)["lines"]}.get("previews.setup")
        assert bool(_previews(full)) == in_full, (name, full["lines"])
        assert (line is not None) == in_short, (name, line)
        assert line is None or (line["group"], line["status"]) == ("Previews", "cant_check"), (name, line)


def test_the_profile_names_its_owner_repo_check_from_old_python():
    # #1148: one copy of the check, in `_old_python` (Python 3.7's syntax), so the short report's text read of
    # `project.repo` and the profile's check can't disagree.
    from workflow import _old_python, profile
    assert profile.REPO is _old_python.REPO
    assert profile.LOGIN is _old_python.LOGIN
    for repo in ("acme/demo", "ac-me/my.demo-2", "-a/b", "acme/demo.git", "acme/..", "acme/demo\n", "a" * 40 + "/demo"):
        text = HEALTHY.replace('repo = "acme/demo"', "repo = %s" % json.dumps(repo))
        assert _old_python._loads(text) == bool(profile.REPO.fullmatch(repo)), repo


def test_doctor_names_the_bare_key_pattern_from_old_python_and_the_profile_read_builds_its_key_from_it():
    # #1150: one copy of a TOML key that needs no quotes, in `_old_python` (Python 3.7's syntax): doctor's `BARE_KEY`,
    # which quotes a Wrangler environment's name in a fix (#1121), is that object, and `_KEY`'s bare part is built from it.
    from workflow import _old_python
    assert doctor.BARE_KEY is _old_python.BARE_KEY
    assert _old_python._BARE_KEY in _old_python._KEY and _old_python.BARE_KEY.pattern == _old_python._BARE_KEY
    assert "[A-Za-z0-9_-]+" not in inspect.getsource(doctor)
    source = (KIT / "scripts/workflow/_old_python.py").read_text(encoding="utf-8")
    assert source.count("[A-Za-z0-9_-]+") == 1, "one copy of the bare-key pattern"
    for key, bare in (("a-b_1", True), ("a.b", False), ("a b", False), ("ü", False), ("", False)):
        assert bool(doctor.BARE_KEY.fullmatch(key)) == bare, key
        assert (_old_python._key_path(key) == (key,)) == bare, key  # read as one bare key by `_KEY`
        assert ([path for path, at in _old_python._statements("%s = 1" % key) or ()] == [(key,)]) == bare, key
        assert (doctor._env_named(key, False) == "[env.%s]" % key) == bare, key
    assert tomllib.loads("a-b_1 = 1") == {"a-b_1": 1}
    page = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8")
    line = next(ln for ln in page.splitlines() if ln.startswith("- `BARE_KEY`: in `_old_python.py`"))
    for reader in ("`_KEY`", "`_env_named`", "#1150"):
        assert reader in line, (reader, line)


def test_changelog_notes_1150_under_unreleased():
    notes = since_0110()
    entry = notes[re.search(r"^\*\*.*\(#1150[,)]", notes, re.M).start():]
    entry = entry[:entry.index("\n**", 1)] if "\n**" in entry[1:] else entry
    assert "`BARE_KEY`" in entry and "`VERSION` is unchanged" in entry, entry


def test_old_pythons_presence_check_reads_the_configs_through_the_one_walk(tmp_path, monkeypatch):
    # #1117, #1144: the configs the walk gives are what it counts. A config at the root gives the line whatever the
    # profile; one only below it, as the full doctor does, with `[sensitive]` patterns but not with a plain profile
    # that loads; a folder it couldn't list, with no config found, gives none, as the full doctor's page says.
    from workflow import _old_python
    plain = _with(tmp_path, "plain", HEALTHY, page=False)
    sensitive = _with(tmp_path, "sensitive", HEALTHY + SENSITIVE, page=False)
    for walk, want in ((([], ["apps"]), (False, False)), ((["wrangler.toml"], []), (True, True)),
                       ((["apps/web/wrangler.toml"], []), (False, True))):
        monkeypatch.setattr(_old_python, "wrangler_configs", lambda root, w=walk: w)
        got = tuple("previews.setup" in {ln["id"] for ln in _old_report(r)["lines"]} for r in (plain, sensitive))
        assert got == want, walk


def test_old_pythons_text_read_of_the_profile_reads_valid_toml_as_toml_and_never_raises():
    # #1144: every profile the kit ships, and every TOML form below, reads as TOML, so a profile that loads is never
    # taken for one that doesn't for its form alone; and no text makes the read raise.
    from workflow import _old_python
    valid = [(KIT / ".claude/workflow/profile.toml").read_text(encoding="utf-8"), HEALTHY, ON, OFF, HEALTHY + SENSITIVE,
             BELOW_THE_ROOT["[project] as an inline table"][0], BELOW_THE_ROOT["loads with comments, quoted keys and multi-line values"][0],
             "", "\n", "# only a comment", "a = 1", "a.b . c = 'x'", "'a b'.\"c\" = -1.5e3", "[[x.y]]\nz = true\n[[x.y]]\nz = false",
             "a = [[1, 2], [\"x\", 'y'], {b = 1}]", "a = '''\nb'''\nc = \"\"\"d\\\"\"\"\"\"", 'a = """x""""', "a = +inf\nb = nan\nc = 0x1F",
             "a = 1979-05-27\nb = 07:32:00\n", "a = \"\\\"#\" # c\n[t]  # c\n", "[ t . 'u' ]\n", "a = []\r\nb = {}\r\n[t]\r\nc = 1 # c\r\n",
             "a = 1979-05-27T07:32:00Z\nb = 1979-05-27 07:32:00.999999-07:00\nc = 1979-05-27t00:32:00\nd = 2024-02-29\ne = 00:32:00.5\n",
             "a = 0o755\nb = 0b1101\nc = 1_000\nd = 5e+22\ne = -0.01\nf = -inf\ng = +nan\nh = 0xdead_beef\ni = 6.626E-34\nj = -0\n",
             "a = { }\nb = {c = [\n1,\n2, # two\n], d.e = 'f', g = {}}\nc = {h=1,i=\"\"\"j\nk\"\"\"}\n", "a = [ # c\n1 , # d\n2\n , ]\n",
             "a = [\"x\",[],{},true,1979-05-27,[[]]]\n", "a = \"tab\there\" # a\ttab\nb = '\\x'\n", "a = \"\\U0010FFFF\\uE000\\uD7FF\"\n",
             "a = \"\"\"x\r\ny\"\"\"\r\n", "a = [\r\n1,\r\n]\r\n", "a = true#c\nb=false\n", "\"\\u0070\" = 1\n"]
    for text in valid:
        tomllib.loads(text)  # each is TOML
        assert _old_python._statements(text) is not None, text
    invalid = ["[", "]", "[[a]", "[a]]", "[a] b", "x", "x =", "x = ", "x = [", "x = ]", 'x = "', "x = '''", 'x = """', "x = {",
               "x = }", "x = abc", "x = True", 'x = "a\nb"', "a.b. = 1", "= 1", "x = [1, [2]", "x = 1]",
               # Inside a value (#1144): separators, bare values, control characters and escapes.
               'x = ["a" "b"]', "x = [a]", 'x = ["a",,]', "x = [,]", "x = [,1]", "x = [1 2]", "x = { a = 1, }", "x = { a = 1, b }",
               "x = {,}", "x = { a = 1 b = 2 }", "x = {\n}", "x = { a = 1\n}", "x = { a = 1 # c\n}", "x = 1 y = 2", "x = 1abc",
               "x = true x", 'x = 1"x"', "x = truex", "x = 0123", "x = 1__0", "x = 1_", "x = +0x1", "x = 1.e5", "x = .5",
               "x = 1.5.5", "x = Inf", "x = 2026-02-30", "x = 2026-13-01", "x = 24:00:00", "x = 1979-05-27T25:00:00",
               "x = 1979-05-27 x", "x = [1979-05-27x]", "# \x01", 'x = "\x7f"', "x = 'a\x00'", 'x = """\x0b"""', "x = 1\x0c",
               "a = 1\rb = 2", "a = 1\r", 'x = "\\uD800"', 'x = "\\uDFFF"', 'x = "\\U0000D800"', 'x = "\\U00110000"',
               'x = ["\\uD800"]', 'x = { a = "\\uD800" }', '"\\uDFFF" = 1', '["\\uD800"]']
    for text in invalid:
        try:
            tomllib.loads(text)
        except tomllib.TOMLDecodeError:
            pass
        else:
            raise AssertionError("valid TOML: " + text)
        assert _old_python._statements(text) is None, text
    odd = invalid + ["\ufeff", "\x00", "\ufffd", "[project]\nname", '[project]\nname = "x"\nrepo = ', "x = [[[[[[[[]]]]]]]]",
                     "x = " + "[" * 5000, "x = \"\\", "[sensitive]\npatterns = [", "[sensitive]\npatterns = ['", "\\" * 3]
    for text in odd:
        assert _old_python._loads(text) in (True, False) and _old_python._lists_patterns(text) in (True, False), text
    assert _old_python._loads(None) is False and _old_python._loads("") is False


def test_old_pythons_text_reads_end_a_toml_string_and_a_comment_through_one_helper_each():
    # #1144: the value read and the array read find where a TOML string ends, and skip a comment, through one helper
    # each, so they never disagree: a multi-line string's escaped quote, and its last quotes before the three, as TOML.
    from workflow import _old_python
    for array in ('["""a\\"""", """c"""", \'\'\'d\'\'\'\'\', "e\\"" # f\n, \'g\']', '[\n  """\nh""", # i "\n  "j"]'):
        assert _old_python._array_strings(array, 1) == tomllib.loads("x = " + array)["x"], array
        assert _old_python._value_end(array, 0) == len(array), array
    for f in (_old_python._value_end, _old_python._array_strings):
        source = inspect.getsource(f)
        assert "_string_end(" in source and "_comment_end(" in source and "startswith(quote" not in source, f.__name__
    page = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8")
    for helper in ("_string_end", "_comment_end"):
        line = next(ln for ln in page.splitlines() if ln.startswith("- `%s`: in `_old_python.py`" % helper))
        assert "`_value_end`" in line and "`_array_strings`" in line, line


def test_old_pythons_profile_read_gives_each_value_its_full_key_and_reads_its_strings_as_toml():
    # #1144: a key in a table, as dotted keys or in an inline table has one full path, a table's header inside a string
    # is never taken for one, and a string's escapes read as TOML reads them; an escape TOML doesn't know reads as no TOML.
    # Each table's header is there too, with None for where its value starts, and so is an inline table itself.
    from workflow import _old_python
    text = ('a."b c" = { d = "x", e.f = [\'y\'] } # g\n[t]\nh = """\n[u]\n""" \n[[v]]\nw = "\\U0001F600\\u0041\\"\\\\"\n'
            'z = """one \\\n    two"""\n')
    read = _old_python._statements(text)
    values = {path: _old_python._value(text, at) for path, at in read}
    assert values == {("a", "b c"): None, ("a", "b c", "d"): "x", ("a", "b c", "e", "f"): ["y"], ("t",): None, ("t", "h"): "[u]\n",
                      ("v",): None, ("v", None, "w"): "\U0001F600A\"\\", ("v", None, "z"): "one two"}, values
    assert [path for path, at in read if at is None] == [("t",), ("v",)], read
    assert tomllib.loads(text)["v"][0]["z"] == "one two"
    for text in ('x = "\\/"', 'x = "\\q"', 'x = "\\u12"', 'x = "a\\\nb"', 'x = ["\\e"]', '"\\q" = 1', '[t."\\/"]', 'x = "\\uD800"',
                 '"\\uD800" = 1'):
        assert _old_python._statements(text) is None, text
    page = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8")
    line = next(ln for ln in page.splitlines() if ln.startswith("- `_statements`: in `_old_python.py`"))
    assert "`_loads`" in line and "`_lists_patterns`" in line, line
    assert not hasattr(_old_python, "_table_body") and "`_table_body`" not in page


def test_the_architecture_page_lists_each_shared_helper_of_the_text_read_with_its_readers():
    # #1144: each helper the short report's text read of the profile adds or rewrites that more than one function reads
    # has its item in the architecture page's Helpers, naming every function that reads it.
    import ast
    from workflow import _old_python
    readers = {}  # a name called: the module's functions calling it, a function's own nested ones counted as it
    for f in ast.parse(inspect.getsource(_old_python)).body:
        if isinstance(f, ast.FunctionDef):
            for node in ast.walk(f):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id != f.name:
                    readers.setdefault(node.func.id, set()).add(f.name)
    page = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8").splitlines()
    for helper in ("_statements", "_value", "_string", "_string_end", "_comment_end", "_key_path", "_basic", "_array_strings"):
        assert len(readers[helper]) > 1, (helper, readers[helper])
        line = next((ln for ln in page if ln.startswith("- `%s`: in `_old_python.py`" % helper)), None)
        assert line, helper
        for reader in readers[helper]:
            assert "`%s`" % reader in line, (helper, reader, line)


def test_old_pythons_previews_line_for_a_config_below_the_root_on_a_real_python_3_9(tmp_path):
    # #1144: the presence check runs on an old Python itself, in Python 3.7's syntax.
    import subprocess
    from test_doctor_old_python import _BOUNDED, CLI, _old_entry_point
    py, _ = _old_entry_point()
    for name, text, shown in (("plain", HEALTHY, False), ("sensitive", HEALTHY + SENSITIVE, True),
                              ("unparsed", "[project\n", True), ("unset", None, True),
                              ("dashed", HEALTHY.replace('repo = "acme/demo"', 'repo = "-a/b"'), True),
                              ("clone", HEALTHY.replace('repo = "acme/demo"', 'repo = "acme/demo.git"'), True)):
        root = _with(tmp_path, name, text, {"apps/web/wrangler.toml": NO_BLOCK}, page=False)
        env = {"PATH": os.environ["PATH"], "CLAUDE_PROJECT_DIR": str(root), "WORKFLOW_EXPERIENCE": "new"}
        p = subprocess.run([*py, str(CLI), "doctor", "--json"], capture_output=True, text=True, env=env, cwd=root, **_BOUNDED)
        assert p.returncode == 0, p.stderr
        ids = {ln["id"] for ln in json.loads(p.stdout)["lines"]}
        assert ("previews.setup" in ids) == shown, (name, sorted(ids))


def test_one_walk_in_old_python_gives_doctor_its_wrangler_configs_and_the_folders_it_couldnt_list(tmp_path):
    # #1117: the names it looks for, the folders it skips and the links it doesn't follow are in `_old_python` alone.
    from workflow import _old_python
    root = _with(tmp_path, "walk", HEALTHY, {
        "wrangler.toml": NO_BLOCK, "wrangler.jsonc": JSONC,
        "b/wrangler.toml": NO_BLOCK, "a/x/wrangler.json": "{}", "a/wrangler.toml": NO_BLOCK,
        "node_modules/pkg/wrangler.toml": NO_BLOCK, ".hidden/wrangler.toml": NO_BLOCK,
    }, page=False)
    outside = _with(tmp_path, "walk-outside", HEALTHY, {"web/wrangler.toml": NO_BLOCK}, page=False)
    (root / "c").symlink_to(outside / "web", target_is_directory=True)
    deep = _too_long_to_open(root, NO_BLOCK)
    want = (["wrangler.jsonc", "wrangler.toml", "a/wrangler.toml", "a/x/wrangler.json", "b/wrangler.toml"], [deep])
    assert _old_python.wrangler_configs(str(root)) == want
    assert doctor._wrangler_configs(types.SimpleNamespace(root=root)) == want
    # Doctor names the same objects, never a copy of its own.
    assert doctor.WRANGLER_TOML is _old_python.WRANGLER_TOML and doctor.WRANGLER_JSON is _old_python.WRANGLER_JSON
    assert not hasattr(doctor, "WRANGLER_SKIPPED") and _old_python.WRANGLER_SKIPPED == ("node_modules",)
    source = inspect.getsource(doctor)
    assert "os.walk(" not in inspect.getsource(doctor._wrangler_configs) and '"node_modules"' not in source
    assert not hasattr(_old_python, "_WRANGLER_CONFIGS")
    page = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8")
    line = next(ln for ln in page.splitlines() if ln.startswith("- `wrangler_configs`: in `_old_python.py`"))
    assert "the one walk" in line and "`_wrangler_configs`" in line and "#1117" in line, line


def _known_difference(words):
    """The known difference as each place names it (#1144): only what TOML or the profile's check refuses."""
    named = words.partition("known difference")[2]
    return ("a key or a table given twice" in named and "a value the check refuses" in named
            and "inline table" not in named and "dotted keys" not in named)


def test_old_pythons_comment_says_where_it_looks_for_a_config_and_names_the_known_difference():
    # #1114, #1144: the line comes with a config at the root or below it, found through the walk.
    text = (KIT / "scripts/workflow/_old_python.py").read_text(encoding="utf-8")
    comment = text[:text.index("_DOCTOR_LINES = (")].rsplit("\n\n", 1)[-1]
    words = " ".join(ln.lstrip("# ") for ln in comment.splitlines())
    assert "a Wrangler config at its root or below it, found through `wrangler_configs`" in words, words
    assert "a Wrangler config at its root, found" not in words, words
    assert _known_difference(words), words


def test_the_architecture_pages_wrangler_configs_line_says_where_the_short_report_looks():
    page = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8")
    line = next(ln for ln in page.splitlines() if ln.startswith("- `wrangler_configs`: in `_old_python.py`"))
    assert "counts only a config at the root" not in line and "#1144" in line and "below" in line, line
    assert _known_difference(line), line


def test_changelog_notes_1144_under_unreleased():
    notes = since_0110()
    entry = notes[re.search(r"^\*\*.*\(#1144[,)]", notes, re.M).start():]
    entry = entry[:entry.index("\n**", 1)] if "\n**" in entry[1:] else entry
    assert "below" in entry and _known_difference(entry) and "`VERSION` is unchanged" in entry, entry
    assert "`tests/test_doctor_architecture_overview.py`" in entry, entry  # the overview check's read of its escapes


# ---------- docs ----------


def _section(text, title):
    start = text.index(f"\n## {title}")
    end = text.find("\n## ", start + 1)
    return text[start:end if end != -1 else None]


def test_enforcement_section_5_names_the_previews_group_and_the_offer():
    sec = _section((KIT / "docs/enforcement.md").read_text(encoding="utf-8"), "5. Checking the set-up")
    assert "Previews" in sec and "\"Add try-it links\"" in sec and "`add_try_it_links`" in sec
    assert "`wrangler.toml`" in sec and "`[previews]`" in sec


def test_check_setup_hands_the_offer_to_the_upgrade_now_that_it_has_it():
    # #116 gave `upgrade-setup` the upgrade, so the offer is a row, no longer text.
    text = (KIT / "skills/check-setup/SKILL.md").read_text(encoding="utf-8")
    offers = text[text.index("## 3. The offers"):]
    assert "| `add_try_it_links` |" in offers and "#116" not in offers
    assert "add_try_it_links" in doctor.OFFERS


def test_changelog_notes_115_under_unreleased():
    notes = since_0110()
    entry = notes[re.search(r"^\*\*.*\(#115[,)]", notes, re.M).start():]
    entry = entry[:entry.index("\n**", 1)]
    assert "Previews" in entry and "`add_try_it_links`" in entry and "`docs/enforcement.md`" in entry
