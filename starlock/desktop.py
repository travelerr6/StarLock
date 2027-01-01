#!/usr/bin/env python3
"""StarLock, the Mac app. This file is where it starts.

    .venv/bin/python starlock/desktop.py     # run it without building
    ./build_app.sh                           # build app/StarLock.app

How it works:
  - server.py runs on a background thread, on a free port that only this Mac can reach.
  - pywebview opens a native macOS window and draws the screens from ui/ inside it with WebKit
    (the engine macOS uses for all web-style views): no browser, no address bar, its own Dock icon.
  - The page can call Python directly through `window.pywebview.api`: here, to open the real
    macOS folder picker, so frames can stay wherever you keep them.
  - drift.py still runs as a separate process (so a crash can't take the window down). Inside the
    built app there is no separate Python, so the app starts a second copy of itself with --drift,
    and that copy runs drift.main() instead of opening a window.
  - Location: at launch it asks macOS (Location Services, the same source Maps uses) where this Mac
    is, once the user has allowed it. See Locator below.
  - Working on the screens: run `npm run dev` in starlock/ui, then start this file with STARLOCK_DEV=1.
    The window then shows Vite's live-reloading copy, and edits appear as you save.
"""
import os
import socket
import sys
import threading
import time

if len(sys.argv) > 1 and sys.argv[1] == "--drift":
    # second copy of the app, started by server.py: behave exactly like `python drift.py ...`
    sys.argv = ["drift.py", *sys.argv[2:]]
    sys.stdout.reconfigure(line_buffering=True)      # send each line at once, for the progress bar
    import drift
    drift.main()
    sys.exit(0)

DEV = bool(os.environ.get("STARLOCK_DEV"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import webview                                       # noqa: E402
import server                                       # noqa: E402


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Locator:
    """Asks macOS where this Mac is, through CoreLocation (Apple's location framework).

    The first time, macOS shows "StarLock would like to use your location" (the text comes from
    NSLocationUsageDescription in the app's Info.plist, added by build_app.sh). Answers arrive later
    as calls on the delegate, on the main thread, so start() must run there too.
    Each launch refreshes the position; if it fails (no Wi-Fi at a dark site), the last one is kept.
    """

    def __init__(self):
        import CoreLocation as CL
        from Foundation import NSObject
        self.CL = CL

        class Delegate(NSObject):
            def locationManager_didUpdateLocations_(_, mgr, locations):
                c = locations[-1].coordinate()
                server.save_site(c.latitude, c.longitude, "mac")
                server.LOCATE["state"] = "ok"
                mgr.stopUpdatingLocation()

            def locationManager_didFailWithError_(_, mgr, error):
                # code 1 = the user said no (or Location Services is off); others = no fix right now
                server.LOCATE["state"] = "denied" if error.code() == 1 else "failed"

            def locationManagerDidChangeAuthorization_(_, mgr):
                self._ask()

        self.delegate = Delegate.alloc().init()
        self.mgr = CL.CLLocationManager.alloc().init()
        self.mgr.setDelegate_(self.delegate)
        self.mgr.setDesiredAccuracy_(CL.kCLLocationAccuracyKilometer)   # plenty for the sky

    def _ask(self):
        from Foundation import NSBundle
        if not NSBundle.mainBundle().objectForInfoDictionaryKey_("NSLocationUsageDescription"):
            # Running from the terminal (plain Python, not StarLock.app): macOS only answers apps that
            # say why they want the location (Info.plist), so it would stay silent. Say so at once.
            server.LOCATE["state"] = "unavailable"
            return
        CL, st = self.CL, self.mgr.authorizationStatus()
        if st == CL.kCLAuthorizationStatusNotDetermined:
            server.LOCATE["state"] = "searching"
            self.mgr.requestWhenInUseAuthorization()    # shows the permission prompt once
        elif st in (CL.kCLAuthorizationStatusDenied, CL.kCLAuthorizationStatusRestricted):
            server.LOCATE["state"] = "denied"
        else:
            server.LOCATE["state"] = "searching"
            self.mgr.requestLocation()                  # one fix, then the delegate is called

    def start(self):
        """Safe to call from any thread: the request is handed to the main thread."""
        from PyObjCTools import AppHelper
        AppHelper.callAfter(self._ask)
        timer = threading.Timer(20, self._give_up)
        timer.daemon = True          # a waiting timer must not keep the app alive after the window closes
        timer.start()

    def _give_up(self):
        # no answer after 20 s (no Wi-Fi, or the permission prompt is hidden behind a window):
        # let the user type it in. If macOS answers later, the delegate still saves the real fix.
        if server.LOCATE["state"] == "searching":
            server.LOCATE["state"] = "failed"


class Api:
    """Everything in here can be called from the page's JavaScript as window.pywebview.api.<name>()."""

    def pick_folder(self):
        kind = getattr(getattr(webview, "FileDialog", None), "FOLDER", None) or webview.FOLDER_DIALOG
        chosen = webview.windows[0].create_file_dialog(kind)
        if not chosen:
            return None
        path = chosen[0] if isinstance(chosen, (list, tuple)) else chosen
        return server.add_folder(path)


def main():
    port = 5000 if DEV else free_port()               # Vite's dev proxy expects 5000
    threading.Thread(target=lambda: server.app.run(host="127.0.0.1", port=port, threaded=True,
                                                   use_reloader=False), daemon=True).start()
    for _ in range(100):                             # wait until the server answers (max ~5 s)
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.05)
    try:
        locator = Locator()
        server.locate_again = locator.start
        locator.start()                              # runs once the window's event loop starts
    except Exception as e:                           # no CoreLocation: the user can type it in
        print("location services unavailable:", e)
    url = "http://localhost:5173/" if DEV else f"http://127.0.0.1:{port}/"
    webview.create_window("StarLock", url, js_api=Api(),
                          width=1280, height=900, min_size=(900, 640), background_color="#05070d")
    webview.start()                                  # returns when the window is closed
    # Closing the window ends the app: stop any run still going, then leave at once. A normal
    # Python exit would first wait for every background thread and tidy up numpy, scipy and the
    # rest, which is slow and does nothing useful here. Finished runs are already saved on disk.
    server.stop_all()
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
