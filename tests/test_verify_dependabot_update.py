"""Tests for the Dependabot update check script."""

import subprocess

import pytest

from scripts import verify_dependabot_update as dependabot_check
from tests import helpers


@pytest.mark.parametrize(
    ("filepath", "expected"),
    [
        (".github/workflows/ci.yml", True),
        ("template/.github/workflows/ci.yml", True),
        ("tests/reference/pkg/.github/workflows/ci.yml", True),
        ("tests/reference/.github/workflows/ci.yml", False),
        ("tests/reference/pkg/sub/.github/workflows/ci.yml", False),
        ("evil/.github/workflows/ci.yml", False),
        (".github/workflows/ci.yaml", False),
        (".github/workflows/sub/ci.yml", False),
        ("template/evil.yml", False),
        ("../.github/workflows/ci.yml", False),
        ("/abs/.github/workflows/ci.yml", False),
        ("ci.yml", False),
        ("", False),
    ],
)
def test_is_workflow_file(filepath: str, *, expected: bool) -> None:
    """Assert only workflow files in the Dependabot directories pass."""
    assert dependabot_check.is_workflow_file(filepath) == expected


@pytest.mark.parametrize(
    ("diff", "expected"),
    [
        ("", []),
        ("+++ b/f\n--- a/f\n", []),
        ("+      - uses: actions/checkout@abc123 # v4.1.0\n", []),
        ("-      - uses: actions/checkout@def456 # v4.0.0\n", []),
        ("+        uses: actions/setup-python@abc123 # v5.0.0\n", []),
        ("+      run: make test\n", ["+      run: make test"]),
        ("      - uses: actions/checkout@abc123 # v4.0.0\n", []),
    ],
)
def test_non_pin_lines(diff: str, *, expected: list[str]) -> None:
    """Assert only non-`uses:` changed lines are reported."""
    assert dependabot_check.non_pin_lines(diff) == expected


def test_main_merges_when_only_pin_lines_change(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Assert a pin-only PR is merged with branch deletion."""
    calls: list[list[str]] = []
    files = [
        ".github/workflows/ci.yml",
        "template/.github/workflows/ci.yml",
        "tests/reference/pkg/.github/workflows/ci.yml",
    ]
    responses = {
        "view": helpers.view_json(1, files),
        "diff": (
            "+      - uses: actions/checkout@abc123 # v4.1.0\n"
            "-      - uses: actions/checkout@def456 # v4.0.0\n"
        ),
        "merge": "",
    }
    helpers.patch_gh(monkeypatch, responses, calls)
    dependabot_check.main(123)
    assert [call[2] for call in calls] == ["view", "diff", "merge"]
    assert calls[2][3:] == ["123", "--auto", "--merge", "--delete-branch"]
    assert "Auto-merge enabled" in capsys.readouterr().out


def test_main_skips_when_non_pin_lines_change(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Assert a PR with non-pin changes is skipped with a warning."""
    calls: list[list[str]] = []
    responses = {
        "view": helpers.view_json(1, [".github/workflows/ci.yml"]),
        "diff": (
            "+      - uses: actions/checkout@abc123 # v4.1.0\n+      run: make test\n"
        ),
    }
    helpers.patch_gh(monkeypatch, responses, calls)
    dependabot_check.main(123)
    assert [call[2] for call in calls] == ["view", "diff"]
    assert "Non-pin lines changed" in capsys.readouterr().out


def test_main_skips_disallowed_files_before_fetching_diff(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Assert disallowed files skip before the diff is fetched."""
    calls: list[list[str]] = []
    files = [".github/workflows/ci.yml", "template/evil.txt"]
    helpers.patch_gh(monkeypatch, {"view": helpers.view_json(1, files)}, calls)
    dependabot_check.main(123)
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
    files = [".github/workflows/ci.yml"]
    responses = {"view": helpers.view_json(commit_count, files)}
    helpers.patch_gh(monkeypatch, responses, calls)
    dependabot_check.main(123)
    assert [call[2] for call in calls] == ["view"]
    message = f"Expected 1 commit, got {commit_count}. Skipping auto-merge."
    assert f"::warning::{message}" in capsys.readouterr().out


def test_main_exits_with_message_when_gh_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert a `gh` failure exits with a message, not a traceback."""
    monkeypatch.setattr(subprocess, "run", helpers.failing_run)
    with pytest.raises(SystemExit) as error:
        dependabot_check.main(123)
    assert "failed: boom" in str(error.value.code)
