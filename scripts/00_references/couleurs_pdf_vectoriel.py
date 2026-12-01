"""Relevé des couleurs d'une carte PDF vectorielle (usage interne, Phase 1).

Convertit la 1re page en SVG avec Inkscape, puis compte les couleurs de trait
et de remplissage (avec l'épaisseur de trait dominante) : on obtient la palette
réellement imprimée, sans pipette approximative sur une capture.

    python -I scripts/00_references/couleurs_pdf_vectoriel.py carte.pdf sortie.csv
"""
from __future__ import annotations

import collections
import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

INKSCAPE = r"C:\Program Files\Inkscape\bin\inkscape.com"
STYLE = re.compile(r'(stroke|fill)\s*[:=]\s*"?(#[0-9a-fA-F]{6})')
WIDTH = re.compile(r'stroke-width\s*[:=]\s*"?([\d.]+)')


def main(pdf: str, out_csv: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        svg = Path(tmp) / "page1.svg"
        subprocess.run([INKSCAPE, "--pages=1", "--export-type=svg", "--export-plain-svg",
                        f"--export-filename={svg}", pdf], check=True, capture_output=True)
        txt = svg.read_text(encoding="utf-8", errors="ignore")

    counts = collections.Counter()
    widths = collections.defaultdict(collections.Counter)
    for elem in re.findall(r"<(?:path|rect|polygon|polyline|line|circle|ellipse|text|tspan)\b[^>]*>", txt):
        w = WIDTH.search(elem)
        for kind, col in STYLE.findall(elem):
            col = col.upper()
            counts[(kind, col)] += 1
            if kind == "stroke" and w:
                widths[col][round(float(w.group(1)), 2)] += 1

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f, delimiter=";")
        wr.writerow(["type", "hex", "occurrences", "epaisseur_trait_dominante"])
        for (kind, col), n in counts.most_common():
            wd = widths[col].most_common(1)[0][0] if kind == "stroke" and widths[col] else ""
            wr.writerow([kind, col, n, wd])
    print(f"{len(counts)} couleurs -> {out_csv}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
