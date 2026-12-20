import socket
import threading

import pytest
from werkzeug.serving import make_server

from retroboard import panel
from retroboard.board import HEADER
from retroboard.server import create_server


@pytest.fixture
def board(make_board):
    board = make_board()
    board.show("message")
    board.step(0)
    return board


@pytest.fixture
def client(board):
    return create_server(board).test_client()


def test_the_description_has_what_a_form_needs(client):
    message = next(app for app in client.get("/api/board").json["apps"] if app["id"] == "message")
    speed = next(setting for setting in message["settings"] if setting["name"] == "speed")
    assert speed == {"name": "speed", "kind": "number", "label": "Speed", "help": None, "default": 30, "value": 30,
                     "min": 5, "max": 120, "step": 5, "unit": "LEDs per second"}


def test_changes_are_answered_with_the_new_description(client):
    answer = client.patch("/api/apps/message/settings", json={"message": "Hi"}).json
    message = next(app for app in answer["apps"] if app["id"] == "message")
    assert message["settings"][0]["value"] == "Hi"
    assert client.put("/api/brightness", json={"value": 80}).json["brightness"] == 80
    assert client.post("/api/off", json={}).json["mode"] == "off"
    assert client.post("/api/rotate", json={}).json["mode"] == "rotation"


@pytest.mark.parametrize(("method", "path", "body", "status"), [
    ("POST", "/api/show", {"app": "nope"}, 404),
    ("POST", "/api/show", {}, 400),
    ("POST", "/api/show", [], 400),
    ("PUT", "/api/brightness", {"value": 101}, 400),
    ("PUT", "/api/rotation", {"items": [{"app": "clock", "seconds": 0}]}, 400),
    ("PATCH", "/api/apps/message/settings", {"speed": "fast"}, 400),
    ("GET", "/api/nothing", None, 404),
])
def test_mistakes_are_explained(client, method, path, body, status):
    response = client.open(path, method=method, json=body)
    assert response.status_code == status and response.json["error"]


def test_another_web_site_cannot_control_the_board(client):
    response = client.post("/api/off", data="{}", content_type="text/plain", headers={"Origin": "https://example.com"})
    assert response.status_code == 415
    assert "Access-Control-Allow-Origin" not in client.options("/api/off", headers={"Origin": "https://example.com"}).headers


class FakeMatrix:
    """Keeps what a real panel would show. Drawing is visible only after a swap."""

    def __init__(self, frames):
        self.brightness, self.shown, self.frames = 100, [], frames

    def CreateFrameCanvas(self):
        return self

    def SetImage(self, image):
        self.drawn = image.tobytes()

    def SwapOnVSync(self, canvas):
        self.shown.append(self.drawn)
        if len(self.shown) == self.frames:
            raise KeyboardInterrupt
        return canvas


def test_the_panel_shows_the_same_frames_and_brightness_as_the_browser(board):
    server = make_server("127.0.0.1", 0, create_server(board), threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    board.set_brightness(33)
    expected = next(board.frames())[HEADER.size:]
    matrix = FakeMatrix(frames=1)
    try:
        with pytest.raises(KeyboardInterrupt):
            panel.run(matrix, f"http://127.0.0.1:{server.server_port}/api/frames", 64, 32)
        with pytest.raises(SystemExit, match="64x32"):
            panel.run(matrix, f"http://127.0.0.1:{server.server_port}/api/frames", 32, 32)
    finally:
        server.shutdown()
    assert matrix.shown == [expected] and matrix.brightness == 33 and any(expected)


def test_the_panel_says_when_the_server_is_gone():
    matrix = FakeMatrix(frames=1)
    with pytest.raises(KeyboardInterrupt):
        panel.run(matrix, "http://127.0.0.1:9/api/frames", 64, 32)
    assert any(matrix.shown[0])


def test_the_panel_survives_a_server_that_stops_in_the_middle_of_the_stream():
    packet = HEADER.pack(50, 1) + b"\xff" * 64 * 32 * 3
    listener = socket.create_server(("127.0.0.1", 0))

    def answer_once():
        connection, _ = listener.accept()
        with connection, listener:
            connection.recv(4096)
            connection.sendall(b"HTTP/1.1 200 OK\r\nX-Board-Size: 64x32\r\nTransfer-Encoding: chunked\r\n\r\n")
            connection.sendall(b"%x\r\n%s\r\n" % (len(packet), packet))

    threading.Thread(target=answer_once, daemon=True).start()
    matrix = FakeMatrix(frames=2)
    with pytest.raises(KeyboardInterrupt):
        panel.run(matrix, f"http://127.0.0.1:{listener.getsockname()[1]}/api/frames", 64, 32)
    frame, notice = matrix.shown
    assert frame == packet[HEADER.size:] and notice != frame and any(notice)
