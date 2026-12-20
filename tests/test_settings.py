import pytest

from retroboard import App, Choice, Color, Number, Text, Toggle
from retroboard.settings import SettingError


class Example(App):
    text = Text("Hi", max_length=5)
    size = Number(3, min=1, max=10)
    speed = Number(0.5, min=0, max=1, step=0.1)
    on = Toggle(True)
    side = Choice("left", ["left", "right"])
    color = Color("#FF0000")


@pytest.mark.parametrize(("name", "value"), [
    ("text", "too long"), ("text", 5), ("size", 0), ("size", 2.5), ("size", True), ("size", "3"),
    ("speed", float("nan")), ("on", 1), ("side", "up"), ("color", "red"), ("color", [255, 0, 0]), ("other", 1),
])
def test_invalid_values_are_refused_and_change_nothing(name, value):
    app = Example()
    before = dict(app.values)
    with pytest.raises(SettingError) as error:
        app.configure({"text": "ok", name: value})
    assert error.value.setting == name
    assert app.values == before


def test_an_app_reads_its_settings_as_attributes():
    app = Example(text="Yo", size=4)
    assert (app.text, app.size, app.speed, app.color) == ("Yo", 4, 0.5, "#ff0000")


def test_configure_names_only_what_changed():
    assert Example().configure({"size": 3, "text": "Yo"}) == {"text"}


def test_apps_do_not_share_values():
    first, second = Example(), Example()
    first.configure({"size": 9})
    assert second.size == 3


def test_a_setting_cannot_replace_a_part_of_the_app_class():
    with pytest.raises(TypeError, match="reserved"):
        type("Broken", (App,), {"title": Text("x")})
