"""Serve the regional water balance app; the app runs the model for land use scenarios.

    python src/apps/regiobalans_app/serve.py            # serve, open browser
    python src/apps/regiobalans_app/serve.py --port 8766 --no-browser
    python src/apps/regiobalans_app/serve.py --excel    # old way: export the summary Excel output in data/4-output

API (JSON; jaar empty = the 2018 series of the input template, afregeling 1/0, empty = the template switch):

    GET  api/options                                   regions, years, land uses, management forms
    GET  api/regions?jaar=&afregeling=[&regio=A,B]     baseline of all (or some) regions, app data format
    GET  api/landuse?regio=                            baseline land use: area per soil type x land use x form
    POST api/apply     {regio, changes}                scenario land use, without running the model
    POST api/scenario  {regio, jaar, afregeling, changes}   run baseline and scenario
    POST api/full      {regio: A or [A, B], jaar, afregeling[, changes]}
                       full water balance (root zone, groundwater zone, open water; m3 per dekade) of the
                       baseline of the regions, or of the scenario of one region; from the runs kept in memory

The land use changes are described in src/analyze/regiobalans_model.py. Runs are kept in memory.
"""

import argparse
import functools
import http.server
import json
import os
import sys
import threading
import traceback
import webbrowser
from collections import OrderedDict
from pathlib import Path
from urllib.parse import parse_qs, urlparse

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src" / "analyze"))
import regiobalans  # noqa: E402

APP = "src/apps/regiobalans_app/"
CACHE_SIZE = 200


class NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    """Never let the browser reuse stale app/data files after an edit or re-export."""

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()


class Cache:
    """Results by key; a key is computed once, also when several requests ask for it at the same time."""

    def __init__(self, size):
        self.size, self.data, self.locks, self.lock = size, OrderedDict(), {}, threading.Lock()

    def get(self, key, compute):
        with self.lock:
            if key in self.data:
                self.data.move_to_end(key)
                return self.data[key]
            klock = self.locks.setdefault(key, threading.Lock())
        with klock:
            with self.lock:
                if key in self.data:
                    return self.data[key]
            value = compute()
            with self.lock:
                self.data[key] = value
                while len(self.data) > self.size:
                    self.data.popitem(last=False)
                self.locks.pop(key, None)
            return value


class ModelHandler(NoCacheHandler):
    """Static files plus the model API under /api/."""

    model = None   # the regiobalans_model module, set in main()
    cache = Cache(CACHE_SIZE)

    def do_GET(self):
        url = urlparse(self.path)
        if not url.path.startswith("/api/"):
            return super().do_GET()
        self._api(url.path, parse_qs(url.query), None)

    def do_POST(self):
        url = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError as e:
            return self._json({"error": f"invalid JSON: {e}"}, 400)
        self._api(url.path, {}, body)

    def _api(self, path, q, body):
        m = self.model
        try:
            if path == "/api/options":
                return self._json(m.options())
            if path == "/api/regions":
                jaar, afr = self._settings(q)
                names = [r for r in (q.get("regio", [""])[0].split(",")) if r] or self._regions()
                for r in names:
                    self._check_region(r)
                regions = [m.without_full(self._baseline(r, jaar, afr)) for r in names]
                return self._json({**m.header(self._year(jaar)), "regions": regions})
            if path == "/api/landuse":
                regio = self._check_region(q.get("regio", [""])[0])
                return self._json({"regio": regio, "wide": m.wide(m.baseline_rows(regio))})
            if path == "/api/full" and body is not None:
                jaar, afr = self._settings({k: [str(v) if v is not None else ""] for k, v in body.items()
                                            if k in ("jaar", "afregeling")})
                names = body.get("regio") or []
                names = [names] if isinstance(names, str) else list(names)
                for r in names:
                    self._check_region(r)
                changes = body.get("changes") or []
                if changes:
                    if len(names) != 1:
                        raise ValueError("a scenario has one region")
                    full = {names[0]: self._scenario(names[0], jaar, afr, changes)[2]["full"]}
                else:
                    full = {r: self._baseline(r, jaar, afr)["full"] for r in names}
                return self._json({"full": full})
            if path in ("/api/apply", "/api/scenario") and body is not None:
                regio = self._check_region(body.get("regio", ""))
                changes = body.get("changes") or []
                if not isinstance(changes, list):
                    raise ValueError("changes must be a list")
                base = m.baseline_rows(regio)
                rows, notes = m.apply_changes(base, changes)
                out = {"regio": regio, "wide": m.wide(rows), "notes": notes}
                if path == "/api/apply":
                    return self._json(out)
                jaar, afr = self._settings({k: [str(v) if v is not None else ""] for k, v in body.items()
                                            if k in ("jaar", "afregeling")})
                baseline = self._baseline(regio, jaar, afr)
                scen = self._scenario(regio, jaar, afr, changes, rows)[2]
                out.update(baseline=m.without_full(baseline), scenario=m.without_full(scen),
                           base_wide=m.wide(base), **m.header(self._year(jaar)))
                return self._json(out)
            self._json({"error": f"unknown request {path}"}, 404)
        except (KeyError, ValueError) as e:
            self._json({"error": str(e.args[0]) if e.args else str(e)}, 400)
        except Exception as e:  # noqa: BLE001 - report any model error to the app
            traceback.print_exc()
            self._json({"error": f"{type(e).__name__}: {e}"}, 500)

    def _regions(self):
        return [o["region"] for o in self.model.options()["regions"]]

    def _check_region(self, regio):
        if regio not in self._regions():
            raise ValueError(f"unknown region {regio!r}")
        return regio

    def _settings(self, q):
        jaar = q.get("jaar", [""])[0]
        afr = q.get("afregeling", [""])[0]
        return (int(jaar) if jaar else None), (None if afr == "" else afr in ("1", "true", "True"))

    def _year(self, jaar):
        return self.model.wm.TEMPLATE_YEAR if jaar is None else jaar

    def _baseline(self, regio, jaar, afr):
        if jaar is not None and not next(o for o in self.model.options()["regions"] if o["region"] == regio)["years"]:
            raise ValueError(f"{regio} has no weather series for {jaar} (only the 2018 template)")

        def compute():
            print(f"baseline run: {regio}, {jaar or 'template 2018'}")
            return self.model.run_entry(regio, jaar, afr)
        return self.cache.get(("baseline", regio, jaar, afr), compute)

    def _scenario(self, regio, jaar, afr, changes, rows=None):
        """(rows, notes, entry) of a scenario run, kept in memory."""
        notes = []
        if rows is None:
            rows, notes = self.model.apply_changes(self.model.baseline_rows(regio), changes)
        key = ("scenario", regio, jaar, afr, json.dumps(changes, sort_keys=True))

        def compute():
            print(f"scenario run: {regio}, {jaar or 'template 2018'}, {len(changes)} change(s)")
            return self.model.run_entry(regio, jaar, afr, rows=rows, name=self.model.SCENARIO)
        return rows, notes, self.cache.get(key, compute)

    def _json(self, obj, status=200):
        body = json.dumps(obj, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        if "/api/" in str(args[0] if args else "") and "/api/apply" not in str(args[0]):
            super().log_message(fmt, *args)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--excel", action="store_true",
                    help="serve the exported summary Excel output (data/4-output) instead of running the model")
    ap.add_argument("--export", action="store_true", help="with --excel: re-export the Excel output to JSON first")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()

    if a.excel:
        if a.export or not (regiobalans.DEFAULT_OUT_DIR / regiobalans.OUT_NAME).exists():
            rc = regiobalans.main([])
            if rc == 2:
                sys.exit("No model output found in data/4-output (or its dated folders).")
            if rc:
                print("WARNING: consistency checks failed - see above; the Checks tab shows details.")
        handler_cls = NoCacheHandler
    else:
        gdal = Path(sys.prefix) / "Library" / "share" / "gdal"   # conda/pixi: lets pyogrio find its data files
        if gdal.is_dir():
            os.environ.setdefault("GDAL_DATA", str(gdal))
        import regiobalans_model  # noqa: E402 - imports the model (src/model)
        ModelHandler.model = regiobalans_model
        regiobalans_model.options()   # read the inputs once, so errors show here
        regiobalans_model.map_data()
        handler_cls = ModelHandler

    handler = functools.partial(handler_cls, directory=str(REPO))
    srv = None
    for port in [a.port, *range(8060, 8070), 0]:  # fall back if the port is taken or reserved
        try:
            srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
            break
        except OSError:
            continue
    url = f"http://127.0.0.1:{srv.server_address[1]}/{APP}"
    print(f"\nServing regional water balance app at {url}  "
          f"({'exported Excel output' if a.excel else 'runs the model'}; Ctrl+C to stop)")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
