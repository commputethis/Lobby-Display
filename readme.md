# Lobby Display

Standalone digital signage for Raspberry Pi. No cloud, no subscriptions, no internet required—just a simple web interface to manage rotating images on any HDMI display.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Docs](https://img.shields.io/badge/docs-GitHub%20Pages-blue)](https://commputethis.github.io/lobby-display/)
[![Build](https://github.com/commputethis/lobby-display/actions/workflows/build.yml/badge.svg)](https://github.com/commputethis/lobby-display/actions/workflows/build.yml)

![Lobby Display Screenshot](docs/images/screenshot.png)

## Quick Start: Raspberry Pi OS Lite

```bash
# Use the armhf file on a 32-bit OS.
sudo apt install ./lobby-display_1.0.0_arm64.deb
```

APT installs the Python, SDL/Pygame, minimal X11, and mDNS dependencies. The
package enables and starts both services, including an X11 session on tty7 for
HDMI, without a desktop login. Then open `http://your-pi-ip:5000`.

The AppImage remains available for existing installations, but it requires a
working X11 display and does not install Xorg. New Raspberry Pi OS Lite installs
should use the Debian package.

## Features

- **Truly Standalone** — Works without internet or external servers
- **Web Management** — Upload images and create playlists from any device
- **Multiple Playlists** — Switch content sets instantly (e.g., "Morning", "Event Mode")
- **mDNS Discovery** — Access by name: `http://lobby-display.local:5000`
- **APT-friendly Debian package** — Unattended Lite install with dependencies
- **AppImage retained** — Existing deployments can continue using it

## Supported Hardware

Phase 1 targets Pi 3, 4, and 5 with Raspberry Pi OS Lite. Trixie and Bookworm
are current targets; Bullseye is an intended legacy target for Pi 3/4. Pi 5
requires Bookworm or newer. Both `arm64` and `armhf` packages are built.

See the [compatibility matrix](docs/compatibility.md) for exact status. Pi 3 is
only partially hardware-tested; no combination is marked fully hardware-tested
until the clean-install and reboot checklist passes.

## Documentation

- **[Installation Guide](https://commputethis.github.io/Lobby-Display/install.html)** — Detailed setup instructions
- **[Getting Started](https://commputethis.github.io/Lobby-Display/gettingstarted.html)** — Using the web interface
- **[Build from Source](https://commputethis.github.io/Lobby-Display/build.html)** — Creating your own AppImage
- **[Troubleshooting](https://commputethis.github.io/Lobby-Display/troubleshooting.html)** — Common issues and fixes

## Project Structure

```text
lobby-display/
├── docs/              # Full documentation (GitHub Pages)
|   ├── images/        # Images
|   └── ...
├── src/               # Source code
│   ├── app.py         # Flask web server
│   ├── display.py     # Slideshow renderer
│   └── ...
├── packaging/debian/  # Package services, launchers, and maintainer scripts
├── build.sh           # AppImage build (retained)
├── build-deb.sh       # Reproducible arm64/armhf Debian package build
└── README.md          # This file
```

## Contributing

Contributions welcome! See [CONTRIBUTING.md](docs/CONTRIBUTING.md) for guidelines.

## Deployment roadmap

Phase 2 will add optional central management while every Pi remains usable on
its own. Enrolled displays will receive playlist assignments, store media
locally, report status, and keep playing the last complete playlist through
manager or network outages. Phase 3 will provide a ready-to-flash Raspberry Pi
OS Lite image assembled from this same `.deb`. Neither phase is implemented in
this change. See the [deployment plan](docs/deployment-plan.md).

## License

[MIT License](LICENSE) — Free to use, modify, and distribute.
