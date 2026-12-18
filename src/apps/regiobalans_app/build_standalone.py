"""Build a self-contained, offline version of the regional water balance app.

Produces one HTML file with the CSS, JavaScript, the data of all deelregios and the map inlined, plus a
start-up batch file. It needs no Python, no web server and no internet on the target machine.

By default it runs the regional model for every region (baseline land use). The standalone file shows
the balances only: the land use change tab needs the model and so the server (serve.py).

    python src/apps/regiobalans_app/build_standalone.py                     # model, 2018 template year
    python src/apps/regiobalans_app/build_standalone.py --year 1976         # model, meteo of 1976
    python src/apps/regiobalans_app/build_standalone.py --excel [--export]  # from the Excel output instead
    python src/apps/regiobalans_app/build_standalone.py --out some/folder
"""

import argparse
import json
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
REPO = APP_DIR.parents[2]
sys.path.insert(0, str(REPO / "src" / "analyze"))
import regiobalans  # noqa: E402
import regiobalans_model  # noqa: E402

HTML_NAME = "regiobalans.html"
BAT = """@echo off
rem Opens the regional water balance app in the default web browser (works offline).
start "" "%~dp0{html}"
"""
README = """Regional water balance (standalone)
===================================

Double-click start_regiobalans.bat (or open {html} directly) to view the water balance of the
deelregios in your web browser. No installation, server or internet needed.

Built with src/apps/regiobalans_app/build_standalone.py.
Use a current browser (Edge, Chrome or Firefox).
"""


def inline_script(js: str) -> str:
    # a literal "</script" inside a script element would end it early
    return js.replace("</script", "<\\/script")


def build(payload: str, out_dir: Path) -> Path:
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    css = (APP_DIR / "style.css").read_text(encoding="utf-8")
    js = (APP_DIR / "app.js").read_text(encoding="utf-8")

    link = '<link rel="stylesheet" href="style.css">'
    script = '<script src="app.js"></script>'
    assert link in html and script in html, "index.html no longer references style.css / app.js as expected"
    html = html.replace(link, f"<style>\n{css}\n</style>")
    html = html.replace(script, f"<script>window.RB_DATA = {inline_script(payload)};</script>\n<script>\n{inline_script(js)}\n</script>")

    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / HTML_NAME
    target.write_text(html, encoding="utf-8")
    (out_dir / "start_regiobalans.bat").write_text(BAT.format(html=HTML_NAME), encoding="ascii", newline="\r\n")
    (out_dir / "README.txt").write_text(README.format(html=HTML_NAME), encoding="utf-8", newline="\r\n")
    return target


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--excel", action="store_true", help="use the exported Excel output instead of running the model")
    ap.add_argument("--export", action="store_true", help="with --excel: re-export the Excel output to JSON first")
    ap.add_argument("--year", type=int, help="model: meteo year (default: the 2018 template series)")
    ap.add_argument("--no-afregeling", action="store_true", help="model: switch the calibration off")
    ap.add_argument("--out", type=Path, default=REPO / "dist" / "regiobalans")
    a = ap.parse_args()
    if a.excel:
        data_file = regiobalans.DEFAULT_OUT_DIR / regiobalans.OUT_NAME
        if a.export or not data_file.exists():
            rc = regiobalans.main([])
            if rc == 2:
                sys.exit("No model output found in data/4-output (or its dated folders).")
            if rc:
                print("WARNING: consistency checks failed - the Checks tab shows details.")
        payload = data_file.read_text(encoding="utf-8")
    else:
        print("Running the regional model for all regions ...")
        data = regiobalans_model.payload(a.year, False if a.no_afregeling else None)
        payload = json.dumps(data, separators=(",", ":"))
    target = build(payload, a.out)
    print(f"\nStandalone app: {target}  ({target.stat().st_size / 1e6:.1f} MB)")
    print(f"Distribute the folder {a.out} (or just the .html file).")


if __name__ == "__main__":
    main()
