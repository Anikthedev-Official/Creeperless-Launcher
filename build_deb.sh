#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG_NAME="creeperless-launcher"
VERSION="0.0.1-beta"
ARCH="all"
STAGE_DIR="$SCRIPT_DIR/build/${PKG_NAME}_${VERSION}_${ARCH}"
OUT_DIR="$SCRIPT_DIR/dist"
DEB_PATH="$OUT_DIR/${PKG_NAME}_${VERSION}_${ARCH}.deb"

rm -rf "$STAGE_DIR"
mkdir -p \
    "$STAGE_DIR/DEBIAN" \
    "$STAGE_DIR/opt/$PKG_NAME" \
    "$STAGE_DIR/usr/local/bin" \
    "$STAGE_DIR/usr/share/applications" \
    "$STAGE_DIR/usr/share/pixmaps" \
    "$OUT_DIR"

# Copy application files
cp "$SCRIPT_DIR/mc_gui.py" "$SCRIPT_DIR/mc_core.py" "$SCRIPT_DIR/mc.sh" "$STAGE_DIR/opt/$PKG_NAME/"
cp "$SCRIPT_DIR/background.png" "$SCRIPT_DIR/banner.png" "$SCRIPT_DIR/icon.png" "$STAGE_DIR/opt/$PKG_NAME/"
cp -r "$SCRIPT_DIR/helpers" "$SCRIPT_DIR/utils" "$SCRIPT_DIR/images" "$STAGE_DIR/opt/$PKG_NAME/"

# Clean up any __pycache__ or .pyc files in staging
find "$STAGE_DIR/opt/$PKG_NAME" -type d -name "__pycache__" -exec rm -rf {} +
find "$STAGE_DIR/opt/$PKG_NAME" -type f -name "*.pyc" -delete

# Icon
cp "$SCRIPT_DIR/icon.png" "$STAGE_DIR/usr/share/pixmaps/${PKG_NAME}.png"

# CLI / GUI launcher wrapper
cat > "$STAGE_DIR/usr/local/bin/$PKG_NAME" <<'EOF'
#!/usr/bin/env bash
cd /opt/creeperless-launcher
if [ $# -eq 0 ]; then
    exec python3 mc_gui.py
else
    exec bash mc.sh "$@"
fi
EOF
chmod 0755 "$STAGE_DIR/usr/local/bin/$PKG_NAME"

# Desktop entry
cat > "$STAGE_DIR/usr/share/applications/${PKG_NAME}.desktop" <<EOF
[Desktop Entry]
Name=CreeperLess Launcher
Comment=Custom Python Minecraft Launcher
Exec=/usr/local/bin/$PKG_NAME
Icon=$PKG_NAME
Terminal=false
Type=Application
Categories=Game;
EOF

# Debian control file
cat > "$STAGE_DIR/DEBIAN/control" <<EOF
Package: $PKG_NAME
Version: $VERSION
Section: games
Priority: optional
Architecture: $ARCH
Depends: python3, python3-tk
Recommends: python3-pil, python3-pil.imagetk, default-jre
Maintainer: Mustakim <mustakim@localhost>
Description: Custom Python Minecraft Launcher
 A lightweight Tkinter-based Minecraft launcher with profile management,
 version/OptiFine installation, and cross-platform support.
EOF

chmod 0755 "$STAGE_DIR/DEBIAN"
dpkg-deb --build --root-owner-group "$STAGE_DIR" "$DEB_PATH"
echo "Built: $DEB_PATH"
