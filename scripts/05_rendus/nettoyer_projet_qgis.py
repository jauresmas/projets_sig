"""Nettoie un projet QGIS (.qgz) enregistré depuis QGIS Desktop, pour qu'il puisse être versionné et publié.

Projet personnel – démonstration. Quand on enregistre cartes/montreuil_cartes.qgz depuis QGIS (par exemple pour
garder la vue de départ ou l'état du panneau des couches), QGIS y ajoute ce que 03_cartes_qgis.py évite :
- le nom du compte Windows et la date d'enregistrement (attributs saveUser, saveUserFull et saveDateTime) ;
- des chemins absolus vers le disque local dans les cartes des mises en page (<LayerSet>).
Ce script retire les trois attributs et remplace les chemins absolus par des chemins relatifs « ./ », comme le fait
03_cartes_qgis.py ; il s'arrête si un chemin absolu vers le projet reste. Il ne touche ni aux couches, ni aux
styles, ni aux mises en page. Fermer le projet dans QGIS n'est pas nécessaire : QGIS ne relit pas le fichier.

Usage (Python du projet, sans QGIS) :
    .venv\\Scripts\\python.exe scripts\\05_rendus\\nettoyer_projet_qgis.py                 # cartes/montreuil_cartes.qgz
    .venv\\Scripts\\python.exe scripts\\05_rendus\\nettoyer_projet_qgis.py chemin\\projet.qgz
"""
from __future__ import annotations

import argparse
import os
import re
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
ATTRIBUTS = ("saveUser", "saveUserFull", "saveDateTime")


def nettoyer(qgz: Path) -> tuple[list[str], int]:
    """Nettoie le .qgz en place ; renvoie les attributs retirés et le nombre de chemins absolus remplacés."""
    with zipfile.ZipFile(qgz) as z:
        contenus = {n: z.read(n) for n in z.namelist()}
    nom_qgs = next(n for n in contenus if n.endswith(".qgs"))
    xml = contenus[nom_qgs].decode("utf-8")

    entete = re.search(r"<qgis [^>]*>", xml).group(0)
    retires = [a for a in ATTRIBUTS if re.search(rf'\s{a}="', entete)]
    xml = xml.replace(entete, re.sub(r'\s(?:%s)="[^"]*"' % "|".join(ATTRIBUTS), "", entete), 1)

    dossier = qgz.resolve().parent
    remplaces = 0
    for absolu in {str(dossier) + os.sep, str(dossier).replace(os.sep, "/") + "/"}:
        remplaces += xml.count(absolu)
        xml = xml.replace(absolu, "./")
    for chemin in (dossier, RACINE):
        if str(chemin) in xml or str(chemin).replace(os.sep, "/") in xml:
            raise RuntimeError(f"chemin absolu restant dans {qgz.name} : {chemin}")

    contenus[nom_qgs] = xml.encode("utf-8")
    with zipfile.ZipFile(qgz, "w", zipfile.ZIP_DEFLATED) as z:
        for n, octets in contenus.items():
            z.writestr(n, octets)
    return retires, remplaces


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("qgz", nargs="?", default=str(RACINE / "cartes" / "montreuil_cartes.qgz"),
                    help="projet .qgz à nettoyer (par défaut : cartes/montreuil_cartes.qgz)")
    qgz = Path(ap.parse_args().qgz)
    retires, remplaces = nettoyer(qgz)
    print(f"{qgz.name} : attributs retirés {retires or 'aucun'} ; chemins absolus remplacés : {remplaces}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
