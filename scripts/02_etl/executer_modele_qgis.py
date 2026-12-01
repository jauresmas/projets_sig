"""Exécute le modèle graphique QGIS qgis/modeles/preparation_couche.model3 en ligne de commande (qgis_process).

Le modèle (équivalent ModelBuilder) prépare une couche collectée : reprojection EPSG:2154, réparation des géométries,
extraction sur l'emprise Montreuil + 500 m, suppression des doublons géométriques, champs source et date_import.
Ce script l'enchaîne dans la chaîne Python, comme un modèle ModelBuilder appelé depuis ArcPy.

Usage :
  .venv/Scripts/python.exe scripts/02_etl/executer_modele_qgis.py osm_mobilier osm_stationnement_velo
  .venv/Scripts/python.exe scripts/02_etl/executer_modele_qgis.py osm_mobilier --sortie postgis

Sorties : data/interim/modele/<source>.gpkg (par défaut) ou table transit.<source>__modele (--sortie postgis).
Le profil QGIS de l'utilisateur n'est pas utilisé : qgis_process tourne dans un profil temporaire
(QGIS_CUSTOM_CONFIG_PATH) et la connexion PostGIS passe par une URI sans mot de passe (pgpass).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
import time

import pyogrio

from connexion import RACINE, connecter, parametres
from etl import journaliser, ecrire_journal

QGIS_PROCESS = os.environ.get("QGIS_PROCESS", r"C:\Program Files\QGIS 3.34.12\bin\qgis_process-qgis-ltr.bat")
MODELE = RACINE / "qgis" / "modeles" / "preparation_couche.model3"
COLLECTE = RACINE / "data" / "interim" / "collecte"
EMPRISE = RACINE / "data" / "interim" / "emprise.gpkg"
SORTIES = RACINE / "data" / "interim" / "modele"


def uri_postgis(table: str) -> str:
    p = parametres()
    return (f"postgis:dbname='{p['dbname']}' host={p['host']} port={p['port']} user='{p['user']}' "
            f"sslmode=disable table=\"transit\".\"{table}\" (geom)")


def executer(source: str, sortie: str) -> dict:
    entree = COLLECTE / f"{source}.gpkg"
    if not entree.exists():
        raise FileNotFoundError(entree)
    if sortie == "postgis":
        destination = uri_postgis(f"{source}__modele")
        with connecter() as cx:  # le modèle crée la table : on supprime l'éventuelle version précédente
            cx.execute(f'DROP TABLE IF EXISTS transit."{source}__modele"')
    else:
        SORTIES.mkdir(parents=True, exist_ok=True)
        destination = str(SORTIES / f"{source}.gpkg")
        if os.path.exists(destination):
            os.remove(destination)
    entrees = {
        "inputs": {
            "couche_source": str(entree),
            "emprise": f"{EMPRISE}|layername=emprise_montreuil_500m",
            "identifiant_source": source,
            "couche_de_sortie": destination,
        },
        "ellipsoid": "EPSG:7019", "distance_units": "meters", "area_units": "m2",
    }
    env = dict(os.environ, QGIS_CUSTOM_CONFIG_PATH=tempfile.mkdtemp(prefix="qgis_profil_sig_montreuil_"))
    proc = subprocess.run([QGIS_PROCESS, "--json", "run", str(MODELE), "-"], input=json.dumps(entrees),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    debut_json = proc.stdout.find("{")
    if proc.returncode != 0 or debut_json < 0:
        raise RuntimeError(f"qgis_process a échoué ({proc.returncode}) :\n{proc.stderr[-2000:]}\n{proc.stdout[-2000:]}")
    return json.loads(proc.stdout[debut_json:])


def main() -> None:
    p = argparse.ArgumentParser(description="Exécute le modèle QGIS de préparation de couche")
    p.add_argument("sources", nargs="+", help="identifiants ref.source (fichiers data/interim/collecte/<id>.gpkg)")
    p.add_argument("--sortie", choices=["gpkg", "postgis"], default="gpkg")
    a = p.parse_args()
    for source in a.sources:
        t = time.time()
        resultat = executer(source, a.sortie)
        n_entree = pyogrio.read_info(COLLECTE / f"{source}.gpkg")["features"]
        if a.sortie == "postgis":
            with connecter() as cx:
                n_sortie = cx.execute(f'SELECT count(*) FROM transit."{source}__modele"').fetchone()[0]
            cible = f"transit.{source}__modele"
        else:
            n_sortie = pyogrio.read_info(SORTIES / f"{source}.gpkg")["features"]
            cible = f"data/interim/modele/{source}.gpkg"
        message = (f"{n_entree} objets en entrée → {n_sortie} en sortie ({n_entree - n_sortie} écartés : "
                   f"hors emprise ou doublons géométriques) ; sortie {cible}")
        journaliser("modele_qgis", source, t, n_sortie, "OK", message)
        if "results" not in resultat:
            print("   réponse qgis_process inattendue :", list(resultat)[:10])
    ecrire_journal()


if __name__ == "__main__":
    main()
