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
PACKAGE_REFERENCE = REFERENCE_DIR / "package"
PACKAGE_GITHUB_REFERENCE = REFERENCE_DIR / "package-github"
SCRIPT_REFERENCE = REFERENCE_DIR / "script"
SCRIPT_GITHUB_REFERENCE = REFERENCE_DIR / "script-github"

# Files excluded from reference comparison because they contain
# environment-specific metadata that changes between renders.
COMPARE_EXCLUDE = {".copier-answers.yml"}

# PEP 508 project name: alphanumerics plus . _ -, starting and ending
# with an alphanumeric.
PEP508_NAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")


def render(destination: pathlib.Path, *answers: str) -> None:
    """Render the template into `destination` with the given `KEY=VALUE` answers."""
    # Render the checked-out commit explicitly. Copier defaults to the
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
def package_project(tmp_path: pathlib.Path) -> pathlib.Path:
    """Render a package project with the standard answers."""
    root = tmp_path / "package"
    render(
        root,
        "project_type=package",
        "project_name=My Project",
        "module_name=my_project",
    )
    return root


@pytest.fixture
def script_project(tmp_path: pathlib.Path) -> pathlib.Path:
    """Render a script project with the standard answers."""
    root = tmp_path / "script"
    render(root, "project_type=script", "project_name=My Scripts")
    return root


@pytest.fixture
def package_github_project(tmp_path: pathlib.Path) -> pathlib.Path:
    """Render a package project with GitHub CI."""
    root = tmp_path / "package-github"
    render(
        root,
        "project_type=package",
        "project_name=My Project",
        "module_name=my_project",
        "ci_provider=github",
    )
    return root


@pytest.fixture
def script_github_project(tmp_path: pathlib.Path) -> pathlib.Path:
    """Render a script project with GitHub CI."""
    root = tmp_path / "script-github"
    render(
        root,
        "project_type=script",
        "project_name=My Scripts",
        "ci_provider=github",
    )
    return root


def test_package_matches_reference(package_project: pathlib.Path) -> None:
    """Assert the generated package matches the reference directory."""
    assert_matches_reference(package_project, PACKAGE_REFERENCE)


def test_package_github_matches_reference(
    package_github_project: pathlib.Path,
) -> None:
    """Assert the generated package with GitHub CI matches the reference."""
    assert_matches_reference(package_github_project, PACKAGE_GITHUB_REFERENCE)


def test_script_matches_reference(script_project: pathlib.Path) -> None:
    """Assert the generated script project matches the reference directory."""
    assert_matches_reference(script_project, SCRIPT_REFERENCE)


def test_script_github_matches_reference(
    script_github_project: pathlib.Path,
) -> None:
    """Assert the generated script with GitHub CI matches the reference."""
    assert_matches_reference(script_github_project, SCRIPT_GITHUB_REFERENCE)


@pytest.mark.parametrize("project_type", ["package", "script"])
@pytest.mark.parametrize("ci_provider", ["none", "github"])
def test_no_unrendered_jinja_markers(
    tmp_path: pathlib.Path, project_type: str, ci_provider: str
) -> None:
    """Assert no generated file contains unrendered Jinja markers."""
    project = tmp_path / "project"
    render(
        project,
        f"project_type={project_type}",
        f"ci_provider={ci_provider}",
        "project_name=My Project",
    )
    for path in project.rglob("*"):
        if path.is_file():
            content = path.read_text()
            assert "{{" not in content, f"unrendered marker in {path}"
            assert "{%" not in content, f"unrendered marker in {path}"


def test_answers_file_records_the_answers(package_project: pathlib.Path) -> None:
    """Assert the answers file records the answers given to `copier`."""
    answers = (package_project / ".copier-answers.yml").read_text()
    assert "project_name: My Project" in answers
    assert "module_name: my_project" in answers
    assert "project_type: package" in answers
    assert "ci_provider: none" in answers


def test_pyproject_name_is_pep508_valid(package_project: pathlib.Path) -> None:
    """Assert the `pyproject.toml` name is PEP 508-valid."""
    with (package_project / "pyproject.toml").open("rb") as stream:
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
    render(project, "project_type=package", f"project_name={project_name}")

    assert (project / "src" / module_name / "__init__.py").is_file()
    with (project / "pyproject.toml").open("rb") as stream:
        assert tomllib.load(stream)["project"]["name"] == module_name


@pytest.mark.parametrize("module_name", ["My Project", "my-project", "123abc"])
def test_rejects_invalid_module_name(tmp_path: pathlib.Path, module_name: str) -> None:
    """Assert `copier` rejects a `module_name` that is not an identifier."""
    project = tmp_path / "project"
    with pytest.raises(subprocess.CalledProcessError):
        render(
            project,
            "project_type=package",
            "project_name=My Project",
            f"module_name={module_name}",
        )
    assert not project.exists()


@pytest.mark.parametrize("project_type", ["package", "script"])
@pytest.mark.parametrize("ci_provider", ["none", "github"])
def test_pre_commit_passes_in_generated_project(
    tmp_path: pathlib.Path, project_type: str, ci_provider: str
) -> None:
    """Assert the generated project passes `pre-commit` with the `Ruff` hooks."""
    if shutil.which("pre-commit") is None:
        pytest.skip("pre-commit not on PATH")
    project = tmp_path / "project"
    render(
        project,
        f"project_type={project_type}",
        f"ci_provider={ci_provider}",
        "project_name=My Project",
    )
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


def test_build_succeeds_in_generated_project(package_project: pathlib.Path) -> None:
    """Assert the generated package builds with `uv build`."""
    if shutil.which("uv") is None:
        pytest.skip("uv not on PATH")
    result = subprocess.run(
        ["uv", "build"],
        cwd=package_project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert list((package_project / "dist").glob("*.whl"))


def test_test_suite_passes_in_generated_project(package_project: pathlib.Path) -> None:
    """Assert the generated package's own tests pass under `uv run pytest`.

    `uv run` syncs the environment first, installing the package and the `dev`
    dependency group, so the tests import the installed package.
    """
    if shutil.which("uv") is None:
        pytest.skip("uv not on PATH")
    result = subprocess.run(
        ["uv", "run", "pytest"],
        cwd=package_project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 passed" in result.stdout
