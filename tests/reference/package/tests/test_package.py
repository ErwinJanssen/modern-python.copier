"""Packaging tests for My Project."""

import importlib
import importlib.metadata


def test_package_is_importable() -> None:
    """The package can be imported."""
    importlib.import_module("my_project")


def test_package_is_installed() -> None:
    """The package is installed as a distribution with a version."""
    dist = importlib.metadata.distribution("my_project")
    assert dist.version
