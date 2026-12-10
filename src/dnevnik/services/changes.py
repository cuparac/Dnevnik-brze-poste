"""Spisak izmena po verzijama (IZMENE.md): opis izdanja na GitHub-u i „Šta je novo“ u programu.

IZMENE.md ima odeljke `## X.Y.Z — datum` sa stavkama `- …` (stavka se može nastaviti u sledećem redu, uvučeno).
Pri izdavanju se od njega pravi početak opisa izdanja (`release_notes`): izmene te verzije, pa ranije verzije
(sklopljene), pa oznaka MARKER — ispod nje su tabela fajlova i napomene. Program iz opisa najnovijeg izdanja
uzima samo odeljke verzija novijih od svoje (`changes_since`), pa korisnik vidi i izmene preskočenih verzija.
Bez spoljnih biblioteka (koristi ga i skripta za GitHub build).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

MARKER = "<!-- kraj-izmena -->"
_SECTION_RE = re.compile(r"^##\s+(\d+)\.(\d+)\.(\d+)\s*(?:—\s*(.*?))?\s*$")
_NOTES_HEADING_RE = re.compile(
    r"^###\s+(?:Šta je novo u verziji|Verzija)\s+(\d+)\.(\d+)\.(\d+)\s*(?:—\s*(.*?))?\s*$")


@dataclass
class VersionChanges:
    version: tuple[int, int, int]
    date: str = ""
    items: list[str] = field(default_factory=list)

    @property
    def version_text(self) -> str:
        return ".".join(str(x) for x in self.version)


def _parse(lines: list[str], heading: re.Pattern) -> list[VersionChanges]:
    sections: list[VersionChanges] = []
    current: VersionChanges | None = None
    for raw in lines:
        line = raw.rstrip()
        m = heading.match(line)
        if m:
            current = VersionChanges(tuple(int(x) for x in m.groups()[:3]), (m.group(4) or "").strip())
            sections.append(current)
            continue
        if current is None:
            continue
        if line.startswith("#"):  # drugi naslov završava odeljak
            current = None
            continue
        if line.startswith("<"):  # HTML (npr. <details>) se preskače
            continue
        stripped = line.strip()
        if stripped.startswith("- "):
            current.items.append(stripped[2:].strip())
        elif stripped and current.items and raw[:1].isspace():  # nastavak stavke u sledećem redu
            current.items[-1] += " " + stripped
    return sections


def parse_changelog(text: str) -> list[VersionChanges]:
    """Odeljci iz IZMENE.md, redom kao u fajlu (najnoviji prvi)."""
    return _parse(text.splitlines(), _SECTION_RE)


class ChangelogError(ValueError):
    pass


def release_notes(changelog_text: str, version: str) -> str:
    """Početak opisa izdanja za `version` (Markdown za GitHub), završava se oznakom MARKER."""
    sections = parse_changelog(changelog_text)
    wanted = tuple(int(x) for x in version.split("."))
    current = next((s for s in sections if s.version == wanted), None)
    if current is None:
        raise ChangelogError(f"U IZMENE.md nema odeljka „## {version} — datum“.")
    if not current.items:
        raise ChangelogError(f"Odeljak za verziju {version} u IZMENE.md nema nijednu stavku.")
    date = f" — {current.date}" if current.date else ""
    out = [f"### Šta je novo u verziji {version}{date}", *(f"- {item}" for item in current.items), ""]
    older = [s for s in sections if s.version < wanted]
    if older:
        out += ["<details><summary>Ranije verzije</summary>", ""]
        for s in older:
            out += [f"### Verzija {s.version_text}" + (f" — {s.date}" if s.date else ""),
                    *(f"- {item}" for item in s.items), ""]
        out += ["</details>", ""]
    out.append(MARKER)
    return "\n".join(out)


def changes_since(notes: str, current: tuple[int, int, int]) -> list[VersionChanges]:
    """Iz opisa izdanja: izmene verzija novijih od `current` (najnovije prve); prazno ako opis nema spisak izmena."""
    head = notes.split(MARKER, 1)[0] if MARKER in notes else ""
    sections = _parse(head.splitlines(), _NOTES_HEADING_RE)
    return sorted((s for s in sections if s.version > current and s.items), key=lambda s: s.version, reverse=True)


def plain(text: str) -> str:
    """Tekst bez Markdown oznaka (podebljano, kurziv, kod) za prikaz u programu."""
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)
    return re.sub(r"`([^`]*)`", r"\1", text)


def format_changes(sections: list[VersionChanges]) -> str:
    """„Šta je novo“ za prozor programa: verzija po verzija, stavke sa tačkom."""
    blocks = []
    for s in sections:
        title = f"Verzija {s.version_text}" + (f" ({s.date})" if s.date else "")
        blocks.append("\n".join([title, *(f"  •  {plain(item)}" for item in s.items)]))
    return "\n\n".join(blocks)


def all_changes_text(changelog_text: str) -> str:
    """Pomoć → Izmene po verzijama: sve verzije iz IZMENE.md, najnovije prve, bez Markdown oznaka."""
    return format_changes(parse_changelog(changelog_text))


def whats_new(notes: str, current: tuple[int, int, int]) -> str:
    """Tekst za „Šta je novo“: izmene svih verzija novijih od `current`; za stara izdanja bez spiska izmena
    (bez oznake MARKER) opis izdanja bez tabele i Markdown oznaka."""
    sections = changes_since(notes, current)
    if sections:
        return format_changes(sections)
    if MARKER in notes:
        return ""
    lines = [plain(line).replace("\\", "") for line in notes.strip().splitlines() if not line.lstrip().startswith("|")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
