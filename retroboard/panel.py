"""Shows the board on a real LED panel. Run it as root on the Pi, next to ``retroboard``.

It is a separate program because the panel driver needs root. The web page and the apps do not, and an app
that someone else wrote should not have it.
"""

import argparse
import logging
import signal
import sys
import time
from http.client import HTTPException
from urllib.request import ProxyHandler, build_opener

from PIL import Image

from retroboard.board import HEADER
from retroboard.canvas import Canvas

log = logging.getLogger("panel")
SILENCE_SECONDS = 15  # The server repeats the last frame every 5 seconds, so longer silence is an outage.


def read_frames(url, width, height):
    """Yield (brightness, image) until the connection ends."""
    with build_opener(ProxyHandler({})).open(url, timeout=SILENCE_SECONDS) as response:
        size = response.headers.get("X-Board-Size")
        if size != f"{width}x{height}":
            sys.exit(f"The board has {size} LEDs, but this panel has {width}x{height}. "
                     "Start both programs with the same size.")
        length = HEADER.size + width * height * 3
        while len(packet := response.read(length)) == length:
            brightness, _ = HEADER.unpack_from(packet)
            yield brightness, Image.frombytes("RGB", (width, height), packet[HEADER.size:])


def create_matrix(options):
    try:
        from rgbmatrix import RGBMatrix, RGBMatrixOptions
    except ImportError:
        sys.exit("The panel driver 'rgbmatrix' is not installed. See docs/PI.md.")
    matrix_options = RGBMatrixOptions()
    for name in ("rows", "cols", "chain_length", "parallel", "hardware_mapping", "gpio_slowdown"):
        setattr(matrix_options, name, getattr(options, name))
    matrix_options.disable_hardware_pulsing = options.no_hardware_pulse
    if options.rp1_pio is not None:
        matrix_options.rp1_pio = options.rp1_pio
    return RGBMatrix(options=matrix_options)


def run(matrix, url, width, height, retry_seconds=2):
    offline = Canvas(width, height)
    offline.text("OFFLINE", color="#969696")
    screen = matrix.CreateFrameCanvas()
    reachable = None
    while True:
        try:
            for brightness, image in read_frames(url, width, height):
                if not reachable:
                    log.info("Showing %s", url)
                    reachable = True
                if matrix.brightness != brightness:
                    matrix.brightness = brightness
                screen.SetImage(image)
                screen = matrix.SwapOnVSync(screen)
            problem = "the connection ended"
        except (OSError, HTTPException) as error:  # HTTPException: the stream was cut off.
            problem = error
        if reachable is not False:
            log.warning("No frames from %s: %s", url, problem)
            reachable = False
            screen.SetImage(offline.bitmap)
            screen = matrix.SwapOnVSync(screen)
        time.sleep(retry_seconds)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m retroboard.panel", description=__doc__.split("\n")[0])
    parser.add_argument("--url", default="http://127.0.0.1:8765/api/frames")
    parser.add_argument("--rows", type=int, default=32)
    parser.add_argument("--cols", type=int, default=64)
    parser.add_argument("--chain-length", type=int, default=1)
    parser.add_argument("--parallel", type=int, default=1)
    parser.add_argument("--hardware-mapping", default="adafruit-hat")
    parser.add_argument("--gpio-slowdown", type=int, default=4,
                        help="raise it if the panel flickers, lower it for an older Pi")
    parser.add_argument("--no-hardware-pulse", action="store_true", help="for a Pi that also plays sound")
    parser.add_argument("--rp1-pio", type=int, choices=(0, 1), help="driver mode, only for a Pi 5")
    options = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    matrix = create_matrix(options)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit())
    try:
        run(matrix, options.url, options.cols * options.chain_length, options.rows * options.parallel)
    except KeyboardInterrupt:
        pass
    finally:
        matrix.Clear()


if __name__ == "__main__":
    main()
