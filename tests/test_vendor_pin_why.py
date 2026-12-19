"""The mattpocock pin warning says why the commit is unknown (#1058).
Through `workflow vendor …` (`cli.main`), in a temporary project."""

import json
import os
import shutil

import pytest
from changelog_notes import entry
from conftest import git
from test_vendor_evidence import kit, mattpocock, proj  # noqa: F401  (fixtures)

from workflow import cli, vendor


def _vendor(*args, project) -> int:
    return cli.main(["vendor", *args, "--project", str(project)])


def _pin_lines(err: str) -> list[str]:
    return [l for l in err.splitlines() if "mattpocock checkout" in l]


def _stub_git(tmp_path, monkeypatch, script: str) -> None:
    """A `git` first on the PATH that runs `script` (a shell body)."""
    stub = tmp_path / "stub-bin"
    stub.mkdir()
    (stub / "git").write_text("#!/bin/sh\n" + script + "\n")
    (stub / "git").chmod(0o755)
    monkeypatch.setenv("PATH", f"{stub}{os.pathsep}{os.environ.get('PATH', '')}")


def _install_and_strict(kit, proj, mattpocock, capsys, why: str) -> None:
    """The warning names `why`; the lock records the commit as unknown; and
    `--strict-pin` refuses with the same reason, writing nothing."""
    strict = proj.parent / "strict-proj"
    (strict / ".claude").mkdir(parents=True)
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), "--strict-pin", project=strict) == 1
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert f"the mattpocock checkout is at an unknown commit ({why}), but the kit pins" in err
    assert "check out the pinned SHA, or drop --strict-pin" in err
    assert not (strict / vendor.LOCK).exists()

    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    err = capsys.readouterr().err
    assert "Traceback" not in err
    lines = _pin_lines(err)
    assert len(lines) == 1, err
    assert f"unknown commit ({why}), but the kit pins" in lines[0]
    assert "unknown commit ()" not in err
    assert json.loads((proj / vendor.LOCK).read_text())["mattpocock_sha"] is None


NOT_STARTED = "`git` couldn't be started (none on the PATH, or not runnable)"


def test_no_git_on_the_path(mattpocock, kit, proj, capsys, tmp_path, monkeypatch):
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    _install_and_strict(kit, proj, mattpocock, capsys, NOT_STARTED)


@pytest.mark.parametrize("make", ["not executable", "no such interpreter", "a folder"])
def test_a_git_on_the_path_that_cannot_run(mattpocock, kit, proj, capsys, tmp_path, monkeypatch, make):
    """A `git` that is on the PATH but can't be started is never worded as
    none on the PATH: the reason says only what is known."""
    bin_ = tmp_path / "bad-bin"
    bin_.mkdir()
    if make == "a folder":
        (bin_ / "git").mkdir()
    else:
        (bin_ / "git").write_text("#!/no/such/sh\nexit 0\n")
        (bin_ / "git").chmod(0o644 if make == "not executable" else 0o755)
    monkeypatch.setenv("PATH", str(bin_))
    _install_and_strict(kit, proj, mattpocock, capsys, NOT_STARTED)


def test_a_git_that_does_not_answer_in_time(mattpocock, kit, proj, capsys, tmp_path, monkeypatch):
    _stub_git(tmp_path, monkeypatch, "exec sleep 30")
    monkeypatch.setattr(vendor, "GIT_TIMEOUT", 0.2)
    _install_and_strict(kit, proj, mattpocock, capsys, "`git` didn't answer in 0.2 seconds")


def test_a_folder_that_is_not_a_git_checkout(mattpocock, kit, proj, capsys):
    shutil.rmtree(mattpocock / ".git")
    _install_and_strict(kit, proj, mattpocock, capsys, "not a git checkout")


def _outer_repo(tmp_path):
    """Make the folder holding the fixtures a git checkout with a commit of its own."""
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "-c", "user.email=t@e", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "outer")
    return git(tmp_path, "rev-parse", "HEAD").strip()


def test_a_folder_inside_another_checkout_is_not_a_git_checkout(mattpocock, kit, proj, capsys, tmp_path):
    """A plain copy inside another git checkout never gets that checkout's commit."""
    shutil.rmtree(mattpocock / ".git")
    outer = _outer_repo(tmp_path)
    _install_and_strict(kit, proj, mattpocock, capsys, "not a git checkout")
    assert outer not in (proj / vendor.LOCK).read_text()


def test_a_checkout_inside_another_checkout_reads_its_own_commit(mattpocock, kit, proj, capsys, tmp_path):
    _outer_repo(tmp_path)
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), "--strict-pin", project=proj) == 0
    assert not _pin_lines(capsys.readouterr().err)
    assert json.loads((proj / vendor.LOCK).read_text())["mattpocock_sha"] == vendor.pinned_mattpocock_sha(kit)


@pytest.mark.parametrize("var", ["GIT_DIR", "GIT_COMMON_DIR"])
def test_git_variables_naming_another_repository_are_not_read(mattpocock, kit, proj, capsys, tmp_path, monkeypatch, var):
    """As inside a git hook: the variable names the outer checkout, never read."""
    _outer_repo(tmp_path)
    monkeypatch.setenv(var, str(tmp_path / ".git"))
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), "--strict-pin", project=proj) == 0
    assert not _pin_lines(capsys.readouterr().err)
    assert json.loads((proj / vendor.LOCK).read_text())["mattpocock_sha"] == vendor.pinned_mattpocock_sha(kit)
    shutil.rmtree(mattpocock / ".git")
    (tmp_path / "proj2/.claude").mkdir(parents=True)
    _install_and_strict(kit, tmp_path / "proj2", mattpocock, capsys, "not a git checkout")


def test_a_git_that_prints_nothing(mattpocock, kit, proj, capsys, tmp_path, monkeypatch):
    _stub_git(tmp_path, monkeypatch, "exit 0")
    _install_and_strict(kit, proj, mattpocock, capsys, "`git rev-parse HEAD` printed nothing")
    assert json.loads((proj / vendor.LOCK).read_text())["kit_sha"] is None


def test_a_git_that_prints_no_commit_id(mattpocock, kit, proj, capsys, tmp_path, monkeypatch):
    _stub_git(tmp_path, monkeypatch, "echo 'HEAD'")
    _install_and_strict(kit, proj, mattpocock, capsys, '`git rev-parse HEAD` printed no commit id: "HEAD"')
    assert json.loads((proj / vendor.LOCK).read_text())["kit_sha"] is None


def test_what_git_prints_is_shown_escaped_and_cut(mattpocock, kit, proj, capsys, tmp_path, monkeypatch):
    _stub_git(tmp_path, monkeypatch, "printf '\\033[31mred%0200d\\n' 0")
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    err = capsys.readouterr().err
    (line,) = _pin_lines(err)
    assert "\x1b" not in line and "\\u001b[31mred" in line
    assert "…), but the kit pins" in line


def test_a_git_that_fails_otherwise_is_quoted(mattpocock, kit, proj, capsys):
    """An empty checkout (no commit yet): git's own first line, cut."""
    shutil.rmtree(mattpocock / ".git")
    git(mattpocock, "init", "-q")
    _install_and_strict(
        kit, proj, mattpocock, capsys,
        '`git rev-parse HEAD` failed (exit 128): "fatal: ambiguous argument \'HEAD\': unknown revision or path …',
    )


def test_the_changelog_note_gives_a_failure_git_still_gives():
    """git skips its owner check when given `--git-dir`, so the note never
    offers that failure as an example, and says such a checkout is read."""
    note = entry("#1058").split("\n\n")[0]
    assert "dubious ownership" not in note
    assert "fatal: ambiguous argument 'HEAD'" in note
    assert "owned by another user" in note


def test_a_git_that_fails_silently(mattpocock, kit, proj, capsys, tmp_path, monkeypatch):
    _stub_git(tmp_path, monkeypatch, "exit 3")
    _install_and_strict(kit, proj, mattpocock, capsys, "`git rev-parse HEAD` failed (exit 3)")


@pytest.mark.parametrize("make", ["missing", "file"])
@pytest.mark.parametrize("strict", [False, True])
def test_a_mattpocock_that_is_not_a_folder_is_refused_as_a_missing_checkout(kit, proj, capsys, tmp_path, make, strict):
    mp = tmp_path / "no-such-checkout"
    if make == "file":
        mp.write_text("not a folder")
    args = ["install", "--kit", str(kit), "--mattpocock", str(mp)] + (["--strict-pin"] if strict else [])
    assert _vendor(*args, project=proj) == 1
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert "can't be read" in err and "pass --mattpocock <a checkout of mattpocock/skills>" in err
    assert "git" not in err.replace(str(mp), "").replace(".claude-plugin", "") and "unknown commit" not in err
    assert not (proj / vendor.LOCK).exists()


def test_strict_pin_names_the_pin_warning_beside_another(mattpocock, kit, proj, capsys):
    """With a project prompt hook warned about first, `--strict-pin` still
    refuses with the pin warning, the one it is about."""
    (proj / ".claude/settings.json").write_text(
        json.dumps({"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": "./mine.sh"}]}]}})
    )
    shutil.rmtree(mattpocock / ".git")
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), "--strict-pin", project=proj) == 1
    err = capsys.readouterr().err
    assert "workflow: the mattpocock checkout is at an unknown commit (not a git checkout)" in err


def test_a_checkout_at_the_pinned_commit_gets_no_warning(mattpocock, kit, proj, capsys):
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), "--strict-pin", project=proj) == 0
    assert not _pin_lines(capsys.readouterr().err)
    assert json.loads((proj / vendor.LOCK).read_text())["mattpocock_sha"] == vendor.pinned_mattpocock_sha(kit)


def test_an_update_keeps_skills_vendored_at_an_unknown_commit(mattpocock, kit, proj, capsys, tmp_path, monkeypatch):
    """Skills the lock records as vendored with no commit read are never
    removed by an update without `--mattpocock`: it refuses, as with a commit."""
    path = os.environ.get("PATH", "")
    _stub_git(tmp_path, monkeypatch, "echo 'hello world'")
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    lock = json.loads((proj / vendor.LOCK).read_text())
    assert lock["mattpocock_sha"] is None and lock["mattpocock_skills"] == "vendored"
    monkeypatch.setenv("PATH", path)
    capsys.readouterr()

    assert _vendor("update", "--kit", str(kit), project=proj) == 1
    err = capsys.readouterr().err
    assert "the lock records Matt Pocock's skills (at an unknown commit)" in err, err
    assert "pass --mattpocock <a checkout of mattpocock/skills> so the update keeps them" in err
    assert (proj / ".claude/skills/tdd/SKILL.md").exists()
    assert json.loads((proj / vendor.LOCK).read_text()) == lock

    # Skills the lock records as not vendored, with no commit either, update without it.
    lock["mattpocock_skills"] = "not_vendored"
    (proj / vendor.LOCK).write_text(json.dumps(lock))
    assert _verified_mattpocock(proj, capsys) == "not_vendored"
    assert _vendor("update", "--kit", str(kit), project=proj) == 0
    assert "the lock records Matt Pocock's skills" not in capsys.readouterr().err


def _verified_mattpocock(project, capsys) -> str:
    """`vendor verify`'s `mattpocock` value for the project."""
    capsys.readouterr()
    assert _vendor("verify", project=project) == 0
    return json.loads(capsys.readouterr().out)["mattpocock"]


def test_an_update_keeps_skills_an_older_lock_lists_at_an_unknown_commit(
    mattpocock, kit, proj, capsys, tmp_path, monkeypatch
):
    """A lock from a kit older than `mattpocock_skills`, with no commit read:
    the skills its files list are vendored, for `vendor verify` and for an
    update without `--mattpocock`, which refuses rather than remove them."""
    path = os.environ.get("PATH", "")
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    older = tmp_path / "older-proj"
    (older / ".claude").mkdir(parents=True)
    assert _vendor("install", "--kit", str(kit), project=older) == 0
    monkeypatch.setenv("PATH", path)
    lock = json.loads((proj / vendor.LOCK).read_text())
    assert lock["mattpocock_sha"] is None and vendor.MP_NOTICE.as_posix() in lock["files"]
    del lock["mattpocock_skills"]
    (proj / vendor.LOCK).write_text(json.dumps(lock))

    assert _verified_mattpocock(proj, capsys) == "vendored"
    assert _vendor("update", "--kit", str(kit), project=proj) == 1
    err = capsys.readouterr().err
    assert "the lock records Matt Pocock's skills (at an unknown commit)" in err, err
    assert (proj / ".claude/skills/tdd/SKILL.md").exists()
    assert json.loads((proj / vendor.LOCK).read_text()) == lock

    # An older lock that lists none of them is not vendored, and updates without it.
    old_lock = json.loads((older / vendor.LOCK).read_text())
    assert vendor.MP_NOTICE.as_posix() not in old_lock["files"]
    del old_lock["mattpocock_skills"]
    (older / vendor.LOCK).write_text(json.dumps(old_lock))
    assert _verified_mattpocock(older, capsys) == "not_vendored"
    assert _vendor("update", "--kit", str(kit), project=older) == 0
    assert "the lock records Matt Pocock's skills" not in capsys.readouterr().err


@pytest.mark.parametrize("odd", ["Vendored", "yes", "vendored ", 1, True, ["vendored"], {"a": 1}, False, 0, ""])
def test_a_mattpocock_skills_value_that_is_no_state_is_read_as_no_key(
    mattpocock, kit, proj, capsys, tmp_path, monkeypatch, odd
):
    """A `mattpocock_skills` that isn't `vendored`, `declined` or
    `not_vendored` is read as no key at all: with the skills' licence listed
    it is `vendored`, and an update without `--mattpocock` refuses rather than
    remove them; with none listed it is `not_vendored`, and updates."""
    path = os.environ.get("PATH", "")
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    older = tmp_path / "older-proj"
    (older / ".claude").mkdir(parents=True)
    assert _vendor("install", "--kit", str(kit), project=older) == 0
    monkeypatch.setenv("PATH", path)
    lock = json.loads((proj / vendor.LOCK).read_text())
    assert lock["mattpocock_sha"] is None and vendor.MP_NOTICE.as_posix() in lock["files"]
    lock["mattpocock_skills"] = odd
    (proj / vendor.LOCK).write_text(json.dumps(lock))

    assert _verified_mattpocock(proj, capsys) == "vendored"
    assert _vendor("update", "--kit", str(kit), project=proj) == 1
    assert "the lock records Matt Pocock's skills (at an unknown commit)" in capsys.readouterr().err
    assert (proj / vendor.MP_NOTICE).exists() and (proj / ".claude/skills/tdd/SKILL.md").exists()
    assert json.loads((proj / vendor.LOCK).read_text()) == lock

    old_lock = json.loads((older / vendor.LOCK).read_text())
    assert vendor.MP_NOTICE.as_posix() not in old_lock["files"]
    old_lock["mattpocock_skills"] = odd
    (older / vendor.LOCK).write_text(json.dumps(old_lock))
    assert _verified_mattpocock(older, capsys) == "not_vendored"
    assert _vendor("update", "--kit", str(kit), project=older) == 0
    assert "the lock records Matt Pocock's skills" not in capsys.readouterr().err


def test_a_commit_in_the_lock_is_vendored_skills_for_verify_and_update(mattpocock, kit, proj, capsys):
    """`vendor verify` and `vendor update` read the lock's Matt Pocock state
    alike: a commit recorded means vendored, whatever `mattpocock_skills` says."""
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    lock = json.loads((proj / vendor.LOCK).read_text())
    sha = lock["mattpocock_sha"]
    assert sha
    lock["mattpocock_skills"] = "not_vendored"
    (proj / vendor.LOCK).write_text(json.dumps(lock))

    assert _verified_mattpocock(proj, capsys) == "vendored"
    assert _vendor("update", "--kit", str(kit), project=proj) == 1
    assert f"the lock records Matt Pocock's skills (at {sha})" in capsys.readouterr().err
    assert json.loads((proj / vendor.LOCK).read_text()) == lock
