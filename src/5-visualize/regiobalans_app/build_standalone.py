"""Build a self-contained, offline version of the regional water balance app.

Produces one HTML file with the CSS, JavaScript, the data of all deelregios and the map inlined, plus a
start-up batch file. It needs no Python, no web server and no internet on the target machine.

    python src/5-visualize/regiobalans_app/build_standalone.py            # export if needed, build
    python src/5-visualize/regiobalans_app/build_standalone.py --export   # always re-export first
    python src/5-visualize/regiobalans_app/build_standalone.py --out some/folder
"""

import argparse
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
REPO = APP_DIR.parents[2]
sys.path.insert(0, str(REPO / "src" / "4-analyze"))
import regiobalans  # noqa: E402

HTML_NAME = "regiobalans.html"
BAT = """@echo off
rem Opens the regional water balance app in the default web browser (works offline).
start "" "%~dp0{html}"
"""
README = """Regional water balance (standalone)
===================================

Double-click start_regiobalans.bat (or open {html} directly) to view the water balance of the
deelregios in your web browser. No installation, server or internet needed.

Built from the model summary output with src/5-visualize/regiobalans_app/build_standalone.py.
Use a current browser (Edge, Chrome or Firefox).
"""


def inline_script(js: str) -> str:
    # a literal "</script" inside a script element would end it early
    return js.replace("</script", "<\\/script")


def build(data_file: Path, out_dir: Path) -> Path:
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    css = (APP_DIR / "style.css").read_text(encoding="utf-8")
    js = (APP_DIR / "app.js").read_text(encoding="utf-8")
    payload = data_file.read_text(encoding="utf-8")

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
    ap.add_argument("--export", action="store_true", help="re-export the Excel output to JSON first")
    ap.add_argument("--out", type=Path, default=REPO / "dist" / "regiobalans")
    a = ap.parse_args()
    data_file = regiobalans.DEFAULT_OUT_DIR / regiobalans.OUT_NAME
    if a.export or not data_file.exists():
        rc = regiobalans.main([])
        if rc == 2:
            sys.exit("No model output found in data/4-output (or its dated folders).")
        if rc:
            print("WARNING: consistency checks failed - the Checks tab shows details.")
    target = build(data_file, a.out)
    print(f"\nStandalone app: {target}  ({target.stat().st_size / 1e6:.1f} MB)")
    print(f"Distribute the folder {a.out} (or just the .html file).")


if __name__ == "__main__":
    main()
