"""Tests for the gitignore update check script."""

import subprocess

import pytest

from scripts import verify_gitignore_update as gitignore_check
from tests import helpers


def test_main_merges_an_allowed_pr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Assert an allowed PR is merged with branch deletion."""
    calls: list[list[str]] = []
    responses = {"view": helpers.view_json(1, ["template/.gitignore"]), "merge": ""}
    helpers.patch_gh(monkeypatch, responses, calls)
    gitignore_check.main(123)
    assert [call[2] for call in calls] == ["view", "merge"]
    assert calls[1][3:] == ["123", "--auto", "--merge", "--delete-branch"]
    assert "Auto-merge enabled" in capsys.readouterr().out


@pytest.mark.parametrize("commit_count", [0, 2])
def test_main_skips_unless_exactly_one_commit(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    commit_count: int,
) -> None:
    """Assert a PR without exactly one commit is skipped with a warning."""
    calls: list[list[str]] = []
    responses = {"view": helpers.view_json(commit_count, ["template/.gitignore"])}
    helpers.patch_gh(monkeypatch, responses, calls)
    gitignore_check.main(123)
    assert [call[2] for call in calls] == ["view"]
    message = f"Expected 1 commit, got {commit_count}. Skipping auto-merge."
    assert f"::warning::{message}" in capsys.readouterr().out


def test_main_skips_disallowed_files(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Assert a PR touching a disallowed file is skipped with a warning."""
    calls: list[list[str]] = []
    files = ["template/.gitignore", "template/evil.txt"]
    helpers.patch_gh(monkeypatch, {"view": helpers.view_json(1, files)}, calls)
    gitignore_check.main(123)
    assert [call[2] for call in calls] == ["view"]
    assert "Unexpected files changed" in capsys.readouterr().out


def test_main_exits_with_message_when_gh_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert a `gh` failure exits with a message, not a traceback."""
    monkeypatch.setattr(subprocess, "run", helpers.failing_run)
    with pytest.raises(SystemExit) as error:
        gitignore_check.main(123)
    assert "failed: boom" in str(error.value.code)
