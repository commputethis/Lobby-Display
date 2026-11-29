#!/bin/bash
set -euo pipefail

ROOT_DIR=$(cd "$(dirname "$0")" && pwd)
umask 022
VERSION=$(sed -n 's/^VERSION="\([^"]*\)"/\1/p' "$ROOT_DIR/build.sh" | head -n 1)
REQUESTED_ARCH=${1:-all}
OUTPUT_DIR="$ROOT_DIR/dist"

case "$REQUESTED_ARCH" in
    all) ARCHES=(arm64 armhf) ;;
    arm64|armhf) ARCHES=("$REQUESTED_ARCH") ;;
    *) echo "Usage: $0 [all|arm64|armhf]" >&2; exit 2 ;;
esac

if [ -z "$VERSION" ]; then
    echo "Unable to read VERSION from build.sh" >&2
    exit 1
fi
if ! command -v dpkg-deb >/dev/null 2>&1; then
    echo "dpkg-deb is required (install dpkg-dev)." >&2
    exit 1
fi

SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-$(git -C "$ROOT_DIR" log -1 --format=%ct 2>/dev/null || date +%s)}
export SOURCE_DATE_EPOCH
mkdir -p "$OUTPUT_DIR"

for arch in "${ARCHES[@]}"; do
    stage=$(mktemp -d)
    trap 'rm -rf "$stage"' EXIT

    install -d -m 0755 "$stage/DEBIAN" "$stage/usr/bin" \
        "$stage/usr/lib/lobby-display/templates" \
        "$stage/usr/lib/systemd/system" "$stage/etc/default" \
        "$stage/usr/share/doc/lobby-display" "$stage/usr/share/man/man1"

    sed -e "s/@VERSION@/$VERSION/g" -e "s/@ARCH@/$arch/g" \
        "$ROOT_DIR/packaging/debian/control.in" > "$stage/DEBIAN/control"
    printf '/etc/default/lobby-display\n' > "$stage/DEBIAN/conffiles"
    for script in preinst postinst prerm postrm; do
        install -m 0755 "$ROOT_DIR/packaging/debian/$script" "$stage/DEBIAN/$script"
    done

    install -m 0755 "$ROOT_DIR/packaging/debian/lobby-display" "$stage/usr/bin/lobby-display"
    install -m 0755 "$ROOT_DIR/packaging/debian/start-display" "$stage/usr/lib/lobby-display/start-display"
    install -m 0755 "$ROOT_DIR/packaging/debian/xclient" "$stage/usr/lib/lobby-display/xclient"
    install -m 0644 "$ROOT_DIR"/src/{app,display,mdns,managed,content}.py \
        "$stage/usr/lib/lobby-display/"
    install -m 0644 "$ROOT_DIR"/src/templates/* "$stage/usr/lib/lobby-display/templates/"
    if [ -d "$ROOT_DIR/src/static" ]; then
        cp -a "$ROOT_DIR/src/static" "$stage/usr/lib/lobby-display/"
    fi
    install -m 0644 "$ROOT_DIR/packaging/debian/lobby-web.service" \
        "$ROOT_DIR/packaging/debian/lobby-display.service" "$ROOT_DIR/packaging/debian/lobby-sync.service" \
        "$stage/usr/lib/systemd/system/"
    install -m 0644 "$ROOT_DIR/packaging/debian/lobby-display.default" "$stage/etc/default/lobby-display"
    install -m 0644 "$ROOT_DIR/LICENSE" "$stage/usr/share/doc/lobby-display/copyright"
    gzip -n -9 < "$ROOT_DIR/packaging/debian/changelog" > \
        "$stage/usr/share/doc/lobby-display/changelog.gz"
    gzip -n -9 < "$ROOT_DIR/packaging/debian/lobby-display.1" > \
        "$stage/usr/share/man/man1/lobby-display.1.gz"
    install -m 0644 "$ROOT_DIR/docs/compatibility.md" "$ROOT_DIR/docs/acceptance-checklist.md" \
        "$ROOT_DIR/docs/deployment-plan.md" "$ROOT_DIR/docs/central-management.md" \
        "$stage/usr/share/doc/lobby-display/"

    find "$stage" -print0 | xargs -0 touch --no-dereference --date="@$SOURCE_DATE_EPOCH"
    output="$OUTPUT_DIR/lobby-display_${VERSION}_${arch}.deb"
    dpkg-deb --root-owner-group --build "$stage" "$output"
    rm -rf "$stage"
    trap - EXIT
    echo "Built $output"
done
