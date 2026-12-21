"""Run the love note pages: ``retroboard-lovenote --device <id>``."""

import argparse
import logging
import os
import signal
import sys
from pathlib import Path

from werkzeug.serving import make_server

from retroboard.lovenote.keep import Designs, Photos
from retroboard.lovenote.notes import Notes
from retroboard.lovenote.tronbyt import Tronbyt
from retroboard.lovenote.web import create_app


def main(argv=None):
    parser = argparse.ArgumentParser(prog="retroboard-lovenote", description=__doc__.split("\n")[0])
    parser.add_argument("--device", required=True, help="the Tronbyt device ID, as in its /<id>/ws address")
    parser.add_argument("--tronbyt", default="http://localhost:8000", help="the Tronbyt server (default: %(default)s)")
    parser.add_argument(
        "--key-file",
        type=Path,
        default=Path("/etc/lovenote/tronbyt-key"),
        help="file with the device's Tronbyt API key (default: %(default)s); TRONBYT_KEY also works",
    )
    parser.add_argument("--data", type=Path, default=Path.home() / ".local/state/lovenote", help="where notes are kept")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8090)
    options = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    key = os.environ.get("TRONBYT_KEY")
    if not key:
        try:
            key = options.key_file.read_text().strip()
        except OSError as error:
            sys.exit(f"Cannot read the Tronbyt API key from {options.key_file}: {error.strerror}")
    notes = Notes(options.data, Tronbyt(options.tronbyt, options.device, key))
    app = create_app(notes, Photos(options.data / "photos"), Designs(options.data / "designs.json"))
    server = make_server(options.host, options.port, app, threaded=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit())
    logging.info("Love notes at http://%s:%d (send) and /seen", options.host, options.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
