# Running on a Raspberry Pi

For a Pi 3 B+, 4 or 5 with the current Raspberry Pi OS Lite (64-bit), a 64x32 HUB75 panel, and an Adafruit RGB Matrix HAT or Bonnet.

> **Not yet tested on a real Pi.** The programs were tested with a stand-in for the panel driver. The driver installation, the panel options and the service files still need a first run.

Two programs run next to each other. `retroboard` runs the apps and the web page as a normal user. `retroboard.panel` reads the same frames as the simulated panel in the browser and sends them to the LEDs. Only this one needs root.

## 1. Prepare the SD card

In Raspberry Pi Imager, choose your Pi model and then **Raspberry Pi OS Lite (64-bit)**. RetroBoard does not need a desktop, and Lite leaves more of the memory free, which matters on a Pi 3 B+ with 1 GB. Before you write the card, open the settings in Imager to set a host name and user, turn on SSH, and enter your Wi-Fi details. Then the Pi never needs a screen or keyboard.

## 2. Build the package on your computer

```sh
(cd web && pnpm install && pnpm build)
uv build --wheel
scp dist/retroboard-*.whl deploy/*.service <pi>:
```

The package contains the web page, so the Pi does not need Node.

## 3. Install it on the Pi

```sh
sudo apt update
sudo apt install -y python3-venv python3-dev build-essential cmake ninja-build git
sudo python3 -m venv /opt/retroboard
sudo /opt/retroboard/bin/pip install retroboard-*.whl
sudo /opt/retroboard/bin/pip install 'git+https://github.com/hzeller/rpi-rgb-led-matrix.git@14464b3ad8974665f75a3c82355cf872311fec21'
```

The last command builds the panel driver from source. On a Pi 3 B+ this takes several minutes.

Do not use the Adafruit installer from older versions of this project. It installs an old driver and changes the boot configuration.

On a Pi 3 or 4, the driver cannot share its hardware with the sound output. Either turn sound off with `dtparam=audio=off` in `/boot/firmware/config.txt` and restart, or add `--no-hardware-pulse` to the panel command. Turning sound off gives a steadier picture.

The driver keeps one processor core busy all the time. To stop other programs from interrupting it, which shows up as flicker, you can reserve a core for it: add ` isolcpus=3` to the end of the single line in `/boot/firmware/cmdline.txt` and restart. This helps most on a Pi 3 B+.

## 4. Try it by hand

```sh
/opt/retroboard/bin/retroboard                          # in one terminal
sudo /opt/retroboard/bin/python -m retroboard.panel     # in another
```

Open `http://<pi>:8765`. The page and the panel must show the same thing.

`--gpio-slowdown` sets how fast the Pi sends data to the panel. A faster Pi needs a higher value. If the panel flickers or shows noise, raise it by one. If the picture is steady, a lower value refreshes the panel more often.

| Pi | Start with |
|---|---|
| 3 B+ | `--gpio-slowdown 1`, or 2 if you see noise |
| 4 | `--gpio-slowdown 4` (the default) |
| 5 | the default, and also try `--rp1-pio 1` |

If you have soldered the jumper between GPIO4 and GPIO18 on the Adafruit HAT, also add `--hardware-mapping adafruit-hat-pwm`. The jumper lets the Pi's hardware time the LED pulses, which gives a steadier picture. On a Pi 3 B+ running the same driver under Tronbyt, it raised the refresh rate and stopped a faint flicker.

`--help` lists the other options.

## 5. Start it with the Pi

```sh
sudo useradd --system --user-group --home-dir /var/lib/retroboard --shell /usr/sbin/nologin retroboard
sudo install -m 0644 retroboard.service retroboard-panel.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now retroboard retroboard-panel
```

Add the panel options that worked in step 4 to `ExecStart` in `/etc/systemd/system/retroboard-panel.service`. On a Pi 3 B+ that is at least `--gpio-slowdown 1`. Your own apps go in `/var/lib/retroboard/apps`. Read the logs with `journalctl -u retroboard -u retroboard-panel`.

To update, build and copy the new package, then run `sudo /opt/retroboard/bin/pip install --force-reinstall --no-deps retroboard-*.whl` and `sudo systemctl restart retroboard retroboard-panel`.
