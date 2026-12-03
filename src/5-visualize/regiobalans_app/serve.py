"""Export the regional summary output to JSON (if needed) and serve the regional water balance app.

    python src/5-visualize/regiobalans_app/serve.py            # export if missing, serve, open browser
    python src/5-visualize/regiobalans_app/serve.py --export   # always re-export first
    python src/5-visualize/regiobalans_app/serve.py --port 8765 --no-browser
"""

import argparse
import functools
import http.server
import sys
import webbrowser
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src" / "4-analyze"))
import regiobalans  # noqa: E402

APP = "src/5-visualize/regiobalans_app/"


class NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    """Never let the browser reuse stale app/data files after an edit or re-export."""

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--export", action="store_true", help="re-export the Excel output to JSON before serving")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()

    if a.export or not (regiobalans.DEFAULT_OUT_DIR / regiobalans.OUT_NAME).exists():
        rc = regiobalans.main([])
        if rc == 2:
            sys.exit("No model output found in data/4-output (or its dated folders).")
        if rc:
            print("WARNING: consistency checks failed - see above; the Checks tab shows details.")

    handler = functools.partial(NoCacheHandler, directory=str(REPO))
    srv = None
    for port in [a.port, *range(8060, 8070), 0]:  # fall back if the port is taken or reserved
        try:
            srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
            break
        except OSError:
            continue
    url = f"http://127.0.0.1:{srv.server_address[1]}/{APP}"
    print(f"\nServing regional water balance app at {url}  (Ctrl+C to stop)")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
