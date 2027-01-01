#!/bin/bash
# Render icon.html to StarLock.icns (needs Google Chrome; macOS's sips and iconutil do the rest).
set -euo pipefail
cd "$(dirname "$0")"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

"$CHROME" --headless=new --disable-gpu --hide-scrollbars --default-background-color=00000000 \
  --window-size=1024,1024 --screenshot="$PWD/icon_1024.png" "file://$PWD/icon.html" 2>/dev/null

rm -rf StarLock.iconset && mkdir StarLock.iconset
for s in 16 32 128 256 512; do
  sips -z $s $s icon_1024.png --out StarLock.iconset/icon_${s}x${s}.png >/dev/null
  sips -z $((s*2)) $((s*2)) icon_1024.png --out StarLock.iconset/icon_${s}x${s}@2x.png >/dev/null
done
iconutil -c icns StarLock.iconset -o StarLock.icns
echo "Made $(pwd)/StarLock.icns"
