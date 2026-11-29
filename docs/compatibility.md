# Compatibility matrix

Phase 1 targets Raspberry Pi OS Lite on Raspberry Pi 3, 4, and 5. The
package contains architecture-independent Python source but is emitted as
`arm64` and `armhf` packages so APT selects dependencies for the installed
userland. It uses the distribution's Python, Pygame, SDL, Xorg, and KMS
packages rather than bundling model-specific graphics libraries.

Status meanings:

- **Hardware-tested**: the full acceptance checklist passed on that board.
- **Partially tested**: the listed checks passed, but at least one required
  hardware check remains.
- **Intended**: dependencies and CPU architecture are compatible, pending the
  full hardware checklist.
- **Not targeted**: packaging may install, but performance or platform support
  has not been accepted for this release.

## Initial release targets

| Model | Raspberry Pi OS release | Architecture | Phase 1 status | Notes |
| --- | --- | --- | --- | --- |
| Pi 3 / 3+ | Trixie (Debian 13) Lite | arm64, armhf | Intended | Current OS target; full clean-install and reboot test pending. |
| Pi 3 / 3+ | Bookworm (Debian 12) Lite | arm64, armhf | Intended | Full clean-install and reboot test pending. |
| Pi 3 / 3+ | Bullseye (Debian 11) Lite | arm64, armhf | Intended (legacy) | Python 3.9 is the package minimum and required dependencies exist. Bullseye is not recommended for new installations. |
| Pi 4 | Trixie Lite (Debian 13.7) | arm64 | Partially tested | Lobby Display 1.0.0 installed through APT and worked after an unattended reboot. The full acceptance checklist has yet to be confirmed. |
| Pi 4 / 400 | Trixie Lite | armhf | Intended | Hardware acceptance pending. |
| Pi 400 | Trixie Lite | arm64 | Intended | Hardware acceptance pending. |
| Pi 4 / 400 | Bookworm Lite | arm64, armhf | Intended | arm64 recommended. Hardware acceptance pending. |
| Pi 4 / 400 | Bullseye Lite | arm64, armhf | Intended (legacy) | Supported by the application dependency floor; hardware acceptance pending. |
| Pi 5 / 500 | Trixie Lite | arm64, armhf | Intended | arm64 recommended. Hardware acceptance pending. |
| Pi 5 / 500 | Bookworm Lite | arm64, armhf | Intended | Oldest Raspberry Pi OS release supported by Pi 5. Hardware acceptance pending. |
| Pi 5 / 500 | Bullseye | any | Unsupported | Raspberry Pi 5 requires Bookworm or newer. |

Both package architectures are built from one service configuration. There
are no Pi 3-only `config.txt`, Xorg driver, KMS, or resolution settings. The
configured 1920x1080 player resolution is application data, not a boot-time
graphics override.

The reported Pi 3 test is recorded separately because its Raspberry Pi OS
release and architecture were not supplied: a manually configured minimal X
session produced fullscreen 1920x1080 playback, slide rotation, and survived a
service restart. Both services were enabled. That is partial hardware evidence,
but it cannot promote any release/architecture row in the matrix. Clean `.deb`
installation, local remote access, upload, and unattended reboot remain pending.

## Older and small boards evaluated

| Model | Possible userland | Evaluation |
| --- | --- | --- |
| Zero 2 W | Trixie/Bookworm arm64 or armhf | **Not targeted, plausible.** It has a 64-bit Cortex-A53 CPU like the Pi 3 generation, and the dependencies are available. Its 512 MB RAM makes armhf the safer first test. Fullscreen image decoding/scaling can cause memory pressure, and its mini-HDMI and Wi-Fi-only deployment need hardware validation. |
| Zero / Zero W | Trixie/Bookworm armhf only | **Not targeted.** The single-core ARM11 and 512 MB RAM are likely blockers for responsive web management plus 1080p Pygame/Pillow scaling. The package is labelled Debian `armhf`; Raspberry Pi OS 32-bit uses its Raspbian repository for ARMv6-capable packages, but this build has not been verified on ARMv6. No arm64 support. |
| Pi 1 | Trixie/Bookworm armhf only | **Not targeted.** Same ARMv6 CPU/package caveat as Zero; models with 256 MB are below a practical memory floor, and 512 MB models still need performance validation. No arm64 support. |
| Pi 2 rev 1.0/1.1 | armhf only | **Not targeted.** Quad-core Cortex-A7 and 1 GB RAM may be workable, but full X11/SDL/KMS and 1080p rotation must be tested. No arm64 support. |
| Pi 2 rev 1.2/1.3 | armhf; arm64 CPU capable | **Not targeted.** The Cortex-A53 CPU is 64-bit capable, but Raspberry Pi's current 64-bit image compatibility list does not include Pi 2. Use armhf for any evaluation. Hardware validation remains required. |

The app itself is compatible with the distribution Python versions in
Bullseye (3.9), Bookworm (3.11), and Trixie (3.13). Required Debian packages
are available for arm64 and armhf in those releases. That establishes an
installability target, not hardware acceptance.

## Promotion rule

Do not mark a model/release/architecture row hardware-tested until one clean
Pi has passed every item in [the acceptance checklist](acceptance-checklist.md):
package installation through APT, local web access, upload, fullscreen
1920x1080 output, slide rotation, service restart, and unattended reboot.

References:

- [Raspberry Pi OS documentation](https://www.raspberrypi.com/documentation/computers/os.html)
- [Current and legacy Raspberry Pi OS downloads and model compatibility](https://www.raspberrypi.com/software/operating-systems/)
- [Raspberry Pi 5 OS support](https://www.raspberrypi.com/products/raspberry-pi-5/)
- [Debian package search](https://packages.debian.org/)

