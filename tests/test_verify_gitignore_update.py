"""Tests for the gitignore mirror auto-merge check script."""

import json
import subprocess
import sys

import pytest

from scripts import verify_gitignore_update as gitignore_check


@pytest.mark.parametrize(
    ("filepath", "expected"),
    [
        ("template/.gitignore", True),
        ("tests/reference/package/.gitignore", True),
        ("tests/reference/pkg/.gitignore", True),
        ("./template/.gitignore", True),
        ("template//.gitignore", True),
        ("tests/reference/a/b/.gitignore", False),
        ("tests/reference/.gitignore", False),
        (".gitignore", False),
        ("template/evil.txt", False),
        ("template/.gitignore.bak", False),
        ("Template/.gitignore", False),
        ("evil/tests/reference/pkg/.gitignore", False),
        ("tests/reference-evil/pkg/.gitignore", False),
        ("tests/reference/pkg/.gitignore/extra", False),
        ("", False),
        ("template\\.gitignore", False),
        ("../outside/.gitignore", False),
        ("/outside/.gitignore", False),
    ],
)
def test_is_allowed(filepath: str, *, expected: bool) -> None:
    """Assert only the mirrored `.gitignore` paths pass the allowlist."""
    assert gitignore_check.is_allowed(filepath) == expected


def test_parse_args_returns_pr_number(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert the PR number is parsed from the command line."""
    monkeypatch.setattr(sys, "argv", ["prog", "123"])
    assert gitignore_check.parse_args().pr_number == 123


@pytest.mark.parametrize("argv", [["prog"], ["prog", "123", "456"], ["prog", "abc"]])
def test_parse_args_rejects_invalid_arguments(
    monkeypatch: pytest.MonkeyPatch, argv: list[str]
) -> None:
    """Assert invalid arguments exit with status 2 through argparse."""
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as error:
        gitignore_check.parse_args()
    assert error.value.code == 2


def test_get_pr_data_parses_gh_output(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert the `gh` JSON output is returned as parsed data."""

    def fake_run_gh(*args: str) -> str:
        """Serve canned `gh pr view` JSON."""
        assert args[:2] == ("pr", "view")
        return json.dumps(
            {
                "commits": [{"oid": "abc"}],
                "files": [{"path": "template/.gitignore"}],
            }
        )

    monkeypatch.setattr(gitignore_check, "run_gh", fake_run_gh)
    pr = gitignore_check.get_pr_data(123)
    assert pr["commits"] == [{"oid": "abc"}]
    assert pr["files"] == [{"path": "template/.gitignore"}]


def _failing_run(*args: object, **kwargs: object) -> None:
    """Raise a failed process error for any `subprocess.run` call."""
    raise subprocess.CalledProcessError(1, (args, kwargs), stderr="boom\n")


def test_run_gh_exits_with_message_on_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert a failed `gh` call exits with a message, not a traceback."""
    monkeypatch.setattr(gitignore_check.subprocess, "run", _failing_run)
    with pytest.raises(SystemExit) as error:
        gitignore_check.run_gh("pr", "view", "123")
    assert "failed: boom" in str(error.value.code)


def _patch_gh(
    monkeypatch: pytest.MonkeyPatch, view_json: str, calls: list[list[str]]
) -> None:
    """Patch `run_gh` with a fake serving `view_json` and recording calls."""

    def fake_run_gh(*args: str) -> str:
        """Serve the canned view and record every call."""
        calls.append(list(args))
        if args[1] == "view":
            return view_json
        if args[1] == "merge":
            return ""
        raise AssertionError(args)

    monkeypatch.setattr(gitignore_check, "run_gh", fake_run_gh)


def _view_json(commit_count: int, files: list[str]) -> str:
    """Build canned `gh pr view` JSON for a PR."""
    return json.dumps(
        {
            "commits": [{"oid": "abc"} for _ in range(commit_count)],
            "files": [{"path": path} for path in files],
        }
    )


def test_main_merges_an_allowed_pr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Assert an allowed PR is merged with branch deletion."""
    calls: list[list[str]] = []
    _patch_gh(monkeypatch, _view_json(1, ["template/.gitignore"]), calls)
    gitignore_check.main(123)
    assert [call[1] for call in calls] == ["view", "merge"]
    assert calls[1] == ["pr", "merge", "123", "--auto", "--merge", "--delete-branch"]
    assert "Auto-merge enabled" in capsys.readouterr().out


@pytest.mark.parametrize("commit_count", [0, 2])
def test_main_skips_unless_exactly_one_commit(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    commit_count: int,
) -> None:
    """Assert a PR without exactly one commit is skipped with a warning."""
    calls: list[list[str]] = []
    _patch_gh(monkeypatch, _view_json(commit_count, ["template/.gitignore"]), calls)
    gitignore_check.main(123)
    assert [call[1] for call in calls] == ["view"]
    message = f"Expected 1 commit, got {commit_count}. Skipping auto-merge."
    assert f"::warning::{message}" in capsys.readouterr().out


def test_main_skips_disallowed_files(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Assert a PR touching a disallowed file is skipped with a warning."""
    calls: list[list[str]] = []
    view_json = _view_json(1, ["template/.gitignore", "template/evil.txt"])
    _patch_gh(monkeypatch, view_json, calls)
    gitignore_check.main(123)
    assert [call[1] for call in calls] == ["view"]
    assert "Unexpected files changed" in capsys.readouterr().out


def test_main_exits_with_message_when_gh_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert a `gh` failure exits with a message, not a traceback."""
    monkeypatch.setattr(gitignore_check.subprocess, "run", _failing_run)
    with pytest.raises(SystemExit) as error:
        gitignore_check.main(123)
    assert "failed: boom" in str(error.value.code)
