# Love notes

A small web service that sends a message or a photo to a Tronbyt panel and keeps it there until it is seen.

- **The sending page** (`http://<pi>:8090/`): write a note, choose a color, add a photo if you like, check the preview, and send it. The page shows whether the note on the panel has been seen, and lists earlier notes.
- **The design editor** (the **Design** tab on the sending page): place text, icons, a photo, lines, boxes, and a border on the panel. Drag items on the preview or nudge them one LED at a time, choose fonts and colors, make text scroll, change which item is in front, and save designs to use again. The preview stays at the top of the screen while you edit.
- **The seen page** (`http://<pi>:8090/seen`): shows the waiting note and an **I saw it ♥** button. Pressing it takes the note off the panel at once and records the time. Below it, **Earlier notes** lists the last 30 notes, and **Show on the panel** puts one back until **Done** is pressed. Add the page to the home screen of the phone that will use it.

A new note replaces the one on the panel, including an earlier note that is being shown again. **Take it down** removes a note without marking it seen.

## How it works

The service draws the note at 64x32 with the board's own fonts, so a short note gets large letters and a long one scrolls. Hearts such as ♥ and ❤️ are drawn in red, and other emoji that the fonts cannot draw are left out, with a warning in the preview. A photo is cropped to the panel, or shown whole with black bars, and then the message follows it.

Both pages show notes the way the panel does, as round LEDs with a soft glow, using the drawing from the retroboard-flight project. The server sends the frames themselves, compressed, because phones cannot reliably read the frames of an animated WebP picture.

A design is drawn the same way, item by item, in order, so a later item covers an earlier one. A scrolling text moves left inside the space from its left edge to the side of the panel, so a heart or photo beside it stays still. When several texts scroll at different speeds, the animation lasts as long as the slowest one takes to go around, and the others are adjusted very slightly so that the loop has no jump.

It sends the picture with Tronbyt's push API and pins it, so the panel shows only the note until it is seen. Then it unpins and deletes the pushed picture and asks Tronbyt to show the device's first app at once, so the note does not stay up until the panel moves on by itself.

Photos for designs are kept at up to 512 pixels in `/var/lib/lovenote/photos`, and saved designs in `designs.json` next to them. Each note's picture is kept in `pictures` while the note is among the last 30.

## Install on the Pi

The service needs a Tronbyt device ID and that device's API key, which is shown in the device's settings in the Tronbyt web page.

```sh
uv build --wheel
scp dist/retroboard-*.whl deploy/lovenote.service <pi>:/tmp/
```

On the Pi:

```sh
sudo apt install -y python3-venv
sudo useradd --system --user-group --home-dir /var/lib/lovenote --shell /usr/sbin/nologin lovenote
sudo install -d -m 0750 -g lovenote /etc/lovenote
sudo sh -c 'umask 027; printf %s "<api key>" > /etc/lovenote/tronbyt-key' && sudo chgrp lovenote /etc/lovenote/tronbyt-key
sudo python3 -m venv /opt/lovenote
sudo /opt/lovenote/bin/pip install /tmp/retroboard-*.whl
sudo sed 's/--device CHANGE-ME/--device <device id>/' /tmp/lovenote.service | sudo tee /etc/systemd/system/lovenote.service >/dev/null
sudo systemctl daemon-reload && sudo systemctl enable --now lovenote
```

To update, copy a new wheel, run `sudo /opt/lovenote/bin/pip install --force-reinstall --no-deps /tmp/retroboard-*.whl`, and restart with `sudo systemctl restart lovenote`. Read the log with `journalctl -u lovenote`.

## Limits

There is no login. Anyone who can reach the Pi, on the home network or the tailnet, can send a note or mark it seen. The pages refuse posts from other websites.
