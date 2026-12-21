# RetroBoard

Small apps for a 64x32 RGB LED board: a clock, the weather, prices, messages, or anything that you can write in a few lines of Python. You control it from a web page, which also shows a simulated panel, so you do not need the hardware to use it or to write apps.

## Start

You need [uv](https://docs.astral.sh/uv/), Node 22, and pnpm.

```sh
(cd web && pnpm install && pnpm build)
uv run retroboard
```

Open http://localhost:8765. Other devices on your network can use the address of your computer.

**There is no login.** Anyone on your network can control the board, so do not make it reachable from the internet.

## Make an app

```sh
uv run retroboard new my_app
```

```python
from retroboard import App, Color, Text


class MyApp(App):
    """Says hello."""

    greeting = Text("Hello")
    color = Color("#ffd246")

    def draw(self, canvas, t):
        canvas.text(self.greeting, color=self.color)
```

The settings become a form on the web page, and the board shows your changes each time you save the file. See [Making an app](docs/APPS.md).

## Use a real panel

See [Running on a Raspberry Pi](docs/PI.md). This has not been tested on a real Pi yet.

## Love notes for a Tronbyt panel

`retroboard-lovenote` sends messages, photos, and designs to a [Tronbyt](https://github.com/tronbyt/server) panel and keeps each one up until it is marked seen. See [Love notes](docs/LOVENOTE.md).

## How it works

```text
app.draw() ──> board ──> frames ──┬──> simulated panel in the browser
                                  └──> retroboard.panel ──> LED panel on the Pi
```

One loop draws the current app and publishes each frame. The browser and the panel program read the same stream at `/api/frames`, so they always show the same thing.

| Path | Contents |
|---|---|
| `retroboard/apps/` | The built-in apps |
| `retroboard/board.py` | Runs the apps, the rotation, and the frame stream |
| `retroboard/library.py` | Finds and reloads app files |
| `retroboard/server.py` | The web API |
| `retroboard/panel.py` | The program for the real panel |
| `web/` | The web page, in Vue |

## Development

```sh
uv run pytest && uv run ruff check .
cd web && pnpm dev    # http://localhost:5173, next to a running `uv run retroboard`
```

What comes next is in the [roadmap](docs/ROADMAP.md).

The fonts are in the public domain, except for `tom-thumb` (MIT) and `texgyre-27` (from the TeX Gyre fonts). The optional panel driver, [rpi-rgb-led-matrix](https://github.com/hzeller/rpi-rgb-led-matrix), is licensed under the GPL.
