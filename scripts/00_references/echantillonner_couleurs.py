"""Prélève la couleur médiane de pastilles de légende sur une image (usage interne, Phase 1).

Utile quand le PDF de référence est rastérisé : on lit la couleur imprimée à
des coordonnées pixel données (relevées sur la capture à 1800 px de large).

    python -I scripts/00_references/echantillonner_couleurs.py image.png "Nom:x,y" "Nom2:x,y" ...
"""
import statistics
import sys

from PIL import Image


def median_hex(img: Image.Image, x: int, y: int, r: int = 3) -> str:
    px = [img.getpixel((i, j)) for i in range(x - r, x + r + 1) for j in range(y - r, y + r + 1)]
    rgb = [int(statistics.median(c[k] for c in px)) for k in range(3)]
    return "#{:02X}{:02X}{:02X}".format(*rgb)


if __name__ == "__main__":
    im = Image.open(sys.argv[1]).convert("RGB")
    for spec in sys.argv[2:]:
        name, xy = spec.rsplit(":", 1)
        x, y = (int(v) for v in xy.split(","))
        print(f"{name};{median_hex(im, x, y)}")
