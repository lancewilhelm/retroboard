import json

import pytest
from conftest import wait_until

from retroboard.board import HEADER, UnknownApp

RED = """
class Red(App):
    level = Number(255, min=0, max=255)
    def draw(self, canvas, t): canvas.fill((self.level, 0, 0))
"""
GREEN = "class Green(App):\n    def draw(self, canvas, t): canvas.fill('#00ff00')\n"
CRASH = "class Crash(App):\n    def draw(self, canvas, t): canvas.nothing()\n"
DATA = """
class Data(App):
    refresh = 100
    source = Text("a")
    color = Color("#ffffff")
    def fetch(self):
        if self.source == "bad": raise OSError("no such source")
        return self.source
    def draw(self, canvas, t): canvas.fill("#0000ff")
"""


def pixel(board):
    """The color of the last LED, which no notice covers."""
    return tuple(next(board.frames())[-3:])


def app(board, app_id):
    return next(app for app in board.describe()["apps"] if app["id"] == app_id)


def test_settings_apply_at_once_and_survive_a_restart(apps, make_board):
    apps("red", RED)
    board = make_board()
    board.show("red")
    board.set_brightness(40)
    board.configure("red", {"level": 7})
    board.step(0)
    assert pixel(board) == (7, 0, 0)

    again = make_board()
    again.step(0)
    assert pixel(again) == (7, 0, 0)
    assert HEADER.unpack_from(next(again.frames()))[0] == 40


def test_rotation_gives_each_app_its_time_and_skips_missing_apps(apps, make_board):
    apps("red", RED)
    apps("green", GREEN)
    board = make_board()
    board.set_rotation([{"app": "red", "seconds": 10}, {"app": "gone", "seconds": 10}, {"app": "green", "seconds": 5}])
    board.rotate()
    seen = []
    for now in (100, 109, 110, 114, 115):
        board.step(now)
        seen.append(board.describe()["showing"])
    assert seen == ["red", "red", "green", "green", "red"]


def test_an_app_that_crashes_does_not_stop_the_rotation(apps, make_board):
    apps("crash", CRASH)
    apps("green", GREEN)
    board = make_board()
    board.set_rotation([{"app": "crash", "seconds": 5}, {"app": "green", "seconds": 5}])
    board.rotate()
    board.step(0)
    assert "nothing" in app(board, "crash")["error"] and "(line 3)" in app(board, "crash")["error"]
    board.step(5)
    assert pixel(board) == (0, 255, 0)


def fetched(apps, make_board):
    apps("data", DATA)
    board = make_board()
    board.show("data")
    board.step(0)
    wait_until(lambda: board._slots["data"].app.data == "a")
    board.step(1)
    return board, board._slots["data"]


def test_an_app_waits_for_its_data_without_drawing(apps, make_board):
    apps("data", DATA.replace("def fetch(self):", "def fetch(self):\n        import time; time.sleep(60)"))
    board = make_board()
    board.show("data")
    board.step(0)
    assert pixel(board) == (0, 0, 0) and any(next(board.frames())[HEADER.size:])  # The loading notice


def test_a_failed_fetch_keeps_the_last_data(apps, make_board):
    board, slot = fetched(apps, make_board)
    slot.app.fetch = lambda: 1 / 0
    slot._next_fetch = 0
    board.step(2)
    wait_until(lambda: app(board, "data")["error"])
    board.step(3)
    assert pixel(board) == (0, 0, 255)


def test_data_is_dropped_only_when_a_setting_that_fetch_reads_changes(apps, make_board):
    board, slot = fetched(apps, make_board)
    board.configure("data", {"color": "#ff0000"})
    assert slot.app.data == "a"
    board.configure("data", {"source": "bad"})
    board.step(2)
    assert pixel(board) == (0, 0, 0)
    wait_until(lambda: app(board, "data")["error"] == "no such source")


def test_saving_a_file_updates_the_board_and_keeps_the_settings(apps, make_board):
    apps("red", RED)
    board = make_board()
    board.show("red")
    board.configure("red", {"level": 9})
    board.step(0)
    apps("red", RED.replace("(self.level, 0, 0)", "(0, 0, self.level)"))
    board.reload()
    board.step(1)
    assert pixel(board) == (0, 0, 9)


def test_unusable_saved_values_fall_back_to_defaults(tmp_path, apps, make_board):
    apps("red", RED)
    path = tmp_path / "state" / "state.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"mode": "app", "app": "red", "brightness": "high", "rotation": 5,
                                "settings": {"red": {"level": 999, "old": 1}}}))
    board = make_board()
    board.step(0)
    assert pixel(board) == (255, 0, 0)
    path.write_text('{"mode": ')
    make_board().step(0)


def test_off_is_dark_and_unknown_apps_are_refused(apps, make_board):
    apps("red", RED)
    board = make_board()
    board.show("red")
    board.step(0)
    board.turn_off()
    board.step(1)
    assert not any(next(board.frames())[HEADER.size:])
    with pytest.raises(UnknownApp):
        board.show("nope")


@pytest.mark.parametrize("size", [(64, 32), (32, 16), (128, 64)])
def test_the_built_in_apps_draw_without_errors(make_board, size):
    samples = {
        "weather": [{"name": "San Francisco", "code": code, "is_day": code % 2, "now": -12, "high": 104, "low": -12}
                    for code in (0, 1, 2, 3, 45, 61, 73, 95)],
        "ticker": [{"symbol": "ETH-USD", "price": 1525.38, "before": 1600.0, "closes": closes}
                   for closes in ([], [5], [5, 5], [1, 3, 2])],
    }
    board = make_board(width=size[0], height=size[1])
    for slot in board._slots.values():
        for data in samples.get(slot.id, [None]):
            slot.app.data = data
            slot._next_fetch = float("inf")
            board.show(slot.id)
            for now in range(4):
                board.step(now)
                assert slot.error is None
            if slot.id != "stars":
                assert any(next(board.frames())[HEADER.size:])
