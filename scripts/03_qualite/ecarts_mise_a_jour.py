"""Écarts avant / après une mise à jour : effectifs des tables et chiffres clés publiés.

Deux temps, encadrant la mise à jour (procédure procedures/01_mise_a_jour_couche.md, étapes 2 et 5) :

  1. avant :  .venv/Scripts/python.exe scripts/03_qualite/ecarts_mise_a_jour.py --photo geovelo_amenagements_cyclables
     copie dans data/interim/avant_mise_a_jour/ l'état de référence : chiffres_cles.json, catalogue des sources et
     couche collectée de chaque source citée (data/interim/collecte/<id>.gpkg) ;
  2. après :  .venv/Scripts/python.exe scripts/03_qualite/ecarts_mise_a_jour.py [--seuil 5]
     - effectifs : pour chaque table chargée ou calculée, les deux derniers nombres de lignes du journal
       qualite.journal_etl (étapes transit, transformation, analyses) ;
     - chiffres clés : chaque valeur de chiffres_cles.json comparée à la photo.
     Un écart relatif au-delà du seuil (5 % par défaut), une table vidée ou un chiffre apparu / disparu est signalé
     « À EXPLIQUER » : l'écart doit être justifié dans le JOURNAL avant toute publication.

Retour arrière avant publication : --restaurer remet la couche et le catalogue photographiés ; relancer ensuite
l'ETL à partir de l'étape transit (procédure, section « Retour arrière »).

Sortie : data/interim/ecarts_mise_a_jour.csv (non versionné) et trace dans qualite.journal_etl.
Projet personnel – démonstration.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "scripts" / "02_etl"))
from connexion import connecter  # noqa: E402

CHIFFRES = RACINE / "docs" / "analyses" / "chiffres_cles.json"
AVANT = RACINE / "data" / "interim" / "avant_mise_a_jour"
PHOTO = AVANT / "chiffres_cles.json"
CATALOGUE = RACINE / "data" / "catalogue_sources.csv"
COLLECTE = RACINE / "data" / "interim" / "collecte"
SORTIE = RACINE / "data" / "interim" / "ecarts_mise_a_jour.csv"


def valeurs(d: dict) -> dict[str, float]:
    """Chiffres clés à plat : {"velo.lineaire_structurant_km": 53.3, …} (seules les entrées « valeur » numériques)."""
    sortie = {}
    for theme, bloc in d.items():
        if isinstance(bloc, dict):
            for cle, v in bloc.items():
                if isinstance(v, dict) and isinstance(v.get("valeur"), (int, float)) and not isinstance(v.get("valeur"), bool):
                    sortie[f"{theme}.{cle}"] = float(v["valeur"])
    return sortie


def ecart(avant: float | None, apres: float | None, seuil: float) -> tuple[str, str]:
    if avant is None:
        return "À EXPLIQUER", "nouveau"
    if apres is None:
        return "À EXPLIQUER", "disparu"
    if avant == apres:
        return "IDENTIQUE", "0"
    if apres == 0:
        return "À EXPLIQUER", "vidé"
    rel = (apres - avant) / abs(avant) * 100 if avant else float("inf")
    return ("À EXPLIQUER" if abs(rel) > seuil else "ÉCART FAIBLE"), f"{rel:+.1f} %".replace(".", ",")


def effectifs(seuil: float) -> list[dict]:
    with connecter() as cx:
        lignes = cx.execute("""
            SELECT etape, objet, nb_lignes, rang FROM (
              SELECT etape, objet, nb_lignes, row_number() OVER (PARTITION BY objet ORDER BY fin DESC, id DESC) AS rang
              FROM qualite.journal_etl
              WHERE etape IN ('transit', 'transformation', 'analyses') AND nb_lignes IS NOT NULL AND objet LIKE '%.%'
                AND objet NOT LIKE '%.sql' AND objet NOT LIKE '%.py') j
            WHERE rang <= 2 ORDER BY etape, objet, rang""").fetchall()
    par_objet: dict[tuple, dict] = {}
    for etape, objet, nb, rang in lignes:
        par_objet.setdefault((etape, objet), {})[rang] = nb
    sortie = []
    for (etape, objet), v in par_objet.items():
        if 2 not in v:  # une seule mesure : rien à comparer (première exécution)
            continue
        statut, delta = ecart(float(v[2]), float(v[1]), seuil)
        sortie.append({"nature": f"effectif ({etape})", "element": objet, "avant": v[2], "apres": v[1],
                       "ecart": delta, "statut": statut})
    return sortie


def chiffres(seuil: float) -> list[dict]:
    if not PHOTO.exists():
        print("  pas de photo des chiffres clés : lancer d'abord --photo avant la mise à jour")
        return []
    avant = valeurs(json.loads(PHOTO.read_text(encoding="utf-8")))
    apres = valeurs(json.loads(CHIFFRES.read_text(encoding="utf-8")))
    sortie = []
    for cle in sorted(set(avant) | set(apres)):
        statut, delta = ecart(avant.get(cle), apres.get(cle), seuil)
        sortie.append({"nature": "chiffre clé", "element": cle, "avant": avant.get(cle, ""), "apres": apres.get(cle, ""),
                       "ecart": delta, "statut": statut})
    return sortie


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--photo", nargs="*", metavar="ID_SOURCE",
                    help="enregistrer l'état de référence avant la mise à jour (et la couche des sources citées)")
    ap.add_argument("--restaurer", action="store_true", help="remettre les couches et le catalogue photographiés")
    ap.add_argument("--seuil", type=float, default=5.0, help="écart relatif signalé, en %% (défaut : 5)")
    args = ap.parse_args()
    if args.photo is not None:
        if AVANT.exists():
            shutil.rmtree(AVANT)
        (AVANT / "collecte").mkdir(parents=True)
        shutil.copy2(CHIFFRES, PHOTO)
        shutil.copy2(CATALOGUE, AVANT / CATALOGUE.name)
        for ident in args.photo:
            couche = COLLECTE / f"{ident}.gpkg"
            if not couche.exists():
                raise SystemExit(f"couche introuvable : {couche.relative_to(RACINE)}")
            shutil.copy2(couche, AVANT / "collecte" / couche.name)
        print(f"photo enregistrée dans {AVANT.relative_to(RACINE)} : chiffres clés, catalogue"
              + (f", couche(s) {', '.join(args.photo)}" if args.photo else ""))
        return 0
    if args.restaurer:
        couches = sorted((AVANT / "collecte").glob("*.gpkg"))
        if not PHOTO.exists():
            raise SystemExit("aucune photo à restaurer")
        for c in couches:
            shutil.copy2(c, COLLECTE / c.name)
        shutil.copy2(AVANT / CATALOGUE.name, CATALOGUE)
        print(f"restauré : catalogue et {len(couches)} couche(s) ({', '.join(c.stem for c in couches) or 'aucune'}). "
              "Relancer : etl.py --etapes transit,transformation,qualite,analyses,documentation")
        return 0

    t0 = time.time()
    resultats = effectifs(args.seuil) + chiffres(args.seuil)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["nature", "element", "avant", "apres", "ecart", "statut"], delimiter=";")
        w.writeheader()
        w.writerows(resultats)
    compte = {s: sum(r["statut"] == s for r in resultats) for s in ("IDENTIQUE", "ÉCART FAIBLE", "À EXPLIQUER")}
    for r in resultats:
        if r["statut"] != "IDENTIQUE":
            print(f"  {r['statut']:<13} {r['nature']:<26} {r['element']:<46} {r['avant']!s:>10} → {r['apres']!s:<10} {r['ecart']}")
    print(f"{len(resultats)} éléments comparés : {compte['IDENTIQUE']} identiques, {compte['ÉCART FAIBLE']} écarts faibles, "
          f"{compte['À EXPLIQUER']} à expliquer (seuil {args.seuil:g} %) → {SORTIE.relative_to(RACINE)}")
    import etl
    etl.journaliser("mise_a_jour", "écarts avant / après", t0, len(resultats),
                    "AVERTISSEMENT" if compte["À EXPLIQUER"] else "OK",
                    f"{compte['À EXPLIQUER']} écart(s) à expliquer" if compte["À EXPLIQUER"] else "")
    etl.ecrire_journal()
    return 0


if __name__ == "__main__":
    sys.exit(main())
