"""Génère le dictionnaire de données de sig_montreuil à partir du catalogue PostgreSQL.

Sorties (docs/donnees/) :
  - dictionnaire.html          page autonome (GitHub Pages) : schémas, tables, colonnes, clés, domaines, sources et licences
  - dictionnaire_colonnes.csv  une ligne par colonne (séparateur ;, UTF-8 avec BOM pour Excel)
  - domaines.csv               une ligne par valeur de domaine

Tout est lu dans la base (COMMENT ON, contraintes, geometry_columns, ref.source) : le dictionnaire
ne peut pas diverger du modèle physique. Projet personnel – démonstration.
"""
from __future__ import annotations

import csv
import html
from datetime import datetime

from psycopg import sql

from connexion import RACINE, connecter
from metadonnees import JEUX

SCHEMAS = ["ref", "voirie", "mobilite", "espaces_verts", "equipements", "socio", "qualite", "opendata"]
SORTIE = RACINE / "docs" / "donnees"
FICHE = {table: ident for ident, _, tables, _, _ in JEUX for table in tables}  # table → fiche de métadonnées
e = html.escape


def _lignes(cx, requete: str, params: tuple = ()) -> list[dict]:
    cur = cx.execute(requete, params)
    noms = [d.name for d in cur.description]
    return [dict(zip(noms, r)) for r in cur.fetchall()]


def lire_modele() -> dict:
    with connecter() as cx:
        schemas = _lignes(cx, "SELECT nspname AS nom, obj_description(oid, 'pg_namespace') AS commentaire "
                              "FROM pg_namespace WHERE nspname = ANY(%s)", (SCHEMAS,))
        tables = _lignes(cx, """
            SELECT n.nspname AS schema, c.relname AS nom, obj_description(c.oid, 'pg_class') AS commentaire,
                   c.relname LIKE 'dom\\_%%' AS domaine, c.relname LIKE 'ana\\_%%' AS analyse,
                   c.relkind = 'v' AS vue, c.oid
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE c.relkind IN ('r', 'v') AND n.nspname = ANY(%s) ORDER BY n.nspname, c.relname""", (SCHEMAS,))
        colonnes = _lignes(cx, """
            SELECT a.attrelid AS oid, a.attnum, a.attname AS nom, format_type(a.atttypid, a.atttypmod) AS type,
                   a.attnotnull AS obligatoire, pg_get_expr(d.adbin, d.adrelid) AS defaut,
                   col_description(a.attrelid, a.attnum) AS commentaire
            FROM pg_attribute a LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
            WHERE a.attnum > 0 AND NOT a.attisdropped AND a.attrelid = ANY(%s) ORDER BY a.attrelid, a.attnum""",
                           ([t["oid"] for t in tables],))
        contraintes = _lignes(cx, """
            SELECT c.conrelid AS oid, c.contype AS type, c.conname AS nom, c.conkey AS cols,
                   c.confrelid::regclass::text AS cible, pg_get_constraintdef(c.oid) AS definition
            FROM pg_constraint c WHERE c.conrelid = ANY(%s) ORDER BY c.conname""", ([t["oid"] for t in tables],))
        index = _lignes(cx, """
            SELECT i.indrelid AS oid, ic.relname AS nom, am.amname AS methode, pg_get_indexdef(i.indexrelid) AS definition
            FROM pg_index i JOIN pg_class ic ON ic.oid = i.indexrelid JOIN pg_am am ON am.oid = ic.relam
            WHERE i.indrelid = ANY(%s) AND NOT i.indisprimary ORDER BY ic.relname""", ([t["oid"] for t in tables],))
        geom = {(r["schema"], r["nom"]): r for r in _lignes(cx,
                "SELECT f_table_schema AS schema, f_table_name AS nom, type, srid FROM geometry_columns "
                "WHERE f_table_schema = ANY(%s)", (SCHEMAS,))}
        sources = {r["id"]: r for r in _lignes(cx, "SELECT id, nom, producteur, licence, url, millesime FROM ref.source")}
        for t in tables:
            ident = sql.Identifier(t["schema"], t["nom"])
            t["nb"] = cx.execute(sql.SQL("SELECT count(*) FROM {}").format(ident)).fetchone()[0]
            t["geom"] = geom.get((t["schema"], t["nom"]))
            t["colonnes"] = [c for c in colonnes if c["oid"] == t["oid"]]
            t["contraintes"] = [c for c in contraintes if c["oid"] == t["oid"]]
            t["index"] = [i for i in index if i["oid"] == t["oid"]]
            t["sources"] = []
            if any(c["nom"] == "source" for c in t["colonnes"]) and not t["domaine"] and t["nom"] != "source":
                t["sources"] = [sources[s] for (s,) in cx.execute(
                    sql.SQL("SELECT DISTINCT source FROM {} WHERE source IS NOT NULL ORDER BY 1").format(ident)) if s in sources]
            if t["domaine"]:
                t["valeurs"] = _lignes(cx, sql.SQL("SELECT code, libelle, description, couleur FROM {} "
                                                   "ORDER BY ordre NULLS LAST, code").format(ident))
            num = {c["attnum"]: c for c in t["colonnes"]}
            for c in t["colonnes"]:
                c["pk"], c["fk"] = False, None
            for k in t["contraintes"]:
                for n in k["cols"] or []:
                    if k["type"] == "p":
                        num[n]["pk"] = True
                    elif k["type"] == "f":
                        num[n]["fk"] = k["cible"]
    return {"schemas": {s["nom"]: s["commentaire"] for s in schemas}, "tables": tables}


def ecrire_csv(modele: dict) -> None:
    with open(SORTIE / "dictionnaire_colonnes.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["schema", "table", "colonne", "type", "obligatoire", "cle_primaire", "reference", "defaut", "description"])
        for t in modele["tables"]:
            for c in t["colonnes"]:
                w.writerow([t["schema"], t["nom"], c["nom"], c["type"], "oui" if c["obligatoire"] else "non",
                            "oui" if c["pk"] else "", c["fk"] or "", c["defaut"] or "", c["commentaire"] or ""])
    with open(SORTIE / "domaines.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["schema", "domaine", "code", "libelle", "description", "couleur"])
        for t in modele["tables"]:
            for v in t.get("valeurs", []):
                w.writerow([t["schema"], t["nom"], v["code"], v["libelle"], v["description"] or "", v["couleur"] or ""])


def _table_html(t: dict) -> str:
    ancre = f"{t['schema']}.{t['nom']}"
    fictif = "_fictif" in t["nom"]
    out = [f'<article id="{e(ancre)}"><h3><code>{e(ancre)}</code>'
           + (' <span class="fictif">DONNÉES FICTIVES – démonstration</span>' if fictif else "")
           + (' <span class="analyse">résultat d’analyse</span>' if t["analyse"] else "")
           + (' <span class="analyse">vue de publication</span>' if t["vue"] else "") + "</h3>",
           f"<p>{e(t['commentaire'] or '')}</p><p class='meta'>{t['nb']:,} enregistrement(s)".replace(",", " ")]
    if t["geom"]:
        out.append(f" · géométrie <b>{e(t['geom']['type'])}</b>, EPSG:{t['geom']['srid']}")
    if ancre in FICHE:
        out.append(f" · <a href='../metadonnees/{FICHE[ancre]}.xml'>fiche de métadonnées ISO 19139</a>")
    out.append("</p>")
    if t["sources"]:
        out.append("<p class='meta'>Sources : " + " ; ".join(
            f"{e(s['nom'])} ({e(s['producteur'])}, {e(s['licence'])})" for s in t["sources"]) + "</p>")
    out.append("<div class='defile'><table><tr><th>Colonne</th><th>Type</th><th>Clé / contrainte</th><th>Description</th></tr>")
    for c in t["colonnes"]:
        cle = []
        if c["pk"]:
            cle.append("<span class='pk'>PK</span>")
        if c["fk"]:
            cible = c["fk"] if "." in c["fk"] else f"public.{c['fk']}"
            cle.append(f"<span class='fk'>→ <a href='#{e(cible)}'>{e(cible)}</a></span>")
        if c["obligatoire"] and not c["pk"]:
            cle.append("<span class='nn'>NOT NULL</span>")
        out.append(f"<tr><td><code>{e(c['nom'])}</code></td><td>{e(c['type'])}</td><td>{' '.join(cle)}</td>"
                   f"<td>{e(c['commentaire'] or '')}</td></tr>")
    out.append("</table></div>")
    autres = [k for k in t["contraintes"] if k["type"] in ("c", "u")] + [
        {"nom": i["nom"], "definition": f"index {i['methode'].upper()}"} for i in t["index"]]
    if autres:
        out.append("<details><summary>Contraintes et index</summary><ul>" + "".join(
            f"<li><code>{e(k['nom'])}</code> : {e(k['definition'])}</li>" for k in autres) + "</ul></details>")
    if t.get("valeurs"):
        out.append(f"<details><summary>{len(t['valeurs'])} valeur(s)</summary><div class='defile'><table><tr><th>Code</th><th>Libellé</th>"
                   "<th>Description</th></tr>" + "".join(
            f"<tr><td><code>{e(str(v['code']))}</code></td><td>"
            + (f"<span class='puce' style='background:{e(v['couleur'])}'></span>" if v["couleur"] else "")
            + f"{e(v['libelle'])}</td><td>{e(v['description'] or '')}</td></tr>" for v in t["valeurs"]) + "</table></div></details>")
    out.append("</article>")
    return "".join(out)


def ecrire_html(modele: dict) -> None:
    tables = modele["tables"]
    metier = [t for t in tables if not t["domaine"] and not t["analyse"] and not t["vue"]]
    analyses = [t for t in tables if t["analyse"] or t["vue"]]
    domaines = [t for t in tables if t["domaine"]]
    nb_col = sum(len(t["colonnes"]) for t in tables)
    sections, sommaire = [], []
    for s in SCHEMAS:
        tm = [t for t in metier if t["schema"] == s]
        td = [t for t in domaines if t["schema"] == s]
        ta = [t for t in analyses if t["schema"] == s]
        sommaire.append(f"<li><a href='#schema-{s}'><code>{s}</code></a> – {len(tm)} table(s), {len(td)} domaine(s)"
                        + (f", {len(ta)} résultat(s) d’analyse ou vue(s)" if ta else "") + "</li>")
        sections.append(f"<section id='schema-{s}'><h2>Schéma <code>{s}</code></h2><p>{e(modele['schemas'].get(s) or '')}</p>"
                        + "".join(_table_html(t) for t in tm)
                        + (f"<h3 class='sep'>Résultats d’analyse et vues du schéma {s}</h3>" + "".join(_table_html(t) for t in ta) if ta else "")
                        + (f"<h3 class='sep'>Domaines de valeurs du schéma {s}</h3>" + "".join(_table_html(t) for t in td) if td else "")
                        + "</section>")
    page = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dictionnaire sig_montreuil</title>
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
<meta name="description" content="Dictionnaire de données de la base PostGIS sig_montreuil – Projet personnel – démonstration">
<style>
:root {{ --encre:#1f2430; --encre-2:#555c6b; --fond:#f6f4f0; --carte:#fff; --trait:#dcd7cf; --accent:#244BB9; --brique:#C84F44; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--fond); color:var(--encre); font:15px/1.5 system-ui,"Segoe UI",Roboto,Arial,sans-serif; }}
header {{ background:var(--accent); color:#fff; padding:28px 16px 22px; }}
header .contenu, main, footer .contenu {{ max-width:1120px; margin:0 auto; }}
header h1 {{ margin:0 0 4px; font-size:1.7rem; }}
.mention {{ display:inline-block; margin-top:10px; padding:3px 10px; border:1px solid rgba(255,255,255,.7); border-radius:3px; font-size:.85rem; }}
main {{ padding:0 16px 40px; }}
section {{ background:var(--carte); border:1px solid var(--trait); border-radius:6px; padding:18px 20px; margin-top:20px; }}
h2 {{ margin:0 0 8px; font-size:1.3rem; color:var(--accent); }}
h3 {{ font-size:1.05rem; margin:22px 0 4px; }} h3.sep {{ border-top:2px solid var(--trait); padding-top:14px; color:var(--encre-2); }}
article {{ border-top:1px solid var(--trait); margin-top:14px; }}
.meta {{ color:var(--encre-2); font-size:.88rem; margin:2px 0; }}
.defile {{ overflow-x:auto; }}
table {{ border-collapse:collapse; width:100%; font-size:.88rem; margin:6px 0; }}
th, td {{ padding:5px 8px; border-bottom:1px solid var(--trait); text-align:left; vertical-align:top; }}
th {{ background:#efece6; font-weight:600; white-space:nowrap; }}
code {{ font-family:Consolas,"Courier New",monospace; font-size:.9em; background:#f1eee8; padding:0 4px; border-radius:3px; overflow-wrap:anywhere; }}
td code, th code {{ overflow-wrap:normal; }}
.pk, .fk, .nn {{ display:inline-block; font-size:.75rem; font-weight:600; padding:0 6px; border-radius:8px; margin:1px 2px 1px 0; white-space:nowrap; }}
.pk {{ background:#244BB9; color:#fff; }} .fk {{ background:#e6ecfa; }} .nn {{ background:#eee; color:var(--encre-2); }}
.analyse {{ background:#e6ecfa; color:var(--accent); font-size:.75rem; padding:1px 8px; border-radius:3px; vertical-align:middle; }}
.fictif {{ background:var(--brique); color:#fff; font-size:.75rem; padding:1px 8px; border-radius:3px; vertical-align:middle; }}
.puce {{ display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:6px; border:1px solid rgba(0,0,0,.2); }}
details summary {{ cursor:pointer; color:var(--accent); font-size:.9rem; }}
footer {{ padding:18px 16px 30px; color:var(--encre-2); font-size:.85rem; }}
</style></head><body>
<header><div class="contenu"><h1>Dictionnaire de données – base sig_montreuil</h1>
<p>{len(metier)} tables métier, {len(domaines)} domaines de valeurs, {len(analyses)} résultats d’analyse et vues, {nb_col} colonnes · généré le {datetime.now():%d/%m/%Y à %H:%M}</p>
<span class="mention">Projet personnel – démonstration</span>
<p><a href="../" style="color:inherit">← Portfolio SIG – Montreuil</a></p></div></header>
<main>
<section><h2>Lecture</h2>
<p>Stockage en Lambert-93 (EPSG:2154). Les domaines (<code>dom_*</code>) sont l'équivalent des domaines de valeurs codées d'une géodatabase Esri :
une colonne qui pointe vers un domaine (<span class="fk">→ …dom_…</span>) n'accepte que ses codes. <span class="pk">PK</span> clé primaire,
<span class="fk">→</span> clé étrangère, <span class="nn">NOT NULL</span> saisie obligatoire. Le dictionnaire est lu dans le catalogue PostgreSQL
(<code>COMMENT ON</code>, contraintes) par <code>scripts/02_etl/dictionnaire.py</code> : il ne peut pas diverger du modèle physique.
Les tables <code>ana_*</code> sont des résultats d'analyse recalculés par <code>scripts/04_analyses</code> (hors modèle conceptuel) ;
les vues du schéma <code>opendata</code> préparent les jeux publiés.</p>
<p>Exports : <a href="dictionnaire_colonnes.csv">dictionnaire_colonnes.csv</a> · <a href="domaines.csv">domaines.csv</a> ·
<a href="../metadonnees/index.html">catalogue de métadonnées ISO 19115 / INSPIRE</a></p>
<ul>{''.join(sommaire)}</ul></section>
{''.join(sections)}
</main>
<footer><div class="contenu">Projet personnel – démonstration. Données : voir les sources et licences de chaque table
(Licence Ouverte 2.0 Etalab ; ODbL pour OpenStreetMap, Géovélo et APUR, © les contributeurs d'OpenStreetMap).</div></footer>
</body></html>"""
    (SORTIE / "dictionnaire.html").write_text(page, encoding="utf-8")


def generer() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    modele = lire_modele()
    ecrire_csv(modele)
    ecrire_html(modele)
    print(f"{SORTIE / 'dictionnaire.html'} : {len(modele['tables'])} tables")


if __name__ == "__main__":
    generer()
