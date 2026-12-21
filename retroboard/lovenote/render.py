"""Turn a message or a photo into frames for the 64x32 panel."""

import io
import struct
import unicodedata

from PIL import Image, ImageEnhance, ImageOps, ImageSequence

from retroboard.canvas import Canvas
from retroboard.fonts import load_font, text_width

WIDTH, HEIGHT = 64, 32
HEART = "♥"
HEART_COLOR = "#ff2850"
LONGEST_MESSAGE = 280
# From the largest font to the smallest. A short message gets big letters.
FONTS = ["7x13", "6x10", "5x7", "4x6"]
SCROLL_FONT = "5x7"
SCROLL_STEP_MS = 90
PAUSE_MS = 2500
STILL_MS = 6000

# Emoji that the panel fonts cannot draw, shown as a font character instead.
REPLACEMENTS = {
    **dict.fromkeys("❤♡💕💖💗💘💓💞💝💜💙💚💛🧡🤍🖤😍😘🥰😻💋", HEART),
    **dict.fromkeys("😊🙂☺😀😃😄😁", "☺"),
    "⭐": "★",
    "🌟": "★",
    "\u2028": "\n",
}
INVISIBLE = {"\ufe0f", "\ufe0e", "\u200d"}


class NoteError(ValueError):
    """A note that cannot be shown, with a reason for the sender."""


def clean_text(text, font):
    """Return the text with emoji replaced, and the characters that had to be left out."""
    glyphs = load_font(font).glyphs
    kept, dropped = [], []
    for char in unicodedata.normalize("NFC", text.replace("\r\n", "\n")):
        char = REPLACEMENTS.get(char, char)
        if char in INVISIBLE or 0x1F3FB <= ord(char) <= 0x1F3FF:  # Joiners and skin tones.
            continue
        if char == "\n" or ord(char) in glyphs:
            kept.append(char)
        elif char == "★":
            kept.append("*")
        elif not char.isspace():
            dropped.append(char)
        else:
            kept.append(" ")
    return "".join(kept), dropped


def wrap(text, font, width=WIDTH):
    """Split the text into lines that fit, breaking a word only when it is longer than a line."""
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}" if line else word
            if text_width(candidate, font) <= width:
                line = candidate
                continue
            if line:
                lines.append(line)
            while text_width(word, font) > width:
                cut = max(1, next(i for i in range(len(word), 0, -1) if text_width(word[:i], font) <= width))
                lines.append(word[:cut])
                word = word[cut:]
            line = word
        lines.append(line)
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    return lines


def line_pitch(font):
    """Rows from one line's capital top to the next: capitals, descenders, and one empty row."""
    loaded = load_font(font)
    descent = 0
    for char in "gjpqy":
        mask, _, above, _ = loaded.glyph(char)
        if mask:
            descent = max(descent, mask.height - above)
    return loaded.cap_height + descent + 1


def draw_lines(canvas, lines, font, top, color):
    pitch = line_pitch(font)
    for number, line in enumerate(lines):
        y = top + number * pitch
        if -pitch < y < canvas.height:
            draw_line(canvas, line, font, y, color)


def draw_line(canvas, line, font, y, color):
    """Draw one centered line, with hearts in red whatever the text color is."""
    x = (canvas.width - text_width(line, font)) // 2
    run = ""
    for char in line + "\0":
        if char != HEART and char != "\0":
            run += char
            continue
        if run:
            canvas.text(run, x, y, color, font)
            x += text_width(run, font) + 1
            run = ""
        if char == HEART:
            canvas.text(HEART, x, y, HEART_COLOR, font)
            x += text_width(HEART, font) + 1


def text_frames(text, color="#ff80b0"):
    """Return (frames, characters left out). A message that does not fit scrolls up."""
    if not text.strip():
        raise NoteError("Write a message first.")
    if len(text) > LONGEST_MESSAGE:
        raise NoteError(f"Keep the message under {LONGEST_MESSAGE} characters.")
    for font in FONTS:
        cleaned, dropped = clean_text(text, font)
        lines = wrap(cleaned, font)
        if not lines:
            raise NoteError("None of these characters can be shown on the panel.")
        pitch = line_pitch(font)
        height = len(lines) * pitch - 1
        if height <= HEIGHT:
            canvas = Canvas(WIDTH, HEIGHT)
            draw_lines(canvas, lines, font, (HEIGHT - height + 1) // 2, color)
            return [(canvas.bitmap, STILL_MS)], dropped
    cleaned, dropped = clean_text(text, SCROLL_FONT)
    lines = wrap(cleaned, SCROLL_FONT)
    height = len(lines) * line_pitch(SCROLL_FONT) - 1
    frames = []
    travel = height - HEIGHT + 2
    for offset in range(0, travel + 1):
        canvas = Canvas(WIDTH, HEIGHT)
        draw_lines(canvas, lines, SCROLL_FONT, 1 - offset, color)
        pause = offset in (0, travel)
        frames.append((canvas.bitmap, PAUSE_MS if pause else SCROLL_STEP_MS))
    return frames, dropped


def photo_frame(data, fit="fill"):
    """Return the photo as one 64x32 frame. ``fill`` crops to the panel, ``whole`` keeps everything."""
    try:
        photo = Image.open(io.BytesIO(data))
        photo.load()
    except Exception as error:
        raise NoteError("That file is not a photo that can be read. Try a JPEG or PNG.") from error
    photo = ImageOps.exif_transpose(photo).convert("RGB")
    if fit == "whole":
        photo = ImageOps.contain(photo, (WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        framed = Image.new("RGB", (WIDTH, HEIGHT))
        framed.paste(photo, ((WIDTH - photo.width) // 2, (HEIGHT - photo.height) // 2))
        photo = framed
    else:
        photo = ImageOps.fit(photo, (WIDTH, HEIGHT), Image.Resampling.LANCZOS, centering=(0.5, 0.4))
    # LEDs wash out soft colors, so give them a little more punch.
    photo = ImageEnhance.Color(photo).enhance(1.3)
    return ImageEnhance.Contrast(photo).enhance(1.1)


def note_frames(text="", color="#ff80b0", photo=None, fit="fill"):
    """Frames for a note with a message, a photo, or both (the photo first, then the message)."""
    frames, dropped = [], []
    if photo:
        frames.append((photo_frame(photo, fit), STILL_MS))
    if text.strip() or not photo:
        message, dropped = text_frames(text, color)
        frames += message
    return frames, dropped


def encode_webp(frames):
    first, *rest = [image for image, _ in frames]
    out = io.BytesIO()
    first.save(
        out,
        "WEBP",
        lossless=True,
        save_all=bool(rest),
        append_images=rest,
        duration=[ms for _, ms in frames] if rest else frames[0][1],
        loop=0,
    )
    return out.getvalue()


def encode_frames(frames):
    """Frames for the LED drawing in the browser: "LED1", count, width, height, durations, then RGB bytes."""
    width, height = frames[0][0].size
    header = b"LED1" + struct.pack(">HHH", len(frames), width, height)
    durations = struct.pack(f">{len(frames)}H", *(min(65535, max(1, int(ms))) for _, ms in frames))
    return header + durations + b"".join(image.convert("RGB").tobytes() for image, _ in frames)


def webp_frames(data):
    """Read a picture that encode_webp wrote back into frames."""
    picture = Image.open(io.BytesIO(data))
    frames = []
    for frame in ImageSequence.Iterator(picture):
        frames.append((frame.convert("RGB"), frame.info.get("duration") or STILL_MS))
    return frames
