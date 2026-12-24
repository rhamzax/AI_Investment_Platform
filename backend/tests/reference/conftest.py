import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))  # `import sim`, `import harness`


def pytest_addoption(parser):
    parser.addoption("--long", action="store_true", help="run the long random comparison")


def pytest_configure(config):
    config.addinivalue_line("markers", "long: the long random run, only with --long")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--long"):
        return
    skip = pytest.mark.skip(reason="long random run: pass --long")
    for item in items:
        if "long" in item.keywords:
            item.add_marker(skip)
