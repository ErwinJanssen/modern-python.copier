"""Tests for the pre-commit hook update check script."""

import subprocess

import pytest

from scripts import verify_pre_commit_update as pre_commit_check
from tests import helpers


@pytest.mark.parametrize(
    ("diff", "expected"),
    [
        ("", []),
        ("+++ b/f\n--- a/f\n", []),
        ("+    rev: abc123\n-    rev: def456\n", []),
        ("+    rev: abc123  # frozen: v1.2.3\n", []),
        ("+    hooks:\n", ["+    hooks:"]),
        (
            "-    rev: abc123\n+    id: trailing-whitespace\n",
            ["+    id: trailing-whitespace"],
        ),
        ("     rev: abc123\n", []),
    ],
)
def test_non_rev_lines(diff: str, *, expected: list[str]) -> None:
    """Assert only non-`rev:` changed lines are reported."""
    assert pre_commit_check.non_rev_lines(diff) == expected


def test_main_merges_when_only_rev_lines_change(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Assert a rev-only PR is merged with branch deletion."""
    calls: list[list[str]] = []
    responses = {
        "view": helpers.view_json(1, ["template/.pre-commit-config.yaml"]),
        "diff": "+    rev: abc123\n-    rev: def456\n",
        "merge": "",
    }
    helpers.patch_gh(monkeypatch, responses, calls)
    pre_commit_check.main(123)
    assert [call[2] for call in calls] == ["view", "diff", "merge"]
    assert calls[2][3:] == ["123", "--auto", "--merge", "--delete-branch"]
    assert "Auto-merge enabled" in capsys.readouterr().out


def test_main_skips_when_non_rev_lines_change(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Assert a PR with non-rev changes is skipped with a warning."""
    calls: list[list[str]] = []
    responses = {
        "view": helpers.view_json(1, ["template/.pre-commit-config.yaml"]),
        "diff": "+    rev: abc123\n+    hooks:\n",
    }
    helpers.patch_gh(monkeypatch, responses, calls)
    pre_commit_check.main(123)
    assert [call[2] for call in calls] == ["view", "diff"]
    assert "Non-rev lines changed" in capsys.readouterr().out


def test_main_skips_disallowed_files_before_fetching_diff(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Assert disallowed files skip before the diff is fetched."""
    calls: list[list[str]] = []
    files = ["template/.pre-commit-config.yaml", "template/evil.txt"]
    helpers.patch_gh(monkeypatch, {"view": helpers.view_json(1, files)}, calls)
    pre_commit_check.main(123)
    assert [call[2] for call in calls] == ["view"]
    assert "Unexpected files changed" in capsys.readouterr().out


@pytest.mark.parametrize("commit_count", [0, 2])
def test_main_skips_unless_exactly_one_commit(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    commit_count: int,
) -> None:
    """Assert a PR without exactly one commit is skipped with a warning."""
    calls: list[list[str]] = []
    files = ["template/.pre-commit-config.yaml"]
    responses = {"view": helpers.view_json(commit_count, files)}
    helpers.patch_gh(monkeypatch, responses, calls)
    pre_commit_check.main(123)
    assert [call[2] for call in calls] == ["view"]
    message = f"Expected 1 commit, got {commit_count}. Skipping auto-merge."
    assert f"::warning::{message}" in capsys.readouterr().out


def test_main_exits_with_message_when_gh_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert a `gh` failure exits with a message, not a traceback."""
    monkeypatch.setattr(subprocess, "run", helpers.failing_run)
    with pytest.raises(SystemExit) as error:
        pre_commit_check.main(123)
    assert "failed: boom" in str(error.value.code)
