"""The settings that an app declares. Each one validates its value and describes its form field."""

import math
import re
import threading
from contextlib import contextmanager

_tracking = threading.local()


class SettingError(ValueError):
    """A value that a setting cannot accept. The message is shown to the user."""

    def __init__(self, message, setting=None):
        super().__init__(message)
        self.setting = setting


@contextmanager
def track_reads():
    """Collect the names of the settings that this thread reads."""
    _tracking.names = set()
    try:
        yield _tracking.names
    finally:
        _tracking.names = None


class Setting:
    kind = ""

    def __init__(self, default, label=None, help=None):
        self.default = self.parse(default)
        self.label = label
        self.help = help

    def __set_name__(self, owner, name):
        self.name = name
        self.label = self.label or name.replace("_", " ").capitalize()

    def __get__(self, app, owner=None):
        if app is None:
            return self
        names = getattr(_tracking, "names", None)
        if names is not None:
            names.add(self.name)
        return app.values[self.name]

    def __set__(self, app, value):
        raise AttributeError(f"'{self.name}' is a setting, so only the user can change it")

    def parse(self, value):
        """Return the accepted form of a value, or raise SettingError."""
        raise NotImplementedError

    def describe(self):
        return {"name": self.name, "kind": self.kind, "label": self.label, "help": self.help,
                "default": self.default}


class Text(Setting):
    kind = "text"

    def __init__(self, default="", max_length=200, **options):
        self.max_length = max_length
        super().__init__(default, **options)

    def parse(self, value):
        if not isinstance(value, str):
            raise SettingError("Enter some text.")
        if len(value) > self.max_length:
            raise SettingError(f"Use at most {self.max_length} characters.")
        return value

    def describe(self):
        return super().describe() | {"max_length": self.max_length}


class Number(Setting):
    """A whole number, unless the default or the step has decimals."""

    kind = "number"

    def __init__(self, default, min, max, step=1, unit=None, **options):
        self.min, self.max, self.step, self.unit = min, max, step, unit
        self.whole = isinstance(default, int) and isinstance(step, int)
        super().__init__(default, **options)

    def parse(self, value):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise SettingError("Enter a number.")
        if not self.min <= value <= self.max:
            raise SettingError(f"Enter a number from {self.min} to {self.max}.")
        if self.whole:
            if value != int(value):
                raise SettingError("Enter a whole number.")
            return int(value)
        return float(value)

    def describe(self):
        return super().describe() | {"min": self.min, "max": self.max, "step": self.step, "unit": self.unit}


class Toggle(Setting):
    kind = "toggle"

    def parse(self, value):
        if not isinstance(value, bool):
            raise SettingError("Choose on or off.")
        return value


class Choice(Setting):
    """One of several options: a list of values, or a dict from each value to its label."""

    kind = "choice"

    def __init__(self, default, options, **rest):
        self.options = options if isinstance(options, dict) else {option: option for option in options}
        super().__init__(default, **rest)

    def parse(self, value):
        if not isinstance(value, str) or value not in self.options:
            raise SettingError("Choose one of: " + ", ".join(self.options.values()) + ".")
        return value

    def describe(self):
        options = [{"value": value, "label": label} for value, label in self.options.items()]
        return super().describe() | {"options": options}


class Color(Setting):
    """A color such as "#ff8800", which every drawing method accepts."""

    kind = "color"

    def parse(self, value):
        if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            raise SettingError("Enter a color such as #ff8800.")
        return value.lower()
