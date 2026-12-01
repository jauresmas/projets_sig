"""Dessine le MCD (notation Merise) et les MPD (un par schéma) de sig_montreuil en SVG, puis en PNG avec Inkscape.

Sorties (docs/img/) :
  - mcd_sig_montreuil.svg / .png   entités, associations et cardinalités des schémas thématiques (1920 × 1080, format diapo)
  - mpd_<schema>.svg / .png        tables, colonnes, types, clés, références aux domaines, index et contraintes

Tout le contenu vient du catalogue PostgreSQL (clés étrangères, caractère obligatoire, types, index, CHECK) :
seuls la disposition, les libellés courts des entités et les verbes des associations sont fixés ici.
Aucune dépendance à Graphviz : la mise en page est une grille définie à la main, les liens sont routés
dans les couloirs entre colonnes. Projet personnel – démonstration.
"""
from __future__ import annotations

import shutil
import subprocess
from datetime import date
from functools import lru_cache
from html import escape
from pathlib import Path

from PIL import ImageFont

from connexion import RACINE, connecter

SORTIE = RACINE / "docs" / "img"
INKSCAPE = Path(r"C:\Program Files\Inkscape\bin\inkscape.exe")
POLICE = "Arial, Helvetica, sans-serif"
COULEURS = {"ref": "#1F2937", "voirie": "#244BB9", "mobilite": "#C84F44", "espaces_verts": "#2E8B57",
            "equipements": "#8E5DB5", "socio": "#B85F00", "qualite": "#555C6B", "opendata": "#00897B"}
NOMS_SCHEMAS = {"ref": "Référentiels", "voirie": "Voirie", "mobilite": "Mobilités", "espaces_verts": "Espaces verts",
                "equipements": "Équipements", "socio": "Socio-démographie", "qualite": "Qualité", "opendata": "Open data"}
FICTIF = "#C84F44"
ENCRE, GRIS, TRAIT, FOND = "#1f2430", "#6b7280", "#d1d5db", "#ffffff"


@lru_cache(maxsize=None)
def _police(taille: float, gras: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype("arialbd.ttf" if gras else "arial.ttf", size=round(taille * 4))


def largeur(texte: str, taille: float, gras: bool = False) -> float:
    """Largeur du texte en px (mesurée sur Arial à 4× pour la précision)."""
    return _police(taille, gras).getlength(texte) / 4


def t(x, y, texte, taille=11, couleur=ENCRE, gras=False, ancre="start", style="", extra=""):
    poids = ' font-weight="bold"' if gras else ""
    st = f' font-style="{style}"' if style else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{taille}" fill="{couleur}"{poids}{st} '
            f'text-anchor="{ancre}"{extra}>{escape(str(texte))}</text>')


def entete_svg(l: float, h: float, titre: str) -> list[str]:
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{l:.0f}" height="{h:.0f}" viewBox="0 0 {l:.0f} {h:.0f}" '
            f'font-family="{POLICE}">', f"<title>{escape(titre)}</title>",
            f'<rect width="100%" height="100%" fill="{FOND}"/>']


def cartouche(l: float, h: float, titre: str, sous_titre: str) -> list[str]:
    """Bandeau de titre et pied de page (source, date, licence, mention) communs aux schémas."""
    return [f'<rect x="0" y="0" width="{l:.0f}" height="64" fill="#244BB9"/>',
            t(24, 30, titre, 22, "#fff", True), t(24, 52, sous_titre, 13, "#e5e9f7"),
            f'<rect x="{l - 250:.0f}" y="18" width="226" height="26" rx="3" fill="none" stroke="#fff" stroke-opacity=".75"/>',
            t(l - 137, 36, "Projet personnel – démonstration", 12, "#fff", ancre="middle"),
            f'<line x1="24" y1="{h - 30:.0f}" x2="{l - 24:.0f}" y2="{h - 30:.0f}" stroke="{TRAIT}"/>',
            t(24, h - 12, f"Source : catalogue PostgreSQL de la base sig_montreuil (PostgreSQL 15 / PostGIS 3.5), généré par "
                          f"scripts/02_etl/schemas_modele.py le {date.today():%d/%m/%Y}. Code sous licence MIT ; "
                          "données sous Licence Ouverte 2.0 et ODbL (voir le dictionnaire).", 11, GRIS)]


# ============================================================================= lecture du catalogue
def lire_catalogue() -> dict:
    with connecter() as cx:
        tables = {}
        for schema, nom, oid in cx.execute("""
                SELECT n.nspname, c.relname, c.oid FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE c.relkind = 'r' AND n.nspname = ANY(%s)
                  AND c.relname NOT LIKE 'ana\\_%%'  -- résultats d'analyse (Phase 4) : hors modèle de données
                ORDER BY 1, 2""", (list(COULEURS),)):
            tables[f"{schema}.{nom}"] = {"schema": schema, "nom": nom, "oid": oid, "colonnes": [], "fk": [], "checks": [],
                                         "gist": [], "uniques": 0, "nb_valeurs": None}
        par_oid = {v["oid"]: v for v in tables.values()}
        for oid, num, nom, typ, nn in cx.execute("""
                SELECT attrelid, attnum, attname, format_type(atttypid, atttypmod), attnotnull FROM pg_attribute
                WHERE attrelid = ANY(%s) AND attnum > 0 AND NOT attisdropped ORDER BY attrelid, attnum""", (list(par_oid),)):
            par_oid[oid]["colonnes"].append({"num": num, "nom": nom, "type": typ.replace("geometry(", "geometry("),
                                             "nn": nn, "pk": False, "ref": None})
        for oid, typ, cols, cible, definition in cx.execute("""
                SELECT conrelid, contype, conkey, confrelid::regclass::text, pg_get_constraintdef(oid)
                FROM pg_constraint WHERE conrelid = ANY(%s)""", (list(par_oid),)):
            tab = par_oid[oid]
            cols_t = [c for c in tab["colonnes"] if c["num"] in (cols or [])]
            if typ == "p":
                for c in cols_t:
                    c["pk"] = True
            elif typ == "f":
                cible = cible if "." in cible else f"public.{cible}"
                for c in cols_t:
                    c["ref"] = cible
                tab["fk"].append({"colonnes": [c["nom"] for c in cols_t], "cible": cible, "nn": all(c["nn"] for c in cols_t)})
            elif typ == "c":
                tab["checks"].append(definition)
            elif typ == "u":
                tab["uniques"] += 1
        for oid, definition in cx.execute("""
                SELECT i.indrelid, pg_get_indexdef(i.indexrelid) FROM pg_index i JOIN pg_class ic ON ic.oid = i.indexrelid
                JOIN pg_am am ON am.oid = ic.relam WHERE i.indrelid = ANY(%s) AND am.amname = 'gist'""", (list(par_oid),)):
            par_oid[oid]["gist"].append(definition.split("(")[-1].rstrip(")"))
        for cle, tab in tables.items():
            if tab["nom"].startswith("dom_"):
                tab["nb_valeurs"] = cx.execute(f'SELECT count(*) FROM {tab["schema"]}."{tab["nom"]}"').fetchone()[0]
    return tables


# ============================================================================= MPD
LIGNE, ENTETE, MAX_LIGNES, COULOIR = 17, 26, 22, 78
DISPOSITION_MPD = {  # colonnes de tables ; les tables liées par une clé étrangère sont dans la même colonne ou voisines
    "ref": [["ref.commune", "ref.emprise", "ref.qpv"], ["ref.quartier", "ref.iris", "ref.risque_commune", "ref.adresse"],
            ["ref.batiment", "ref.nomenclature"], ["ref.source"]],
    "voirie": [["voirie.troncon_route_noeud", "voirie.trottoir", "voirie.place_pmr"], ["voirie.troncon_route"],
               ["voirie.troncon_voie", "voirie.passage_pieton"],
               ["voirie.releve_etat_fictif", "voirie.intervention_fictif", "voirie.stationnement_payant", "voirie.mobilier_urbain"]],
    "mobilite": [["mobilite.accident", "mobilite.point_recharge"],
                 ["mobilite.accident_vehicule", "mobilite.accident_usager", "mobilite.arret_tc", "mobilite.gare"],
                 ["mobilite.reseau_pieton_noeud", "mobilite.ligne_tc", "mobilite.station_velib", "mobilite.stationnement_velo"],
                 ["mobilite.reseau_pieton_arc", "mobilite.itineraire_vif"], ["mobilite.amenagement_cyclable"]],
    "espaces_verts": [["espaces_verts.ilot_climatique"], ["espaces_verts.espace_vert", "espaces_verts.aire_jeux"],
                      ["espaces_verts.arbre"]],
    "equipements": [["equipements.equipement_sportif"], ["equipements.etablissement_scolaire"],
                    ["equipements.equipement_bpe", "equipements.centre_sante"]],
    "socio": [["socio.population_iris"], ["socio.carreau_filosofi"]],
    "qualite": [["qualite.controle", "qualite.execution"], ["qualite.resultat", "qualite.anomalie"],
                ["qualite.journal_etl", "opendata.jeu_publie"]],
}


def _lignes_table(tab: dict) -> tuple[list[dict], int]:
    cols = tab["colonnes"]
    if len(cols) <= MAX_LIGNES:
        return cols, 0
    utiles = [c for c in cols if c["pk"] or c["ref"] or c["type"].startswith("geometry") or c["nom"] in ("source", "date_chargement")]
    autres = [c for c in cols if c not in utiles][: MAX_LIGNES - 1 - len(utiles)]
    garde = sorted(utiles + autres, key=lambda c: c["num"])
    return garde, len(cols) - len(garde)


def _texte_ref(c: dict, schema: str) -> str:
    if not c["ref"]:
        return ""
    s, n = c["ref"].split(".")
    return f"→ {n}" if s == schema and n.startswith("dom_") else f"→ {c['ref']}"


def _boite_mpd(tab: dict) -> dict:
    lignes, masquees = _lignes_table(tab)
    l_nom = max(largeur(c["nom"], 11, c["pk"]) for c in lignes)
    l_type = max(largeur(c["type"], 10) for c in lignes)
    l_ref = max([largeur(_texte_ref(c, tab["schema"]), 10) for c in lignes] + [0])
    geom = next((c["type"][9:-1].split(",")[0] for c in tab["colonnes"] if c["type"].startswith("geometry(")), None)
    titre = largeur(tab["nom"], 12.5, True) + (largeur(geom, 10) + 16 if geom else 0)
    l = max(26 + l_nom + 14 + l_type + (14 + l_ref if l_ref else 0) + 10, titre + 24, 220)
    pied = []
    if tab["gist"]:
        pied.append("GiST (" + ", ".join(tab["gist"]) + ")")
    if any("st_isvalid" in k.lower() for k in tab["checks"]):
        pied.append("géom. valide" + (" et non vide" if any("st_isempty" in k.lower() for k in tab["checks"]) else ""))
    autres = sum(1 for k in tab["checks"] if "st_" not in k.lower())
    if autres:
        pied.append(f"{autres} CHECK")
    if tab["uniques"]:
        pied.append(f"{tab['uniques']} UNIQUE")
    h = ENTETE + LIGNE * (len(lignes) + (1 if masquees else 0)) + 8 + (LIGNE if pied else 0)
    return {"tab": tab, "lignes": lignes, "masquees": masquees, "l": l, "h": h, "geom": geom, "pied": " · ".join(pied),
            "x_type": 26 + l_nom + 14, "x_ref": 26 + l_nom + 14 + l_type + 14}


def _dessiner_boite(b: dict, schema_principal: str) -> list[str]:
    tab, x, y, l, h = b["tab"], b["x"], b["y"], b["l"], b["h"]
    fictif = tab["nom"].endswith("_fictif")
    coul = COULEURS[tab["schema"]]
    tirets = ' stroke-dasharray="6 3"' if fictif else ""
    out = [f'<g id="{escape(tab["schema"])}.{escape(tab["nom"])}">',
           f'<rect x="{x}" y="{y}" width="{l:.0f}" height="{h}" rx="4" fill="#fff" stroke="{FICTIF if fictif else coul}" '
           f'stroke-width="{1.6 if fictif else 1.2}"{tirets}/>',
           f'<path d="M{x},{y + ENTETE} v-{ENTETE - 4} a4,4 0 0 1 4,-4 h{l - 8:.0f} a4,4 0 0 1 4,4 v{ENTETE - 4} z" '
           f'fill="{FICTIF if fictif else coul}"/>',
           t(x + 10, y + 17.5, tab["nom"] if tab["schema"] == schema_principal else f'{tab["schema"]}.{tab["nom"]}', 12.5, "#fff", True)]
    if b["geom"]:
        out.append(t(x + l - 10, y + 17, b["geom"], 10, "#fff", ancre="end", extra=' fill-opacity=".85"'))
    yy = y + ENTETE
    for i, c in enumerate(b["lignes"]):
        if i % 2:
            out.append(f'<rect x="{x + 1}" y="{yy}" width="{l - 2:.0f}" height="{LIGNE}" fill="#f6f7f9"/>')
        base = yy + 12.5
        if c["pk"]:
            out.append(f'<rect x="{x + 5}" y="{yy + 3}" width="18" height="11" rx="2" fill="{coul}"/>' + t(x + 14, base - 1.5, "PK", 8, "#fff", True, "middle"))
        elif c["ref"]:
            out.append(f'<rect x="{x + 5}" y="{yy + 3}" width="18" height="11" rx="2" fill="none" stroke="{coul}"/>' + t(x + 14, base - 1.5, "FK", 8, coul, True, "middle"))
        nom = c["nom"] + ("" if c["nn"] or c["pk"] else "")
        out.append(t(x + 26, base, nom, 11, ENCRE, c["pk"]))
        if c["nn"] and not c["pk"]:
            out.append(t(x + 26 + largeur(c["nom"], 11) + 2, base - 3, "*", 10, FICTIF, True))
        out.append(t(x + b["x_type"], base, c["type"], 10, GRIS))
        if c["ref"]:
            out.append(t(x + b["x_ref"], base, _texte_ref(c, tab["schema"]), 10, "#244BB9"))
        c["_y"] = yy + LIGNE / 2
        yy += LIGNE
    if b["masquees"]:
        out.append(t(x + 26, yy + 12.5, f"… {b['masquees']} autres colonnes (voir le dictionnaire)", 10, GRIS, style="italic"))
        yy += LIGNE
    if b["pied"]:
        out.append(f'<line x1="{x}" y1="{yy + 6}" x2="{x + l:.0f}" y2="{yy + 6}" stroke="{TRAIT}"/>')
        out.append(t(x + 8, yy + 19, b["pied"], 9.5, GRIS, style="italic"))
    out.append("</g>")
    return out


def _marque(x: float, y: float, sens: int, type_: str, coul: str) -> str:
    """Extrémité de lien : « un » (barre) côté parent, « plusieurs » (patte d'oie) côté enfant, rond si facultatif."""
    if type_ == "un":
        return f'<path d="M{x + 6 * sens},{y - 5} v10 M{x + 10 * sens},{y - 5} v10" stroke="{coul}" stroke-width="1.4" fill="none"/>'
    d = f'<path d="M{x + 10 * sens},{y} L{x},{y - 5} M{x + 10 * sens},{y} L{x},{y + 5} M{x + 10 * sens},{y} L{x},{y}" stroke="{coul}" stroke-width="1.4" fill="none"/>'
    if type_ == "plusieurs_facultatif":
        d += f'<circle cx="{x + 15 * sens}" cy="{y}" r="3.2" fill="#fff" stroke="{coul}" stroke-width="1.3"/>'
    return d


def dessiner_mpd(schema: str, catalogue: dict) -> Path:
    colonnes = DISPOSITION_MPD[schema]
    places = {n for col in colonnes for n in col}
    oublis = [k for k, v in catalogue.items() if v["schema"] == schema and not v["nom"].startswith("dom_") and k not in places]
    if oublis:
        raise RuntimeError(f"MPD {schema} : tables non placées {oublis}")
    boites = {n: _boite_mpd(catalogue[n]) for col in colonnes for n in col}
    x, y0 = 30, 140
    larg_col = []
    for i, col in enumerate(colonnes):
        lc = max(boites[n]["l"] for n in col)
        y = y0
        for n in col:
            boites[n].update(x=x, y=y, col=i)
            y += boites[n]["h"] + 28
        larg_col.append((x, lc))
        x += lc + COULOIR
    # panneau des domaines du schéma
    domaines = sorted((v for v in catalogue.values() if v["schema"] == schema and v["nom"].startswith("dom_")), key=lambda v: v["nom"])
    l_dom = max([largeur(f'{d["nom"]} ({d["nb_valeurs"]})', 10.5) for d in domaines] + [200]) + 24
    svg_corps = []
    for n, b in boites.items():
        svg_corps += _dessiner_boite(b, schema)
    # liens : clés étrangères entre tables dessinées (hors domaines et hors autres schémas)
    liens = []
    for n, b in boites.items():
        for fk in b["tab"]["fk"]:
            if fk["cible"] in boites and fk["cible"] != n:
                liens.append((b, fk, boites[fk["cible"]]))
    couloirs: dict[tuple, float] = {}
    occupation: dict[int, int] = {}
    for src, fk, cib in liens:
        c_src = next(c for c in src["lignes"] if c["nom"] == fk["colonnes"][0])
        c_cib = next((c for c in cib["lignes"] if c["pk"]), cib["lignes"][0])
        if cib["col"] < src["col"]:
            g, x_src, s_src, x_cib, s_cib = cib["col"], src["x"], -1, cib["x"] + cib["l"], 1
        elif cib["col"] > src["col"]:
            g, x_src, s_src, x_cib, s_cib = src["col"], src["x"] + src["l"], 1, cib["x"], -1
        else:
            g, x_src, s_src, x_cib, s_cib = src["col"], src["x"] + src["l"], 1, cib["x"] + cib["l"], 1
        cle = (g, cib["tab"]["nom"], c_cib["nom"])  # les liens vers la même clé partagent un couloir (bus)
        if cle not in couloirs:
            occupation[g] = occupation.get(g, 0) + 1
            couloirs[cle] = larg_col[g][0] + larg_col[g][1] + 18 + 14 * (occupation[g] - 1)
        xc = couloirs[cle]
        coul = COULEURS[schema]
        ys, yc = c_src["_y"], c_cib["_y"]
        svg_corps.append(f'<path d="M{x_src},{ys} H{xc} V{yc} H{x_cib}" fill="none" stroke="{coul}" stroke-width="1.3" stroke-opacity=".85"/>')
        svg_corps.append(_marque(x_src, ys, s_src, "plusieurs" if fk["nn"] else "plusieurs_facultatif", coul))
        svg_corps.append(_marque(x_cib, yc, s_cib, "un", coul))
    largeur_totale = x + l_dom + 10
    h_dom = 46 + 17 * len(domaines)
    hauteur_tables = max(b["y"] + b["h"] for b in boites.values())
    hauteur = max(hauteur_tables, y0 + h_dom + 230) + 70
    largeur_totale = max(largeur_totale, 1100)
    svg = entete_svg(largeur_totale, hauteur, f"MPD sig_montreuil – schéma {schema}")
    titre = f"Modèle physique de données – schéma {schema}" + (" (et opendata)" if schema == "qualite" else "")
    svg += cartouche(largeur_totale, hauteur, titre, f"{NOMS_SCHEMAS[schema]} · base sig_montreuil · PostgreSQL 15 / PostGIS 3.5 · "
                                                      "stockage en Lambert-93 (EPSG:2154)")
    svg.append(t(30, 100, "Tables et clés", 14, COULEURS[schema], True))
    svg += svg_corps
    # panneau domaines + légende
    xd = x
    svg.append(f'<rect x="{xd}" y="{y0}" width="{l_dom:.0f}" height="{h_dom}" rx="4" fill="#f6f7f9" stroke="{TRAIT}"/>')
    svg.append(t(xd + 12, y0 + 20, f"Domaines de valeurs ({len(domaines)})", 12, COULEURS[schema], True))
    svg.append(t(xd + 12, y0 + 36, "code, libellé, description, ordre, couleur, actif", 9.5, GRIS, style="italic"))
    for i, d in enumerate(domaines):
        svg.append(t(xd + 12, y0 + 56 + 17 * i, d["nom"], 10.5, ENCRE) + t(xd + l_dom - 12, y0 + 56 + 17 * i, d["nb_valeurs"], 10.5, GRIS, ancre="end"))
    if not domaines:
        svg.append(t(xd + 12, y0 + 56, "aucun (codes partagés avec ref ou INSEE)", 10.5, GRIS, style="italic"))
    yl = y0 + h_dom + 24
    leg = [("pk", "clé primaire"), ("fk", "clé étrangère (→ table ou domaine visé)"), ("nn", "* saisie obligatoire (NOT NULL)"),
           ("lien", "un (barre) – plusieurs (patte d'oie)"), ("rond", "rond : référence facultative")]
    svg.append(t(xd, yl, "Légende", 12, ENCRE, True))
    c = COULEURS[schema]
    for i, (k, lib) in enumerate(leg):
        yy = yl + 20 + 20 * i
        if k == "pk":
            svg.append(f'<rect x="{xd}" y="{yy - 9}" width="18" height="11" rx="2" fill="{c}"/>' + t(xd + 9, yy - 0.5, "PK", 8, "#fff", True, "middle"))
        elif k == "fk":
            svg.append(f'<rect x="{xd}" y="{yy - 9}" width="18" height="11" rx="2" fill="none" stroke="{c}"/>' + t(xd + 9, yy - 0.5, "FK", 8, c, True, "middle"))
        elif k == "nn":
            svg.append(t(xd + 9, yy + 2, "*", 13, FICTIF, True, "middle"))
        elif k == "lien":
            svg.append(f'<path d="M{xd},{yy - 3} H{xd + 22}" stroke="{c}" stroke-width="1.3"/>' + _marque(xd, yy - 3, 1, "plusieurs", c) + _marque(xd + 22, yy - 3, -1, "un", c))
        else:
            svg.append(_marque(xd, yy - 3, 1, "plusieurs_facultatif", c))
        svg.append(t(xd + 28, yy, lib, 10.5, ENCRE))
    if schema == "voirie":
        yy = yl + 20 + 20 * len(leg)
        svg.append(f'<rect x="{xd}" y="{yy - 10}" width="20" height="12" fill="none" stroke="{FICTIF}" stroke-dasharray="4 2" stroke-width="1.5"/>')
        svg.append(t(xd + 28, yy, "DONNÉES FICTIVES – démonstration", 10.5, FICTIF, True))
    svg.append("</svg>")
    chemin = SORTIE / f"mpd_{schema}.svg"
    chemin.write_text("\n".join(svg), encoding="utf-8")
    return chemin


# ============================================================================= MCD (Merise)
CW, CH, BW, BH = 200, 130, 156, 62  # cellule et entité
ZONES = [  # schéma, x, y, colonnes, lignes ; entités : (table, colonne, ligne, libellé court)
    ("voirie", 20, 84, 3, 4, [
        ("voirie.troncon_route_noeud", 0, 0, "Nœud routier"), ("voirie.troncon_route", 2, 0, "Tronçon de route"),
        ("voirie.trottoir", 0, 1, "Trottoir"), ("voirie.troncon_voie", 1, 1, "Tronçon de voie"),
        ("voirie.passage_pieton", 2, 1, "Passage piéton"), ("voirie.releve_etat_fictif", 0, 2, "Relevé d'état FICTIF"),
        ("voirie.intervention_fictif", 2, 2, "Intervention FICTIVE"), ("voirie.place_pmr", 0, 3, "Place PMR"),
        ("voirie.stationnement_payant", 1, 3, "Stationnement payant"), ("voirie.mobilier_urbain", 2, 3, "Mobilier urbain")]),
    ("espaces_verts", 20, 664, 3, 2, [
        ("espaces_verts.espace_vert", 0, 0, "Espace vert"), ("espaces_verts.arbre", 1, 0, "Arbre"),
        ("espaces_verts.aire_jeux", 2, 0, "Aire de jeux"), ("espaces_verts.ilot_climatique", 0, 1, "Îlot climatique")]),
    ("ref", 660, 84, 3, 3, [
        ("ref.quartier", 0, 0, "Quartier"), ("ref.batiment", 1, 0, "Bâtiment"), ("ref.risque_commune", 2, 0, "Risque recensé"),
        ("ref.emprise", 0, 1, "Emprise d'étude"), ("ref.commune", 1, 1, "Commune"), ("ref.qpv", 2, 1, "QPV"),
        ("ref.adresse", 0, 2, "Adresse"), ("ref.iris", 2, 2, "IRIS")]),
    ("socio", 660, 534, 3, 1, [
        ("socio.carreau_filosofi", 1, 0, "Carreau Filosofi"), ("socio.population_iris", 2, 0, "Population IRIS")]),
    ("equipements", 660, 724, 3, 2, [
        ("equipements.equipement_sportif", 0, 0, "Équipement sportif"), ("equipements.equipement_bpe", 1, 0, "Équipement BPE"),
        ("equipements.etablissement_scolaire", 2, 0, "Établissement scolaire"), ("equipements.centre_sante", 0, 1, "Centre de santé")]),
    ("mobilite", 1300, 84, 3, 5, [
        ("mobilite.ligne_tc", 0, 0, "Ligne ferrée"), ("mobilite.accident", 1, 0, "Accident"),
        ("mobilite.point_recharge", 2, 0, "Point de recharge"), ("mobilite.accident_vehicule", 0, 1, "Véhicule impliqué"),
        ("mobilite.accident_usager", 2, 1, "Usager impliqué"), ("mobilite.reseau_pieton_noeud", 0, 2, "Nœud piéton"),
        ("mobilite.reseau_pieton_arc", 2, 2, "Arc piéton"), ("mobilite.amenagement_cyclable", 0, 3, "Aménagement cyclable"),
        ("mobilite.itineraire_vif", 1, 3, "Itinéraire VIF"), ("mobilite.stationnement_velo", 2, 3, "Stationnement vélo"),
        ("mobilite.arret_tc", 0, 4, "Arrêt TC"), ("mobilite.gare", 1, 4, "Gare"), ("mobilite.station_velib", 2, 4, "Station Vélib'")]),
]
# associations dessinées : (table enfant, colonne FK) → verbe, décalage vertical de l'ovale
VERBES = {
    ("ref.quartier", "code_insee"): ("appartient à", 0), ("ref.iris", "code_insee"): ("découpe", 0),
    ("ref.adresse", "code_insee"): ("est située dans", 0), ("ref.risque_commune", "code_insee"): ("concerne", 0),
    ("socio.population_iris", "code_iris"): ("décrit", 0),
    ("voirie.troncon_route", "noeud_debut"): ("débute à", -19), ("voirie.troncon_route", "noeud_fin"): ("finit à", 19),
    ("voirie.releve_etat_fictif", "n_sq_tv"): ("évalue", 0), ("voirie.intervention_fictif", "n_sq_tv"): ("porte sur", 0),
    ("mobilite.accident_vehicule", "num_acc"): ("participe à", 0), ("mobilite.accident_usager", "num_acc"): ("participe à", 0),
    ("mobilite.accident_usager", "id_vehicule"): ("est rattaché à", 0),
    ("mobilite.reseau_pieton_arc", "noeud_debut"): ("part de", -19), ("mobilite.reseau_pieton_arc", "noeud_fin"): ("arrive à", 19),
}
GEOM_LIB = {"POINT": "point", "LINESTRING": "ligne", "MULTILINESTRING": "ligne", "POLYGON": "surface", "MULTIPOLYGON": "surface"}


def _icone_geom(x: float, y: float, type_: str | None, coul: str) -> str:
    g = GEOM_LIB.get((type_ or "").upper())
    if g == "point":
        return f'<circle cx="{x + 6}" cy="{y}" r="3.6" fill="{coul}"/>'
    if g == "ligne":
        return f'<path d="M{x},{y + 4} L{x + 5},{y - 3} L{x + 8},{y + 2} L{x + 13},{y - 4}" fill="none" stroke="{coul}" stroke-width="1.8"/>'
    if g == "surface":
        return f'<path d="M{x},{y + 4} L{x + 2},{y - 4} L{x + 11},{y - 5} L{x + 13},{y + 3} Z" fill="{coul}" fill-opacity=".35" stroke="{coul}" stroke-width="1.2"/>'
    return f'<path d="M{x + 1},{y - 4} h11 M{x + 1},{y} h11 M{x + 1},{y + 4} h11" stroke="{coul}" stroke-width="1.2"/>'


def _bord(cx, cy, w, h, vx, vy):
    """Point où la demi-droite partant du centre d'un rectangle (ou d'une ellipse si w<0) dans la direction (vx, vy) sort de la forme."""
    if w < 0:  # ellipse de demi-axes -w, h
        import math
        a, b = -w, h
        k = 1 / math.sqrt((vx / a) ** 2 + (vy / b) ** 2)
        return cx + vx * k, cy + vy * k
    kx = (w / 2) / abs(vx) if vx else float("inf")
    ky = (h / 2) / abs(vy) if vy else float("inf")
    k = min(kx, ky)
    return cx + vx * k, cy + vy * k


def dessiner_mcd(catalogue: dict) -> Path:
    import math
    L, H = 1920, 1080
    ent = {}
    svg_zones, svg_ent, svg_assoc = [], [], []
    for schema, zx, zy, nc, nl, entites in ZONES:
        coul = COULEURS[schema]
        zl, zh = nc * CW + 8, 30 + nl * CH
        svg_zones.append(f'<rect x="{zx}" y="{zy}" width="{zl}" height="{zh}" rx="8" fill="{coul}" fill-opacity=".06" stroke="{coul}" stroke-opacity=".35"/>')
        svg_zones.append(t(zx + 12, zy + 20, NOMS_SCHEMAS[schema], 13, coul, True) + t(zx + 12 + largeur(NOMS_SCHEMAS[schema], 13, True) + 8, zy + 20, f"schéma {schema}", 11, GRIS))
        for table, c, l, lib in entites:
            cx, cy = zx + 4 + c * CW + CW / 2, zy + 30 + l * CH + CH / 2
            ent[table] = {"cx": cx, "cy": cy, "lib": lib, "schema": schema}
    places = set(ent)
    attendues = {k for k, v in catalogue.items() if v["schema"] in ("ref", "voirie", "mobilite", "espaces_verts", "equipements", "socio")
                 and not v["nom"].startswith("dom_") and k not in ("ref.source", "ref.nomenclature")}
    if attendues - places:
        raise RuntimeError(f"MCD : entités non placées {sorted(attendues - places)}")
    # entités
    for table, e in ent.items():
        tab = catalogue[table]
        coul = COULEURS[e["schema"]]
        x, y = e["cx"] - BW / 2, e["cy"] - BH / 2
        fictif = table.endswith("_fictif")
        bord = FICTIF if fictif else coul
        svg_ent.append(f'<rect x="{x}" y="{y}" width="{BW}" height="{BH}" rx="4" fill="#fff" stroke="{bord}" stroke-width="{1.6 if fictif else 1.2}"'
                       + (' stroke-dasharray="6 3"' if fictif else "") + "/>")
        svg_ent.append(f'<path d="M{x},{y + 21} v-17 a4,4 0 0 1 4,-4 h{BW - 8} a4,4 0 0 1 4,4 v17 z" fill="{FICTIF if fictif else coul}"/>')
        taille = 11.5 if largeur(e["lib"], 11.5, True) <= BW - 14 else 10.5
        svg_ent.append(t(e["cx"], y + 15, e["lib"], taille, "#fff", True, "middle"))
        pk = ", ".join(c["nom"] for c in tab["colonnes"] if c["pk"])
        svg_ent.append(t(x + 8, y + 36, pk, 10.5, ENCRE, extra=' text-decoration="underline"'))
        svg_ent.append(t(x + 8, y + 52, table, 9 if largeur(table, 9) <= BW - 14 else 8, GRIS))
        geom = next((c["type"][9:-1].split(",")[0] for c in tab["colonnes"] if c["type"].startswith("geometry(")), None)
        svg_ent.append(_icone_geom(x + BW - 22, y + 33, geom, coul))
        # pastilles de rattachement aux référentiels (entités hors du schéma ref), à gauche de l'icône de géométrie
        bx = x + BW - 36
        for cible, lettre in (("ref.quartier", "Q"), ("ref.commune", "C")):
            fks = [fk for fk in tab["fk"] if fk["cible"] == cible]
            if fks and e["schema"] != "ref":
                plein = any(fk["nn"] for fk in fks)
                svg_ent.append(f'<circle cx="{bx}" cy="{y + 33}" r="6.5" fill="{"#1F2937" if plein else "#fff"}" stroke="#1F2937" stroke-width="1.1"/>'
                               + t(bx, y + 36.3, lettre, 8.5, "#fff" if plein else "#1F2937", True, "middle"))
                bx -= 16
    # associations
    for (table, col), (verbe, dy) in VERBES.items():
        tab = catalogue[table]
        fk = next(f for f in tab["fk"] if col in f["colonnes"])
        a, b = ent[table], ent[fk["cible"]]
        ox, oy = (a["cx"] + b["cx"]) / 2, (a["cy"] + b["cy"]) / 2 + dy
        rx = largeur(verbe, 10.5) / 2 + 10
        coul = COULEURS[a["schema"]]
        card = {table: "1,1" if fk["nn"] else "0,1", fk["cible"]: "0,n"}
        for e_, nom in ((a, table), (b, fk["cible"])):
            vx, vy = ox - e_["cx"], oy - e_["cy"]
            n = math.hypot(vx, vy)
            ux, uy = vx / n, vy / n
            px, py = _bord(e_["cx"], e_["cy"], BW, BH, ux, uy)
            qx, qy = _bord(ox, oy, -rx, 12, -ux, -uy)
            svg_assoc.append(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{qx:.1f}" y2="{qy:.1f}" stroke="{coul}" stroke-width="1.3"/>')
            # cardinalité : 18 px après le bord de l'entité, décalée perpendiculairement du côté le plus dégagé
            sx, sy = px + ux * 18, py + uy * 18
            if dy:
                cands = [(sx, sy + (-10 if dy < 0 else 10))]
            else:
                cands = [(sx - uy * 10, sy + ux * 10), (sx + uy * 10, sy - ux * 10)]

            def degagement(p, e_=e_):
                return math.hypot(max(abs(p[0] - e_["cx"]) - (BW / 2 + 10), 0), max(abs(p[1] - e_["cy"]) - (BH / 2 + 5), 0))
            lx_, ly_ = max(cands, key=degagement)
            svg_assoc.append(t(lx_, ly_ + 3.5, card[nom], 10, ENCRE, True, "middle"))
        svg_assoc.append(f'<ellipse cx="{ox:.1f}" cy="{oy:.1f}" rx="{rx:.1f}" ry="12" fill="#fff" stroke="{coul}" stroke-width="1.3"/>')
        svg_assoc.append(t(ox, oy + 3.6, verbe, 10.5, ENCRE, style="italic", ancre="middle"))
    # légende (sous la zone mobilités)
    lx, ly = 1300, 774
    leg = [f'<rect x="{lx}" y="{ly}" width="608" height="232" rx="8" fill="#f6f7f9" stroke="{TRAIT}"/>',
           t(lx + 14, ly + 22, "Lecture", 13, ENCRE, True)]
    yy = ly + 46
    leg.append(f'<rect x="{lx + 14}" y="{yy - 13}" width="44" height="20" rx="3" fill="#fff" stroke="#244BB9"/>'
               f'<rect x="{lx + 14}" y="{yy - 13}" width="44" height="6" fill="#244BB9"/>')
    leg.append(t(lx + 68, yy + 2, "Entité = table métier : identifiant souligné, nom de la table PostGIS, type de géométrie", 10.5))
    yy += 26
    leg.append(f'<ellipse cx="{lx + 36}" cy="{yy - 3}" rx="22" ry="9" fill="#fff" stroke="#244BB9"/>')
    leg.append(t(lx + 68, yy + 1, "Association (clé étrangère) ; cardinalités min,max côté entité, ex. 1,1 – 0,n", 10.5))
    yy += 24
    for i, g in enumerate(["POINT", "LINESTRING", "MULTIPOLYGON", None]):
        leg.append(_icone_geom(lx + 16 + i * 96, yy - 3, g, "#244BB9") + t(lx + 34 + i * 96, yy + 1, ["point", "ligne", "surface", "sans géométrie"][i], 10.5))
    yy += 26
    leg.append(f'<circle cx="{lx + 22}" cy="{yy - 4}" r="6.5" fill="#1F2937"/>' + t(lx + 22, yy - 0.7, "C", 8.5, "#fff", True, "middle"))
    leg.append(f'<circle cx="{lx + 40}" cy="{yy - 4}" r="6.5" fill="#fff" stroke="#1F2937"/>' + t(lx + 40, yy - 0.7, "Q", 8.5, "#1F2937", True, "middle"))
    leg.append(t(lx + 54, yy, "Rattachement à la Commune (C) ou au Quartier (Q) : plein = obligatoire (1,1), vide = facultatif (0,1)", 10.5))
    yy += 26
    leg.append(f'<rect x="{lx + 14}" y="{yy - 12}" width="44" height="16" rx="3" fill="none" stroke="{FICTIF}" stroke-dasharray="5 2" stroke-width="1.5"/>')
    leg.append(t(lx + 68, yy, "DONNÉES FICTIVES – démonstration (jeu simulé en Phase 4)", 10.5, FICTIF, True))
    yy += 28
    nb_dom = sum(1 for v in catalogue.values() if v["nom"].startswith("dom_"))
    for ligne in [f"Non représentés : les {nb_dom} domaines de valeurs (tables dom_*), le catalogue des sources (ref.source,",
                  "référencé par chaque entité), les schémas qualite et opendata, et les relations spatiales calculées",
                  "à la demande (ST_Intersects, ST_DWithin). Détail : MPD par schéma et dictionnaire de données."]:
        leg.append(t(lx + 14, yy, ligne, 10.5, GRIS))
        yy += 16
    svg = entete_svg(L, H, "MCD sig_montreuil")
    svg += cartouche(L, H, "Modèle conceptuel de données – base sig_montreuil",
                     "Entités et associations des schémas thématiques · notation Merise · Montreuil (93048) + 500 m, contexte Est Ensemble")
    svg += svg_zones + svg_assoc + svg_ent + leg + ["</svg>"]
    chemin = SORTIE / "mcd_sig_montreuil.svg"
    chemin.write_text("\n".join(svg), encoding="utf-8")
    return chemin


def exporter_png(svg: Path, dpi: int = 144) -> Path | None:
    exe = INKSCAPE if INKSCAPE.exists() else (Path(p) if (p := shutil.which("inkscape")) else None)
    if exe is None:
        print("  (Inkscape introuvable : PNG non produit)")
        return None
    png = svg.with_suffix(".png")
    subprocess.run([str(exe), str(svg), "--export-type=png", f"--export-filename={png}", f"--export-dpi={dpi}",
                    "--export-background=#ffffff", "--export-background-opacity=1"], check=True, capture_output=True)
    return png


def generer(png: bool = True) -> list[Path]:
    SORTIE.mkdir(parents=True, exist_ok=True)
    catalogue = lire_catalogue()
    fichiers = [dessiner_mcd(catalogue)] + [dessiner_mpd(s, catalogue) for s in DISPOSITION_MPD]
    for f in fichiers:
        p = exporter_png(f, 96 * 2 if f.name.startswith("mcd") else 144) if png else None
        print(f"  {f.relative_to(RACINE)}" + (f" + {p.name}" if p else ""))
    return fichiers


if __name__ == "__main__":
    generer()
