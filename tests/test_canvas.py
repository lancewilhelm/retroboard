import pytest
from PIL import Image

from retroboard import FONTS, Canvas


def lit(canvas):
    return canvas.bitmap.getbbox()


def test_text_starts_at_x_and_its_capitals_at_y():
    canvas = Canvas()
    canvas.text("H", 10, 5, font="5x7")
    left, top, _, bottom = lit(canvas)
    assert (left, top, bottom) == (10, 5, 11)


def test_every_font_draws_capitals_from_the_given_row():
    for font in FONTS:
        canvas = Canvas(64, 40)
        canvas.text("H", 5, 3, font=font)
        assert lit(canvas)[1] == 3, font


def test_text_without_a_position_is_centered():
    canvas = Canvas()
    canvas.text("HHHH", font="tom-thumb")
    left, top, right, bottom = lit(canvas)
    assert abs(left - (64 - right)) <= 1 and abs(top - (32 - bottom)) <= 1


def test_right_aligned_text_ends_before_x():
    canvas = Canvas()
    canvas.text("H", 64, 0, font="tom-thumb", align="right")
    assert lit(canvas)[2] == 64


def test_drawing_outside_of_the_board_is_ignored():
    canvas = Canvas()
    canvas.text("HELLO", -100, -100)
    canvas.text("HELLO", 200, 200)
    canvas.pixel(-1, 99)
    canvas.image(Image.new("RGB", (4, 4), "red"), 63, 31)
    assert lit(canvas) == (63, 31, 64, 32)


def test_a_character_that_the_font_lacks_becomes_a_question_mark():
    expected, actual = Canvas(), Canvas()
    expected.text("?")
    actual.text("\U0001f600")
    assert actual.bitmap.tobytes() == expected.bitmap.tobytes()


def test_scroll_moves_only_text_that_does_not_fit():
    def at(text, t):
        canvas = Canvas()
        canvas.scroll(text, t)
        return canvas.bitmap.tobytes()

    assert at("Hi", 0) == at("Hi", 5)
    assert at("A text that is too long for the board", 1) != at("A text that is too long for the board", 2)


def test_a_wrong_color_or_font_is_explained():
    with pytest.raises(ValueError, match="is not a color"):
        Canvas().pixel(0, 0, "red")
    with pytest.raises(ValueError, match="no font called"):
        Canvas().text("Hi", font="comic")
