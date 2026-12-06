"""Phase 8 : construit le PowerPoint de l'entretien et son plan (presentation/plan_slides.md).

Projet personnel – démonstration. Le contenu suit l'offre « Chargé·e de projets SIG » (DEPM / SAMD) : pour chaque
mission, une diapositive « traitements » montre la chaîne étape par étape (outil libre, équivalent ArcGIS, script en
un clic), puis une diapositive « résultat » montre le rendu, avec un bouton qui ouvre la page du site en ligne.

- Chiffres : lus dans docs/analyses/ (chiffres clés et vérifications), data/catalogue_sources.csv, le rapport qualité,
  le dictionnaire et le catalogue de métadonnées publiés dans docs/ ; rien n'est recopié à la main hors des constats
  de la Phase 1 et de la répétition de la procédure 01 (JOURNAL).
- Visuels : uniquement nos rendus publiés dans docs/ (aucune capture des sites officiels, qui restent dans references/).
- Liens : site GitHub Pages et dépôt public.

Usage :
    .venv/Scripts/python.exe presentation/construire_presentation.py          # PowerPoint + plan
    .venv/Scripts/python.exe presentation/construire_presentation.py --png    # + une image PNG 1920 × 1080 par diapositive
    .venv/Scripts/python.exe presentation/construire_presentation.py --pdf    # + le PDF à envoyer, projets_sig_Montreuil.pdf (sans les notes, sommaire cliquable)
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.lang import MSO_LANGUAGE_ID
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

RACINE = Path(__file__).resolve().parents[1]
DOCS = RACINE / "docs"
SORTIE = RACINE / "presentation"
# Version par mission (traitements puis résultat) ; l'ancienne version de 16 diapositives portait le nom
# portfolio_SIG_Montreuil.pptx.
FICHIER = SORTIE / "projets_sig_Montreuil_missions.pptx"
PDF_ENVOI = SORTIE / "projets_sig_Montreuil.pdf"  # nom choisi par l'utilisateur pour la pièce jointe (06/12/2026)
SITE = "https://jauresmas.github.io/projets_sig/"
DEPOT = "https://github.com/jauresmas/projets_sig"
MENTION = "Projet personnel – démonstration"
FICTIF = "DONNÉES FICTIVES – démonstration"

# Palette du portfolio (docs/assets/portail.css) : ardoise dominante, accent voisin du rouge d'Est Ensemble.
ENCRE, ENCRE2, ENCRE3 = RGBColor(0x1F, 0x29, 0x37), RGBColor(0x4B, 0x55, 0x63), RGBColor(0x6B, 0x72, 0x80)
ACCENT, PAGE, BORDURE = RGBColor(0xB3, 0x12, 0x3C), RGBColor(0xF0, 0xF0, 0xF0), RGBColor(0xCE, 0xCE, 0xCE)
BLANC, FICTIF_FOND, FICTIF_ENCRE = RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0xFF, 0xD2, 0x3F), RGBColor(0x1A, 0x1A, 0x1A)
CLAIR_SUR_SOMBRE = RGBColor(0xD1, 0xD5, 0xDB)
# Statuts du contrôle qualité (couleurs du rapport), toujours accompagnés de leur libellé
VERT, ORANGE, ROUGE, BLEU_INFO = (RGBColor(0x1E, 0x7E, 0x34), RGBColor(0xF0, 0xA0, 0x40), RGBColor(0xC6, 0x28, 0x28),
                                  RGBColor(0x2B, 0x6C, 0xB0))
POLICE = "Arial"
L, H = 13.333, 7.5
MARGE = 0.6
CHAINE_W = 7.2                       # largeur de la chaîne de traitement (diapositives « traitements »)
PANNEAU_X, PANNEAU_W = 8.1, 4.63     # colonne de droite de ces diapositives


# ------------------------------------------------------------------ données
def charger() -> dict:
    cc = json.loads((DOCS / "analyses" / "chiffres_cles.json").read_text(encoding="utf-8"))
    ver = json.loads((DOCS / "analyses" / "verification.json").read_text(encoding="utf-8"))
    with open(RACINE / "data" / "catalogue_sources.csv", encoding="utf-8-sig", newline="") as f:
        cat = list(csv.DictReader(f, delimiter=";"))
    v = lambda theme, cle: cc[theme][cle]["valeur"]  # noqa: E731
    licences = Counter("ODbL" if "ODbL" in r["licence"] else "LO" for r in cat)
    noms_themes = {"mobilite": "Mobilités", "voirie": "Voirie", "ref": "Référentiels",
                   "espaces_verts": "Espaces verts et chaleur", "socio": "Population, revenus, risques",
                   "equipements": "Équipements"}
    themes = Counter(r["theme"] for r in cat)
    return {
        "cc": cc, "v": v, "verif": (ver["reussis"], ver["total"]), "n_sources": len(cat),
        "licences": licences, "themes": [(noms_themes[t], n) for t, n in themes.most_common()],
        "date": cc["date_donnees"], "q": documentation(),
    }


def _texte_page(chemin: Path) -> str:
    """Texte d'une page HTML publiée, sans balises ni blancs multiples."""
    brut = re.sub(r"<[^>]+>", " ", chemin.read_text(encoding="utf-8"))
    return re.sub(r"\s+", " ", html.unescape(brut)).replace("\u202f", " ").replace("\u00a0", " ")


def documentation() -> dict:
    """Chiffres du rapport qualité, du dictionnaire et du catalogue de métadonnées, lus dans les pages publiées."""
    rq = _texte_page(DOCS / "qualite" / "rapport_qualite.html")
    m = re.search(r"Exécution n° \d+ du (\d\d/\d\d/\d{4}) .*? (\d+) contrôles exécutés (\d+) conformes (\d+) alertes? "
                  r"(\d+) échecs? (\d+) information ([\d ]+?) anomalies", rq)
    assert m, "résumé du rapport qualité introuvable"
    date, controles, conformes, alertes, echecs, infos, anomalies = m.groups()
    synthese = rq[rq.index("Synthèse par contrôle"):]
    codes = [(c.start(), c.group()) for c in re.finditer(r"\b(?:GEO|TOP|DBL|CPL|COH)_\d\d\b", synthese)]
    en_echec = sorted({[c for pos, c in codes if pos < e.start()][-1] for e in re.finditer(r"\bÉchec\b", synthese)})
    assert len(en_echec) == int(echecs), en_echec
    dico = _texte_page(DOCS / "donnees" / "dictionnaire.html")
    md = re.search(r"(\d+) tables métier, (\d+) domaines de valeurs, (\d+) résultats d.analyse et vues, ([\d ]+?) colonnes",
                   dico)
    assert md, "en-tête du dictionnaire introuvable"
    return {"date": date, "controles": int(controles), "conformes": int(conformes), "alertes": int(alertes),
            "echecs": int(echecs), "infos": int(infos), "anomalies": int(anomalies.replace(" ", "")),
            "en_echec": en_echec, "tables": int(md.group(1)), "domaines": int(md.group(2)),
            "resultats": int(md.group(3)), "colonnes": int(md.group(4).replace(" ", "")),
            "fiches": len(list((DOCS / "metadonnees").glob("*.xml")))}


def poids_voirie() -> list[tuple[str, int]]:
    """Poids des enjeux du score voirie, vérifiés dans l'en-tête du script de priorisation (source de vérité)."""
    sql = (RACINE / "scripts" / "04_analyses" / "03_voirie_priorisation.sql").read_text(encoding="utf-8")
    poids = [("Hiérarchie de la voie", "0,35 hiérarchie"), ("École à 100 m", "0,20 école à 100 m"),
             ("Arrêt de bus ou gare", "0,15 arrêt de bus à 30 m ou gare à 100 m"),
             ("Aménagement cyclable", "0,15 aménagement cyclable structurant"), ("Accidents à 20 m", "0,15 accidents")]
    for _, motif in poids + [("", "60 % besoin + 40 % enjeu")]:
        assert motif in re.sub(r"\s*\n--\s*", " ", sql), f"03_voirie_priorisation.sql : « {motif} » introuvable"
    return [(nom, int(motif[2:4])) for nom, motif in poids]


def nombre(x: float, dec: int = 1) -> str:
    """Format français : 1 234,5."""
    s = f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")
    return s.replace(" ", "\u202f")


# ------------------------------------------------------------------ outils de mise en page
def typo(t: str) -> str:
    """Espaces insécables à la française : avant « : ; ? ! » et %, dans les guillemets, entre un nombre et son unité."""
    t = re.sub(r" ([:;?!»%€])", "\u00a0\\1", t)
    t = t.replace("« ", "«\u00a0")
    return re.sub(r"(\d) (?=[A-Za-zÀ-ÿ%€])", "\\1\u00a0", t)


def _run(p, texte, taille, couleur, gras=False, italique=False):
    r = p.add_run()
    r.text = typo(texte)
    f = r.font
    f.name, f.size, f.bold, f.italic = POLICE, Pt(taille), gras, italique
    f.color.rgb = couleur
    f.language_id = MSO_LANGUAGE_ID.FRENCH
    return r


def _puce(p, retrait=0.22):
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", str(Emu(Inches(retrait))))
    pPr.set("indent", str(-Emu(Inches(retrait))))
    bf = pPr.makeelement(qn("a:buFont"), {"typeface": POLICE})
    bc = pPr.makeelement(qn("a:buChar"), {"char": "•"})
    pPr.append(bf)
    pPr.append(bc)


def remplir(tf, paragraphes, taille=14, couleur=ENCRE, align=PP_ALIGN.LEFT, apres=0, ancre=MSO_ANCHOR.TOP):
    """paragraphes : liste de chaînes, ou de listes de (texte, {taille, couleur, gras, italique}) ;
    un dict {"runs": …, "puce": True, "apres": 6, "taille": 12} pour un paragraphe réglé à part."""
    tf.word_wrap = True
    tf.vertical_anchor = ancre
    for i, spec in enumerate(paragraphes):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        reglage = spec if isinstance(spec, dict) else {"runs": spec}
        runs = reglage["runs"]
        if isinstance(runs, str):
            runs = [(runs, {})]
        p.alignment = reglage.get("align", align)
        esp = reglage.get("apres", apres)
        if esp and i < len(paragraphes) - 1:
            p.space_after = Pt(esp)
        if reglage.get("puce"):
            _puce(p)
        for texte, o in runs:
            _run(p, texte, o.get("taille", reglage.get("taille", taille)), o.get("couleur", reglage.get("couleur", couleur)),
                 o.get("gras", False), o.get("italique", False))


def texte(diapo, x, y, w, h, paragraphes, nom=None, marge=0.0, lien=None, **kw):
    """Zone de texte ; `lien` la rend cliquable en entier (le lien est sur la forme : le texte garde sa couleur)."""
    tb = diapo.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(marge)
    remplir(tf, paragraphes, **kw)
    if lien:
        tb.click_action.hyperlink.address = lien
    if nom:
        tb.name = nom
    return tb


def forme(diapo, kind, x, y, w, h, fond, nom=None, lien=None, rayon=None, ligne=None):
    s = diapo.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fond
    if ligne:
        s.line.color.rgb = ligne
        s.line.width = Pt(0.75)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if rayon is not None:
        s.adjustments[0] = rayon
    if lien:
        s.click_action.hyperlink.address = lien
    if nom:
        s.name = nom
    return s


def largeur_bouton(libelle: str, taille: float = 13) -> float:
    """Largeur d'une pastille : Arial gras ≈ 0,6 em par caractère, plus la flèche et les marges."""
    return 0.112 * len(libelle) * taille / 13 + 0.8


def bouton(diapo, x, y, libelle, lien, sombre=False, largeur=None, taille=13):
    """Pastille cliquable : tout le bouton porte le lien (pas de lien sur le texte, qui virerait au bleu)."""
    w = largeur or largeur_bouton(libelle, taille)
    s = forme(diapo, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, 0.44, BLANC if sombre else ACCENT,
              nom=f"Lien – {libelle}", lien=lien, rayon=0.5)
    tf = s.text_frame
    tf.margin_left = tf.margin_right = Inches(0.16)
    tf.margin_top = tf.margin_bottom = Inches(0)
    remplir(tf, [[(libelle + "  ↗", {"gras": True})]], taille=taille, couleur=ACCENT if sombre else BLANC,
            align=PP_ALIGN.CENTER, ancre=MSO_ANCHOR.MIDDLE)
    return x + w


def boutons(diapo, x, y, liste, sombre=False, ecart=0.18, largeur_max=None):
    """Boutons en ligne ; passe à la ligne si largeur_max est dépassée. Renvoie le y du bas."""
    x0 = x
    for libelle, lien in liste:
        w = largeur_bouton(libelle)
        if largeur_max and x > x0 and x + w > x0 + largeur_max:
            x, y = x0, y + 0.56
        x = bouton(diapo, x, y, libelle, lien, sombre=sombre) + ecart
    return y + 0.44


def pastille(diapo, x, y, numero, d=0.5, fond=ACCENT, encre=BLANC, lien=None, taille=16):
    s = forme(diapo, MSO_SHAPE.OVAL, x, y, d, d, fond, nom=f"Pastille {numero}", lien=lien)
    tf = s.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0)
    remplir(tf, [[(str(numero), {"gras": True})]], taille=taille, couleur=encre, align=PP_ALIGN.CENTER,
            ancre=MSO_ANCHOR.MIDDLE)
    return s


def image(diapo, chemin, x, y, w=None, h=None, lien=None, cadre=True, nom=None):
    """Image ajustée dans la boîte w × h (proportions gardées), centrée dans la boîte."""
    lw, lh = Image.open(chemin).size
    r = lw / lh
    if w and h:
        if w / h > r:
            ww, hh = h * r, h
        else:
            ww, hh = w, w / r
        x, y = x + (w - ww) / 2, y + (h - hh) / 2
    elif w:
        ww, hh = w, w / r
    else:
        ww, hh = h * r, h
    pic = diapo.shapes.add_picture(str(chemin), Inches(x), Inches(y), Inches(ww), Inches(hh))
    if cadre:
        pic.line.color.rgb = BORDURE
        pic.line.width = Pt(0.75)
    if lien:
        pic.click_action.hyperlink.address = lien
    pic.name = nom or Path(chemin).name
    return x, y, ww, hh


def fond(diapo, couleur):
    diapo.background.fill.solid()
    diapo.background.fill.fore_color.rgb = couleur


def entete(diapo, titre, message):
    texte(diapo, MARGE, 0.42, L - 2 * MARGE, 0.7, [[(titre, {"gras": True})]], taille=32, couleur=ENCRE,
          nom="Titre", ancre=MSO_ANCHOR.TOP)
    texte(diapo, MARGE, 1.13, L - 2 * MARGE, 0.45, [message], taille=17, couleur=ENCRE2, nom="Message clé")


def pied(diapo, numero, total, sources, sombre=False):
    c1 = CLAIR_SUR_SOMBRE if sombre else ENCRE2
    c2 = CLAIR_SUR_SOMBRE if sombre else ENCRE3
    texte(diapo, MARGE, 6.86, 11.2, 0.5, [[(MENTION, {"gras": True, "couleur": c1}),
                                          ("  ·  " + sources if sources else "", {"couleur": c2})]],
          taille=10, nom="Pied de page", ancre=MSO_ANCHOR.BOTTOM)
    texte(diapo, L - MARGE - 0.9, 6.86, 0.9, 0.5, [f"{numero} / {total}"], taille=10, couleur=c2,
          align=PP_ALIGN.RIGHT, nom="Numéro", ancre=MSO_ANCHOR.BOTTOM)


def stat(diapo, x, y, w, valeur, libelle, taille=30, couleur=ENCRE, h=0.95, fictif=False):
    runs = [(valeur, {"gras": True, "taille": taille, "couleur": couleur})]
    lib = [(libelle, {})]
    if fictif:
        lib.append(("  (fictif)", {"gras": True, "couleur": ACCENT}))
    texte(diapo, x, y, w, h, [{"runs": runs, "apres": 2}, {"runs": lib, "taille": 13, "couleur": ENCRE2}],
          nom=f"Chiffre {valeur}")


def bandeau_fictif(diapo, x, y, w=4.45):
    s = forme(diapo, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, 0.42, FICTIF_FOND, nom="Bandeau données fictives", rayon=0.5)
    tf = s.text_frame
    tf.margin_top = tf.margin_bottom = Inches(0)
    remplir(tf, [[(FICTIF, {"gras": True})]], taille=13, couleur=FICTIF_ENCRE, align=PP_ALIGN.CENTER,
            ancre=MSO_ANCHOR.MIDDLE)


def carte_cliquable(diapo, x, y, w, h, numero, titre, corps, lien, libelle_lien="Ouvrir", fleche="↗", taille_corps=13):
    """Carte grise entièrement cliquable : le texte est dans la forme, la pastille porte le même lien.
    lien=None : renvoie les formes, pour un renvoi vers une autre diapositive posé une fois toutes créées."""
    s = forme(diapo, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, PAGE, nom=f"Carte {numero} – {titre}", lien=lien, rayon=0.06)
    tf = s.text_frame
    tf.margin_left, tf.margin_right = Inches(0.92), Inches(0.25)
    tf.margin_top, tf.margin_bottom = Inches(0.2), Inches(0.16)
    remplir(tf, [{"runs": [(titre, {"gras": True})], "taille": 16, "apres": 4},
                 {"runs": corps, "taille": taille_corps, "couleur": ENCRE2, "apres": 6},
                 {"runs": [(libelle_lien + "  " + fleche, {"gras": True})], "taille": 12, "couleur": ACCENT}],
            ancre=MSO_ANCHOR.TOP)
    return s, pastille(diapo, x + 0.24, y + 0.22, numero, lien=lien)


def surtitre(diapo, libelle):
    """Repère au-dessus du titre : mission de l'offre et nature de la diapositive (traitements ou résultat)."""
    texte(diapo, MARGE, 0.13, L - 2 * MARGE, 0.28, [[(libelle.upper(), {"gras": True})]], taille=12, couleur=ACCENT,
          nom="Surtitre")


def trait(diapo, x1, y1, x2, y2, couleur, epaisseur, nom):
    c = diapo.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = couleur
    c.line.width = Pt(epaisseur)
    c.name = nom
    return c


def chaine(diapo, etapes, x=MARGE, y=1.9, w=CHAINE_W, bas=6.72, ecart=0.1):
    """Chaîne de traitement, une rangée par étape, lue de haut en bas : ce que fait l'étape, l'outil libre utilisé et
    son équivalent ArcGIS (ou une autre mention, clé « second »). Toute la rangée est cliquable et ouvre le script."""
    n = len(etapes)
    h = (bas - y - ecart * (n - 1)) / n
    hauts = [y + k * (h + ecart) for k in range(n)]
    for k, e in enumerate(etapes):
        forme(diapo, MSO_SHAPE.ROUNDED_RECTANGLE, x, hauts[k], w, h, PAGE, nom=f"Étape {k + 1} – {e['nom']}",
              lien=e["lien"], rayon=0.1)
    cx = x + 0.16 + 0.22  # fil d'une pastille à l'autre, sous les pastilles
    trait(diapo, cx, y + h / 2, cx, hauts[-1] + h / 2, ACCENT, 2, "Fil de la chaîne")
    for k, e in enumerate(etapes):
        yk, lien = hauts[k], e["lien"]
        pastille(diapo, x + 0.16, yk + (h - 0.44) / 2, k + 1, d=0.44, taille=14, lien=lien)
        texte(diapo, x + 0.78, yk + 0.04, 3.25, h - 0.08,
              [{"runs": [(e["nom"], {"gras": True})], "taille": 14, "apres": 2},
               {"runs": e["quoi"], "taille": 12, "couleur": ENCRE2}],
              ancre=MSO_ANCHOR.MIDDLE, lien=lien, nom=f"Étape {k + 1} – ce qu'elle fait")
        trait(diapo, x + 4.15, yk + 0.14, x + 4.15, yk + h - 0.14, BORDURE, 0.75, f"Séparateur {k + 1}")
        etiquette, valeur = e.get("second", ("ArcGIS", e.get("arcgis", "")))
        texte(diapo, x + 4.27, yk + 0.04, w - 4.27 - 0.4, h - 0.08,
              [{"runs": [(e["outil"], {"gras": True})], "taille": 12, "apres": 2},
               {"runs": [(etiquette + "  ", {"gras": True, "couleur": ACCENT}), (valeur, {})], "taille": 12,
                "couleur": ENCRE2}],
              ancre=MSO_ANCHOR.MIDDLE, lien=lien, nom=f"Étape {k + 1} – outils")
        texte(diapo, x + w - 0.38, yk, 0.28, h, [[("↗", {"gras": True})]], taille=14, couleur=ACCENT,
              align=PP_ALIGN.CENTER, ancre=MSO_ANCHOR.MIDDLE, lien=lien, nom=f"Étape {k + 1} – lien")


def boutons_empiles(diapo, x, liens, bas=6.31):
    """Boutons les uns sous les autres, le dernier posé à `bas`."""
    for k, (libelle, lien) in enumerate(liens):
        bouton(diapo, x, bas - 0.56 * (len(liens) - 1 - k), libelle, lien)


def panneau_capture(diapo, chemin, lien, legende, liens, x=PANNEAU_X, w=PANNEAU_W, nom="Capture"):
    """Colonne de droite d'une diapositive « traitements » : capture cliquable, légende, boutons."""
    _, _, _, hh = image(diapo, chemin, x, 1.9, w=w, lien=lien, nom=nom)
    texte(diapo, x, 1.9 + hh + 0.12, w, 1.0, [legende], taille=12, couleur=ENCRE2, nom="Légende de la capture")
    boutons_empiles(diapo, x, liens)


def trois_colonnes(diapo, items, y=1.9, w=3.85):
    """Trois rendus côte à côte : image cliquable, titre, chiffre éventuel, texte, bouton."""
    ecart = (L - 2 * MARGE - 3 * w) / 2
    for k, it in enumerate(items):
        x = MARGE + k * (w + ecart)
        _, _, _, hh = image(diapo, it["image"], x, y, w=w, lien=it.get("lien_image", it["lien"]), nom=it["titre"])
        paras = [{"runs": [(it["titre"], {"gras": True})], "taille": 16, "apres": 3}]
        if it.get("valeur"):
            paras.append({"runs": [(it["valeur"], {"gras": True})], "taille": 24, "apres": 1})
        paras.append({"runs": it["texte"], "taille": 14, "couleur": ENCRE2})
        haut = y + hh + 0.14
        texte(diapo, x, haut, w, 6.2 - haut, paras, nom=f"Texte – {it['titre']}")
        bouton(diapo, x, 6.31, it["bouton"], it["lien"])


# ------------------------------------------------------------------ contenu
def construire(d: dict) -> tuple[Presentation, list[dict]]:
    v, cc = d["v"], d["cc"]
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(L), Inches(H)
    vide = prs.slide_layouts[6]
    plan: list[dict] = []
    TOTAL = 18
    sauts: list[tuple[tuple, int]] = []  # (formes, numéro de diapositive) : renvois internes posés à la fin
    u = lambda chemin="": SITE + chemin  # noqa: E731

    def nouvelle(titre, message, visuels, liens, notes, duree):
        s = prs.slides.add_slide(vide)
        s.notes_slide.notes_text_frame.text = notes
        plan.append({"titre": titre, "message": message, "visuels": visuels, "liens": liens, "notes": notes,
                     "duree": duree})
        return s

    # 1 ---------------------------------------------------------------- titre
    liens = [("Ouvrir le portfolio en ligne", u()), ("Code et procédures sur GitHub", DEPOT)]
    s = nouvelle("Un SIG au service de l'espace public",
                 "Une démonstration complète sur Montreuil, avec des données ouvertes, pensée pour le poste",
                 ["docs/cartes-imprimees/velo_amenagements_chainons.png"], liens,
                 "Bonjour. En dix minutes, je vous présente un portfolio construit pour ce poste : un SIG complet sur "
                 "Montreuil, monté uniquement avec des données ouvertes. Pour chaque mission de l'offre, je vous montre "
                 "d'abord comment on y arrive, puis le résultat. Tout est en ligne et je peux l'ouvrir en direct. C'est un "
                 "projet personnel : ni la Ville ni Est Ensemble ne l'ont produit ou validé.", 25)
    fond(s, ENCRE)
    texte(s, MARGE, 0.9, 6.3, 0.4, [[("CANDIDATURE · CHARGÉ·E DE PROJETS SIG", {"gras": True})]], taille=13,
          couleur=CLAIR_SUR_SOMBRE, nom="Surtitre")
    texte(s, MARGE, 1.4, 6.3, 2.0, [[("Un SIG au service de l'espace public", {"gras": True})]], taille=44,
          couleur=BLANC, nom="Titre")
    texte(s, MARGE, 3.45, 6.0, 1.3,
          ["Démonstration complète sur Montreuil (93048), avec des données ouvertes : collecte, base de données, "
           "qualité, cartes, tableaux de bord et procédures."], taille=18, couleur=CLAIR_SUR_SOMBRE, nom="Sous-titre")
    texte(s, MARGE, 4.85, 6.0, 0.4, ["Direction espace public et mobilités · service Aménagement et mobilités durables"],
          taille=13, couleur=CLAIR_SUR_SOMBRE, nom="Contexte")
    y = 5.5
    for libelle, lien in liens:
        bouton(s, MARGE, y, libelle, lien, sombre=True)
        y += 0.58
    image(s, DOCS / "cartes-imprimees" / "velo_amenagements_chainons.png", 7.25, 0.9, w=5.48, h=5.6,
          lien=u("cartes-imprimees/velo_amenagements_chainons.pdf"), cadre=False, nom="Carte vélo A4")
    pied(s, 1, TOTAL, "aucun logo ni charte officielle · Ville de Montreuil et Est Ensemble n'ont ni produit ni validé "
         "ce travail", sombre=True)

    # 2 ---------------------------------------------------------------- les six missions, chacune en deux temps
    missions = [
        ("Acquérir et structurer les données", "Collecte scriptée → contrôle à la réception → emprise → base PostGIS", 4, 2),
        ("Garantir la qualité, documenter", "Contraintes → 25 contrôles → recalcul indépendant → métadonnées générées", 6, 2),
        ("Suivre le patrimoine de voirie", "Tronçons → état (fictif) → enjeux → classement → priorités", 8, 2),
        ("Outiller la décision", "Population au bâtiment → réseau → distances à pied → croisement INSEE", 10, 3),
        ("Cartes, web maps, tableaux de bord", "Couches → mise en page QGIS → finition ; export web → carte, tableau de bord", 13, 2),
        ("Gouverner et accompagner", "Procédure de mise à jour, rôles, calendrier, open data, guide utilisateur", 15, 1),
    ]
    s = nouvelle("Six missions de l'offre, chacune en deux temps",
                 "D'abord les traitements, étape par étape, avec l'outil et le script et traitement dans QGIS ; ensuite le résultat",
                 [], [(f"Mission {i + 1} – {m[0]}", f"diapositive {m[2]}") for i, m in enumerate(missions)],
                 "J'ai construit le portfolio à partir de votre offre, qui décrit six missions. Pour chacune, je vous "
                 "montre d'abord les traitements : chaque étape, l'outil utilisé, son équivalent ArcGIS et le script, à "
                 "un clic. Le résultat vient ensuite, comme une preuve. Je veux vous montrer que je sais faire, pas "
                 "seulement ce que j'ai fait. Chaque carte mène à sa mission.", 30)
    fond(s, BLANC)
    entete(s, "Six missions de l'offre, chacune en deux temps",
           "D'abord les traitements, étape par étape, avec l'outil et le script et traitement dans QGIS ; ensuite le résultat")
    cw, ch, gx, gy = 3.85, 2.2, 0.275, 0.3
    for i, (titre, etapes_resume, cible, n) in enumerate(missions):
        x = MARGE + (i % 3) * (cw + gx)
        y = 1.95 + (i // 3) * (ch + gy)
        libelle = {1: f"Diapositive {cible}", 2: f"Diapositives {cible} et {cible + 1}"}.get(
            n, f"Diapositives {cible} à {cible + n - 1}")
        sauts.append((carte_cliquable(s, x, y, cw, ch, i + 1, titre, [(etapes_resume, {})], None,
                                      libelle_lien=libelle, fleche="→"), cible))
    pied(s, 2, TOTAL, "chaque carte ouvre la mission correspondante")

    # 3 ---------------------------------------------------------------- ce que j'ai observé
    lien_ee = "https://sigterritorial.est-ensemble.fr/"
    s = nouvelle("Ce que j'ai observé avant de commencer",
                 "J'ai étudié les rendus publics de la Ville et d'Est Ensemble pour reprendre leurs codes",
                 [], [("SIG territorial d'Est Ensemble", lien_ee)],
                 "Avant de produire quoi que ce soit, j'ai étudié les rendus publics du SIG territorial et de Montreuil "
                 "Data : 707 éléments publics recensés. Quatre constats ont orienté mes choix : la carte cyclable du "
                 "service est faite sous QGIS, un inventaire du patrimoine de voirie se construit en 2026, Est Ensemble "
                 "calcule déjà l'offre d'espaces verts par habitant, et certaines fenêtres d'information gagneraient à "
                 "afficher des libellés clairs. J'ai repris les codes de cinq gabarits, avec un accent de couleur voisin "
                 "et sans aucun logo. Les captures de ces sites restent dans mes notes : je ne les diffuse pas.", 45)
    fond(s, BLANC)
    entete(s, "Ce que j'ai observé avant de commencer",
           "J'ai étudié les rendus publics de la Ville et d'Est Ensemble pour reprendre leurs codes")
    forme(s, MSO_SHAPE.ROUNDED_RECTANGLE, MARGE, 1.95, 4.3, 4.55, PAGE, nom="Encadré SIG territorial", rayon=0.04)
    texte(s, MARGE + 0.3, 2.15, 3.8, 0.7, [[("SIG territorial d'Est Ensemble, partie publique", {"gras": True})]],
          taille=15, couleur=ENCRE)
    for k, (val, lib) in enumerate([("707", "éléments publics recensés"), ("37", "cartes web"),
                                    ("14", "applications Web AppBuilder, dont 3 de la Ville"),
                                    ("3 + 2", "StoryMaps et tableaux de bord")]):
        stat(s, MARGE + 0.3, 2.85 + k * 0.82, 3.8, val, lib, taille=24, h=0.8)
    constats = [
        "La carte cyclable 2022 du service est faite sous QGIS : mes modèles de mise en page lui sont directement "
        "réutilisables",
        "Un inventaire du patrimoine de voirie se construit en 2026 sur le SIG mutualisé : mon cas voirie et mon "
        "relevé terrain vont dans ce sens",
        "Est Ensemble calcule déjà l'offre d'espaces verts par habitant (grille de 500 m) : j'apporte la distance "
        "réelle à pied, bâtiment par bâtiment",
        "Certaines fenêtres d'information affichent des noms de champs bruts : des libellés clairs sont un gain rapide",
    ]
    texte(s, 5.3, 1.95, 7.4, 0.4, [[("Ce que j'en ai tiré", {"gras": True})]], taille=16)
    for k, c in enumerate(constats):
        yk = 2.5 + k * 0.86
        pastille(s, 5.3, yk + 0.02, k + 1, d=0.44, taille=14)
        texte(s, 5.95, yk, 6.78, 0.8, [c], taille=14, couleur=ENCRE)
    texte(s, 5.3, 5.98, 4.6, 0.55, [[("5 gabarits repris : ", {"gras": True}),
                                     ("carte A4 du service, appli « Plan canicule », tableau de bord, récit, portail", {})]],
          taille=12, couleur=ENCRE2)
    bouton(s, 10.05, 6.03, "SIG territorial", lien_ee, largeur=2.68)
    pied(s, 3, TOTAL, "Sources : partie publique de sigterritorial.est-ensemble.fr et Montreuil Data, consultées le "
         "30/11/2026 · aucune capture reproduite")

    # ---------------------------------------------------------------- outils communs aux missions
    q = d["q"]
    reussis, total = d["verif"]
    gh = lambda chemin: DEPOT + "/blob/main/" + chemin  # noqa: E731  (fichier du dépôt)
    gh_dossier = lambda chemin: DEPOT + "/tree/main/" + chemin  # noqa: E731  (dossier du dépôt)
    lien_modeles = u("methode/#modeles-qgis")

    def mission(sur, titre, message, visuels, liens, notes, duree):
        s = nouvelle(titre, message, visuels, liens, notes, duree)
        fond(s, BLANC)
        surtitre(s, sur)
        entete(s, titre, message)
        return s

    def liens_chaine(etapes):
        return [(f"Étape {k + 1} – {e['nom']}", e["lien"]) for k, e in enumerate(etapes)]

    # 4 ---------------------------------------------------------------- mission 1 : les traitements
    etapes = [
        {"nom": "Collecter par script",
         "quoi": f"{d['n_sources']} jeux lus sur les services : WFS de l'IGN, Opendatasoft, ArcGIS REST, OSM",
         "outil": "Python, requests, osmnx", "arcgis": "ArcPy, Add Data", "lien": gh("scripts/01_collecte/commun.py")},
        {"nom": "Contrôler à la réception",
         "quoi": "Licence vérifiée ; géométries invalides, vides, en double comptées",
         "outil": "GeoPandas, Shapely", "arcgis": "Check Geometry", "lien": gh("data/catalogue_sources.csv")},
        {"nom": "Reprojeter, limiter à l'emprise",
         "quoi": "Lambert-93 ; objets gardés entiers s'ils touchent Montreuil + 500 m",
         "outil": "GeoPandas", "arcgis": "Project, Select Layer By Location",
         "lien": gh("scripts/01_collecte/collecter.py")},
        {"nom": "Charger et réparer",
         "quoi": "Copie en schéma de transit, index spatial ; géométries réparées si besoin",
         "outil": "PostgreSQL, PostGIS", "arcgis": "Copy Features, Repair Geometry",
         "lien": gh("db/etl/00_preparation.sql")},
        {"nom": "Structurer",
         "quoi": f"Schémas par thème, {q['domaines']} domaines de valeurs, clés et contraintes",
         "outil": "SQL PostGIS", "arcgis": "Géodatabase : domaines, sous-types", "lien": gh_dossier("db/ddl")},
    ]
    boutons_m = [("Collecte sur GitHub", gh_dossier("scripts/01_collecte")), ("Modèles QGIS", lien_modeles)]
    s = mission("Mission 1 · Acquérir et structurer · Les traitements", "De la source brute à une base structurée",
                "Cinq traitements scriptés, rejoués à chaque mise à jour : aucune manipulation à la main",
                ["docs/img/captures/concepteur-preparation.png"], liens_chaine(etapes) + boutons_m,
                f"Première mission, acquérir et structurer. Un script de collecte lit les {d['n_sources']} jeux sur les "
                "services des producteurs. À la réception, je vérifie la licence et je compte les géométries "
                "invalides, vides ou en double. Je reprojette en Lambert-93 et je garde ce qui touche Montreuil et sa "
                "bande de 500 mètres. Le chargement passe par une zone de transit, puis la structuration : schémas, "
                "domaines de valeurs, contraintes. Pour une couche isolée, le même traitement existe en modèle "
                "graphique QGIS, l'équivalent de ModelBuilder. Chaque rangée ouvre son script.", 40)
    chaine(s, etapes)
    panneau_capture(s, DOCS / "img" / "captures" / "concepteur-preparation.png", lien_modeles,
                    [("Une couche reçue hors de la chaîne ? ", {"gras": True, "couleur": ENCRE}),
                     ("Le même traitement en modèle graphique QGIS, l'équivalent de ModelBuilder : reprojeter, "
                      "réparer, extraire sur l'emprise, dédoublonner, noter la source et la date.", {})],
                    boutons_m, nom="Capture du modèle de préparation d'une couche")
    pied(s, 4, TOTAL, "Chaque rangée ouvre son script sur GitHub · modèle QGIS 3.34 construit par script")

    # 5 ---------------------------------------------------------------- mission 1 : le résultat
    lo, odbl = d["licences"]["LO"], d["licences"]["ODbL"]
    liens = [("Couches et sources", u("couches/")), ("Dictionnaire", u("donnees/dictionnaire.html")),
             ("Licences des données", gh("LICENCES-DONNEES.md"))]
    s = mission("Mission 1 · Le résultat", f"La base sig_M : {d['n_sources']} jeux ouverts, tous sourcés",
                "Une base PostGIS en Lambert-93, organisée par thème ; chaque jeu garde producteur, licence et date",
                ["docs/img/mcd_sig_M.png"], liens,
                f"Le résultat, c'est la base sig_M : {d['n_sources']} jeux ouverts, d'une vingtaine de producteurs, "
                "l'IGN, l'INSEE, l'ONISR, Île-de-France Mobilités, la Ville, OpenStreetMap. Elle suit la logique "
                f"d'une géodatabase d'entreprise : des schémas par thème et {q['domaines']} domaines de valeurs qui "
                "refusent une saisie hors liste. Le modèle conceptuel est généré depuis la base elle-même.", 25)
    image(s, DOCS / "img" / "mcd_sig_M.png", MARGE, 1.9, w=7.6, h=4.8, lien=u("donnees/dictionnaire.html"),
          nom="Modèle conceptuel de données")
    x0 = 8.55
    for k, (val, lib) in enumerate([(f"{d['n_sources']} jeux", "chacun avec licence, date et nombre d'objets"),
                                    (f"{lo} + {odbl}", "Licence Ouverte 2.0 · ODbL (OSM, APUR, Vélib')"),
                                    ("9 schémas", "par thème ou par usage, hors zone de transit"),
                                    (f"{q['domaines']} domaines", "de valeurs : une saisie hors liste est refusée")]):
        stat(s, x0, 1.95 + k * 0.8, 4.2, val, lib, taille=26, h=0.76)
    boutons_empiles(s, x0, liens, bas=6.32)
    pied(s, 5, TOTAL, "Source : catalogue des sources (data/catalogue_sources.csv) · PostgreSQL 15 / PostGIS 3.5 · "
         "modèle généré depuis la base")

    # 6 ---------------------------------------------------------------- mission 2 : les traitements
    etapes = [
        {"nom": "Refuser à la saisie",
         "quoi": "Géométrie valide et non vide ; valeur hors de son domaine refusé",
         "outil": "Contraintes, clés étrangères", "arcgis": "Domaines attributaires", "lien": gh_dossier("db/ddl")},
        {"nom": f"{q['controles']} contrôles à chaque chargement",
         "quoi": "Géométrie, topologie, doublons, complétude, cohérence ; seuil et sévérité",
         "outil": "SQL PostGIS, Python", "arcgis": "Data Reviewer, topologie",
         "lien": gh("scripts/03_qualite/controles.py")},
        {"nom": "Localiser les anomalies",
         "quoi": "Rapport HTML ; chaque anomalie avec sa table, son objet, ses coordonnées",
         "outil": "Python, CSV pour QGIS", "arcgis": "Reviewer Results", "lien": gh("scripts/03_qualite/rapport.py")},
        {"nom": "Recalculer les chiffres",
         "quoi": f"{total} chiffres publiés recalculés par un second script, sans réutiliser le SQL",
         "outil": "pandas, NetworkX, SciPy", "arcgis": "ArcPy, notebook",
         "lien": gh("scripts/04_analyses/10_verification.py")},
        {"nom": "Générer la documentation",
         "quoi": f"Dictionnaire et {q['fiches']} fiches ISO 19139 lus dans le catalogue de la base",
         "outil": "Python, catalogue PostgreSQL", "arcgis": "Éditeur de métadonnées",
         "lien": gh("scripts/02_etl/metadonnees.py")},
    ]
    boutons_m = [("Rapport qualité", u("qualite/rapport_qualite.html")),
                 ("Procédure de contrôle", u("procedures/02_controle_qualite.html"))]
    assert q["en_echec"] == ["COH_03"], q["en_echec"]  # l'explication ci-dessous vise ce contrôle
    s = mission("Mission 2 · Garantir la qualité, documenter · Les traitements",
                "Contrôler à chaque étape, documenter sans effort",
                "La base refuse une partie des erreurs, les contrôles trouvent le reste, un second script vérifie "
                "les chiffres", [], liens_chaine(etapes) + boutons_m,
                "Deuxième mission, la qualité. Le premier contrôle, c'est la base elle-même : une géométrie invalide "
                f"ou une valeur hors liste est refusée. Ensuite, {q['controles']} contrôles tournent à chaque "
                "chargement, chacun avec un seuil et une sévérité, et chaque anomalie est localisée. Les chiffres "
                "publiés sont recalculés par un second script, écrit sans reprendre le SQL. Enfin, le dictionnaire "
                "et les fiches de métadonnées sont générés depuis la base. Le seul échec est expliqué : des "
                "identifiants de l'IGN qui changent d'une édition à l'autre.", 40)
    chaine(s, etapes)
    xs, ws = PANNEAU_X, PANNEAU_W
    texte(s, xs, 1.9, ws, 0.4, [[(f"Dernière exécution, le {q['date']}", {"gras": True})]], taille=15,
          nom="Titre des statuts")
    statuts = [(VERT, BLANC, q["conformes"], "conformes"),
               (ORANGE, ENCRE, q["alertes"], "alertes : contrôles mineurs au-delà de leur seuil"),
               (ROUGE, BLANC, q["echecs"], "échec, expliqué : les places de stationnement payant pointent des "
                                           "tronçons IGN qui ont changé d'identifiant (COH_03)"),
               (BLEU_INFO, BLANC, q["infos"], "pour information : indicateurs de suivi, sans seuil")]
    for k, (couleur, encre, n, libelle) in enumerate(statuts):
        yk = 2.42 + k * 0.72
        puce = forme(s, MSO_SHAPE.ROUNDED_RECTANGLE, xs, yk, 0.78, 0.46, couleur, nom=f"Statut – {libelle[:20]}",
                     rayon=0.3)
        tf = puce.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0)
        remplir(tf, [[(str(n), {"gras": True})]], taille=18, couleur=encre, align=PP_ALIGN.CENTER,
                ancre=MSO_ANCHOR.MIDDLE)
        texte(s, xs + 0.95, yk - 0.06, ws - 0.95, 0.68, [libelle], taille=12.5, couleur=ENCRE, ancre=MSO_ANCHOR.MIDDLE)
    texte(s, xs, 5.3, ws, 0.4, [f"{nombre(q['anomalies'], 0)} anomalies listées objet par objet, à ouvrir dans "
                                  "QGIS"], taille=12.5, couleur=ENCRE2, nom="Anomalies")
    boutons_empiles(s, xs, boutons_m)
    pied(s, 6, TOTAL, "Rapport qualité du " + q["date"] + " (docs/qualite/) · chaque rangée ouvre son script sur GitHub")

    # 7 ---------------------------------------------------------------- mission 2 : le résultat
    capt = DOCS / "img" / "captures"
    items = [
        {"image": capt / "rapport-qualite.jpg", "titre": "Rapport de contrôle qualité",
         "valeur": f"{q['controles']} contrôles", "texte": f"{q['conformes']} conformes, {q['alertes']} alertes, "
         f"{q['echecs']} échec expliqué, {q['infos']} pour information",
         "bouton": "Ouvrir le rapport", "lien": u("qualite/rapport_qualite.html")},
        {"image": capt / "dictionnaire.jpg", "titre": "Dictionnaire de données",
         "valeur": f"{nombre(q['colonnes'], 0)} colonnes", "texte": f"{q['tables']} tables métier, {q['domaines']} "
         f"domaines de valeurs, {q['resultats']} résultats d'analyse et vues",
         "bouton": "Ouvrir le dictionnaire", "lien": u("donnees/dictionnaire.html")},
        {"image": capt / "metadonnees.jpg", "titre": "Catalogue de métadonnées",
         "valeur": f"{q['fiches']} fiches", "texte": "ISO 19115 / 19139, profil INSPIRE, lisibles dans GeoNetwork "
         "et dans QGIS", "bouton": "Ouvrir le catalogue", "lien": u("metadonnees/")},
    ]
    s = mission("Mission 2 · Le résultat", "Rapport qualité, dictionnaire, métadonnées",
                "Régénérés à chaque chargement : la documentation n'est jamais en retard sur la base",
                [f"docs/img/captures/{it['image'].name}" for it in items], [(it["bouton"], it["lien"]) for it in items],
                "Le résultat : un rapport qualité, avec le statut de chaque contrôle et la liste des anomalies ; un "
                "dictionnaire de toutes les tables et colonnes ; un catalogue de "
                f"{q['fiches']} fiches de métadonnées au format ISO, lisibles dans GeoNetwork ou dans QGIS. Tous les "
                "trois sont régénérés à chaque chargement.", 25)
    trois_colonnes(s, items)
    pied(s, 7, TOTAL, "Pages générées par la chaîne ETL (scripts/02_etl, scripts/03_qualite) · captures du site")

    # 8 ---------------------------------------------------------------- mission 3 : les traitements (fictif)
    vo = lambda cle: v("voirie", cle)  # noqa: E731
    sql_voirie = gh("scripts/04_analyses/03_voirie_priorisation.sql")
    etapes = [
        {"nom": "Assembler le patrimoine",
         "quoi": f"Tronçons de la Ville (APUR) : {nombre(vo('lineaire_total_km'))} km, rattachés aux quartiers",
         "outil": "SQL PostGIS", "arcgis": "Spatial Join, Near", "lien": sql_voirie},
        {"nom": "Simuler l'état (fictif)",
         "quoi": "État de 1 à 5 et travaux tirés au sort (graine fixe) : aucune donnée ouverte",
         "outil": "Python, NumPy", "arcgis": "Calculate Field",
         "lien": gh("scripts/04_analyses/02_simulation_voirie_fictif.py")},
        {"nom": "Mesurer les enjeux",
         "quoi": "Hiérarchie, école à 100 m, arrêt ou gare, aménagement cyclable, accidents",
         "outil": "SQL PostGIS : ST_DWithin", "arcgis": "Select Layer By Location", "lien": sql_voirie},
        {"nom": "Classer : état × enjeu",
         "quoi": "P1 urgente si état ≥ 4 et enjeu ≥ 0,5 ; puis P2 à programmer, P3 à surveiller",
         "outil": "SQL", "arcgis": "Calculate Field (expression)", "lien": sql_voirie},
        {"nom": "Ordonner et synthétiser",
         "quoi": "Score 0-100 pour ordonner les travaux d'une classe ; bilan par quartier",
         "outil": "SQL, QGIS", "arcgis": "Summary Statistics", "lien": sql_voirie},
    ]
    poids = poids_voirie()
    boutons_m = [("Script de priorisation", sql_voirie)]
    s = mission("Mission 3 · Suivre le patrimoine de voirie · Les traitements", "Classer les tronçons à traiter",
                "La méthode est réelle ; l'état des chaussées, absent des données ouvertes, est simulé et signalé",
                ["graphique natif : poids des enjeux (scripts/04_analyses/03_voirie_priorisation.sql)"],
                liens_chaine(etapes) + boutons_m,
                "Troisième mission, le suivi du patrimoine de voirie. J'assemble d'abord les tronçons de la Ville. "
                "Aucune donnée ouverte ne décrit l'état des chaussées : je l'ai donc simulé, avec une graine fixe, et "
                "c'est étiqueté partout. Ensuite, les enjeux sont réels : hiérarchie de la voie, écoles, transports, "
                "vélo, accidents, avec les poids que vous voyez à droite. Le classement croise l'état et l'enjeu, et "
                "un score ordonne les travaux. Avec un vrai relevé, seule l'étape 2 change. Très bon, bon, moyen, "
                "dégradé, très dégradé.", 40)
    chaine(s, etapes)
    bandeau_fictif(s, xs, 1.9, w=ws)
    texte(s, xs, 2.5, ws, 0.35, [[("Poids de chaque enjeu (données réelles)", {"gras": True})]], taille=14,
          nom="Titre du graphique")
    cd = CategoryChartData()
    cd.categories = [n for n, _ in poids]
    cd.add_series("Poids dans l'enjeu (%)", [p for _, p in poids])
    gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(xs), Inches(2.85), Inches(ws), Inches(2.35), cd)
    gf.name = "Graphique des poids des enjeux"
    ch = gf.chart
    ch.has_legend, ch.has_title = False, False
    ch.font.name, ch.font.size = POLICE, Pt(12)
    ch.font.color.rgb = ENCRE
    pl = ch.plots[0]
    pl.gap_width = 45
    pl.has_data_labels = True
    pl.data_labels.font.size, pl.data_labels.font.bold = Pt(12), True
    pl.data_labels.font.color.rgb = ENCRE
    pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    pl.data_labels.number_format, pl.data_labels.number_format_is_linked = '0"\u00a0%"', False
    pl.series[0].format.fill.solid()
    pl.series[0].format.fill.fore_color.rgb = ACCENT
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    ch.value_axis.minimum_scale, ch.value_axis.maximum_scale = 0, max(p for _, p in poids) * 1.3
    ca = ch.category_axis
    ca.reverse_order = True
    ca.has_major_gridlines = False
    ca.format.line.fill.background()
    ca.tick_labels.font.size = Pt(12)
    ca.tick_labels.font.color.rgb = ENCRE2
    texte(s, xs, 5.28, ws, 0.5, [[("Score : ", {"gras": True, "couleur": ENCRE}),
                                    ("60 % état (simulé) + 40 % enjeu (réel)", {})]], taille=12.5, couleur=ENCRE2,
          nom="Formule du score")
    boutons_empiles(s, xs, boutons_m)
    pied(s, 8, TOTAL, f"{FICTIF} : état, travaux · enjeux réels : IGN, ONISR, IDFM, Éducation (LO 2.0), "
         "Geovelo / OSM (ODbL)")

    # 9 ---------------------------------------------------------------- mission 3 : le résultat (fictif)
    def resultat_carte(numero, sur, titre, message, carte_png, stats, liens, sources, notes, duree, fictif=False):
        s = mission(sur, titre, message, [f"docs/cartes-imprimees/{carte_png}"], liens, notes, duree)
        image(s, DOCS / "cartes-imprimees" / carte_png, MARGE, 1.9, w=7.45, h=4.85,
              lien=dict(liens).get("Carte A4 (PDF)"), nom=f"Carte de la diapositive {numero}")
        x0, y = 8.45, 1.9
        if fictif:
            bandeau_fictif(s, x0, y)
            y += 0.62
        # boutons groupés par rangée tant qu'ils tiennent jusqu'à la marge droite : les chiffres gardent leur place
        rangees, xr = [[]], 0.0
        for lien in liens:
            w = largeur_bouton(lien[0])
            if rangees[-1] and xr + w > L - MARGE - x0:
                rangees.append([])
                xr = 0.0
            rangees[-1].append(lien)
            xr += w + 0.1
        yb = 6.31 - 0.56 * (len(rangees) - 1)
        pas = min(1.2, (yb - 0.12 - y) / len(stats))
        for val, lib, est_fictif in stats:
            stat(s, x0, y, 4.3, val, lib, taille=26, h=pas - 0.05, fictif=est_fictif)
            y += pas
        for k, rangee in enumerate(rangees):
            boutons(s, x0, yb + 0.56 * k, rangee, ecart=0.1)
        pied(s, numero, TOTAL, sources)

    resultat_carte(
        9, "Mission 3 · Le résultat", "Où intervenir en priorité ?",
        "Une carte des priorités par tronçon, une programmation, et un relevé terrain pour mettre l'état à jour",
        "voirie_priorites_DONNEES_FICTIVES.png",
        [(f"{nombre(vo('lineaire_total_km'))} km", "de voies analysées, dont "
          f"{nombre(vo('lineaire_departemental_km'))} km départementales, classées à part (gérées par le Département)",
          False),
         (f"{vo('p1_troncons')} tronçons", f"en priorité 1, soit {nombre(vo('p1_km'))} km", True),
         (f"{nombre(vo('cout_programme_2027_meur'), 2)} M€", "de travaux programmés en 2027", True)],
        [("Carte A4 (PDF)", u("cartes-imprimees/voirie_priorites_DONNEES_FICTIVES.pdf")),
         ("Relevé terrain QField", u("methode/"))],
        "Sources : tronçons de voie Ville de Montreuil / APUR (LO 2.0) ; fond IGN BD TOPO 2026 (LO 2.0) · état, "
        "interventions et coûts SIMULÉS",
        f"Le résultat : une carte des priorités. {vo('p1_troncons')} tronçons ressortent en priorité 1, avec une "
        "programmation 2027, simulée elle aussi. Pour alimenter un vrai inventaire, j'ai préparé un relevé terrain "
        "QField, l'équivalent de Field Maps : formulaire, listes de valeurs et 19 contrôles. C'est la brique qui "
        "remplacerait la simulation.", 25, fictif=True)

    # 10 ---------------------------------------------------------------- mission 4 : les traitements
    gen = lambda cle: v("general", cle)  # noqa: E731
    cv = json.loads((DOCS / "analyses" / "contre_validation_desserte.json").read_text(encoding="utf-8"))["resultats"]
    accord = nombre(cv["controle_2_meme_regle"]["accord_batiments_pct"], 2)
    etapes = [
        {"nom": "Placer la population",
         "quoi": f"{nombre(gen('population_estimee'), 0)} habitants répartis sur "
                 f"{nombre(gen('batiments_habitation'), 0)} bâtiments, au prorata du plancher",
         "outil": "SQL PostGIS", "arcgis": "Polygone de répartition",
         "lien": gh("scripts/04_analyses/01_population_batiment.sql")},
        {"nom": "Construire le réseau",
         "quoi": "Graphe piéton OSM et routier BD TOPO : arcs, nœuds, longueurs",
         "outil": "osmnx, PostGIS", "arcgis": "Network Dataset", "lien": gh("db/etl/04_mobilite.sql")},
        {"nom": "Calculer les distances à pied",
         "quoi": "Le long des rues : 300 m des espaces verts, 500 m des équipements sportifs",
         "outil": "pgRouting", "arcgis": "Network Analyst : Service Area",
         "lien": gh("scripts/04_analyses/05_espaces_verts.sql")},
        {"nom": "Repérer les manques",
         "quoi": "Chaînons cyclables manquants ; zones de 3 accidents ou plus à 50 m",
         "outil": "pgRouting, DBSCAN", "arcgis": "Route, Density-based Clustering",
         "lien": gh("scripts/04_analyses/04_velo.sql")},
        {"nom": "Croiser et vérifier",
         "quoi": "Par IRIS avec les revenus Filosofi ; distances recalculées par NetworkX",
         "outil": "SciPy, NetworkX", "arcgis": "Spatial Join, ArcPy",
         "lien": gh("scripts/04_analyses/10_verification.py")},
    ]
    boutons_m = [("Modèles QGIS", lien_modeles), ("Analyses sur GitHub", gh_dossier("scripts/04_analyses"))]
    s = mission("Mission 4 · Outiller la décision · Les traitements", "Mesurer l'accès réel, à pied et à vélo",
                "Des distances le long des rues, pas à vol d'oiseau, croisées avec la population et les revenus",
                ["docs/img/captures/concepteur-desserte.png"], liens_chaine(etapes) + boutons_m,
                "Quatrième mission, l'aide à la décision. Je place d'abord la population dans les bâtiments "
                "d'habitation. Je construis ensuite le réseau piéton, puis je calcule les distances le long des rues "
                "avec pgRouting, l'équivalent de Network Analyst. Sur le graphe routier de la BD TOPO, je trace les "
                "chaînons cyclables manquants, et un regroupement repère les zones d'accidents. Enfin, je croise avec les revenus et je "
                "recalcule les distances avec un autre outil. Le calcul du sport existe aussi en modèle graphique "
                f"QGIS : {accord} % d'accord avec pgRouting.", 40)
    chaine(s, etapes)
    panneau_capture(s, DOCS / "img" / "captures" / "concepteur-desserte.png", lien_modeles,
                    [("Un outil que l'on relance : ", {"gras": True, "couleur": ENCRE}),
                     ("le calcul du sport en modèle graphique QGIS, l'équivalent de ModelBuilder. Quatre étapes, "
                      f"{accord} % d'accord avec pgRouting à règle identique.", {})],
                    boutons_m, nom="Capture du modèle de desserte à pied")
    pied(s, 10, TOTAL, "Réseau OpenStreetMap (ODbL), BD TOPO, population INSEE (LO 2.0) · chaque rangée ouvre son "
         "script sur GitHub")

    # 11 ---------------------------------------------------------------- mission 4 : les résultats
    ve, ev, sp = (lambda c: v("velo", c)), (lambda c: v("espaces_verts", c)), (lambda c: v("sport", c))
    extreme = lambda cle: re.search(r"\(([\d.]+) %", d["cc"]["sport"][cle]["libelle"]).group(1)  # noqa: E731
    rho = sp("spearman_pauvrete_acces")
    items = [
        {"image": DOCS / "cartes-imprimees" / "velo_amenagements_chainons.png",
         "lien_image": u("cartes-imprimees/velo_amenagements_chainons.pdf"),
         "titre": "Vélo : où le réseau est coupé", "valeur": f"{ve('chainons_manquants')} chaînons",
         "texte": f"manquants ({nombre(ve('chainons_longueur_m') / 1000)} km), dans Montreuil et à 500 m autour ; le "
                  f"plus grand réseau continu ne porte que {nombre(ve('part_plus_grand_reseau'), 0)} % du linéaire",
         "bouton": "Carte web vélo", "lien": u("cartes/velo/")},
        {"image": DOCS / "cartes-imprimees" / "espaces_verts_acces_a_pied.png",
         "lien_image": u("cartes-imprimees/espaces_verts_acces_a_pied.pdf"),
         "titre": "Espaces verts à 300 m à pied", "valeur": f"{nombre(ev('part_acces_300m'))} %",
         "texte": f"des habitants ont un espace vert public à 300 m à pied ; {nombre(ev('part_acces_1ha_300m'))} % "
                  "pour 1 ha ou plus, proche du repère OMS",
         "bouton": "Carte web fraîcheur", "lien": u("cartes/fraicheur/")},
        {"image": DOCS / "cartes-imprimees" / "sport_desserte_pauvrete.png",
         "lien_image": u("cartes-imprimees/sport_desserte_pauvrete.pdf"),
         "titre": "Sport en accès libre à 500 m", "valeur": f"{nombre(sp('part_6_17_acces_500m'))} %",
         "texte": f"des 6-17 ans ; de {nombre(float(extreme('quartier_desserte_min')), 0)} % à "
                  f"{nombre(float(extreme('quartier_desserte_max')), 0)} % selon le quartier",
         "bouton": "Tableau de bord", "lien": u("tableau-de-bord/")},
    ]
    s = mission("Mission 4 · Les résultats", "Trois diagnostics pour décider",
                "Continuité cyclable, accès aux espaces verts, sport en accès libre : chaque carte s'ouvre en grand",
                [f"docs/cartes-imprimees/{it['image'].name}" for it in items],
                [(it["bouton"], it["lien"]) for it in items] + [("Carte A4 – " + it["titre"], it["lien_image"])
                                                                 for it in items],
                f"Trois résultats. À vélo, autour de Montreuil, le réseau est morcelé : {ve('chainons_manquants')} "
                "chaînons manquants, et le plus grand réseau continu ne porte que "
                f"{nombre(ve('part_plus_grand_reseau'), 0)} % du linéaire. {nombre(ev('part_acces_300m'), 0)} % des "
                "habitants ont un espace vert public à 300 mètres à pied, mais seulement "
                f"{nombre(ev('part_acces_1ha_300m'))} % pour un espace d'au moins un hectare, proche du repère de "
                "l'OMS Europe. La moitié des 6-17 ans a un équipement sportif libre à 500 mètres, avec de forts écarts entre "
                "quartiers ; les IRIS les plus pauvres sont plutôt mieux desservis : corrélation de rang de "
                f"{nombre(rho['rho'], 2)} sur {rho['n']} IRIS. Clic sur « Carte web vélo » pour la démonstration.", 45)
    trois_colonnes(s, items)
    # repère OMS Europe : Annerstedt van den Bosch et al., Scand. J. Public Health, 2016 (0,5 à 1 ha, 300 m à vol d'oiseau)
    pied(s, 11, TOTAL, "Geovelo / OSM (ODbL) ; IGN, L'Institut Paris Region, INSEE, Data ES, ANCT (LO 2.0) · OMS "
         "Europe : 0,5 à 1 ha à 300 m à vol d'oiseau")

    # 12 ---------------------------------------------------------------- mission 4 : proposition
    # « 7 sur 10 » : lecture manuelle du Plan vélo 2023-2026 de la Ville (procédure et liste dans JOURNAL.md, 05/12/2026)
    plan_velo_axes = "7 sur 10"
    # robustesse : candidats mis en avant (cinq par famille) qui restent dans les 5 premiers avec les quatre jeux de poids
    stables = ve("candidats_axes_stables") + ve("candidats_chainons_stables")
    mis_en_avant = sum(len(liste) for liste in ve("candidats_top5").values())
    resultat_carte(
        12, "Mission 4 · Proposition", "Quels tronçons cyclables aménager ensuite ?",
        "Deux listes classées sur six critères explicites : une aide à la décision, à valider sur le terrain",
        "velo_troncons_candidats.png",
        [(f"{ve('candidats_axes')} axes", f"sans aménagement cyclable ({nombre(ve('candidats_axes_m') / 1000)} km), "
          f"dont {ve('candidats_axes_departement')} sur route départementale", False),
         (f"{ve('candidats_chainons')} tronçons", "pour combler les chaînons manquants qui touchent Montreuil, regroupés "
          f"par rue ({nombre(ve('candidats_chainons_m') / 1000)} km)", False),
         (f"{stables} sur {mis_en_avant}", "des tronçons mis en avant (A1 à A5, C1 à C5) restent dans les 5 premiers "
          "avec les quatre jeux de poids", False),
         (plan_velo_axes, "des 10 premiers axes déjà cités dans le Plan vélo 2023-2026 de la Ville", False)],
        [("Carte A4 (PDF)", u("cartes-imprimees/velo_troncons_candidats.pdf")),
         ("Carte web", u("cartes/velo/")),
         ("Script du classement", gh("scripts/04_analyses/04_velo_candidats.sql"))],
        "Geovelo / OSM (ODbL) ; IGN, ONISR, INSEE, IDFM, ANCT, Éducation nationale, Région (LO 2.0) · Plan vélo "
        "2023-2026 : lecture manuelle",
        "Pour proposer aux élus, je classe séparément deux familles : "
        f"{ve('candidats_axes')} axes sans aménagement, et {ve('candidats_chainons')} tronçons qui regroupent par rue "
        "les chaînons manquants de Montreuil. Six critères, d'abord la continuité et les accidents. Avec trois autres "
        f"jeux de poids, {stables} des {mis_en_avant} tronçons mis en avant restent dans les cinq premiers. Sept des "
        f"dix premiers axes sont déjà au Plan vélo de la Ville ; {ve('candidats_axes_departement')} axes sont "
        "départementaux, la décision se partage donc avec le Département. C'est une aide à la décision, à valider "
        "sur le terrain ; chaque tronçon a sa fiche sur la carte web.", 35)

    # 13 ---------------------------------------------------------------- mission 5 : les traitements
    rendus = lambda f: gh("scripts/05_rendus/" + f)  # noqa: E731
    etapes = [
        {"nom": "Préparer les couches",
         "quoi": "Chaussées, noms de voies : ordre fixé, mêmes cartes à chaque relance",
         "outil": "SQL PostGIS", "arcgis": "Dissolve, Buffer", "lien": rendus("01_couches_carto.sql")},
        {"nom": "Mettre en page dans QGIS",
         "quoi": "Styles, 2 modèles A4, 5 cartes et un atlas des 14 quartiers, exportés en PDF",
         "outil": "PyQGIS, mises en page", "arcgis": "ArcGIS Pro : Layout, Map Series",
         "lien": rendus("03_cartes_qgis.py")},
        {"nom": "Finir le graphisme",
         "quoi": "Pastilles et encadré de lecture ajoutée au SVG ; export PDF et PNG",
         "outil": "Inkscape, par script", "arcgis": "Illustrator", "lien": rendus("04_finition.py")},
        {"nom": "Publier pour le web",
         "quoi": "GeoJSON en WGS84 avec source et licence ; indicateurs en JSON",
         "outil": "GeoPandas, MapLibre, ECharts", "arcgis": "Couches hébergées, Dashboards",
         "lien": rendus("02_export_web.py")},
        {"nom": "Tester avant de publier",
         "quoi": "Liens, chiffres cités dans le récit, pages en bureau et en mobile",
         "outil": "Python, Playwright", "arcgis": "vérification à la main", "lien": rendus("11_tester_portail.py")},
    ]
    boutons_m = [("Rendus sur GitHub", gh_dossier("scripts/05_rendus")),
                 ("Atlas des quartiers (PDF)", u("cartes-imprimees/atlas_quartiers_velo_accidents.pdf"))]
    s = mission("Mission 5 · Cartes, web maps, tableaux de bord · Les traitements",
                "De la base aux cartes et au tableau de bord",
                "Tout est régénéré par script : une mise à jour des données refait toutes les cartes", [],
                liens_chaine(etapes) + boutons_m,
                "Cinquième mission, les rendus. Les couches d'habillage sont calculées dans un ordre fixé, pour que "
                "les cartes soient identiques à chaque relance. QGIS fait la mise en page : deux modèles A4, cinq "
                "cartes et un atlas des quatorze quartiers. La finition se fait dans Inkscape, par script : c'est mon "
                "équivalent d'Illustrator. Pour le web, j'exporte en WGS84 avec la source et la licence. Avant de "
                "publier, un script teste les liens, les chiffres du récit et l'affichage sur mobile.", 40)
    chaine(s, etapes)
    for k, (val, lib) in enumerate([("5 + 1", "cartes A4 et un atlas des 14 quartiers, en PDF vectoriel"),
                                    ("4", "rendus web : 2 cartes, un tableau de bord, un récit"),
                                    ("7 à 8 min", "pour tout régénérer, mesuré lors de la répétition du 01/12/2026")]):
        stat(s, xs, 1.95 + k * 1.1, ws, val, lib, taille=30, h=1.05)
    boutons_empiles(s, xs, boutons_m)
    pied(s, 13, TOTAL, "QGIS 3.34, Inkscape 1.x, MapLibre GL, ECharts · chaque rangée ouvre son script sur GitHub")

    # 14 ---------------------------------------------------------------- mission 5 : les résultats
    items = [
        {"image": capt / "tableau-de-bord.jpg", "titre": "Tableau de bord des 14 quartiers",
         "texte": "Équivalent d'ArcGIS Dashboards : chiffres, carte, graphiques et tableaux liés ; export CSV",
         "bouton": "Ouvrir le tableau de bord", "lien": u("tableau-de-bord/")},
        {"image": capt / "carte-velo.jpg", "titre": "Carte web « Le vélo à Montreuil »",
         "texte": "Équivalent d'une application web ArcGIS : recherche d'adresse, couches, mesure, export PNG légendé",
         "bouton": "Ouvrir la carte web", "lien": u("cartes/velo/")},
        {"image": capt / "recit-chapitre.jpg", "titre": "Récit « Montreuil à hauteur de piéton »",
         "texte": "Équivalent d'une StoryMap : 9 étapes, la carte suit la lecture, 45 chiffres vérifiés",
         "bouton": "Ouvrir le récit", "lien": u("recit/")},
    ]
    s = mission("Mission 5 · Les résultats", "Un tableau de bord, une carte web, un récit",
                "Pour les agents, les élus et le public, sur les fonds de l'IGN, sans licence logicielle",
                [f"docs/img/captures/{it['image'].name}" for it in items], [(it["bouton"], it["lien"]) for it in items],
                "Les résultats en ligne. Un tableau de bord par quartier, l'équivalent d'ArcGIS Dashboards : on "
                "choisit un quartier, tout se met à jour, et le tableau s'exporte. Une carte web avec les tronçons "
                "candidats, la recherche d'adresse et l'export d'image. Et un récit en neuf étapes, l'équivalent d'une StoryMap, dont les "
                "chiffres sont vérifiés automatiquement. Je peux en ouvrir un en direct.", 30)
    trois_colonnes(s, items)
    pied(s, 14, TOTAL, "Fonds Plan IGN v2 et photographies aériennes © IGN (LO 2.0) · indicateurs INSEE, L'Institut "
         "Paris Region, ONISR, Data ES, OSM")

    # 15 ---------------------------------------------------------------- mission 6 : gouverner et accompagner
    collecte = lambda f: gh("scripts/01_collecte/" + f)  # noqa: E731
    etapes = [
        {"nom": "Repérer la nouvelle version",
         "quoi": f"Veille sur les {d['n_sources']} sources, licence vérifiée, photo de l'état actuel",
         "outil": "veille.py", "second": ("Mesuré", "5 s · 8 nouvelles versions"),
         "lien": collecte("veille.py")},
        {"nom": "Collecter et intégrer",
         "quoi": "Collecte, puis chaîne ETL : transit, transformation, documentation",
         "outil": "collecter.py, etl.py", "second": ("Mesuré", "77 s · 0 erreur"),
         "lien": gh("scripts/02_etl/etl.py")},
        {"nom": "Contrôler et comparer",
         "quoi": f"{q['controles']} contrôles, puis écarts avec la photo : effectifs et chiffres clés",
         "outil": "ecarts_mise_a_jour.py", "second": ("Mesuré", "48 s · 0 écart"),
         "lien": gh("scripts/03_qualite/ecarts_mise_a_jour.py")},
        {"nom": "Régénérer les rendus",
         "quoi": "Cartes, pages web, tableau de bord, modèle QGIS, projet QField",
         "outil": "QGIS, Inkscape, Python", "second": ("Mesuré", "7 à 8 min · 0 erreur"),
         "lien": gh_dossier("scripts/05_rendus")},
        {"nom": "Vérifier et publier",
         "quoi": "Tests du site en bureau et en mobile ; publication, trace au journal",
         "outil": "11_tester_portail.py", "second": ("Mesuré", "87 s · 0 échec"),
         "lien": rendus("11_tester_portail.py")},
    ]
    blocs = [
        ("Gouvernance", [("5 règles, rôles et matrice RACI, calendrier de mise à jour par famille de sources", {})],
         u("procedures/03_gouvernance.html"), "Fiche de gouvernance"),
        ("Open data", [(f"Accidents piétons et cyclistes : {v('velo', 'accidents_mode_actif')} objets, CSV et GeoJSON, "
                        "sans donnée personnelle", {})], u("opendata/"), "Jeu open data"),
        ("Accompagnement", [("Guide utilisateur de 4 pages, dont deux relevés QField ; procédures pas à pas", {})],
         u("guide/guide_utilisateur.pdf"), "Guide (PDF)"),
    ]
    s = mission("Mission 6 · Gouverner et accompagner", "Une mise à jour que d'autres peuvent rejouer",
                "Une procédure écrite pas à pas et chronométrée ; des règles disent qui fait quoi, et à quel rythme",
                [], [("Procédure de mise à jour", u("procedures/01_mise_a_jour_couche.html"))]
                + liens_chaine(etapes) + [(b[3], b[2]) for b in blocs],
                "Dernière mission : gouverner et accompagner. La mise à jour d'une couche est écrite pas à pas, en "
                "neuf étapes que je regroupe ici en cinq. Je l'ai rejouée le 1er décembre : vous voyez les durées "
                "mesurées. Une fiche de gouvernance dit qui produit, qui valide et à quel rythme chaque source est "
                "rafraîchie. Le jeu open data ne contient aucune donnée personnelle. Et pour les collègues, un guide "
                "de quatre pages : les cartes, le tableau de bord et deux relevés de terrain avec QField.", 35)
    chaine(s, etapes)
    for i, (titre, corps, lien, libelle) in enumerate(blocs):
        carte_cliquable(s, xs, 1.9 + i * 1.6, ws, 1.48, i + 1, titre, corps, lien, libelle_lien=libelle,
                        taille_corps=12)
    pied(s, 15, TOTAL, "Durées : répétition de la procédure 01 le 01/12/2026 · procédures, gouvernance et guide : "
         "dossier procedures/ et site")

    # 16 ---------------------------------------------------------------- ArcGIS ↔ open source
    lien_eq = u("procedures/04_equivalences_arcgis.html")
    lignes = [("Besoin", "Dans ArcGIS", "Dans ce portfolio"),
              ("Cartes, mises en page, séries", "ArcGIS Pro", "QGIS 3.34 : modèles A4, atlas"),
              ("Finition graphique", "Illustrator", "Inkscape, finition scriptée ou dans le logiciel"),
              ("Chaînes de traitement", "ModelBuilder, ArcPy", "Modeleur graphique QGIS, Python"),
              ("Base, domaines de valeurs", "Géodatabase d'entreprise", "PostgreSQL / PostGIS"),
              ("Contrôle qualité", "Data Reviewer", "25 contrôles SQL et rapport"),
              ("Analyse de réseau", "Network Analyst", "pgRouting"),
              ("Tableau de bord", "ArcGIS Dashboards", "Page web et ECharts"),
              ("Récit cartographique", "StoryMaps", "Récit HTML et MapLibre"),
              ("Relevé terrain", "Field Maps, Survey123", "QField")]
    s = nouvelle("ArcGIS et open source : la même démarche",
                 "La Ville travaille sous ArcGIS : chaque brique du portfolio a son équivalent direct",
                 ["tableau natif (procedures/04_equivalences_arcgis.md)"], [("Tableau complet des équivalences", lien_eq)],
                 "La Ville travaille sous ArcGIS. Vous l'avez vu à chaque étape : chaque brique de ce portfolio a "
                 "son équivalent direct. Ce tableau les rassemble. La démarche est la même et se transpose dans ArcGIS "
                 "Pro, Online et Dashboards ; la fiche complète liste aussi les écarts à connaître.", 25)
    fond(s, BLANC)
    entete(s, "ArcGIS et open source : la même démarche",
           "La Ville travaille sous ArcGIS : chaque brique du portfolio a son équivalent direct")
    tg = s.shapes.add_table(len(lignes), 3, Inches(MARGE), Inches(1.9), Inches(9.4), Inches(4.7))
    tg.name = "Tableau des équivalences"
    tab = tg.table
    for j, w in enumerate((3.2, 2.9, 3.3)):
        tab.columns[j].width = Inches(w)
    for i, ligne in enumerate(lignes):
        tab.rows[i].height = Inches(0.47)
        for j, val in enumerate(ligne):
            c = tab.cell(i, j)
            c.fill.solid()
            c.fill.fore_color.rgb = ENCRE if i == 0 else (PAGE if i % 2 == 0 else BLANC)
            c.margin_left = c.margin_right = Inches(0.12)
            c.margin_top = c.margin_bottom = Inches(0.04)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            remplir(c.text_frame, [[(val, {"gras": i == 0 or j == 0})]], taille=13,
                    couleur=BLANC if i == 0 else ENCRE)
    texte(s, 10.6, 2.3, 2.4, 1.0,
          [{"runs": [("Même méthode", {"gras": True})], "taille": 16, "apres": 4},
           {"runs": "modèle, domaines, contrôles, réseaux, publication : seuls les outils changent.", "taille": 13,
            "couleur": ENCRE2}])
    bouton(s, 10.35, 6.16, "Fiche complète", lien_eq, largeur=2.38)
    pied(s, 16, TOTAL, "Source : procédure 04 du portfolio (équivalences ArcGIS ↔ open source)")

    # 17 ---------------------------------------------------------------- trois premiers mois
    mois = [
        ("Mois 1", "Écouter et inventorier",
         ["Rencontrer le binôme, le service, la DSI et le SIG d'Est Ensemble",
          "Inventorier les couches, les usages et les demandes en attente",
          "Reprendre les conventions existantes (bddmontreuil.mon_<thème>)"]),
        ("Mois 2", "Structurer et fiabiliser",
         ["Modèle et domaines de valeurs de l'inventaire du patrimoine de voirie",
          "Contrôles qualité automatiques, fiches de métadonnées",
          "Une procédure de mise à jour écrite pour chaque couche"]),
        ("Mois 3", "Livrer et accompagner",
         ["Un premier tableau de bord de suivi de la voirie",
          "Un modèle de mise en page commun et des fenêtres d'information lisibles",
          "Une première formation des utilisateurs, avec un guide"]),
    ]
    s = nouvelle("Mes trois premiers mois : une proposition",
                 "Écouter d'abord, puis structurer, et livrer des outils utiles au service", [], [],
                 "Pour mes trois premiers mois, je propose d'abord d'écouter : rencontrer mon binôme, le service, la DSI "
                 "et le SIG d'Est Ensemble, et inventorier l'existant. Ensuite structurer : le modèle de l'inventaire de "
                 "voirie, des contrôles qualité automatiques, une procédure de mise à jour pour chaque couche. Enfin "
                 "livrer : un premier tableau de bord de suivi, un modèle de mise en page commun, et une première "
                 "formation. C'est une proposition, à ajuster à vos priorités.", 40)
    fond(s, BLANC)
    entete(s, "Mes trois premiers mois : une proposition",
           "Écouter d'abord, puis structurer, et livrer des outils utiles au service")
    cw = 3.85
    # frise : un trait d'une pastille à l'autre, dessiné avant elles (dessous), les titres sous les pastilles
    ligne = s.shapes.add_connector(1, Inches(MARGE + 0.3), Inches(2.25), Inches(MARGE + 2 * (cw + 0.275) + 0.3),
                                   Inches(2.25))
    ligne.line.color.rgb = BORDURE
    ligne.line.width = Pt(2.5)
    ligne.name = "Frise"
    for k, (m, titre, actions) in enumerate(mois):
        x = MARGE + k * (cw + 0.275)
        pastille(s, x, 1.95, k + 1, d=0.6, taille=18)
        texte(s, x, 2.72, cw, 0.7, [{"runs": [(m.upper(), {"gras": True})], "taille": 12, "couleur": ACCENT},
                                    {"runs": [(titre, {"gras": True})], "taille": 18}])
        forme(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 3.55, cw, 2.95, PAGE, nom=f"Actions {m}", rayon=0.05)
        texte(s, x + 0.28, 3.77, cw - 0.5, 2.6, [{"runs": a, "puce": True, "apres": 10} for a in actions],
              taille=14, couleur=ENCRE)
    pied(s, 17, TOTAL, "Proposition à ajuster aux priorités du service, en binôme")

    # 18 ---------------------------------------------------------------- merci
    liens = [("Portfolio en ligne", u()), ("Carte web vélo", u("cartes/velo/")), ("Tableau de bord", u("tableau-de-bord/")),
             ("Récit", u("recit/")), ("Guide utilisateur (PDF)", u("guide/guide_utilisateur.pdf")),
             ("Dépôt GitHub : code, procédures, journal", DEPOT)]
    s = nouvelle("Merci", "Tout reste en ligne : site, code, procédures et journal de bord", [], liens,
                 "Merci. Tout reste en ligne après l'entretien : le site, le code, les procédures et le journal de bord "
                 "qui retrace chaque décision. Je suis prêt pour vos questions, et je peux ouvrir n'importe quelle page en "
                 "direct.", 15)
    fond(s, ENCRE)
    texte(s, MARGE, 1.3, 6.0, 1.2, [[("Merci", {"gras": True})]], taille=54, couleur=BLANC, nom="Titre")
    texte(s, MARGE, 2.55, 5.6, 1.2, ["Tout reste en ligne : le site, le code, les procédures et le journal de bord "
                                     "qui retrace chaque décision."], taille=18, couleur=CLAIR_SUR_SOMBRE)
    texte(s, MARGE, 4.05, 5.6, 0.9, ["Vos questions sont les bienvenues : je peux ouvrir chaque page en direct."],
          taille=16, couleur=CLAIR_SUR_SOMBRE)
    y = 1.45
    for libelle, lien in liens:
        bouton(s, 7.3, y, libelle, lien, sombre=True, largeur=5.43, taille=14)
        y += 0.72
    pied(s, 18, TOTAL, f"données ouvertes citées avec leur licence · {SITE}", sombre=True)

    assert len(prs.slides) == TOTAL, len(prs.slides)
    for formes, cible in sauts:  # renvois de la diapositive 2 vers la mission
        for f in formes:
            f.click_action.target_slide = prs.slides[cible - 1]
    cp = prs.core_properties
    cp.title = "Un SIG au service de l'espace public – portfolio SIG Montreuil"
    cp.subject = "Candidature Chargé·e de projets SIG – " + MENTION
    cp.author = cp.last_modified_by = ""
    cp.keywords = "SIG; Montreuil; PostGIS; QGIS; ArcGIS; données ouvertes; démonstration"
    cp.comments = MENTION + ". Données ouvertes uniquement ; aucune donnée ni charte officielle."
    cp.language = "fr-FR"
    return prs, plan


# ------------------------------------------------------------------ plan écrit
def ecrire_plan(plan: list[dict], d: dict) -> Path:
    total = sum(p["duree"] for p in plan)
    lignes = ["# Plan de la présentation – portfolio SIG Montreuil", "",
              f"*{MENTION}. Généré par `presentation/construire_presentation.py` ; chiffres lus dans "
              f"`docs/analyses/chiffres_cles.json` (données du {d['date'][8:10]}/{d['date'][5:7]}/{d['date'][:4]}).*", "",
              f"{len(plan)} diapositives, environ {total // 60} min {total % 60:02d} s de parole, au format 16:9. Chaque "
              "diapositive porte des boutons cliquables qui ouvrent le site en ligne "
              f"(<{SITE}>) : la démonstration se fait en direct, sans quitter le diaporama.", "",
              "Fil : les six missions de l'offre → constats → pour chaque mission, une diapositive « traitements » "
              "(chaque étape avec son outil libre, son équivalent ArcGIS et son script) puis une diapositive "
              "« résultat » → équivalences ArcGIS → trois premiers mois.", "",
              "Visuels : uniquement nos rendus publiés dans `docs/` ; aucune capture des sites de la Ville ou d'Est "
              "Ensemble (elles restent dans `references/`, hors dépôt). Les données simulées portent la mention "
              f"« {FICTIF} » sur les diapositives 8 et 9.", ""]
    for i, p in enumerate(plan, 1):
        lignes += [f"## {i}. {p['titre']}", "", f"- **Message clé** : {p['message']}",
                   f"- **Durée** : environ {p['duree']} s"]
        if p["visuels"]:
            lignes.append("- **Visuel** : " + " ; ".join(f"`{x}`" if "/" in x and " " not in x else x for x in p["visuels"]))
        if p["liens"]:
            lignes.append("- **Liens cliquables** : " + " ; ".join(
                f"[{t}]({l})" if l.startswith("http") else f"{t} (→ {l})" for t, l in p["liens"]))
        lignes += [f"- **Notes de l'orateur** : {p['notes']}", ""]
    chemin = SORTIE / "plan_slides.md"
    chemin.write_text("\n".join(lignes), encoding="utf-8")
    return chemin


# ------------------------------------------------------------------ images PNG
def convertir_pdf(pptx: Path, dossier: Path) -> Path:
    """PDF de LibreOffice, avec un profil temporaire pour ne pas toucher au profil de l'utilisateur. Une page par
    diapositive, sans les notes de l'orateur ; les boutons gardent leurs liens."""
    soffice = shutil.which("soffice") or r"C:\Program Files\LibreOffice\program\soffice.exe"
    with tempfile.TemporaryDirectory(prefix="lo_profil_") as profil:
        subprocess.run([soffice, f"-env:UserInstallation={Path(profil).as_uri()}", "--headless",
                        "--convert-to", "pdf", "--outdir", str(dossier), str(pptx)], check=True, capture_output=True)
    return dossier / f"{pptx.stem}.pdf"


def exporter_png(pdf: Path, n: int) -> Path:
    """Une image 1920 × 1080 par diapositive : Inkscape rend chaque page du PDF. L'export PNG direct de LibreOffice
    ne sait rendre que la première diapositive."""
    inkscape = shutil.which("inkscape") or r"C:\Program Files\Inkscape\bin\inkscape.com"
    dossier = SORTIE / "png"
    dossier.mkdir(exist_ok=True)
    for ancien in dossier.glob("diapo_*.png"):
        ancien.unlink()
    for i in range(1, n + 1):
        subprocess.run([inkscape, "--pdf-poppler", f"--pages={i}", str(pdf), "--export-type=png",
                        "--export-width=1920", "--export-background=#FFFFFF", "--export-background-opacity=1",
                        f"--export-filename={dossier / f'diapo_{i:02d}.png'}"], check=True, capture_output=True)
    return dossier


def ajouter_sauts_pdf(pdf: Path, pptx: Path) -> int:
    """Rend cliquables dans le PDF les renvois d'une diapositive à une autre (cartes du sommaire). LibreOffice exporte
    les liens web des boutons, pas les sauts de diapositive.

    Mise à jour incrémentale du PDF (norme ISO 32000, 7.5.6) : rien n'est réécrit, on ajoute à la fin une annotation
    /Link par forme porteuse d'un saut, une nouvelle version de la page qui les porte, une table xref et un trailer
    qui renvoie à l'ancien (/Prev). Le PDF de LibreOffice a une seule table xref classique, sans flux d'objets."""
    b = pdf.read_bytes()
    debut_xref = int(re.findall(rb"startxref\s+(\d+)", b)[-1])
    entete = re.match(rb"xref\s+", b[debut_xref:])
    if not entete:
        raise RuntimeError("PDF inattendu : table xref compressée")
    trailer = b[b.index(b"trailer", debut_xref):]
    if b"/Prev" in trailer.split(b"startxref")[0]:
        raise RuntimeError("PDF inattendu : déjà mis à jour")
    # positions des objets, lues dans la table xref
    positions, i = {}, debut_xref + entete.end()
    while True:
        m = re.match(rb"(\d+) (\d+)\s*\r?\n", b[i:])
        if not m:
            break
        premier, nombre = int(m.group(1)), int(m.group(2))
        i += m.end()
        for k in range(nombre):
            ligne = b[i:i + 20]
            if ligne[17:18] == b"n":
                positions[premier + k] = int(ligne[:10])
            i += 20

    def objet(n: int) -> bytes:
        debut = positions[n]
        return b[debut:b.index(b"endobj", debut)].split(b"obj", 1)[1].strip()

    def ref(texte: bytes, cle: bytes) -> int:
        return int(re.search(rb"/" + cle + rb"\s*(\d+) 0 R", texte).group(1))

    # pages dans l'ordre de l'arbre /Pages
    pages = []

    def parcourir(n: int) -> None:
        o = objet(n)
        if re.search(rb"/Type\s*/Pages\b", o):
            for k in re.findall(rb"(\d+) 0 R", re.search(rb"/Kids\s*\[(.*?)\]", o, re.S).group(1)):
                parcourir(int(k))
        else:
            pages.append(n)

    racine = ref(trailer, b"Root")
    parcourir(ref(objet(racine), b"Pages"))
    # sauts du PowerPoint : forme porteuse (hors formes contenues dans une autre vers la même cible)
    prs = Presentation(str(pptx))
    boite = re.search(rb"/MediaBox\s*\[\s*([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s*\]", objet(pages[0]))
    largeur, hauteur = float(boite.group(3)), float(boite.group(4))
    ech = largeur / (prs.slide_width / 12700)
    sauts = {}
    for k, diapo in enumerate(prs.slides):
        formes = []
        for sh in diapo.shapes:
            try:
                cible = sh.click_action.target_slide
            except (AttributeError, KeyError, TypeError, ValueError):
                continue
            if cible is not None:
                x0, y0 = sh.left / 12700, sh.top / 12700
                formes.append(((x0, y0, x0 + sh.width / 12700, y0 + sh.height / 12700), prs.slides.index(cible)))
        garde = [(r, c) for r, c in formes if not any(
            c2 == c and r2 != r and r2[0] <= r[0] and r2[1] <= r[1] and r2[2] >= r[2] and r2[3] >= r[3]
            for r2, c2 in formes)]
        if garde:
            sauts[k] = garde
    if not sauts:
        return 0
    taille = int(re.search(rb"/Size\s+(\d+)", trailer).group(1))
    sortie, nouveaux, n = bytearray(b if b.endswith(b"\n") else b + b"\n"), {}, taille
    for k, liste in sauts.items():
        refs = []
        for (x0, y0, x1, y1), c in liste:
            rect = f"{x0 * ech:.2f} {hauteur - y1 * ech:.2f} {x1 * ech:.2f} {hauteur - y0 * ech:.2f}"
            nouveaux[n] = len(sortie)
            sortie += (f"{n} 0 obj\n<</Type/Annot/Subtype/Link/Rect[{rect}]/Border[0 0 0]/F 4"
                       f"/P {pages[k]} 0 R/Dest[{pages[c]} 0 R/Fit]>>\nendobj\n").encode()
            refs.append(f"{n} 0 R")
            n += 1
        page = objet(pages[k])
        if b"/Annots" in page:
            raise RuntimeError(f"page {k + 1} : annotations déjà présentes")
        nouveaux[pages[k]] = len(sortie)
        sortie += f"{pages[k]} 0 obj\n".encode() + page[:page.rindex(b">>")] + \
            f"/Annots[{' '.join(refs)}]>>\nendobj\n".encode()
    xref = len(sortie)
    sortie += b"xref\n"
    for num in sorted(nouveaux):
        sortie += f"{num} 1\n{nouveaux[num]:010d} 00000 n \n".encode()
    info = re.search(rb"/Info\s*\d+ 0 R", trailer)
    ids = re.search(rb"/ID\s*\[.*?\]", trailer, re.S)
    sortie += (b"trailer\n<</Size " + str(n).encode() + b"/Root " + str(racine).encode() + b" 0 R"
               + (info.group(0) if info else b"") + (ids.group(0) if ids else b"")
               + b"/Prev " + str(debut_xref).encode() + b">>\nstartxref\n" + str(xref).encode() + b"\n%%EOF\n")
    pdf.write_bytes(bytes(sortie))
    return sum(len(v) for v in sauts.values())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--png", action="store_true", help="exporter aussi une image PNG 1920 × 1080 par diapositive")
    ap.add_argument("--pdf", action="store_true", help="exporter aussi le PDF à envoyer, sans les notes de l'orateur")
    args = ap.parse_args()
    d = charger()
    prs, plan = construire(d)
    SORTIE.mkdir(exist_ok=True)
    prs.save(FICHIER)
    print(f"{FICHIER.relative_to(RACINE)} : {len(plan)} diapositives, "
          f"{sum(len(p['liens']) for p in plan)} liens, {sum(p['duree'] for p in plan)} s de parole")
    print(ecrire_plan(plan, d).relative_to(RACINE))
    if args.png or args.pdf:
        with tempfile.TemporaryDirectory() as tmp:
            pdf = convertir_pdf(FICHIER, Path(tmp))
            if args.pdf:
                shutil.copyfile(pdf, PDF_ENVOI)
                sauts = ajouter_sauts_pdf(PDF_ENVOI, FICHIER)
                print(PDF_ENVOI.relative_to(RACINE), f"(PDF sans les notes ; {sauts} renvois internes ajoutés)")
            if args.png:
                print(exporter_png(pdf, len(plan)).relative_to(RACINE), "(PNG 1920 × 1080)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
