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

Copier asks two questions:

- `project_name`: human readable name of your project.
- `module_name`: machine readable name, defaulting to `project_name` lowercased
  with spaces replaced by underscores. Must be a valid Python identifier.

## What you get

- `pyproject.toml` with the flit build backend, the project name taken from
  `module_name`, a minimum Python version of 3.11, a `dev` dependency group with
  pytest, and configuration for docformatter, mdformat and ruff.
- `README.md` with the project name as its heading, linked from `pyproject.toml`
  through the `readme` field.
- `src/<module_name>/__init__.py` with a docstring holding `project_name`.
- `tests/` with packaging tests that check that the package imports and is
  installed as a distribution. Run them with `uv run pytest`, which installs
  the package and the `dev` group first.
- `.pre-commit-config.yaml` with whitespace and config checks plus docformatter,
  mdformat and ruff hooks.
- `.gitignore` with the default Python ignores.
- `.copier-answers.yml` recording your answers.

## License

The template is MIT licensed, see `LICENSE`. Projects generated from this
template are not covered by that license. You may license them as you see fit.
