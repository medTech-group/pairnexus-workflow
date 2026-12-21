"""#193: the test helpers that make the slowest tests faster. A compiled copy
of the kit's package (`copy_kit_package`) runs a copied file's own source once
a test changes it, and `at_once` gives every call's result in order."""

import subprocess
import sys
import threading

import pytest

from conftest import KIT, at_once, copy_kit_package


def _run(top, code):
    return subprocess.run([sys.executable, "-B", "-c", f"import sys; sys.path.insert(0, {str(top)!r}); {code}"],
                          capture_output=True, text=True)


def test_a_compiled_copy_has_bytecode_for_every_module(tmp_path):
    copy_kit_package(tmp_path / "workflow")
    sources = sorted(p.relative_to(KIT / "scripts").as_posix() for p in (KIT / "scripts/workflow").rglob("*.py"))
    copied = sorted(p.relative_to(tmp_path).as_posix() for p in (tmp_path / "workflow").rglob("*.py"))
    assert copied == sources
    for name in copied:
        f = tmp_path / name
        assert list((f.parent / "__pycache__").glob(f"{f.stem}.*.pyc")), name


def test_a_changed_file_in_a_compiled_copy_runs_its_own_source(tmp_path):
    copy_kit_package(tmp_path / "workflow")
    init = tmp_path / "workflow/__init__.py"
    init.write_text(init.read_text() + '\nCHANGED = "yes"\n')
    p = _run(tmp_path, "import workflow; print(workflow.CHANGED)")
    assert (p.returncode, p.stdout) == (0, "yes\n"), p.stderr


def test_an_uncompiled_copy_has_no_bytecode(tmp_path):
    copy_kit_package(tmp_path / "workflow", compiled=False)
    assert (tmp_path / "workflow/cli.py").is_file()
    assert not list(tmp_path.rglob("__pycache__"))


def test_at_once_gives_each_result_in_order_from_calls_made_together():
    both = threading.Barrier(2, timeout=10)  # passes only when two calls run at the same time

    def waits_then(k):
        both.wait()
        return k

    assert at_once([lambda: waits_then(1), lambda: waits_then(2)]) == [1, 2]
    assert at_once(lambda k=k: k * k for k in range(20)) == [k * k for k in range(20)]


def test_at_once_raises_what_a_call_raised():
    def bad():
        raise ValueError("call 2")

    with pytest.raises(ValueError, match="call 2"):
        at_once([lambda: 1, bad, lambda: 3])


# #1101: the one stub `git` and the one `vendor` runner the tests share.

from conftest import run_vendor, stub_git  # noqa: E402


def test_the_stub_git_comes_first_on_the_path_and_runs_its_body(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    path = stub_git(tmp_path, "echo stub \"$@\"")
    assert path == f"{tmp_path / 'stub-bin'}:/usr/bin:/bin"
    assert (tmp_path / "stub-bin/git").read_text() == "#!/bin/sh\necho stub \"$@\"\n"
    got = subprocess.run(["git", "rev-parse", "HEAD"], env={"PATH": path}, capture_output=True, text=True)
    assert (got.returncode, got.stdout) == (0, "stub rev-parse HEAD\n")


def test_the_stub_git_keeps_a_body_that_ends_its_own_line(tmp_path):
    stub_git(tmp_path, "exit 3\n")
    assert (tmp_path / "stub-bin/git").read_text() == "#!/bin/sh\nexit 3\n"


def test_the_stub_git_alone_on_the_path_with_its_own_first_line(tmp_path):
    path = stub_git(tmp_path, "", shebang="#!/nonexistent/interp", rest_of_path=False)
    assert path == str(tmp_path / "stub-bin")
    assert (tmp_path / "stub-bin/git").read_text() == "#!/nonexistent/interp\n"
    assert sorted(p.name for p in (tmp_path / "stub-bin").iterdir()) == ["git"]


def test_run_vendor_names_the_project_last(tmp_path, monkeypatch):
    from workflow import cli

    seen = []
    monkeypatch.setattr(cli, "main", lambda argv: seen.append(argv) or 7)
    assert run_vendor("verify", "--json", project=tmp_path) == 7
    assert seen == [["vendor", "verify", "--json", "--project", str(tmp_path)]]
