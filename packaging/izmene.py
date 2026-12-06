"""Opis izmena za GitHub izdanje: `PYTHONPATH=src python3 packaging/izmene.py X.Y.Z` (čita IZMENE.md).

Ispisuje izmene verzije X.Y.Z i ranijih verzija (Markdown); greška ako u IZMENE.md nema odeljka za tu verziju.
"""

import sys
from pathlib import Path

from dnevnik.services.changes import ChangelogError, release_notes

ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Upotreba: izmene.py X.Y.Z", file=sys.stderr)
        return 2
    try:
        text = release_notes((ROOT / "IZMENE.md").read_text(encoding="utf-8"), argv[1])
    except ChangelogError as exc:
        print(exc, file=sys.stderr)
        return 1
    sys.stdout.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
