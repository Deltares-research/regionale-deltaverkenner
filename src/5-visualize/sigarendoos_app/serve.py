"""Export the sigarendoos workbooks to JSON (if needed) and serve the sigarendoos water demand app.

    python src/5-visualize/sigarendoos_app/serve.py            # export if missing, serve, open browser
    python src/5-visualize/sigarendoos_app/serve.py --export   # always re-export first
    python src/5-visualize/sigarendoos_app/serve.py --port 8765 --no-browser
"""

import argparse
import functools
import http.server
import sys
import webbrowser
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src" / "4-analyze"))
import sigarendoos  # noqa: E402

APP = "src/5-visualize/sigarendoos_app/"


class NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    """Never let the browser reuse stale app/data files after an edit or re-export."""

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8767)
    ap.add_argument("--export", action="store_true", help="re-export the workbooks to JSON before serving")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()

    if a.export or not (sigarendoos.DEFAULT_OUT_DIR / sigarendoos.OUT_NAME).exists():
        rc = sigarendoos.main([])
        if rc == 2:
            sys.exit("No sigarendoos workbooks found in data/4-output (or its dated folders).")
        if rc:
            print("WARNING: workbook checks failed - see above; the Checks tab shows details.")

    handler = functools.partial(NoCacheHandler, directory=str(REPO))
    srv = None
    for port in [a.port, *range(8060, 8070), 0]:  # fall back if the port is taken or reserved
        try:
            srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
            break
        except OSError:
            continue
    url = f"http://127.0.0.1:{srv.server_address[1]}/{APP}"
    print(f"\nServing sigarendoos water demand app at {url}  (Ctrl+C to stop)")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
