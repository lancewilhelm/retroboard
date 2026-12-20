import sys
import time
from pathlib import Path

import pytest

from retroboard.board import Board
from retroboard.library import Library

sys.path.insert(0, str(Path(__file__).parent))


def wait_until(condition, seconds=5):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "the condition did not become true in time"
        time.sleep(0.005)


@pytest.fixture
def apps(tmp_path):
    """A folder for test apps. Call it with an id and the body of the file."""
    folder = tmp_path / "apps"
    folder.mkdir()

    def write(app_id, body):
        (folder / f"{app_id}.py").write_text("from retroboard import *\n" + body)

    write.folder = folder
    return write


@pytest.fixture
def make_board(tmp_path, apps):
    return lambda **size: Board(Library(apps.folder), tmp_path / "state" / "state.json", **size)
