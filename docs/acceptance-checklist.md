# Clean-Pi acceptance checklist

Run this checklist separately for every model, Raspberry Pi OS release, and
architecture claimed as hardware-tested. Start from a newly flashed Raspberry
Pi OS Lite image with HDMI connected before power-on.

Record board model/revision, OS (`cat /etc/os-release`), architecture
(`dpkg --print-architecture`), package version, display make/model, resolution,
test date, and tester.

## Installation and startup

- [ ] Copy the matching `.deb` to the Pi.
- [ ] Run `sudo apt install ./lobby-display_<version>_<architecture>.deb` with
  network access for APT dependencies; confirm it completes without prompts or
  dependency errors.
- [ ] Confirm `systemctl is-enabled lobby-web lobby-display` reports `enabled`.
- [ ] Confirm `systemctl is-active lobby-web lobby-display` reports `active`.
- [ ] Confirm `curl --fail http://localhost:5000/` succeeds on the Pi.
- [ ] Open `http://<pi-address>:5000` from another machine on the LAN.

## Content and HDMI

- [ ] Upload at least two distinct 1920x1080 test images in the web UI.
- [ ] Add both to the active playlist and use short, distinguishable durations.
- [ ] Confirm HDMI is fullscreen at 1920x1080 with no login prompt, desktop,
  window border, pointer, or underscan that is caused by the application.
- [ ] Observe at least three transitions and confirm both slides rotate in the
  configured order and duration.
- [ ] Confirm the uploaded files, `database.db`, and `config.json` are under
  `/opt/lobby-display`.

## Recovery and unattended operation

- [ ] Run `sudo systemctl restart lobby-web lobby-display`; confirm the web UI
  and fullscreen rotation recover without logging in.
- [ ] Run `sudo reboot`; do not log in after boot. Confirm both services, local
  web access, fullscreen output, and continued slide rotation recover.
- [ ] Disconnect the network and reboot. Confirm locally stored slides still
  play (LAN web access and mDNS are not expected while disconnected).
- [ ] Reconnect the network and confirm management access returns.

## Upgrade/migration (once per release and architecture)

- [ ] Install the prior AppImage deployment, upload media, and create a playlist.
- [ ] Install the `.deb`; confirm legacy `/etc/systemd/system/lobby-*.service`
  files were backed up under `/var/backups/lobby-display` and are not active.
- [ ] Confirm the package adopted `/opt/lobby-display` without losing media,
  playlists, settings, or the active playlist.
- [ ] Upgrade from the previous `.deb` and repeat the preservation checks.

## Phase 1 hardware status

- Pi 3: minimal X, 1920x1080 fullscreen rotation, enabled services, and service
  restart were observed in the reported manual setup. A clean package install,
  local remote access, media upload, and unattended reboot are still required.
- Pi 4: all hardware checks pending.
- Pi 5: all hardware checks pending.
- Every Trixie combination: hardware checks pending.
- Older/small boards: evaluation checks pending; they are not Phase 1 targets.

