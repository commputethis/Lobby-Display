# Deployment plan

## Phase 1: standalone Debian package (this change)

Ship `arm64` and `armhf` Debian packages for Raspberry Pi OS Lite. APT owns
runtime dependency resolution, systemd owns unattended web/player startup, and
the package owns a minimal X11 session for HDMI. Existing local state remains
under `/opt/lobby-display`; the AppImage remains available for established
deployments.

Hardware acceptance is tracked independently for each board, OS release, and
architecture in the [compatibility matrix](compatibility.md) and
[acceptance checklist](acceptance-checklist.md).

## Phase 2: optional central management (not implemented)

Add opt-in enrollment with a central manager. A Pi must remain fully usable
through its existing local web application before, during, and after enrollment.
The manager may assign playlists and receive device status, but playback must
not depend on continuous manager or network availability.

The device-side design must:

- download media to local storage and verify a complete assignment before
  switching the active playlist;
- keep playing the last complete local playlist while offline or while the
  manager is unavailable;
- report health, active assignment, content version, and last contact when a
  connection is available;
- preserve local recovery and unenrollment paths;
- define authentication, authorization, update integrity, storage limits, and
  conflict behavior before implementation.

Phase 2 must be optional and must not weaken Phase 1 standalone behavior.

## Phase 3: ready-to-flash Lite image (not implemented)

Offer a Raspberry Pi OS Lite image for new displays. Build it from the exact
same released `.deb` and its APT dependencies rather than maintaining a second
application installation path. Image automation should preinstall and enable
the services, expand storage on first boot, and expose only image-time settings
that cannot reasonably be selected after boot.

The image release process must record its Raspberry Pi OS base, package
version, architecture, checksum, and reproduction instructions, then run the
same clean-Pi acceptance checklist used for package installs.
