"""Collecte des données ouvertes et génération du catalogue (Phase 2).

    python scripts/01_collecte/00_emprise.py           # une fois, avant tout
    python scripts/01_collecte/collecter.py            # toutes les sources
    python scripts/01_collecte/collecter.py --seulement osm_ montreuil_quartiers
    python scripts/01_collecte/collecter.py --forcer   # retélécharge au lieu d'utiliser data/raw/

Sorties :
- `data/raw/<id>/` : fichiers bruts téléchargés (cache, non versionné) ;
- `data/interim/collecte/<id>.gpkg` : couche en Lambert-93 limitée à la zone (non versionné) ;
- `data/catalogue_sources.csv` : une ligne par jeu (versionné) ;
- `data/sources_non_retenues.csv` : sources examinées et écartées, avec la raison (versionné).
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

import geopandas as gpd
import pandas as pd

from commun import (CATALOGUE, CRS_L93, CRS_WGS84, DATA, EMPRISE_GPKG, INTERIM, RACINE, RAW, arcgis_query,
                    aujourd_hui, controle, ecrire, ods_export, selectionner, wfs_geoplateforme, zone)
from lecteurs import LECTEURS
from sources import NON_RETENUES, SOURCES

COLONNES = ["id", "theme", "nom", "producteur", "url", "licence", "date_telechargement", "millesime", "format",
            "nb_objets", "remarques_qualite", "fichier_local", "statut"]
OVERPASS = ["https://overpass-api.de/api", "https://overpass.private.coffee/api", "https://overpass.kumi.systems/api"]


# ---------------------------------------------------------------------------- méthodes
def m_emprise(src, raw, forcer):
    communes = gpd.read_file(EMPRISE_GPKG, layer="communes_voisinage")
    arr = gpd.read_file(EMPRISE_GPKG, layer="arrondissements_paris")
    gdf = pd.concat([communes[communes["code_insee"] != "75056"], arr], ignore_index=True)
    gdf = gpd.GeoDataFrame(gdf, geometry="geometry", crs=CRS_L93)
    return selectionner(gdf, src["zone"]), {"url": src["url"], "millesime": "ADMIN EXPRESS COG, édition LATEST",
                                            "notes": "Paris représenté par ses arrondissements municipaux."}


def m_wfs_ign(src, raw, forcer):
    gdf = wfs_geoplateforme(src["typename"], src["zone"])
    gdf = selectionner(gdf, src["zone"])
    mill = "Édition en cours (flux LATEST)"
    for champ in ("date_modification", "date_creation"):
        if champ in gdf.columns and gdf[champ].notna().any():
            mill += f" ; dernière modification d'objet : {str(pd.to_datetime(gdf[champ], errors='coerce').max())[:10]}"
            break
    return gdf, {"url": src["url"], "millesime": mill, "notes": ""}


def m_ods(src, raw, forcer):
    gdf, meta = ods_export(src["domaine"], src["dataset"], raw, src["zone"], src.get("where"), forcer)
    if src["zone"]:
        gdf = selectionner(gdf, src["zone"])
    else:
        gdf = gdf.to_crs(CRS_L93)
    m = meta.get("metas", {}).get("default", {})
    notes = []
    lic_portail = (m.get("license") or "").strip()
    if lic_portail:
        notes.append(f"Licence affichée par le portail : « {lic_portail} ».")
    sans_geom = int((gdf.geometry.isna() | gdf.geometry.is_empty).sum())
    if sans_geom:
        notes.append(f"{sans_geom} enregistrement(s) sans géométrie.")
    return gdf, {"url": src["url"], "millesime": f"Mise à jour sur le portail : {str(m.get('modified'))[:10]}",
                 "notes": " ".join(notes)}


def m_arcgis(src, raw, forcer):
    gdf, meta = arcgis_query(src["url_couche"], raw, src["zone"], forcer=forcer)
    gdf = selectionner(gdf, src["zone"])
    edit = (meta.get("editingInfo") or {}).get("lastEditDate") or (meta.get("editingInfo") or {}).get("dataLastEditDate")
    mill = f"Dernière édition du service : {datetime.fromtimestamp(edit / 1000):%Y-%m-%d}" if edit else "Service consulté le jour du téléchargement"
    return gdf, {"url": src["url"] + f"  (service : {src['url_couche']})", "millesime": mill,
                 "notes": f"Copyright du service : {meta.get('copyrightText') or 'non renseigné'}."}


def _osmnx():
    import osmnx as ox
    ox.settings.cache_folder = str(RACINE / ".cache" / "osmnx")
    ox.settings.use_cache = True
    ox.settings.requests_timeout = 300
    ox.settings.overpass_rate_limit = False
    ox.settings.log_console = False
    return ox


def _overpass(appel):
    ox = _osmnx()
    erreurs = []
    for url in OVERPASS:
        ox.settings.overpass_url = url
        for essai in range(3):
            try:
                return appel(ox), url
            except Exception as exc:  # instance saturée : on patiente puis on change de miroir
                erreurs.append(f"{url} essai {essai + 1} : {type(exc).__name__} {str(exc)[:80]}")
                time.sleep(20 * (essai + 1))
    raise RuntimeError("Overpass indisponible : " + " | ".join(erreurs))


def m_osm_features(src, raw, forcer):
    poly = zone(src["zone"]).to_crs(CRS_WGS84).geometry.iloc[0]
    gdf, url = _overpass(lambda ox: ox.features_from_polygon(poly, src["tags"]))
    gdf = gdf.reset_index()
    return selectionner(gdf, src["zone"]), {"url": f"{url}/interpreter (requête osmnx, tags {src['tags']})",
                                            "millesime": f"Extraction OSM du {aujourd_hui()}", "notes": ""}


def m_osm_reseau(src, raw, forcer):
    poly = zone(src["zone"]).to_crs(CRS_WGS84).geometry.iloc[0]
    graphe, url = _overpass(lambda ox: ox.graph_from_polygon(poly, network_type="walk", truncate_by_edge=True))
    ox = _osmnx()
    noeuds, arcs = ox.graph_to_gdfs(graphe)
    arcs = arcs.reset_index().to_crs(CRS_L93)
    noeuds = noeuds.reset_index().to_crs(CRS_L93)
    ecrire(noeuds, src["id"], couche="noeuds")
    return arcs, {"url": f"{url}/interpreter (osmnx graph_from_polygon, network_type=walk)",
                  "millesime": f"Extraction OSM du {aujourd_hui()}",
                  "notes": f"{len(noeuds)} nœuds (couche « noeuds ») ; arcs dans la couche principale."}


def m_fichier(src, raw, forcer):
    return LECTEURS[src["lecteur"]](src, raw, forcer)


METHODES = {"emprise": m_emprise, "wfs_ign": m_wfs_ign, "ods": m_ods, "arcgis": m_arcgis,
            "osm_features": m_osm_features, "osm_reseau": m_osm_reseau, "fichier": m_fichier}


# ---------------------------------------------------------------------------- catalogue
def lire_catalogue() -> dict[str, dict]:
    if not CATALOGUE.exists():
        return {}
    with open(CATALOGUE, encoding="utf-8-sig", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f, delimiter=";")}


def ecrire_catalogue(lignes: dict[str, dict]) -> None:
    ordre = [s["id"] for s in SOURCES]
    with open(CATALOGUE, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES, delimiter=";", extrasaction="ignore")
        w.writeheader()
        for ident in ordre:
            if ident in lignes:
                w.writerow(lignes[ident])


def ecrire_non_retenues() -> None:
    with open(DATA / "sources_non_retenues.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["nom", "producteur", "url", "raison", "alternative"], delimiter=";")
        w.writeheader()
        w.writerows(NON_RETENUES)


def remarques(ctrl: dict, notes: list[str]) -> str:
    morceaux = []
    if ctrl.get("types") != "table":
        morceaux.append(f"Géométries : {ctrl['types'] or 'aucune'}")
        morceaux.append(f"{ctrl['invalides']} invalide(s), {ctrl['vides']} vide(s), {ctrl['doublons_geom']} doublon(s) géométrique(s)")
    morceaux += [n for n in notes if n]
    return " ; ".join(morceaux)


def collecter(src: dict, forcer: bool) -> dict:
    ligne = {k: src.get(k, "") for k in ("id", "theme", "nom", "producteur", "url", "licence", "format")}
    if src["methode"] == "service":
        return {**ligne, "date_telechargement": aujourd_hui(), "millesime": "Flux en continu", "nb_objets": "",
                "remarques_qualite": src.get("notes", ""), "fichier_local": "", "statut": "service (non téléchargé)"}
    raw = RAW / src["id"]
    raw.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    table, infos = METHODES[src["methode"]](src, raw, forcer)
    dest = ecrire(table, src["id"])
    ctrl = controle(table)
    return {**ligne, "url": infos.get("url") or src["url"], "date_telechargement": aujourd_hui(),
            "millesime": infos.get("millesime", ""), "nb_objets": ctrl["n"],
            "remarques_qualite": remarques(ctrl, [infos.get("notes", ""), src.get("notes", "")]),
            "fichier_local": str(dest.relative_to(RACINE)).replace("\\", "/"),
            "statut": f"ok ({time.time() - t0:.0f} s)"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seulement", nargs="*", default=[], help="identifiants ou préfixes à collecter")
    ap.add_argument("--forcer", action="store_true", help="retélécharger les fichiers bruts")
    args = ap.parse_args()

    lignes = lire_catalogue()
    choix = [s for s in SOURCES if not args.seulement or any(s["id"].startswith(p) for p in args.seulement)]
    echecs = 0
    for src in choix:
        print(f"→ {src['id']:<36}", end=" ", flush=True)
        try:
            ligne = collecter(src, args.forcer)
            print(f"{ligne['nb_objets']!s:>8} objets  {ligne['statut']}")
        except Exception as exc:
            echecs += 1
            ancienne = lignes.get(src["id"], {})
            ligne = {**{k: src.get(k, "") for k in ("id", "theme", "nom", "producteur", "url", "licence", "format")},
                     **{k: ancienne.get(k, "") for k in ("date_telechargement", "millesime", "nb_objets",
                                                          "remarques_qualite", "fichier_local")},
                     "statut": f"ÉCHEC {aujourd_hui()} : {type(exc).__name__} {str(exc)[:150]}"}
            print(f"ÉCHEC : {type(exc).__name__} {str(exc)[:200]}")
            (RAW / src["id"]).mkdir(parents=True, exist_ok=True)
            (RAW / src["id"] / "erreur.txt").write_text(traceback.format_exc(), encoding="utf-8")
        lignes = lire_catalogue()  # relu à chaque fois : deux collectes partielles peuvent se suivre sans s'écraser
        lignes[src["id"]] = ligne
        ecrire_catalogue(lignes)
    ecrire_non_retenues()
    print(f"\n{len(choix) - echecs}/{len(choix)} sources collectées ; catalogue : {CATALOGUE.relative_to(RACINE)}")
    sys.exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
