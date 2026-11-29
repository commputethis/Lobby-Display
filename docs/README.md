# Lobby Display

A standalone digital signage solution for Raspberry Pi that operates entirely without external servers or internet connectivity. Perfect for lobbies, conference rooms, retail displays, or any environment needing rotating visual content.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

![Lobby Display Screenshot](./images/screenshot.png)

## Features

- **Fully Standalone** - No cloud services, no subscriptions, no internet required
- **Web-Based Management** - Upload images and manage playlists from any device on your network
- **Multiple Playlists** - Create different content sets and switch between them instantly
- **Per-Image Timing** - Set custom durations for individual images or use global defaults
- **mDNS Discovery** - Access displays by name (e.g., `http://lobby-display.local:5000`)
- **Software Rotation** - 0°, 90°, 180°, 270° rotation support
- **Debian Package** - APT-resolved runtime and unattended Lite startup
- **AppImage retained** - Existing deployments can keep their current format

## Supported Hardware

Phase 1 targets Raspberry Pi 3, 4, and 5 on Raspberry Pi OS Lite, with `arm64`
and `armhf` packages. See the [compatibility matrix](./compatibility.md) for OS
release status and the distinction between intended and hardware-tested rows.

## Quick Start

```bash
sudo apt install ./lobby-display_1.1.0_arm64.deb

# Access web interface
# http://lobby-display.local:5000 (or your Pi's IP address)
```

## Architecture

```text
┌─────────────────────────────────────┐
│  Raspberry Pi                       │
│  ┌─────────────┐   ┌─────────────┐  │
│  │ Web Server  │   │   Display   │  │
│  │  (Flask)    │   │  (Pygame)   │  │
│  │   :5000     │   │   HDMI Out  │  │
│  └──────┬──────┘   └─────────────┘  │
│         │                           │
│    Web UI for management            │
│    (upload, playlists, settings)    │
└─────────────────────────────────────┘
```

## Documentation

- [Installation Guide](./install.md) - Detailed installation instructions
- [Getting Started](./gettingstarted.md) - Using the web interface, creating playlists, managing content
- Building from Source - See [build.md](./build.md) for instructions on creating your own AppImage from source.
- [Deployment Plan](./deployment-plan.md) - Standalone packaging, central management, and the planned Lite image
- [Central management](./central-management.md) - Docker setup, enrollment, and Companion

License
MIT License - See LICENSE file for details.
