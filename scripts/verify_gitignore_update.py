"""Validate and auto-merge the scheduled .gitignore update PR.

Auto-merge is skipped with a warning unless the PR has exactly one
commit and touches only the mirrored files:

- `template/.gitignore`
- `tests/reference/<dir>/.gitignore`

Requires the `gh` CLI with `GH_TOKEN` set, as in CI.
"""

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


def parse_args() -> argparse.Namespace:
    """Parse the PR number from the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pr_number", type=int, help="PR number to validate")
    return parser.parse_args()


def get_pr_data(pr_number: int) -> dict:
    """Return the PR's commits and modified files."""
    output = run_gh("pr", "view", str(pr_number), "--json", "commits,files")
    return json.loads(output)


def is_allowed(filepath: str) -> bool:
    """Check whether a file path matches an allowed pattern."""
    path = pathlib.PurePosixPath(filepath)
    if path == pathlib.PurePosixPath("template/.gitignore"):
        return True
    with contextlib.suppress(ValueError):
        # Unpacking fails unless the path has exactly four parts.
        a, b, _, d = path.parts
        if (a, b, d) == ("tests", "reference", ".gitignore"):
            return True
    return False


def skip(reason: str) -> None:
    """Announce a policy skip and leave the PR for human review."""
    print(f"::warning::{reason} Skipping auto-merge.")


def main(pr_number: int) -> None:
    """Validate the PR and enable auto-merge if all checks pass."""
    pr = get_pr_data(pr_number)

    commits = pr["commits"]
    if len(commits) != 1:
        skip(f"Expected 1 commit, got {len(commits)}.")
        return

    files = [f["path"] for f in pr["files"]]
    disallowed = [f for f in files if not is_allowed(f)]
    if disallowed:
        skip(f"Unexpected files changed: {disallowed}.")
        return

    run_gh("pr", "merge", str(pr_number), "--auto", "--merge", "--delete-branch")
    print(f"Auto-merge enabled for PR #{pr_number}.")


if __name__ == "__main__":
    args = parse_args()
    main(args.pr_number)
