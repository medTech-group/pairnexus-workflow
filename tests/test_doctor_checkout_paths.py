"""#1060: a file given to doctor on the command line (`--checks`,
`--rulesets`) inside the checkout is named relative to the checkout before a
long path is cut, whether HOME is beside the checkout or above it (root
`/home/alex/shop`, HOME `/home/alex`: `/home/alex/shop/c.json` shows
`c.json`, not `~/shop/c.json`); a file in a folder beside the checkout whose
name starts with the checkout's (`proj2` beside `proj`) is never named as
relative to it. Through `workflow doctor --json`, as doctor's existing tests
do (#69's files and fake `gh`)."""

from changelog_notes import entry
from conftest import shown_whole
from kit_text import _read
from test_doctor import RULESET, _each_at_once, _project, _report
from test_doctor_github import _files
from test_doctor_require_checks import PROTECTED, _github

MOST = 120  # what a given file's path is shown in, at most
LONG = "d" * 140  # a folder name that makes a path inside the checkout long


def _checks(report, reason="it isn't there"):
    """The path a new person's `github.required_checks` message names the
    --checks file by."""
    msg = _github(report)["github.required_checks"]["message"]
    assert "the --checks file (" in msg, msg
    return msg.split("the --checks file (")[1].split(f"): {reason}")[0]


def _rulesets(report, reason="it isn't there"):
    """The path every `cant_check` line naming the --rulesets file names it
    by: one path, whichever line."""
    shown = {ln["message"].split("the --rulesets file (")[1].split(f"): {reason}")[0]
             for ln in report["lines"] if "the --rulesets file (" in ln["message"]}
    assert len(shown) == 1, shown
    return shown.pop()


def _layout(tmp_path, k, home_above):
    """(the checkout, HOME): the checkout `<k>/alex/proj`, with HOME
    `<k>/alex` above it, or `<k>/home` beside it."""
    base = tmp_path / k / "alex"
    root = _project(base, profile=PROTECTED)
    home = base if home_above else tmp_path / k / "home"
    home.mkdir(parents=True, exist_ok=True)
    return root, home


def _calls(tmp_path, home_above, path_of):
    """Doctor's calls for --checks and for --rulesets, each given the path
    `path_of(root)` with the layout's HOME."""
    calls = []
    for flag in ("--checks", "--rulesets"):
        k = f"{flag[2:]}-{'above' if home_above else 'beside'}"
        root, home = _layout(tmp_path, k, home_above)
        args = (*_files(tmp_path / k, [RULESET]), "--checks", str(path_of(root))) if flag == "--checks" \
            else ("--rulesets", str(path_of(root)))
        calls.append((root, args, {"home": home}))
    return calls


def _shown_both(tmp_path, path_of):
    """{(flag, HOME's place): the path shown}, for --checks and --rulesets
    with HOME beside the checkout and above it."""
    calls = _calls(tmp_path, False, path_of) + _calls(tmp_path, True, path_of)
    reports = _each_at_once(tmp_path, _report, calls)
    keys = [("--checks", "beside"), ("--rulesets", "beside"), ("--checks", "above"), ("--rulesets", "above")]
    return {key: (_checks(r) if key[0] == "--checks" else _rulesets(r)) for key, r in zip(keys, reports)}


# The ticket's example: root /home/alex/shop, HOME /home/alex


def test_a_file_in_the_checkout_is_named_relative_to_it_with_home_beside_it_or_above_it(tmp_path):
    shown = _shown_both(tmp_path, lambda root: root / "c.json")
    assert shown == dict.fromkeys(shown, "c.json"), shown  # never `~/proj/c.json`


def test_a_long_path_in_the_checkout_is_named_relative_to_it_before_the_cut_with_home_above_it_too(tmp_path):
    shown = _shown_both(tmp_path, lambda root: root / "input" / LONG / "checks.json")
    for key, s in shown.items():
        assert len(s) == MOST and s.startswith("input/ddd") and "…" in s and s.endswith("/checks.json"), (key, s)
        assert "~" not in s and "alex" not in s and "proj" not in s, (key, s)


def test_the_checkout_itself_given_as_the_file_is_named_dot(tmp_path):
    # A folder, so it can't be read; named as the checkout's other lines name it.
    calls = [(root, ("--rulesets", str(root)), {"home": home}) for root, home in
             (_layout(tmp_path, "dot-beside", False), _layout(tmp_path, "dot-above", True))]
    for r in _each_at_once(tmp_path, _report, calls):
        msgs = [ln["message"] for ln in r["lines"] if "the --rulesets file (" in ln["message"]]
        assert msgs and all("the --rulesets file (.)" in m for m in msgs), msgs


# A folder beside the checkout whose name starts with the checkout's


def test_a_file_in_a_sibling_folder_starting_with_the_checkouts_name_is_never_named_relative_to_it(tmp_path):
    shown = _shown_both(tmp_path, lambda root: root.parent / "proj2" / "c.json")
    for flag in ("--checks", "--rulesets"):
        assert shown[(flag, "above")] == "~/proj2/c.json", shown
        assert shown[(flag, "beside")] == shown_whole(tmp_path / f"{flag[2:]}-beside" / "alex" / "proj2" / "c.json"), shown


def test_a_long_path_in_a_sibling_folder_is_cut_but_never_named_relative_to_the_checkout(tmp_path):
    shown = _shown_both(tmp_path, lambda root: root.parent / "proj2" / LONG / "checks.json")
    for key, s in shown.items():
        assert len(s) == MOST and "…" in s and s.endswith("/checks.json"), (key, s)
        assert not s.startswith((".", "ddd")), (key, s)
    assert shown[("--checks", "above")].startswith("~/proj2/ddd"), shown


def test_the_checkouts_path_before_a_cut_in_a_message_keeps_it_whole(tmp_path):
    # A cut sibling path can end just after the checkout's path
    # (`<root>…ddd…/checks.json`); pytest's tmp_path is too long to reach that
    # through `doctor --json`, so `_relative` is called as doctor calls it.
    from test_doctor_architecture import _inputs
    from workflow import doctor

    root = tmp_path / "x" / "proj"
    root.mkdir(parents=True)
    i = _inputs(root)
    r = str(root)
    assert doctor._relative(i, r + "…ddd…/checks.json") == r + "…ddd…/checks.json"
    assert doctor._relative(i, r + "2/c.json") == r + "2/c.json"
    # Still left out where no name goes on after it.
    assert doctor._relative(i, r) == "."
    assert doctor._relative(i, f"in {r}: denied") == "in .: denied"
    assert doctor._relative(i, r + "/input/c.json") == "input/c.json"


# A checkout reached through a symlink (Known defects #950)


def test_a_relative_path_in_a_checkout_reached_through_a_symlink_is_named_relative_to_it(tmp_path):
    # CLAUDE_PROJECT_DIR is the link, while `--checks x.json` is made
    # absolute against the working directory's real path.
    real, home = _layout(tmp_path, "linked", False)
    link = tmp_path / "linked" / "link"
    link.symlink_to(real, target_is_directory=True)
    r = _report(tmp_path / "linked", link, *_files(tmp_path / "linked", [RULESET]), "--checks", "x.json", home=home)
    assert _checks(r) == "x.json", _checks(r)


# Docs


def test_the_changelog_has_a_note_under_unreleased():
    note = entry("#1060")
    assert "HOME" in note and "relative" in note, note


def test_the_architecture_page_lists_the_folder_as_given_and_real_and_the_path_comparison():
    # The two helpers `_home` and `_in_checkout` share (Reuse, not copies).
    lines = _read("docs/architecture/scripts--workflow.md").splitlines()
    for name in ("_given_and_real", "_after"):
        helper, = [ln for ln in lines if ln.startswith(f"- `{name}`")]
        assert "`doctor.py`" in helper and "`_home`" in helper and "`_in_checkout`" in helper, helper
        assert "#1060" in helper, helper


def test_the_docs_no_longer_claim_a_sibling_going_on_otherwise_is_still_cut():
    # `proj-old`, `proj x` and `proj.` beside `proj` were still cut by
    # `_relative` with a checkout not under HOME until #1062, which names
    # them whole too: neither text claims they are still cut.
    from workflow import doctor

    docstring = " ".join(doctor._relative.__doc__.split())
    note = entry("#1060")
    assert "a letter, digit or `_`" in note and "`proj2`" in note, note
    for text in (note, docstring):
        assert "`proj-old`" in text and "#1062" in text, text
        assert "still cut" not in text and "is still named as relative" not in text, text
