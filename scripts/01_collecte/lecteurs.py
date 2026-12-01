"""Lecteurs dédiés aux jeux diffusés en fichiers (méthode `fichier` de sources.py).

Chaque lecteur reçoit la déclaration de la source, le dossier brut et l'option
`forcer`. Il renvoie `(table, infos)` : `table` est un GeoDataFrame en Lambert-93
déjà limité à la zone (ou un DataFrame pour un jeu attributaire), et `infos`
contient `url` (URL effectivement téléchargée), `millesime` et `notes`.
"""
from __future__ import annotations

import io
import re
import shutil
import subprocess
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio
from pyproj import Transformer

from commun import (CRS_L93, CRS_WGS84, bbox, codes_communes, datagouv_ressource, degzipper, dezipper,
                    get_json, selectionner, session, telecharger, zone)


def _points(df: pd.DataFrame, x: str, y: str, crs: str) -> gpd.GeoDataFrame:
    df = df.copy()
    df[x] = pd.to_numeric(df[x].astype(str).str.replace(",", ".", regex=False), errors="coerce")
    df[y] = pd.to_numeric(df[y].astype(str).str.replace(",", ".", regex=False), errors="coerce")
    df = df.dropna(subset=[x, y])
    return gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df[x], df[y]), crs=crs)


# ---------------------------------------------------------------------------- référentiels
def qpv(src, raw: Path, forcer: bool):
    res = datagouv_ressource(src["dataset_id"], r"qpv-2024-gpkg")
    z = dezipper(telecharger(res["url"], raw / Path(res["url"]).name, forcer))
    gpkg = next(z.rglob("*.gpkg"))
    couche = pyogrio.list_layers(gpkg)[0][0]
    gdf = gpd.read_file(gpkg, layer=couche)
    return selectionner(gdf, src["zone"]), {"url": res["url"], "millesime": "Géographie prioritaire 2024",
                                            "notes": f"Ressource du {str(res.get('last_modified'))[:10]}."}


def cadastre(src, raw: Path, forcer: bool):
    couche = src["couche_cadastre"]
    morceaux = []
    for code in codes_communes(src["zone"]):
        url = (f"https://cadastre.data.gouv.fr/data/etalab-cadastre/latest/geojson/communes/"
               f"{code[:2]}/{code}/cadastre-{code}-{couche}.json.gz")
        f = degzipper(telecharger(url, raw / f"cadastre-{code}-{couche}.json.gz", forcer))
        g = gpd.read_file(f)
        g["code_insee_source"] = code
        morceaux.append(g)
    gdf = pd.concat(morceaux, ignore_index=True)
    r = session().head("https://cadastre.data.gouv.fr/data/etalab-cadastre/latest/geojson/communes/93/93048/"
                       f"cadastre-93048-{couche}.json.gz", timeout=60, allow_redirects=True)
    return selectionner(gdf, src["zone"]), {
        "url": "https://cadastre.data.gouv.fr/data/etalab-cadastre/latest/geojson/communes/<dep>/<insee>/",
        "millesime": f"Édition « latest » publiée le {r.headers.get('Last-Modified', '?')[5:16]}",
        "notes": f"{len(morceaux)} communes ou arrondissements téléchargés."}


def ban(src, raw: Path, forcer: bool):
    codes = set(codes_communes(src["zone"]))
    morceaux = []
    for dep in sorted({c[:2] for c in codes}):
        url = f"https://adresse.data.gouv.fr/data/ban/adresses/latest/csv/adresses-{dep}.csv.gz"
        f = telecharger(url, raw / f"adresses-{dep}.csv.gz", forcer)
        df = pd.read_csv(f, sep=";", dtype=str, compression="gzip")
        morceaux.append(df[df["code_insee"].isin(codes)])
    df = pd.concat(morceaux, ignore_index=True)
    gdf = _points(df, "x", "y", CRS_L93)
    r = session().head("https://adresse.data.gouv.fr/data/ban/adresses/latest/csv/adresses-93.csv.gz", timeout=60)
    return selectionner(gdf, src["zone"]), {
        "url": "https://adresse.data.gouv.fr/data/ban/adresses/latest/csv/adresses-<dep>.csv.gz",
        "millesime": f"Export du {r.headers.get('Last-Modified', '?')[5:16]}", "notes": ""}


# ---------------------------------------------------------------------------- mobilités
def geovelo(src, raw: Path, forcer: bool):
    res = datagouv_ressource(src["dataset_id"], r"france-\d{8}\.geojson")
    f = telecharger(res["url"], raw / Path(res["url"]).name, forcer)
    lon_min, lat_min, lon_max, lat_max = bbox(src["zone"], CRS_WGS84)
    gdf = pyogrio.read_dataframe(f, bbox=(lon_min, lat_min, lon_max, lat_max))
    if gdf.crs is None:
        gdf = gdf.set_crs(CRS_WGS84)
    m = re.search(r"france-(\d{4})(\d{2})(\d{2})", res["url"])
    return selectionner(gdf, src["zone"]), {"url": res["url"],
                                            "millesime": f"Extraction du {m.group(3)}/{m.group(2)}/{m.group(1)}" if m else "",
                                            "notes": "Dérivé d'OpenStreetMap par Geovelo."}


def _baac_csv(url: str, dest: Path, forcer: bool) -> pd.DataFrame:
    f = telecharger(url, dest, forcer)
    brut = f.read_bytes()
    for enc in ("utf-8", "latin-1"):
        try:
            texte = brut.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    sep = ";" if texte[:2000].count(";") > texte[:2000].count(",") else ","
    df = pd.read_csv(io.StringIO(texte), sep=sep, dtype=str)
    df.columns = [c.strip().strip('"').strip("﻿") for c in df.columns]
    if "Accident_Id" in df.columns and "Num_Acc" not in df.columns:
        df = df.rename(columns={"Accident_Id": "Num_Acc"})
    return df


def baac(src, raw: Path, forcer: bool):
    codes = set(codes_communes(src["zone"]))
    d = get_json(f"https://www.data.gouv.fr/api/1/datasets/{src['dataset_id']}/")
    motifs = {"caract": r"(caract|carcteristiques)", "lieux": r"lieux", "vehicules": r"^vehicules[-_]", "usagers": r"usagers"}
    accidents, urls = [], []
    for an in src["annees"]:
        tables = {}
        for cle, motif in motifs.items():
            cand = [r for r in d["resources"] if str(an) in r["title"] and re.search(motif, r["title"], re.I)
                    and "immatricul" not in r["title"].lower()]
            if not cand:
                raise LookupError(f"BAAC {an} : fichier « {cle} » introuvable")
            r = cand[0]
            urls.append(r["url"])
            tables[cle] = _baac_csv(r["url"], raw / f"{cle}-{an}.csv", forcer)
        car = tables["caract"]
        car = car[car["com"].astype(str).str.zfill(5).isin(codes)].copy()
        us, ve = tables["usagers"], tables["vehicules"]
        us = us[us["Num_Acc"].isin(car["Num_Acc"])]
        ve = ve[ve["Num_Acc"].isin(car["Num_Acc"])]
        grav = us.assign(grav=us["grav"].astype(str).str.strip())
        agg = grav.groupby("Num_Acc").agg(
            nb_usagers=("grav", "size"),
            nb_tues=("grav", lambda s: int((s == "2").sum())),
            nb_hospitalises=("grav", lambda s: int((s == "3").sum())),
            nb_blesses_legers=("grav", lambda s: int((s == "4").sum())),
            pieton_implique=("catu", lambda s: bool((s.astype(str).str.strip() == "3").any())),
        )
        catv = ve.assign(catv=ve["catv"].astype(str).str.strip())
        agg_v = catv.groupby("Num_Acc").agg(
            nb_vehicules=("catv", "size"),
            velo_implique=("catv", lambda s: bool(s.isin(["1", "80"]).any())),
            edp_implique=("catv", lambda s: bool(s.isin(["50", "60"]).any())),
        )
        car = car.merge(agg, on="Num_Acc", how="left").merge(agg_v, on="Num_Acc", how="left")
        for c in ("nb_usagers", "nb_tues", "nb_hospitalises", "nb_blesses_legers", "nb_vehicules"):
            car[c] = pd.to_numeric(car[c], errors="coerce").fillna(0).astype(int)
        for c in ("pieton_implique", "velo_implique", "edp_implique"):  # 0/1 explicites (pas de booléen nul)
            car[c] = car[c].map(lambda v: 1 if v is True else 0).astype(int)
        car["annee"] = an
        accidents.append(car)
        # Copies filtrées des tables liées, pour la Phase 3 (modèle relationnel).
        for cle in ("lieux", "vehicules", "usagers"):
            t = tables[cle]
            t[t["Num_Acc"].isin(car["Num_Acc"])].assign(annee=an).to_csv(
                raw / f"{cle}-{an}-emprise.csv", sep=";", index=False, encoding="utf-8")
    df = pd.concat(accidents, ignore_index=True)
    lon = "long" if "long" in df.columns else "lon"
    gdf = _points(df, lon, "lat", CRS_WGS84)
    sortie = selectionner(gdf, src["zone"])
    hors = len(df) - len(sortie)
    return sortie, {"url": "; ".join(sorted(set(urls))[:2]) + " … (20 fichiers, voir data/raw/baac_accidents)",
                    "millesime": f"Accidents {src['annees'][0]}-{src['annees'][-1]}",
                    "notes": f"{hors} accident(s) des communes de l'emprise écarté(s) : coordonnées hors tampon ou absentes. "
                             "Gravité : codes ONISR (2 tué, 3 hospitalisé, 4 blessé léger). Vélo = catv 1 ou 80."}


def irve(src, raw: Path, forcer: bool):
    res = datagouv_ressource(src["dataset_id"], r"Consolidation de la derni")
    f = telecharger(res["url"], raw / Path(res["url"]).name, forcer)
    df = pd.read_csv(f, dtype=str, low_memory=False)
    x = "consolidated_longitude" if "consolidated_longitude" in df.columns else "longitude"
    y = "consolidated_latitude" if "consolidated_latitude" in df.columns else "latitude"
    gdf = _points(df, x, y, CRS_WGS84)
    lon_min, lat_min, lon_max, lat_max = bbox(src["zone"], CRS_WGS84)
    gdf = gdf.cx[lon_min:lon_max, lat_min:lat_max]
    m = re.search(r"(\d{8})\.csv", res["url"])
    return selectionner(gdf, src["zone"]), {
        "url": res["url"], "millesime": f"Consolidation du {m.group(1)[6:]}/{m.group(1)[4:6]}/{m.group(1)[:4]}" if m else "",
        "notes": "Un objet = un point de recharge (PDC) ; plusieurs PDC par station."}


# ---------------------------------------------------------------------------- INSEE
def bpe(src, raw: Path, forcer: bool):
    z = dezipper(telecharger(src["url_fichier"], raw / "BPE25.zip", forcer))
    csv = next(p for p in z.rglob("*") if p.suffix.lower() in (".csv", ".txt"))
    entete = pd.read_csv(csv, sep=";", nrows=0).columns
    col_com = next(c for c in ("DEPCOM", "depcom", "CODGEO") if c in entete)
    codes = set(codes_communes(src["zone"]))
    morceaux = [m[m[col_com].isin(codes)] for m in pd.read_csv(csv, sep=";", dtype=str, chunksize=500_000)]
    df = pd.concat(morceaux, ignore_index=True)
    cx = next(c for c in ("LAMBERT_X", "lambert_x", "X") if c in df.columns)
    cy = next(c for c in ("LAMBERT_Y", "lambert_y", "Y") if c in df.columns)
    sans_xy = int(df[cx].isna().sum())
    gdf = _points(df, cx, cy, CRS_L93)
    return selectionner(gdf, src["zone"]), {
        "url": src["url_fichier"], "millesime": "BPE 2025 (géographie au 1er janvier 2025)",
        "notes": f"{sans_xy} équipement(s) sans coordonnées écarté(s). Type d'équipement : champ TYPEQU (nomenclature BPE)."}


def rp_iris(src, raw: Path, forcer: bool):
    z = dezipper(telecharger(src["url_fichier"], raw / "base_ic_population_2023_xlsx.zip", forcer))
    xlsx = next(z.rglob("*.xlsx"))
    feuilles = pd.ExcelFile(xlsx).sheet_names
    feuille = next((f for f in feuilles if f.upper().startswith("IRIS")), feuilles[0])
    # Format 2023 : en-têtes en clair sur la 1re ligne, code IRIS à 9 caractères dans « Code géographique ».
    df = pd.read_excel(xlsx, sheet_name=feuille, header=0, dtype=str)
    col_code = next(c for c in df.columns if c.lower().startswith("code g"))
    df = df.rename(columns={col_code: "code_iris"})
    df.insert(1, "code_commune", df["code_iris"].str[:5])
    codes = set(codes_communes(src["zone"]))
    df = df[df["code_commune"].isin(codes)].reset_index(drop=True)
    return df, {"url": src["url_fichier"], "millesime": "Recensement 2023 (géographie au 1er janvier 2025)",
                "notes": f"Table attributaire (feuille « {feuille} ») ; jointure aux contours IRIS GE par le code IRIS. "
                         "Effectifs pondérés (décimaux) : arrondir à l'affichage."}


def filosofi(src, raw: Path, forcer: bool):
    z = dezipper(telecharger(src["url_fichier"], raw / "Filosofi2019_carreaux_200m_gpkg.zip", forcer))
    if not list(z.rglob("*.gpkg")):
        # L'archive INSEE contient un .7z : extraction avec 7-Zip (outil déjà présent sur le poste, cf. JOURNAL).
        sept = shutil.which("7z") or r"C:\Program Files\7-Zip\7z.exe"
        for arch in z.rglob("*.7z"):
            subprocess.run([sept, "x", str(arch), f"-o{arch.parent}", "-y"], check=True, capture_output=True)
    # Trois fichiers : métropole (_met), Martinique (_mart), La Réunion (_reun) ; on prend la métropole.
    gpkg = next(p for p in z.rglob("*.gpkg") if p.stem.lower().endswith("_met"))
    couches = [c[0] for c in pyogrio.list_layers(gpkg)]
    couche = couches[0]
    crs = pyogrio.read_info(gpkg, layer=couche)["crs"]
    t = Transformer.from_crs(CRS_L93, crs, always_xy=True)
    xmin, ymin, xmax, ymax = bbox(src["zone"])
    xs, ys = t.transform([xmin, xmax, xmin, xmax], [ymin, ymin, ymax, ymax])
    gdf = pyogrio.read_dataframe(gpkg, layer=couche, bbox=(min(xs), min(ys), max(xs), max(ys)))
    return selectionner(gdf, src["zone"]), {
        "url": src["url_fichier"], "millesime": "Revenus 2019 (Filosofi), carreaux de 200 m",
        "notes": f"Couche « {couche} », SCR d'origine {crs}. Valeurs imputées signalées par le champ i_est_200 "
                 "(secret statistique sous 11 ménages)."}


# ---------------------------------------------------------------------------- Géorisques
def georisques_wfs(src, raw: Path, forcer: bool):
    xmin, ymin, xmax, ymax = bbox(src["zone"])
    dest = raw / f"{src['typename'].split(':')[-1]}.gml"
    telecharger("https://www.georisques.gouv.fr/services", dest, forcer, params={
        "service": "WFS", "version": "1.1.0", "request": "GetFeature", "typename": src["typename"],
        "srsName": "EPSG:2154", "bbox": f"{xmin},{ymin},{xmax},{ymax},EPSG:2154"})
    try:
        gdf = gpd.read_file(dest)
    except Exception:
        gdf = gpd.GeoDataFrame(geometry=[], crs=CRS_L93)
    if gdf.crs is None:
        gdf = gdf.set_crs(CRS_L93)
    return selectionner(gdf, src["zone"]) if len(gdf) else gdf, {
        "url": f"https://www.georisques.gouv.fr/services?service=WFS&request=GetFeature&typename={src['typename']}",
        "millesime": "Base consultée le jour du téléchargement", "notes": ""}


def georisques_gaspar(src, raw: Path, forcer: bool):
    lignes = []
    for code in ("93048",):
        j = get_json("https://georisques.gouv.fr/api/v1/gaspar/risques", {"code_insee": code})
        for bloc in j.get("data", []):
            for r in bloc.get("risques_detail", []):
                lignes.append({"code_insee": code, "num_risque": r.get("num_risque"),
                               "libelle_risque": r.get("libelle_risque_long")})
    return pd.DataFrame(lignes), {"url": "https://georisques.gouv.fr/api/v1/gaspar/risques?code_insee=93048",
                                  "millesime": "Base GASPAR consultée le jour du téléchargement",
                                  "notes": "Table attributaire (Montreuil uniquement)."}


LECTEURS = {"qpv": qpv, "cadastre": cadastre, "ban": ban, "geovelo": geovelo, "baac": baac, "irve": irve,
            "bpe": bpe, "rp_iris": rp_iris, "filosofi": filosofi, "georisques_wfs": georisques_wfs,
            "georisques_gaspar": georisques_gaspar}
