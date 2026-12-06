"""Spisak izmena (IZMENE.md): opis izdanja i „Šta je novo“ u programu."""

import subprocess
import sys
from pathlib import Path

import pytest

from dnevnik import __version__
from dnevnik.services.changes import (MARKER, ChangelogError, changes_since, parse_changelog, plain,
                                      release_notes, whats_new)

ROOT = Path(__file__).resolve().parent.parent

CHANGELOG = """# Izmene po verzijama

Uvod sa `- ` i *kurzivom* se ne čita kao stavka.

## 1.2.0 — 10.01.2027.
- Nova **važna** funkcija u meniju *Datoteka*.
- Duga stavka koja se
  nastavlja u sledećem redu.

## 1.1.0 — 01.01.2027.
- Ispravka `greške`.

## 1.0.0 — 06.12.2026.
- Prva verzija.
"""

TABLE = "\n| Fajl | Za |\n|---|---|\n| `a.exe` | Windows |\n\nNapomene:\n- napomena o fajlovima\n"


def notes_for(version: str) -> str:
    return "**Dnevnik brze pošte** — opis.\n\n" + release_notes(CHANGELOG, version) + "\n" + TABLE


def test_parse_changelog_reads_sections_and_continuations():
    sections = parse_changelog(CHANGELOG)
    assert [s.version_text for s in sections] == ["1.2.0", "1.1.0", "1.0.0"]
    assert sections[0].date == "10.01.2027."
    assert sections[0].items[1] == "Duga stavka koja se nastavlja u sledećem redu."


def test_release_notes_current_first_then_older_and_marker():
    text = release_notes(CHANGELOG, "1.1.0")
    assert text.startswith("### Šta je novo u verziji 1.1.0 — 01.01.2027.\n- Ispravka `greške`.")
    assert "### Verzija 1.0.0 — 06.12.2026." in text and "1.2.0" not in text
    assert text.endswith(MARKER)
    with pytest.raises(ChangelogError):
        release_notes(CHANGELOG, "2.0.0")
    with pytest.raises(ChangelogError):
        release_notes("## 2.0.0 — 01.02.2027.\n\n", "2.0.0")  # odeljak bez stavki


def test_whats_new_only_newer_versions_including_skipped_newest_first():
    notes = notes_for("1.2.0")
    text = whats_new(notes, (1, 0, 0))
    assert text.index("Verzija 1.2.0 (10.01.2027.)") < text.index("Verzija 1.1.0 (01.01.2027.)")
    assert "Prva verzija" not in text  # verzija koju korisnik već ima
    assert "Nova važna funkcija u meniju Datoteka." in text and "Ispravka greške." in text
    for unwanted in ("**", "`", "*", "|", "Fajl", "napomena", "<details>", "Ranije verzije", "opis"):
        assert unwanted not in text
    assert [s.version_text for s in changes_since(notes, (1, 1, 0))] == ["1.2.0"]


def test_whats_new_old_release_without_changelog_shows_cleaned_body():
    old = "**Razvojna verzija (v0).** Opis.\n" + TABLE.replace("napomena", "napomena `%APPDATA%\\\\X`")
    text = whats_new(old, (0, 4, 0))
    assert text.startswith("Razvojna verzija (v0). Opis.") and "|" not in text and "**" not in text
    assert whats_new("### Verzija 0.1.0\n- staro\n" + MARKER, (1, 0, 0)) == ""


def test_plain_keeps_ordinary_asterisks_and_text():
    assert plain("*U redu* / *Otkaži*, `x` i **y**") == "U redu / Otkaži, x i y"
    assert plain("3 * 4 = 12") == "3 * 4 = 12"


def test_project_changelog_has_section_for_current_version():
    text = (ROOT / "IZMENE.md").read_text(encoding="utf-8")
    sections = parse_changelog(text)
    assert sections[0].version_text == __version__, "IZMENE.md: odeljak za trenutnu verziju mora biti prvi"
    assert all(s.items and s.date for s in sections)
    versions = [s.version for s in sections]
    assert versions == sorted(versions, reverse=True) and len(set(versions)) == len(versions)


def test_release_notes_script(tmp_path):
    env = {"PYTHONPATH": str(ROOT / "src"), "PATH": ""}
    ok = subprocess.run([sys.executable, str(ROOT / "packaging" / "izmene.py"), __version__],
                        capture_output=True, text=True, encoding="utf-8", env=env)
    assert ok.returncode == 0 and ok.stdout.startswith(f"### Šta je novo u verziji {__version__}")
    assert MARKER in ok.stdout
    missing = subprocess.run([sys.executable, str(ROOT / "packaging" / "izmene.py"), "99.0.0"],
                             capture_output=True, text=True, encoding="utf-8", env=env)
    assert missing.returncode == 1 and "IZMENE.md" in missing.stderr


def test_workflow_uses_changelog():
    workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
    assert 'packaging/izmene.py "$VERSION"' in workflow  # tag bez odeljka u IZMENE.md ne prolazi
    assert 'packaging/izmene.py "${TAG#v}" >> notes.md' in workflow
    release = workflow.split("\n  release:", 1)[1]
    assert "actions/checkout" in release
    assert release.index("izmene.py") < release.index("| Fajl | Za |")
