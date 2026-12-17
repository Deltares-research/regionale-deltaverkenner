"""Locate the model output in ``data/4-output``.

Each delivery of model output goes into its own folder named after its date, ``data/4-output/YYYYMMDD``.
A delivery may hold only some of the files (for example new full output for two regions), so the
readers take the newest folder that contains the kind of file they need:

    latest_output_dir(lambda p: p.name.startswith("uitvoer_volledig_"))

Files directly in ``data/4-output`` (the layout before the dated folders) are still found when there
are no dated folders with matching files.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUTPUT_ROOT = REPO / "data" / "4-output"
_DATED = re.compile(r"^\d{8}$")


def xlsx_files(folder: Path, accept: Callable[[Path], bool]) -> list[Path]:
    """Excel files in ``folder`` accepted by ``accept`` (Excel lock files ``~$*`` skipped), sorted."""
    return sorted(p for p in folder.glob("*.xlsx") if not p.name.startswith("~$") and accept(p))


def output_folders(root: Path = OUTPUT_ROOT) -> list[Path]:
    """Dated delivery folders (``YYYYMMDD``), oldest first."""
    return sorted(p for p in root.iterdir() if p.is_dir() and _DATED.match(p.name)) if root.is_dir() else []


def latest_output_dir(accept: Callable[[Path], bool], root: Path = OUTPUT_ROOT) -> Path | None:
    """Newest dated folder holding at least one accepted file; else ``root`` itself if it holds one."""
    for folder in reversed(output_folders(root)):
        if xlsx_files(folder, accept):
            return folder
    return root if root.is_dir() and xlsx_files(root, accept) else None


def latest_files(accept: Callable[[Path], bool], root: Path = OUTPUT_ROOT) -> list[Path]:
    """The accepted files of the newest folder that has any (empty list if none)."""
    folder = latest_output_dir(accept, root)
    return xlsx_files(folder, accept) if folder else []
