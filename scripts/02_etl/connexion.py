"""Connexion à PostgreSQL pour la chaîne ETL et les contrôles qualité.

Aucun mot de passe n'est lu ni stocké par le projet : libpq (via psycopg) utilise le fichier
pgpass de l'utilisateur (%APPDATA%\\postgresql\\pgpass.conf sous Windows, ~/.pgpass ailleurs)
ou les variables d'environnement standard PGHOST, PGPORT, PGUSER, PGDATABASE (voir .env.exemple).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg

RACINE = Path(__file__).resolve().parents[2]

for _flux in (sys.stdout, sys.stderr):  # console Windows : accents et flèches
    if hasattr(_flux, "reconfigure"):
        _flux.reconfigure(encoding="utf-8", errors="replace")


def _charger_env() -> None:
    """Lit un fichier .env local (non versionné) s'il existe ; refuse toute variable de mot de passe."""
    env = RACINE / ".env"
    if not env.exists():
        return
    for ligne in env.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, val = (s.strip() for s in ligne.split("=", 1))
        if "PASSWORD" in cle.upper():
            raise RuntimeError("Le fichier .env ne doit pas contenir de mot de passe : utiliser pgpass.")
        os.environ.setdefault(cle, val)


_charger_env()
BASE = os.environ.get("PGDATABASE", "sig_M")  # après le .env, pour qu'une base choisie dans .env soit bien prise


def parametres(base: str | None = None) -> dict:
    return {
        "host": os.environ.get("PGHOST", "localhost"),
        "port": int(os.environ.get("PGPORT", "5432")),
        "user": os.environ.get("PGUSER", "postgres"),
        "dbname": base or os.environ.get("PGDATABASE", BASE),
        "application_name": "sig_M_etl",
    }


def connecter(base: str | None = None, autocommit: bool = False) -> psycopg.Connection:
    return psycopg.connect(**parametres(base), autocommit=autocommit)


def chaine_ogr(base: str | None = None) -> str:
    """Chaîne de connexion GDAL/OGR (PG:...) sans mot de passe, pour ogr2ogr et QGIS."""
    p = parametres(base)
    return f"PG:host={p['host']} port={p['port']} dbname={p['dbname']} user={p['user']}"
