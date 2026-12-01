"""Téléchargement des nomenclatures et notices officielles utilisées pour les domaines de valeurs.

Ces fichiers ne sont pas des jeux de données géographiques : ce sont les listes de codes et les notices
publiées par les producteurs des données déjà collectées (INSEE, L'Institut Paris Region). Elles
servent à remplir les tables de domaines de la base (Phase 3) sans rien inventer.

Usage :
    .venv/Scripts/python.exe scripts/01_collecte/nomenclatures.py [--forcer]

Sortie : data/raw/nomenclatures/<fichier> et data/nomenclatures.csv (inventaire avec source et licence).
"""
from __future__ import annotations

import argparse
import csv
import hashlib

from commun import DATA, RACINE, RAW, aujourd_hui, telecharger

DOSSIER = RAW / "nomenclatures"
INVENTAIRE = DATA / "nomenclatures.csv"
LO2 = "Licence Ouverte 2.0 (Etalab)"

NOMENCLATURES = [
    {"id": "insee_bpe2025_typequ", "producteur": "INSEE", "licence": LO2,
     "titre": "BPE 2025 – Liste des types d'équipements (TYPEQU)",
     "url": "https://www.insee.fr/fr/metadonnees/source/fichier/TYPEQU_2025.csv",
     "fichier": "TYPEQU_2025.csv", "usage": "equipements.dom_type_equipement_bpe"},
    {"id": "insee_bpe2025_table_passage", "producteur": "INSEE", "licence": LO2,
     "titre": "BPE 2025 – Table de passage domaines / sous-domaines / types d'équipements",
     "url": "https://www.insee.fr/fr/metadonnees/source/fichier/BPE25_table_passage.csv",
     "fichier": "BPE25_table_passage.csv", "usage": "equipements.dom_domaine_bpe, dom_sous_domaine_bpe"},
    {"id": "insee_bpe2025_varmod", "producteur": "INSEE", "licence": LO2,
     "titre": "BPE 2025 – Dictionnaire des variables et modalités (csv)",
     "url": "https://www.insee.fr/fr/metadonnees/source/fichier/BPE25_anonymisee_varmod.csv",
     "fichier": "BPE25_anonymisee_varmod.csv", "usage": "equipements.dom_qualite_xy_bpe"},
    {"id": "ipr_lcz_icu2022_metadonnees", "producteur": "L'Institut Paris Region", "licence": LO2,
     "titre": "Îlots de chaleur urbains – métadonnée LCZ_ICU2022 (PDF)",
     "url": "https://www.institutparisregion.fr/fileadmin/DataStorage/IauEtVous/CartesEtDonnees/"
            "cartesetdonnees/opendata/MetaPDF/LCZ_ICU2022.pdf",
     "fichier": "LCZ_ICU2022.pdf", "usage": "espaces_verts.dom_lcz"},
    {"id": "ipr_lcz_icu2022_champs", "producteur": "L'Institut Paris Region", "licence": LO2,
     "titre": "Îlots de chaleur urbains – liste des indicateurs aléa / vulnérabilité (PDF)",
     "url": "https://www.institutparisregion.fr/fileadmin/DataStorage/IauEtVous/CartesEtDonnees/"
            "cartesetdonnees/opendata/MetaPDF/ICU_LCZ_Alea_Vuln_Champs_2022.pdf",
     "fichier": "ICU_LCZ_Alea_Vuln_Champs_2022.pdf", "usage": "espaces_verts.dom_classe_chaleur"},
]

COLONNES = ["id", "titre", "producteur", "url", "licence", "date_telechargement", "fichier_local",
            "taille_octets", "sha256", "usage"]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--forcer", action="store_true", help="retélécharger même si le fichier existe")
    args = p.parse_args()
    lignes = []
    for n in NOMENCLATURES:
        dest = telecharger(n["url"], DOSSIER / n["fichier"], forcer=args.forcer)
        contenu = dest.read_bytes()
        lignes.append({**{k: n[k] for k in ("id", "titre", "producteur", "url", "licence", "usage")},
                       "date_telechargement": aujourd_hui(),
                       "fichier_local": dest.relative_to(RACINE).as_posix(),
                       "taille_octets": len(contenu), "sha256": hashlib.sha256(contenu).hexdigest()})
        print(f"→ {n['id']:<32} {len(contenu):>9} octets")
    with open(INVENTAIRE, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES, delimiter=";")
        w.writeheader()
        w.writerows(lignes)
    print(f"Inventaire : {INVENTAIRE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
