"""Captures des rendus web, miniatures du catalogue et planches « gabarit d'origine | notre version ».

Chrome est piloté par Playwright sur un petit serveur HTTP local lancé par le script (port libre, dossier docs/).
- docs/img/captures/<id>.jpg : rendus web à 1600 × 1000 px (format des grilles de gabarits) ;
- docs/img/miniatures/<id>.jpg : vignettes 490 × 400 px des fiches du portail (affichées en 245 × 200) ;
- docs/img/planches/planche_<n>_<id>.png : planches publiques (schéma redessiné | notre rendu), pour le support de présentation ;
- references/planches/planche_<n>_<id>_interne.png : mêmes planches avec la capture du gabarit d'origine.
  **Usage interne uniquement** : references/ est exclu du dépôt et du PowerPoint. Étape ignorée si references/ est absent.

Usage : .venv/Scripts/python.exe scripts/05_rendus/10_captures_portail.py
        .venv/Scripts/python.exe scripts/05_rendus/10_captures_portail.py --pages rapport-qualite,dictionnaire
        (captures de ces pages seulement : ni vignettes, ni portail, ni planches)
Projet personnel – démonstration.
"""
from __future__ import annotations

import argparse
import base64
import functools
import http.server
import mimetypes
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

RACINE = Path(__file__).resolve().parents[2]
DOCS = RACINE / "docs"
CAPTURES = DOCS / "img" / "captures"
MINIATURES = DOCS / "img" / "miniatures"
PLANCHES = DOCS / "img" / "planches"
INTERNE = RACINE / "references" / "planches"
LARGEUR, HAUTEUR = 1600, 1000

# id, chemin relatif à docs/, page cartographique (attendre le chargement des tuiles)
PAGES = [
    ("tableau-de-bord", "tableau-de-bord/", True),
    ("recit", "recit/", True),
    ("recit-chapitre", "recit/", True, 'section[data-chapitre="respirer"]'),  # récit avec sa carte (diaporama)
    ("carte-velo", "cartes/velo/?sans-accueil", True),
    ("carte-fraicheur", "cartes/fraicheur/?sans-accueil", True),
    ("couches", "couches/", False),
    ("opendata", "opendata/", False),
    ("metadonnees", "metadonnees/", False),
    ("methode", "methode/", False),
    ("procedures", "procedures/", False),
    ("guide", "guide/", False),
    ("rapport-qualite", "qualite/rapport_qualite.html", False),  # pour le support de présentation
    ("dictionnaire", "donnees/dictionnaire.html", False),
]
# vignette → (image source, ajustement, cadrage)
VIGNETTES = {
    "tableau-de-bord": (CAPTURES / "tableau-de-bord.jpg", "cover", "center"),
    "recit": (CAPTURES / "recit.jpg", "cover", "center"),
    "carte-velo": (CAPTURES / "carte-velo.jpg", "cover", "center"),
    "carte-fraicheur": (CAPTURES / "carte-fraicheur.jpg", "cover", "center"),
    "carte-imprimee-velo": (DOCS / "cartes-imprimees" / "velo_amenagements_chainons.png", "cover", "35% center"),
    "carte-imprimee-velo-candidats": (DOCS / "cartes-imprimees" / "velo_troncons_candidats.png", "cover", "35% center"),
    "carte-imprimee-espaces-verts": (DOCS / "cartes-imprimees" / "espaces_verts_acces_a_pied.png", "cover", "35% center"),
    "carte-imprimee-sport": (DOCS / "cartes-imprimees" / "sport_desserte_pauvrete.png", "cover", "35% center"),
    "carte-imprimee-voirie": (DOCS / "cartes-imprimees" / "voirie_priorites_DONNEES_FICTIVES.png", "cover", "35% center"),
    "atlas-quartiers": (RACINE / "cartes" / "exports" / "atlas" / "quartier_05.png", "cover", "40% center"),
    "modele-desserte": (DOCS / "img" / "modele_zone_desserte.png", "contain", "center"),
    "qfield": (DOCS / "img" / "qfield_apercu_carte.png", "cover", "center 35%"),
    "qfield-velo": (DOCS / "img" / "qfield_velo_apercu_carte.png", "cover", "center 40%"),
    "opendata": (CAPTURES / "opendata.jpg", "cover", "top left"),
    "couches": (CAPTURES / "couches.jpg", "cover", "top left"),
    "modele-donnees": (DOCS / "img" / "mcd_sig_M.png", "cover", "center"),
    "metadonnees": (CAPTURES / "metadonnees.jpg", "cover", "top left"),
}
# planche → capture du gabarit d'origine (références internes, non publiées)
CAPTURES_ORIGINE = {
    "carte-imprimee": RACINE / "references" / "montreuil" / "captures" / "mon_itineraires_cyclables_2022_p1.png",
    "carte-web": RACINE / "references" / "montreuil" / "captures" / "mon_02_wab_plan_canicule.png",
    "tableau-de-bord": RACINE / "references" / "est_ensemble" / "captures" / "ee_06_dashboard_occupation_sol.png",
    "recit": RACINE / "references" / "est_ensemble" / "captures" / "ee_07_storymap_eau_ville.png",
    "portail": RACINE / "references" / "est_ensemble" / "captures" / "ee_02_portail_applications.png",
}


class Silencieux(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # pas de journal d'accès
        pass


class ServeurLocal(http.server.ThreadingHTTPServer):
    request_queue_size = 128  # une page charge des dizaines de fichiers à la fois ; la file par défaut (5) en refuse


def demarrer_serveur():
    srv = ServeurLocal(("127.0.0.1", 0), functools.partial(Silencieux, directory=str(DOCS)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def uri_donnees(chemin: Path) -> str:
    type_ = mimetypes.guess_type(chemin.name)[0] or "image/png"
    return f"data:{type_};base64," + base64.b64encode(chemin.read_bytes()).decode()


def attendre_carte(page, delai: float = 60) -> bool:
    debut = time.time()
    while time.time() - debut < delai:
        if page.evaluate("() => !!(window.carte && typeof window.carte.loaded === 'function' && window.carte.loaded()"
                         " && window.carte.areTilesLoaded())"):
            return True
        time.sleep(0.5)
    return False


def attendre_images(page) -> None:
    page.evaluate("() => document.querySelectorAll('img[loading=lazy]').forEach((i) => { i.loading = 'eager'; })")
    page.wait_for_function("() => Array.from(document.images).every((i) => i.complete && i.naturalWidth > 0)", timeout=30000)


def capturer(ctx, base: str, ident: str, chemin: str, carte: bool, erreurs: list, defiler: str | None = None) -> None:
    page = ctx.new_page()
    page.on("pageerror", lambda e: erreurs.append(f"{ident} : {e}"))
    page.on("console", lambda m: erreurs.append(f"{ident} : {m.text}") if m.type == "error" else None)
    # « load » puis attente spécifique : les pages cartographiques chargent des tuiles en continu,
    # « networkidle » n'y est pas toujours atteint (ex. récit).
    page.goto(base + chemin, wait_until="load", timeout=90000)
    if carte:
        if not attendre_carte(page):
            erreurs.append(f"{ident} : tuiles non chargées après 60 s")
    else:
        try:
            page.wait_for_load_state("networkidle", timeout=30000)
        except Exception:
            pass  # page statique déjà chargée ; seules les requêtes tardives sont ignorées
    if defiler:  # descendre jusqu'à un chapitre : la carte du récit suit la lecture
        page.evaluate("(s) => document.querySelector(s).scrollIntoView({block: 'center'})", defiler)
        time.sleep(3.0)  # vol de la caméra (1,8 s)
        if carte and not attendre_carte(page):
            erreurs.append(f"{ident} : tuiles non chargées après défilement")
    time.sleep(2.0)  # fin des transitions (graphiques, caméra)
    page.screenshot(path=str(CAPTURES / f"{ident}.jpg"), type="jpeg", quality=82)
    page.close()


def vignette(ctx, ident: str, source: Path, ajustement: str, cadrage: str) -> None:
    page = ctx.new_page()
    page.set_viewport_size({"width": 490, "height": 400})
    page.set_content(f'<html><body style="margin:0;background:#FFFFFF"><img src="{uri_donnees(source)}" '
                     f'style="width:490px;height:400px;object-fit:{ajustement};object-position:{cadrage};display:block"></body></html>')
    attendre_images(page)
    page.screenshot(path=str(MINIATURES / f"{ident}.jpg"), type="jpeg", quality=85)
    page.close()


def planches(ctx, base: str, internes: bool) -> list[str]:
    page = ctx.new_page()
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(base + "gabarits/", wait_until="networkidle")
    attendre_images(page)
    produites = []
    sections = page.query_selector_all("section.planche")
    for n, s in enumerate(sections, start=1):
        ident = s.get_attribute("id").replace("planche-", "")
        if not internes:
            cible = PLANCHES / f"planche_{n}_{ident}.png"
            s.screenshot(path=str(cible))
        else:
            origine = CAPTURES_ORIGINE[ident]
            s.evaluate("""(s, uri) => {
                s.querySelector('.schema').innerHTML = '<img alt="" style="width:100%;height:100%;object-fit:contain;background:#FFF" src="' + uri + '">';
                s.querySelector('.panneau-titre').textContent = "Gabarit d'origine (capture – usage interne, ne pas diffuser)";
            }""", uri_donnees(origine))
            page.wait_for_timeout(300)
            cible = INTERNE / f"planche_{n}_{ident}_interne.png"
            s.screenshot(path=str(cible))
        produites.append(str(cible.relative_to(RACINE)))
    page.close()
    return produites


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pages", help="identifiants de pages séparés par des virgules : captures de ces pages seulement")
    args = ap.parse_args()
    choix = args.pages.split(",") if args.pages else None
    inconnus = set(choix or []) - {p[0] for p in PAGES}
    if inconnus:
        ap.error("pages inconnues : " + ", ".join(sorted(inconnus)))
    for d in (CAPTURES, MINIATURES, PLANCHES):
        d.mkdir(parents=True, exist_ok=True)
    srv, base = demarrer_serveur()
    erreurs: list[str] = []
    try:
        with sync_playwright() as p:
            nav = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            ctx = nav.new_context(viewport={"width": LARGEUR, "height": HAUTEUR}, locale="fr-FR", reduced_motion="reduce")
            pages = [p for p in PAGES if choix is None or p[0] in choix]
            for ident, chemin, carte, *defiler in pages:
                capturer(ctx, base, ident, chemin, carte, erreurs, *defiler)
            print(f"captures : {len(pages)} pages → {CAPTURES.relative_to(RACINE)}")
            if choix is not None:
                nav.close()
                return 1 if erreurs else 0
            for ident, (source, ajustement, cadrage) in VIGNETTES.items():
                vignette(ctx, ident, source, ajustement, cadrage)
            print(f"vignettes : {len(VIGNETTES)} → {MINIATURES.relative_to(RACINE)}")
            capturer(ctx, base, "portail", "", False, erreurs)  # après les vignettes, qu'il affiche
            print("planches publiques :", ", ".join(planches(ctx, base, internes=False)))
            if all(c.exists() for c in CAPTURES_ORIGINE.values()):
                INTERNE.mkdir(parents=True, exist_ok=True)
                print("planches internes (non publiées) :", ", ".join(planches(ctx, base, internes=True)))
            else:
                print("planches internes ignorées : captures de référence absentes (references/ n'est pas versionné)")
            nav.close()
    finally:
        srv.shutdown()
    if erreurs:
        print("erreurs de page :\n  " + "\n  ".join(erreurs[:20]))
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
