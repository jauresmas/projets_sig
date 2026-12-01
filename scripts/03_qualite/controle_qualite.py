"""Exécute les contrôles qualité de la base sig_montreuil et génère le rapport HTML.

Usage :
  .venv/Scripts/python.exe scripts/03_qualite/controle_qualite.py                 # tous les contrôles + rapport
  .venv/Scripts/python.exe scripts/03_qualite/controle_qualite.py --codes TOP_01,COH_03 --commentaire "après mise à jour BD TOPO"
  .venv/Scripts/python.exe scripts/03_qualite/controle_qualite.py --rapport-seul  # régénère le rapport de la dernière exécution

Résultats : tables qualite.execution, qualite.resultat, qualite.anomalie (anomalies localisées, ouvrables dans QGIS)
et rapport docs/qualite/rapport_qualite.html (publié sur GitHub Pages).

Règle de statut :
  CONFORME  aucune anomalie, ou taux d'anomalies inférieur ou égal au seuil toléré
  INFO      contrôle informatif (sévérité INFO) : anomalies signalées, sans jugement de conformité
  ALERTE    taux au-delà du seuil pour un contrôle MINEUR
  ECHEC     taux au-delà du seuil pour un contrôle MAJEUR, ou toute anomalie sur un contrôle BLOQUANT
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "02_etl"))
from connexion import connecter  # noqa: E402

from controles import CONTROLES, Controle  # noqa: E402
from rapport import generer_rapport  # noqa: E402


def texte(requete, cx) -> str:
    return requete(cx) if callable(requete) else requete


def statut(c: Controle, total: int, nb: int) -> str:
    if nb == 0:
        return "CONFORME"
    if c.severite == "INFO":
        return "INFO"
    if c.severite == "BLOQUANT":
        return "ECHEC"
    taux = 100.0 * nb / total if total else 100.0
    if taux <= c.seuil_pct:
        return "CONFORME"
    return "ECHEC" if c.severite == "MAJEUR" else "ALERTE"


def enregistrer_catalogue(cx) -> None:
    cx.cursor().executemany(
        "INSERT INTO qualite.controle (code, libelle, famille, severite, table_cible, description, seuil_pct, actif) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, true) ON CONFLICT (code) DO UPDATE SET libelle = EXCLUDED.libelle, "
        "famille = EXCLUDED.famille, severite = EXCLUDED.severite, table_cible = EXCLUDED.table_cible, "
        "description = EXCLUDED.description, seuil_pct = EXCLUDED.seuil_pct",
        [(c.code, c.libelle, c.famille, c.severite, c.table_cible, c.description, c.seuil_pct) for c in CONTROLES])


def executer(codes: set[str] | None, commentaire: str | None) -> int:
    with connecter() as cx:
        enregistrer_catalogue(cx)
        id_exec = cx.execute("INSERT INTO qualite.execution (commentaire) VALUES (%s) RETURNING id", (commentaire,)).fetchone()[0]
        cx.commit()
        print(f"Exécution n° {id_exec}")
        for c in CONTROLES:
            if codes and c.code not in codes:
                continue
            t = time.time()
            total = cx.execute(texte(c.total, cx)).fetchone()[0] or 0
            requete = sql.SQL(
                "INSERT INTO qualite.anomalie (id_execution, code_controle, table_cible, id_objet, description, geom) "
                "SELECT {}, {}, a.t, a.i, a.d, ST_Force2D(a.g) FROM ({}) AS a(t, i, d, g)").format(
                sql.Literal(id_exec), sql.Literal(c.code), sql.SQL(texte(c.anomalies, cx)))
            nb = cx.execute(requete).rowcount
            indicateur = cx.execute(texte(c.indicateur, cx)).fetchone()[0] if c.indicateur else None
            s = statut(c, total, nb)
            duree = round(time.time() - t, 2)
            cx.execute("INSERT INTO qualite.resultat (id_execution, code_controle, nb_controles, nb_anomalies, statut, indicateur, duree_s) "
                       "VALUES (%s, %s, %s, %s, %s, %s, %s)", (id_exec, c.code, total, nb, s, indicateur, duree))
            cx.commit()
            taux = f"{100 * nb / total:6.2f} %" if total else "     –  "
            print(f"  {c.code}  {s:<9} {nb:>6} / {total:<7} {taux}  {duree:5.1f} s  {c.libelle}")
        cx.execute("UPDATE qualite.execution SET fin = greatest(now(), debut) WHERE id = %s", (id_exec,))
    return id_exec


def main() -> None:
    p = argparse.ArgumentParser(description="Contrôles qualité sig_montreuil")
    p.add_argument("--codes", help="liste de codes de contrôle à exécuter (par défaut : tous)")
    p.add_argument("--commentaire", help="commentaire enregistré avec l'exécution")
    p.add_argument("--rapport-seul", action="store_true", help="régénérer le rapport de la dernière exécution")
    a = p.parse_args()
    if not a.rapport_seul:
        codes = {c.strip() for c in a.codes.split(",")} if a.codes else None
        executer(codes, a.commentaire)
    chemin = generer_rapport()
    print(f"Rapport : {chemin}")


if __name__ == "__main__":
    main()
