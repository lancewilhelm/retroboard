from retroboard.library import Library

GOOD = "class Good(App):\n    fps = 5\n    def draw(self, canvas, t): pass\n"


def load(folder):
    library = Library(folder)
    library.scan()
    return library


def test_the_built_in_apps_load():
    library = load(None)
    assert {"clock", "message", "stars", "ticker", "weather"} <= library.classes.keys()
    assert library.errors == {}


def test_a_file_or_a_folder_becomes_an_app(apps):
    apps("one", GOOD)
    (apps.folder / "two").mkdir()
    (apps.folder / "two" / "parts.py").write_text("FPS = 7\n")
    (apps.folder / "two" / "__init__.py").write_text(
        "from retroboard import App\nfrom .parts import FPS\nclass Two(App):\n    fps = FPS\n")
    library = load(apps.folder)
    assert library.classes["one"].fps == 5 and library.classes["two"].fps == 7


def test_a_broken_file_is_reported_and_the_others_still_load(apps):
    apps("good", GOOD)
    apps("syntax", "class Bad(App:\n")
    apps("name_error", "x = 1\ny = missing\n")
    apps("empty", "")
    apps("exits", "raise SystemExit\n")
    apps("Bad-Name", GOOD)
    library = load(apps.folder)
    assert "good" in library.classes
    assert "line 2" in library.errors["syntax"]
    assert "missing" in library.errors["name_error"] and "(line 3)" in library.errors["name_error"]
    assert "one App class" in library.errors["empty"]
    assert library.errors.keys() == {"syntax", "name_error", "empty", "exits", "Bad-Name"}


def test_a_saved_file_is_loaded_again_and_a_mistake_keeps_the_last_version(apps):
    apps("mine", GOOD)
    library = load(apps.folder)
    assert not library.scan()
    apps("mine", GOOD.replace("5", "6"))  # The same size, right after the first version.
    assert library.scan() and library.classes["mine"].fps == 6
    apps("mine", "class Good(App:\n")
    assert library.scan() and library.classes["mine"].fps == 6 and "mine" in library.errors
    (apps.folder / "mine.py").unlink()
    assert library.scan() and "mine" not in library.classes and library.errors == {}


def test_your_app_replaces_a_built_in_app_until_you_delete_it(apps):
    apps("clock", GOOD)
    library = load(apps.folder)
    assert library.classes["clock"].fps == 5 and not library.is_built_in("clock")
    (apps.folder / "clock.py").unlink()
    library.scan()
    assert library.is_built_in("clock")
