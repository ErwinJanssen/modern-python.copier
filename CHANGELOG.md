# Changelog

## v0.3.1

Pins pre-commit hook revisions to commit SHAs and updates Ruff.

Highlights:

- All pre-commit hook `rev:` values are now commit SHAs with `# frozen: vX.Y.Z`
  comments instead of mutable tags. Generated projects get immutable hook pins
  while the version number stays visible in the comment.
- Ruff updated from v0.17.3 to v0.17.8. The other three hooks (pre-commit-hooks,
  docformatter, mdformat) stay at the same versions.

## v0.3.0

Adds an opt-in `ci_provider` question for GitHub Actions configuration.

Highlights:

- New `ci_provider` question with choices `none` (default) and `github`. When
  set to `github`, generated projects get a `.github/workflows/pre-commit.yml`
  file that runs pre-commit on every push and pull request. The workflow uses
  SHA-pinned actions with explicit permissions and job timeouts.

## v0.2.0

Adds a `project_type` question so the template can generate non-package Python
projects alongside installable packages.

Highlights:

- New `project_type` question with two choices. `package` (the default)
  generates what v0.1.0 generated: an installable Python package with `src/`
  layout, Flit build backend, and packaging tests. `script` generates a
  non-package Python project: no build system, no `src/` directory, no `tests/`
  directory, and `tool.uv` `package = false` in `pyproject.toml`. Both types
  share the same strict tooling: Ruff, docformatter, mdformat, and pre-commit
  hooks.
- The `module_name` question is only asked for `package` projects. `script`
  projects derive the project name from `project_name` instead.
- docformatter summary wrapping is now disabled (`wrap-summaries = 0`) in
  generated projects. Long summaries fail `E501` instead of being wrapped into a
  shape that conflicts with Ruff's `D205` and `D209` rules.

## v0.1.0

Initial release of modern-python.copier, a Copier template that generates Python
projects.

Highlights:

- Two questions only: `project_name` and `module_name`, the latter defaulting
  from the former and validated as a Python identifier.
- A `src` layout package on the Flit build backend, with declarative metadata in
  `pyproject.toml`: name and description rendered from your answers, version
  0.1.0, and `requires-python = ">=3.11"`.
- Strict tooling preconfigured: Ruff with all rules enabled, docformatter,
  mdformat, and pre-commit hooks for whitespace and config checks.
- Generated projects carry their own packaging tests with a pytest dev group, so
  `uv run pytest` works after generation, plus a `README.md` linked through the
  `readme` field and the default Python gitignore.

Generated projects are verified to build with `flit_core` 3.11 through 4.2 and
to pass their own tests under `uv run pytest`.

The template is MIT licensed. Generated projects are not covered by that license
and can be licensed as you see fit.
