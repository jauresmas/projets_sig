"""Chaîne ETL de la base sig_montreuil (Phases 3 et 4) : l'équivalent d'un enchaînement ModelBuilder, en script versionné.

Étapes, dans l'ordre :
  base            crée la base si besoin et exécute db/ddl/*.sql (schémas, domaines, tables, droits)
  domaines        charge les domaines figés (db/domaines/*.csv), les nomenclatures INSEE de la BPE,
                  le catalogue des sources (data/catalogue_sources.csv) et l'inventaire des nomenclatures
  transit         copie brute de chaque couche collectée (data/interim/collecte/*.gpkg, emprise, BAAC) dans le schéma transit
  transformation  exécute db/etl/*.sql : typage, domaines, géométries, clés, rattachements (transit → schémas thématiques)
  qualite         exécute les 25 contrôles (scripts/03_qualite) et génère docs/qualite/rapport_qualite.html
  analyses        exécute les cas d'usage (scripts/04_analyses : tables ana_*, jeu ouvert docs/opendata)
  documentation   régénère le dictionnaire de données, les fiches de métadonnées ISO 19139 / INSPIRE
                  et les schémas MCD / MPD (SVG, PNG si Inkscape est présent) à partir du catalogue de la base

Usage :
  .venv/Scripts/python.exe scripts/02_etl/etl.py                         # toutes les étapes
  .venv/Scripts/python.exe scripts/02_etl/etl.py --etapes transit,transformation
  .venv/Scripts/python.exe scripts/02_etl/etl.py --reinitialiser         # supprime puis recrée les schémas du projet

--reinitialiser n'agit que dans la base sig_montreuil (DROP SCHEMA … CASCADE des 9 schémas du projet).
Chaque opération est tracée dans qualite.journal_etl.
"""
from __future__ import annotations

import argparse
import csv
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import shapely
from psycopg import sql

from connexion import BASE, RACINE, connecter

DDL = RACINE / "db" / "ddl"
DOMAINES = RACINE / "db" / "domaines"
TRANSFO = RACINE / "db" / "etl"
INTERIM = RACINE / "data" / "interim" / "collecte"
EMPRISE_GPKG = RACINE / "data" / "interim" / "emprise.gpkg"
CATALOGUE = RACINE / "data" / "catalogue_sources.csv"
INVENTAIRE_NOMENCL = RACINE / "data" / "nomenclatures.csv"
NOMENCL = RACINE / "data" / "raw" / "nomenclatures"
BAAC = RACINE / "data" / "raw" / "baac_accidents"
SCHEMAS = ["transit", "ref", "voirie", "mobilite", "espaces_verts", "equipements", "socio", "qualite", "opendata"]
ETAPES = ["base", "domaines", "transit", "transformation", "qualite", "analyses", "documentation"]
SRID = 2154
MOTS_RESERVES = {"int", "user", "order", "group", "from", "select", "where", "table", "column", "end", "default",
                 "check", "limit", "offset", "desc", "asc", "primary", "references", "natural", "window", "geom"}

LANCEMENT = datetime.now(timezone.utc)
_journal: list[tuple] = []


# ----------------------------------------------------------------------------- journal
def journaliser(etape: str, objet: str, debut: float, nb: int | None, statut: str = "OK", message: str = "") -> None:
    d = datetime.fromtimestamp(debut, timezone.utc)
    f = max(datetime.now(timezone.utc), d)  # deux horloges : évite une fin antérieure d'1 µs au début
    _journal.append((LANCEMENT, etape, objet, d, f, nb, statut, message or None))
    print(f"  {statut:<13} {objet:<48} {'' if nb is None else nb:>8}  {time.time() - debut:6.1f} s"
          + (f"  {message[:90]}" if message else ""))


def ecrire_journal() -> None:
    if not _journal:
        return
    with connecter() as cx, cx.cursor() as cur:
        cur.executemany("INSERT INTO qualite.journal_etl (lancement, etape, objet, debut, fin, nb_lignes, statut, message) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", _journal)
    _journal.clear()


# ----------------------------------------------------------------------------- étape base
def etape_base(reinitialiser: bool) -> None:
    t0 = time.time()
    with connecter("postgres", autocommit=True) as cx:
        existe = cx.execute("SELECT 1 FROM pg_database WHERE datname = %s", (BASE,)).fetchone()
        if not existe:
            cx.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8'").format(sql.Identifier(BASE)))
            print(f"  base {BASE} créée")
    with connecter(autocommit=True) as cx:
        if reinitialiser:
            cx.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.SQL(", ").join(map(sql.Identifier, SCHEMAS))))
            print("  schémas du projet supprimés")
        present = cx.execute("SELECT to_regclass('ref.source') IS NOT NULL").fetchone()[0]
    if present:
        print("  structure déjà présente : DDL non rejoué (utiliser --reinitialiser pour la recréer)")
        return
    for f in sorted(DDL.glob("*.sql")):
        t = time.time()
        with connecter() as cx:
            cx.execute(f.read_text(encoding="utf-8"))
        journaliser("base", f"db/ddl/{f.name}", t, None)
    journaliser("base", "structure complète", t0, None)


# ----------------------------------------------------------------------------- étape domaines
def _vide(v):
    return None if v is None or (isinstance(v, str) and v.strip() == "") else v


def upsert(cur, table: str, lignes: list[dict]) -> int:
    if not lignes:
        return 0
    schema, nom = table.split(".")
    cols = list(lignes[0].keys())
    requete = sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) ON CONFLICT (code) DO UPDATE SET {}").format(
        sql.Identifier(schema), sql.Identifier(nom), sql.SQL(", ").join(map(sql.Identifier, cols)),
        sql.SQL(", ").join(sql.Placeholder() * len(cols)),
        sql.SQL(", ").join(sql.SQL("{0} = EXCLUDED.{0}").format(sql.Identifier(c)) for c in cols if c != "code"))
    cur.executemany(requete, [tuple(_vide(l[c]) for c in cols) for l in lignes])
    return len(lignes)


def lire_csv(chemin: Path, sep: str = ";") -> list[dict]:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            with open(chemin, encoding=enc, newline="") as f:
                lignes = list(csv.DictReader(f, delimiter=sep))
            mauvaises = [i + 2 for i, l in enumerate(lignes) if None in l or None in l.values()]
            if mauvaises:
                raise ValueError(f"{chemin.name} : nombre de champs incorrect ligne(s) {mauvaises}")
            return lignes
        except UnicodeDecodeError:
            continue
    raise ValueError(f"encodage non reconnu : {chemin}")


def code_licence(texte: str) -> str:
    t = texte.lower()
    if "odbl" in t:
        return "ODBL"
    if "institut paris region" in t:
        return "LO_IPR"
    if "licence ouverte" in t:
        return "LO2"
    raise ValueError(f"licence non reconnue : {texte}")


def etape_domaines() -> None:
    with connecter() as cx, cx.cursor() as cur:
        # 1. domaines figés : d'abord ceux sans colonne supplémentaire (ils peuvent être référencés par les autres)
        fichiers = sorted(DOMAINES.glob("*.csv"))
        standard = {"code", "libelle", "description", "ordre", "couleur"}
        for passe in (0, 1):
            for f in fichiers:
                lignes = lire_csv(f)
                if (set(lignes[0]) - standard != set()) != bool(passe):
                    continue
                t = time.time()
                n = upsert(cur, f.stem, lignes)
                journaliser("domaines", f.stem, t, n)
        # 2. nomenclatures INSEE de la BPE 2025
        t = time.time()
        varmod = pd.read_csv(NOMENCL / "BPE25_anonymisee_varmod.csv", sep=";", dtype=str, encoding="utf-8-sig")
        dom = varmod[varmod.COD_VAR == "DOM"]
        n = upsert(cur, "equipements.dom_domaine_bpe",
                   [{"code": r.COD_MOD, "libelle": r.LIB_MOD, "ordre": i + 1} for i, r in enumerate(dom.itertuples())])
        passage = pd.read_csv(NOMENCL / "BPE25_table_passage.csv", sep=",", dtype=str, encoding="utf-8-sig")
        sdom = passage.drop_duplicates("SDOM").sort_values("SDOM")
        n += upsert(cur, "equipements.dom_sous_domaine_bpe",
                    [{"code": r.SDOM, "libelle": f"{r.LIBELLE_SDOM} ({r.SDOM})", "domaine": r.DOM, "ordre": i + 1}
                     for i, r in enumerate(sdom.itertuples())])
        typequ = pd.read_csv(NOMENCL / "TYPEQU_2025.csv", sep=";", dtype=str, encoding="utf-8-sig")
        n += upsert(cur, "equipements.dom_type_equipement_bpe",
                    [{"code": r.TYPEQU, "libelle": r.LIB, "description": (r.DESCRIPTION or "")[:2000] or None,
                      "sous_domaine": r.SDOM, "ordre": i + 1} for i, r in enumerate(typequ.itertuples())])
        qxy = varmod[varmod.COD_VAR == "QUALITE_XY"]
        n += upsert(cur, "equipements.dom_qualite_xy_bpe",
                    [{"code": r.COD_MOD, "libelle": r.LIB_MOD, "ordre": i + 1} for i, r in enumerate(qxy.itertuples())])
        journaliser("domaines", "nomenclatures INSEE BPE 2025", t, n)
        # 3. catalogue des sources et inventaire des nomenclatures
        t = time.time()
        sources = lire_csv(CATALOGUE)
        cur.executemany(
            "INSERT INTO ref.source (id, theme, nom, producteur, url, licence, code_licence, date_telechargement, millesime, "
            "format, nb_objets, remarques_qualite, fichier_local, statut) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET "
            "theme=EXCLUDED.theme, nom=EXCLUDED.nom, producteur=EXCLUDED.producteur, url=EXCLUDED.url, licence=EXCLUDED.licence, "
            "code_licence=EXCLUDED.code_licence, date_telechargement=EXCLUDED.date_telechargement, millesime=EXCLUDED.millesime, "
            "format=EXCLUDED.format, nb_objets=EXCLUDED.nb_objets, remarques_qualite=EXCLUDED.remarques_qualite, "
            "fichier_local=EXCLUDED.fichier_local, statut=EXCLUDED.statut",
            [(s["id"], s["theme"], s["nom"], s["producteur"], s["url"], s["licence"], code_licence(s["licence"]),
              _vide(s["date_telechargement"]), _vide(s["millesime"]), _vide(s["format"]),
              int(s["nb_objets"]) if _vide(s["nb_objets"]) else None, _vide(s["remarques_qualite"]),
              _vide(s["fichier_local"]), _vide(s["statut"])) for s in sources])
        journaliser("domaines", "ref.source (catalogue)", t, len(sources))
        t = time.time()
        inv = lire_csv(INVENTAIRE_NOMENCL)
        cur.executemany(
            "INSERT INTO ref.nomenclature (id, titre, producteur, url, code_licence, date_telechargement, fichier_local, sha256, usage) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET titre=EXCLUDED.titre, url=EXCLUDED.url, "
            "date_telechargement=EXCLUDED.date_telechargement, sha256=EXCLUDED.sha256, usage=EXCLUDED.usage",
            [(r["id"], r["titre"], r["producteur"], r["url"], code_licence(r["licence"]), r["date_telechargement"],
              r["fichier_local"], r["sha256"], r["usage"]) for r in inv])
        journaliser("domaines", "ref.nomenclature", t, len(inv))


# ----------------------------------------------------------------------------- étape transit
def nom_colonne(nom: str, pris: set[str]) -> str:
    s = unicodedata.normalize("NFKD", str(nom)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_") or "col"
    if s[0].isdigit():
        s = "c_" + s
    if s in MOTS_RESERVES:
        s += "_"
    s = s[:60]
    base, i = s, 2
    while s in pris:
        s, i = f"{base}_{i}", i + 1
    pris.add(s)
    return s


def type_pg(serie: pd.Series) -> str:
    k = serie.dtype.kind
    if k == "b":
        return "boolean"
    if k in "iu":
        return "bigint"
    if k == "f":
        return "double precision"
    if k == "M":
        return "timestamptz" if getattr(serie.dt, "tz", None) is not None else "timestamp"
    return "text"


def valeur(v):
    if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NaT:
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return float(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    if isinstance(v, (list, dict, tuple, np.ndarray)):
        return str(list(v) if isinstance(v, np.ndarray) else v)
    return v


def charger_table(cur, table: str, df: pd.DataFrame) -> int:
    """Crée transit.<table> et y copie le DataFrame (géométrie en EWKB) par COPY."""
    est_geo = isinstance(df, gpd.GeoDataFrame) and df.geometry is not None and df.geometry.name in df.columns
    attrs = [c for c in df.columns if not (est_geo and c == df.geometry.name)]
    pris: set[str] = {"geom"}
    noms = {c: nom_colonne(c, pris) for c in attrs}
    defs = [sql.SQL("{} {}").format(sql.Identifier(noms[c]), sql.SQL(type_pg(df[c]))) for c in attrs]
    geoms = None
    if est_geo:
        g = df.geometry
        if g.crs is not None and g.crs.to_epsg() != SRID:
            g = g.to_crs(SRID)
        g = shapely.force_2d(g.values)
        types = {t for t in shapely.get_type_id(g[~shapely.is_missing(g)]).tolist()}
        noms_types = {0: "Point", 1: "LineString", 3: "Polygon", 4: "MultiPoint", 5: "MultiLineString", 6: "MultiPolygon"}
        type_geom = noms_types[types.pop()] if len(types) == 1 and next(iter(types)) in noms_types else "Geometry"
        defs.append(sql.SQL("geom geometry({}, {})").format(sql.SQL(type_geom), sql.Literal(SRID)))
        geoms = shapely.to_wkb(shapely.set_srid(g, SRID), hex=True, include_srid=True)
    ident = sql.Identifier("transit", table)
    cur.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(ident))
    cur.execute(sql.SQL("CREATE TABLE {} (fid_transit integer PRIMARY KEY, {})").format(ident, sql.SQL(", ").join(defs)))
    cols = [sql.Identifier("fid_transit")] + [sql.Identifier(noms[c]) for c in attrs] + ([sql.Identifier("geom")] if est_geo else [])
    valeurs = [df[c].to_numpy(dtype=object) for c in attrs]
    with cur.copy(sql.SQL("COPY {} ({}) FROM STDIN").format(ident, sql.SQL(", ").join(cols))) as cp:
        for i in range(len(df)):
            ligne = [i + 1] + [valeur(v[i]) for v in valeurs]
            if est_geo:
                ligne.append(geoms[i])
            cp.write_row(ligne)
    if est_geo:
        cur.execute(sql.SQL("CREATE INDEX ON {} USING gist (geom)").format(ident))
    cur.execute(sql.SQL("COMMENT ON TABLE {} IS {}").format(
        ident, sql.Literal(f"Transit – copie brute chargée par etl.py le {LANCEMENT:%Y-%m-%d %H:%M} UTC")))
    return len(df)


def etape_transit() -> None:
    couches = []
    for f in sorted(INTERIM.glob("*.gpkg")):
        for nom, _ in pyogrio.list_layers(f):
            couches.append((f, nom, f.stem if nom == f.stem else f"{f.stem}__{nom}"))
    for nom, _ in pyogrio.list_layers(EMPRISE_GPKG):
        couches.append((EMPRISE_GPKG, nom, f"emprise__{nom}"))
    with connecter() as cx, cx.cursor() as cur:
        for f, couche, table in couches:
            t = time.time()
            info = pyogrio.read_info(f, layer=couche)
            df = pyogrio.read_dataframe(f, layer=couche, read_geometry=info["geometry_type"] is not None)
            n = charger_table(cur, table, df)
            journaliser("transit", f"transit.{table}", t, n)
        for cle in ("usagers", "vehicules"):
            t = time.time()
            df = pd.concat([pd.read_csv(p, sep=";", dtype=str) for p in sorted(BAAC.glob(f"{cle}-*-emprise.csv"))],
                           ignore_index=True)
            df = df.apply(lambda s: s.str.strip())
            n = charger_table(cur, f"baac_{cle}", df)
            journaliser("transit", f"transit.baac_{cle}", t, n)


# ----------------------------------------------------------------------------- étape transformation
def etape_transformation() -> None:
    for f in sorted(TRANSFO.glob("*.sql")):
        texte = f.read_text(encoding="utf-8")
        cibles = re.findall(r"^-- cibles\s*:\s*(.+)$", texte, flags=re.M)
        cibles = [c.strip() for c in ",".join(cibles).split(",") if c.strip()]
        notices: list[str] = []
        t = time.time()
        with connecter() as cx:
            cx.add_notice_handler(lambda d: notices.append(d.message_primary))
            try:
                cx.execute(texte)
            except Exception as exc:
                journaliser("transformation", f"db/etl/{f.name}", t, None, "ERREUR", str(exc).splitlines()[0])
                raise
            for msg in notices:
                print(f"      · {msg}")
            journaliser("transformation", f"db/etl/{f.name}", t, None,
                        "AVERTISSEMENT" if any(m.startswith("ATTENTION") for m in notices) else "OK", " | ".join(notices))
            for c in cibles:
                t2 = time.time()
                n = cx.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(*c.split(".")))).fetchone()[0]
                journaliser("transformation", c, t2, n)
    t = time.time()
    with connecter(autocommit=True) as cx:
        cx.execute("ANALYZE")  # statistiques à jour pour le planificateur (index spatiaux)
    journaliser("transformation", "ANALYZE", t, None)


# ----------------------------------------------------------------------------- étapes qualite, analyses et documentation
def etape_qualite() -> None:
    import sys
    sys.path.insert(0, str(RACINE / "scripts" / "03_qualite"))
    from controle_qualite import executer
    from rapport import generer_rapport
    ecrire_journal()  # le rapport lit le journal du lancement en cours
    t = time.time()
    id_exec = executer(None, f"chaîne ETL du {LANCEMENT.astimezone():%d/%m/%Y %H:%M}")
    with connecter() as cx:
        nb, echecs = cx.execute("SELECT sum(nb_anomalies), count(*) FILTER (WHERE statut = 'ECHEC') FROM qualite.resultat "
                                "WHERE id_execution = %s", (id_exec,)).fetchone()
    journaliser("qualite", f"contrôles qualité, exécution n° {id_exec}", t, nb, "AVERTISSEMENT" if echecs else "OK",
                f"ATTENTION {echecs} contrôle(s) en échec" if echecs else "")
    ecrire_journal()
    t = time.time()
    chemin = generer_rapport(id_exec)
    journaliser("qualite", str(chemin.relative_to(RACINE)).replace("\\", "/"), t, None)


def etape_analyses() -> None:
    import sys
    sys.path.insert(0, str(RACINE / "scripts" / "04_analyses"))
    import analyses
    analyses.executer(journaliser)


def etape_documentation() -> None:
    import dictionnaire
    import metadonnees
    import schemas_modele
    t = time.time()
    fiches = metadonnees.generer()
    journaliser("documentation", "docs/metadonnees", t, len(fiches))
    t = time.time()
    dictionnaire.generer()
    journaliser("documentation", "docs/donnees/dictionnaire.html", t, None)
    t = time.time()
    schemas = schemas_modele.generer()
    journaliser("documentation", "docs/img (MCD, MPD)", t, len(schemas))


def main() -> None:
    p = argparse.ArgumentParser(description="Chaîne ETL sig_montreuil (Phases 3 et 4)")
    p.add_argument("--etapes", default=",".join(ETAPES), help=f"étapes à exécuter parmi {', '.join(ETAPES)}")
    p.add_argument("--reinitialiser", action="store_true", help="supprimer et recréer les schémas du projet")
    a = p.parse_args()
    etapes = [e.strip() for e in a.etapes.split(",") if e.strip()]
    inconnues = set(etapes) - set(ETAPES)
    if inconnues:
        p.error(f"étapes inconnues : {', '.join(sorted(inconnues))}")
    t0 = time.time()
    try:
        for e in ETAPES:
            if e in etapes:
                print(f"\n== {e}")
                {"base": lambda: etape_base(a.reinitialiser), "domaines": etape_domaines,
                 "transit": etape_transit, "transformation": etape_transformation,
                 "qualite": etape_qualite, "analyses": etape_analyses, "documentation": etape_documentation}[e]()
    finally:
        try:
            ecrire_journal()
        except Exception as exc:  # la base peut ne pas exister si l'étape base a échoué
            print(f"(journal non écrit : {exc})")
    print(f"\nTerminé en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
