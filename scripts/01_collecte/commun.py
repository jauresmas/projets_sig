"""Outils communs de la collecte (Phase 2).

Ce module ne contient ni URL de jeu de données ni licence : celles-ci sont
déclarées une seule fois dans `sources.py`.

Conventions :
- stockage et traitements en Lambert-93 (EPSG:2154) ;
- les fichiers bruts téléchargés vont dans `data/raw/<id>/`, tels quels (cache) ;
- les couches normalisées vont dans `data/interim/collecte/<id>.gpkg` ;
- on garde les objets qui **intersectent** la zone, sans les découper, pour ne pas
  casser les tronçons de réseau ni les polygones en limite.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import shutil
import sys
import time
import zipfile
from datetime import date, datetime
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from shapely.geometry import box
from urllib3.util.retry import Retry

RACINE = Path(__file__).resolve().parents[2]
DATA = RACINE / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim" / "collecte"
EMPRISE_GPKG = DATA / "interim" / "emprise.gpkg"
EMPRISE_JSON = DATA / "interim" / "emprise_communes.json"
CATALOGUE = DATA / "catalogue_sources.csv"
CRS_L93 = "EPSG:2154"
CRS_WGS84 = "EPSG:4326"
USER_AGENT = "portfolio-sig-demo/0.1 (python-requests; collecte de donnees ouvertes)"

_SESSION: requests.Session | None = None

# Console Windows (cp1252) : on force l'UTF-8 pour afficher les accents et les flèches.
for _flux in (sys.stdout, sys.stderr):
    if hasattr(_flux, "reconfigure"):
        _flux.reconfigure(encoding="utf-8", errors="replace")


def session() -> requests.Session:
    """Session HTTP avec relances automatiques (429, 5xx) et délai croissant."""
    global _SESSION
    if _SESSION is None:
        s = requests.Session()
        retry = Retry(total=5, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504),
                      allowed_methods=("GET", "POST", "HEAD"), raise_on_status=False)
        s.mount("https://", HTTPAdapter(max_retries=retry))
        s.mount("http://", HTTPAdapter(max_retries=retry))
        s.headers["User-Agent"] = USER_AGENT
        _SESSION = s
    return _SESSION


def get_json(url: str, params: dict | None = None, timeout: int = 120, post: bool = False) -> dict:
    s = session()
    r = s.post(url, data=params, timeout=timeout) if post else s.get(url, params=params, timeout=timeout)
    r.raise_for_status()
    return r.json()


def telecharger(url: str, dest: Path, forcer: bool = False, params: dict | None = None) -> Path:
    """Télécharge `url` vers `dest` (en flux), sauf si le fichier existe déjà."""
    if dest.exists() and dest.stat().st_size > 0 and not forcer:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with session().get(url, params=params, stream=True, timeout=300) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for bloc in r.iter_content(chunk_size=1 << 20):
                f.write(bloc)
    tmp.replace(dest)
    return dest


def degzipper(src: Path) -> Path:
    dest = src.with_suffix("")
    if not dest.exists():
        with gzip.open(src, "rb") as fi, open(dest, "wb") as fo:
            shutil.copyfileobj(fi, fo)
    return dest


def dezipper(src: Path) -> Path:
    dest = src.parent / src.stem
    if not dest.exists():
        with zipfile.ZipFile(src) as z:
            z.extractall(dest)
    return dest


# ---------------------------------------------------------------- emprises
def zone(nom: str = "emprise") -> gpd.GeoDataFrame:
    """`emprise` = Montreuil + 500 m ; `contexte` = Est Ensemble + 500 m (EPSG:2154)."""
    couche = {"emprise": "emprise_montreuil_500m", "contexte": "est_ensemble_500m"}[nom]
    if not EMPRISE_GPKG.exists():
        raise SystemExit("Emprise absente : lancer d'abord scripts/01_collecte/00_emprise.py")
    return gpd.read_file(EMPRISE_GPKG, layer=couche)


def bbox(nom: str = "emprise", crs: str = CRS_L93) -> tuple[float, float, float, float]:
    return tuple(zone(nom).to_crs(crs).total_bounds)


def codes_communes(nom: str = "emprise") -> list[str]:
    """Codes INSEE (arrondissements municipaux pour Paris) qui intersectent la zone."""
    return json.loads(EMPRISE_JSON.read_text(encoding="utf-8"))[nom]


def selectionner(gdf: gpd.GeoDataFrame, nom: str = "emprise") -> gpd.GeoDataFrame:
    """Reprojette en Lambert-93 et garde les objets qui intersectent la zone."""
    if gdf.crs is None:
        raise ValueError("couche sans système de coordonnées")
    gdf = gdf.to_crs(CRS_L93)
    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty]
    poly = zone(nom).geometry.union_all()
    return gdf[gdf.intersects(poly)].reset_index(drop=True)


# ---------------------------------------------------------------- lecteurs de services
def wfs_geoplateforme(typename: str, nom_zone: str = "emprise", page: int = 5000) -> gpd.GeoDataFrame:
    """WFS 2.0 de la Géoplateforme IGN, avec filtre BBOX en Lambert-93 et pagination."""
    xmin, ymin, xmax, ymax = bbox(nom_zone)
    morceaux, debut = [], 0
    while True:
        params = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": typename,
                  "SRSNAME": "EPSG:2154", "OUTPUTFORMAT": "application/json", "COUNT": page,
                  "STARTINDEX": debut, "BBOX": f"{xmin},{ymin},{xmax},{ymax},urn:ogc:def:crs:EPSG::2154"}
        j = get_json("https://data.geopf.fr/wfs/ows", params, timeout=300)
        feats = j.get("features", [])
        if not feats:
            break
        morceaux.append(gpd.GeoDataFrame.from_features(feats, crs=CRS_L93))
        if len(feats) < page:
            break
        debut += page
    if not morceaux:
        return gpd.GeoDataFrame(geometry=[], crs=CRS_L93)
    return pd.concat(morceaux, ignore_index=True)


def ods_export(domaine: str, dataset: str, dest_dir: Path, nom_zone: str | None = "emprise",
               where: str | None = None, forcer: bool = False) -> tuple[gpd.GeoDataFrame, dict]:
    """Export GeoJSON d'un jeu Opendatasoft (API Explore v2.1), filtré sur l'emprise si demandé."""
    meta = get_json(f"https://{domaine}/api/explore/v2.1/catalog/datasets/{dataset}")
    champs_geo = [f["name"] for f in meta.get("fields", []) if f.get("type") in ("geo_point_2d", "geo_shape")]
    filtres = [where] if where else []
    if nom_zone and champs_geo:
        lon_min, lat_min, lon_max, lat_max = bbox(nom_zone, CRS_WGS84)
        champ = next((c for c in champs_geo if c != "geo_shape"), champs_geo[0])
        filtres.append(f"in_bbox({champ}, {lat_min:.6f}, {lon_min:.6f}, {lat_max:.6f}, {lon_max:.6f})")
    params = {"where": " and ".join(f"({f})" for f in filtres)} if filtres else {}
    dest = dest_dir / f"{dataset}.geojson"
    telecharger(f"https://{domaine}/api/explore/v2.1/catalog/datasets/{dataset}/exports/geojson",
                dest, forcer=forcer, params=params)
    gdf = gpd.read_file(dest)
    if gdf.crs is None:
        gdf = gdf.set_crs(CRS_WGS84)
    return gdf, meta


def arcgis_query(url_couche: str, dest_dir: Path, nom_zone: str = "emprise", where: str = "1=1",
                 forcer: bool = False) -> tuple[gpd.GeoDataFrame, dict]:
    """Requête d'une couche ArcGIS Server (MapServer/FeatureServer) par lots d'identifiants."""
    meta = get_json(url_couche, {"f": "json"})
    dest = dest_dir / "objets.geojson"
    if not dest.exists() or forcer:
        xmin, ymin, xmax, ymax = bbox(nom_zone)
        env = json.dumps({"xmin": xmin, "ymin": ymin, "xmax": xmax, "ymax": ymax,
                          "spatialReference": {"wkid": 2154}})
        ids = get_json(url_couche + "/query", {"where": where, "geometry": env, "geometryType": "esriGeometryEnvelope",
                                               "inSR": 2154, "spatialRel": "esriSpatialRelIntersects",
                                               "returnIdsOnly": "true", "f": "json"}, post=True).get("objectIds") or []
        lot = min(int(meta.get("maxRecordCount") or 1000), 1000)
        feats = []
        for i in range(0, len(ids), lot):
            j = get_json(url_couche + "/query", {"objectIds": ",".join(map(str, ids[i:i + lot])), "outFields": "*",
                                                 "outSR": 4326, "f": "geojson"}, post=True, timeout=300)
            feats.extend(j.get("features", []))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
    gdf = gpd.read_file(dest)
    if gdf.crs is None:
        gdf = gdf.set_crs(CRS_WGS84)
    return gdf, meta


def datagouv_ressource(dataset_id: str, motif: str) -> dict:
    """Ressource la plus récente d'un jeu data.gouv.fr dont le titre ou l'URL contient `motif` (regex)."""
    import re
    d = get_json(f"https://www.data.gouv.fr/api/1/datasets/{dataset_id}/")
    cand = [r for r in d["resources"] if re.search(motif, f"{r.get('title')} {r.get('url')}", re.I)]
    if not cand:
        raise LookupError(f"aucune ressource « {motif} » dans {dataset_id}")
    cand.sort(key=lambda r: r.get("last_modified") or r.get("created_at") or "", reverse=True)
    return {**cand[0], "_dataset": d}


# ---------------------------------------------------------------- écriture et contrôle
def nettoyer_colonnes(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Rend les colonnes écrivables en GeoPackage (listes et dictionnaires convertis en texte)."""
    gdf = gdf.copy()
    for c in gdf.columns:
        if c == gdf.geometry.name:
            continue
        if gdf[c].map(lambda v: isinstance(v, (list, dict, tuple, set))).any():
            gdf[c] = gdf[c].map(lambda v: json.dumps(v, ensure_ascii=False, default=str)
                                if isinstance(v, (list, dict, tuple, set)) else v)
    gdf.columns = [str(c)[:63] for c in gdf.columns]
    return gdf


def ecrire(gdf: gpd.GeoDataFrame | pd.DataFrame, ident: str, couche: str | None = None) -> Path:
    INTERIM.mkdir(parents=True, exist_ok=True)
    dest = INTERIM / f"{ident}.gpkg"
    if isinstance(gdf, gpd.GeoDataFrame):
        nettoyer_colonnes(gdf).to_file(dest, layer=couche or ident, driver="GPKG", engine="pyogrio")
    else:
        gpd.GeoDataFrame(gdf).to_file(dest, layer=couche or ident, driver="GPKG", engine="pyogrio")
    return dest


def controle(gdf: gpd.GeoDataFrame | pd.DataFrame) -> dict:
    """Indicateurs de qualité minimaux, recalculés à chaque collecte."""
    if not isinstance(gdf, gpd.GeoDataFrame) or gdf.geometry.name not in gdf:
        return {"n": len(gdf), "types": "table", "invalides": 0, "vides": 0, "doublons_geom": 0}
    geom = gdf.geometry
    wkb = geom[geom.notna()].map(lambda g: hashlib.md5(g.wkb).hexdigest())
    return {
        "n": len(gdf),
        "types": ",".join(sorted(geom.geom_type.dropna().unique())),
        "invalides": int((~geom.is_valid & geom.notna()).sum()),
        "vides": int((geom.isna() | geom.is_empty).sum()),
        "doublons_geom": int(wkb.duplicated().sum()),
    }


def aujourd_hui() -> str:
    return date.today().isoformat()


def horodatage() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def pause(secondes: float) -> None:
    time.sleep(secondes)


def emprise_box(nom: str = "emprise", crs: str = CRS_WGS84):
    return box(*bbox(nom, crs))
