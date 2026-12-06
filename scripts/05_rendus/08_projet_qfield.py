"""Prépare les deux projets QField : « Relevé de l'état des chaussées » (DONNÉES FICTIVES – démonstration) et
« Inventaire du stationnement vélo » (données réelles, à vérifier sur le terrain).

Aucune donnée ouverte ne décrit l'état des chaussées de Montreuil : le formulaire de relevé est réel (c'est l'outil
qu'un agent utiliserait sur le terrain), mais les 12 relevés pré-remplis sont fictifs. Ils reprennent l'état simulé
en Phase 4 (voirie.releve_etat_fictif) et sont étiquetés « DONNÉES FICTIVES – démonstration » dans le nom du fichier,
le nom de la couche, un champ dédié et la légende.

Étapes :
1. export de PostGIS vers qfield/releve_voirie_DONNEES_FICTIVES/ :
   - referentiel_voirie.gpkg : tronçons de voie (Ville de Montreuil d'après APUR, Licence Ouverte 2.0) et limite communale ;
   - releve_etat_chaussee_DONNEES_FICTIVES.gpkg : couche de relevé (12 points fictifs) et domaine des états ;
2. construction du projet QGIS par qfield/creer_projet_qfield.py (Python de QGIS, profil temporaire), qui le relit et
   vérifie couches, widgets, valeurs par défaut et contraintes, puis exporte deux aperçus dans docs/img.

Inventaire du stationnement vélo (qfield/inventaire_stationnement_velo/) : données réelles, aucune simulation.
1. export de PostGIS :
   - reference_stationnement_velo.gpkg : ce que disent les sources, dans la commune : arceaux et Vélobox de la Ville
     (Licence Ouverte 2.0), stationnement vélo d'OpenStreetMap et stations Vélib' (ODbL) ; limite communale (IGN) ;
   - inventaire_stationnement_velo.gpkg : couche de saisie, vide au départ, et liste des types d'équipement ;
2. construction et contrôle par qfield/creer_projet_stationnement_velo.py (mêmes principes), aperçus dans docs/img.

Usage : .venv/Scripts/python.exe scripts/05_rendus/08_projet_qfield.py
Projet personnel – démonstration.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import geopandas as gpd
import numpy as np
import pyogrio
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "02_etl"))
from connexion import RACINE, connecter  # noqa: E402
from etl import ecrire_journal, journaliser  # noqa: E402

PYTHON_QGIS = os.environ.get("PYTHON_QGIS", r"C:\Program Files\QGIS 3.34.12\bin\python-qgis-ltr.bat")
CONSTRUCTEUR = RACINE / "qfield" / "creer_projet_qfield.py"
CONSTRUCTEUR_VELO = RACINE / "qfield" / "creer_projet_stationnement_velo.py"
DOSSIER_VELO = RACINE / "qfield" / "inventaire_stationnement_velo"
REFERENCE_VELO = DOSSIER_VELO / "reference_stationnement_velo.gpkg"
INVENTAIRE_VELO = DOSSIER_VELO / "inventaire_stationnement_velo.gpkg"
SOURCES_VELO = {  # source technique → libellé affiché sur le terrain (licences dans les métadonnées du projet)
    "montreuil_arceaux_velo": "Ville de Montreuil – arceaux",
    "montreuil_velobox": "Ville de Montreuil – Vélobox",
    "osm_stationnement_velo": "OpenStreetMap",
    "velib_stations": "Vélib' Métropole",
}
DOSSIER = RACINE / "qfield" / "releve_voirie_DONNEES_FICTIVES"
REFERENTIEL = DOSSIER / "referentiel_voirie.gpkg"
RELEVES = DOSSIER / "releve_etat_chaussee_DONNEES_FICTIVES.gpkg"
COUCHE_RELEVES = "releve_etat_chaussee_DONNEES_FICTIVES"
FICTIF = "DONNÉES FICTIVES – démonstration"
GRAINE = 93048
QUARTIER = 5  # Centre-ville : relevés de démonstration regroupés pour l'aperçu
TIRAGE = {1: 2, 2: 3, 3: 3, 4: 2, 5: 2}  # nombre de relevés fictifs par état (toutes les classes de la légende)
DEGRADATION = {  # observation simulée en Phase 4 → liste de choix du formulaire
    None: "Aucune",
    "Fissures ponctuelles": "Fissures",
    "Faïençage et nids-de-poule localisés": "Nids-de-poule",
    "Ornières et nids-de-poule, reprise structurelle à étudier": "Orniérage",
}


def lire(cx, sql: str, crs: int | None = 2154):
    cur = cx.execute(sql)
    noms = [d.name for d in cur.description]
    lignes = cur.fetchall()
    if crs is None:
        return [dict(zip(noms, l)) for l in lignes]
    return gpd.GeoDataFrame([dict(zip(noms[:-1], l[:-1])) for l in lignes],
                            geometry=shapely.from_wkb([bytes(l[-1]) for l in lignes]), crs=crs)


def exporter(cx) -> dict:
    DOSSIER.mkdir(parents=True, exist_ok=True)
    for f in (REFERENTIEL, RELEVES):
        if f.exists():
            f.unlink()
    troncons = lire(cx, """SELECT n_sq_tv, nom_voie, hierarchie_voie, id_quartier, round(longueur_m, 1)::float AS longueur_m,
                                  ST_AsBinary(geom) FROM voirie.troncon_voie ORDER BY n_sq_tv""")
    commune = lire(cx, "SELECT 'Montreuil' AS nom, '93048' AS code_insee, ST_AsBinary(geom) FROM ref.emprise WHERE code = 'montreuil'")
    pyogrio.write_dataframe(troncons, REFERENTIEL, layer="troncons_voie", driver="GPKG")
    pyogrio.write_dataframe(commune, REFERENTIEL, layer="limite_commune", driver="GPKG")

    domaine = lire(cx, "SELECT code::int AS code, libelle, description, couleur FROM voirie.dom_etat_chaussee WHERE actif ORDER BY ordre", None)
    candidats = lire(cx, f"""
        SELECT t.n_sq_tv, t.nom_voie, r.etat_chaussee::int AS etat, r.observation, ST_AsBinary(ST_LineInterpolatePoint(t.geom, 0.5))
        FROM voirie.troncon_voie t JOIN voirie.releve_etat_fictif r USING (n_sq_tv)
        WHERE t.id_quartier = {QUARTIER} AND t.nom_voie IS NOT NULL ORDER BY t.n_sq_tv""")
    rng = np.random.default_rng(GRAINE)
    tirage = []
    for etat, n in TIRAGE.items():
        pool = candidats[candidats.etat == etat]
        tirage.append(pool.iloc[sorted(rng.choice(len(pool), size=min(n, len(pool)), replace=False))])
    choisis = gpd.GeoDataFrame(np.concatenate([t.values for t in tirage]), columns=candidats.columns, geometry="geometry", crs=2154)
    debut = datetime(2026, 11, 16, 9, 0)
    releves = gpd.GeoDataFrame({
        "uuid": [str(uuid.uuid5(uuid.NAMESPACE_URL, f"sig_M/qfield/demo/{n}")) for n in choisis.n_sq_tv],
        "date_releve": [debut + timedelta(days=int(k // 4) + 2 * int(k // 8), minutes=int(37 * k % 360)) for k in range(len(choisis))],
        "agent": ["Agent A (fictif)" if k % 2 == 0 else "Agent B (fictif)" for k in range(len(choisis))],
        "n_sq_tv": choisis.n_sq_tv.astype("int64"),
        "nom_voie": choisis.nom_voie.astype(str),
        "etat_chaussee": choisis.etat.astype("int32"),
        "type_degradation": [DEGRADATION.get(o, "Autre") for o in choisis.observation],
        "urgence": (choisis.etat == 5).astype(bool),
        "photo": np.array([None] * len(choisis), dtype=object),
        "commentaire": ["Relevé de démonstration généré par script"] * len(choisis),
        "donnee_fictive": np.ones(len(choisis), dtype=bool),
        "mention": [FICTIF] * len(choisis),
    }, geometry=choisis.geometry.values, crs=2154)
    releves["photo"] = releves["photo"].astype("string")
    pyogrio.write_dataframe(releves, RELEVES, layer=COUCHE_RELEVES, driver="GPKG")
    pyogrio.write_dataframe(gpd.pd.DataFrame(domaine), RELEVES, layer="dom_etat_chaussee", driver="GPKG")
    return {"troncons": len(troncons), "releves": len(releves), "domaine": len(domaine),
            "repartition": releves.etat_chaussee.value_counts().sort_index().to_dict()}


def exporter_velo(cx) -> dict:
    """Référence (sources réelles, dans la commune) et couche d'inventaire vide."""
    DOSSIER_VELO.mkdir(parents=True, exist_ok=True)
    for f in (REFERENCE_VELO, INVENTAIRE_VELO):
        if f.exists():
            f.unlink()
    reference = lire(cx, """
        SELECT s.source, s.id_source, s.type_stationnement AS type, d.libelle AS type_libelle, s.nb_places,
               CASE WHEN s.couvert THEN 'oui' WHEN NOT s.couvert THEN 'non' END AS couvert,
               to_char(s.date_maj_source, 'YYYY-MM-DD') AS date_source, ST_AsBinary(s.geom)
        FROM mobilite.stationnement_velo s
        JOIN mobilite.dom_type_stationnement_velo d ON d.code = s.type_stationnement
        JOIN ref.emprise e ON e.code = 'montreuil' AND ST_Intersects(s.geom, e.geom)
        UNION ALL
        SELECT v.source, v.stationcode, 'VELIB', 'Station Vélib''', v.capacite, 'non', NULL, ST_AsBinary(v.geom)
        FROM mobilite.station_velib v
        JOIN ref.emprise e ON e.code = 'montreuil' AND ST_Intersects(v.geom, e.geom)
        ORDER BY 1, 2""")
    inconnues = set(reference.source) - set(SOURCES_VELO)
    if inconnues:
        raise ValueError(f"source sans libellé : {inconnues}")
    reference.insert(1, "source_libelle", reference.source.map(SOURCES_VELO))
    reference["nb_places"] = reference.nb_places.astype("Int32")  # entier, absent pour les Vélobox
    commune = lire(cx, "SELECT 'Montreuil' AS nom, '93048' AS code_insee, ST_AsBinary(geom) FROM ref.emprise WHERE code = 'montreuil'")
    pyogrio.write_dataframe(reference, REFERENCE_VELO, layer="stationnement_velo_reference", driver="GPKG")
    pyogrio.write_dataframe(commune, REFERENCE_VELO, layer="limite_commune", driver="GPKG")
    # types d'équipement : domaine de la base, sauf « Non précisé » (sans objet sur le terrain), plus Vélib'
    types = lire(cx, """SELECT code, libelle, couleur FROM mobilite.dom_type_stationnement_velo
                        WHERE actif AND code <> 'NON_PRECISE' ORDER BY ordre""", None)
    types.insert(len(types) - 1, {"code": "VELIB", "libelle": "Station Vélib'", "couleur": "#E08A00"})
    serie = gpd.pd.Series
    inventaire = gpd.GeoDataFrame({
        "uuid": serie(dtype="string"), "date_releve": serie(dtype="datetime64[ms]"), "agent": serie(dtype="string"),
        "ref_source": serie(dtype="string"), "ref_id": serie(dtype="string"), "ref_type": serie(dtype="string"),
        "ref_places": serie(dtype="int32"), "type_equipement": serie(dtype="string"),
        "places_constatees": serie(dtype="int32"), "etat": serie(dtype="string"), "couvert": serie(dtype="bool"),
        "occupation": serie(dtype="string"), "photo": serie(dtype="string"), "commentaire": serie(dtype="string"),
    }, geometry=gpd.GeoSeries([], crs=2154), crs=2154)
    pyogrio.write_dataframe(inventaire, INVENTAIRE_VELO, layer="inventaire_stationnement_velo", driver="GPKG",
                            geometry_type="Point")
    pyogrio.write_dataframe(gpd.pd.DataFrame(types), INVENTAIRE_VELO, layer="dom_type_equipement", driver="GPKG")
    comptes = reference.source_libelle.value_counts()
    dates = reference.loc[reference.source == "montreuil_arceaux_velo", "date_source"].dropna()
    (DOSSIER_VELO / "LISEZMOI_sources_et_licences.txt").write_text(
        "Inventaire du stationnement vélo – Montreuil (projet QField)\n"
        "Projet personnel – démonstration. Données réelles, à vérifier sur le terrain.\n\n"
        "reference_stationnement_velo.gpkg, couche stationnement_velo_reference "
        f"({len(reference)} emplacements dans la commune) :\n"
        f"- {comptes.get(SOURCES_VELO['montreuil_arceaux_velo'], 0)} arceaux, Ville de Montreuil, Licence Ouverte 2.0 (Etalab), "
        f"relevés du {dates.min()[8:10]}/{dates.min()[5:7]}/{dates.min()[:4]} au {dates.max()[8:10]}/{dates.max()[5:7]}/{dates.max()[:4]} ;\n"
        f"- {comptes.get(SOURCES_VELO['montreuil_velobox'], 0)} Vélobox, Ville de Montreuil, Licence Ouverte 2.0 (Etalab), "
        "nombre de places non renseigné ;\n"
        f"- {comptes.get(SOURCES_VELO['osm_stationnement_velo'], 0)} stationnements vélo, © contributeurs OpenStreetMap, ODbL 1.0 ;\n"
        f"- {comptes.get(SOURCES_VELO['velib_stations'], 0)} stations, Vélib' Métropole, ODbL 1.0.\n"
        "Les sources se recoupent : un même emplacement peut figurer deux fois. La couche combinée contient des données "
        "sous ODbL : elle est diffusée sous ODbL 1.0 (https://opendatacommons.org/licenses/odbl/1-0/), avec les mentions "
        "ci-dessus.\n\n"
        "reference_stationnement_velo.gpkg, couche limite_commune : IGN Admin Express, Licence Ouverte 2.0.\n"
        "Fond de plan (en ligne) : Plan IGN v2, IGN, Licence Ouverte 2.0.\n\n"
        "inventaire_stationnement_velo.gpkg : couche de saisie vide au départ, et liste des types d'équipement.\n"
        "Les relevés saisis sur le terrain gardent la référence de l'emplacement le plus proche (15 m au plus).\n\n"
        "Fichiers produits par scripts/05_rendus/08_projet_qfield.py et qfield/creer_projet_stationnement_velo.py "
        "(dépôt https://github.com/jauresmas/projets_sig).\n", encoding="utf-8")
    return {"reference": len(reference), "par_source": reference.source_libelle.value_counts().to_dict(), "types": len(types)}


def construire(script: Path, nom: str, t: float, n: int | None) -> bool:
    """Lance un constructeur dans le Python de QGIS et journalise ses contrôles."""
    proc = subprocess.run([PYTHON_QGIS, str(script)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    sortie = proc.stdout
    print("\n".join(l for l in sortie.splitlines() if l.strip() and not l.startswith("RESULTAT=")))
    ligne = next((l for l in sortie.splitlines() if l.startswith("RESULTAT=")), None)
    if proc.returncode != 0 or ligne is None:
        print(proc.stderr[-3000:])
        journaliser("qfield", nom, t, None, "ERREUR", "construction du projet QField en échec")
        return False
    resultat = json.loads(ligne[len("RESULTAT="):])
    echecs = [c for c in resultat["controles"] if not c["ok"]]
    journaliser("qfield", nom, t, n, "OK" if not echecs else "ERREUR",
                f"{len(resultat['controles']) - len(echecs)}/{len(resultat['controles'])} contrôles du projet QField conformes")
    return not echecs


def main() -> int:
    t = time.time()
    with connecter() as cx:
        bilan = exporter(cx)
        bilan_velo = exporter_velo(cx)
    print(f"données : {bilan['troncons']} tronçons, {bilan['releves']} relevés fictifs {bilan['repartition']}, domaine {bilan['domaine']} états")
    ok = construire(CONSTRUCTEUR, "releve_voirie_DONNEES_FICTIVES", t, bilan["releves"])
    t = time.time()
    print(f"stationnement vélo : {bilan_velo['reference']} emplacements de référence {bilan_velo['par_source']}, "
          f"{bilan_velo['types']} types d'équipement")
    ok = construire(CONSTRUCTEUR_VELO, "inventaire_stationnement_velo", t, bilan_velo["reference"]) and ok
    ecrire_journal()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
