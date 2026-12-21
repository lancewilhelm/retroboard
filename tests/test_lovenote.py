import io

import pytest
from PIL import Image

from retroboard.lovenote.design import check, render
from retroboard.lovenote.keep import Designs, Photos
from retroboard.lovenote.notes import Notes
from retroboard.lovenote.render import HEIGHT, WIDTH, NoteError, encode_webp, note_frames, text_frames
from retroboard.lovenote.web import create_app

HEADERS = {"X-Lovenote": "1"}


class FakeTronbyt:
    """Behaves like the Tronbyt API that a note uses: one pushed installation, replaced on each push."""

    def __init__(self):
        self.installations, self.pinned, self.next_id, self.fail, self.resumed = {}, set(), 100, False, 0

    def resume(self):
        self.resumed += 1

    def show(self, webp, previous=None):
        if self.fail:
            from retroboard.lovenote.tronbyt import TronbytError

            raise TronbytError("Tronbyt cannot be reached: connection refused")
        if not self.installations:
            self.next_id += 1
            self.installations[str(self.next_id)] = webp
        installation = next(iter(self.installations))
        self.installations[installation] = webp
        self.pinned.add(installation)
        return installation

    def remove(self, installation):
        self.installations.pop(installation, None)
        self.pinned.discard(installation)


def photo_bytes(size=(400, 300), color=(200, 40, 90)):
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, "JPEG")
    return out.getvalue()


def lit(image):
    return sum(count for count, color in image.getcolors(WIDTH * HEIGHT) if any(color))


def test_a_short_message_uses_big_letters_and_fits():
    (image, _), *more = text_frames("I love you")[0]
    assert not more and image.size == (WIDTH, HEIGHT) and lit(image) > 60


def test_a_long_message_scrolls_and_pauses_at_both_ends():
    frames, _ = text_frames("This is a much longer note that will never fit on such a small panel at once. " * 2)
    assert len(frames) > 10
    assert frames[0][1] == frames[-1][1] > frames[1][1]


def test_hearts_are_drawn_red_and_unknown_emoji_are_reported():
    frames, dropped = text_frames("hi ❤️ 🐙")
    image = frames[0][0]
    assert (255, 40, 80) in {color for _, color in image.getcolors(WIDTH * HEIGHT)}
    assert dropped == ["🐙"]


@pytest.mark.parametrize("text", ["", "   ", "x" * 281, "🐙🐙"])
def test_messages_that_cannot_be_shown_are_explained(text):
    with pytest.raises(NoteError):
        text_frames(text)


def test_a_photo_with_a_message_shows_the_photo_first():
    frames, _ = note_frames("Look!", photo=photo_bytes((300, 900)))
    assert len(frames) == 2 and frames[0][0].getpixel((32, 16))[0] > 150


def test_a_whole_photo_keeps_black_bars():
    (image, _), = note_frames(photo=photo_bytes((300, 300)), fit="whole")[0]
    assert image.getpixel((0, 16)) == (0, 0, 0) and image.getpixel((32, 16)) != (0, 0, 0)


def test_a_file_that_is_not_a_photo_is_explained():
    with pytest.raises(NoteError, match="not a photo"):
        note_frames(photo=b"not an image")


def test_animated_notes_encode_as_animated_webp():
    frames, _ = text_frames("A long note that has to scroll because it is far too long to fit on the panel. " * 2)
    image = Image.open(io.BytesIO(encode_webp(frames)))
    assert image.format == "WEBP" and image.n_frames == len(frames)


@pytest.fixture
def setup(tmp_path):
    tronbyt = FakeTronbyt()
    clock = iter(range(1000, 2000, 10))
    notes = Notes(tmp_path / "notes", tronbyt, clock=lambda: next(clock))
    app = create_app(notes, Photos(tmp_path / "notes" / "photos"), Designs(tmp_path / "notes" / "designs.json"))
    return notes, tronbyt, app.test_client()


def test_a_sent_note_stays_until_it_is_seen(setup):
    notes, tronbyt, client = setup
    response = client.post("/api/send", data={"text": "Good morning ♥"}, headers=HEADERS)
    assert response.status_code == 200
    installation = response.json["note"]["installation"]
    assert installation in tronbyt.pinned
    assert client.get("/api/notes/current.webp").mimetype == "image/webp"

    seen = client.post("/api/seen", headers=HEADERS).json["note"]
    assert seen["outcome"] == "seen" and seen["ended_at"] > seen["sent_at"]
    assert not tronbyt.installations and tronbyt.resumed == 1  # The panel moves on at once.
    state = client.get("/api/notes").json
    assert state["current"] is None and state["history"][0]["text"] == "Good morning ♥"
    assert client.get("/api/notes/current.webp").status_code == 404
    assert client.get(f"/api/notes/{seen['id']}.webp").mimetype == "image/webp"  # Kept, to see again.


def test_a_new_note_replaces_the_old_one(setup):
    _, tronbyt, client = setup
    client.post("/api/send", data={"text": "one"}, headers=HEADERS)
    client.post("/api/send", data={"text": "two"}, headers=HEADERS)
    state = client.get("/api/notes").json
    assert state["current"]["text"] == "two" and state["history"][0]["outcome"] == "replaced"
    assert len(tronbyt.installations) == 1


def test_notes_outlast_a_restart(setup, tmp_path):
    notes, tronbyt, client = setup
    client.post("/api/send", data={"text": "still here"}, headers=HEADERS)
    again = Notes(tmp_path / "notes", tronbyt)
    assert again.describe()["current"]["text"] == "still here"


def test_taking_a_note_down_is_not_seen(setup):
    _, tronbyt, client = setup
    client.post("/api/send", data={"text": "oops"}, headers=HEADERS)
    assert client.post("/api/clear", headers=HEADERS).json["note"]["outcome"] == "taken down"
    assert client.post("/api/seen", headers=HEADERS).json["note"] is None


def test_problems_are_explained(setup):
    _, tronbyt, client = setup
    assert client.post("/api/send", data={"text": ""}, headers=HEADERS).status_code == 400
    assert client.post("/api/send", data={"text": "hi", "color": "#123456"}, headers=HEADERS).status_code == 400
    tronbyt.fail = True
    response = client.post("/api/send", data={"text": "hi"}, headers=HEADERS)
    assert response.status_code == 502 and "cannot be reached" in response.json["error"]
    assert client.get("/api/notes").json["current"] is None


def test_other_sites_cannot_post(setup):
    _, _, client = setup
    assert client.post("/api/send", data={"text": "hi"}).status_code == 403
    assert client.post("/api/seen").status_code == 403


def test_the_preview_reports_left_out_characters(setup):
    _, _, client = setup
    response = client.post("/api/preview", data={"text": "hi 🐙"}, headers=HEADERS)
    assert response.headers["X-Dropped"] == "%F0%9F%90%99"
    width, height, frames = led_frames(response)
    assert (width, height) == (WIDTH, HEIGHT) and len(frames) == 1


def test_both_pages_load(setup):
    _, _, client = setup
    assert b"Love note" in client.get("/").data
    assert b"I saw it" in client.get("/seen").data


def test_an_earlier_note_can_be_shown_again_without_changing_its_history(setup):
    _, tronbyt, client = setup
    first = client.post("/api/send", data={"text": "first"}, headers=HEADERS).json["note"]
    client.post("/api/seen", headers=HEADERS)
    again = client.post(f"/api/notes/{first['id']}/again", headers=HEADERS)
    assert again.status_code == 200 and again.json["note"]["again"] is True
    assert tronbyt.pinned
    client.post("/api/seen", headers=HEADERS)
    state = client.get("/api/notes").json
    assert state["current"] is None and len(state["history"]) == 1
    assert state["history"][0]["outcome"] == "seen" and "shown_again_at" in state["history"][0]


def test_an_earlier_note_waits_while_a_new_one_is_unseen(setup):
    _, _, client = setup
    first = client.post("/api/send", data={"text": "first"}, headers=HEADERS).json["note"]
    client.post("/api/seen", headers=HEADERS)
    client.post("/api/send", data={"text": "second"}, headers=HEADERS)
    response = client.post(f"/api/notes/{first['id']}/again", headers=HEADERS)
    assert response.status_code == 400 and "Mark it seen first" in response.json["error"]


def test_a_new_note_replaces_an_earlier_one_on_show_without_recording_it(setup):
    _, _, client = setup
    first = client.post("/api/send", data={"text": "first"}, headers=HEADERS).json["note"]
    client.post("/api/seen", headers=HEADERS)
    client.post(f"/api/notes/{first['id']}/again", headers=HEADERS)
    client.post("/api/send", data={"text": "new"}, headers=HEADERS)
    state = client.get("/api/notes").json
    assert state["current"]["text"] == "new" and [n["text"] for n in state["history"]] == ["first"]


def test_unknown_note_pictures_are_refused(setup):
    _, _, client = setup
    assert client.get("/api/notes/../../etc.webp").status_code == 404
    assert client.get("/api/notes/zzzzzzzzzzzz.webp").status_code == 404


DESIGN = {"items": [
    {"type": "rect", "x": 0, "y": 0, "w": 64, "h": 32, "color": "#ff80b0", "filled": False},
    {"type": "icon", "icon": "heart", "x": 3, "y": 4, "size": 2, "color": "#ff2850"},
    {"type": "text", "text": "Hi ♥", "font": "7x14B", "color": "#ffffff", "x": 20, "y": 4, "scroll": 0},
    {"type": "text", "text": "Dinner at 7 tonight", "font": "5x7", "color": "#ffc040", "x": 12, "y": 21, "scroll": 20},
    {"type": "line", "x": 0, "y": 18, "x2": 63, "y2": 18, "color": "#ffffff"},
]}


def test_a_design_draws_each_item_and_reports_where_it_is():
    frames, boxes, dropped = render(check(DESIGN), lambda _: None, still=True)
    image = frames[0][0]
    assert len(frames) == 1 and not dropped
    assert image.getpixel((0, 0)) == (255, 128, 176)  # The border
    assert image.getpixel((5, 18)) == (255, 255, 255)  # The line
    assert (255, 40, 80) in {color for _, color in image.getcolors(WIDTH * HEIGHT)}  # Icon, and the bold font's heart
    assert boxes[1] == [3, 4, 14, 12] and boxes[3][:3] == [12, 21, 52]


def test_scrolling_text_moves_inside_its_window_and_loops_without_a_jump():
    frames, _, _ = render(check(DESIGN), lambda _: None)
    assert 10 < len(frames) <= 600
    left_of_window = [frame.crop((1, 19, 12, 31)) for frame, _ in frames]
    assert len({image.tobytes() for image in left_of_window}) == 1  # Nothing scrolls over the area left of x.
    window = [frame.crop((12, 19, 63, 31)).tobytes() for frame, _ in frames]
    assert len(set(window)) > 10
    # One more step after the last frame comes back to the first.
    assert window[0] != window[1]


def test_texts_with_different_speeds_share_one_seamless_loop():
    design = check({"items": [
        {"type": "text", "text": "Slow and steady", "font": "5x7", "color": "#ffffff", "x": 0, "y": 2, "scroll": 10},
        {"type": "text", "text": "Fast", "font": "5x7", "color": "#ffffff", "x": 0, "y": 20, "scroll": 35},
    ]})
    frames, _, _ = render(design, lambda _: None)
    assert len(frames) <= 600 and all(duration >= 20 for _, duration in frames)


@pytest.mark.parametrize("design, problem", [
    ({"items": []}, "Add something"),
    ({"items": [{"type": "text", "text": "hi", "font": "comic", "color": "#ffffff", "x": 0, "y": 0}]}, "fonts"),
    ({"items": [{"type": "text", "text": "hi", "font": "5x7", "color": "red", "x": 0, "y": 0}]}, "color"),
    ({"items": [{"type": "icon", "icon": "heart", "x": 500, "y": 0}]}, "x of a icon"),
    ({"items": [{"type": "photo", "photo": "../../etc/passwd", "x": 0, "y": 0, "w": 64, "h": 32}]}, "uploaded"),
    ({"items": [{"type": "sparkles", "x": 0, "y": 0}]}, "no kind"),
    ({"items": [DESIGN["items"][1]] * 17}, "at most"),
])
def test_bad_designs_are_explained(design, problem):
    with pytest.raises(NoteError, match=problem):
        check(design)


def test_a_design_with_a_photo_is_sent_saved_and_reopened(setup):
    _, tronbyt, client = setup
    photo = {"photo": (io.BytesIO(photo_bytes((2000, 1000))), "p.jpg")}
    upload = client.post("/api/photos", data=photo, headers=HEADERS)
    assert upload.status_code == 200 and upload.json["width"] == 512
    assert client.get(f"/api/photos/{upload.json['id']}").mimetype == "image/jpeg"
    design = {"items": [{"type": "photo", "photo": upload.json["id"], "x": 0, "y": 0, "w": 32, "h": 32, "fit": "fill"},
                        {"type": "text", "text": "Us ♥", "font": "6x10", "color": "#ffffff", "x": 36, "y": 12}]}
    preview = client.post("/api/design/preview", json={"design": design, "still": True}, headers=HEADERS)
    assert len(json_header(preview, "X-Boxes")) == 2 and len(led_frames(preview)[2]) == 1
    sent = client.post("/api/design/send", json={"design": design}, headers=HEADERS)
    assert sent.status_code == 200 and sent.json["note"]["text"] == "Us ♥" and sent.json["note"]["photo"] is True
    assert tronbyt.pinned
    saved = client.post("/api/designs", json={"name": "Us", "design": design}, headers=HEADERS)
    assert saved.status_code == 201
    client.post("/api/designs", json={"name": "us", "design": design}, headers=HEADERS)  # Same name replaces it
    kept = client.get("/api/designs").json
    assert len(kept) == 1 and kept[0]["design"]["items"][1]["text"] == "Us ♥"
    assert client.delete(f"/api/designs/{kept[0]['id']}", headers=HEADERS).status_code == 204
    assert client.get("/api/designs").json == []


def test_a_design_whose_photo_is_gone_is_explained(setup):
    _, _, client = setup
    design = {"items": [{"type": "photo", "photo": "a" * 24, "x": 0, "y": 0, "w": 64, "h": 32}]}
    response = client.post("/api/design/send", json={"design": design}, headers=HEADERS)
    assert response.status_code == 400 and "Add it again" in response.json["error"]


def test_design_options_match_what_the_checks_allow(setup):
    _, _, client = setup
    options = client.get("/api/design/options").json
    for font in options["fonts"]:
        check({"items": [{"type": "text", "text": "x", "font": font["name"], "color": "#ffffff", "x": 0, "y": 0}]})
    for icon in options["icons"]:
        check({"items": [{"type": "icon", "icon": icon["name"], "x": 0, "y": 0}]})


def json_header(response, name):
    import json

    return json.loads(response.headers[name])


def test_notes_from_before_pictures_were_kept_are_listed_without_one(setup):
    notes, _, client = setup
    client.post("/api/send", data={"text": "old"}, headers=HEADERS)
    client.post("/api/seen", headers=HEADERS)
    for picture in notes.pictures.iterdir():
        picture.unlink()
    note = client.get("/api/notes").json["history"][0]
    assert note["picture"] is False
    assert client.post(f"/api/notes/{note['id']}/again", headers=HEADERS).status_code == 400


def led_frames(response):
    """Read the frames that the LED drawing in the browser receives."""
    import gzip
    import struct

    assert response.headers["Content-Encoding"] == "gzip"
    data = gzip.decompress(response.data)
    assert data[:4] == b"LED1"
    count, width, height = struct.unpack(">HHH", data[4:10])
    durations = struct.unpack(f">{count}H", data[10 : 10 + 2 * count])
    pixels = data[10 + 2 * count :]
    assert len(pixels) == count * width * height * 3
    size = width * height * 3
    return width, height, [(pixels[i * size : (i + 1) * size], durations[i]) for i in range(count)]


def test_a_kept_note_reads_back_frame_for_frame(setup):
    notes, _, client = setup
    text = "A note long enough that it has to scroll up the panel, so that it has many frames. " * 2
    expected, _ = text_frames(text)
    note = client.post("/api/send", data={"text": text}, headers=HEADERS).json["note"]
    width, height, frames = led_frames(client.get(f"/api/notes/{note['id']}.frames"))
    assert len(frames) == len(expected)
    pairs = zip(frames, expected, strict=True)
    assert all(pixels == image.tobytes() and ms == duration for (pixels, ms), (image, duration) in pairs)
    assert client.get("/api/notes/000000000000.frames").status_code == 404


def test_the_scripts_load(setup):
    _, _, client = setup
    assert b"window.Led" in client.get("/led.js").data
    assert client.get("/editor.js").mimetype == "text/javascript"
    assert client.get("/other.js").status_code == 404
