"""Tests automatisés du site publié (docs/, GitHub Pages) : liens, pages, catalogue du portail, affichage mobile.

1. Liens internes (sans navigateur) : chaque href/src des pages HTML et chaque url() des feuilles de style pointe vers un
   fichier existant de docs/ ; chaque ancre (#id) existe dans la page visée.
2. Chaque page, ouverte dans Chrome (Playwright) en bureau 1600 × 1000 puis en mobile 375 × 812 :
   aucune erreur JavaScript ni console, aucune ressource du site en erreur (4xx/5xx), images chargées, langue « fr »,
   titre présent, mention « Projet personnel – démonstration » visible, aucun débordement horizontal en mobile.
   Les échecs de ressources externes (tuiles IGN, etc.) sont signalés à part : ils ne dépendent pas du site.
3. Catalogue du portail : compteur, pagination, recherche insensible aux accents, filtres Thématique et Type, tri,
   bouton « Effacer les filtres », ancres du menu (#cartes, #cartes-imprimees…), y compris après un changement d'ancre.
4. Dates écrites à la main dans les pages (DATES_CITEES) : identiques à celles du catalogue des sources
   (data/catalogue_sources.csv). Après une mise à jour, ce test échoue tant que le texte n'est pas corrigé
   (procedures/01_mise_a_jour_couche.md, étape 7).

Usage : .venv/Scripts/python.exe scripts/05_rendus/11_tester_portail.py      (code de sortie 1 si un test échoue)
Projet personnel – démonstration.
"""
from __future__ import annotations

import csv
import functools
import os
import http.server
import re
import sys
import threading
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

RACINE = Path(__file__).resolve().parents[2]
DOCS = RACINE / "docs"
sys.path.insert(0, str(RACINE / "scripts" / "02_etl"))
MENTION = "Projet personnel – démonstration"
EXTERNES = ("http:", "https:", "mailto:", "tel:", "data:", "javascript:", "//")
ATTRIBUTS = {("a", "href"), ("link", "href"), ("img", "src"), ("script", "src"), ("source", "src"), ("iframe", "src"),
             ("image", "href"), ("use", "href")}
MOBILE = {"width": 375, "height": 812}
BUREAU = {"width": 1600, "height": 1000}


# ----------------------------------------------------------------------------- 1. liens internes
class Analyse(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.liens: list[tuple[str, int]] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        for t, attr in ATTRIBUTS:
            if tag == t and a.get(attr):
                self.liens.append((a[attr].strip(), self.getpos()[0]))
        if tag == "img" and a.get("srcset"):
            for morceau in a["srcset"].split(","):
                self.liens.append((morceau.strip().split(" ")[0], self.getpos()[0]))

    handle_startendtag = handle_starttag


def pages_html() -> list[Path]:
    return sorted(p for p in DOCS.rglob("*.html") if "vendor" not in p.relative_to(DOCS).parts)


def cible(depuis: Path, chemin: str) -> Path:
    p = (depuis.parent / unquote(chemin)).resolve() if chemin else depuis
    return p / "index.html" if p.is_dir() else p


def casse_exacte(depuis: Path, chemin: str) -> bool:
    """GitHub Pages distingue majuscules et minuscules, Windows non : chaque élément du chemin doit avoir exactement la
    casse du fichier sur le disque."""
    p = Path(os.path.normpath(depuis.parent / unquote(chemin))) if chemin else depuis
    try:
        rel = p.relative_to(DOCS)
    except ValueError:
        return True
    courant = DOCS
    for nom in rel.parts:
        if nom not in os.listdir(courant):
            return False
        courant = courant / nom
    return True


def tester_liens() -> tuple[list[str], int]:
    analyses: dict[Path, Analyse] = {}

    def analyse(p: Path) -> Analyse:
        if p not in analyses:
            a = Analyse()
            a.feed(p.read_text(encoding="utf-8"))
            analyses[p] = a
        return analyses[p]

    erreurs, nb = [], 0
    for page in pages_html():
        for lien, ligne in analyse(page).liens:
            if lien.lower().startswith(EXTERNES):
                continue
            nb += 1
            u = urlsplit(lien)
            fichier = cible(page, u.path)
            ou = f"{page.relative_to(DOCS).as_posix()}:{ligne} → {lien}"
            if DOCS.resolve() not in fichier.parents and fichier != DOCS.resolve():
                erreurs.append(f"lien hors de docs/ : {ou}")
            elif not fichier.is_file():
                erreurs.append(f"fichier absent : {ou}")
            elif not casse_exacte(page, u.path):
                erreurs.append(f"casse différente du fichier (404 sur GitHub Pages) : {ou}")
            elif u.fragment and fichier.suffix == ".html" and unquote(u.fragment) not in analyse(fichier).ids:
                erreurs.append(f"ancre absente : {ou}")
    for css in sorted(p for p in DOCS.rglob("*.css")):
        for m in re.finditer(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", css.read_text(encoding="utf-8")):
            lien = m.group(1)
            if lien.lower().startswith(EXTERNES) or lien.startswith("#"):
                continue
            nb += 1
            if not cible(css, urlsplit(lien).path).is_file():
                erreurs.append(f"fichier absent : {css.relative_to(DOCS).as_posix()} → {lien}")
            elif not casse_exacte(css, urlsplit(lien).path):
                erreurs.append(f"casse différente du fichier : {css.relative_to(DOCS).as_posix()} → {lien}")
    # fichiers appelés par JavaScript (fetch, couches) : un nom écrit avec une autre casse que le fichier réel
    publies = {f.name for f in DOCS.rglob("*") if f.is_file()}
    par_minuscules: dict[str, set[str]] = {}
    for n in publies:
        par_minuscules.setdefault(n.lower(), set()).add(n)
    for source in [*sorted(DOCS.glob("assets/*.js")), *pages_html()]:
        for m in re.finditer(r"[\w.-]+\.(?:geojson|json|csv|pdf|png|jpg|zip|svg)\b", source.read_text(encoding="utf-8")):
            nb += 1
            nom = m.group(0)
            if nom not in publies and nom.lower() in par_minuscules:
                erreurs.append(f"casse différente du fichier : {source.relative_to(DOCS).as_posix()} → {nom} "
                               f"(fichier : {', '.join(sorted(par_minuscules[nom.lower()]))})")
    return erreurs, nb


# ----------------------------------------------------------------------------- 4. dates citées
def _catalogue() -> dict[str, dict]:
    with open(RACINE / "data" / "catalogue_sources.csv", encoding="utf-8-sig", newline="") as f:
        return {l["id"]: l for l in csv.DictReader(f, delimiter=";")}


def _fr(texte: str) -> str | None:
    """Date du texte au format JJ/MM/AAAA (accepte AAAA-MM-JJ et JJ/MM/AAAA)."""
    if m := re.search(r"(\d{4})-(\d{2})-(\d{2})", texte or ""):
        return f"{m.group(3)}/{m.group(2)}/{m.group(1)}"
    m = re.search(r"\d{2}/\d{2}/\d{4}", texte or "")
    return m.group(0) if m else None


# page, motif de la date dans le texte, date attendue d'après le catalogue
DATES_CITEES = [
    ("cartes/velo/index.html", r"extraction Geovelo du (\d{2}/\d{2}/\d{4})",
     lambda c: _fr(c["geovelo_amenagements_cyclables"]["millesime"])),
    ("cartes/fraicheur/index.html", r"L'Institut Paris Region \(téléchargés le (\d{2}/\d{2}/\d{4})\)",
     lambda c: _fr(max(c["ipr_icu_lcz"]["date_telechargement"], c["ipr_espaces_verts_publics"]["date_telechargement"]))),
    ("recit/index.html", r"Données téléchargées le (\d{2}/\d{2}/\d{4})",
     lambda c: _fr(max(l["date_telechargement"] for l in c.values() if l["date_telechargement"]))),
]


def tester_dates() -> list[str]:
    catalogue, erreurs = _catalogue(), []
    for page, motif, attendue in DATES_CITEES:
        texte = (DOCS / page).read_text(encoding="utf-8")
        trouvees = re.findall(motif, texte)
        if not trouvees:
            erreurs.append(f"{page} : mention de date introuvable ({motif})")
        for d in trouvees:
            if d != attendue(catalogue):
                erreurs.append(f"{page} : date citée {d}, catalogue {attendue(catalogue)}")
    return erreurs


# ----------------------------------------------------------------------------- 2. pages dans le navigateur
class Silencieux(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class ServeurLocal(http.server.ThreadingHTTPServer):
    request_queue_size = 128  # une page charge des dizaines de fichiers à la fois ; la file par défaut (5) en refuse


def demarrer_serveur():
    srv = ServeurLocal(("127.0.0.1", 0), functools.partial(Silencieux, directory=str(DOCS)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def attendre(page, delai: float = 60) -> None:
    """Carte MapLibre (window.carte) chargée, sinon réseau au repos ; puis images différées forcées et chargées."""
    if page.evaluate("() => 'carte' in window"):
        debut = time.time()
        while time.time() - debut < delai:
            if page.evaluate("() => !!(window.carte && window.carte.loaded && window.carte.loaded()"
                             " && window.carte.areTilesLoaded())"):
                break
            time.sleep(0.5)
    else:
        try:
            page.wait_for_load_state("networkidle", timeout=20000)
        except Exception:
            pass
    page.evaluate("() => document.querySelectorAll('img[loading=lazy]').forEach((i) => { i.loading = 'eager'; })")
    try:
        page.wait_for_function("() => Array.from(document.images).every((i) => i.complete)", timeout=30000)
    except Exception:
        pass
    time.sleep(1.0)


DEBORDEMENT = """() => {
  const l = document.documentElement.clientWidth;
  if (document.documentElement.scrollWidth <= l + 1) return null;
  const fautifs = [];
  const coupe = (e) => { // élément contenu dans un bloc à défilement ou masqué : il ne fait pas déborder la page
    for (let a = e.parentElement; a && a !== document.body; a = a.parentElement)
      if (getComputedStyle(a).overflowX !== 'visible') return true;
    return false;
  };
  for (const e of document.body.querySelectorAll('*')) {
    const r = e.getBoundingClientRect();
    if (r.width && r.right > l + 1 && getComputedStyle(e).position !== 'fixed' && !coupe(e)) {
      fautifs.push(e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') +
        (typeof e.className === 'string' && e.className ? '.' + e.className.trim().split(/\\s+/).join('.') : '') +
        ' (' + Math.round(r.right) + ' px)');
      if (fautifs.length === 4) break;
    }
  }
  return document.documentElement.scrollWidth + ' px > ' + l + ' px : ' + fautifs.join(', ');
}"""


def tester_page(ctx, base: str, chemin: str, mobile: bool, erreurs: list, externes: list) -> None:
    nom = (chemin or "index") + (" [mobile]" if mobile else "")
    page = ctx.new_page()
    page.set_viewport_size(MOBILE if mobile else BUREAU)
    page.on("pageerror", lambda e: erreurs.append(f"{nom} : erreur JS : {e}"))
    page.on("console", lambda m: erreurs.append(f"{nom} : console : {m.text[:160]}") if m.type == "error" else None)

    def reponse(r):
        if r.status >= 400:
            (erreurs if r.url.startswith(base) else externes).append(f"{nom} : HTTP {r.status} {r.url[:140]}")

    page.on("response", reponse)
    page.on("requestfailed", lambda r: (erreurs if r.url.startswith(base) else externes)
            .append(f"{nom} : échec {r.failure} {r.url[:140]}"))
    page.goto(base + chemin, wait_until="load", timeout=90000)
    attendre(page)
    etat = page.evaluate("""() => ({
      lang: document.documentElement.lang, titre: document.title.trim(),
      mention: document.body.innerText.includes('%s'),
      cassees: Array.from(document.images).filter((i) => i.complete && i.naturalWidth === 0).map((i) => i.getAttribute('src')),
    })""" % MENTION)
    if etat["lang"] != "fr":
        erreurs.append(f"{nom} : lang = {etat['lang']!r}")
    if not etat["titre"]:
        erreurs.append(f"{nom} : <title> vide")
    if not etat["mention"]:
        erreurs.append(f"{nom} : mention « {MENTION} » absente du texte visible")
    for src in etat["cassees"]:
        erreurs.append(f"{nom} : image non chargée {src[:100]}")
    if mobile and (deb := page.evaluate(DEBORDEMENT)):
        erreurs.append(f"{nom} : débordement horizontal {deb}")
    page.close()


# ----------------------------------------------------------------------------- 3. catalogue du portail
def tester_catalogue(ctx, base: str) -> tuple[list[str], int]:
    erreurs: list[str] = []
    n = 0
    page = ctx.new_page()
    page.on("pageerror", lambda e: erreurs.append(f"catalogue : erreur JS : {e}"))
    page.goto(base, wait_until="load")

    def etat():
        return page.evaluate("""() => ({
          compte: document.getElementById('compte').textContent.trim(),
          visibles: Array.from(document.querySelectorAll('#fiches > li')).filter((f) => !f.hidden)
                      .map((f) => ({ titre: f.querySelector('h3').textContent.trim(), type: f.dataset.type,
                                     theme: f.dataset.theme, texte: f.textContent.toLowerCase() })),
          ordre: Array.from(document.querySelectorAll('#fiches > li h3')).map((h) => h.textContent.trim()),
          boutons: Array.from(document.querySelectorAll('#pagination button')).map((b) => ({
                      libelle: b.textContent, courant: b.getAttribute('aria-current') === 'page', inactif: b.disabled })),
          vide: !document.getElementById('aucun-resultat').hidden,
          type: document.getElementById('filtre-type').value,
        })""")

    def verifier(cond: bool, libelle: str, detail=""):
        nonlocal n
        n += 1
        if not cond:
            erreurs.append(f"catalogue : {libelle} {detail}".rstrip())

    total = page.evaluate("() => document.querySelectorAll('#fiches > li').length")
    e = etat()
    pages = -(-total // 6)
    verifier(e["compte"] == f"{total} rendus – page 1 sur {pages}", "compteur initial", repr(e["compte"]))
    verifier(len(e["visibles"]) == 6, "6 fiches par page", str(len(e["visibles"])))
    verifier([b["libelle"] for b in e["boutons"]] == ["‹"] + [str(i) for i in range(1, pages + 1)] + ["›"],
             "boutons de pagination", str(e["boutons"]))
    verifier(e["boutons"][0]["inactif"] and e["boutons"][1]["courant"], "page 1 courante, « ‹ » inactif")

    page.click(f"#pagination button:text-is('{pages}')")
    e = etat()
    verifier(len(e["visibles"]) == total - 6 * (pages - 1), "fiches de la dernière page", str(len(e["visibles"])))
    verifier(e["boutons"][-1]["inactif"], "« › » inactif en dernière page")
    page.click("#pagination button[aria-label='Page précédente']")
    verifier(f"page {pages - 1} sur" in etat()["compte"], "bouton page précédente")

    # recherche insensible aux accents et à la casse
    page.fill("#recherche", "vélo")
    avec = etat()
    page.fill("#recherche", "VELO")
    sans = etat()
    verifier(0 < len(avec["visibles"]) and avec["compte"] == sans["compte"], "recherche « vélo » = « VELO »",
             f"{avec['compte']} / {sans['compte']}")
    verifier(all("vélo" in f["texte"] or "velo" in f["texte"] for f in sans["visibles"]), "fiches trouvées contiennent « vélo »")
    page.fill("#recherche", "carte accidents")  # tous les mots, dans n'importe quel ordre
    verifier(all("carte" in f["texte"] and "accidents" in f["texte"] for f in etat()["visibles"]), "recherche multi-mots")
    page.fill("#recherche", "zzzz introuvable")
    e = etat()
    verifier(e["compte"] == "Aucun rendu" and e["vide"] and not e["boutons"], "aucun résultat", repr(e["compte"]))
    page.click("#reinitialiser")
    verifier(etat()["compte"].startswith(f"{total} rendus"), "bouton « Effacer les filtres »")

    # filtres : effectifs attendus calculés depuis les attributs data-* des fiches
    attendus = page.evaluate("""() => { const c = {}; document.querySelectorAll('#fiches > li').forEach((f) => {
        c['type:' + f.dataset.type] = (c['type:' + f.dataset.type] || 0) + 1;
        c['theme:' + f.dataset.theme] = (c['theme:' + f.dataset.theme] || 0) + 1; }); return c; }""")
    for valeur in page.eval_on_selector_all("#filtre-type option", "os => os.map((o) => o.value).filter(Boolean)"):
        page.select_option("#filtre-type", valeur)
        nb = int(re.match(r"\d+", etat()["compte"]).group()) if etat()["compte"] != "Aucun rendu" else 0
        att = sum(v for k, v in attendus.items() if k.startswith("type:carte-")) if valeur == "cartes" else attendus.get(f"type:{valeur}", 0)
        verifier(nb == att and nb > 0, f"filtre Type = {valeur}", f"{nb} au lieu de {att}")
    page.select_option("#filtre-type", "")
    for valeur in page.eval_on_selector_all("#filtre-theme option", "os => os.map((o) => o.value).filter(Boolean)"):
        page.select_option("#filtre-theme", valeur)
        e = etat()
        nb = int(re.match(r"\d+", e["compte"]).group())
        verifier(nb == attendus.get(f"theme:{valeur}", 0), f"filtre Thématique = {valeur}", f"{nb}")
        verifier(all(f["theme"] == valeur for f in e["visibles"]), f"fiches de la thématique {valeur}")
    page.select_option("#filtre-theme", "voirie")
    page.select_option("#filtre-type", "outil")
    e = etat()
    verifier(len(e["visibles"]) >= 1 and all(f["type"] == "outil" and f["theme"] == "voirie" for f in e["visibles"]),
             "filtres combinés Thématique + Type")
    page.click("#reinitialiser")

    # tri par titre (ordre alphabétique français), puis retour au tri par date
    page.select_option("#tri", "titre")
    ordre = etat()["ordre"]
    attendu = page.evaluate("(t) => [...t].sort((a, b) => a.localeCompare(b, 'fr', { sensitivity: 'base' }))", ordre)
    verifier(ordre == attendu, "tri par titre", str(ordre[:4]))
    page.select_option("#tri", "date")

    # ancres du menu, au chargement puis par changement d'ancre
    for ancre, valeur in (("#cartes-imprimees", "carte-imprimee"), ("#cartes", "cartes"), ("#recits", "recit"),
                          ("#donnees", "donnees"), ("#tableaux-de-bord", "tableau-de-bord"), ("#outils", "outil")):
        page.goto(base + ancre, wait_until="load")
        verifier(etat()["type"] == valeur, f"ancre {ancre} au chargement", etat()["type"])
    page.evaluate("() => { location.hash = '#cartes-web'; }")
    time.sleep(0.3)
    verifier(etat()["type"] == "carte-web", "changement d'ancre #cartes-web")
    for lien in page.eval_on_selector_all("header nav a[href^='#']", "as => as.map((a) => a.getAttribute('href'))"):
        page.goto(base, wait_until="load")
        page.click(f"header nav a[href='{lien}']")
        time.sleep(0.3)
        verifier(etat()["compte"] != "Aucun rendu", f"lien du menu {lien}", etat()["compte"])
    page.close()
    return erreurs, n


def main() -> int:
    import etl  # noqa: E402  (journal de traitement, schéma qualite)

    t0 = time.time()
    erreurs_liens, nb_liens = tester_liens()
    print(f"1. liens internes : {nb_liens} vérifiés, {len(erreurs_liens)} en erreur")
    for e in erreurs_liens[:30]:
        print("   ", e)

    chemins = [p.relative_to(DOCS).as_posix().removesuffix("index.html") for p in pages_html()]
    erreurs_pages: list[str] = []
    externes: list[str] = []
    srv, base = demarrer_serveur()
    try:
        with sync_playwright() as p:
            nav = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            ctx = nav.new_context(locale="fr-FR", reduced_motion="reduce")
            for chemin in chemins:
                for mobile in (False, True):
                    tester_page(ctx, base, chemin, mobile, erreurs_pages, externes)
            print(f"2. pages : {len(chemins)} × 2 affichages, {len(erreurs_pages)} erreurs, "
                  f"{len(externes)} incidents sur des ressources externes")
            for e in erreurs_pages[:40]:
                print("   ", e)
            for e in sorted(set(externes))[:10]:
                print("    (externe)", e)
            erreurs_cat, nb_cat = tester_catalogue(ctx, base)
            print(f"3. catalogue du portail : {nb_cat} vérifications, {len(erreurs_cat)} en échec")
            for e in erreurs_cat:
                print("   ", e)
            nav.close()
    finally:
        srv.shutdown()

    erreurs_dates = tester_dates()
    print(f"4. dates citées : {len(DATES_CITEES)} pages vérifiées, {len(erreurs_dates)} en écart")
    for e in erreurs_dates:
        print("   ", e)

    total = len(erreurs_liens) + len(erreurs_pages) + len(erreurs_cat) + len(erreurs_dates)
    etl.journaliser("05_rendus", "tests du site docs/ (liens, pages, catalogue, dates)", t0,
                    nb_liens + 2 * len(chemins) + nb_cat + len(DATES_CITEES),
                    "OK" if total == 0 else "ERREUR",
                    f"{total} échec(s) ; {len(set(externes))} incident(s) externe(s)" if total or externes else "")
    etl.ecrire_journal()
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
