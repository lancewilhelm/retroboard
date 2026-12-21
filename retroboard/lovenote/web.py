"""The pages: one for sending notes and designs, and one for seeing them."""

import gzip
import json
from pathlib import Path
from urllib.parse import quote

from flask import Flask, Response, jsonify, request, send_file

from retroboard.lovenote import design as designs_module
from retroboard.lovenote.render import NoteError, encode_frames, note_frames, webp_frames
from retroboard.lovenote.tronbyt import TronbytError

PAGES = Path(__file__).parent
COLORS = {"#ff80b0", "#ff2850", "#ffffff", "#ffc040", "#40e0ff", "#60ff80", "#b080ff"}
# A page on another site could post a form here. It cannot add this header without the browser asking first.
HEADER = "X-Lovenote"


def create_app(notes, photos, designs):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

    def note_fields():
        text = request.form.get("text", "")
        color = request.form.get("color", "#ff80b0")
        if color not in COLORS:
            raise NoteError("Choose one of the colors.")
        fit = "whole" if request.form.get("fit") == "whole" else "fill"
        upload = request.files.get("photo")
        photo = upload.read() if upload and upload.filename else None
        return {"text": text, "color": color, "photo": photo, "fit": fit}

    def posted_design():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise NoteError("Send the design as JSON.")
        return designs_module.check(body.get("design")), body

    def picture(path):
        if path is None:
            return jsonify(error="That note is no longer kept."), 404
        return send_file(path, mimetype="image/webp", max_age=0)

    def frames_response(frames):
        # Raw frames are mostly dark LEDs, so they shrink to a few percent of their size.
        response = Response(gzip.compress(encode_frames(frames), 6), mimetype="application/octet-stream")
        response.headers["Content-Encoding"] = "gzip"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.before_request
    def refuse_other_sites():
        if request.method in {"POST", "DELETE"} and request.headers.get(HEADER) != "1":
            return jsonify(error="Send notes from the love note page."), 403

    @app.errorhandler(NoteError)
    def explain_note(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(TronbytError)
    def explain_tronbyt(error):
        app.logger.warning("%s", error)
        return jsonify(error=f"The panel did not take it. {error}"), 502

    @app.errorhandler(413)
    def too_big(_error):
        return jsonify(error="That photo is too large. Send one under 20 MB."), 413

    @app.get("/")
    def sender():
        return send_file(PAGES / "send.html", max_age=0)

    @app.get("/<any(editor, led):name>.js")
    def script(name):
        return send_file(PAGES / f"{name}.js", mimetype="text/javascript", max_age=0)

    @app.get("/seen")
    def seen_page():
        return send_file(PAGES / "seen.html", max_age=0)

    @app.get("/api/notes")
    def describe():
        return jsonify(notes.describe())

    @app.get("/api/notes/current.webp")
    def current_picture():
        current = notes.describe()["current"]
        return picture(current and notes.picture(current["id"]))

    @app.get("/api/notes/<note_id>.webp")
    def note_picture(note_id):
        return picture(notes.picture(note_id))

    @app.get("/api/notes/<note_id>.frames")
    def note_frames_for_led(note_id):
        path = notes.picture(note_id)
        if path is None:
            return jsonify(error="That note is no longer kept."), 404
        return frames_response(webp_frames(path.read_bytes()))

    @app.post("/api/notes/<note_id>/again")
    def show_again(note_id):
        return jsonify(note=notes.show_again(note_id))

    @app.post("/api/preview")
    def preview():
        frames, dropped = note_frames(**note_fields())
        response = frames_response(frames)
        response.headers["X-Dropped"] = quote("".join(dropped))
        return response

    @app.post("/api/send")
    def send():
        note, dropped = notes.send(**note_fields())
        return jsonify(note=note, dropped="".join(dropped))

    @app.post("/api/seen")
    def seen():
        return jsonify(note=notes.seen())

    @app.post("/api/clear")
    def clear():
        return jsonify(note=notes.clear())

    @app.get("/api/design/options")
    def design_options():
        return jsonify(designs_module.options())

    @app.post("/api/design/preview")
    def design_preview():
        design, body = posted_design()
        frames, boxes, dropped = designs_module.render(design, photos.read, still=body.get("still") is True)
        response = frames_response(frames)
        response.headers["X-Boxes"] = json.dumps(boxes)
        response.headers["X-Dropped"] = quote("".join(dropped))
        return response

    @app.post("/api/design/send")
    def design_send():
        design, _ = posted_design()
        frames, _, dropped = designs_module.render(design, photos.read)
        has_photo = any(item["type"] == "photo" for item in design["items"])
        note = notes.send_frames(frames, designs_module.summary(design), has_photo)
        return jsonify(note=note, dropped="".join(dropped))

    @app.post("/api/photos")
    def add_photo():
        upload = request.files.get("photo")
        if not upload or not upload.filename:
            raise NoteError("Choose a photo first.")
        return jsonify(photos.add(upload.read()))

    @app.get("/api/photos/<photo_id>")
    def photo(photo_id):
        path = photos.path(photo_id)
        if path is None:
            return jsonify(error="That photo is no longer kept."), 404
        return send_file(path, mimetype="image/jpeg", max_age=86400)

    @app.get("/api/designs")
    def list_designs():
        return jsonify(designs.list())

    @app.post("/api/designs")
    def save_design():
        body = request.get_json(silent=True) or {}
        return jsonify(designs.save(body.get("name"), body.get("design"))), 201

    @app.delete("/api/designs/<design_id>")
    def delete_design(design_id):
        designs.delete(design_id)
        return "", 204

    return app
