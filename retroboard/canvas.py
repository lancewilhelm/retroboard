"""The drawing surface that an app receives. Column 0, row 0 is the top left LED."""

from PIL import Image, ImageDraw

from retroboard.fonts import FONTS, load_font, text_mask, text_width

__all__ = ["FONTS", "Canvas"]

WHITE = "#ffffff"


def rgb(color):
    """Accept "#ff8800" or (255, 136, 0)."""
    if isinstance(color, str):
        if len(color) != 7 or color[0] != "#":
            raise ValueError(f"{color!r} is not a color such as '#ff8800'")
        return tuple(bytes.fromhex(color[1:]))
    red, green, blue = color
    return int(red), int(green), int(blue)


class Canvas:
    """Anything drawn outside of the board is ignored.

    ``bitmap`` is the Pillow image behind the canvas, for what these methods do not cover.
    """

    def __init__(self, width=64, height=32):
        self.width, self.height = width, height
        self.bitmap = Image.new("RGB", (width, height))
        self._draw = ImageDraw.Draw(self.bitmap)

    def fill(self, color):
        self.bitmap.paste(rgb(color), (0, 0, self.width, self.height))

    def pixel(self, x, y, color=WHITE):
        self._draw.point((int(x), int(y)), rgb(color))

    def line(self, x1, y1, x2, y2, color=WHITE):
        self._draw.line((x1, y1, x2, y2), rgb(color))

    def rect(self, x, y, width, height, color=WHITE, filled=True):
        box = (x, y, x + width - 1, y + height - 1)
        self._draw.rectangle(box, fill=rgb(color) if filled else None, outline=rgb(color))

    def circle(self, x, y, radius, color=WHITE, filled=True):
        """Draw a circle around the LED at x, y."""
        box = (x - radius, y - radius, x + radius, y + radius)
        self._draw.ellipse(box, fill=rgb(color) if filled else None, outline=rgb(color))

    def image(self, image, x=0, y=0):
        """Draw a Pillow image. Transparent parts keep what is below them."""
        image = image.convert("RGBA")
        self.bitmap.paste(image, (int(x), int(y)), image)

    def text_width(self, text, font="5x7"):
        return text_width(str(text), font)

    def text(self, text, x=None, y=None, color=WHITE, font="5x7", align="left"):
        """Draw one line of text. Without x or y, it is centered in that direction.

        ``y`` is the top row of the capital letters. With ``align="right"`` the text ends just before x, and
        with ``align="center"`` its middle is at x.
        """
        text = str(text)
        width = text_width(text, font)
        if x is None:
            x, align = self.width / 2, "center"
        x -= {"left": 0, "center": width / 2, "right": width}[align]
        if y is None:
            y = (self.height - load_font(font).cap_height) / 2
        mask, first_x, first_y = text_mask(text, font)
        if mask:
            self.bitmap.paste(rgb(color), (int(x) + first_x, int(y) + first_y), mask)

    def scroll(self, text, t, y=None, color=WHITE, font="5x7", speed=30):
        """Draw text that moves left at ``speed`` LEDs per second. Text that fits stays centered."""
        width = text_width(str(text), font)
        if width <= self.width:
            return self.text(text, None, y, color, font)
        lap = width + self.width // 3  # The gap before the text follows itself.
        moved = int(max(0, t - 1) * speed) % lap  # Rest for a second, so that the start can be read.
        self.text(text, -moved, y, color, font)
        self.text(text, lap - moved, y, color, font)
