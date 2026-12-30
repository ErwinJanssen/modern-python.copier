"""Validate and auto-merge the scheduled .gitignore update PR.

Auto-merge is skipped with a warning unless the PR has exactly one
commit and touches only the mirrored files:

- `template/.gitignore`
- `tests/reference/<dir>/.gitignore`

Requires the `gh` CLI with `GH_TOKEN` set, as in CI.
"""

# ruff: noqa: T201

from . import get_pr_data, is_mirrored_file, parse_args, run_gh, skip

FILENAME = ".gitignore"


def main(pr_number: int) -> None:
    """Validate the PR and enable auto-merge if all checks pass."""
    pr = get_pr_data(pr_number)

    commits = pr["commits"]
    if len(commits) != 1:
        skip(f"Expected 1 commit, got {len(commits)}.")
        return

    files = [f["path"] for f in pr["files"]]
    disallowed = [f for f in files if not is_mirrored_file(f, FILENAME)]
    if disallowed:
        skip(f"Unexpected files changed: {disallowed}.")
        return

    run_gh("pr", "merge", str(pr_number), "--auto", "--merge", "--delete-branch")
    print(f"Auto-merge enabled for PR #{pr_number}.")


if __name__ == "__main__":
    args = parse_args(__doc__)
    main(args.pr_number)
