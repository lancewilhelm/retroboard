"""The base class of every app."""

from retroboard.settings import Setting, SettingError


class App:
    """Something that the board can show. The first line of the docstring is its description.

    Declare settings as class attributes, and draw one frame at a time in ``draw``. The board handles the
    timing, the form for the settings, errors, and sending the frame to the panel and the browser.
    """

    title = None  # The name in the web page. Without one, it comes from the file name.
    fps = 10  # How often draw() is called each second, at most 60.
    refresh = None  # Seconds between two calls of fetch(). None means that the app needs no data.
    data = None  # The last result of fetch().
    values = {}  # The current value of each setting, by name.

    def start(self):
        """Prepare state. Called each time that the app appears on the board."""

    def draw(self, canvas, t):
        """Draw one frame on an empty canvas, ``t`` seconds after the app appeared."""
        raise NotImplementedError

    def fetch(self):
        """Return new data, which becomes ``self.data``. Runs in the background, so it may be slow.

        The board shows "Loading" until the first result, and draws the last result while a later call fails.
        """
        raise NotImplementedError

    def __init_subclass__(cls, **options):
        super().__init_subclass__(**options)
        for name, value in vars(cls).items():
            if isinstance(value, Setting) and hasattr(App, name):
                raise TypeError(f"'{name}' is reserved, so a setting needs another name")

    def __init__(self, **values):
        self.values = {name: setting.default for name, setting in self.settings().items()}
        self.configure(values)

    @classmethod
    def settings(cls):
        return {name: value for base in reversed(cls.__mro__) for name, value in vars(base).items()
                if isinstance(value, Setting)}

    def configure(self, changes):
        """Accept all of the changes or none of them. Return the names of the settings that changed."""
        settings, accepted = self.settings(), {}
        for name, value in changes.items():
            if name not in settings:
                raise SettingError(f"There is no setting called '{name}'.", name)
            try:
                accepted[name] = settings[name].parse(value)
            except SettingError as error:
                raise SettingError(str(error), name) from None
        before = self.values
        # Replaced, never edited, so that a frame or a fetch in progress can keep the old values.
        self.values = before | accepted
        return {name for name in accepted if before[name] != accepted[name]}
