#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"
mkdir -p "$APP_DIR" "$ICON_DIR"

SRC_ICON="$REPO_ROOT/macOS/Sources/Assets.xcassets/AppIcon.appiconset/icon_256x256.png"
if [[ -f "$SRC_ICON" ]]; then
  cp "$SRC_ICON" "$ICON_DIR/dtss-terminal.png"
fi

cat > "$APP_DIR/dtss-terminal.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=DTSS Terminal
Comment=Dartmouth Time-Sharing System (1979/80 DTSS & 1965 GE-265) CRT & Model 33 Teletype
Exec="$REPO_ROOT/linux/dtss-terminal.sh"
Icon=dtss-terminal
Terminal=false
Categories=System;TerminalEmulator;Education;
Keywords=DTSS;GE-265;BASIC;ALGOL;XPL;Teletype;Dartmouth;
EOF

chmod +x "$APP_DIR/dtss-terminal.desktop"
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
fi

echo "Installed $APP_DIR/dtss-terminal.desktop"
