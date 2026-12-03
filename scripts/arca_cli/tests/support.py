"""Build disposable ARCA projects that do not depend on the host project's research."""
from __future__ import annotations

from pathlib import Path
import shutil

SOURCE = Path(__file__).resolve().parents[3]
RECORDS = Path(__file__).resolve().parent / "fixtures/records"


def copy_project_files(root, relatives):
    """Copy framework files from this checkout and research records from the empty templates.

    The host may be a research project whose charter, registry and notes are filled in,
    so research records always come from the fixtures.
    """
    for relative in relatives:
        origin = RECORDS / relative
        if not origin.is_file():
            origin = SOURCE / relative
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, destination)
