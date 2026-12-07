"""Pravi src/dnevnik/resources/postanski_brojevi.csv iz zvaničnog spiska pošta Pošte Srbije (samo za razvoj).

Izvor: Pošta Srbije, „Spisak pošta za akcije“ (PDF, napravljen 12.06.2026), sa
https://www.posta.rs/DocumentViewer.aspx?Dokument=poste-ovlascene-za-prvu-prodaju-besplatnih-akcija-stanovnistvo-lat.pdf&IdDokument=1000964

Pokretanje (pypdf nije zavisnost programa): pip install pypdf, pa
    python packaging/postanski_brojevi.py putanja/do/spisak.pdf

Iz svakog reda uzimaju se poštanski broj i naziv pošte; naziv mesta je naziv pošte bez rednog broja na kraju
(„Leskovac 1“ → „Leskovac“, „Beograd 124“ → „Beograd“). Jedina skraćenica u spisku, „Sr. Mitrovica“, piše se
punim nazivom. Adrese pošta se ne čuvaju.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "src" / "dnevnik" / "resources" / "postanski_brojevi.csv"
ROW = re.compile(r"^\s*(\d{5})\s{2,}(.+?)\s{2,}(.*\S)?\s*$")
FULL_NAMES = {"Sr. Mitrovica": "Sremska Mitrovica"}


def place_name(post_office: str) -> str:
    name = re.sub(r"\s+\d+$", "", re.sub(r"\s+", " ", post_office).strip())
    return FULL_NAMES.get(name, name)


def parse(text: str) -> list[tuple[str, str]]:
    rows: dict[str, str] = {}
    for line in text.splitlines():
        m = ROW.match(line)
        if m:
            rows.setdefault(m.group(1), place_name(m.group(2)))
        elif re.match(r"^\s*\d{5}\b", line):
            raise ValueError(f"Red nije prepoznat: {line.strip()}")
    return sorted(rows.items())


def main(argv: list[str]) -> int:
    import pypdf

    reader = pypdf.PdfReader(argv[1])
    text = "\n".join(page.extract_text(extraction_mode="layout") for page in reader.pages)
    rows = parse(text)
    lines = ["# Poštanski brojevi pošta u Srbiji — izvor: Pošta Srbije, „Spisak pošta za akcije“ (12.06.2026).",
             "# Napravljeno skriptom packaging/postanski_brojevi.py; ne menjati ručno.",
             "postanski_broj;mesto", *(f"{code};{name}" for code, name in rows)]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(rows)} poštanskih brojeva → {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
