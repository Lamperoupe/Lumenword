#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

echo "[1/4] Setting up Python virtual environment..."
python3 -m venv .venv_mac
source .venv_mac/bin/activate
pip install --upgrade pip
pip install -r requirements.txt pyinstaller

echo "[2/4] Generating macOS .icns icon..."
python packaging/generate_icons.py
ICONSET_DIR="packaging/LumenWord.iconset"
rm -rf "$ICONSET_DIR"
mkdir -p "$ICONSET_DIR"
for sz in 16 32 64 128 256 512; do
  sips -z $sz $sz packaging/icon.png --out "$ICONSET_DIR/icon_${sz}x${sz}.png" >/dev/null
  dbl=$((sz * 2))
  if [ "$dbl" -le 512 ]; then
    sips -z $dbl $dbl packaging/icon.png --out "$ICONSET_DIR/icon_${sz}x${sz}@2x.png" >/dev/null
  fi
done
iconutil -c icns "$ICONSET_DIR" -o packaging/icon.icns
rm -rf "$ICONSET_DIR"

echo "[3/4] Building LumenWord.app via PyInstaller..."
pyinstaller --noconfirm --clean packaging/LumenWord.spec

echo "[4/4] Creating LumenWord-macOS.dmg..."
rm -f dist/LumenWord-macOS.dmg
hdiutil create -volname "LumenWord" -srcfolder "dist/LumenWord.app" -ov -format UDZO "dist/LumenWord-macOS.dmg"

echo ""
echo "[DONE] macOS build ready:"
echo "  App: dist/LumenWord.app"
echo "  DMG: dist/LumenWord-macOS.dmg"
echo "  Note: First launch requires granting Accessibility permission in System Settings -> Privacy & Security -> Accessibility."
