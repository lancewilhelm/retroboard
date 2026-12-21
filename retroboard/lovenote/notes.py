"""The note on the panel, the ones before it, and what happens when one is sent, seen, or shown again."""

import json
import os
import re
import threading
import time
import uuid

from retroboard.lovenote.render import NoteError, encode_webp, note_frames

HISTORY = 30
NOTE_ID = re.compile(r"[0-9a-f]{12}")


class Notes:
    """Keeps the state in one JSON file, and each note's picture in the ``pictures`` folder."""

    def __init__(self, folder, tronbyt, clock=time.time):
        self.folder, self.tronbyt, self.clock = folder, tronbyt, clock
        self.pictures = folder / "pictures"
        self.pictures.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._state = self._load()

    def _load(self):
        try:
            state = json.loads((self.folder / "notes.json").read_text())
            if isinstance(state.get("history"), list):
                return {"current": state.get("current"), "history": state["history"]}
        except (OSError, ValueError, AttributeError):
            pass
        return {"current": None, "history": []}

    def _save(self):
        path = self.folder / "notes.json"
        draft = path.with_name(path.name + ".new")
        with open(draft, "w") as file:
            json.dump(self._state, file, indent=2)
            file.flush()
            os.fsync(file.fileno())
        draft.replace(path)

    def picture(self, note_id):
        """The path of a note's picture, or None."""
        if not isinstance(note_id, str) or not NOTE_ID.fullmatch(note_id):
            return None
        path = self.pictures / f"{note_id}.webp"
        return path if path.exists() else None

    def describe(self):
        with self._lock:
            history = [{**note, "picture": self.picture(note["id"]) is not None} for note in self._state["history"]]
            return {"current": self._state["current"], "history": history}

    def send(self, text="", color="#ff80b0", photo=None, fit="fill"):
        """Render a simple note, show it, and keep it on the panel until it is seen."""
        frames, dropped = note_frames(text, color, photo, fit)
        return self.send_frames(frames, text.strip(), bool(photo)), dropped

    def send_frames(self, frames, summary, photo=False):
        """Show finished frames as the new note."""
        webp = encode_webp(frames)
        note_id = uuid.uuid4().hex[:12]
        with self._lock:
            current = self._state["current"]
            previous = current and current.get("installation")
            installation = self.tronbyt.show(webp, previous)
            if current:
                if previous != installation:
                    self.tronbyt.remove(previous)
                if not current.get("again"):
                    self._finish(current, "replaced")
            draft = self.pictures / f"{note_id}.new"
            draft.write_bytes(webp)
            draft.replace(self.pictures / f"{note_id}.webp")
            note = {"id": note_id, "text": summary, "photo": photo, "sent_at": self.clock(),
                    "installation": installation}
            self._state["current"] = note
            self._save()
            return note

    def show_again(self, note_id):
        """Put an earlier note back on the panel until it is closed again. Its history does not change."""
        with self._lock:
            earlier = next((note for note in self._state["history"] if note["id"] == note_id), None)
            path = self.picture(note_id)
            if earlier is None or path is None:
                raise NoteError("That note is no longer kept.")
            current = self._state["current"]
            if current and not current.get("again"):
                raise NoteError("A new note is waiting on the panel. Mark it seen first.")
            previous = current and current.get("installation")
            installation = self.tronbyt.show(path.read_bytes(), previous)
            if previous and previous != installation:
                self.tronbyt.remove(previous)
            again = {key: earlier[key] for key in ("id", "text", "photo", "sent_at")}
            self._state["current"] = {**again, "installation": installation, "again": True}
            earlier["shown_again_at"] = self.clock()
            self._save()
            return self._state["current"]

    def seen(self):
        """Take the current note down and remember when it was seen. Return it, or None."""
        return self._take_down("seen")

    def clear(self):
        """Take the current note down without marking it seen."""
        return self._take_down("taken down")

    def _take_down(self, outcome):
        with self._lock:
            note = self._state["current"]
            if not note:
                return None
            self.tronbyt.remove(note["installation"])
            if not note.get("again"):
                self._finish(note, outcome)
            self._state["current"] = None
            self._save()
        try:
            self.tronbyt.resume()  # The note leaves the panel now, rather than when the panel next moves on.
        except Exception:  # noqa: BLE001 - The note is down either way; the panel catches up by itself.
            pass
        return note

    def _finish(self, note, outcome):
        note.update(outcome=outcome, ended_at=self.clock())
        history = [note, *self._state["history"]]
        self._state["history"] = history[:HISTORY]
        for old in history[HISTORY:]:
            (self.pictures / f"{old['id']}.webp").unlink(missing_ok=True)
