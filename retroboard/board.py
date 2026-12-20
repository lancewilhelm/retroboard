"""Runs the apps. Every output, the panel and the browser alike, reads the frames that this makes."""

import logging
import struct
import threading
import time

from retroboard.canvas import Canvas
from retroboard.library import explain
from retroboard.settings import SettingError, track_reads
from retroboard.state import State, is_brightness, is_rotation_item

log = logging.getLogger(__name__)

# Before the RGB bytes of each frame: the brightness, and a number that grows when describe() changes.
HEADER = struct.Struct(">BI")
RETRY_SECONDS = 60


class UnknownApp(LookupError):
    pass


class Slot:
    """One loaded app with its data and its problems."""

    def __init__(self, app_id, app_class, path, saved, on_change):
        self.id, self.app, self.path, self.on_change = app_id, app_class(), path, on_change
        self.error = None  # Why draw() failed. Cleared when the app appears again or its settings change.
        self.fetch_error = None
        self.needs_start = True
        self._lock = threading.Lock()
        self._fetching = False
        self._next_fetch = 0
        self._fetch_uses = set()  # The settings that the last fetch() read.
        for name, value in saved.items():
            try:
                self.app.configure({name: value})
            except SettingError as error:
                log.warning("Ignoring the saved '%s' of %s: %s", name, app_id, error)

    def configure(self, changes):
        with self._lock:
            changed = self.app.configure(changes)
            if changed:
                self.error, self.needs_start = None, self.needs_start or self.error is not None
            if changed & self._fetch_uses:
                # The old data would appear under the new setting, such as one city's weather for another.
                self.app.data, self.fetch_error, self._next_fetch = None, None, 0

    def fetch_if_due(self, now):
        with self._lock:
            if self.app.refresh is None or self._fetching or now < self._next_fetch:
                return
            self._fetching = True
        threading.Thread(target=self._fetch, name=f"fetch-{self.id}", daemon=True).start()

    def _fetch(self):
        values, data, problem = self.app.values, None, None
        with track_reads() as used:
            try:
                data = self.app.fetch()
            except Exception as error:
                problem = str(error) if isinstance(error, OSError) else explain(error, self.path)
                log.warning("%s cannot get its data: %s", self.id, problem)
        with self._lock:
            self._fetching, self._fetch_uses = False, used
            if any(values[name] != self.app.values[name] for name in used):
                self._next_fetch = 0  # A setting changed on the way, so this result is for the old one.
                return
            wait = self.app.refresh if problem is None else min(self.app.refresh, RETRY_SECONDS)
            self._next_fetch = time.monotonic() + wait
            changed, self.fetch_error = problem != self.fetch_error, problem
            if problem is None:
                self.app.data = data
        if changed:
            self.on_change()

    def draw(self, canvas, t):
        """Draw the app, or a notice when it cannot draw. An app's error never leaves this method."""
        app = self.app
        if self.error is None:
            try:
                if self.needs_start:
                    self.needs_start = False
                    app.start()
                if app.refresh is None or app.data is not None:
                    app.draw(canvas, t)
                    return
            except Exception as error:
                self.error = explain(error, self.path)
                log.warning("%s cannot draw: %s", self.id, self.error)
                self.on_change()
                canvas.fill("#000000")
        name = self.id.replace("_", " ").upper()
        notice = "APP ERROR" if self.error else "NO DATA" if self.fetch_error else "LOADING"
        canvas.scroll(name, t, 8, "#969696")
        canvas.text(notice, None, 18, "#ff5040" if self.error else "#969696")


class Board:
    def __init__(self, library, state_path, width=64, height=32):
        self.width, self.height = width, height
        self._library, self._state_path = library, state_path
        self._state = State.load(state_path)
        self._lock = threading.RLock()  # Guards the state and the slots. Never held while an app draws.
        self._wake = threading.Event()
        self._slots = {}
        self._showing = None  # (slot, position in the rotation)
        self._shown_at = 0.0
        self._frame_ready = threading.Condition()
        self._revision = 1
        self._pixels = bytes(width * height * 3)
        self._packet = None
        self.reload()  # Also makes the first packet.

    # What the user can do

    def show(self, app_id):
        with self._lock:
            self._slot(app_id)
            self._state.mode, self._state.app = "app", app_id
            self._showing = None  # Start again, also when it is already on the board.
            self._commit()

    def turn_off(self):
        with self._lock:
            self._state.mode = "off"
            self._commit()

    def rotate(self):
        with self._lock:
            if not self._playable():
                raise ValueError("Add an app to the rotation first.")
            self._state.mode, self._showing = "rotation", None
            self._commit()

    def set_rotation(self, items):
        with self._lock:
            if not isinstance(items, list) or not all(map(is_rotation_item, items)):
                raise ValueError("Each app in the rotation needs a time from 3 to 3600 seconds.")
            self._state.rotation = items
            self._commit()

    def set_brightness(self, value):
        with self._lock:
            if not is_brightness(value):
                raise ValueError("Brightness must be a whole number from 1 to 100.")
            self._state.brightness = value
            self._commit()

    def configure(self, app_id, changes):
        with self._lock:
            slot = self._slot(app_id)
            slot.configure(changes)
            self._state.settings[app_id] = slot.app.values
            self._commit()

    def describe(self):
        """Everything that the web page shows, apart from the frames."""
        with self._lock:
            slot = self._showing and self._showing[0]
            return {
                "width": self.width, "height": self.height, "mode": self._state.mode,
                "brightness": self._state.brightness, "rotation": self._state.rotation,
                "showing": slot and slot.id,
                "apps": [self._describe_app(slot) for slot in sorted(self._slots.values(), key=self._title)],
                "broken": [{"id": app_id, "error": error} for app_id, error in self._library.errors.items()],
            }

    @staticmethod
    def _title(slot):
        return slot.app.title or slot.id.replace("_", " ").capitalize()

    def _describe_app(self, slot):
        settings = slot.app.settings()
        return {
            "id": slot.id, "title": self._title(slot),
            "description": (type(slot.app).__doc__ or "").strip().split("\n")[0],
            "built_in": self._library.is_built_in(slot.id),
            "error": slot.error or slot.fetch_error,
            "settings": [setting.describe() | {"value": slot.app.values[name]} for name, setting in settings.items()],
        }

    def reload(self):
        """Load app files that are new or changed."""
        with self._lock:
            if not self._library.scan():
                return
            classes = self._library.classes
            for app_id in self._slots.keys() - classes.keys():
                del self._slots[app_id]
            for app_id, app_class in classes.items():
                if app_id not in self._slots or type(self._slots[app_id].app) is not app_class:
                    saved = self._state.settings.get(app_id, {})
                    self._slots[app_id] = Slot(app_id, app_class, self._library.path(app_id), saved, self._changed)
            self._changed()

    # The frames

    def run(self, stop):
        """Draw until ``stop`` is set."""
        while not stop.is_set():
            started = time.monotonic()
            seconds = self.step(started)
            self._wake.wait(max(0.001, started + seconds - time.monotonic()))
            self._wake.clear()

    def step(self, now):
        """Draw the frame for the time ``now``. Return the seconds until the next one."""
        with self._lock:
            slot = self._choose(now)
            t = now - self._shown_at
            for app_id in self._active():
                self._slots[app_id].fetch_if_due(now)
        canvas = Canvas(self.width, self.height)
        if slot:
            slot.draw(canvas, t)
        with self._frame_ready:
            self._pixels = canvas.bitmap.tobytes()
            self._pack()
        return 1 / min(60, max(1, slot.app.fps)) if slot else 1

    def frames(self, keep_alive=5):
        """Yield each new frame, and repeat the last one when nothing changes.

        A slow reader skips frames instead of falling behind.
        """
        packet = None
        while True:
            with self._frame_ready:
                self._frame_ready.wait_for(lambda last=packet: self._packet is not last, keep_alive)
                packet = self._packet
            yield packet

    def _playable(self):
        return [item for item in self._state.rotation if item["app"] in self._slots]

    def _active(self):
        """The apps that need fresh data. In a rotation, that includes the ones that come next."""
        if self._state.mode == "rotation":
            return {item["app"] for item in self._playable()}
        return {self._state.app} & self._slots.keys() if self._state.mode == "app" else set()

    def _choose(self, now):
        """Return the slot to draw, after moving the rotation on if its time is over."""
        position, slot = None, None
        if self._state.mode == "app":
            slot = self._slots.get(self._state.app)
        elif self._state.mode == "rotation" and (items := self._playable()):
            position = min(self._showing[1] or 0, len(items) - 1) if self._showing else 0
            if self._showing and len(items) > 1 and now - self._shown_at >= items[position]["seconds"]:
                position = (position + 1) % len(items)
            slot = self._slots[items[position]["app"]]
        showing = slot and (slot, position)
        if showing != self._showing:
            self._showing, self._shown_at = showing, now
            if slot:
                slot.error, slot.needs_start = None, True
            self._changed()
        return slot

    def _slot(self, app_id):
        if app_id not in self._slots:
            raise UnknownApp(f"There is no app called '{app_id}'.")
        return self._slots[app_id]

    def _commit(self):
        self._state.save(self._state_path)
        self._changed()
        self._wake.set()

    def _changed(self):
        """Tell the web page to read describe() again."""
        with self._frame_ready:
            self._revision += 1
            self._pack()

    def _pack(self):
        packet = HEADER.pack(self._state.brightness, self._revision) + self._pixels
        if packet != self._packet:
            self._packet = packet
            self._frame_ready.notify_all()
