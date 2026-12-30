"""Shared helpers for the CI check scripts."""

# ruff: noqa: T201

import argparse
import contextlib
import json
import pathlib
import subprocess
import sys


def run_gh(*args: str) -> str:
    """Run a `gh` CLI command and return its stdout."""
    try:
        proc = subprocess.run(["gh", *args], capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as error:
        detail = error.stderr.strip()
        sys.exit(f"`gh {' '.join(args)}` failed: {detail}")
    return proc.stdout.strip()


def parse_args(description: str) -> argparse.Namespace:
    """Parse the PR number from the command line."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("pr_number", type=int, help="PR number to validate")
    return parser.parse_args()


def get_pr_data(pr_number: int) -> dict:
    """Return the PR's commits and modified files."""
    output = run_gh("pr", "view", str(pr_number), "--json", "commits,files")
    return json.loads(output)


def skip(reason: str) -> None:
    """Announce a policy skip and leave the PR for human review."""
    print(f"::warning::{reason} Skipping auto-merge.")


def is_mirrored_file(filepath: str, filename: str) -> bool:
    """Check whether a path is the template file or a reference copy of it.

    The mirrored file is `template/<filename>` or a reference copy at
    `tests/reference/<dir>/<filename>`, one directory below the reference
    directory.
    """
    path = pathlib.PurePosixPath(filepath)
    if path == pathlib.PurePosixPath("template") / filename:
        return True
    with contextlib.suppress(ValueError):
        # Unpacking fails unless the path has exactly four parts.
        a, b, _, d = path.parts
        if (a, b, d) == ("tests", "reference", filename):
            return True
    return False
