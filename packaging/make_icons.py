"""Pravi ikone programa iz izvorne slike (pokreće se ručno, samo kad se ikona promeni).

    python packaging/make_icons.py [izvorna_slika.png]

Izvor: packaging/icons/izvor-ikone.png (1254×1254, plavi zaobljeni kvadrat na beloj pozadini).
Bela pozadina oko kvadrata postaje providna. Rezultat:
- packaging/icons/DnevnikBrzePoste.ico   — Windows .exe (16–256 px)
- packaging/icons/DnevnikBrzePoste.icns  — macOS .app
- src/dnevnik/resources/icon.ico, icon.png — ikona prozora dok program radi
Koristi Pillow, koji je već zavisnost ReportLab-a (nije nova zavisnost).
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SOURCE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "packaging" / "icons" / "izvor-ikone.png"
SCALE = 4  # glatka ivica maske


def blue(p) -> bool:
    return p[2] > 120 and p[2] - p[0] > 60


def main() -> None:
    im = Image.open(SOURCE).convert("RGB")
    w, h = im.size
    xs = [x for x in range(w) if blue(im.getpixel((x, h // 2)))]
    ys = [y for y in range(h) if blue(im.getpixel((w // 2, y)))]
    box = (xs[0], ys[0], xs[-1] + 1, ys[-1] + 1)
    tile = im.crop(box).convert("RGBA")
    tw, th = tile.size
    # Poluprečnik zaobljenja: prvi plavi piksel u gornjem redu (od levog ugla) ≈ poluprečnik.
    top = [x for x in range(tw) if blue(tile.getpixel((x, 1)))]
    radius = top[0] + 2 if top else tw // 5
    mask = Image.new("L", (tw * SCALE, th * SCALE), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, tw * SCALE - 1, th * SCALE - 1), radius * SCALE, fill=255)
    tile.putalpha(mask.resize((tw, th), Image.LANCZOS))
    side = max(tw, th)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(tile, ((side - tw) // 2, (side - th) // 2))
    big = square.resize((1024, 1024), Image.LANCZOS)

    icons = ROOT / "packaging" / "icons"
    res = ROOT / "src" / "dnevnik" / "resources"
    icons.mkdir(parents=True, exist_ok=True)
    res.mkdir(parents=True, exist_ok=True)
    sizes = [(s, s) for s in (16, 24, 32, 48, 64, 128, 256)]
    big.save(icons / "DnevnikBrzePoste.ico", sizes=sizes)
    big.save(res / "icon.ico", sizes=sizes)
    big.save(icons / "DnevnikBrzePoste.icns")
    big.resize((256, 256), Image.LANCZOS).save(res / "icon.png")
    print("Ikone napravljene:", box, "poluprečnik", radius)


if __name__ == "__main__":
    main()
