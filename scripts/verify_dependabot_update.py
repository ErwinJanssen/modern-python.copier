"""Validate and auto-merge a Dependabot action update PR.

Auto-merge is skipped with a warning unless the PR has exactly one
commit, touches only workflow files in the Dependabot directories, and
changes only `uses:` pin lines:

- `.github/workflows/<file>.yml`
- `template/.github/workflows/<file>.yml`
- `tests/reference/<dir>/.github/workflows/<file>.yml`

The roots mirror the `directories` list in `.github/dependabot.yml`.
Keep both in sync.

Requires the `gh` CLI with `GH_TOKEN` set, as in CI.
"""

# ruff: noqa: T201

import contextlib
import pathlib

from . import get_pr_data, parse_args, run_gh, skip


def is_workflow_file(filepath: str) -> bool:
    """Check whether a path is a workflow file in a Dependabot directory.

    Workflow files live in `.github/workflows` directly below the repository
    root, `template`, or `tests/reference/<dir>`.
    """
    path = pathlib.PurePosixPath(filepath)
    if path.suffix != ".yml":
        return False
    with contextlib.suppress(ValueError):
        *root, dotgithub, workflows = path.parent.parts
        if (dotgithub, workflows) != (".github", "workflows"):
            return False
        if not root or root == ["template"]:
            return True
        tests, reference, _ = root
        return (tests, reference) == ("tests", "reference")
    return False


def non_pin_lines(diff: str) -> list[str]:
    """Return the changed diff lines that are not `uses:` pin changes."""
    offending = []
    for line in diff.splitlines():
        if line.startswith(("+++", "---")):
            continue
        if not line.startswith(("+", "-")):
            continue
        if line[1:].lstrip().startswith(("uses:", "- uses:")):
            continue
        offending.append(line)
    return offending


def main(pr_number: int) -> None:
    """Validate the PR and enable auto-merge if all checks pass."""
    pr = get_pr_data(pr_number)

    commits = pr["commits"]
    if len(commits) != 1:
        skip(f"Expected 1 commit, got {len(commits)}.")
        return

    files = [f["path"] for f in pr["files"]]
    disallowed = [f for f in files if not is_workflow_file(f)]
    if disallowed:
        skip(f"Unexpected files changed: {disallowed}.")
        return

    diff = run_gh("pr", "diff", str(pr_number))
    offending = non_pin_lines(diff)
    if offending:
        skip(f"Non-pin lines changed: {offending}.")
        return

    run_gh("pr", "merge", str(pr_number), "--auto", "--merge", "--delete-branch")
    print(f"Auto-merge enabled for PR #{pr_number}.")


if __name__ == "__main__":
    args = parse_args(__doc__)
    main(args.pr_number)
