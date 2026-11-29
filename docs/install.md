# Installation guide

The Debian package is the recommended Phase 1 installation for Raspberry Pi
OS Lite. APT installs the graphics and Python runtime dependencies, systemd
starts a minimal X11 session on HDMI, and no desktop login is required.

See the [compatibility matrix](compatibility.md) before choosing an image and
package. The initial targets are Pi 3, 4, and 5. Use `arm64` on a 64-bit OS and
`armhf` on a 32-bit OS:

```bash
dpkg --print-architecture
```

## Install on Raspberry Pi OS Lite

Copy the matching release file to the Pi, then run one command:

```bash
sudo apt install ./lobby-display_1.1.0_arm64.deb
```

Use the `_armhf.deb` file when `dpkg --print-architecture` prints `armhf`.
Network access is needed during installation so APT can download Xorg,
Pygame/SDL, Flask, Pillow, Requests, Zeroconf, and Avahi dependencies.

The package automatically:

- creates the unprivileged `lobby-display` web-service account;
- adopts or creates `/opt/lobby-display` without deleting existing content;
- installs and enables `lobby-web.service` and `lobby-display.service`;
- starts the web application and a minimal Xorg session on display `:0`, tty7;
- starts both services on future boots.

It does not apply model-specific firmware, KMS, or Raspberry Pi 3 graphics
settings.

## First-run checks

```bash
systemctl is-enabled lobby-web lobby-display
systemctl is-active lobby-web lobby-display
curl --fail http://localhost:5000/
hostname -I
```

Open `http://<pi-address>:5000` from another computer. Upload two images, add
them to the active playlist, and confirm fullscreen HDMI output and slide
rotation. Complete the [clean-Pi acceptance checklist](acceptance-checklist.md)
before calling a model hardware-tested, especially the unattended reboot test.

## How the Lite display session works

`lobby-display.service` checks whether X display `:0` already exists. On a
normal Lite image it starts a package-owned Xorg server on tty7 and runs the
existing Pygame player inside it. If an X socket already exists, it reuses that
server and searches conventional home directories for `.Xauthority`; it never
starts a second X server on the same display.

Sites with a desktop display manager or a nonstandard authority path should set
it explicitly in `/etc/default/lobby-display`:

```text
LOBBY_DISPLAY=:0
LOBBY_XAUTHORITY=/path/to/session/Xauthority
LOBBY_EXISTING_X=auto
```

Then run `sudo systemctl restart lobby-display`. For a standalone appliance,
Raspberry Pi OS Lite is preferred over combining the package with a desktop
display manager.

## Migrate an existing AppImage installation

The AppImage and Debian package use the same persistent path:

```text
/opt/lobby-display/uploads/
/opt/lobby-display/database.db
/opt/lobby-display/config.json
```

Back it up before migration:

```bash
sudo systemctl stop lobby-display lobby-web
sudo cp -a /opt/lobby-display /opt/lobby-display.backup
sudo apt install ./lobby-display_1.1.0_arm64.deb
```

During installation, the package stops and disables the AppImage-created
services. Exact legacy unit files from `/etc/systemd/system` are retained under
`/var/backups/lobby-display/*.pre-deb`; package-owned units under `/usr/lib/systemd`
then take over. The data directory is adopted in place and its ownership is
changed to the package service account. The original AppImage file is not
deleted, so it remains available for rollback after restoring its units and
data ownership.

Package upgrades and removal intentionally do not delete `/opt/lobby-display`
or the service account. Media, playlists, and settings therefore survive.

## Optional central management

The Pi starts in standalone mode. To enroll or return to standalone operation,
follow the [central management guide](central-management.md). Existing
installations can enroll after a normal Debian package upgrade.

## Existing AppImage installations

The AppImage remains supported for existing deployments. It bundles the
application but expects an X11 server at `DISPLAY=:0`; `--install` creates
services but does **not** install or start Xorg. On Raspberry Pi OS Lite this can
leave both services active while HDMI still shows a console login prompt. Use
the Debian package to have APT install dependencies and manage the Lite X
session, or provide a working X session yourself.

## Service operations

```bash
sudo systemctl restart lobby-web lobby-display
sudo journalctl -u lobby-web -u lobby-display -n 100 --no-pager
```

The web UI listens on TCP port 5000. The `.local` name is derived from the
device name in Settings; the IP address always remains a useful fallback.

## Troubleshooting

### HDMI still shows a login prompt

Check the display service and Xorg messages:

```bash
sudo systemctl status lobby-display --no-pager
sudo journalctl -u lobby-display -b --no-pager
ls -l /tmp/.X11-unix/
```

An existing `X0` socket means the package will not create a competing server.
If that session uses nonstandard authentication, configure
`LOBBY_XAUTHORITY` as described above. Do not add Pi 3-only `config.txt`
options as a general fix.

### Services fail to start

```bash
sudo journalctl -u lobby-web -u lobby-display -b --no-pager
curl -v http://localhost:5000/
```

Confirm that `/opt/lobby-display` is owned by `lobby-display:lobby-display` and
that port 5000 is not used by another application.

### mDNS is unavailable

Use `hostname -I` and connect by address. Confirm `avahi-daemon` is active if
`.local` discovery is required.

## Uninstall

```bash
sudo apt remove lobby-display
```

This stops and disables the services but keeps `/opt/lobby-display`. Only after
making a backup, remove that directory manually if the stored media and
playlists are no longer wanted.
