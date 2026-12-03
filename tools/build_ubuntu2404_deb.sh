#!/bin/bash
# Build on Ubuntu 24.04 with python3-pip and dpkg installed.
# An optional architecture permits cross-building; native builds are tested in CI.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
ARCH=${1:-$(dpkg --print-architecture)}
case "$ARCH" in
    amd64) MACHINE=x86_64 ;;
    arm64) MACHINE=aarch64 ;;
    *) echo "Unsupported architecture: $ARCH" >&2; exit 1 ;;
esac
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' pixelpickle/__init__.py)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
DEST=$WORK/root
mkdir -p "$DEST/opt/pixelpickle/vendor" "$DEST/DEBIAN" "$ROOT/dist"

# Only binary wheels compatible with Ubuntu 24.04's glibc and Python 3.12.
# Cross-built packages must never silently include host-architecture wheels.
PLATFORMS=(--platform "manylinux2014_$MACHINE")
for ((minor=17; minor<=39; minor++)); do
    PLATFORMS+=(--platform "manylinux_2_${minor}_$MACHINE")
done
python3 -m pip install --only-binary=:all: --no-compile --no-warn-script-location \
    --python-version 3.12 --implementation cp --abi cp312 --abi abi3 \
    "${PLATFORMS[@]}" --target "$DEST/opt/pixelpickle/vendor" \
    -r packaging/ubuntu24.04/requirements.txt
cp -r pixelpickle "$DEST/opt/pixelpickle/"
find "$DEST/opt/pixelpickle" -name __pycache__ -type d -prune -exec rm -rf {} +
install -Dm755 packaging/ubuntu24.04/launcher "$DEST/usr/bin/pixelpickle"
install -Dm644 packaging/pixelpickle.desktop "$DEST/usr/share/applications/pixelpickle.desktop"
for size in 16 32 48 64 128 256; do
    install -Dm644 "pixelpickle/data/icons/pixelpickle-$size.png" \
        "$DEST/usr/share/icons/hicolor/${size}x${size}/apps/pixelpickle.png"
done
install -Dm644 LICENSE "$DEST/usr/share/doc/pixelpickle/copyright"
install -Dm644 packaging/ubuntu24.04/requirements.txt "$DEST/usr/share/doc/pixelpickle/bundled-qt.txt"
# Keep the wheel metadata, licenses and Qt license files inside vendor.
sed -e "s/@VERSION@/$VERSION/" -e "s/@ARCH@/$ARCH/" \
    packaging/ubuntu24.04/control.in > "$DEST/DEBIAN/control"
echo "Installed-Size: $(du -sk "$DEST/opt" "$DEST/usr" | awk '{sum += $1} END {print sum}')" >> "$DEST/DEBIAN/control"
dpkg-deb --root-owner-group -Zxz -z6 --threads-max=2 --build "$DEST" \
    "$ROOT/dist/pixelpickle_${VERSION}-2ubuntu24.04_${ARCH}.deb"
