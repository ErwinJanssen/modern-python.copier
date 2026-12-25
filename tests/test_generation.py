"""End-to-end checks for the `copier` template.

Renders the template into a temporary directory and verifies the generated
project against a reference directory. Also runs behavioral checks: pre-commit,
build, test suite, and validator rejection. Nothing in this file is copied into
generated projects.

Requires Git on `PATH`.
"""

import pathlib
import re
import shutil
import subprocess
import tomllib

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
REFERENCE_DIR = pathlib.Path(__file__).resolve().parent / "reference"

# Files excluded from reference comparison because they contain
# environment-specific metadata that changes between renders.
COMPARE_EXCLUDE = {".copier-answers.yml"}

# PEP 508 project name: alphanumerics plus . _ -, starting and ending
# with an alphanumeric.
PEP508_NAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")


def render(destination: pathlib.Path, *answers: str) -> None:
    """Render the template into `destination` with the given `KEY=VALUE` answers."""
    # Render the checked-out commit explicitly. copier defaults to the
    # latest git tag, which would test the last release instead.
    command = ["copier", "copy", "--vcs-ref", "HEAD", "--defaults"]
    for answer in answers:
        command.extend(["--data", answer])
    command.extend([str(REPO_ROOT), str(destination)])
    subprocess.run(command, check=True, capture_output=True, text=True)


def generated_files(root: pathlib.Path) -> set[str]:
    """All files under `root` as POSIX relative paths, dotfiles included."""
    return {
        path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()
    }


def assert_matches_reference(generated: pathlib.Path, reference: pathlib.Path) -> None:
    """Assert the generated project matches the reference directory exactly.

    Files in `COMPARE_EXCLUDE` are skipped because they contain
    environment-specific metadata.
    """
    gen_files = generated_files(generated) - COMPARE_EXCLUDE
    ref_files = generated_files(reference) - COMPARE_EXCLUDE

    assert gen_files == ref_files, (
        f"File set mismatch.\n"
        f"Only in generated: {sorted(gen_files - ref_files)}\n"
        f"Only in reference: {sorted(ref_files - gen_files)}"
    )

    for rel_path in sorted(ref_files):
        gen_content = (generated / rel_path).read_text()
        ref_content = (reference / rel_path).read_text()
        assert gen_content == ref_content, (
            f"Content mismatch in {rel_path}.\n"
            f"--- generated ---\n{gen_content}\n"
            f"--- reference ---\n{ref_content}"
        )


@pytest.fixture
def project(tmp_path: pathlib.Path) -> pathlib.Path:
    """Render the template with the standard answers into a fresh directory."""
    root = tmp_path / "project"
    render(root, "project_name=My Project", "module_name=my_project")
    return root


def test_matches_reference(project: pathlib.Path) -> None:
    """Assert the generated project matches the reference directory."""
    assert_matches_reference(project, REFERENCE_DIR)


def test_no_unrendered_jinja_markers(project: pathlib.Path) -> None:
    """Assert no generated file contains unrendered Jinja markers."""
    for path in project.rglob("*"):
        if path.is_file():
            content = path.read_text()
            assert "{{" not in content, f"unrendered marker in {path}"
            assert "{%" not in content, f"unrendered marker in {path}"


def test_answers_file_records_the_answers(project: pathlib.Path) -> None:
    """Assert the answers file records the answers given to `copier`."""
    answers = (project / ".copier-answers.yml").read_text()
    assert "project_name: My Project" in answers
    assert "module_name: my_project" in answers


def test_pyproject_name_is_pep508_valid(project: pathlib.Path) -> None:
    """Assert the `pyproject.toml` name is PEP 508-valid."""
    with (project / "pyproject.toml").open("rb") as stream:
        name = tomllib.load(stream)["project"]["name"]
    assert PEP508_NAME.fullmatch(name), f"invalid PEP 508 name: {name}"


@pytest.mark.parametrize(
    ("project_name", "module_name"),
    [("My Project", "my_project"), ("API Client", "api_client")],
)
def test_module_name_defaults_from_project_name(
    tmp_path: pathlib.Path, project_name: str, module_name: str
) -> None:
    """Assert `module_name` defaults from `project_name` when not given."""
    project = tmp_path / "project"
    render(project, f"project_name={project_name}")

    assert (project / "src" / module_name / "__init__.py").is_file()
    with (project / "pyproject.toml").open("rb") as stream:
        assert tomllib.load(stream)["project"]["name"] == module_name


@pytest.mark.parametrize("module_name", ["My Project", "my-project", "123abc"])
def test_rejects_invalid_module_name(tmp_path: pathlib.Path, module_name: str) -> None:
    """Assert `copier` rejects a `module_name` that is not an identifier."""
    project = tmp_path / "project"
    with pytest.raises(subprocess.CalledProcessError):
        render(project, "project_name=My Project", f"module_name={module_name}")
    assert not project.exists()


def test_pre_commit_passes_in_generated_project(project: pathlib.Path) -> None:
    """Assert the generated project passes `pre-commit` with the `ruff` hooks."""
    if shutil.which("pre-commit") is None:
        pytest.skip("pre-commit not on PATH")
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)

    result = subprocess.run(
        ["pre-commit", "run", "--all-files"],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ruff check" in result.stdout


def test_build_succeeds_in_generated_project(project: pathlib.Path) -> None:
    """Assert the generated project builds with `uv build`."""
    if shutil.which("uv") is None:
        pytest.skip("uv not on PATH")
    result = subprocess.run(
        ["uv", "build"],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert list((project / "dist").glob("*.whl"))


def test_test_suite_passes_in_generated_project(project: pathlib.Path) -> None:
    """Assert the generated project's own tests pass under `uv run pytest`.

    `uv run` syncs the environment first, installing the package and the `dev`
    dependency group, so the tests import the installed package.
    """
    if shutil.which("uv") is None:
        pytest.skip("uv not on PATH")
    result = subprocess.run(
        ["uv", "run", "pytest"],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 passed" in result.stdout
