"""Copies a database for a backup or a restore: python -m app.copy_db SOURCE TARGET

Unlike copying the file, this is safe while the app is running and includes changes that are still
in the journal. An existing target is overwritten.
"""

import sqlite3
import sys
from contextlib import closing
from pathlib import Path


def copy_database(source: Path, target: Path) -> None:
    if not source.is_file():
        raise SystemExit(f"Súbor {source} neexistuje.")
    with closing(sqlite3.connect(source)) as old, closing(sqlite3.connect(target)) as new:
        if old.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise SystemExit(f"Databáza {source} je poškodená, nič sa neskopírovalo.")
        old.backup(new)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    copy_database(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"Skopírované do {sys.argv[2]}")
