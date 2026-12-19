"""The mattpocock pin warning says why the commit is unknown (#1058).
Through `workflow vendor …` (`cli.main`), in a temporary project."""

import json
import os
import shutil

import pytest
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


def test_a_git_that_fails_otherwise_is_quoted(mattpocock, kit, proj, capsys, tmp_path, monkeypatch):
    _stub_git(tmp_path, monkeypatch, "echo 'fatal: detected dubious ownership' >&2\nexit 128")
    _install_and_strict(
        kit, proj, mattpocock, capsys, '`git rev-parse HEAD` failed (exit 128): "fatal: detected dubious ownership"'
    )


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
    assert "git" not in err.replace(".claude-plugin", "") and "unknown commit" not in err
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
