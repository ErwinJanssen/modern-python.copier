"""Validate and auto-merge the scheduled pre-commit hook update PR.

Auto-merge is skipped with a warning unless the PR has exactly one
commit, touches only the mirrored files, and changes only `rev:` lines:

- `template/.pre-commit-config.yaml`
- `tests/reference/<dir>/.pre-commit-config.yaml`

Requires the `gh` CLI with `GH_TOKEN` set, as in CI.
"""

# ruff: noqa: T201

from . import get_pr_data, is_mirrored_file, parse_args, run_gh, skip

FILENAME = ".pre-commit-config.yaml"


def non_rev_lines(diff: str) -> list[str]:
    """Return the changed diff lines that are not `rev:` line changes."""
    offending = []
    for line in diff.splitlines():
        if line.startswith(("+++", "---")):
            continue
        if not line.startswith(("+", "-")):
            continue
        if line[1:].lstrip().startswith("rev:"):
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
    disallowed = [f for f in files if not is_mirrored_file(f, FILENAME)]
    if disallowed:
        skip(f"Unexpected files changed: {disallowed}.")
        return

    diff = run_gh("pr", "diff", str(pr_number))
    offending = non_rev_lines(diff)
    if offending:
        skip(f"Non-rev lines changed: {offending}.")
        return

    run_gh("pr", "merge", str(pr_number), "--auto", "--merge", "--delete-branch")
    print(f"Auto-merge enabled for PR #{pr_number}.")


if __name__ == "__main__":
    args = parse_args(__doc__)
    main(args.pr_number)
