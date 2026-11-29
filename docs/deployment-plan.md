# Deployment plan

## Phase 1: standalone Debian package

Ship `arm64` and `armhf` Debian packages for Raspberry Pi OS Lite. APT owns
runtime dependency resolution, systemd owns unattended web/player startup, and
the package owns a minimal X11 session for HDMI. Existing local state remains
under `/opt/lobby-display`; the AppImage remains available for established
deployments.

Hardware acceptance is tracked independently for each board, OS release, and
architecture in the [compatibility matrix](compatibility.md) and
[acceptance checklist](acceptance-checklist.md).

## Phase 2: optional central management

Docker Compose deploys the manager with persistent media and enrollment.
Staff can assign published playlist revisions to individual displays or
bulk selections. Bitfocus Companion uses a dedicated assignment token.
Enrolled displays pull updates over HTTPS, activate complete local copies,
and report application after rendering. Local operation resumes on unenrollment.
See the [central management guide](central-management.md) for deployment,
enrollment, backup, and offline recovery. Scheduling, timed overrides, and saved
display groups are deferred.

## Phase 3: ready-to-flash Lite image (not implemented)

Offer a Raspberry Pi OS Lite image for new displays. Build it from the exact
same released `.deb` and its APT dependencies rather than maintaining a second
application installation path. Image automation should preinstall and enable
the services, expand storage on first boot, and expose only image-time settings
that cannot reasonably be selected after boot.

The image release process must record its Raspberry Pi OS base, package
version, architecture, checksum, and reproduction instructions, then run the
same clean-Pi acceptance checklist used for package installs.
