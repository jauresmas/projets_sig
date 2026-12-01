"""Captures d'écran de pages web (usage interne : benchmark Phase 1, puis contrôle des rendus).

Lit un CSV `nom;url;mode;attente_s` (mode = page | viewport) et enregistre une
capture PNG par ligne. Utilise le Google Chrome installé (channel="chrome") :
aucun navigateur n'est téléchargé.

    python -I scripts/00_references/capturer_pages.py cibles.csv dossier_sortie [--largeur 1600 --hauteur 1000]
"""
from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

from playwright.sync_api import sync_playwright


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cibles")
    ap.add_argument("sortie")
    ap.add_argument("--largeur", type=int, default=1600)
    ap.add_argument("--hauteur", type=int, default=1000)
    ap.add_argument("--seulement", default="", help="préfixe de nom à filtrer")
    args = ap.parse_args()

    out = Path(args.sortie)
    rows = list(csv.DictReader(open(args.cibles, encoding="utf-8"), delimiter=";"))
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": args.largeur, "height": args.hauteur},
                                  locale="fr-FR", device_scale_factor=1)
        for r in rows:
            if args.seulement and not r["nom"].startswith(args.seulement):
                continue
            dest = out / r["dossier"] / f"{r['nom']}.png"
            dest.parent.mkdir(parents=True, exist_ok=True)
            page = ctx.new_page()
            t0 = time.time()
            try:
                page.goto(r["url"], wait_until="networkidle", timeout=90_000)
            except Exception as exc:  # certaines apps gardent des connexions ouvertes
                print(f"  (networkidle non atteint pour {r['nom']} : {type(exc).__name__})")
            page.wait_for_timeout(int(float(r.get("attente_s") or 6) * 1000))
            page.screenshot(path=str(dest), full_page=(r.get("mode") == "page"))
            print(f"{r['nom']:<38} {time.time() - t0:5.1f} s -> {dest.name}")
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
