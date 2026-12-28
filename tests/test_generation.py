"""End-to-end checks for the `copier` template.

Renders the template into a temporary directory and verifies the generated
project against a reference directory. Also runs behavioral checks: pre-commit,
build, test suite, and validator rejection. Nothing in this file is copied into
generated projects.

Requires Git on `PATH`.
"""

import dataclasses
import pathlib
import re
import shutil
import subprocess
import tomllib

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
REFERENCE_DIR = pathlib.Path(__file__).resolve().parent / "reference"

# Paths excluded from reference comparison. Entries are prefixes: an exact
# filename excludes that file, a trailing slash excludes a directory and
# everything under it. Excluded because they contain environment-specific
# metadata or tool caches that change between renders.
COMPARE_EXCLUDE = (".copier-answers.yml", ".ruff_cache/")


def is_excluded(path: str) -> bool:
    """Check if a relative path matches any `COMPARE_EXCLUDE` prefix."""
    return any(path.startswith(prefix) for prefix in COMPARE_EXCLUDE)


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

    Paths matching `COMPARE_EXCLUDE` prefixes are skipped because they contain
    environment-specific metadata or tool caches.
    """
    gen_files = {f for f in generated_files(generated) if not is_excluded(f)}
    ref_files = {f for f in generated_files(reference) if not is_excluded(f)}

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


@dataclasses.dataclass(frozen=True)
class ProjectConfig:
    """Configuration for rendering a reference project."""

    project_type: str
    ci_provider: str
    template_updates: str | None
    project_name: str
    module_name: str | None

    @property
    def directory_name(self) -> str:
        """Reference directory name for this configuration."""
        if self.ci_provider == "none":
            return self.project_type
        if self.template_updates == "propose":
            return f"{self.project_type}-{self.ci_provider}-propose"
        return f"{self.project_type}-{self.ci_provider}"

    def answers(self) -> list[str]:
        """Copier answers for rendering this configuration."""
        result = [
            f"project_type={self.project_type}",
            f"ci_provider={self.ci_provider}",
            f"project_name={self.project_name}",
        ]
        if self.template_updates is not None:
            result.append(f"template_updates={self.template_updates}")
        if self.module_name is not None:
            result.append(f"module_name={self.module_name}")
        return result


REFERENCE_CONFIGS = [
    ProjectConfig("package", "none", None, "My Project", "my_project"),
    ProjectConfig("package", "github", "none", "My Project", "my_project"),
    ProjectConfig("package", "github", "propose", "My Project", "my_project"),
    ProjectConfig("script", "none", None, "My Scripts", None),
    ProjectConfig("script", "github", "none", "My Scripts", None),
    ProjectConfig("script", "github", "propose", "My Scripts", None),
]

# Subset for tests that require a build system and packaging tests.
PACKAGE_CONFIGS = [c for c in REFERENCE_CONFIGS if c.project_type == "package"]


@pytest.fixture(
    scope="module",
    params=REFERENCE_CONFIGS,
    ids=lambda c: c.directory_name,
)
def rendered_shared(
    request: pytest.FixtureRequest,
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[ProjectConfig, pathlib.Path]:
    """Render each configuration once, shared across non-intrusive tests."""
    config = request.param
    path = tmp_path_factory.mktemp("rendered") / config.directory_name
    render(path, *config.answers())
    return config, path


@pytest.fixture
def rendered(
    request: pytest.FixtureRequest,
    tmp_path: pathlib.Path,
) -> tuple[ProjectConfig, pathlib.Path]:
    """Render a fresh project for tests that modify the generated files."""
    config = request.param
    path = tmp_path / config.directory_name
    render(path, *config.answers())
    return config, path


# Non-intrusive tests: read-only, share the module-scoped rendered_shared fixture.


def test_matches_reference(rendered_shared: tuple[ProjectConfig, pathlib.Path]) -> None:
    """Assert the generated project matches the reference directory."""
    config, path = rendered_shared
    assert_matches_reference(path, REFERENCE_DIR / config.directory_name)


def test_no_unrendered_jinja_markers(
    rendered_shared: tuple[ProjectConfig, pathlib.Path],
) -> None:
    """Assert no generated file contains unrendered Jinja markers."""
    _, path = rendered_shared
    for file_path in path.rglob("*"):
        if file_path.is_file():
            content = file_path.read_text()
            assert "{{" not in content, f"unrendered marker in {file_path}"
            assert "{%" not in content, f"unrendered marker in {file_path}"


def test_answers_file_records_the_answers(
    rendered_shared: tuple[ProjectConfig, pathlib.Path],
) -> None:
    """Assert the answers file records the answers given to `copier`."""
    config, path = rendered_shared
    answers = (path / ".copier-answers.yml").read_text()
    assert f"project_name: {config.project_name}" in answers
    assert f"project_type: {config.project_type}" in answers
    assert f"ci_provider: {config.ci_provider}" in answers
    if config.module_name is not None:
        assert f"module_name: {config.module_name}" in answers


def test_pyproject_name_is_pep508_valid(
    rendered_shared: tuple[ProjectConfig, pathlib.Path],
) -> None:
    """Assert the `pyproject.toml` name is PEP 508-valid."""
    _, path = rendered_shared
    with (path / "pyproject.toml").open("rb") as stream:
        name = tomllib.load(stream)["project"]["name"]
    assert PEP508_NAME.fullmatch(name), f"invalid PEP 508 name: {name}"


# Intrusive tests: modify the project, need fresh function-scoped renders.


@pytest.mark.parametrize(
    "rendered",
    REFERENCE_CONFIGS,
    ids=lambda c: c.directory_name,
    indirect=True,
)
def test_pre_commit_passes_in_generated_project(
    rendered: tuple[ProjectConfig, pathlib.Path],
) -> None:
    """Assert the generated project passes `pre-commit` with the `Ruff` hooks."""
    if shutil.which("pre-commit") is None:
        pytest.skip("pre-commit not on PATH")
    _, path = rendered
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=path, check=True)

    result = subprocess.run(
        ["pre-commit", "run", "--all-files"],
        cwd=path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ruff check" in result.stdout


@pytest.mark.parametrize(
    "rendered",
    PACKAGE_CONFIGS,
    ids=lambda c: c.directory_name,
    indirect=True,
)
def test_build_succeeds_in_generated_project(
    rendered: tuple[ProjectConfig, pathlib.Path],
) -> None:
    """Assert the generated package builds with `uv build`."""
    if shutil.which("uv") is None:
        pytest.skip("uv not on PATH")
    _, path = rendered
    result = subprocess.run(
        ["uv", "build"],
        cwd=path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert list((path / "dist").glob("*.whl"))


@pytest.mark.parametrize(
    "rendered",
    PACKAGE_CONFIGS,
    ids=lambda c: c.directory_name,
    indirect=True,
)
def test_test_suite_passes_in_generated_project(
    rendered: tuple[ProjectConfig, pathlib.Path],
) -> None:
    """Assert the generated package's own tests pass under `uv run pytest`.

    `uv run` syncs the environment first, installing the package and the `dev`
    dependency group, so the tests import the installed package.
    """
    if shutil.which("uv") is None:
        pytest.skip("uv not on PATH")
    _, path = rendered
    result = subprocess.run(
        ["uv", "run", "pytest"],
        cwd=path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 passed" in result.stdout


# Edge case tests: specific behaviors that do not fit the reference pattern.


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
