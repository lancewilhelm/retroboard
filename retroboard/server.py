"""The web page and its API."""

from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from retroboard.board import UnknownApp

WEB = Path(__file__).parent / "web"


def create_server(board):
    server = Flask(__name__, static_folder=None)

    def body():
        # Only application/json is accepted. A browser never sends that to another site without asking
        # first, and this server never agrees, so other web pages cannot control the board.
        data = request.get_json()
        if not isinstance(data, dict):
            raise ValueError("Send a JSON object.")
        return data

    def field(name):
        data = body()
        if name not in data:
            raise ValueError(f"'{name}' is missing.")
        return data[name]

    @server.errorhandler(ValueError)
    def invalid(error):
        return jsonify(error=str(error), setting=getattr(error, "setting", None)), 400

    @server.errorhandler(UnknownApp)
    def unknown(error):
        return jsonify(error=str(error)), 404

    @server.errorhandler(HTTPException)
    def failed(error):
        return jsonify(error=error.description), error.code

    @server.get("/api/board")
    def describe():
        return jsonify(board.describe())

    @server.post("/api/show")
    def show():
        board.show(field("app"))
        return describe()

    @server.post("/api/off")
    def turn_off():
        body()
        board.turn_off()
        return describe()

    @server.post("/api/rotate")
    def rotate():
        body()
        board.rotate()
        return describe()

    @server.put("/api/rotation")
    def set_rotation():
        board.set_rotation(field("items"))
        return describe()

    @server.put("/api/brightness")
    def set_brightness():
        board.set_brightness(field("value"))
        return describe()

    @server.patch("/api/apps/<app_id>/settings")
    def configure(app_id):
        board.configure(app_id, body())
        return describe()

    @server.get("/api/frames")
    def frames():
        """An endless stream of frames. See HEADER in board.py for the format."""
        headers = {"X-Board-Size": f"{board.width}x{board.height}", "Cache-Control": "no-store"}
        return Response(board.frames(), mimetype="application/octet-stream", headers=headers)

    @server.get("/")
    @server.get("/<path:path>")
    def page(path="index.html"):
        if not (WEB / "index.html").is_file():
            return "The web page is not built yet. Run: cd web && pnpm install && pnpm build\n", 503
        return send_from_directory(WEB, path)

    return server
