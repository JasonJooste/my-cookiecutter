"""Shared fixtures. scripts/ is on the path (make venv puts it there), so tests import from it.

Give each cleaner, indexer and download source a test, on small inputs made in tmp_path, or
on files in tests/fixtures/ when they're easier to keep as files.
"""

import importlib.util

import pytest

from repo import BASE_DIR


@pytest.fixture
def load():
    """Load a plugin (a cleaner, indexer or source) by its path from the repo root, e.g.
    load("scripts/clean/front_matter.py"): its directory isn't a package, so it can't be imported."""

    def load(path):
        path = BASE_DIR / path
        spec = importlib.util.spec_from_file_location(f"test_{path.parent.name}_{path.stem}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    return load
