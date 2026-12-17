"""Export the sensitivity workbooks to JSON (if needed) and serve the sensitivity water balance app.

    python src/5-visualize/gevoeligheid_balans_app/serve.py            # export if missing, serve, open browser
    python src/5-visualize/gevoeligheid_balans_app/serve.py --export   # always re-export first
    python src/5-visualize/gevoeligheid_balans_app/serve.py --port 8765 --no-browser
"""

import argparse
import functools
import http.server
import sys
import webbrowser
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src" / "4-analyze"))
import gevoeligheid_balans as gb  # noqa: E402

APP = "src/5-visualize/gevoeligheid_balans_app/"


class NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    """Never let the browser reuse stale app/data files after an edit or re-export."""

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8768)
    ap.add_argument("--export", action="store_true", help="re-export the workbooks to JSON before serving")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()

    if a.export or not (gb.DEFAULT_OUT_DIR / gb.OUT_NAME).exists():
        rc = gb.main([])
        if rc == 2:
            sys.exit("No sensitivity workbooks found in the dated folders of data/4-output.")
        if rc:
            print("WARNING: checks failed - see above; the Checks tab shows details.")

    handler = functools.partial(NoCacheHandler, directory=str(REPO))
    srv = None
    for port in [a.port, *range(8070, 8080), 0]:  # fall back if the port is taken or reserved
        try:
            srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
            break
        except OSError:
            continue
    url = f"http://127.0.0.1:{srv.server_address[1]}/{APP}"
    print(f"\nServing the sensitivity water balance app at {url}  (Ctrl+C to stop)")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
