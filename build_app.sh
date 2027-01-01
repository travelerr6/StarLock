#!/bin/bash
# Build StarLock.app (into ./app/). Run from anywhere:  ./build_app.sh
#  1. Vite builds the screens into starlock/ui/dist
#  2. PyInstaller copies Python, numpy/scipy/rawpy/..., drift.py, the engine and the screens into one .app
set -e
cd "$(dirname "$0")"
P="$PWD"
(cd starlock/ui && npm run build)
.venv/bin/pyinstaller --noconfirm --windowed --name StarLock \
  --icon "$P/starlock/icon/StarLock.icns" \
  --osx-bundle-identifier app.starlock.desktop \
  --paths "$P" --paths "$P/starlock" \
  --hidden-import drift --hidden-import server --hidden-import CoreLocation --hidden-import PyObjCTools.AppHelper \
  --collect-submodules skimage.registration \
  --add-data "$P/starlock/ui/dist:dist" \
  --distpath "$P/app" --workpath "$P/build/work" --specpath "$P/build" \
  "$P/starlock/desktop.py"
# Info.plist entries PyInstaller doesn't set (add each one, or change it if it's already there)
PL="$P/app/StarLock.app/Contents/Info.plist"
plist() { /usr/libexec/PlistBuddy -c "Add :$1 string $2" "$PL" 2>/dev/null || /usr/libexec/PlistBuddy -c "Set :$1 $2" "$PL"; }
WHY="StarLock uses your location to work out where the star is in your sky (hour angle and altitude). It stays on this Mac."
plist NSLocationUsageDescription "$WHY"            # macOS only shows the location prompt if the app says why
plist NSLocationWhenInUseUsageDescription "$WHY"
plist CFBundleShortVersionString "${VERSION:-0.0.0-dev}"   # version in Get Info (the release workflow sets it from the tag)
plist CFBundleVersion "${VERSION:-0.0.0}"
codesign --force --deep --sign - "$P/app/StarLock.app"    # re-seal after editing Info.plist
echo
echo "Built: $P/app/StarLock.app  (drag it to Applications if you like)"
