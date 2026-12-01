"""Construit les emprises de travail à partir d'ADMIN EXPRESS COG (IGN, Licence Ouverte 2.0).

- `commune_montreuil` : commune INSEE 93048 ;
- `emprise_montreuil_500m` : Montreuil + tampon de 500 m (emprise de collecte par défaut) ;
- `est_ensemble` : union des 9 communes de l'EPT Est Ensemble (contexte élargi) ;
- `est_ensemble_500m` : Est Ensemble + 500 m ;
- `communes_voisinage` et `arrondissements_paris` : communes et arrondissements autour.

Écrit `data/interim/emprise.gpkg` et `data/interim/emprise_communes.json` (codes INSEE
des communes, ou des arrondissements pour Paris, qui intersectent chaque zone).

    python scripts/01_collecte/00_emprise.py
"""
from __future__ import annotations

import json

import geopandas as gpd
import pandas as pd

from commun import CRS_L93, EMPRISE_GPKG, EMPRISE_JSON, get_json

INSEE_MONTREUIL = "93048"
# Composition de l'EPT Est Ensemble (9 communes) : Bagnolet, Bobigny, Bondy, Les Lilas,
# Montreuil, Noisy-le-Sec, Pantin, Le Pré-Saint-Gervais, Romainville.
INSEE_EST_ENSEMBLE = ["93006", "93008", "93010", "93045", "93048", "93053", "93055", "93061", "93063"]
# Fenêtre de recherche (Lambert-93) qui couvre largement Est Ensemble et ses voisins.
FENETRE = (642000, 6850000, 676000, 6878000)


def wfs(typename: str) -> gpd.GeoDataFrame:
    xmin, ymin, xmax, ymax = FENETRE
    j = get_json("https://data.geopf.fr/wfs/ows", {
        "SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": typename,
        "SRSNAME": "EPSG:2154", "OUTPUTFORMAT": "application/json", "COUNT": 5000,
        "BBOX": f"{xmin},{ymin},{xmax},{ymax},urn:ogc:def:crs:EPSG::2154"}, timeout=300)
    return gpd.GeoDataFrame.from_features(j["features"], crs=CRS_L93)


def champ_code(gdf: gpd.GeoDataFrame) -> str:
    for c in ("code_insee", "insee_com", "insee_arm", "code_insee_de_l_arrondissement"):
        if c in gdf.columns:
            return c
    raise KeyError(f"champ de code INSEE introuvable : {list(gdf.columns)}")


def main() -> None:
    communes = wfs("ADMINEXPRESS-COG.LATEST:commune")
    arr = wfs("ADMINEXPRESS-COG.LATEST:arrondissement_municipal")
    cc, ca = champ_code(communes), champ_code(arr)
    communes["code_insee"] = communes[cc].astype(str)
    arr["code_insee"] = arr[ca].astype(str)

    montreuil = communes[communes["code_insee"] == INSEE_MONTREUIL]
    if len(montreuil) != 1:
        raise SystemExit(f"Montreuil introuvable ou en double : {len(montreuil)} objet(s)")
    ee = communes[communes["code_insee"].isin(INSEE_EST_ENSEMBLE)]
    if len(ee) != 9:
        raise SystemExit(f"Est Ensemble : 9 communes attendues, {len(ee)} trouvées")

    emprise = gpd.GeoDataFrame({"nom": ["Montreuil + 500 m"]},
                               geometry=[montreuil.geometry.iloc[0].buffer(500)], crs=CRS_L93)
    ee_union = gpd.GeoDataFrame({"nom": ["Est Ensemble"]}, geometry=[ee.geometry.union_all()], crs=CRS_L93)
    ee_500 = gpd.GeoDataFrame({"nom": ["Est Ensemble + 500 m"]},
                              geometry=[ee_union.geometry.iloc[0].buffer(500)], crs=CRS_L93)

    def codes(poly) -> list[str]:
        hors_paris = communes[(communes["code_insee"] != "75056") & communes.intersects(poly)]["code_insee"]
        paris = arr[arr.intersects(poly)]["code_insee"]
        return sorted(set(hors_paris) | set(paris))

    EMPRISE_GPKG.parent.mkdir(parents=True, exist_ok=True)
    if EMPRISE_GPKG.exists():
        EMPRISE_GPKG.unlink()
    for nom, couche in [("commune_montreuil", montreuil), ("emprise_montreuil_500m", emprise),
                        ("est_ensemble", ee_union), ("est_ensemble_500m", ee_500),
                        ("communes_voisinage", communes), ("arrondissements_paris", arr)]:
        couche.to_file(EMPRISE_GPKG, layer=nom, driver="GPKG", engine="pyogrio")

    resultat = {"emprise": codes(emprise.geometry.iloc[0]), "contexte": codes(ee_500.geometry.iloc[0]),
                "est_ensemble": sorted(INSEE_EST_ENSEMBLE),
                "source": "IGN ADMIN EXPRESS COG (WFS ADMINEXPRESS-COG.LATEST), Licence Ouverte 2.0"}
    EMPRISE_JSON.write_text(json.dumps(resultat, ensure_ascii=False, indent=2), encoding="utf-8")

    noms = pd.concat([communes, arr])
    noms = dict(zip(noms["code_insee"], noms["nom_officiel"]))
    print(f"Montreuil : {montreuil.geometry.area.iloc[0] / 1e4:,.0f} ha ; emprise + 500 m : "
          f"{emprise.geometry.area.iloc[0] / 1e4:,.0f} ha")
    print(f"Est Ensemble : {ee_union.geometry.area.iloc[0] / 1e4:,.0f} ha")
    print("Communes de l'emprise :", ", ".join(f"{c} {noms.get(c, '')}" for c in resultat["emprise"]))
    print("Communes du contexte  :", len(resultat["contexte"]))


if __name__ == "__main__":
    main()
