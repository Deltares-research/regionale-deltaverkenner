"""Build a self-contained, offline version of the water balance inspector.

Runs the model for each region (src/analyze/waterbalance_model.py) and produces one HTML file with the
CSS, JavaScript and all results inlined, plus a start-up batch file. It needs no Python, no web server and
no internet on the target machine: copy the output folder and double-click the batch file (or the HTML file).
The standalone app cannot run the model itself: it shows the runs made here.

    python src/apps/waterbalance_app/build_standalone.py                        # all regions, 2018 (template)
    python src/apps/waterbalance_app/build_standalone.py Deelregio17 --jaar 1976 --afregeling 0
    python src/apps/waterbalance_app/build_standalone.py --excel [--export]     # old way: the Excel output
    python src/apps/waterbalance_app/build_standalone.py --out some/folder
"""

import argparse
import json
import sys
import tempfile
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
REPO = APP_DIR.parents[2]
sys.path.insert(0, str(REPO / "src" / "analyze"))
import waterbalance  # noqa: E402

HTML_NAME = "waterbalance_inspector.html"
BAT = """@echo off
rem Opens the water balance inspector in the default web browser (works offline).
start "" "%~dp0{html}"
"""
README = """Water balance inspector (standalone)
====================================

Double-click start_waterbalance_inspector.bat (or open {html} directly) to view the
water balance per profile in your web browser. No installation, server or internet needed.

Contents: {datasets}
Built with src/apps/waterbalance_app/build_standalone.py ({source}).
Use a current browser (Edge, Chrome or Firefox).
"""


def inline_script(js: str) -> str:
    # a literal "</script" inside a script element would end it early
    return js.replace("</script", "<\\/script")


def build(data_dir: Path, out_dir: Path, source: str = "model runs") -> Path:
    index = json.loads((data_dir / "index.json").read_text(encoding="utf-8"))
    data = {"index.json": index}
    for item in index:
        data[item["file"]] = json.loads((data_dir / item["file"]).read_text(encoding="utf-8"))

    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    css = (APP_DIR / "style.css").read_text(encoding="utf-8")
    js = (APP_DIR / "app.js").read_text(encoding="utf-8")
    payload = json.dumps(data, separators=(",", ":"))

    link = '<link rel="stylesheet" href="style.css">'
    script = '<script src="app.js"></script>'
    assert link in html and script in html, "index.html no longer references style.css / app.js as expected"
    html = html.replace(link, f"<style>\n{css}\n</style>")
    html = html.replace(script, f"<script>window.WB_DATA = {inline_script(payload)};</script>\n<script>\n{inline_script(js)}\n</script>")

    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / HTML_NAME
    target.write_text(html, encoding="utf-8")
    (out_dir / "start_waterbalance_inspector.bat").write_text(BAT.format(html=HTML_NAME), encoding="ascii", newline="\r\n")
    (out_dir / "README.txt").write_text(
        README.format(html=HTML_NAME, datasets=", ".join(i["label"] for i in index), source=source), encoding="utf-8", newline="\r\n")
    return target


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("regio", nargs="*", help="regions to run (default: all)")
    ap.add_argument("--jaar", type=int, help="weather year from meteo.xlsx (default: the 2018 series of the template)")
    ap.add_argument("--afregeling", type=int, choices=(0, 1), help="calibration off/on (default: the template switch)")
    ap.add_argument("--excel", action="store_true", help="use the exported Excel output in data/4-output instead")
    ap.add_argument("--export", action="store_true", help="with --excel: re-export the Excel output to JSON first")
    ap.add_argument("--out", type=Path, default=REPO / "dist" / "waterbalance_inspector")
    a = ap.parse_args()
    if a.excel:
        if a.export or not (waterbalance.DEFAULT_OUT_DIR / "index.json").exists():
            rc = waterbalance.main([])
            if rc == 2:
                sys.exit("No model output found in data/4-output (or its dated folders).")
            if rc:
                print("WARNING: closure / consistency checks failed - the app shows details.")
        target = build(waterbalance.DEFAULT_OUT_DIR, a.out, "Excel model output")
    else:
        import waterbalance_model  # noqa: E402 - imports the model (src/model)
        regions = a.regio or [o["region"] for o in waterbalance_model.options()["regions"]
                              if (o["years"] if a.jaar else True)]
        with tempfile.TemporaryDirectory() as tmp:
            checks = waterbalance_model.export(regions, Path(tmp), a.jaar,
                                               None if a.afregeling is None else bool(a.afregeling))
            if any(not c.ok for c in checks):
                print("WARNING: closure / consistency checks failed - the app shows details.")
            target = build(Path(tmp), a.out, "model runs")
    print(f"\nStandalone app: {target}  ({target.stat().st_size / 1e6:.1f} MB)")
    print(f"Distribute the folder {a.out} (or just the .html file).")


if __name__ == "__main__":
    main()
