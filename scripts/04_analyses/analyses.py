"""Phase 4 – cas d'usage : exécute les analyses de scripts/04_analyses dans l'ordre et trace chaque étape.

Les scripts SQL suivent la convention de db/etl : un fichier = une transaction, l'en-tête « -- cibles : » liste les
tables à compter, et un RAISE NOTICE qui commence par « ATTENTION » fait passer l'étape en AVERTISSEMENT.
Les scripts Python exposent une fonction executer(cx) qui renvoie un message.

Tables produites : préfixe ana_ (résultats d'analyse, recalculés à chaque exécution). Toute table qui contient
des données simulées porte en plus le suffixe _fictif.

Usage :
  .venv/Scripts/python.exe scripts/04_analyses/analyses.py            # toutes les analyses
  .venv/Scripts/python.exe scripts/04_analyses/analyses.py 04 05      # seulement les fichiers 04_* et 05_*
Intégré à la chaîne : scripts/02_etl/etl.py --etapes analyses. Projet personnel – démonstration.
"""
from __future__ import annotations

import importlib.util
import re
import sys
import time
from pathlib import Path

from psycopg import sql

DOSSIER = Path(__file__).resolve().parent
sys.path.insert(0, str(DOSSIER.parents[0] / "02_etl"))
from connexion import connecter  # noqa: E402


def _module(chemin: Path):
    spec = importlib.util.spec_from_file_location(chemin.stem, chemin)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def executer_sql(fichier: Path, journaliser) -> None:
    texte = fichier.read_text(encoding="utf-8")
    cibles = [c.strip() for c in ",".join(re.findall(r"^-- cibles\s*:\s*(.+)$", texte, flags=re.M)).split(",") if c.strip()]
    notices: list[str] = []
    t = time.time()
    with connecter() as cx:
        # les avis de DROP … IF EXISTS (« n'existe pas, poursuite du traitement ») ne sont pas des messages utiles
        cx.add_notice_handler(lambda d: None if "poursuite du traitement" in d.message_primary or "skipping" in d.message_primary
                              else notices.append(d.message_primary))
        try:
            cx.execute(texte)
        except Exception as exc:
            journaliser("analyses", f"scripts/04_analyses/{fichier.name}", t, None, "ERREUR", str(exc).splitlines()[0])
            raise
        for m in notices:
            print(f"      · {m}")
        journaliser("analyses", f"scripts/04_analyses/{fichier.name}", t, None,
                    "AVERTISSEMENT" if any(m.startswith("ATTENTION") for m in notices) else "OK", " | ".join(notices))
        for c in cibles:
            t2 = time.time()
            n = cx.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(*c.split(".")))).fetchone()[0]
            journaliser("analyses", c, t2, n)


def executer_py(fichier: Path, journaliser) -> None:
    t = time.time()
    with connecter() as cx:
        try:
            message = _module(fichier).executer(cx) or ""
            cx.commit()
        except Exception as exc:
            journaliser("analyses", f"scripts/04_analyses/{fichier.name}", t, None, "ERREUR", str(exc).splitlines()[0])
            raise
    print(f"      · {message}")
    journaliser("analyses", f"scripts/04_analyses/{fichier.name}", t, None,
                "AVERTISSEMENT" if message.startswith("ATTENTION") else "OK", message)


def executer(journaliser, prefixes: list[str] | None = None) -> None:
    fichiers = sorted(f for f in DOSSIER.glob("[0-9][0-9]_*") if f.suffix in (".sql", ".py"))
    for f in fichiers:
        if prefixes and not any(f.name.startswith(p) for p in prefixes):
            continue
        print(f"  -- {f.name}")
        (executer_sql if f.suffix == ".sql" else executer_py)(f, journaliser)


if __name__ == "__main__":
    import etl  # noqa: E402  (journal de la chaîne : même lancement, même table qualite.journal_etl)
    try:
        executer(etl.journaliser, sys.argv[1:] or None)
    finally:
        etl.ecrire_journal()
