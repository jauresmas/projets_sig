"""Finition des cartes imprimées : reprise du SVG exporté par QGIS, puis export PDF et PNG avec Inkscape.

C'est l'équivalent, scripté et reproductible, de la reprise sous Illustrator faite au service :
1. lecture de cartes/exports/svg/<carte>.svg (calques QGIS) et de <carte>.json (annotations en mm, écrites par
   03_cartes_qgis.py à partir des données) ;
2. ajout d'un calque Inkscape « Finition – annotations » : pastilles numérotées sur la carte et encadré de lecture ;
3. métadonnées du document (titre, auteur « Projet personnel – démonstration », licences, date) ;
4. écriture du SVG fini dans cartes/exports/finition/ (modifiable dans Inkscape) ;
5. export Inkscape en ligne de commande : docs/cartes-imprimees/<carte>.pdf (texte vectoriel, polices incorporées)
   et <carte>.png (150 dpi, pour le portail et la présentation).

Aucune retouche manuelle : relancer le script reproduit exactement les fichiers.
  .venv/Scripts/python.exe scripts/05_rendus/04_finition.py [carte ...]
Projet personnel – démonstration.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

from lxml import etree

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "cartes" / "exports" / "svg"
FINITION = RACINE / "cartes" / "exports" / "finition"
PUBLIC = RACINE / "docs" / "cartes-imprimees"
INKSCAPE = shutil.which("inkscape") or r"C:\Program Files\Inkscape\bin\inkscape.exe"
MENTION = "Projet personnel – démonstration"

SVG = "http://www.w3.org/2000/svg"
INK = "http://www.inkscape.org/namespaces/inkscape"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
DC = "http://purl.org/dc/elements/1.1/"
CC = "http://creativecommons.org/ns#"

# Réglages par carte : police du gabarit, couleurs de l'encadré, titre du document et licences des données.
CARTES = {
    "velo_amenagements_chainons": dict(
        police="Arial, Liberation Sans, sans-serif", fond="#1F2937", texte_pastille="#FFFFFF", bord="#1F2937",
        titre="Aménagements cyclables et chaînons manquants du réseau – Montreuil",
        licences="Geovelo d'après OpenStreetMap (ODbL) ; IGN BD TOPO et L'Institut Paris Region (Licence Ouverte 2.0)"),
    "velo_troncons_candidats": dict(
        police="Arial, Liberation Sans, sans-serif", fond="#1F2937", texte_pastille="#FFFFFF", bord="#1F2937",
        titre="Tronçons cyclables candidats à aménager, classés pour une aide à la décision – Montreuil",
        licences="Geovelo d'après OpenStreetMap (ODbL) ; ONISR, INSEE, IGN BD TOPO, Éducation nationale, ANCT, Région "
                 "Île-de-France et L'Institut Paris Region (Licence Ouverte 2.0)"),
    "voirie_priorites_DONNEES_FICTIVES": dict(
        police="Arial, Liberation Sans, sans-serif", fond="#B2182B", texte_pastille="#FFFFFF", bord="#B2182B",
        titre="Priorités de travaux de voirie – DONNÉES FICTIVES – démonstration – Montreuil",
        licences="Tronçons de voie : Ville de Montreuil d'après APUR (Licence Ouverte 2.0) ; attributs simulés ; IGN BD TOPO (LO 2.0)"),
    "espaces_verts_acces_a_pied": dict(
        police="Noto Sans, sans-serif", fond="#B3123C", texte_pastille="#FFFFFF", bord="#CECECE",
        titre="Accès à pied aux espaces verts publics – Montreuil",
        licences="Calcul sur le réseau piéton OpenStreetMap (ODbL) ; L'Institut Paris Region, IGN, INSEE (Licence Ouverte 2.0)"),
    "sport_desserte_pauvrete": dict(
        police="Noto Sans, sans-serif", fond="#1F2937", texte_pastille="#FFFFFF", bord="#CECECE",
        titre="Équipements sportifs en accès libre : desserte des 6-17 ans et pauvreté – Montreuil",
        licences="Calcul sur le réseau piéton OpenStreetMap (ODbL) ; Data ES, INSEE, ANCT, IGN (Licence Ouverte 2.0)"),
}


def q(ns: str, nom: str) -> str:
    return f"{{{ns}}}{nom}"


def sous(parent, ns: str, nom: str, **attributs):
    e = etree.SubElement(parent, q(ns, nom))
    for k, v in attributs.items():
        e.set(k.replace("_", "-") if k not in ("class_",) else "class", str(v))
    return e


def metadonnees(racine, titre: str, licences: str, date_export: str):
    for e in racine.findall(q(SVG, "metadata")) + racine.findall(q(SVG, "title")) + racine.findall(q(SVG, "desc")):
        racine.remove(e)
    t = etree.Element(q(SVG, "title"))
    t.text = titre
    d = etree.Element(q(SVG, "desc"))
    d.text = f"{MENTION}. Données : {licences}. Carte produite par QGIS 3.34, finition par script et Inkscape."
    racine.insert(0, d)
    racine.insert(0, t)
    m = sous(racine, SVG, "metadata")
    rdf = etree.SubElement(m, q(RDF, "RDF"), nsmap={"rdf": RDF, "dc": DC, "cc": CC})
    w = etree.SubElement(rdf, q(CC, "Work"))
    w.set(q(RDF, "about"), "")
    for nom, valeur in (("title", titre), ("date", date_export), ("description", f"{MENTION}. Données : {licences}."),
                        ("format", "image/svg+xml"), ("language", "fr")):
        etree.SubElement(w, q(DC, nom)).text = valeur
    # Auteur et droits au format attendu par Inkscape (cc:Agent), repris dans le dictionnaire du PDF
    for nom, valeur in (("creator", MENTION), ("rights", licences)):
        agent = etree.SubElement(etree.SubElement(w, q(DC, nom)), q(CC, "Agent"))
        etree.SubElement(agent, q(DC, "title")).text = valeur


def decouper_carte(racine, k: float, cadre_mm: list) -> int:
    """Découpe le contenu de la carte au cadre de la carte : calques « carte: <couche> » et « carte: <couche> (Labels) »,
    sauf « carte: Frame » (le trait du cadre reste entier). Le calque « Labels » contient les textes de la mise en
    page (titre…) et n'est pas découpé.
    Le générateur SVG de Qt, utilisé par QGIS, n'écrit aucune découpe : sans elle, le fond de plan et les entités
    débordent du cadre (sur le titre, la marge…). Renvoie le nombre de calques découpés."""
    x, y, l, h = cadre_mm
    defs = racine.find(q(SVG, "defs"))
    if defs is None:
        defs = etree.Element(q(SVG, "defs"))
        racine.insert(0, defs)
    cp = sous(defs, SVG, "clipPath", id="decoupe_carte", clipPathUnits="userSpaceOnUse")
    sous(cp, SVG, "rect", x=round(x * k, 3), y=round(y * k, 3), width=round(l * k, 3), height=round(h * k, 3))
    n = 0
    for g in racine.findall(q(SVG, "g")):
        nom = g.get(q(INK, "label")) or ""
        if nom.startswith("carte:") and nom != "carte: Frame":
            g.set("clip-path", "url(#decoupe_carte)")
            n += 1
    return n


def placer_pastilles(points: list, rayon: float) -> list:
    """Écarte les pastilles qui se chevauchent : la suivante est déplacée à 6 mm, dans la première direction libre,
    et reliée à son point d'origine par un trait. Renvoie [(num, x, y, x_origine, y_origine)]."""
    places: list = []
    ecart = 2 * rayon + 0.6
    for num, x0, y0 in points:
        x, y = x0, y0
        if any(math.hypot(x - a[1], y - a[2]) < ecart for a in places):
            for angle in (45, 135, 315, 225, 0, 180, 90, 270):
                cx = x0 + 6 * math.cos(math.radians(angle))
                cy = y0 - 6 * math.sin(math.radians(angle))
                if all(math.hypot(cx - a[1], cy - a[2]) >= ecart for a in places):
                    x, y = cx, cy
                    break
        places.append((num, x, y, x0, y0))
    return places


def finir(ident: str) -> None:
    reglage = CARTES[ident]
    annotations = json.loads((SOURCE / f"{ident}.json").read_text(encoding="utf-8"))
    arbre = etree.parse(str(SOURCE / f"{ident}.svg"), etree.XMLParser(huge_tree=True, remove_blank_text=False))
    racine = arbre.getroot()
    vb = [float(v) for v in racine.get("viewBox").split()]
    k = vb[2] / annotations["page_mm"][0]  # unités SVG par mm
    police = reglage["police"]

    metadonnees(racine, reglage["titre"], reglage["licences"], annotations["date_export"])
    if decouper_carte(racine, k, annotations["cadre_carte_mm"]) == 0:
        raise RuntimeError(f"{ident} : aucun calque de carte trouvé dans le SVG")
    calque = sous(racine, SVG, "g", id="finition")
    calque.set(q(INK, "groupmode"), "layer")
    calque.set(q(INK, "label"), "Finition – annotations")

    def texte(parent, x_mm, y_mm, contenu, taille_pt, gras=False, couleur="#1A1A1A", ancre="start", italique=False):
        e = sous(parent, SVG, "text", x=round(x_mm * k, 2), y=round(y_mm * k, 2), font_family=police,
                 font_size=round(taille_pt * 0.3528 * k, 2), fill=couleur, text_anchor=ancre)
        if gras:
            e.set("font-weight", "bold")
        if italique:
            e.set("font-style", "italic")
        e.text = contenu
        return e

    def pastille(parent, x_mm, y_mm, num, rayon=2.1):
        g = sous(parent, SVG, "g")
        sous(g, SVG, "circle", cx=round(x_mm * k, 2), cy=round(y_mm * k, 2), r=round(rayon * k, 2),
             fill=reglage["fond"], stroke="#FFFFFF", stroke_width=round(0.35 * k, 2))
        # un repère de deux caractères (« A1 ») est réduit dans les petites pastilles de l'encadré
        corps = 6.5 if len(str(num)) == 1 or rayon >= 2.1 else 5.0
        texte(g, x_mm, y_mm + 0.95 * corps / 6.5, str(num), corps, True, reglage["texte_pastille"], "middle")

    # Pastilles sur la carte (écartées si elles se chevauchent, avec un trait de rappel)
    points = [(a["num"], a["xy_mm"][0], a["xy_mm"][1]) for a in annotations["annotations"] if a["xy_mm"]]
    for num, x, y, x0, y0 in placer_pastilles(points, 2.1):
        if (x, y) != (x0, y0):
            sous(calque, SVG, "line", x1=round(x0 * k, 2), y1=round(y0 * k, 2), x2=round(x * k, 2), y2=round(y * k, 2),
                 stroke="#1A1A1A", stroke_width=round(0.25 * k, 2))
            sous(calque, SVG, "circle", cx=round(x0 * k, 2), cy=round(y0 * k, 2), r=round(0.45 * k, 2), fill="#1A1A1A")
        pastille(calque, x, y, num)

    # Encadré de lecture : largeur fixée par la mise en page, hauteur ajustée au texte
    x, y, l, _ = annotations["encadre_mm"]
    taille, taille_titre = 6.2, 7.5
    # largeur moyenne d'un caractère : ~0,52 cadratin (0,58 en gras), 1 pt = 0,3528 mm
    titre = textwrap.wrap(annotations["titre_encadre"], max(20, int((l - 5) / (taille_titre * 0.3528 * 0.58))))
    largeur_car = max(20, int((l - 9.5) / (taille * 0.3528 * 0.52)))
    lignes: list[tuple] = []
    for a in annotations["annotations"]:
        morceaux = textwrap.wrap(a["texte"], largeur_car if a["num"] is not None else largeur_car + 6)
        for i, m in enumerate(morceaux):
            lignes.append((a["num"] if i == 0 else "", m, a["num"] is None))
    pas, pas_titre = taille * 0.3528 * 1.35, taille_titre * 0.3528 * 1.3
    h = 4.6 + pas_titre * (len(titre) - 1) + 4.9 + pas * len(lignes) + 1.5
    cadre = sous(calque, SVG, "g", id="encadre")
    sous(cadre, SVG, "rect", x=round(x * k, 2), y=round(y * k, 2), width=round(l * k, 2), height=round(h * k, 2),
         fill="#FFFFFF", fill_opacity="0.94", stroke=reglage["bord"], stroke_width=round(0.3 * k, 2))
    ty = y + 4.6
    for ligne_titre in titre:
        texte(cadre, x + 2.5, ty, ligne_titre, taille_titre, True)
        ty += pas_titre
    cy = ty - pas_titre + 4.9
    for num, contenu, note in lignes:
        if num:
            pastille(cadre, x + 4.2, cy - 0.85, num, rayon=1.6)
        texte(cadre, x + (7.5 if not note else 2.5), cy, contenu, taille, italique=note, couleur="#333333" if note else "#1A1A1A")
        cy += pas

    FINITION.mkdir(parents=True, exist_ok=True)
    PUBLIC.mkdir(parents=True, exist_ok=True)
    svg_fini = FINITION / f"{ident}.svg"
    arbre.write(str(svg_fini), xml_declaration=True, encoding="utf-8")
    for args in (["--export-type=pdf", f"--export-filename={PUBLIC / (ident + '.pdf')}"],
                 ["--export-type=png", "--export-dpi=150", "--export-background=#FFFFFF", "--export-background-opacity=1",
                  f"--export-filename={PUBLIC / (ident + '.png')}"]):
        r = subprocess.run([INKSCAPE, str(svg_fini), *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=600)
        if r.returncode != 0:
            raise RuntimeError(f"Inkscape ({ident}) : {r.stderr[-800:]}")
    print(f"fini : {ident} (pdf {(PUBLIC / (ident + '.pdf')).stat().st_size / 1e6:.1f} Mo, "
          f"png {(PUBLIC / (ident + '.png')).stat().st_size / 1e6:.1f} Mo)")


def main(cartes: list[str]) -> None:
    for ident in cartes or list(CARTES):
        finir(ident)


if __name__ == "__main__":
    main(sys.argv[1:])
