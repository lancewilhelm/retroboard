"""Photos uploaded for designs, and designs saved to use again."""

import hashlib
import io
import json
import os
import threading
import time
import uuid

from PIL import Image, ImageOps

from retroboard.lovenote.design import PHOTO_ID, check
from retroboard.lovenote.render import NoteError

LARGEST_PHOTO = 512  # Pixels on the long side. The panel shows at most 64, so more only takes space.
MOST_DESIGNS = 50


def _write(path, data):
    draft = path.with_name(path.name + ".new")
    with open(draft, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    draft.replace(path)


class Photos:
    def __init__(self, folder):
        self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)

    def add(self, data):
        """Keep a smaller copy of the photo and return its ID."""
        try:
            photo = Image.open(io.BytesIO(data))
            photo.load()
        except Exception as error:
            raise NoteError("That file is not a photo that can be read. Try a JPEG or PNG.") from error
        photo = ImageOps.exif_transpose(photo).convert("RGB")
        photo.thumbnail((LARGEST_PHOTO, LARGEST_PHOTO), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        photo.save(out, "JPEG", quality=90)
        data = out.getvalue()
        photo_id = hashlib.sha256(data).hexdigest()[:24]
        path = self.folder / f"{photo_id}.jpg"
        if not path.exists():
            _write(path, data)
        return {"id": photo_id, "width": photo.width, "height": photo.height}

    def path(self, photo_id):
        if not isinstance(photo_id, str) or not PHOTO_ID.fullmatch(photo_id):
            return None
        path = self.folder / f"{photo_id}.jpg"
        return path if path.exists() else None

    def read(self, photo_id):
        path = self.path(photo_id)
        return path.read_bytes() if path else None


class Designs:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = path, clock
        self._lock = threading.Lock()

    def _load(self):
        try:
            designs = json.loads(self.path.read_text())
            return designs if isinstance(designs, list) else []
        except (OSError, ValueError):
            return []

    def list(self):
        with self._lock:
            return self._load()

    def save(self, name, design):
        """Keep a design under a name. A design with the same name is replaced."""
        if not isinstance(name, str) or not name.strip() or len(name) > 60:
            raise NoteError("Give the design a name of up to 60 characters.")
        name = name.strip()
        design = check(design)
        with self._lock:
            designs = [kept for kept in self._load() if kept["name"].lower() != name.lower()]
            if len(designs) >= MOST_DESIGNS:
                raise NoteError(f"At most {MOST_DESIGNS} designs can be kept. Delete one first.")
            kept = {"id": uuid.uuid4().hex[:12], "name": name, "saved_at": self.clock(), "design": design}
            designs.insert(0, kept)
            _write(self.path, json.dumps(designs, indent=2).encode())
            return kept

    def delete(self, design_id):
        with self._lock:
            designs = self._load()
            remaining = [kept for kept in designs if kept["id"] != design_id]
            if len(remaining) == len(designs):
                raise NoteError("That design is not kept.")
            _write(self.path, json.dumps(remaining, indent=2).encode())
