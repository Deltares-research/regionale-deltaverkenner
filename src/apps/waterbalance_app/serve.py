"""Serve the water balance inspector; the app runs the model for the chosen region and weather year.

    python src/apps/waterbalance_app/serve.py            # serve, open browser
    python src/apps/waterbalance_app/serve.py --port 8765 --no-browser
    python src/apps/waterbalance_app/serve.py --excel    # old way: export the Excel output in data/4-output

With a model server the app asks ``api/options`` for the regions and years and ``api/run`` for a run:

    api/run?regio=Deelregio17&jaar=1976&afregeling=1     (jaar empty = the 2018 series of the input template)

The result is the same JSON as the Excel export (``src/analyze/waterbalance.py``); runs are kept in memory.
"""

import argparse
import functools
import http.server
import json
import sys
import threading
import traceback
import webbrowser
from collections import OrderedDict
from pathlib import Path
from urllib.parse import parse_qs, urlparse

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src" / "analyze"))
import waterbalance  # noqa: E402

APP = "src/apps/waterbalance_app/"
CACHE_SIZE = 24


class NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    """Never let the browser reuse stale app/data files after an edit or re-export."""

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()


class ModelHandler(NoCacheHandler):
    """Static files plus the model API under /api/."""

    model = None                       # the waterbalance_model module, set in main()
    cache: OrderedDict = OrderedDict()
    lock = threading.Lock()            # one model run at a time

    def do_GET(self):
        url = urlparse(self.path)
        if not url.path.startswith("/api/"):
            return super().do_GET()
        try:
            if url.path == "/api/options":
                return self._json(self.model.options())
            if url.path == "/api/run":
                return self._json(self._run(parse_qs(url.query)))
            self._json({"error": f"unknown path {url.path}"}, 404)
        except (KeyError, ValueError) as e:
            self._json({"error": str(e)}, 400)
        except Exception as e:  # noqa: BLE001 - report any model error to the app
            traceback.print_exc()
            self._json({"error": f"{type(e).__name__}: {e}"}, 500)

    def _run(self, q):
        regio = q.get("regio", [""])[0]
        if regio not in {o["region"] for o in self.model.options()["regions"]}:
            raise ValueError(f"unknown region {regio!r}")
        jaar = q.get("jaar", [""])[0]
        jaar = int(jaar) if jaar else None
        afr = q.get("afregeling", [""])[0]
        afr = None if afr == "" else afr == "1"
        key = (regio, jaar, afr)
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
            print(f"model run: {regio}, {jaar or 'template 2018'}, calibration {'default' if afr is None else afr}")
            out = self.model.payload(regio, jaar, afr)
            self.cache[key] = out
            while len(self.cache) > CACHE_SIZE:
                self.cache.popitem(last=False)
            return out

    def _json(self, obj, status=200):
        body = json.dumps(obj, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        if "/api/" in str(args[0] if args else ""):
            super().log_message(fmt, *args)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--excel", action="store_true",
                    help="serve the exported Excel output (data/4-output) instead of running the model")
    ap.add_argument("--export", action="store_true", help="with --excel: re-export the Excel output to JSON first")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()

    if a.excel:
        if a.export or not (waterbalance.DEFAULT_OUT_DIR / "index.json").exists():
            rc = waterbalance.main([])
            if rc == 2:
                sys.exit("No model output found in data/4-output (or its dated folders).")
            if rc:
                print("WARNING: closure / consistency checks failed - see above; the app shows details.")
        handler_cls = NoCacheHandler
    else:
        import waterbalance_model  # noqa: E402 - imports the model (src/model)
        ModelHandler.model = waterbalance_model
        waterbalance_model.options()   # read the inputs once, so errors show here
        handler_cls = ModelHandler

    handler = functools.partial(handler_cls, directory=str(REPO))
    srv = None
    for port in [a.port, *range(8050, 8060), 0]:  # fall back if the port is taken or reserved
        try:
            srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
            break
        except OSError:
            continue
    url = f"http://127.0.0.1:{srv.server_address[1]}/{APP}"
    print(f"\nServing water balance inspector at {url}  "
          f"({'exported Excel output' if a.excel else 'runs the model'}; Ctrl+C to stop)")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
