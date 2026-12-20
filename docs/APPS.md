# Making an app

An app is one Python file. Start from a working one:

```sh
uv run retroboard new my_app
```

The command prints where the file is. Keep `uv run retroboard` running, open http://localhost:8765, and choose your app. **Each time you save the file, the board shows the new version.** If you make a mistake, the page shows the error with its line number, and the last working version stays on the board.

## A complete app

```python
from retroboard import App, Color, Number


class Bounce(App):
    """A ball that moves from side to side."""

    fps = 30

    size = Number(3, min=1, max=10)
    color = Color("#ffd246")

    def draw(self, canvas, t):
        room = canvas.width - 2 * self.size
        x = abs(t * 40 % (2 * room) - room) + self.size
        canvas.circle(x, canvas.height // 2, self.size, self.color)
```

- **`draw(canvas, t)`** draws one frame. The canvas is always empty at first, and `t` is the number of seconds since the app appeared. Do not sleep or loop in it, because the board calls it `fps` times per second (10 unless you change it, and at most 60).
- **The settings** become a form on the web page. The board checks each value before your app sees it, so `self.size` is always a number from 1 to 10.
- **The first line of the docstring** is the description on the web page. The file name becomes the title, unless you set `title = "..."`.
- **`start()`** is optional. Use it to prepare state, such as `self.position = 0`. It runs each time the app appears.

## Settings

| Setting | Value in the app |
|---|---|
| `Text("Hello", max_length=200)` | a string |
| `Number(3, min=1, max=10, step=1, unit="LEDs")` | a whole number, or a decimal one if the default or the step is decimal |
| `Toggle(True)` | `True` or `False` |
| `Choice("left", ["left", "right"])`, or `{"left": "Left side", ...}` to give labels | a string |
| `Color("#ffd246")` | a color that every drawing method accepts |

All of them accept `label="..."` and `help="..."`.

## Drawing

Column 0, row 0 is the top left LED. Colors are `"#ff8800"` or `(255, 136, 0)`. Use `canvas.width` and `canvas.height` (64 and 32 on the usual panel) instead of fixed numbers where you can.

| Method | What it does |
|---|---|
| `text(text, x, y, color, font="5x7", align="left")` | Draws a line of text. `y` is the top row of the capitals. Without `x` or `y`, the text is centered in that direction. `align` can also be `"right"` or `"center"`. |
| `scroll(text, t, y, color, font="5x7", speed=30)` | The same, but text that does not fit moves to the left. |
| `text_width(text, font)` | Returns the number of columns that a text takes. |
| `pixel(x, y, color)`, `line(x1, y1, x2, y2, color)` | |
| `rect(x, y, width, height, color, filled=True)`, `circle(x, y, radius, color, filled=True)` | |
| `fill(color)` | Colors the whole board. |
| `image(picture, x, y)` | Draws a Pillow image. |

For anything else, `canvas.bitmap` is the Pillow image itself. Good fonts to start with are `tom-thumb` (tiny), `5x7`, `7x13B`, `9x15B` and `10x20`. `from retroboard import FONTS` lists all of them.

## Data from the internet

Set `refresh` and add `fetch`. The board calls it in the background, so a slow site never stops the display.

```python
from retroboard import App, Text, get_json


class Stars(App):
    """How many stars a GitHub project has."""

    refresh = 600  # seconds

    project = Text("python/cpython")

    def fetch(self):
        return get_json(f"https://api.github.com/repos/{self.project}")["stargazers_count"]

    def draw(self, canvas, t):
        canvas.text(f"{self.data:,}", font="7x13B")
```

- What `fetch` returns becomes `self.data`. The board shows "Loading" until then, so `draw` can rely on it.
- If a later fetch fails, the app keeps drawing the last data and the page shows the problem. The board tries again within a minute.
- If the user changes a setting that `fetch` reads, the old data is dropped and `fetch` runs again at once.
- To explain a problem to the user, raise `OSError("There is no such project")`.

## Pictures and larger apps

An app can also be a folder: `my_app/__init__.py`, with other files next to it. Use `Path(__file__).parent / "ball.png"` to find them, and `from .parts import ...` to import them. To share an app, give someone the file or the folder.

An app is a normal program with access to the network and to the files of the account that runs the board. Read an app from someone else before you install it.

The [built-in apps](../retroboard/apps) are short and make good examples. An app of yours with the same file name replaces the built-in one. If your app needs a Python package that RetroBoard does not include, install it in the same environment.
