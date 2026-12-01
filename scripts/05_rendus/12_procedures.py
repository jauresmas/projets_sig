"""Procédures et accompagnement (Phase 6) : pages web des procédures, captures annotées et PDF du guide utilisateur.

1. procedures/*.md → docs/procedures/*.html : conversion Markdown → HTML (sous-ensemble utilisé par les procédures :
   titres, paragraphes, listes, tableaux, blocs de code, citations, gras, italique, code, liens), dans le style du
   portail. Le Markdown reste la source : on ne modifie jamais les pages HTML à la main.
2. Captures annotées pour le guide (Chrome piloté par Playwright) : pastilles numérotées placées sur les éléments
   réels de la page, d'après leur position à l'écran → docs/img/guide/carte_velo.png et tableau_de_bord.png.
   Les numéros correspondent aux légendes de docs/guide/index.html.
3. docs/guide/index.html → docs/guide/guide_utilisateur.pdf (A4, impression de Chrome). Le script échoue si le PDF
   ne fait pas exactement 2 pages.

Usage : .venv/Scripts/python.exe scripts/05_rendus/12_procedures.py
Projet personnel – démonstration.
"""
from __future__ import annotations

import functools
import html
import http.server
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

RACINE = Path(__file__).resolve().parents[2]
DOCS = RACINE / "docs"
PROCEDURES = RACINE / "procedures"
SORTIE_PROC = DOCS / "procedures"
IMAGES = DOCS / "img" / "guide"
GUIDE = DOCS / "guide"
MENTION = "Projet personnel – démonstration"
# Adresse du dépôt GitHub (Phase 7). Tant qu'elle est vide, les chemins du dépôt cités dans les procédures restent
# du texte (balise <code>) au lieu de liens.
DEPOT = "https://github.com/jauresmas/montreuil-sig-portfolio"

# ----------------------------------------------------------------------------- 1. Markdown → HTML
TITRES = {}  # fichier .md → titre (pour l'index)


@functools.lru_cache(maxsize=None)
def versionne(chemin: str) -> bool:
    """Vrai si le chemin existe et n'est pas exclu par .gitignore : seuls ces chemins ont une page sur GitHub
    (data/interim/, cartes/exports/… existent sur le poste mais pas dans le dépôt)."""
    if not (RACINE / chemin).exists():
        return False
    r = subprocess.run(["git", "check-ignore", "-q", chemin], cwd=RACINE, capture_output=True)
    if r.returncode not in (0, 1):  # 128 : pas de dépôt Git ou Git absent
        raise RuntimeError(f"git check-ignore a échoué : {r.stderr.decode(errors='replace')}")
    return r.returncode == 1


def ancre(texte: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFD", texte.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def en_ligne(texte: str, source: Path) -> str:
    """Mise en forme d'une ligne : code, gras, italique, liens. Le texte est échappé avant toute balise."""
    morceaux = re.split(r"(`[^`]+`)", texte)
    sortie = []
    for m in morceaux:
        if m.startswith("`") and m.endswith("`") and len(m) > 1:
            code = m[1:-1]
            balise = f"<code>{html.escape(code)}</code>"
            cible = DOCS / code[5:] if code.startswith("docs/") else None
            # un dossier n'est lié que s'il a une page d'index (sinon 404 sur GitHub Pages)
            publie = cible is not None and (cible.is_file() or (cible / "index.html").is_file())
            if publie and re.fullmatch(r"docs/[\w./-]+", code):
                rel = "../" + code[5:]  # pages publiées : lien vers le fichier en ligne
                balise = f'<a href="{html.escape(rel.removesuffix("index.html"))}">{balise}</a>'
            elif DEPOT and re.fullmatch(r"(scripts|db|qgis|qfield|cartes|data|procedures)/[\w./-]+", code) and versionne(code):
                vue = "tree" if (RACINE / code).is_dir() else "blob"
                balise = f'<a href="{DEPOT}/{vue}/main/{code.rstrip("/")}">{balise}</a>'
            sortie.append(balise)
            continue
        t = html.escape(m, quote=False)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)

        def lien(x: re.Match) -> str:
            libelle, url = x.group(1), x.group(2)
            if re.match(r"https?://", url):
                return f'<a href="{url}">{libelle}</a>'
            chemin, _, frag = url.partition("#")
            if chemin.endswith(".md"):
                return f'<a href="{Path(chemin).stem}.html{"#" + frag if frag else ""}">{libelle}</a>'
            return f"<code>{libelle}</code>"
        t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lien, t)
        sortie.append(t)
    return "".join(sortie)


def tableau(lignes: list[str], source: Path) -> str:
    cellules = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lignes]
    entete, corps = cellules[0], cellules[2:]
    # alignement « :---: » de la ligne de séparation → colonne centrée
    centre = [' class="centre"' if s.startswith(":") and s.endswith(":") else "" for s in cellules[1]]

    def td(r: list[str], debut: int = 0) -> str:
        return "".join(f"<td{centre[k] if k < len(centre) else ''}>{en_ligne(c, source)}</td>"
                       for k, c in enumerate(r[debut:], start=debut))
    h = ['<div class="tableau-defilant"><table class="donnees">']
    if any(entete):
        h.append("<thead><tr>" + "".join(f'<th scope="col"{centre[k]}>{en_ligne(c, source)}</th>'
                                          for k, c in enumerate(entete)) + "</tr></thead>")
    h.append("<tbody>")
    for r in corps:
        if not any(entete):  # tableau « clé : valeur » : la 1re colonne est un en-tête de ligne
            h.append(f'<tr><th scope="row">{en_ligne(r[0], source)}</th>' + td(r, 1) + "</tr>")
        else:
            h.append("<tr>" + td(r) + "</tr>")
    h.append("</tbody></table></div>")
    return "".join(h)


def liste(lignes: list[str], source: Path) -> str:
    """Listes à puces ou numérotées, sur deux niveaux ; les lignes de suite indentées prolongent l'élément."""
    sortie: list[str] = []
    pile: list[tuple[int, str]] = []  # (indentation, balise)
    for l in lignes:
        m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", l)
        if not m:  # ligne de suite
            sortie[-1] = sortie[-1].removesuffix("</li>") + " " + en_ligne(l.strip(), source) + "</li>"
            continue
        ind, marque, texte = len(m.group(1)), m.group(2), m.group(3)
        balise = "ol" if marque[0].isdigit() else "ul"
        while pile and ind < pile[-1][0]:
            sortie.append(f"</{pile.pop()[1]}></li>")
            sortie[-1] = sortie[-1]
        if not pile or ind > pile[-1][0]:
            if pile:  # sous-liste : rouvre l'élément précédent
                sortie[-1] = sortie[-1].removesuffix("</li>")
            # liste numérotée reprise après un bloc de code : « 4. » garde son numéro
            debut = f' start="{marque[:-1]}"' if balise == "ol" and marque != "1." else ""
            sortie.append(f'<{balise} class="taches">' if texte.startswith("[ ]") else f"<{balise}{debut}>")
            pile.append((ind, balise))
        case = texte.startswith("[ ]") or texte.startswith("[x]")
        contenu = ('<span class="case" aria-hidden="true">☐</span> ' + en_ligne(texte[3:].strip(), source)) if case \
            else en_ligne(texte, source)
        sortie.append(f"<li>{contenu}</li>")
    while pile:
        b = pile.pop()[1]
        sortie.append(f"</{b}>" + ("</li>" if pile else ""))
    return "".join(sortie)


def markdown(texte: str, source: Path) -> tuple[str, str]:
    """(titre, corps HTML)."""
    lignes = texte.replace("\r\n", "\n").split("\n")
    corps: list[str] = []
    titre = ""
    i = 0
    while i < len(lignes):
        l = lignes[i]
        if not l.strip():
            i += 1
            continue
        if l.startswith("```"):
            langue = l[3:].strip()
            j = i + 1
            while not lignes[j].startswith("```"):
                j += 1
            code = html.escape("\n".join(lignes[i + 1:j]))
            corps.append(f'<pre class="code" data-langue="{html.escape(langue)}"><code>{code}</code></pre>')
            i = j + 1
            continue
        if m := re.match(r"^(#{1,4})\s+(.*)$", l):
            n, t = len(m.group(1)), m.group(2).strip()
            if n == 1:
                titre = t
                corps.append(f"<h1 class=\"titre-section\">{en_ligne(t, source)}</h1>")
            else:
                corps.append(f'<h{n} id="{ancre(t)}">{en_ligne(t, source)}</h{n}>')
            i += 1
            continue
        if l.lstrip().startswith("|"):
            j = i
            while j < len(lignes) and lignes[j].lstrip().startswith("|"):
                j += 1
            corps.append(tableau(lignes[i:j], source))
            i = j
            continue
        if re.match(r"^\s*([-*]|\d+\.)\s+", l):
            j = i + 1
            while j < len(lignes) and lignes[j].strip() and (re.match(r"^\s*([-*]|\d+\.)\s+", lignes[j]) or lignes[j].startswith(" ")):
                j += 1
            corps.append(liste(lignes[i:j], source))
            i = j
            continue
        if l.startswith(">"):
            j = i
            while j < len(lignes) and lignes[j].startswith(">"):
                j += 1
            corps.append("<blockquote>" + en_ligne(" ".join(x.lstrip("> ").strip() for x in lignes[i:j]), source) + "</blockquote>")
            i = j
            continue
        j = i
        while j < len(lignes) and lignes[j].strip() and not re.match(r"^(#{1,4}\s|```|\||>|\s*([-*]|\d+\.)\s)", lignes[j]):
            j += 1
        corps.append("<p>" + en_ligne(" ".join(x.strip() for x in lignes[i:j]), source) + "</p>")
        i = j
    return titre, "\n".join(corps)


PAGE = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titre} – Portfolio SIG Montreuil</title>
<meta name="description" content="{titre}. Procédure du portfolio SIG Montreuil. {mention}.">
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="../vendor/polices/polices.css">
<link rel="stylesheet" href="../assets/portail.css">
</head>
<body>
<a class="lien-evitement" href="#contenu">Aller au contenu</a>
<header class="entete">
  <div class="interieur">
    <a class="marque" href="../" aria-label="Accueil du portfolio SIG Montreuil">
      <span class="pictogramme" aria-hidden="true">SIG</span>
      <span class="marque-texte"><strong>Portfolio SIG – Montreuil</strong><span>{mention}</span></span>
    </a>
    <nav aria-label="Menu principal">
      <ul class="menu">
        <li><a href="../#cartes">Cartes</a></li>
        <li><a href="../#tableaux-de-bord">Tableaux de bord</a></li>
        <li><a href="../#recits">Récits</a></li>
        <li><a href="../methode/" aria-current="page">Méthode et procédures</a></li>
        <li><a href="../#donnees">Données</a></li>
      </ul>
    </nav>
  </div>
</header>
<main id="contenu" class="document">
<p class="fil"><a href="../methode/#procedures">Méthode et procédures</a> › <a href="./">Procédures</a></p>
{corps}
<p class="source-document">Page générée depuis <code>procedures/{source}</code> par <code>scripts/05_rendus/12_procedures.py</code>.</p>
</main>
<footer class="pied">
  <div class="interieur">
    <span><strong>{mention}</strong> : ni la Ville de Montreuil ni Est Ensemble n'ont produit ces pages.</span>
    <span>Code : licence MIT, <a href="{depot}">dépôt GitHub</a>.</span>
    <span>Données : Licence Ouverte 2.0 et ODbL (© les contributeurs d'OpenStreetMap), détail dans le <a href="../couches/">catalogue des couches</a>.</span>
  </div>
</footer>
</body>
</html>
"""


def pages_procedures() -> list[Path]:
    SORTIE_PROC.mkdir(parents=True, exist_ok=True)
    ecrites = []
    for md in sorted(PROCEDURES.glob("*.md")):
        titre, corps = markdown(md.read_text(encoding="utf-8"), md)
        nom = "index.html" if md.name == "README.md" else md.stem + ".html"
        (SORTIE_PROC / nom).write_text(PAGE.format(titre=html.escape(titre), mention=MENTION, corps=corps, source=md.name, depot=DEPOT),
                                       encoding="utf-8")
        ecrites.append(SORTIE_PROC / nom)
    return ecrites


# ----------------------------------------------------------------------------- 2. captures annotées
class Silencieux(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class ServeurLocal(http.server.ThreadingHTTPServer):
    request_queue_size = 128  # une page charge des dizaines de fichiers à la fois ; la file par défaut (5) en refuse


def demarrer_serveur():
    srv = ServeurLocal(("127.0.0.1", 0), functools.partial(Silencieux, directory=str(DOCS)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def attendre_carte(page, delai: float = 60) -> None:
    debut = time.time()
    while time.time() - debut < delai:
        if page.evaluate("() => !!(window.carte && window.carte.loaded && window.carte.loaded() && window.carte.areTilesLoaded())"):
            return
        time.sleep(0.5)
    raise RuntimeError(f"carte non chargée : {page.url}")


PASTILLES_JS = """(reperes) => {
  const absents = [];
  for (const [n, selecteur, coin, dx, dy] of reperes) {
    const e = document.querySelector(selecteur);
    if (!e) { absents.push(selecteur); continue; }
    const r = e.getBoundingClientRect();
    const x = (coin.includes('e') ? r.right : coin.includes('w') ? r.left : r.left + r.width / 2) + dx + window.scrollX;
    const y = (coin.includes('s') ? r.bottom : coin.includes('n') ? r.top : r.top + r.height / 2) + dy + window.scrollY;
    const p = document.createElement('div');
    p.textContent = n;
    p.setAttribute('aria-hidden', 'true');
    p.style.cssText = 'position:absolute;z-index:99999;width:30px;height:30px;margin:-15px 0 0 -15px;border-radius:50%;' +
      'background:#B3123C;color:#FFF;font:800 17px/30px "Nunito Sans",Arial,sans-serif;text-align:center;' +
      'box-shadow:0 0 0 3px #FFF,0 2px 6px rgba(0,0,0,.45);left:' + x + 'px;top:' + y + 'px';
    document.body.appendChild(p);
  }
  return absents;
}"""

# numéro, sélecteur CSS, coin de l'élément (n, s, e, w, ne, nw, se, sw, c), décalage x, décalage y (px)
REPERES_CARTE = [
    (1, "#recherche", "e", -22, 0),
    (2, "button[aria-label='Légende']", "s", 0, 20),
    (3, "button[aria-label='Couches']", "s", 0, 20),
    (4, "button[aria-label='Mesure']", "s", 0, 20),
    (5, "button[aria-label='Export']", "s", 0, 20),
    (6, ".maplibregl-popup-content", "nw", -4, -4),
    (7, ".maplibregl-ctrl-zoom-in", "e", 22, 10),
    (8, ".situation", "nw", -4, -4),
]  # « À propos » (bandeau) n'a pas de pastille : aucune place libre sans masquer la mention du bandeau
REPERES_TDB = [
    (1, "#choix-territoire", "nw", 8, -2),
    (2, ".kpis .kpi", "ne", 0, 0),
    (3, ".choix-indicateur button", "w", -18, 0),
    (4, ".p-carte canvas", "nw", 72, 24),  # haut de la carte : le bas est hors du cadrage
    (5, ".p-ev", "nw", -1, -1),
    (6, ".p-ev .bouton-vue", "s", 0, 16),
]


def capture_carte(ctx, base: str, sortie: Path) -> None:
    page = ctx.new_page()
    page.goto(base + "cartes/velo/?sans-accueil", wait_until="load", timeout=90000)
    attendre_carte(page)
    # fiche d'un objet : un accident proche du centre de la vue (point le plus près, couche « accidents »)
    point = page.evaluate("""() => {
      const c = window.carte, ids = c.getStyle().layers.filter((l) => l.type === 'circle' && /accident/i.test(l.id)).map((l) => l.id);
      const r = c.getCanvas().getBoundingClientRect();
      const cible = { x: r.width * 0.62, y: r.height * 0.42 };
      let meilleur = null, d = Infinity;
      for (const f of c.queryRenderedFeatures({ layers: ids })) {
        if (f.geometry.type !== 'Point') continue;
        const p = c.project(f.geometry.coordinates), e = Math.hypot(p.x - cible.x, p.y - cible.y);
        if (e < d) { d = e; meilleur = p; }
      }
      return meilleur && { x: meilleur.x + r.left, y: meilleur.y + r.top };
    }""")
    if not point:
        raise RuntimeError("aucun accident affiché sur la carte vélo")
    page.mouse.click(point["x"], point["y"])
    page.wait_for_selector(".maplibregl-popup-content", timeout=10000)
    time.sleep(0.8)
    absents = page.evaluate(PASTILLES_JS, [list(r) for r in REPERES_CARTE])
    if absents:
        raise RuntimeError(f"repères introuvables sur la carte : {absents}")
    page.screenshot(path=str(sortie))
    page.close()


def capture_tableau_de_bord(ctx, base: str, sortie: Path) -> None:
    page = ctx.new_page()
    page.goto(base + "tableau-de-bord/#quartier=3", wait_until="load", timeout=90000)
    attendre_carte(page)
    time.sleep(1.5)  # animations des graphiques
    absents = page.evaluate(PASTILLES_JS, [list(r) for r in REPERES_TDB])
    if absents:
        raise RuntimeError(f"repères introuvables sur le tableau de bord : {absents}")
    hauteur = page.evaluate("() => Math.round(document.querySelector('.p-ev').getBoundingClientRect().bottom + 12)")
    page.screenshot(path=str(sortie), clip={"x": 0, "y": 0, "width": 1280, "height": hauteur})
    page.close()


# ----------------------------------------------------------------------------- 3. PDF du guide
def pdf_guide(ctx, base: str) -> tuple[Path, int]:
    page = ctx.new_page()
    page.goto(base + "guide/", wait_until="load")
    page.evaluate("() => document.fonts.ready")
    page.wait_for_function("() => Array.from(document.images).every((i) => i.complete && i.naturalWidth > 0)", timeout=30000)
    # chaque feuille A4 masque ce qui dépasse : on vérifie en rendu d'impression qu'aucun contenu n'est coupé
    page.emulate_media(media="print")
    depassements = page.evaluate("""() => Array.from(document.querySelectorAll('.feuille')).map((f) => {
      const bas = f.getBoundingClientRect().bottom - parseFloat(getComputedStyle(f).paddingBottom);
      return Math.max(0, ...Array.from(f.children).map((e) => Math.ceil(e.getBoundingClientRect().bottom - bas)));
    })""")
    sortie = GUIDE / "guide_utilisateur.pdf"
    page.pdf(path=str(sortie), format="A4", print_background=True, prefer_css_page_size=True)
    page.close()
    if any(d > 1 for d in depassements):  # 1 px : arrondi sous-pixel du pied de page placé en bas de feuille
        raise RuntimeError(f"contenu coupé en bas de page (px par feuille) : {depassements}")
    nb_pages = len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", sortie.read_bytes()))
    return sortie, nb_pages


def main() -> int:
    sys.path.insert(0, str(RACINE / "scripts" / "02_etl"))
    import etl

    t0 = time.time()
    pages = pages_procedures()
    print(f"procédures : {len(pages)} pages → {SORTIE_PROC.relative_to(RACINE)}")
    IMAGES.mkdir(parents=True, exist_ok=True)
    srv, base = demarrer_serveur()
    try:
        with sync_playwright() as p:
            nav = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            ctx = nav.new_context(viewport={"width": 1280, "height": 800}, locale="fr-FR", reduced_motion="reduce",
                                  device_scale_factor=2)
            capture_carte(ctx, base, IMAGES / "carte_velo.png")
            capture_tableau_de_bord(ctx, base, IMAGES / "tableau_de_bord.png")
            print(f"captures annotées → {IMAGES.relative_to(RACINE)}")
            pdf, nb = pdf_guide(ctx, base)
            nav.close()
    finally:
        srv.shutdown()
    print(f"guide : {pdf.relative_to(RACINE)} ({nb} pages, {pdf.stat().st_size / 1e6:.1f} Mo)")
    statut = "OK" if nb == 2 else "ERREUR"
    etl.journaliser("05_rendus", "procédures, captures et guide utilisateur", t0, len(pages) + nb, statut,
                    "" if nb == 2 else f"le guide fait {nb} pages au lieu de 2")
    etl.ecrire_journal()
    return 0 if nb == 2 else 1


if __name__ == "__main__":
    sys.exit(main())
