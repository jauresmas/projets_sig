"""Planche de contrôle des gabarits retenus (usage interne, Phase 1).

Assemble les captures de référence en une image unique, avec une légende par
gabarit et les pastilles de couleur clés. La sortie va dans `references/`, qui
est exclu du dépôt et du PowerPoint.

    python -I scripts/00_references/planche_gabarits.py references references/gabarits_planche.png
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CELL_W, CELL_H, CAP_H, GAP = 760, 475, 78, 24
FONT_DIR = Path("C:/Windows/Fonts")

GABARITS = [
    ("1 · Carte imprimée A4/A3", "Ville de Montreuil – SAMD, Aménagements cyclables 2022 (QGIS)",
     "montreuil/captures/mon_itineraires_cyclables_2022_p1.png", None),
    ("2 · Carte web", "Ville de Montreuil – Plan canicule (Web AppBuilder, Foldable)",
     "montreuil/captures/mon_02_wab_plan_canicule.png", None),
    ("3 · Tableau de bord", "Est Ensemble – Évolution de l'occupation du sol 1982-2021",
     "est_ensemble/captures/ee_06_dashboard_occupation_sol.png", None),
    ("4 · Récit cartographique", "Est Ensemble – StoryMap « Eau dans la ville »",
     "est_ensemble/captures/ee_07_storymap_eau_ville.png", None),
    ("5 · Page portail", "Est Ensemble – Observatoire du territoire, page Applications",
     "est_ensemble/captures/ee_02_portail_applications.png", (0, 0, 1600, 1000)),
]

PASTILLES = [
    ("Identité", [("#1F2937", "en-tête"), ("#B3123C", "accent*"), ("#F0F0F0", "fond"),
                  ("#F4A460", "canicule"), ("#1A1A1A", "dashboard"), ("#2B2B2B", "panneau"),
                  ("#009AEB", "actif")]),
    ("Vélo SAMD", [("#C84F44", "piste"), ("#F3867C", "bande"), ("#5CAECA", "z. rencontre"),
                   ("#244BB9", "z. piétonne"), ("#E1B1AA", "bus-vélo")]),
    ("Espaces verts", [("#36A35F", "EV"), ("#65A843", "EV grand public"), ("#89CD41", "parc 24h"),
                       ("#66CCAA", "parc saison."), ("#267300", "réservoir")]),
    ("Équipements", [("#B34779", "admin."), ("#EB5252", "biblio."), ("#FA9120", "cinéma"),
                     ("#8200A6", "gymnase"), ("#149ECC", "piscine"), ("#A8C437", "parc")]),
]


def font(bold: bool, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / ("arialbd.ttf" if bold else "arial.ttf")), size)


def vignette(path: Path, crop) -> Image.Image:
    im = Image.open(path).convert("RGB")
    if crop:
        im = im.crop(crop)
    im.thumbnail((CELL_W, CELL_H), Image.LANCZOS)
    cell = Image.new("RGB", (CELL_W, CELL_H), "#E5E7EB")
    cell.paste(im, ((CELL_W - im.width) // 2, (CELL_H - im.height) // 2))
    return cell


def main() -> None:
    root, sortie = Path(sys.argv[1]), Path(sys.argv[2])
    cols, rows = 3, 2
    W = cols * CELL_W + (cols + 1) * GAP
    H = 90 + rows * (CELL_H + CAP_H) + (rows + 1) * GAP + 40
    page = Image.new("RGB", (W, H), "#F0F0F0")
    d = ImageDraw.Draw(page)
    d.rectangle([0, 0, W, 70], fill="#1F2937")
    d.text((GAP, 20), "Gabarits retenus – Phase 1 (référence interne, ne pas diffuser)", font=font(True, 28), fill="white")

    for i, (titre, ref, chemin, crop) in enumerate(GABARITS):
        c, r = i % cols, i // cols
        x = GAP + c * (CELL_W + GAP)
        y = 90 + GAP + r * (CELL_H + CAP_H + GAP)
        page.paste(vignette(root / chemin, crop), (x, y))
        d.rectangle([x, y, x + CELL_W - 1, y + CELL_H - 1], outline="#CECECE")
        d.rectangle([x, y + CELL_H, x + 6, y + CELL_H + CAP_H - 10], fill="#B3123C")
        d.text((x + 16, y + CELL_H + 8), titre, font=font(True, 24), fill="#111111")
        d.text((x + 16, y + CELL_H + 42), ref, font=font(False, 18), fill="#444444")

    # 6e case : pastilles de couleur
    x = GAP + 2 * (CELL_W + GAP)
    y = 90 + GAP + (CELL_H + CAP_H + GAP)
    d.rectangle([x, y, x + CELL_W - 1, y + CELL_H + CAP_H - 10], fill="white", outline="#CECECE")
    yy = y + 14
    for groupe, couleurs in PASTILLES:
        d.text((x + 16, yy), groupe, font=font(True, 20), fill="#111111")
        yy += 30
        xx = x + 16
        for hexa, nom in couleurs:
            d.rectangle([xx, yy, xx + 92, yy + 34], fill=hexa, outline="#9CA3AF")
            d.text((xx, yy + 38), hexa, font=font(False, 13), fill="#333333")
            d.text((xx, yy + 54), nom, font=font(False, 13), fill="#666666")
            xx += 103
        yy += 84
    d.text((x + 16, y + CELL_H + CAP_H - 38), "* voisin du rouge EE #D0043C, volontairement non identique",
           font=font(False, 14), fill="#666666")

    d.text((GAP, H - 32), "Captures et PDF : références internes (dossier references/, exclu du dépôt).",
           font=font(False, 16), fill="#555555")
    sortie.parent.mkdir(parents=True, exist_ok=True)
    page.save(sortie, optimize=True)
    print(f"{sortie} : {W} x {H} px")


if __name__ == "__main__":
    main()
