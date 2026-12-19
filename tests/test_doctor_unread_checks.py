"""#329: doctor says when it couldn't read the checks that ran on the base
branch, rather than calling `github.required_checks` fine; its line on checks
that ran but neither the ruleset nor the profile requires reads plainly; and a
long path in a "can't read" message keeps its file name. Through `workflow
doctor --json`, as doctor's existing tests do (#69's files and fake `gh`)."""

import json

import fake_gh
from changelog_notes import entry
from kit_text import _read
from test_doctor import RULESET, _bin, _each_at_once, _project, _report, gh_routes
from test_doctor_github import _files
from test_doctor_require_checks import PROTECTED, SHA, TWO, _github, _given, _prof, _routes, _run, _runs


def _line(report):
    return _github(report)["github.required_checks"]


def _unreadable_gh():
    """A fake `gh` that answers the status but fails on the check runs."""
    routes = _routes([RULESET], runs=_runs(_run("tests"), _run("lint", n=2)))
    routes[f"repos/acme/demo/commits/{SHA}/check-runs"] = fake_gh.reply(exit=1, stderr="gh: Server Error (HTTP 502)")
    return routes


# The checks that ran, unread


def test_a_failing_gh_read_of_the_check_runs_is_cant_check_with_its_reason_and_fix(tmp_path):
    calls = [(_project(tmp_path / k, profile=PROTECTED), (), {"path": _bin(tmp_path / k, gh=_unreadable_gh()), "env": {"WORKFLOW_EXPERIENCE": k}})
             for k in ("new", "developer")]
    new, developer = (_line(r) for r in _each_at_once(tmp_path, _report, calls))
    for ln in (new, developer):
        assert ln["status"] == "cant_check" and ln["offer"] is None, ln
        assert "502" in ln["message"], ln
        assert ln["fix"], ln
    assert "couldn't be read" in new["message"] and "`tests`" in new["message"], new
    assert "--checks" in developer["fix"], developer
    assert new["message"] != developer["message"], (new, developer)


def test_gh_missing_or_answering_no_commit_is_cant_check_too(tmp_path):
    nosha = _routes([RULESET], runs=_runs(_run("lint", n=2)))
    nosha["repos/acme/demo/commits/main/status"] = fake_gh.pages({"state": "pending", "statuses": [], "total_count": 0})
    no_checks = {k: v for k, v in gh_routes().items() if "/commits/" not in k}  # GitHub's 404
    calls = [
        (_project(tmp_path / "a", profile=PROTECTED), _files(tmp_path / "a", [RULESET]), {"path": _bin(tmp_path / "a", gh=False)}),
        (_project(tmp_path / "b", profile=PROTECTED), (), {"path": _bin(tmp_path / "b", gh=nosha)}),
        (_project(tmp_path / "c", profile=PROTECTED), (), {"path": _bin(tmp_path / "c", gh=no_checks)}),
    ]
    for r in _each_at_once(tmp_path, _report, calls):
        ln = _line(r)
        assert (ln["status"], ln["offer"]) == ("cant_check", None), ln
        assert "couldn't be read" in ln["message"] and ln["fix"], ln


def test_a_read_that_comes_back_short_is_unread_never_none(tmp_path):
    # Its total_count says a page of check runs is missing.
    calls = [(_project(tmp_path / k, profile=PROTECTED), _given(tmp_path / k, checks), {}) for k, checks in (
        ("short", {"total_count": 3, "check_runs": [_run("tests"), _run("lint", n=2)], "statuses": []}),
        ("pages", [{"total_count": 400, "check_runs": [_run("tests")]}]),
    )]
    for r in _each_at_once(tmp_path, _report, calls):
        ln = _line(r)
        assert (ln["status"], ln["offer"]) == ("cant_check", None), ln
        assert "couldn't be read" in ln["message"] and "of the commit's" in ln["message"], ln


def test_an_unread_reason_is_worded_for_where_the_checks_came_from(tmp_path):
    # GitHub's answer is never called a file, and a new person gets no `gh` flags.
    short = _routes([RULESET], runs={"total_count": 400, "check_runs": [_run("tests")]})
    calls = [(_project(tmp_path / "gh", profile=PROTECTED), (), {"path": _bin(tmp_path / "gh", gh=short)})]
    # A --checks file is named by its path, as every other --checks error names it.
    for k, checks in (("two", {"total_count": 5, "check_runs": [_run("tests"), _run("lint", n=2)]}), ("empty", {}), ("other", {"foo": 1}), ("number", 5)):
        calls.append((_project(tmp_path / k, profile=PROTECTED), _given(tmp_path / k, checks), {}))
    gh, two, *odd = (_line(r) for r in _each_at_once(tmp_path, _report, calls))
    assert gh["status"] == "cant_check" and "GitHub's answer holds 1 of the commit's 400 check runs." in gh["message"], gh
    assert " file" not in gh["message"] and "--paginate" not in gh["message"], gh
    assert two["status"] == "cant_check" and "checks.json): it holds 2 of the commit's 5 check runs." in two["message"], two
    assert two["message"].count(" file") == 1, two
    for ln in odd:
        assert ln["status"] == "cant_check" and "checks.json): it isn't check runs or statuses, as GitHub gives them." in ln["message"], ln


def test_a_read_that_succeeds_with_no_check_runs_reports_as_before(tmp_path):
    calls = [
        (_project(tmp_path / "a", profile=PROTECTED), _given(tmp_path / "a", [_runs()]), {}),
        (_project(tmp_path / "b", profile=PROTECTED), (), {"path": _bin(tmp_path / "b", gh=_routes([RULESET], runs=_runs()))}),
    ]
    for r in _each_at_once(tmp_path, _report, calls):
        ln = _line(r)
        assert (ln["status"], ln["offer"]) == ("fine", None), ln
        assert ln["message"] == "GitHub requires the checks the kit's profile lists to pass before a pull request merges (`tests`).", ln


def test_the_gap_stays_a_gap_and_says_the_checks_that_ran_couldnt_be_read(tmp_path):
    calls = [
        (_project(tmp_path / "gap", profile=_prof("ruleset = true\n", TWO)), (), {"path": _bin(tmp_path / "gap", gh=_unreadable_gh())}),
        (_project(tmp_path / "none"), _files(tmp_path / "none", [RULESET]), {"path": _bin(tmp_path / "none", gh=_unreadable_gh())}),
        (_project(tmp_path / "dev", profile=_prof("ruleset = true\n", TWO)), (), {"path": _bin(tmp_path / "dev", gh=_unreadable_gh()), "env": {"WORKFLOW_EXPERIENCE": "developer"}}),
    ]
    gap, none, dev = (_line(r) for r in _each_at_once(tmp_path, _report, calls))
    assert gap["status"] == "gap" and "`lint`" in gap["message"], gap
    assert "couldn't be read" in gap["message"] and "502" in gap["message"], gap
    assert none["status"] == "note" and "couldn't be read" in none["message"], none
    # Its fix says how to read them, as well as the gap's own fix (#329).
    assert dev["status"] == "gap" and "unread" in dev["message"], dev
    assert "Require these checks" in dev["fix"] and "--checks" in dev["fix"], dev
    assert "Run the check again" in gap["fix"] and "Run the check again" in none["fix"], (gap, none)


# The wording of checks that ran but aren't required


def test_checks_that_ran_but_neither_list_requires_read_plainly(tmp_path):
    ran = [_runs(_run("tests"), _run("lint", "failure", n=2))]
    calls = [(_project(tmp_path / k, profile=PROTECTED), _given(tmp_path / k, ran), {"env": {"WORKFLOW_EXPERIENCE": k}}) for k in ("new", "developer")]
    new, developer = (_line(r) for r in _each_at_once(tmp_path, _report, calls))
    for ln in (new, developer):
        assert (ln["status"], ln["offer"]) == ("note", "require_checks"), ln
        assert "neither lists every check" not in ln["message"] and "not every check that ran is" not in ln["message"], ln
        assert ln["message"].count("`lint` (failing)") == 1, ln
    assert "GitHub's required checks" in new["message"] and "the kit's profile" in new["message"], new
    assert "Require these checks" in new["fix"], new
    assert "ruleset" in developer["message"] and "ci.required_checks" in developer["message"], developer


# Long paths keep their file name


def _long_dir(tmp_path):
    d = tmp_path / "input" / ("a-folder-with-a-long-name-" * 3) / ("another-long-folder-name-" * 3)
    d.mkdir(parents=True)
    return d


def test_a_long_checks_path_that_cant_be_read_is_named_by_its_file_name(tmp_path):
    missing = _long_dir(tmp_path / "missing") / "missing-checks.json"
    bad = _long_dir(tmp_path / "bad") / "broken-checks.json"
    bad.write_text("{not json")
    assert len(str(missing)) >= 200 and len(str(bad)) >= 200
    calls = [(_project(tmp_path / k, profile=PROTECTED), (*_files(tmp_path / k, [RULESET]), "--checks", str(f)), {})
             for k, f in (("missing", missing), ("bad", bad))]
    missing_ln, bad_ln = (_line(r) for r in _each_at_once(tmp_path, _report, calls))
    assert missing_ln["status"] == "cant_check" and "missing-checks.json" in missing_ln["message"], missing_ln
    assert "isn't there" in missing_ln["message"], missing_ln
    assert bad_ln["status"] == "cant_check" and "broken-checks.json" in bad_ln["message"], bad_ln
    assert "isn't valid JSON" in bad_ln["message"], bad_ln
    for ln in (missing_ln, bad_ln):
        assert "…" in ln["message"] and str(tmp_path) not in ln["message"], ln


def test_a_long_file_name_is_kept_whole_and_its_folders_are_cut(tmp_path):
    name = "checks-from-the-base-branch-of-the-repository-with-a-very-long-descriptive-file-name-indeed-yes.json"
    longer = "very-" * 30 + "long-checks.json"  # a name alone past the limit: cut alone, in its middle
    assert len(name) >= 100 and len(longer) > 120
    calls = [(_project(tmp_path / k, profile=PROTECTED), (*_files(tmp_path / k, [RULESET]), "--checks", str(_long_dir(tmp_path / k) / f)), {})
             for k, f in (("name", name), ("longer", longer))]
    whole, cut = (_line(r) for r in _each_at_once(tmp_path, _report, calls))
    assert whole["status"] == "cant_check" and f"/{name}): it isn't there" in whole["message"] and "…" in whole["message"], whole
    shown = cut["message"].split("the --checks file (")[1].split("): it isn't there")[0]
    assert shown.startswith("…/very-very-") and shown.endswith("-long-checks.json") and len(shown) <= 120, shown


def test_a_long_path_in_the_checkout_is_cut_after_the_checkouts_path_is_left_out(tmp_path):
    # As for every file given on the command line (`_given`): --rulesets here.
    root = _project(tmp_path, profile=PROTECTED)
    rel = "/".join(f"sub-folder-with-a-long-name-{n}" for n in ("one", "two", "three")) + "/sub-folder-four/missing-rulesets.json"
    report = _report(tmp_path, root, "--rulesets", str(root / rel), path=_bin(tmp_path, gh=False))
    named = [ln for ln in report["lines"] if "--rulesets file (" in ln["message"]]
    assert named, report["lines"]
    for ln in named:
        assert "the --rulesets file (sub-folder-with-a-long-name-one/" in ln["message"] and "/missing-rulesets.json)" in ln["message"], ln
        assert str(root) not in ln["message"] and str(tmp_path) not in ln["message"], ln


def test_a_long_json_errors_text_keeps_its_reason_beside_the_file_name(tmp_path):
    # Python's only long ValueError here: a number past its digit limit. Its
    # reason is at its start, so the text is cut at its end, never its middle.
    f = _long_dir(tmp_path) / "long-number-checks.json"
    f.write_text("[" + "9" * 5000 + "]")
    assert len(str(f)) >= 200
    ln = _line(_report(tmp_path, _project(tmp_path, profile=PROTECTED), *_files(tmp_path, [RULESET]), "--checks", str(f)))
    assert ln["status"] == "cant_check" and "long-number-checks.json" in ln["message"], ln
    assert "it can't be read (ValueError: Exceeds the limit (4300 digits) for integer string" in ln["message"], ln


def test_a_short_path_is_shown_whole(tmp_path):
    root = _project(tmp_path, profile=PROTECTED)
    f = tmp_path / "c.json"
    ln = _line(_report(tmp_path, root, *_files(tmp_path, [RULESET]), "--checks", str(f)))
    assert ln["status"] == "cant_check" and str(f) in ln["message"] and "…" not in ln["message"], ln


# Docs


def test_the_architecture_rule_claims_only_the_required_checks_line():
    # `_status_contexts` (the merge group's line) still reads unread checks as
    # no statuses, so the page's rule names only the line #329 changed.
    rule, = [ln for ln in _read("docs/architecture/scripts--workflow.md").splitlines() if ln.startswith("- `doctor.py`: the checks that ran")]
    assert "A line never reads an unread answer as none ran" not in rule, rule
    assert "`github.required_checks` and its `require_checks` offer never read an unread answer as none ran" in rule, rule
    assert "`_status_contexts`" in rule and "no statuses" in rule, rule


def test_the_changelog_has_a_note_under_unreleased():
    note = entry("#329")
    assert "couldn't be read" in note and "--checks" in note and "file name" in note, note
