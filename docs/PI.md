# Running on a Raspberry Pi

For a Pi 4 or 5 with the current Raspberry Pi OS, a 64x32 HUB75 panel, and an Adafruit RGB Matrix HAT or Bonnet.

> **Not yet tested on a real Pi.** The programs were tested with a stand-in for the panel driver. The driver installation, the panel options and the service files still need a first run.

Two programs run next to each other. `retroboard` runs the apps and the web page as a normal user. `retroboard.panel` reads the same frames as the simulated panel in the browser and sends them to the LEDs. Only this one needs root.

## 1. Build the package on your computer

```sh
(cd web && pnpm install && pnpm build)
uv build --wheel
scp dist/retroboard-*.whl deploy/*.service <pi>:
```

The package contains the web page, so the Pi does not need Node.

## 2. Install it on the Pi

```sh
sudo apt update
sudo apt install -y python3-venv python3-dev build-essential cmake ninja-build git
sudo python3 -m venv /opt/retroboard
sudo /opt/retroboard/bin/pip install retroboard-*.whl
sudo /opt/retroboard/bin/pip install 'git+https://github.com/hzeller/rpi-rgb-led-matrix.git@14464b3ad8974665f75a3c82355cf872311fec21'
```

Do not use the Adafruit installer from older versions of this project. It installs an old driver and changes the boot configuration.

On a Pi 4, the driver cannot share its hardware with the sound output. Either turn sound off with `dtparam=audio=off` in `/boot/firmware/config.txt` and restart, or add `--no-hardware-pulse` to the panel command.

## 3. Try it by hand

```sh
/opt/retroboard/bin/retroboard                          # in one terminal
sudo /opt/retroboard/bin/python -m retroboard.panel     # in another
```

Open `http://<pi>:8765`. The page and the panel must show the same thing. If the panel flickers or shows noise, try other values of `--gpio-slowdown` (the default is 4). On a Pi 5, also try `--rp1-pio 1`. `--help` lists the other options.

## 4. Start it with the Pi

```sh
sudo useradd --system --user-group --home-dir /var/lib/retroboard --shell /usr/sbin/nologin retroboard
sudo install -m 0644 retroboard.service retroboard-panel.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now retroboard retroboard-panel
```

Add the panel options that worked in step 3 to `ExecStart` in `/etc/systemd/system/retroboard-panel.service`. Your own apps go in `/var/lib/retroboard/apps`. Read the logs with `journalctl -u retroboard -u retroboard-panel`.

To update, build and copy the new package, then run `sudo /opt/retroboard/bin/pip install --force-reinstall --no-deps retroboard-*.whl` and `sudo systemctl restart retroboard retroboard-panel`.
