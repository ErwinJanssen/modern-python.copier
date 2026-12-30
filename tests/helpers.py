"""Shared helpers for the CI script tests."""

import json
import subprocess

import pytest


def view_json(commit_count: int, files: list[str]) -> str:
    """Build canned `gh pr view` JSON for a PR."""
    return json.dumps(
        {
            "commits": [{"oid": "abc"} for _ in range(commit_count)],
            "files": [{"path": path} for path in files],
        }
    )


def patch_gh(
    monkeypatch: pytest.MonkeyPatch, responses: dict[str, str], calls: list[list[str]]
) -> None:
    """Patch `subprocess.run` with a fake `gh` serving canned responses.

    `responses` maps a `gh pr` subcommand, such as "view" or "merge", to the
    stdout the fake returns for it. Every call is appended to `calls`.
    """

    def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        """Serve the canned response for the called subcommand."""
        calls.append(list(cmd))
        subcommand = cmd[2]  # gh pr <subcommand> ...
        if subcommand not in responses:
            raise AssertionError(cmd)
        return subprocess.CompletedProcess(
            cmd, 0, stdout=responses[subcommand], stderr=""
        )

    monkeypatch.setattr(subprocess, "run", fake_run)


def failing_run(*args: object, **kwargs: object) -> None:
    """Raise a failed process error for any `subprocess.run` call."""
    raise subprocess.CalledProcessError(1, (args, kwargs), stderr="boom\n")
