"""#1062: doctor never cuts the checkout's path out of a path beside it or
around it. A `--checks` or `--rulesets` file in a folder beside the checkout
whose name starts with the checkout's (`proj2`, `proj-old`, `proj+x`,
`proj x`, `proj.`) is named whole; a path that holds the checkout's path
inside it (`<D>/mirror<D>/proj/c.json`), given or in `gh`'s error text, is
named whole; a file inside the checkout is still named relative to it, the
checkout itself as `.`. In free text the checkout's path is matched only at a
path's start and end. Through `workflow doctor --json`, as doctor's existing
tests do; a case that needs a checkout path shorter than pytest's `tmp_path`
gives is tested on the helpers doctor calls."""

from pathlib import Path

import pytest

from changelog_notes import entry
from kit_text import _read
from conftest import shown_whole
from test_doctor import RULESET, _bin, _each_at_once, _lines, _prof, _project, _report, gh_routes
from test_doctor_checkout_paths import _checks, _layout, _rulesets, _shown_both
from test_doctor_github import _files
from test_doctor_require_checks import PROTECTED

SIBLINGS = ("proj2", "proj-old", "proj+x", "proj x", "proj.", "proj (1)", "proj~", "proj..x",
            "proj, v2", "proj. x", "proj- x", "proj; old", "proj! x", "proj) x", "proj: x")
DEVELOPER = {"WORKFLOW_EXPERIENCE": "developer"}


# A folder beside the checkout whose name starts with the checkout's


@pytest.mark.parametrize("name", SIBLINGS)
def test_a_file_in_a_sibling_folder_is_named_whole_with_home_beside_or_above(tmp_path, name):
    shown = _shown_both(tmp_path, lambda root: root.parent / name / "c.json")
    for flag in ("--checks", "--rulesets"):
        assert shown[(flag, "above")] == f"~/{name}/c.json", shown
        assert shown[(flag, "beside")] == shown_whole(tmp_path / f"{flag[2:]}-beside" / "alex" / name / "c.json"), shown


@pytest.mark.parametrize("name", ("proj-old", "proj x", "proj."))
def test_a_sibling_folder_given_itself_is_named_whole(tmp_path, name):
    # A folder, so it can't be read: `(<D>/proj x)` is never `(. x)`.
    root, home = _layout(tmp_path, "self", False)
    (root.parent / name).mkdir()
    r = _report(tmp_path / "self", root, "--rulesets", str(root.parent / name), home=home)
    msgs = [ln["message"] for ln in r["lines"] if "the --rulesets file (" in ln["message"]]
    assert msgs and all(f"the --rulesets file ({shown_whole(root.parent / name)})" in m for m in msgs), msgs


# A path that holds the checkout's path inside it


def test_a_given_path_around_the_checkouts_is_named_whole_with_home_above(tmp_path):
    # `<D>/mirror<D>/proj/c.json`, HOME `<D>`: named `~/mirror<D>/proj/c.json`,
    # never `~/mirrorc.json`.
    root, home = _layout(tmp_path, "m", True)
    given = Path(f"{root.parent}/mirror{root}") / "c.json"
    r = _report(tmp_path / "m", root, "--rulesets", str(given), home=home)
    assert _rulesets(r) == shown_whole(f"~/mirror{root}/c.json"), _rulesets(r)


def _helpers(tmp_path, root, home):
    from test_doctor_architecture import _env, _inputs

    return _inputs(root, environ={**_env(), "HOME": str(home)})


AROUND_OR_BESIDE = (
    "/w/mirror/w/proj/c.json", "/w/proj-old/c.json", "/w/proj x/c.json", "/w/proj./c.json", "/w/proj+x/c.json",
    "/w/proj, x/c.json", "/w/proj. x/c.json", "/w/proj- x/c.json", "/w/proj; x/c.json", "/w/proj) x/c.json", "/w/proj- x",
    # a folder whose name ends in a space, `(`, `"` or `<` just before the checkout's path
    "/w/x /w/proj/c.json", "/w/x(/w/proj/c.json", '/w/x"/w/proj/c.json', "/w/x</w/proj/c.json",
)


@pytest.mark.parametrize("given", AROUND_OR_BESIDE)
def test_a_given_path_around_or_beside_a_short_checkout_is_named_whole(tmp_path, given):
    # pytest's tmp_path makes a mirror path too long to show uncut through
    # `doctor --json`, so with a short checkout path the helpers are called as
    # doctor calls them: the file named (`_given_shown`, in `_given`), then
    # the line it is in (`_waits`), which never matches the name again as text.
    from workflow import doctor

    i = _helpers(tmp_path, Path("/w/proj"), tmp_path / "home")
    assert doctor._given_shown(i, given) == given
    line = doctor._waits(i, "github.ruleset", doctor.Words("it", "it"), doctor._given(i, given, "--checks"))
    assert f"the --checks file ({given}): it isn't there." in line.message.new, line.message
    assert f"--checks {given}: it isn't there." in line.message.developer, line.message


def test_a_given_path_in_a_short_checkout_is_named_relative_to_it(tmp_path):
    from workflow import doctor

    i = _helpers(tmp_path, Path("/w/proj"), tmp_path / "home")
    assert doctor._given_shown(i, "/w/proj/c.json") == "c.json"
    assert doctor._given_shown(i, "/w/proj") == "."
    line = doctor._waits(i, "github.ruleset", doctor.Words("it", "it"), doctor._given(i, "/w/proj/c.json", "--checks"))
    assert "the --checks file (c.json): it isn't there." in line.message.new, line.message


def test_a_runs_file_in_a_sibling_folder_is_named_whole(tmp_path):
    from test_doctor import _project
    from test_doctor_cloud import DEV, _environments_line, _envs, _no_gh

    root = _project(tmp_path)
    given = root.parent / "proj- x" / "runs.json"
    ln = _environments_line(tmp_path, root, "--runs", str(given), envs=_envs("Default"), path=_no_gh(tmp_path), env=DEV)
    assert f"--runs {shown_whole(given)}: it isn't there" in ln["message"], ln


# A given file's name, in the lines on checks, pull requests or runs that
# couldn't be read, with a short checkout path: each shows the file's reason
# as it is, never matched again as text (`/w/proj: x` never `.: x`).
SHORT_GIVEN = ("/w/proj: x/f.json", "/w/x /w/proj/f.json")


def _short_checkout(tmp_path, profile=_prof('experience = "new"\nruleset = true\n'), **given):
    """Inputs as doctor makes them, with the checkout at `/w/proj`: the
    profile read from a project in tmp_path, GitHub's answers from files and
    no `gh` on the PATH."""
    import dataclasses

    from test_doctor_architecture import _env, _inputs

    real = _project(tmp_path / "real", profile=profile, vendored=False)
    rulesets, repo = _files(tmp_path, [RULESET])[1::2]
    env = {**_env(), "HOME": str(tmp_path / "home"), "PATH": str(_bin(tmp_path, gh=False))}
    return dataclasses.replace(_inputs(real, environ=env, rulesets_file=rulesets, repo_file=repo, **given), root=Path("/w/proj"))


def _named(line, flag, given):
    assert f"the {flag} file ({given}): it isn't there" in line.message.new, line.message
    assert f"{flag} {given}: it isn't there" in line.message.developer, line.message


@pytest.mark.parametrize("given", SHORT_GIVEN)
def test_the_line_on_checks_that_ran_unread_names_a_given_file_whole(tmp_path, given):
    # `_unread_ran`: the profile lists no checks.
    from workflow import doctor

    lines = {ln.id: ln for ln in doctor.check_required_checks(_short_checkout(tmp_path, checks_file=given))}
    assert "couldn't be read, so none can be offered" in lines["github.required_checks"].message.new, lines
    _named(lines["github.required_checks"], "--checks", given)


@pytest.mark.parametrize("given", SHORT_GIVEN)
def test_the_required_checks_line_on_checks_it_couldnt_see_names_a_given_file_whole(tmp_path, given):
    # The profile lists the check GitHub requires.
    from workflow import doctor

    lines = {ln.id: ln for ln in doctor.check_required_checks(_short_checkout(tmp_path, PROTECTED, checks_file=given))}
    assert lines["github.required_checks"].status == "cant_check", lines
    _named(lines["github.required_checks"], "--checks", given)


@pytest.mark.parametrize("given", SHORT_GIVEN)
def test_the_profile_checks_line_on_pull_requests_unread_names_a_given_file_whole(tmp_path, given):
    from workflow import doctor

    lines = {ln.id: ln for ln in doctor.check_required_checks(_short_checkout(tmp_path, checks_file=given, prs_file=given))}
    assert lines["github.profile_checks"].status == "cant_check", lines
    _named(lines["github.profile_checks"], "--prs", given)


@pytest.mark.parametrize("given", SHORT_GIVEN)
def test_the_runs_note_names_a_given_file_whole(tmp_path, given):
    import json

    from test_doctor_cloud import _envs
    from workflow import doctor

    envs = tmp_path / "envs.json"
    envs.write_text(json.dumps(_envs("Default")))
    lines = doctor.check_environments(_short_checkout(tmp_path, environments_file=str(envs), runs_file=given))
    assert [ln.status for ln in lines] == ["note"], lines
    _named(lines[0], "--runs", given)


# Free text: the checkout's path only at a path's start and end


@pytest.mark.parametrize("text", [
    "open /mnt/w/proj/hosts.yml: denied",   # a path around the checkout's
    "open /w/mirror/w/proj/c.json: denied",
    "open /w/proj-old/c.json: denied",       # a path beside it
    "open /w/proj+x/c.json: denied",
    "open /w/proj x/c.json: denied",
    "open /w/proj (1)/c.json: denied",
    "open /w/proj./c.json: denied",
    "open /w/proj..x/c.json: denied",
    "open /w/proj~/c.json: denied",
    "open /w/proj2/c.json: denied",
    "open /w/projé/c.json: denied",
    "/w/proj…ddd…/checks.json",               # a cut path
    "x/w/proj/c.json",                        # not at a path's start
    # punctuation and a space mid-text: a folder beside it (`proj, x`)
    # reads the same as the checkout and a word after it, so it is kept whole
    "open /w/proj- x/h.yml: denied",
    "open /w/proj, x/h.yml: denied",
    "open /w/proj  x/h.yml: denied",
    "open /w/proj; x/h.yml: denied",
    "in /w/proj, then",
    "open /w/proj-",                          # a name going on at the text's end
    "open /w/proj~",
    "open /w/proj) x/h.yml: denied",          # a bracket closing none opened before it
    "path=/w/mirror/w/proj/h.yml",
])
def test_free_text_keeps_a_path_beside_or_around_the_checkouts_whole(tmp_path, text):
    from workflow import doctor

    i = _helpers(tmp_path, Path("/w/proj"), tmp_path / "home")
    assert doctor._relative(i, text) == text


@pytest.mark.parametrize("text, shown", [
    ("/w/proj", "."),
    ("/w/proj/c.json", "c.json"),
    ("open /w/proj/input/c.json: denied", "open input/c.json: denied"),
    ("in /w/proj: denied", "in .: denied"),
    ("could not read /w/proj.", "could not read .."),
    # the checkout followed by a bare separator: the checkout itself
    ("open /w/proj/: is a directory", "open .: is a directory"),
    ('open "/w/proj/": is a directory', 'open ".": is a directory'),
    ("open /w/proj/", "open ."),
    ("open /w/proj/, then", "open ., then"),
    # a bare separator, then punctuation with a `.` in it: the checkout itself
    ("(see /w/proj/).", "(see .)."),
    ("(in /w/proj/). Retry", "(in .). Retry"),
    ('open "x /w/proj/".', 'open "x .".'),
    ("open /w/proj/!.", "open .!."),
    # a `.` or `..` just after the separator is a name, never punctuation
    ("open /w/proj/..: denied", "open ..: denied"),
    ("open /w/proj/.: is a directory", "open .: is a directory"),
    ("open /w/proj/..", "open .."),
    ("open (/w/proj/.)", "open (.)"),
    ("open /w/proj//h.yml: denied", "open h.yml: denied"),
    ("open /w/proj/.github/h.yml: denied", "open .github/h.yml: denied"),
    # a path after `=`, `:` or `,`, and a bracket or quote closing one opened just before it
    ("config path=/w/proj/h.yml denied", "config path=h.yml denied"),
    ("file:/w/proj/h.yml denied", "file:h.yml denied"),
    ("a,/w/proj/h.yml", "a,h.yml"),
    ("could not read (/w/proj).", "could not read (.)."),
    ("could not read '/w/proj' or [/w/proj] now", "could not read '.' or [.] now"),
    ("in /w/proj", "in ."),
    ("'/w/proj/c.json' is missing", "'c.json' is missing"),
    ('"/w/proj" is missing', '"." is missing'),
    ("(/w/proj/c.json)", "(c.json)"),
    ("[/w/proj/a] and `/w/proj/b`", "[a] and `b`"),
    ("/w/proj/a and /w/proj/b", "a and b"),
    ("/w/proj/a and /w/proj-old/b", "a and /w/proj-old/b"),
])
def test_free_text_still_names_the_checkout_and_its_files_relative_to_it(tmp_path, text, shown):
    from workflow import doctor

    i = _helpers(tmp_path, Path("/w/proj"), tmp_path / "home")
    assert doctor._relative(i, text) == shown


@pytest.mark.parametrize("text, shown", [
    ("gh: open /w/proj- x/h.yml: denied", "gh: open ~/proj- x/h.yml: denied"),
    ("gh: open /w/proj, x/h.yml: denied", "gh: open ~/proj, x/h.yml: denied"),
    ("gh: open /w/proj  x/h.yml: denied", "gh: open ~/proj x/h.yml: denied"),
    ("gh: open /w/proj/h.yml: denied", "gh: open h.yml: denied"),
    ("gh: open /w/proj/: is a directory", "gh: open .: is a directory"),
])
def test_gh_error_text_naming_a_folder_beside_the_checkout_under_home_shows_home_as_a_tilde(tmp_path, text, shown):
    # `_scrubbed` names a file in the checkout relative to it before HOME is
    # made `~`, so a folder beside it is never taken for the checkout first.
    from workflow import doctor

    i = _helpers(tmp_path, Path("/w/proj"), Path("/w"))
    assert doctor._scrubbed(i, text) == shown


@pytest.mark.parametrize("text, shown", [
    ("gh: open /w/proj/: is a directory", "gh: open .: is a directory"),
    ('gh: open "/w/proj/": is a directory', 'gh: open ".": is a directory'),
    ("gh: open /w/proj//h.yml: denied", "gh: open h.yml: denied"),
    ("gh: config path=/w/proj/h.yml denied", "gh: config path=h.yml denied"),
    ("gh: file:/w/proj/h.yml denied", "gh: file:h.yml denied"),
    ("gh: could not read (/w/proj).", "gh: could not read (.)."),
    ("gh: open /w/proj) x/h.yml: denied", "gh: open /w/proj) x/h.yml: denied"),
])
def test_gh_error_text_naming_the_checkout_or_a_file_in_it(tmp_path, text, shown):
    from workflow import doctor

    i = _helpers(tmp_path, Path("/w/proj"), tmp_path / "home")
    assert doctor._scrubbed(i, text) == shown


def test_a_relative_checkout_path_never_cuts_dot_slash_out_of_text(tmp_path, monkeypatch):
    # CLAUDE_PROJECT_DIR=.: the checkout is `.`, so its path as given is never
    # matched in text (`../x`, `proj./x`), only its real path.
    from workflow import doctor

    root = tmp_path / "w" / "proj"
    root.mkdir(parents=True)
    monkeypatch.chdir(root)
    i = _helpers(tmp_path, Path("."), tmp_path / "home")
    for text in ("open ../proj-old/c.json: denied", f"open {root.parent}/proj./c.json: denied", "./x and ../y"):
        assert doctor._relative(i, text) == text
    assert doctor._relative(i, f"open {root}/c.json: denied") == "open c.json: denied"


def test_a_sibling_file_with_claude_project_dir_dot_is_named_whole(tmp_path):
    root, home = _layout(tmp_path, "dot", False)
    sibling = root.parent / "proj." / "c.json"
    r = _report(tmp_path / "dot", root, "--rulesets", str(sibling), home=home, env={"CLAUDE_PROJECT_DIR": "."})
    assert _rulesets(r) == shown_whole(sibling), _rulesets(r)


# `gh`'s error text


def _gh_said(tmp_path, k, stderr_of, home_above=False):
    """The developer message of the ruleset line when `gh api` for the
    rulesets fails with `stderr_of(root)`."""
    import fake_gh

    root, home = _layout(tmp_path, k, home_above)
    routes = gh_routes()
    routes["repos/acme/demo/rulesets"] = fake_gh.reply(exit=1, stderr=stderr_of(root))
    work = tmp_path / k / "work"
    work.mkdir()
    r = _report(work, root, path=_bin(work, gh=routes), home=home, env=DEVELOPER)
    return root, _lines(r)["github.ruleset"]["message"]


def _uncut(text):
    """`gh`'s line as doctor shows it with nothing taken out of it: whole, or
    cut only at its end (`_scrubbed`'s 120 characters), however long
    pytest's tmp_path is."""
    from workflow import doctor

    return doctor._shown(text, 120)


def test_gh_error_text_naming_a_path_around_the_checkouts_keeps_it_whole(tmp_path):
    root, said = _gh_said(tmp_path, "around", lambda root: f"gh: open /mnt{root}/h.yml: denied")
    assert _uncut(f"gh: open /mnt{root}/h.yml: denied") in said, said


def test_gh_error_text_naming_a_sibling_path_keeps_it_whole(tmp_path):
    root, said = _gh_said(tmp_path, "sib", lambda root: f"gh: open {root.parent}/proj-old/h.yml: denied")
    assert _uncut(f"gh: open {root.parent}/proj-old/h.yml: denied") in said, said


def test_gh_error_text_naming_a_file_in_the_checkout_names_it_relative_to_it(tmp_path):
    _, said = _gh_said(tmp_path, "in", lambda root: f"gh: open {root}/h.yml: denied")
    assert "open h.yml: denied" in said, said


def test_gh_error_text_naming_a_file_in_the_checkout_under_home_names_it_relative_to_it(tmp_path):
    # As a given file is (#1060): never `~/proj/h.yml`.
    root, said = _gh_said(tmp_path, "home", lambda root: f"gh: open {root}/h.yml: denied", home_above=True)
    assert "open h.yml: denied" in said and "~" not in said, said


def test_gh_error_text_naming_another_file_under_home_still_shows_home_as_a_tilde(tmp_path):
    root, said = _gh_said(tmp_path, "tilde", lambda root: f"gh: open {root.parent}/proj-old/h.yml: denied", home_above=True)
    assert "open ~/proj-old/h.yml: denied" in said and str(root.parent) not in said, said


# Docs


def test_the_changelog_has_a_note_under_unreleased():
    note = entry("#1062")
    for word in ("proj-old", "`proj x`", "`proj.`", "mirror", "`gh`", "`.`", "CLAUDE_PROJECT_DIR=."):
        assert word in note, (word, note)


def test_the_architecture_page_names_where_the_path_ends_after_a_bare_separator():
    # #1111: the page's `_relative` line names the end `_ENDS_SEP` gives after
    # a separator with no name after it, the checkout shown as `.`, and keeps
    # "never punctuation and a space mid-text" to the path with no separator
    # after it (`_ENDS_BARE`), as the code does.
    line, = [ln for ln in _read("docs/architecture/scripts--workflow.md").splitlines() if ln.startswith("- `_relative`")]
    assert "`_ENDS_SEP`" in line and "`open /w/proj/, then` gives `open ., then`" in line, line
    assert "#1111" in line, line
    never = "never punctuation and a space mid-text"
    assert line.count(never) == 1, line
    clause = line.split(never)[0].rsplit(";", 1)[-1]  # the clause it ends
    assert "no separator" in clause and "`_ENDS_BARE`" in clause and "`_ENDS_SEP`" not in clause, clause


def test_the_changelog_has_a_note_for_the_page_line_under_unreleased():
    note = entry("#1111")
    assert "`_ENDS_SEP`" in note and "`open ., then`" in note and "scripts--workflow.md" in note, note
