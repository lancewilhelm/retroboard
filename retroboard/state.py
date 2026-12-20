"""What the board remembers when it restarts."""

import json
import logging
import os
from dataclasses import asdict, dataclass, field

log = logging.getLogger(__name__)

MODES = ("off", "app", "rotation")


@dataclass
class State:
    mode: str = "app"
    app: str = "clock"  # What mode "app" shows.
    rotation: list = field(default_factory=lambda: [  # [{"app": id, "seconds": number}]
        {"app": "clock", "seconds": 15}, {"app": "weather", "seconds": 15}])
    brightness: int = 25
    settings: dict = field(default_factory=dict)  # {app id: {setting: value}}

    def save(self, path):
        """Replace the file in one step, so that a power cut cannot leave half of it."""
        path.parent.mkdir(parents=True, exist_ok=True)
        draft = path.with_name(path.name + ".new")
        with open(draft, "w") as file:
            json.dump(asdict(self), file, indent=2)
            file.flush()
            os.fsync(file.fileno())
        draft.replace(path)

    @classmethod
    def load(cls, path):
        """Read what is usable. Anything invalid becomes its default, so that the board always starts."""
        state = cls()
        try:
            saved = json.loads(path.read_text())
        except FileNotFoundError:
            return state
        except (OSError, ValueError) as error:
            log.warning("Starting with default settings, because %s cannot be read: %s", path, error)
            return state
        checks = {
            "mode": lambda value: value in MODES,
            "app": lambda value: isinstance(value, str),
            "brightness": is_brightness,
            "rotation": lambda value: isinstance(value, list) and all(map(is_rotation_item, value)),
            "settings": lambda value: isinstance(value, dict) and all(isinstance(v, dict) for v in value.values()),
        }
        for name, is_valid in checks.items():
            if not isinstance(saved, dict) or name not in saved or not is_valid(saved[name]):
                log.warning("Using the default for '%s' from %s", name, path)
            else:
                setattr(state, name, saved[name])
        return state


def is_brightness(value):
    return type(value) is int and 1 <= value <= 100


def is_rotation_item(item):
    return (isinstance(item, dict) and item.keys() == {"app", "seconds"} and isinstance(item["app"], str)
            and type(item["seconds"]) is int and 3 <= item["seconds"] <= 3600)
