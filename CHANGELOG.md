# Changelog

## v0.1.0

Initial release of modern-python.copier, a copier template that generates Python
projects.

Highlights:

- Two questions only: `project_name` and `module_name`, the latter defaulting
  from the former and validated as a Python identifier.
- A `src` layout package on the flit build backend, with declarative metadata in
  `pyproject.toml`: name and description rendered from your answers, version
  0.1.0, and `requires-python = ">=3.11"`.
- Strict tooling preconfigured: ruff with all rules enabled, docformatter,
  mdformat, and pre-commit hooks for whitespace and config checks.
- Generated projects carry their own packaging tests with a pytest dev group, so
  `uv run pytest` works after generation, plus a `README.md` linked through the
  `readme` field and the default Python gitignore.

Generated projects are verified to build with `flit_core` 3.11 through 4.2 and
to pass their own tests under `uv run pytest`.

The template is MIT licensed. Generated projects are not covered by that license
and can be licensed as you see fit.
