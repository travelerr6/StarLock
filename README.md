# StarLock

A Mac app for drift alignment in phone-at-eyepiece astrophotography. From two short DNG clips of one
star, it measures the polar-alignment error, the RA motor's speed and the worm-gear lurch, and tells
you which way to turn the mount.

## Setup
```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
(cd starlock/ui && npm ci)
```

## Build and run
```
./build_app.sh                       # builds app/StarLock.app (about 2 min, 124 MB)
open app/StarLock.app                # or drag it into Applications
```
The observing location is found automatically: from GPS in the frames if the camera saved it,
otherwise from the Mac's Location Services (macOS asks once). The last position is kept for nights
without Wi-Fi, and it can be typed in from the top bar if neither works. It never leaves the Mac.
Use "Choose…" next to a folder list to open a folder of frames. Run results are stored in
~/Library/Application Support/StarLock/. By default the app also lists the folders in
~/Desktop/drift/data; set `STARLOCK_DATA=/path/to/frames` to use another folder.

If macOS says the app is from an unidentified developer: right-click it → Open → Open (only once).

## Working on it
```
.venv/bin/python starlock/desktop.py                  # run the app without building

cd starlock/ui && npm run dev                          # live-reloading screens, plus in another terminal:
STARLOCK_DEV=1 .venv/bin/python starlock/desktop.py
```

## Files
- `drift.py`: the measuring engine (tracking, fits, report). Also works on its own from the command line.
- `starlock/desktop.py`: where the app starts. Opens the native window (pywebview), provides the macOS
  folder picker, and runs drift.py when started with --drift.
- `starlock/server.py`: runs drift.py for each job, reads its report and drift.csv, and works out hour angle,
  polar sensitivity, lurches and motor speed outside lurches. The star list is at the top; your location is set in the app.
- `starlock/ui/`: the screens (Vite, plain JS). `src/main.js` holds the logic and advice, `src/charts.js`
  the charts, `src/style.css` the design.
- `starlock/icon/`: the app icon (icon.html, rendered to StarLock.icns).
- `build_app.sh`: PyInstaller build.
