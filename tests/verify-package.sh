#!/bin/bash
set -euo pipefail

ROOT_DIR=$(cd "$(dirname "$0")/.." && pwd)
VERSION=$(sed -n 's/^VERSION="\([^"]*\)"/\1/p' "$ROOT_DIR/build.sh" | head -n 1)

for arch in arm64 armhf; do
    package="$ROOT_DIR/dist/lobby-display_${VERSION}_${arch}.deb"
    test -f "$package"
    test "$(dpkg-deb -f "$package" Architecture)" = "$arch"
    test "$(dpkg-deb -f "$package" Version)" = "$VERSION"
    dpkg-deb -f "$package" Depends | grep -q 'python3-pygame'
    dpkg-deb -f "$package" Depends | grep -q 'xserver-xorg-core'
    control_dir=$(mktemp -d)
    dpkg-deb -e "$package" "$control_dir"
    grep -q '^/etc/default/lobby-display$' \
        "$control_dir/conffiles"
    rm -rf "$control_dir"

    listing=$(dpkg-deb --contents "$package")
    grep -q './usr/lib/systemd/system/lobby-web.service' <<<"$listing"
    grep -q './usr/lib/systemd/system/lobby-display.service' <<<"$listing"
    grep -q './usr/lib/systemd/system/lobby-sync.service' <<<"$listing"
    grep -q './usr/lib/lobby-display/managed.py' <<<"$listing"
    grep -q './usr/lib/lobby-display/content.py' <<<"$listing"
    grep -q './usr/lib/lobby-display/app.py' <<<"$listing"
    grep -q './usr/lib/lobby-display/display.py' <<<"$listing"
    grep -q './etc/default/lobby-display' <<<"$listing"
done

echo "Package metadata and contents verified."
