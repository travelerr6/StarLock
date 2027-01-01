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
  --hidden-import drift --hidden-import server \
  --collect-submodules skimage.registration \
  --add-data "$P/starlock/ui/dist:dist" \
  --distpath "$P/app" --workpath "$P/build/work" --specpath "$P/build" \
  "$P/starlock/desktop.py"
echo
echo "Built: $P/app/StarLock.app  (drag it to Applications if you like)"
