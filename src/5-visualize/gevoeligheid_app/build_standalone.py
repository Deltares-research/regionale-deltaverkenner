"""Build the offline Deelregio17 sensitivity viewer from the delivered workbook.

    python src/5-visualize/gevoeligheid_app/build_standalone.py
    python src/5-visualize/gevoeligheid_app/build_standalone.py --input PATH --out PATH
"""

import argparse
import json
import math
import re
from pathlib import Path

from openpyxl import load_workbook

APP = Path(__file__).resolve().parent
REPO = APP.parents[2]
DEFAULT_INPUT = REPO / "data" / "4-output" / "20261210" / "gevoeligheid_peil_capillair_Deelregio17_regel1.xlsx"
DEFAULT_OUTPUT = REPO / "dist" / "gevoeligheid_deelregio17" / "gevoeligheid.html"

# Columns D:T of Dekade_uitvoer, in m3 per dekade.
SERIES = (
    "neerslag", "eta", "epot", "tekort", "beregening_opp", "peil",
    "beregening_gw", "doorspoeling", "afvoer_land", "ow_neerslag", "ow_kwel",
    "ow_instroom", "ow_verdamping", "ow_wegzijging", "ow_onttrekking", "extern",
    "afvoer_regio",
)
RESULT_COLUMNS = (
    "extern", "beregening_gw", "doorspoeling", "buiten", "peil",
    "beregening_opp", "eta", "ow_verdamping", "verdamping_totaal",
    "epot", "eta_pct", "tekort", "afvoer_land", "afvoer_regio",
)


def totals(rows):
    """Aggregate raw m3 to million m3; the ET ratio is calculated from sums."""
    result = {key: sum(row[key] for row in rows) / 1e6 for key in SERIES}
    result["buiten"] = result["extern"] + result["beregening_gw"] + result["doorspoeling"]
    result["beregening"] = result["beregening_opp"] + result["beregening_gw"]
    result["verdamping_totaal"] = result["eta"] + result["ow_verdamping"]
    result["eta_pct"] = 100 * result["eta"] / result["epot"] if result["epot"] else None
    return result


def read_data(path):
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        params = wb["Parameters"]
        expected = {
            "B33": "baseline", "B34": "Deelregio17", "B35": "Deelregio17",
            "B36": "Deelregio17", "B37": "Deelregio17", "B38": "Deelregio17",
            "B57": 0.6, "B59": 0.8, "B61": 0.8, "B67": 1,
            "B75": 0, "B76": 1, "D48": 10, "D49": 5, "D50": 10, "D51": 10, "D52": 10,
        }
        for cell, value in expected.items():
            if params[cell].value != value:
                raise ValueError(f"Unsupported analysis assumption in Parameters!{cell}: {params[cell].value!r} (expected {value!r})")
        start, end = params["B5"].value, params["B6"].value
        if not isinstance(start, int) or not isinstance(end, int) or not 1 <= start <= end <= 36:
            raise ValueError(f"Invalid summer dekade range: {start!r}–{end!r}")

        cases = {}
        for row in wb["Cases"].iter_rows(min_row=2, values_only=True):
            case, group, fraction, factor = row[:4]
            if not case:
                continue
            if (not isinstance(case, str) or not re.fullmatch(r"[GR]\d{1,2}", case)
                    or case in cases or not isinstance(factor, (float, int)) or not math.isfinite(factor)):
                raise ValueError(f"Invalid or duplicate case: {case}")
            if group == "raster":
                if not isinstance(fraction, (float, int)) or not math.isfinite(fraction):
                    raise ValueError(f"Invalid grid fraction for {case}")
            elif group == "referentie (eigen Beheer-waarden)":
                fraction = None
            else:
                raise ValueError(f"Unknown group for {case}: {group!r}")
            cases[case] = {"id": case, "group": group, "fraction": fraction, "factor": factor, "series": []}

        for row in wb["Dekade_uitvoer"].iter_rows(min_row=2, values_only=True):
            if not row[0]:
                continue
            case, dekade = row[:2]
            if case not in cases or not isinstance(dekade, int) or not 1 <= dekade <= 36:
                raise ValueError(f"Invalid case or dekade in output: {case}, {dekade}")
            values = row[3:20]
            if len(values) != len(SERIES) or any(
                not isinstance(v, (int, float)) or not math.isfinite(v) for v in values
            ):
                raise ValueError(f"Missing or non-numeric output: {case}, dekade {dekade}")
            cases[case]["series"].append({"dekade": dekade, **dict(zip(SERIES, values))})

        for case in cases.values():
            case["series"].sort(key=lambda row: row["dekade"])
            if [r["dekade"] for r in case["series"]] != list(range(1, 37)):
                raise ValueError(f"{case['id']} does not have exactly 36 distinct dekaden")
            case["year"] = totals(case["series"])
            case["summer"] = totals([r for r in case["series"] if start <= r["dekade"] <= end])

        grid = [c for c in cases.values() if c["fraction"] is not None]
        pairs = {(c["fraction"], c["factor"]) for c in grid}
        fractions = {c["fraction"] for c in grid}
        factors = {c["factor"] for c in grid}
        references = {c["id"] for c in cases.values() if c["fraction"] is None}
        if (len(grid) != 24 or len(fractions) != 8 or len(factors) != 3
                or len(pairs) != len(grid) or len(pairs) != len(fractions) * len(factors)
                or references != {"R1", "R2", "R3"} or cases["R1"]["factor"] != 1):
            raise ValueError("Incomplete or duplicate sensitivity grid, or invalid reference cases")

        # Workbook formula caches are checked when present, but never used as the data source.
        for sheet, period in (("Resultaten_jaar", "year"), ("Resultaten_zomer", "summer")):
            seen = set()
            uncached = 0
            for row in wb[sheet].iter_rows(min_row=4, max_row=3 + len(cases), max_col=18, values_only=True):
                case = row[0]
                if case is None and all(value is None for value in row):
                    uncached += 1
                    continue
                if case not in cases:
                    raise ValueError(f"Unknown or uncached case identifier in {sheet}: {case!r}")
                if case in seen:
                    raise ValueError(f"Duplicate {case} in {sheet}")
                seen.add(case)
                for key, cached in zip(RESULT_COLUMNS, row[4:18]):
                    actual = cases[case][period][key]
                    if cached is not None and (not isinstance(cached, (int, float)) or actual is None
                                               or not math.isclose(actual, cached, rel_tol=1e-8, abs_tol=1e-5)):
                        raise ValueError(f"{sheet}: {case} {key} does not match dekade output")
            if len(seen) + uncached != len(cases):
                raise ValueError(f"{sheet} does not contain every case")

        checks = {}
        for row in wb["Controle"].iter_rows(min_row=2, max_row=28, values_only=True):
            if row[0] in cases:
                checks[row[0]] = {"land": row[10], "open_water": row[11], "residual_m3": row[12]}
        if set(checks) != set(cases):
            raise ValueError("Workbook control sheet does not contain every case")
        for case in cases.values():
            case["checks"] = checks[case["id"]]

        return {
            "source": path.name,
            "created": str(params["B29"].value),
            "summer": [start, end],
            "cases": list(cases.values()),
        }
    finally:
        wb.close()


def build(input_path, output_path):
    data = read_data(input_path)
    html = (APP / "index.html").read_text(encoding="utf-8")
    css = (APP / "style.css").read_text(encoding="utf-8")
    js = (APP / "app.js").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    html = html.replace('<link rel="stylesheet" href="style.css">', f"<style>\n{css}\n</style>")
    html = html.replace('<script src="app.js"></script>',
                        f"<script>window.SENSITIVITY_DATA = {payload};</script>\n<script>\n{js}\n</script>")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(f"Offline viewer: {build(args.input, args.out)}")


if __name__ == "__main__":
    main()
