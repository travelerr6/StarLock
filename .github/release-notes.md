## What's new in v0.1.2

- New interface with four themes (Settings → Theme) and a new app icon
- Live view of the star's path while a run is measuring
- History: every run is saved and can be reopened, grouped by night
- Location: no more endless "Finding your location…" when macOS can't answer

## Download

| Your Mac | File |
|---|---|
| Apple Silicon (M1, M2, M3, M4…) | `StarLock-…-mac-apple-silicon.zip` |
| Intel | `StarLock-…-mac-intel.zip` |

Not sure? Apple menu → About This Mac: "Chip: Apple M…" means Apple Silicon; "Processor: Intel" means Intel.

## Install

1. Unzip and drag **StarLock** into **Applications**.
2. Open it. macOS will say it can't verify the app, because StarLock is free and open source, not signed through Apple's paid developer programme.
3. Go to **System Settings → Privacy & Security**, scroll down, and click **Open Anyway** next to StarLock. You only need to do this once.
4. Allow **Location Services** when asked: StarLock uses your location to work out where the star is in your sky. It never leaves your Mac.

## Use

1. **Calibrate:** record a 30–60 s clip of a bright star with the RA motor **off**, choose the folder, and run.
2. **Measure:** record 10–20 min of the same star with the motor **on**, and run.
3. **Fix:** the report tells you which way to turn the mount, whether the motor is fast or slow, and when the worm gear lurches.

Frames must be DNG files. StarLock reads each frame's capture time from its EXIF, or from the file name if it has one (e.g. `…_01-Jan-2027_00.32.44.073.DNG`).

## License

StarLock is free software under the [GNU GPL v3](https://github.com/travelerr6/StarLock/blob/main/LICENSE).
