"""Veille des sources : une nouvelle version est-elle publiée depuis la dernière collecte ? Rien n'est téléchargé.

Pour chaque jeu de `sources.py`, la date de la version en ligne est comparée à celle du catalogue
(`data/catalogue_sources.csv`) :
- Opendatasoft (Montreuil Data, Île-de-France, IDFM, Seine-Saint-Denis…) : date `modified` des métadonnées du portail ;
- data.gouv.fr : ressource la plus récente pour Geovelo (nom daté `france-AAAAMMJJ`), sinon date de mise à jour du jeu ;
- flux sans date de version (WFS Géoplateforme, ArcGIS REST, OpenStreetMap) : « flux continu », rafraîchi selon le
  calendrier de la fiche de gouvernance (procedures/03_gouvernance.md).

Sortie : tableau à l'écran et data/interim/veille_sources.csv (non versionné), trace dans qualite.journal_etl.
Étape 1 de la procédure procedures/01_mise_a_jour_couche.md.

Usage : .venv/Scripts/python.exe scripts/01_collecte/veille.py [--seulement geovelo_ montreuil_]
Projet personnel – démonstration.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun import CATALOGUE, DATA, get_json  # noqa: E402
from sources import SOURCES  # noqa: E402

SORTIE = DATA / "interim" / "veille_sources.csv"
CONTINUS = {"wfs_ign": "flux WFS « LATEST »", "arcgis": "service ArcGIS REST", "osm_features": "OpenStreetMap",
            "osm_reseau": "OpenStreetMap", "emprise": "flux WFS « LATEST »", "service": "service consulté en ligne"}


def lire_catalogue() -> dict[str, dict]:
    with open(CATALOGUE, encoding="utf-8-sig", newline="") as f:
        return {l["id"]: l for l in csv.DictReader(f, delimiter=";")}


def date_iso(texte: str) -> str | None:
    """Première date du texte, au format AAAA-MM-JJ (accepte JJ/MM/AAAA et AAAAMMJJ)."""
    if m := re.search(r"(\d{4})-(\d{2})-(\d{2})", texte or ""):
        return m.group(0)
    if m := re.search(r"(\d{2})/(\d{2})/(\d{4})", texte or ""):
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    if m := re.search(r"(20\d{2})(\d{2})(\d{2})", texte or ""):
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return None


def version_en_ligne(src: dict) -> tuple[str | None, str]:
    """(date de la version en ligne, ce qui a été lu)."""
    if src["methode"] == "ods":
        meta = get_json(f"https://{src['domaine']}/api/explore/v2.1/catalog/datasets/{src['dataset']}")
        modifie = str(meta.get("metas", {}).get("default", {}).get("modified") or "")[:10]
        return modifie or None, f"portail {src['domaine']} : modifié le {modifie or '?'}"
    if src["methode"] == "fichier" and src.get("dataset_id"):
        d = get_json(f"https://www.data.gouv.fr/api/1/datasets/{src['dataset_id']}/")
        if src.get("lecteur") == "geovelo":
            noms = sorted(r["url"].rsplit("/", 1)[-1] for r in d["resources"] if re.search(r"france-\d{8}\.geojson", r["url"]))
            return (date_iso(noms[-1]), f"dernière extraction {noms[-1]}") if noms else (None, "aucune extraction trouvée")
        maj = str(d.get("last_update") or "")[:10]
        return maj or None, f"jeu data.gouv.fr mis à jour le {maj or '?'}"
    return None, ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seulement", nargs="*", default=[], help="identifiants ou préfixes à vérifier")
    args = ap.parse_args()
    catalogue = lire_catalogue()
    lignes, a_jour, nouvelles, continus, erreurs = [], 0, 0, 0, 0
    t0 = time.time()
    for src in SOURCES:
        if args.seulement and not any(src["id"].startswith(p) for p in args.seulement):
            continue
        cat = catalogue.get(src["id"], {})
        # date de la version collectée : millésime daté si possible, sinon date de téléchargement
        locale = date_iso(cat.get("millesime", "")) or date_iso(cat.get("date_telechargement", ""))
        if src["methode"] in CONTINUS or (src["methode"] == "fichier" and not src.get("dataset_id")):
            etat, detail, en_ligne = "FLUX CONTINU", CONTINUS.get(src["methode"], "fichier sans date de version"), ""
            continus += 1
        else:
            try:
                en_ligne, detail = version_en_ligne(src)
            except Exception as exc:  # la veille continue : une source injoignable n'arrête pas les autres
                en_ligne, detail = None, f"{type(exc).__name__} {str(exc)[:80]}"
            if en_ligne is None:
                etat = "À VÉRIFIER"
                erreurs += 1
            elif locale and en_ligne <= locale:
                etat = "À JOUR"
                a_jour += 1
            else:
                etat = "NOUVELLE VERSION"
                nouvelles += 1
        lignes.append({"id": src["id"], "etat": etat, "version_collectee": locale or "", "version_en_ligne": en_ligne or "",
                       "detail": detail, "verifie_le": date.today().isoformat()})
        print(f"  {etat:<17} {src['id']:<36} collecté : {locale or '–':<10}  en ligne : {en_ligne or '–':<10}  {detail}")
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]), delimiter=";")
        w.writeheader()
        w.writerows(lignes)
    print(f"\n{len(lignes)} sources : {nouvelles} nouvelle(s) version(s), {a_jour} à jour, {continus} flux continus, "
          f"{erreurs} à vérifier → {SORTIE.relative_to(DATA.parent)}")
    try:  # trace dans le journal de la base (facultatif : la veille fonctionne sans base)
        sys.path.insert(0, str(DATA.parent / "scripts" / "02_etl"))
        import etl
        etl.journaliser("veille", "veille des sources", t0, len(lignes), "AVERTISSEMENT" if nouvelles or erreurs else "OK",
                        ", ".join(l["id"] for l in lignes if l["etat"] == "NOUVELLE VERSION")[:300])
        etl.ecrire_journal()
    except Exception as exc:
        print(f"journal non écrit : {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
