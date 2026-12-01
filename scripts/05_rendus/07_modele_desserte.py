"""Exécute le modèle QGIS « Zone de desserte à pied » et le contre-valide avec PostGIS / pgRouting.

Cas testé : équipements sportifs de proximité en accès libre (43, Montreuil + 500 m), 6-17 ans, 500 m à pied.
- Entrées exportées de PostGIS vers data/interim/modele_desserte/entrees.gpkg (Lambert-93) ;
- modèle qgis/modeles/zone_desserte_a_pied.model3 lancé par qgis_process (profil QGIS temporaire) ;
- contrôle 1 : comparaison bâtiment par bâtiment avec le résultat de la Phase 4
  (equipements.ana_acces_sport_batiment.acces_500m, scripts/04_analyses/06_sport.sql) ;
- contrôle 2 : la règle du modèle QGIS est reproduite à l'identique dans PostGIS / pgRouting, pour séparer
  l'effet des règles de celui des outils ;
- résultat : docs/analyses/contre_validation_desserte.json + ligne dans qualite.journal_etl.

Les deux méthodes ne mesurent pas exactement la même chose, et c'est ce que le contrôle 1 doit montrer :
pgRouting (Phase 4) compte le trajet complet (porte → rue → réseau → équipement, accroches comprises) ; le modèle
QGIS suit le réseau depuis le point du réseau le plus proche de l'équipement et retient les bâtiments situés dans
une bande autour des portions de rues atteintes.

Usage : .venv/Scripts/python.exe scripts/05_rendus/07_modele_desserte.py [--tampon 30]
Projet personnel – démonstration.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

import geopandas as gpd
import pyogrio
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "02_etl"))
from connexion import RACINE, connecter  # noqa: E402
from etl import ecrire_journal, journaliser  # noqa: E402

QGIS_PROCESS = os.environ.get("QGIS_PROCESS", r"C:\Program Files\QGIS 3.34.12\bin\qgis_process-qgis-ltr.bat")
MODELE = RACINE / "qgis" / "modeles" / "zone_desserte_a_pied.model3"
DOSSIER = RACINE / "data" / "interim" / "modele_desserte"
ENTREES = DOSSIER / "entrees.gpkg"
SORTIE_JSON = RACINE / "docs" / "analyses" / "contre_validation_desserte.json"
PROJET = DOSSIER / "projet_calcul.qgs"
# Les algorithmes d'analyse de réseau exigent un projet QGIS ouvert (dans QGIS Desktop, c'est le projet courant) :
# en ligne de commande, on fournit un projet vide en Lambert-93, régénéré à chaque exécution.
PROJET_XML = """<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis projectname="Calcul zone de desserte (Projet personnel – démonstration)" version="3.34.12-Prizren">
  <projectCrs><spatialrefsys nativeFormat="Wkt"><authid>EPSG:2154</authid></spatialrefsys></projectCrs>
</qgis>
"""
SEUIL = 500
SEGMENTS = 8  # segments par quart de cercle du tampon QGIS (paramètre SEGMENTS du modèle)
TOLERANCE = 0.5  # tolérance topologique du graphe QGIS (paramètre TOLERANCE du modèle), m

REQUETES = {
    "reseau_pieton": "SELECT id, type_voie, nom, longueur_m, ST_AsBinary(geom) FROM mobilite.reseau_pieton_arc",
    "equipements_sport_libre": "SELECT equip_numero, equip_nom, type_equipement, ST_AsBinary(geom) FROM carto.equipement_sport_libre",
    "batiments": """
        SELECT b.cleabs, b.id_quartier, b.pop_6_17, b.dist_sport_m, b.acces_500m,
               (SELECT ST_Distance(a.geom, b.geom) FROM mobilite.reseau_pieton_arc a ORDER BY a.geom <-> b.geom LIMIT 1) AS accroche_m,
               ST_AsBinary(b.geom)
        FROM equipements.ana_acces_sport_batiment b""",
}


def sql_regle_qgis(seuil: float, tampon: float) -> list[str]:
    """Règle du modèle QGIS écrite en SQL : départ au point du réseau le plus proche de chaque équipement (sans coût
    d'accroche), plus courts chemins pgRouting, portions d'arcs atteintes à `seuil` m ou moins (arcs coupés au seuil),
    bâtiment desservi s'il est à `tampon` m ou moins de l'une d'elles. Valeurs numériques issues d'argparse."""
    s, b = float(seuil), float(tampon)
    return [
        """CREATE TEMP TABLE r_acces ON COMMIT DROP AS
           SELECT a.id AS arc, a.noeud_debut, a.noeud_fin, a.longueur_m, ST_LineLocatePoint(a.geom, e.geom) AS f
           FROM carto.equipement_sport_libre e
           CROSS JOIN LATERAL (SELECT * FROM mobilite.reseau_pieton_arc a ORDER BY a.geom <-> e.geom LIMIT 1) a""",
        """CREATE TEMP TABLE r_virtuel ON COMMIT DROP AS
           SELECT -row_number() OVER () AS id, 0::bigint AS source, target, cost FROM (
             SELECT noeud_debut AS target, f * longueur_m AS cost FROM r_acces
             UNION ALL SELECT noeud_fin, (1 - f) * longueur_m FROM r_acces) t""",
        f"""CREATE TEMP TABLE r_dist ON COMMIT DROP AS
           SELECT node, agg_cost AS d FROM pgr_drivingDistance(
             'SELECT id, noeud_debut AS source, noeud_fin AS target, longueur_m AS cost, longueur_m AS reverse_cost
              FROM mobilite.reseau_pieton_arc UNION ALL SELECT id, source, target, cost, cost FROM r_virtuel', 0, {s}, directed := false)
           WHERE node <> 0""",
        "CREATE INDEX ON r_dist (node)",
        f"""CREATE TEMP TABLE r_atteint ON COMMIT DROP AS
           SELECT arc, ST_Collect(g) AS geom FROM (
             SELECT a.id AS arc, ST_LineSubstring(a.geom, 0, least(1, ({s} - t.d) / a.longueur_m)) AS g
             FROM mobilite.reseau_pieton_arc a JOIN r_dist t ON t.node = a.noeud_debut WHERE a.longueur_m > 0
             UNION ALL
             SELECT a.id, ST_LineSubstring(a.geom, greatest(0, 1 - ({s} - t.d) / a.longueur_m), 1)
             FROM mobilite.reseau_pieton_arc a JOIN r_dist t ON t.node = a.noeud_fin WHERE a.longueur_m > 0
             UNION ALL
             SELECT a.id, ST_LineSubstring(a.geom, greatest(0, c.f - {s} / a.longueur_m), least(1, c.f + {s} / a.longueur_m))
             FROM r_acces c JOIN mobilite.reseau_pieton_arc a ON a.id = c.arc WHERE a.longueur_m > 0) t
           GROUP BY arc""",
        "CREATE INDEX ON r_atteint USING gist (geom)",
        f"""SELECT b.cleabs, (SELECT min(ST_Distance(r.geom, b.geom)) FROM r_atteint r WHERE ST_DWithin(r.geom, b.geom, {b + 5}))
            FROM equipements.ana_acces_sport_batiment b""",
    ]


def regle_qgis_postgis(cx, tampon: float) -> dict[str, float | None]:
    """Distance (m) de chaque bâtiment à la portion de réseau atteinte la plus proche (None au-delà de tampon + 5 m)."""
    requetes = sql_regle_qgis(SEUIL, tampon)
    for sql in requetes[:-1]:
        cx.execute(sql)
    resultat = {c: (None if d is None else float(d)) for c, d in cx.execute(requetes[-1]).fetchall()}
    cx.commit()  # supprime les tables temporaires
    return resultat


def exporter_entrees(cx) -> dict[str, gpd.GeoDataFrame]:
    DOSSIER.mkdir(parents=True, exist_ok=True)
    if ENTREES.exists():
        ENTREES.unlink()
    couches = {}
    for nom, sql in REQUETES.items():
        cur = cx.execute(sql)
        colonnes = [d.name for d in cur.description][:-1]
        lignes = cur.fetchall()
        gdf = gpd.GeoDataFrame([dict(zip(colonnes, l[:-1])) for l in lignes],
                               geometry=shapely.from_wkb([bytes(l[-1]) for l in lignes]), crs=2154)
        for c in gdf.columns:  # Decimal (numeric PostgreSQL) → float
            if c != "geometry" and gdf[c].dtype == object and len(gdf) and type(gdf[c].iloc[0]).__name__ == "Decimal":
                gdf[c] = gdf[c].astype(float)
        pyogrio.write_dataframe(gdf, ENTREES, layer=nom, driver="GPKG")
        couches[nom] = gdf
    return couches


def executer_modele(tampon: float) -> dict:
    sorties = {n: DOSSIER / f"{n}.gpkg" for n in ("zone_desservie", "batiments_desservis")}
    for chemin in sorties.values():
        if chemin.exists():
            chemin.unlink()
    PROJET.write_text(PROJET_XML, encoding="utf-8")
    entrees = {
        "project_path": str(PROJET),
        "inputs": {
            "reseau": f"{ENTREES}|layername=reseau_pieton",
            "destinations": f"{ENTREES}|layername=equipements_sport_libre",
            "batiments": f"{ENTREES}|layername=batiments",
            "distance": SEUIL,
            "tampon": tampon,
            "zone_desservie": str(sorties["zone_desservie"]),
            "batiments_desservis": str(sorties["batiments_desservis"]),
        },
        "ellipsoid": "EPSG:7019", "distance_units": "meters", "area_units": "m2",
    }
    env = dict(os.environ, QGIS_CUSTOM_CONFIG_PATH=tempfile.mkdtemp(prefix="qgis_profil_sig_montreuil_"))
    proc = subprocess.run([QGIS_PROCESS, "--json", "run", str(MODELE), "-"], input=json.dumps(entrees),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    debut_json = proc.stdout.find("{")
    if proc.returncode != 0 or debut_json < 0:
        raise RuntimeError(f"qgis_process a échoué ({proc.returncode}) :\n{proc.stderr[-2000:]}\n{proc.stdout[-2000:]}")
    return {"reponse": json.loads(proc.stdout[debut_json:]), "sorties": sorties}


def pct(a: float, b: float, dec: int = 1) -> float:
    return round(100 * a / b, dec) if b else 0.0


def virgule(x: float, dec: int = 2) -> str:
    return f"{x:.{dec}f}".replace(".", ",")


def mediane(serie) -> float | None:
    v = [x for x in serie if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return round(float(statistics.median(v)), 1) if v else None


def comparer(batiments: gpd.GeoDataFrame, desservis: set[str], zone: gpd.GeoDataFrame, tampon: float,
             d_bande: dict[str, float | None]) -> dict:
    b = batiments.copy()
    b["qgis"] = b["cleabs"].isin(desservis)
    b["pgr"] = b["acces_500m"].astype(bool)
    b["d_bande"] = b["cleabs"].map(d_bande)
    b["regle"] = b["d_bande"].fillna(10**6) <= tampon
    pop = b["pop_6_17"].sum()

    # Contrôle 1 : modèle QGIS / résultat de la Phase 4
    matrice = {}
    for pgr in (True, False):
        for qg in (True, False):
            s = b[(b.pgr == pgr) & (b.qgis == qg)]
            matrice[f"phase4_{'oui' if pgr else 'non'}__qgis_{'oui' if qg else 'non'}"] = {
                "batiments": int(len(s)), "pop_6_17": round(float(s.pop_6_17.sum()), 1)}
    disc = b[b.pgr != b.qgis]
    qgis_seul, pgr_seul = b[b.qgis & ~b.pgr], b[b.pgr & ~b.qgis]
    ecart_seuil = (disc["dist_sport_m"].fillna(10**6) - SEUIL).abs()

    # Contrôle 2 : modèle QGIS / même règle dans PostGIS
    residus = b[b.regle != b.qgis]
    erreur_corde = tampon * (1 - math.cos(math.pi / (4 * SEGMENTS)))  # flèche max. d'un segment du tampon (polygone inscrit)
    d_residus = residus.d_bande.dropna()
    ecart_limite = round(float(tampon - d_residus.min()), 2) if len(d_residus) else 0.0
    explique = len(d_residus) == len(residus) and ecart_limite <= erreur_corde + TOLERANCE
    return {
        "batiments": int(len(b)),
        "pop_6_17": round(float(pop), 1),
        "zone_desservie_ha": round(float(zone.area.sum()) / 1e4, 1),
        "controle_1_phase4": {
            "question": "Le modèle QGIS retrouve-t-il le résultat de la Phase 4 (pgRouting, trajet complet) ?",
            "part_6_17_desservie_phase4_pct": pct(b.loc[b.pgr, "pop_6_17"].sum(), pop),
            "part_6_17_desservie_modele_qgis_pct": pct(b.loc[b.qgis, "pop_6_17"].sum(), pop),
            "accord_batiments_pct": pct(len(b) - len(disc), len(b)),
            "accord_pop_6_17_pct": pct(pop - disc.pop_6_17.sum(), pop),
            "matrice": matrice,
            "discordances": {
                "batiments": int(len(disc)),
                "part_a_moins_de_50m_du_seuil_pct": pct(int((ecart_seuil <= 50).sum()), len(disc)),
                "part_a_moins_de_100m_du_seuil_pct": pct(int((ecart_seuil <= 100).sum()), len(disc)),
                "qgis_seul": {
                    "batiments": int(len(qgis_seul)),
                    "distance_phase4_mediane_m": mediane(qgis_seul.dist_sport_m),
                    "accroche_mediane_m": mediane(qgis_seul.accroche_m),
                    "lecture": "Bâtiments proches d'une rue atteinte, mais dont le trajet complet (accroches comprises) dépasse 500 m.",
                },
                "phase4_seul": {
                    "batiments": int(len(pgr_seul)),
                    "distance_phase4_mediane_m": mediane(pgr_seul.dist_sport_m),
                    "accroche_mediane_m": mediane(pgr_seul.accroche_m),
                    "part_accroche_superieure_au_tampon_pct": pct(int((pgr_seul.accroche_m > tampon).sum()), len(pgr_seul)),
                    "lecture": f"Bâtiments à 500 m ou moins selon la Phase 4 mais à plus de {tampon:g} m de toute rue atteinte "
                               "(cœurs d'îlot, résidences en retrait).",
                },
            },
        },
        "controle_2_meme_regle": {
            "question": "À règle identique, QGIS et PostGIS / pgRouting donnent-ils le même résultat ?",
            "regle": (f"départ au point du réseau le plus proche de l'équipement, {SEUIL} m sur le réseau (arcs coupés au seuil), "
                      f"bâtiment à {tampon:g} m ou moins d'une portion atteinte"),
            "batiments_desservis_postgis": int(b.regle.sum()),
            "batiments_desservis_qgis": int(b.qgis.sum()),
            "accord_batiments_pct": pct(len(b) - len(residus), len(b), 2),
            "residus": int(len(residus)),
            "residus_qgis_seul": int((b.qgis & ~b.regle).sum()),
            "residus_postgis_seul": int((b.regle & ~b.qgis).sum()),
            "distance_residus_m": sorted(round(float(x), 2) for x in residus.d_bande.dropna()),
            "ecart_max_a_la_limite_m": ecart_limite,
            "fleche_max_du_tampon_m": round(erreur_corde, 2),
            "tolerance_topologique_m": TOLERANCE,
            "lecture": ("Aucun résidu." if not len(residus) else
                        f"Les {len(residus)} résidus sont tous à moins de {virgule(ecart_limite)} m de la limite des {tampon:g} m : effets de bord "
                        f"géométriques (tampon QGIS en polygone inscrit, flèche ≤ {virgule(erreur_corde)} m ; tolérance topologique du graphe "
                        f"de {virgule(TOLERANCE, 1)} m). Aucun écart de calcul de réseau." if explique else
                        "Résidus à examiner : certains ne s'expliquent pas par les approximations géométriques."),
        },
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Exécute et contre-valide le modèle QGIS de zone de desserte")
    p.add_argument("--tampon", type=float, default=30.0, help="bande d'accès autour des rues atteintes (m)")
    a = p.parse_args()
    t = time.time()
    with connecter() as cx:
        couches = exporter_entrees(cx)
        d_bande = regle_qgis_postgis(cx, a.tampon)
    print(f"entrées : {', '.join(f'{k} {len(v)}' for k, v in couches.items())} → {ENTREES.relative_to(RACINE)}")
    t_modele = time.time()
    resultat = executer_modele(a.tampon)
    duree = round(time.time() - t_modele, 1)
    desservis = gpd.read_file(resultat["sorties"]["batiments_desservis"])
    zone = gpd.read_file(resultat["sorties"]["zone_desservie"])
    print(f"modèle : {len(desservis)} bâtiments desservis, zone {zone.area.sum() / 1e4:.1f} ha ({duree} s)")

    r = comparer(couches["batiments"], set(desservis["cleabs"]), zone, a.tampon, d_bande)
    document = {
        "titre": "Contre-validation du modèle QGIS « Zone de desserte à pied » (cas sport, 6-17 ans, 500 m)",
        "date": date.today().isoformat(),
        "mention": "Projet personnel – démonstration",
        "modele": "qgis/modeles/zone_desserte_a_pied.model3",
        "script": "scripts/05_rendus/07_modele_desserte.py",
        "reference_phase4": "equipements.ana_acces_sport_batiment.acces_500m (scripts/04_analyses/06_sport.sql, pgr_drivingDistance)",
        "parametres": {"distance_m": SEUIL, "tampon_m": a.tampon, "segments_par_quart_de_cercle": SEGMENTS,
                       "strategie": "plus court chemin, réseau non orienté", "tolerance_topologique_m": 0.5,
                       "destinations": len(couches["equipements_sport_libre"]), "arcs_reseau": len(couches["reseau_pieton"])},
        "differences_de_methode_avec_la_phase4": [
            "La Phase 4 additionne l'accroche du bâtiment à la rue et celle de l'équipement au réseau ; le modèle QGIS ne compte que le réseau.",
            "Le modèle QGIS retient un bâtiment s'il est à moins de la largeur de bande d'une rue atteinte ; la Phase 4 rattache chaque bâtiment à l'arc le plus proche, quelle que soit sa distance.",
        ],
        "resultats": r,
        "duree_modele_s": duree,
        "sources": [
            {"jeu": "Réseau piéton", "source": "OpenStreetMap (contributeurs)", "licence": "ODbL 1.0"},
            {"jeu": "Équipements sportifs (Data ES)", "source": "Ministère des Sports", "licence": "Licence Ouverte 2.0"},
            {"jeu": "Bâtiments et population estimée", "source": "IGN BD TOPO, INSEE RP 2023 et Filosofi 2019", "licence": "Licence Ouverte 2.0"},
        ],
    }
    SORTIE_JSON.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")

    c1, c2 = r["controle_1_phase4"], r["controle_2_meme_regle"]
    print(f"contrôle 1 (Phase 4) : 6-17 ans desservis {c1['part_6_17_desservie_phase4_pct']} % (Phase 4) / "
          f"{c1['part_6_17_desservie_modele_qgis_pct']} % (QGIS) ; accord {c1['accord_batiments_pct']} % des bâtiments, "
          f"{c1['accord_pop_6_17_pct']} % des 6-17 ans")
    print("   discordances :", json.dumps(c1["discordances"], ensure_ascii=False))
    print(f"contrôle 2 (même règle) : accord {c2['accord_batiments_pct']} % ; résidus {c2['residus']} "
          f"(QGIS seul {c2['residus_qgis_seul']}, PostGIS seul {c2['residus_postgis_seul']}) à {c2['distance_residus_m']} m")
    print("   ", c2["lecture"])
    print(f"écrit : {SORTIE_JSON.relative_to(RACINE)}")
    statut = "OK" if c2["accord_batiments_pct"] >= 99.5 and not c2["lecture"].startswith("Résidus à examiner") else "AVERTISSEMENT"
    journaliser("modele_qgis", "zone_desserte_a_pied", t, len(desservis), statut,
                f"même règle que PostGIS : accord {c2['accord_batiments_pct']} % ; avec la Phase 4 : {c1['accord_batiments_pct']} % "
                f"(conventions différentes) ; 6-17 ans desservis {c1['part_6_17_desservie_modele_qgis_pct']} %")
    ecrire_journal()
    return 0 if statut == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
