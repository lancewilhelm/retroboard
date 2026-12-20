"""Bitmap fonts, read from the BDF files in the ``fonts`` folder."""

from functools import cache, lru_cache
from pathlib import Path

from PIL import Image

FOLDER = Path(__file__).parent / "fonts"
FONTS = sorted(path.stem for path in FOLDER.glob("*.bdf"))


class Font:
    """Glyphs by character code. Rows are counted from the top of the capital letters."""

    def __init__(self, path):
        self.glyphs = {}  # code: (mask or None, left offset, rows above the baseline, advance)
        code = advance = box = rows = None
        for line in path.read_text(encoding="latin-1").splitlines():
            word, _, rest = line.partition(" ")
            if rows is not None and word != "ENDCHAR":
                rows.append(word)
            elif word == "ENCODING":
                code = int(rest.split()[0])
            elif word == "DWIDTH":
                advance = int(rest.split()[0])
            elif word == "BBX":
                box = [int(number) for number in rest.split()]
            elif word == "BITMAP":
                rows = []
            elif word == "ENDCHAR":
                width, height, left, bottom = box
                bits = b"".join(bytes.fromhex(row) for row in rows)
                mask = Image.frombytes("1", (width, height), bits).convert("L") if width and height else None
                self.glyphs[code] = (mask, left, bottom + height, advance)
                rows = None
        mask, _, above, _ = self.glyphs[ord("H")]
        _, top, _, bottom = mask.getbbox()
        self.cap_height = bottom - top
        self.capital_top = above - top  # Rows between the baseline and the top of the capitals.

    def glyph(self, char):
        return self.glyphs.get(ord(char)) or self.glyphs[ord("?")]


@cache
def load_font(name):
    if name not in FONTS:
        raise ValueError(f"There is no font called '{name}'. The fonts are: {', '.join(FONTS)}")
    return Font(FOLDER / f"{name}.bdf")


@lru_cache(maxsize=256)
def text_mask(text, name):
    """Return (mask, first column, first row) of a text, relative to its left edge and capital top."""
    font = load_font(name)
    placed, x = [], 0
    for char in text:
        mask, left, above, advance = font.glyph(char)
        if mask:
            placed.append((mask, x + left, font.capital_top - above))
        x += advance
    if not placed:
        return None, 0, 0
    first_x, first_y = min(x for _, x, _ in placed), min(y for _, _, y in placed)
    size = (max(x + mask.width for mask, x, _ in placed) - first_x,
            max(y + mask.height for mask, _, y in placed) - first_y)
    whole = Image.new("L", size)
    for mask, x, y in placed:
        whole.paste(255, (x - first_x, y - first_y), mask)
    return whole, first_x, first_y


def text_width(text, name):
    """The columns that a text takes, without the gap after its last letter."""
    font = load_font(name)
    return max(0, sum(font.glyph(char)[3] for char in text) - 1)
