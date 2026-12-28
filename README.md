# modern-python.copier

A [copier](https://copier.readthedocs.io/) template that generates a Python
project with strict tooling preconfigured.

## Requirements

- [copier](https://copier.readthedocs.io/)
- `git` on `PATH`

## Usage

```console
copier copy https://github.com/ErwinJanssen/modern-python.copier.git my-project
```

Copier asks the following questions:

- `project_type`: `package` for an installable Python package, `script` for a
  non-package Python project.
- `ci_provider`: `none` (default) for no CI configuration, `github` for GitHub
  Actions.
- `template_updates`: `none` (default) for no automatic updates, `propose` for a
  weekly workflow that opens a pull request when `copier update` produces
  changes. Only asked when `ci_provider` is not `none`.
- `project_name`: human readable name of your project.
- `module_name`: machine readable name, defaulting to `project_name` lowercased
  with spaces replaced by underscores. Must be a valid Python identifier. Only
  asked for `package` projects.

## What you get

Both project types share:

- `pyproject.toml` with a minimum Python version of 3.11, a `dev` dependency
  group with pytest, and configuration for docformatter, mdformat and Ruff.
- `README.md` with the project name as its heading.
- `.pre-commit-config.yaml` with whitespace and config checks plus docformatter,
  mdformat and Ruff hooks.
- `.gitignore` with the default Python ignores.
- `.copier-answers.yml` recording your answers.

When `ci_provider` is `github`, both project types also get:

- `.github/workflows/pre-commit.yml` with a GitHub Actions workflow that runs
  pre-commit on every push and pull request.

When `template_updates` is `propose`, the following is added:

- `.github/workflows/template-update.yml` with a weekly workflow that runs
  `copier update` and opens a pull request with the changes.

`package` projects additionally get:

- The Flit build backend in `pyproject.toml`, with the project name taken from
  `module_name` and `README.md` linked through the `readme` field.
- `src/<module_name>/__init__.py` with a docstring holding `project_name`.
- `tests/` with packaging tests that check that the package imports and is
  installed as a distribution. Run them with `uv run pytest`, which installs the
  package and the `dev` group first.

`script` projects instead set `tool.uv` `package = false` in `pyproject.toml`
and derive the project name from `project_name`.

## License

The template is MIT licensed. See `LICENSE`. Projects generated from this
template are not covered by that license. You may license them as you see fit.
