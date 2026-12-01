"""Prépare le projet QField « Relevé de l'état des chaussées » – DONNÉES FICTIVES – démonstration.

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
        "uuid": [str(uuid.uuid5(uuid.NAMESPACE_URL, f"sig_montreuil/qfield/demo/{n}")) for n in choisis.n_sq_tv],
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


def main() -> int:
    t = time.time()
    with connecter() as cx:
        bilan = exporter(cx)
    print(f"données : {bilan['troncons']} tronçons, {bilan['releves']} relevés fictifs {bilan['repartition']}, domaine {bilan['domaine']} états")
    proc = subprocess.run([PYTHON_QGIS, str(CONSTRUCTEUR)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    sortie = proc.stdout
    print("\n".join(l for l in sortie.splitlines() if l.strip() and not l.startswith("RESULTAT=")))
    ligne = next((l for l in sortie.splitlines() if l.startswith("RESULTAT=")), None)
    if proc.returncode != 0 or ligne is None:
        print(proc.stderr[-3000:])
        journaliser("qfield", "releve_voirie_DONNEES_FICTIVES", t, None, "ERREUR", "construction du projet QField en échec")
        ecrire_journal()
        return 1
    resultat = json.loads(ligne[len("RESULTAT="):])
    echecs = [c for c in resultat["controles"] if not c["ok"]]
    statut = "OK" if not echecs else "ERREUR"
    journaliser("qfield", "releve_voirie_DONNEES_FICTIVES", t, bilan["releves"], statut,
                f"{len(resultat['controles']) - len(echecs)}/{len(resultat['controles'])} contrôles du projet QField conformes")
    ecrire_journal()
    return 0 if not echecs else 1


if __name__ == "__main__":
    sys.exit(main())
