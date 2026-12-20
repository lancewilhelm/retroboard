"""The ``retroboard`` command."""

import argparse
import logging
import os
import signal
import sys
import threading
from pathlib import Path

from werkzeug.serving import make_server

from retroboard.board import Board
from retroboard.library import Library
from retroboard.server import create_server

log = logging.getLogger(__name__)

TEMPLATE = '''from retroboard import App, Color, Text


class {name}(App):
    """Says hello."""

    greeting = Text("Hello")
    color = Color("#ffd246")

    def draw(self, canvas, t):
        canvas.text(self.greeting, color=self.color)
'''


def _folder(variable, fallback):
    return Path(os.environ.get(variable) or Path.home() / fallback) / "retroboard"


def new_app(app_id, folder):
    path = folder / f"{app_id}.py"
    if not app_id.isidentifier() or app_id != app_id.lower() or app_id.startswith("_"):
        sys.exit("Use lowercase letters, digits, and _ for the name, such as: retroboard new my_app")
    if path.exists() or (folder / app_id).exists():
        sys.exit(f"{path} already exists.")
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text(TEMPLATE.format(name="".join(word.capitalize() for word in app_id.split("_"))))
    print(f"Created {path}\nOpen it in your editor. The board shows your changes each time that you save.")


def watch_files(board, stop):
    while not stop.wait(1):
        try:
            board.reload()
        except Exception:
            log.exception("Cannot check the app files")


def run(options):
    board = Board(Library(options.apps), options.state, options.width, options.height)
    server = make_server(options.host, options.port, create_server(board), threaded=True)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    stop = threading.Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda *_: stop.set())
    threading.Thread(target=server.serve_forever, name="web", daemon=True).start()
    threading.Thread(target=watch_files, args=(board, stop), name="files", daemon=True).start()
    print(f"RetroBoard is running at http://localhost:{server.server_port}\nYour apps go in {options.apps}", flush=True)
    board.run(stop)
    server.shutdown()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="retroboard", description="Small apps for an RGB LED board.")
    parser.add_argument("--apps", type=Path, default=_folder("XDG_CONFIG_HOME", ".config") / "apps",
                        help="folder with your own apps (default: %(default)s)")
    parser.add_argument("--state", type=Path, default=_folder("XDG_STATE_HOME", ".local/state") / "state.json",
                        help="file that keeps the settings (default: %(default)s)")
    parser.add_argument("--host", default="0.0.0.0", help="address to listen on (default: your whole network)")
    parser.add_argument("--port", type=int, default=8765, help="(default: %(default)s)")
    parser.add_argument("--width", type=int, default=64, help="LEDs per row (default: %(default)s)")
    parser.add_argument("--height", type=int, default=32, help="LEDs per column (default: %(default)s)")
    commands = parser.add_subparsers(dest="command", title="commands")
    commands.add_parser("new", help="create an app to start from").add_argument("name")
    options = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if options.command == "new":
        new_app(options.name, options.apps)
    else:
        run(options)


if __name__ == "__main__":
    main()
