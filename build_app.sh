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
# macOS only shows the location prompt if the app says why it wants the location
PL="$P/app/StarLock.app/Contents/Info.plist"
WHY="StarLock uses your location to work out where the star is in your sky (hour angle and altitude). It stays on this Mac."
/usr/libexec/PlistBuddy -c "Add :NSLocationUsageDescription string $WHY" "$PL" 2>/dev/null || /usr/libexec/PlistBuddy -c "Set :NSLocationUsageDescription $WHY" "$PL"
/usr/libexec/PlistBuddy -c "Add :NSLocationWhenInUseUsageDescription string $WHY" "$PL" 2>/dev/null || /usr/libexec/PlistBuddy -c "Set :NSLocationWhenInUseUsageDescription $WHY" "$PL"
codesign --force --deep --sign - "$P/app/StarLock.app"    # re-seal after editing Info.plist
echo
echo "Built: $P/app/StarLock.app  (drag it to Applications if you like)"
