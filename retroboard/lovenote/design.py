"""A design: text, icons, photos, and shapes placed on the panel, some of which may scroll.

A design is plain JSON, so that the editor can keep it, save it, and send it back::

    {"items": [{"type": "text", "text": "Hi", "font": "6x10", "color": "#ff80b0", "x": 2, "y": 3, "scroll": 0}]}

Items are drawn in order, so a later item covers an earlier one.
"""

import io
import math
import re

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from retroboard.canvas import rgb
from retroboard.fonts import load_font, text_mask, text_width
from retroboard.lovenote.render import HEART, HEART_COLOR, HEIGHT, STILL_MS, WIDTH, NoteError, clean_text, line_pitch

# The fonts that the editor offers, from small to large, with a name for each.
FONTS = {
    "4x6": "Tiny",
    "5x7": "Small",
    "sinclair": "Retro",
    "6x10": "Medium",
    "7x13": "Large",
    "7x14B": "Large bold",
    "9x15B": "Big bold",
    "9x18": "Huge",
}
# A bold font has no heart, so its hearts come from the regular font of the same size.
HEART_FONTS = {"7x14B": "7x14", "9x15B": "9x15", "sinclair": "5x7"}
SPEEDS = {0: "Still", 10: "Slow", 20: "Medium", 35: "Fast"}
ICONS = {
    "heart": ("#ff2850", [".##.##.", "#######", "#######", ".#####.", "..###..", "...#..."]),
    "small heart": ("#ff2850", [".#.#.", "#####", "#####", ".###.", "..#.."]),
    "star": ("#ffc040", ["...#...", "...#...", "#######", ".#####.", "..###..", ".##.##.", ".#...#."]),
    "smiley": (
        "#ffc040",
        ["..####..", ".#....#.", "#.#..#.#", "#......#", "#.#..#.#", "#..##..#", ".#....#.", "..####.."],
    ),
    "sun": (
        "#ffc040",
        ["....#....", ".#.....#.", "...###...", "..#####..", "#.#####.#", "..#####..", "...###...", ".#.....#.",
         "....#...."],
    ),
    "moon": ("#e0e8ff", ["..###..", ".##....", "##.....", "##.....", "##.....", ".##....", "..###.."]),
    "music": ("#ffffff", ["...###", "...#.#", "...#.#", "...#.#", ".###.#", "####..", ".##..."]),
    "check": ("#60ff80", ["......#", ".....##", "#...##.", "##.##..", ".###...", "..#...."]),
}
LONGEST_TEXT = 200
MOST_ITEMS = 16
MOST_FRAMES = 600
FASTEST_FPS = 30
PHOTO_ID = re.compile(r"[0-9a-f]{16,64}")


def options():
    """What the editor may offer, so that the page and the checks below cannot disagree."""
    fonts = []
    for name, label in FONTS.items():
        loaded = load_font(name)
        fonts.append({"name": name, "label": label, "height": loaded.cap_height, "pitch": line_pitch(name)})
    icons = []
    for name, (color, rows) in ICONS.items():
        icons.append({"name": name, "color": color, "rows": rows})
    return {
        "width": WIDTH,
        "height": HEIGHT,
        "fonts": fonts,
        "speeds": [{"value": value, "label": label} for value, label in SPEEDS.items()],
        "icons": icons,
        "most_items": MOST_ITEMS,
        "longest_text": LONGEST_TEXT,
    }


def _number(item, key, low, high, default=None):
    value = item.get(key, default)
    if type(value) is not int or not low <= value <= high:
        raise NoteError(f"The {key} of a {item.get('type', 'item')} must be a whole number from {low} to {high}.")
    return value


def _color(item, key="color", default=None):
    value = item.get(key, default)
    try:
        rgb(value)
    except (TypeError, ValueError) as error:
        raise NoteError(f"{value!r} is not a color such as '#ff8800'.") from error
    return value


def check(design):
    """Return a clean copy of the design, or raise NoteError that says what is wrong."""
    if not isinstance(design, dict) or not isinstance(design.get("items"), list):
        raise NoteError("A design needs a list of items.")
    items = design["items"]
    if not items:
        raise NoteError("Add something to the design first.")
    if len(items) > MOST_ITEMS:
        raise NoteError(f"A design can have at most {MOST_ITEMS} items.")
    clean = []
    for item in items:
        if not isinstance(item, dict):
            raise NoteError("Each item in a design must be an object.")
        kind = item.get("type")
        place = {"x": _number(item, "x", -WIDTH, 2 * WIDTH), "y": _number(item, "y", -HEIGHT, 2 * HEIGHT)}
        if kind == "text":
            text = item.get("text")
            if not isinstance(text, str) or not text.strip():
                raise NoteError("A text item needs some text.")
            if len(text) > LONGEST_TEXT:
                raise NoteError(f"Keep each text under {LONGEST_TEXT} characters.")
            if item.get("font") not in FONTS:
                raise NoteError(f"Choose one of these fonts: {', '.join(FONTS)}.")
            scroll = item.get("scroll", 0)
            if scroll not in SPEEDS:
                raise NoteError(f"Scroll speed must be one of {', '.join(map(str, SPEEDS))}.")
            clean.append({"type": kind, "text": text, "font": item["font"], "color": _color(item), "scroll": scroll,
                          **place})
        elif kind == "icon":
            if item.get("icon") not in ICONS:
                raise NoteError(f"Choose one of these icons: {', '.join(ICONS)}.")
            clean.append({"type": kind, "icon": item["icon"], "color": _color(item, default=ICONS[item["icon"]][0]),
                          "size": _number(item, "size", 1, 4, 1), **place})
        elif kind == "photo":
            photo = item.get("photo")
            if not isinstance(photo, str) or not PHOTO_ID.fullmatch(photo):
                raise NoteError("A photo item needs a photo that was uploaded first.")
            clean.append({"type": kind, "photo": photo, "fit": "whole" if item.get("fit") == "whole" else "fill",
                          "w": _number(item, "w", 1, 2 * WIDTH), "h": _number(item, "h", 1, 2 * HEIGHT), **place})
        elif kind == "rect":
            clean.append({"type": kind, "color": _color(item), "filled": item.get("filled") is True,
                          "w": _number(item, "w", 1, 2 * WIDTH), "h": _number(item, "h", 1, 2 * HEIGHT), **place})
        elif kind == "line":
            clean.append({"type": kind, "color": _color(item), "x2": _number(item, "x2", -WIDTH, 2 * WIDTH),
                          "y2": _number(item, "y2", -HEIGHT, 2 * HEIGHT), **place})
        else:
            raise NoteError(f"There is no kind of item called {kind!r}.")
    return {"items": clean}


def _text_layer(text, font, color):
    """Return (RGBA image, left, top) of one line of text, with hearts in red, relative to x and capital top."""
    heart_font = HEART_FONTS.get(font, font)
    pieces, x = [], 0
    for char in text:
        use = heart_font if char == HEART else font
        mask, first_x, first_y = text_mask(char, use)
        if mask:
            pieces.append((mask, x + first_x, first_y, HEART_COLOR if char == HEART else color))
        x += text_width(char, use) + 1
    if not pieces:
        return None, 0, 0
    left, top = min(p[1] for p in pieces), min(p[2] for p in pieces)
    right = max(p[1] + p[0].width for p in pieces)
    bottom = max(p[2] + p[0].height for p in pieces)
    layer = Image.new("RGBA", (right - left, bottom - top))
    for mask, px, py, piece_color in pieces:
        layer.paste((*rgb(piece_color), 255), (px - left, py - top), mask)
    return layer, left, top


def _clean(text, font):
    cleaned, dropped = clean_text(text, font)
    if HEART in text and font in HEART_FONTS:
        dropped = [char for char in dropped if char != HEART]
    return cleaned, dropped


def _photo(data, width, height, fit):
    photo = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    if fit == "whole":
        photo = ImageOps.contain(photo, (width, height), Image.Resampling.LANCZOS)
        framed = Image.new("RGB", (width, height))
        framed.paste(photo, ((width - photo.width) // 2, (height - photo.height) // 2))
        photo = framed
    else:
        photo = ImageOps.fit(photo, (width, height), Image.Resampling.LANCZOS, centering=(0.5, 0.4))
    photo = ImageEnhance.Contrast(ImageEnhance.Color(photo).enhance(1.3)).enhance(1.1)
    return photo.convert("RGBA")


class _Scroller:
    """A text that moves left inside a window from its x to the right edge of the panel."""

    def __init__(self, item, layer, left, top):
        self.item, self.layer, self.left, self.top = item, layer, left, top
        self.window = max(1, WIDTH - max(0, item["x"]))
        self.lap = layer.width + max(8, self.window // 3)  # The gap before the text follows itself.
        self.laps = 1

    @property
    def seconds(self):
        return self.lap / self.item["scroll"]

    def draw(self, frame, step, steps):
        moved = (step * self.lap * self.laps // steps) % self.lap
        strip = Image.new("RGBA", (self.window, HEIGHT))
        for start in (-moved, self.lap - moved):
            if start < self.window:
                strip.paste(self.layer, (start + self.left, self.item["y"] + self.top), self.layer)
        frame.alpha_composite(strip, (max(0, self.item["x"]), 0))


def render(design, photos, still=False):
    """Return (frames, boxes, characters left out) for a checked design.

    ``photos`` maps a photo ID to its bytes. ``boxes`` has the [x, y, width, height] of each item, for the editor.
    With ``still``, only the first frame is drawn, which is quick enough to follow a finger.
    """
    layers, boxes, dropped, scrollers = [], [], [], []
    for item in design["items"]:
        x, y = item["x"], item["y"]
        kind = item["type"]
        if kind == "text":
            cleaned, left_out = _clean(item["text"], item["font"])
            dropped += left_out
            if item["scroll"]:
                layer, left, top = _text_layer(" ".join(cleaned.split()), item["font"], item["color"])
                if layer is None:
                    boxes.append([x, y, 0, 0])
                    continue
                scroller = _Scroller(item, layer, left, top)
                scrollers.append(scroller)
                layers.append(scroller)
                boxes.append([max(0, x), y + top, scroller.window, layer.height])
                continue
            pitch = line_pitch(item["font"])
            canvas = Image.new("RGBA", (WIDTH, HEIGHT))
            box = None
            for number, line in enumerate(cleaned.split("\n")):
                layer, left, top = _text_layer(line, item["font"], item["color"])
                if layer is None:
                    continue
                at = (x + left, y + number * pitch + top)
                canvas.alpha_composite(layer, (max(0, at[0]), max(0, at[1])), (max(0, -at[0]), max(0, -at[1])))
                edges = (at[0], at[1], at[0] + layer.width, at[1] + layer.height)
                box = edges if box is None else (min(box[0], edges[0]), min(box[1], edges[1]),
                                                 max(box[2], edges[2]), max(box[3], edges[3]))
            layers.append(canvas)
            boxes.append([box[0], box[1], box[2] - box[0], box[3] - box[1]] if box else [x, y, 0, 0])
        elif kind == "icon":
            _, rows = ICONS[item["icon"]]
            size = item["size"]
            canvas = Image.new("RGBA", (WIDTH, HEIGHT))
            draw = ImageDraw.Draw(canvas)
            for row, line in enumerate(rows):
                for column, bit in enumerate(line):
                    if bit == "#":
                        left, top = x + column * size, y + row * size
                        draw.rectangle((left, top, left + size - 1, top + size - 1), fill=(*rgb(item["color"]), 255))
            layers.append(canvas)
            boxes.append([x, y, len(rows[0]) * size, len(rows) * size])
        elif kind == "photo":
            data = photos(item["photo"])
            if data is None:
                raise NoteError("A photo in this design is no longer on the panel's computer. Add it again.")
            canvas = Image.new("RGBA", (WIDTH, HEIGHT))
            canvas.alpha_composite(_photo(data, item["w"], item["h"], item["fit"]), (max(0, x), max(0, y)),
                                   (max(0, -x), max(0, -y)))
            layers.append(canvas)
            boxes.append([x, y, item["w"], item["h"]])
        else:
            canvas = Image.new("RGBA", (WIDTH, HEIGHT))
            draw = ImageDraw.Draw(canvas)
            color = (*rgb(item["color"]), 255)
            if kind == "rect":
                shape = (x, y, x + item["w"] - 1, y + item["h"] - 1)
                draw.rectangle(shape, fill=color if item["filled"] else None, outline=color)
                boxes.append([x, y, item["w"], item["h"]])
            else:
                draw.line((x, y, item["x2"], item["y2"]), fill=color)
                left, top = min(x, item["x2"]), min(y, item["y2"])
                boxes.append([left, top, abs(item["x2"] - x) + 1, abs(item["y2"] - y) + 1])
            layers.append(canvas)

    # Join neighbouring still layers, so that each frame only has to place the moving text.
    joined = []
    for layer in layers:
        if isinstance(layer, Image.Image) and joined and isinstance(joined[-1], Image.Image):
            joined[-1] = Image.alpha_composite(joined[-1], layer)
        else:
            joined.append(layer)

    if still or not scrollers:
        steps, duration = 1, STILL_MS
    else:
        # The loop lasts as long as the slowest text takes to go around once. Each other text goes around a whole
        # number of times in that loop, at very nearly its own speed, so that the loop has no jump.
        seconds = max(scroller.seconds for scroller in scrollers)
        for scroller in scrollers:
            scroller.laps = max(1, round(seconds / scroller.seconds))
        fps = min(FASTEST_FPS, max(s.laps * s.lap / seconds for s in scrollers))  # About one LED per frame.
        steps = max(2, min(MOST_FRAMES, math.ceil(seconds * fps)))
        duration = max(20, round(seconds * 1000 / steps))

    frames = []
    for step in range(steps):
        frame = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 255))
        for layer in joined:
            if isinstance(layer, Image.Image):
                frame.alpha_composite(layer)
            else:
                layer.draw(frame, step, steps)
        frames.append((frame.convert("RGB"), duration))
    return frames, boxes, list(dict.fromkeys(dropped))


def summary(design):
    """A short description of a design for the list of earlier notes."""
    texts = [item["text"].strip() for item in design["items"] if item["type"] == "text"]
    return " · ".join(texts) if texts else "Design"
