"""Génère le rapport HTML de contrôle qualité (docs/qualite/rapport_qualite.html) à partir du schéma qualite.

Le rapport est autonome (CSS et carte SVG intégrés, aucune ressource externe) pour être publié tel quel sur GitHub Pages.
Il est accompagné de docs/qualite/anomalies.csv (anomalies de la dernière exécution, coordonnées Lambert-93 et WGS84).
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "02_etl"))
from connexion import RACINE, connecter  # noqa: E402

SORTIE = RACINE / "docs" / "qualite"
GABARITS = Path(__file__).resolve().parent / "gabarits"
LARGEUR_CARTE = 760  # px

SOURCES_CARTE = ("Fonds : IGN Admin Express (limites communales), Ville de Montreuil (quartiers). "
                 "Anomalies : contrôles sig_montreuil sur données BAN, IGN BD TOPO, INSEE, ONISR, IDFM, Ville de Montreuil "
                 "(Licence Ouverte 2.0) et OpenStreetMap, Géovélo, APUR (ODbL, © les contributeurs d'OpenStreetMap).")


def _lignes(cx, requete: str, params: tuple = ()) -> list[dict]:
    cur = cx.execute(requete, params)
    noms = [d.name for d in cur.description]
    return [dict(zip(noms, r)) for r in cur.fetchall()]


def _carte(cx, id_exec: int, familles: dict) -> dict:
    """Carte SVG : emprise d'étude, communes, quartiers et anomalies localisées (repère Lambert-93, y inversé)."""
    xmin, ymin, xmax, ymax = cx.execute(
        "SELECT ST_XMin(g), ST_YMin(g), ST_XMax(g), ST_YMax(g) FROM (SELECT ST_Expand(geom, 150) g FROM ref.emprise "
        "WHERE code = 'montreuil_500m') e").fetchone()
    larg_m, haut_m = xmax - xmin, ymax - ymin
    hauteur_px = round(LARGEUR_CARTE * haut_m / larg_m)
    px_par_m = LARGEUR_CARTE / larg_m
    fonds = {
        "emprise": cx.execute("SELECT ST_AsSVG(ST_SimplifyPreserveTopology(geom, 2), 0, 0) FROM ref.emprise WHERE code = 'montreuil_500m'").fetchone()[0],
        "communes": [r[0] for r in cx.execute(
            "SELECT ST_AsSVG(ST_SimplifyPreserveTopology(ST_Intersection(c.geom, ST_Expand(e.geom, 150)), 2), 0, 0) FROM ref.commune c "
            "JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(c.geom, ST_Expand(e.geom, 150)) "
            "WHERE c.code_insee <> '93048'")],
        "montreuil": cx.execute("SELECT ST_AsSVG(ST_SimplifyPreserveTopology(geom, 2), 0, 0) FROM ref.commune WHERE code_insee = '93048'").fetchone()[0],
        "quartiers": [r[0] for r in cx.execute("SELECT ST_AsSVG(ST_SimplifyPreserveTopology(geom, 2), 0, 0) FROM ref.quartier ORDER BY id")],
    }
    points = _lignes(cx, """
        SELECT a.code_controle, c.famille, round(ST_X(a.geom)::numeric) AS x, round(-ST_Y(a.geom)::numeric) AS y
        FROM qualite.anomalie a JOIN qualite.controle c ON c.code = a.code_controle
        JOIN ref.emprise e ON e.code = 'montreuil_500m'
        WHERE a.id_execution = %s AND a.geom IS NOT NULL AND ST_Intersects(a.geom, e.geom)
        ORDER BY array_position(ARRAY['CPL', 'DBL', 'COH', 'TOP', 'GEO'], c.famille), a.id""", (id_exec,))
    comptes = {f: sum(1 for p in points if p["famille"] == f) for f in familles}
    # barre d'échelle : 1 km (ou 500 m si la carte est étroite)
    echelle_m = 1000 if 1000 * px_par_m < LARGEUR_CARTE / 3 else 500
    return {
        "vb": f"{xmin:.0f} {-ymax:.0f} {larg_m:.0f} {haut_m:.0f}",
        "largeur": LARGEUR_CARTE, "hauteur": hauteur_px, "fonds": fonds, "points": points, "comptes": comptes,
        "rayon": round(2.6 / px_par_m, 1), "echelle_px": round(echelle_m * px_par_m, 1),
        "echelle_libelle": "1 km" if echelle_m == 1000 else "500 m",
    }


def generer_rapport(id_exec: int | None = None) -> Path:
    with connecter() as cx:
        if id_exec is None:
            id_exec = cx.execute("SELECT max(id) FROM qualite.execution WHERE id IN (SELECT id_execution FROM qualite.resultat)").fetchone()[0]
        if id_exec is None:
            raise RuntimeError("aucune exécution de contrôle qualité enregistrée")
        execution = _lignes(cx, "SELECT id, debut, fin, utilisateur, commentaire FROM qualite.execution WHERE id = %s", (id_exec,))[0]
        familles = {r["code"]: r for r in _lignes(cx, "SELECT code, libelle, description, couleur FROM qualite.dom_famille_controle ORDER BY ordre")}
        statuts = {r["code"]: r for r in _lignes(cx, "SELECT code, libelle, couleur FROM qualite.dom_statut_controle ORDER BY ordre")}
        severites = {r["code"]: r for r in _lignes(cx, "SELECT code, libelle, couleur FROM qualite.dom_severite ORDER BY ordre")}
        resultats = _lignes(cx, """
            SELECT r.code_controle AS code, c.libelle, c.famille, c.severite, c.table_cible, c.description, c.seuil_pct,
                   r.nb_controles, r.nb_anomalies, r.taux_pct, r.statut, r.indicateur, r.duree_s,
                   (SELECT count(*) FROM qualite.anomalie a WHERE a.id_execution = r.id_execution
                      AND a.code_controle = r.code_controle AND a.geom IS NOT NULL) AS nb_localisees
            FROM qualite.resultat r JOIN qualite.controle c ON c.code = r.code_controle
            JOIN qualite.dom_famille_controle f ON f.code = c.famille
            WHERE r.id_execution = %s ORDER BY f.ordre, r.code_controle""", (id_exec,))
        for r in resultats:
            r["exemples"] = _lignes(cx, """
                SELECT table_cible, id_objet, description,
                       CASE WHEN geom IS NULL THEN NULL ELSE format('%%s ; %%s', round(ST_X(geom)::numeric), round(ST_Y(geom)::numeric)) END AS xy
                FROM qualite.anomalie WHERE id_execution = %s AND code_controle = %s ORDER BY id LIMIT 8""", (id_exec, r["code"]))
        synthese = {s: sum(1 for r in resultats if r["statut"] == s) for s in statuts}
        # dernier lancement complet (contenant l'étape transformation), pas un simple rechargement des domaines
        lancement = cx.execute("SELECT max(lancement) FROM qualite.journal_etl WHERE etape = 'transformation'").fetchone()[0]
        journal = _lignes(cx, """
            SELECT etape, count(*) AS operations, sum(nb_lignes) FILTER (WHERE objet LIKE '%%.%%' AND objet NOT LIKE 'db/%%') AS lignes,
                   count(*) FILTER (WHERE statut = 'AVERTISSEMENT') AS avertissements,
                   count(*) FILTER (WHERE statut = 'ERREUR') AS erreurs,
                   round(extract(epoch FROM max(fin) - min(debut))::numeric, 1) AS duree_s
            FROM qualite.journal_etl WHERE lancement = %s GROUP BY etape
            ORDER BY array_position(ARRAY['base', 'domaines', 'transit', 'transformation', 'qualite', 'analyses', 'documentation'], etape)""", (lancement,))
        messages = [m for (m,) in cx.execute(
            "SELECT message FROM qualite.journal_etl WHERE lancement = %s AND message IS NOT NULL AND etape = 'transformation' "
            "ORDER BY id", (lancement,)).fetchall()]
        avertissements = list(dict.fromkeys(p.strip() for m in messages for p in m.split(" | ")))
        carte = _carte(cx, id_exec, familles)
        anomalies_csv = cx.execute("""
            SELECT a.code_controle, c.famille, c.severite, a.table_cible, a.id_objet, a.description,
                   round(ST_X(a.geom)::numeric, 2), round(ST_Y(a.geom)::numeric, 2),
                   round(ST_X(ST_Transform(a.geom, 4326))::numeric, 6), round(ST_Y(ST_Transform(a.geom, 4326))::numeric, 6)
            FROM qualite.anomalie a JOIN qualite.controle c ON c.code = a.code_controle
            WHERE a.id_execution = %s ORDER BY a.code_controle, a.id""", (id_exec,)).fetchall()

    SORTIE.mkdir(parents=True, exist_ok=True)
    with open(SORTIE / "anomalies.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["code_controle", "famille", "severite", "table_cible", "id_objet", "description",
                    "x_l93", "y_l93", "longitude", "latitude"])
        w.writerows(anomalies_csv)

    env = Environment(loader=FileSystemLoader(GABARITS), autoescape=select_autoescape(["html", "j2"]),
                      trim_blocks=True, lstrip_blocks=True)
    env.filters["nombre"] = lambda v: "–" if v is None else f"{v:,.0f}".replace(",", " ")  # espace fine insécable
    env.filters["pct"] = lambda v: "–" if v is None else f"{v:.2f}".replace(".", ",") + " %"
    env.filters["date"] = lambda v: v.astimezone().strftime("%d/%m/%Y à %H:%M") if v else "–"
    html = env.get_template("rapport_qualite.html.j2").render(
        execution=execution, resultats=resultats, familles=familles, statuts=statuts, severites=severites,
        synthese=synthese, carte=carte, journal=journal, lancement=lancement, avertissements=avertissements,
        nb_anomalies=sum(r["nb_anomalies"] for r in resultats), nb_csv=len(anomalies_csv),
        sources_carte=SOURCES_CARTE, genere_le=datetime.now().astimezone())
    chemin = SORTIE / "rapport_qualite.html"
    chemin.write_text(html, encoding="utf-8")
    return chemin


if __name__ == "__main__":
    print(generer_rapport())
