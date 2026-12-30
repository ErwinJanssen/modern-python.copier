"""Tests for the shared CI script helpers."""

import subprocess
import sys

import pytest

import scripts
from tests import helpers


def test_run_gh_returns_stripped_stdout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert `run_gh` returns the stripped stdout of the command."""
    calls: list[list[str]] = []
    helpers.patch_gh(monkeypatch, {"view": "  some output\n"}, calls)
    assert scripts.run_gh("pr", "view", "123") == "some output"


def test_run_gh_exits_with_message_on_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert a failed `gh` call exits with a message, not a traceback."""
    monkeypatch.setattr(subprocess, "run", helpers.failing_run)
    with pytest.raises(SystemExit) as error:
        scripts.run_gh("pr", "view", "123")
    assert "failed: boom" in str(error.value.code)


def test_parse_args_returns_pr_number(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert the PR number is parsed from the command line."""
    monkeypatch.setattr(sys, "argv", ["prog", "123"])
    assert scripts.parse_args("description").pr_number == 123


@pytest.mark.parametrize("argv", [["prog"], ["prog", "123", "456"], ["prog", "abc"]])
def test_parse_args_rejects_invalid_arguments(
    monkeypatch: pytest.MonkeyPatch, argv: list[str]
) -> None:
    """Assert invalid arguments exit with status 2 through argparse."""
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as error:
        scripts.parse_args("description")
    assert error.value.code == 2


def test_get_pr_data_parses_gh_output(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert the `gh` JSON output is returned as parsed data."""
    calls: list[list[str]] = []
    responses = {"view": helpers.view_json(1, ["template/.gitignore"])}
    helpers.patch_gh(monkeypatch, responses, calls)
    pr = scripts.get_pr_data(123)
    assert pr["commits"] == [{"oid": "abc"}]
    assert pr["files"] == [{"path": "template/.gitignore"}]


def test_skip_prints_warning(capsys: pytest.CaptureFixture[str]) -> None:
    """Assert `skip` prints a GitHub warning annotation."""
    scripts.skip("Some reason.")
    assert capsys.readouterr().out == "::warning::Some reason. Skipping auto-merge.\n"


def _battery(filename: str) -> list[tuple[str, bool]]:
    """Return allowlist cases for a mirrored `filename`."""
    return [
        (f"template/{filename}", True),
        (f"tests/reference/pkg/{filename}", True),
        (f"./template/{filename}", True),
        (f"template//{filename}", True),
        (f"tests/reference/a/b/{filename}", False),
        (f"tests/reference/{filename}", False),
        (filename, False),
        ("template/evil.txt", False),
        (f"template/{filename}.bak", False),
        (f"Template/{filename}", False),
        (f"evil/tests/reference/pkg/{filename}", False),
        (f"tests/reference-evil/pkg/{filename}", False),
        (f"tests/reference/pkg/{filename}/extra", False),
        ("", False),
        (f"template\\{filename}", False),
        (f"../outside/{filename}", False),
        (f"/outside/{filename}", False),
    ]


@pytest.mark.parametrize("filename", [".gitignore", ".pre-commit-config.yaml"])
def test_is_mirrored_file(filename: str) -> None:
    """Assert only the mirrored paths pass, for each mirrored file kind."""
    for filepath, expected in _battery(filename):
        allowed = scripts.is_mirrored_file(filepath, filename)
        assert allowed == expected, filepath
