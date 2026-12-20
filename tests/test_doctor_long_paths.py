"""#1059: doctor's "can't read file" messages keep a long path's file name,
cutting the middle of the path rather than its end: a file name that fits
beside `…/` within the limit (120 characters) is shown whole with the folders
before it cut, and one longer is cut alone, in its middle. Through `workflow
doctor --json`, as doctor's existing tests do (#69's files and fake `gh`)."""

import json
from pathlib import Path

from changelog_notes import entry
from kit_text import _read
from test_doctor import RULESET, _each_at_once, _project, _report
from test_doctor_github import _files
from test_doctor_require_checks import PROTECTED, _github, _run

MOST = 120  # what a given file's path is shown in, at most


def _line(report):
    return _github(report)["github.required_checks"]


def _folders(tmp_path, at_least):
    """A folder outside the checkout whose path is at least `at_least`
    characters long (it need not exist: the file in it isn't there)."""
    d = tmp_path / "input"
    while len(str(d)) < at_least:
        d = d / "a-folder-with-a-long-name"
    return d


def _shown(ln, reason="it isn't there"):
    """The path a new person's message names the --checks file by."""
    return ln["message"].split("the --checks file (")[1].split(f"): {reason}")[0]


def _checks_at(tmp_path, k, path):
    return (_project(tmp_path / k, profile=PROTECTED), (*_files(tmp_path / k, [RULESET]), "--checks", str(path)), {})


# #329's criterion: a 200-character path is named by its file name


def test_a_200_character_checks_path_that_cant_be_read_is_named_by_its_file_name(tmp_path):
    missing = _folders(tmp_path / "missing", 200) / "missing-checks.json"
    bad = _folders(tmp_path / "bad", 200) / "broken-checks.json"
    bad.parent.mkdir(parents=True)
    bad.write_text("{not json")
    assert len(str(missing)) >= 200 and len(str(bad)) >= 200
    calls = [_checks_at(tmp_path, k, f) for k, f in (("missing", missing), ("bad", bad))]
    missing_ln, bad_ln = (_line(r) for r in _each_at_once(tmp_path, _report, calls))
    assert missing_ln["status"] == "cant_check" and "/missing-checks.json): it isn't there" in missing_ln["message"], missing_ln
    assert bad_ln["status"] == "cant_check" and "/broken-checks.json): it isn't valid JSON" in bad_ln["message"], bad_ln
    for ln, f in ((missing_ln, missing), (bad_ln, bad)):
        shown = ln["message"].split("the --checks file (")[1].split("): ")[0]
        assert len(shown) == MOST and "…" in shown and shown.endswith("/" + f.name), shown
        assert shown.startswith(str(tmp_path)[:20]), shown  # the folders' start still shows, as well as their end


def test_a_checks_file_read_short_at_a_long_path_is_named_by_its_file_name_too(tmp_path):
    # `_checks_unread` names the file as `_given` does.
    f = _folders(tmp_path / "short", 200) / "short-checks.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps({"total_count": 5, "check_runs": [_run("tests"), _run("lint", n=2)]}))
    root, args, _ = _checks_at(tmp_path, "short", f)
    ln = _line(_report(tmp_path, root, *args))
    assert ln["status"] == "cant_check", ln
    shown = _shown(ln, "it holds 2 of the commit's 5 check runs.")
    assert len(shown) == MOST and shown.endswith("/short-checks.json") and "…" in shown, shown


def test_a_developers_message_names_a_long_path_by_its_file_name(tmp_path):
    f = _folders(tmp_path / "dev", 200) / "dev-checks.json"
    root, args, _ = _checks_at(tmp_path, "dev", f)
    ln = _line(_report(tmp_path, root, *args, env={"WORKFLOW_EXPERIENCE": "developer"}))
    assert ln["status"] == "cant_check" and "/dev-checks.json: it isn't there" in ln["message"], ln


# The file name kept whole, or cut alone, at the boundary


def _named(tmp_path, k, length):
    """A path past the limit whose file name is `length` characters, its
    start and end told apart from its middle."""
    name = "start-" + "n" * (length - len("start--end.json")) + "-end.json"
    assert len(name) == length
    return _folders(tmp_path / k, 40) / name


def test_a_file_name_that_fits_beside_the_cut_is_whole_and_one_longer_is_cut_alone(tmp_path):
    fits = MOST - len("…/")  # the longest file name shown whole
    paths = {k: _named(tmp_path, k, n) for k, n in (("under", fits - 1), ("exact", fits), ("over", fits + 1))}
    calls = [_checks_at(tmp_path, k, p) for k, p in paths.items()]
    under, exact, over = (_shown(_line(r)) for r in _each_at_once(tmp_path, _report, calls))
    # One shorter: its folders are cut, the one character of them there's room for left.
    assert under == "…" + str(paths["under"].parent)[-1:] + "/" + paths["under"].name, under
    # Exactly the length that fits beside `…/`: shown whole, every folder cut.
    assert exact == "…/" + paths["exact"].name, exact
    # One longer: the file name is cut alone, in its middle, its start and end kept.
    assert len(over) == MOST and over.startswith("…/start-") and over.endswith("-end.json"), over
    assert over.count("…") == 2 and paths["over"].name not in over, over


def test_a_long_file_name_with_no_folders_before_it_is_cut_in_its_middle(tmp_path):
    # At the file system's root: nothing before the name but `/`, so no `…/`.
    name = "start-" + "n" * 140 + "-end.json"
    root, args, _ = _checks_at(tmp_path, "bare", "/" + name)
    shown = _shown(_line(_report(tmp_path, root, *args)))
    assert len(shown) == MOST and shown.startswith("/start-") and shown.endswith("-end.json") and shown.count("…") == 1, shown


def test_a_path_at_the_limit_is_shown_whole_and_one_past_it_is_cut(tmp_path):
    # Under a short folder outside tmp_path, which can be longer than the
    # limit itself (#1108); the file isn't there either way.
    def at(length):
        d = Path("/w/input")
        name = "c" * (length - len(str(d)) - len("/.json")) + ".json"
        p = d / name
        assert len(str(p)) == length
        return p

    paths = {"limit": at(MOST), "past": at(MOST + 1)}
    limit, past = (_shown(_line(r)) for r in _each_at_once(tmp_path, _report, [_checks_at(tmp_path, k, p) for k, p in paths.items()]))
    assert limit == str(paths["limit"]), limit
    assert len(past) == MOST and "…" in past and past.endswith("/" + paths["past"].name), past


# A path inside the checkout


def test_a_long_checks_path_inside_the_checkout_is_named_without_the_checkouts_path(tmp_path):
    # A checkout's path longer than the cut keeps from the start: it is left
    # out before the cut, as it was when the path's end was cut.
    k = "w" * 40
    root = _project(tmp_path / k, profile=PROTECTED)
    f = root / "input" / ("d" * 140) / "checks.json"
    assert len(str(root)) > MOST // 3 and len(str(f)) >= 200
    ln = _line(_report(tmp_path, root, *_files(tmp_path / k, [RULESET]), "--checks", str(f)))
    shown = _shown(ln)
    assert ln["status"] == "cant_check" and k not in ln["message"], ln
    assert len(shown) == MOST and shown.startswith("input/ddd") and "…" in shown and shown.endswith("/checks.json"), shown


# Never longer than the limit, however small


def test_a_cut_path_is_never_longer_than_the_limit_even_with_no_room_for_the_name():
    from workflow import doctor

    for value in ("/aaaa/bbbbbbbb.json", "/bbbbbbbb.json", "bbbbbbbb.json"):
        for most in range(0, 4):
            assert len(doctor._shown_middle(value, most)) <= most, (value, most)
    # With room for a character of the name after `…/`, the cut is as before.
    assert doctor._shown_middle("/aaaa/bbbbbbbb.json", 3) == "…/…"
    assert doctor._shown_middle("/aaaa/bbbbbbbb.json", 5) == "…/…on"


# Docs


def test_the_architecture_page_lists_the_middle_cut():
    helper, = [ln for ln in _read("docs/architecture/scripts--workflow.md").splitlines() if ln.startswith("- `_shown_middle`")]
    assert "`_given_shown`" in helper and "#1059" in helper, helper


def test_the_docs_say_the_checkouts_path_is_left_out_before_the_cut_under_home_or_not():
    # #1060 left the checkout's path out before the cut with the checkout
    # under HOME too, where `_home` ran first and the cut could go through it.
    from workflow import doctor

    helper, = [ln for ln in _read("docs/architecture/scripts--workflow.md").splitlines() if ln.startswith("- `_shown_middle`")]
    docstring = " ".join(doctor._given_shown.__doc__.split())
    for text in (helper, docstring):
        assert "whether or not the checkout is under HOME" in text and "#1060" in text, text
        assert "a checkout not under HOME" not in text and "#1060's" not in text, text


def test_the_changelog_has_a_note_under_unreleased():
    note = entry("#1059")
    assert "file name" in note and "middle" in note, note
