"""Génère les pages « Données » du portail et les fichiers à télécharger, dans le style du portail (docs/assets/portail.css).

- docs/couches/index.html : catalogue des couches GeoJSON, d'après docs/couches/catalogue.json (02_export_web.py) ;
- docs/opendata/index.html : fiche du jeu open data, d'après datapackage.json et schema.json (scripts/04_analyses/08_export_opendata.py) ;
- docs/telechargements/ : projet QField zippé (horodatage fixe, archive reproductible) et modèles QGIS .model3 ;
- docs/.nojekyll : GitHub Pages sert les fichiers tels quels (pas de traitement Jekyll).

Usage : .venv/Scripts/python.exe scripts/05_rendus/09_pages_portail.py
Projet personnel – démonstration.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import zipfile
from html import escape
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DOCS = RACINE / "docs"
TELECHARGEMENTS = DOCS / "telechargements"
FICTIF = "DONNÉES FICTIVES – démonstration"
MENTION = "Projet personnel – démonstration"


def nombre(v: float, dec: int = 0) -> str:
    return f"{v:,.{dec}f}".replace(",", " ").replace(".", ",")


def taille(octets: int) -> str:
    return f"{nombre(octets / 1024, 0)} Ko" if octets < 1024 ** 2 else f"{nombre(octets / 1024 ** 2, 1)} Mo"


def page(titre: str, description: str, actif: str, corps: str) -> str:
    menu = [("../#cartes", "Cartes"), ("../#tableaux-de-bord", "Tableaux de bord"), ("../#recits", "Récits"),
            ("../methode/", "Méthode et procédures"), ("../#donnees", "Données")]
    liens = "\n".join(f'        <li><a href="{h}"{" aria-current=\"page\"" if l == actif else ""}>{l}</a></li>' for h, l in menu)
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(titre)}</title>
<meta name="description" content="{escape(description)}">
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
      <span class="marque-texte"><strong>Portfolio SIG – Montreuil</strong><span>{MENTION}</span></span>
    </a>
    <nav aria-label="Menu principal">
      <ul class="menu">
{liens}
      </ul>
    </nav>
  </div>
</header>
<main id="contenu">
{corps}
</main>
<footer class="pied">
  <div class="interieur">
    <span><strong>{MENTION}</strong> : ni la Ville de Montreuil ni Est Ensemble n'ont produit ces pages.</span>
    <span>Code : licence MIT.</span>
    <span>Données : Licence Ouverte 2.0 et ODbL (© les contributeurs d'OpenStreetMap).</span>
  </div>
</footer>
</body>
</html>
"""


def page_couches() -> str:
    cat = json.loads((DOCS / "couches" / "catalogue.json").read_text(encoding="utf-8"))
    lignes = []
    for c in cat["couches"]:
        href = "../" + c["fichier"]
        sources = "<br>".join(escape(f"{s['producteur']} – {s['jeu']} ({s['millesime']})") for s in c["sources"])
        nom = escape(c["titre"]) + (f' <span class="pastille fictif">{FICTIF}</span>' if c["fictif"] else "")
        lignes.append(
            f"<tr><td><a href=\"{escape(href)}\">{nom}</a><br><span style=\"color:var(--encre-3)\">{escape(c['description'])}</span></td>"
            f"<td>{escape(c['theme'])}</td><td class=\"nombre\">{nombre(c['nb_objets'])}</td><td class=\"nombre\">{taille(c['octets'])}</td>"
            f"<td><a href=\"{escape(c['url_licence'])}\">{escape(c['licence'])}</a><br>{escape(c['attribution'])}</td><td>{sources}</td>"
            f"<td><code title=\"SHA-256\">{c['sha256'][:12]}…</code></td></tr>")
    n, fictives = len(cat["couches"]), sum(c["fictif"] for c in cat["couches"])
    odbl = sum("ODbL" in c["licence"] for c in cat["couches"])
    corps = f"""  <h1 class="titre-section">Couches des cartes web</h1>
  <p class="intro">Fichiers GeoJSON (RFC 7946, EPSG:4326) servis par les cartes web, le tableau de bord et le récit. Ils sont générés depuis la base
    PostGIS du projet par <code>scripts/05_rendus/02_export_web.py</code>. Le détail lisible par une machine est dans
    <a href="catalogue.json">catalogue.json</a>.</p>
  <div class="chiffres">
    <div class="chiffre"><strong>{n}</strong><span>couches publiées</span></div>
    <div class="chiffre"><strong>{n - odbl}</strong><span>sous Licence Ouverte 2.0</span></div>
    <div class="chiffre"><strong>{odbl}</strong><span>sous ODbL (dérivées d'OpenStreetMap)</span></div>
    <div class="chiffre"><strong>{fictives}</strong><span>simulée : {FICTIF}</span></div>
  </div>
  <div class="tableau-defilant bloc" style="padding:0">
    <table class="donnees">
      <caption class="visuellement-masque">Couches publiées, licences et sources</caption>
      <thead><tr><th scope="col">Couche</th><th scope="col">Thème</th><th scope="col" class="nombre">Objets</th><th scope="col" class="nombre">Taille</th>
        <th scope="col">Licence et attribution</th><th scope="col">Sources (millésime)</th><th scope="col">Empreinte</th></tr></thead>
      <tbody>
{chr(10).join(lignes)}
      </tbody>
    </table>
  </div>
  <div class="bloc">
    <p>Les couches sous ODbL sont des bases de données dérivées d'OpenStreetMap. Leur réutilisation impose la même licence et la mention
      « © les contributeurs d'OpenStreetMap ». La couche de voirie combine des géométries réelles (Ville de Montreuil d'après APUR) et des
      attributs simulés : <strong>{FICTIF}</strong>.</p>
  </div>"""
    return page("Couches des cartes web – Portfolio SIG Montreuil",
                f"Catalogue des couches GeoJSON du portfolio SIG Montreuil : sources, licences, empreintes. {MENTION}.", "Données", corps)


def page_opendata() -> str:
    d = json.loads((DOCS / "opendata" / "datapackage.json").read_text(encoding="utf-8"))
    schema = json.loads((DOCS / "opendata" / "schema.json").read_text(encoding="utf-8"))
    geojson = json.loads((DOCS / "opendata" / "accidents_pietons_cyclistes_montreuil_2021_2025.geojson").read_text(encoding="utf-8"))
    props = [f["properties"] for f in geojson["features"]]
    n = len(props)
    pieton = sum(1 for p in props if (p.get("nb_pietons") or 0) > 0)
    velo = sum(1 for p in props if (p.get("nb_cyclistes") or 0) > 0)
    licence = d["licenses"][0]
    fichiers = [(r["path"], r.get("format", "").upper(), r.get("bytes"), r.get("hash", "").replace("sha256:", "")) for r in d["resources"]]
    for nom, fmt in [("schema.json", "Table Schema"), ("datapackage.json", "Data Package"),
                     ("accidents_pietons_cyclistes_montreuil.xml", "ISO 19115/19139")]:
        contenu = (DOCS / "opendata" / nom).read_bytes()
        fichiers.append((nom, fmt, len(contenu), hashlib.sha256(contenu).hexdigest()))
    lignes_f = "\n".join(f"<tr><td><a href=\"{escape(p)}\">{escape(p)}</a></td><td>{escape(f)}</td><td class=\"nombre\">{taille(b)}</td>"
                         f"<td><code>{h[:16]}…</code></td></tr>" for p, f, b, h in fichiers)
    lignes_c = "\n".join(
        f"<tr><td><code>{escape(c['name'])}</code></td><td>{escape(c.get('title', ''))}</td><td>{escape(c['type'])}</td>"
        f"<td>{escape(c.get('description', ''))}</td></tr>" for c in schema["fields"])
    sources = "".join(f"<li><a href=\"{escape(s['path'])}\">{escape(s['title'])}</a></li>" for s in d["sources"])
    corps = f"""  <h1 class="titre-section">{escape(d['title'])}</h1>
  <p class="intro">{escape(d['description'])}</p>
  <div class="chiffres">
    <div class="chiffre"><strong>{nombre(n)}</strong><span>accidents corporels, 2021-2025</span></div>
    <div class="chiffre"><strong>{nombre(pieton)}</strong><span>avec au moins un piéton</span></div>
    <div class="chiffre"><strong>{nombre(velo)}</strong><span>avec au moins un cycliste</span></div>
    <div class="chiffre"><strong>{len(schema['fields'])}</strong><span>colonnes décrites (Table Schema)</span></div>
  </div>
  <div class="deux-colonnes">
    <div class="bloc">
      <h3>Licence et réutilisation</h3>
      <p><a href="{escape(licence['path'])}">{escape(licence['title'])}</a>. Toute réutilisation mentionne la source : ONISR (BAAC 2021-2025),
        Ville de Montreuil (quartiers), traitement : portfolio SIG Montreuil ({MENTION}).</p>
      <p>Version du {escape(d['version'])}. Système de coordonnées : WGS 84 (EPSG:4326). Mise à jour prévue : annuelle, à la publication des BAAC.</p>
    </div>
    <div class="bloc">
      <h3>Sources</h3>
      <ul>{sources}</ul>
      <p>Le contrôle de cohérence (comptes, doublons, emprise, schéma) est rejoué par <code>scripts/04_analyses/10_verification.py</code>.</p>
    </div>
  </div>
  <h2 class="titre-section" style="font-size:24px">Fichiers</h2>
  <div class="tableau-defilant bloc" style="padding:0">
    <table class="donnees"><caption class="visuellement-masque">Fichiers du jeu de données</caption>
      <thead><tr><th scope="col">Fichier</th><th scope="col">Format</th><th scope="col" class="nombre">Taille</th><th scope="col">SHA-256</th></tr></thead>
      <tbody>
{lignes_f}
      </tbody></table>
  </div>
  <h2 class="titre-section" style="font-size:24px">Colonnes</h2>
  <div class="tableau-defilant bloc" style="padding:0">
    <table class="donnees"><caption class="visuellement-masque">Colonnes du fichier CSV</caption>
      <thead><tr><th scope="col">Colonne</th><th scope="col">Libellé</th><th scope="col">Type</th><th scope="col">Description</th></tr></thead>
      <tbody>
{lignes_c}
      </tbody></table>
  </div>"""
    return page(f"{d['title']} – Portfolio SIG Montreuil", f"Jeu de données ouvert : {d['title']}. {MENTION}.", "Données", corps)


def zip_reproductible(dossier: Path, cible: Path) -> int:
    """Archive à horodatage fixe et ordre trié : deux exécutions sur les mêmes fichiers donnent la même archive."""
    with zipfile.ZipFile(cible, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(p for p in dossier.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(f"{dossier.name}/{f.relative_to(dossier).as_posix()}", date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, f.read_bytes())
        z.writestr(zipfile.ZipInfo(f"{dossier.name}/DCIM/", date_time=(2026, 1, 1, 0, 0, 0)), b"")
    return cible.stat().st_size


def main() -> int:
    (DOCS / "couches" / "index.html").write_text(page_couches(), encoding="utf-8")
    (DOCS / "opendata" / "index.html").write_text(page_opendata(), encoding="utf-8")
    TELECHARGEMENTS.mkdir(exist_ok=True)
    o = zip_reproductible(RACINE / "qfield" / "releve_voirie_DONNEES_FICTIVES",
                          TELECHARGEMENTS / "qfield_releve_voirie_DONNEES_FICTIVES.zip")
    v = zip_reproductible(RACINE / "qfield" / "inventaire_stationnement_velo",
                          TELECHARGEMENTS / "qfield_inventaire_stationnement_velo.zip")
    for m in ("zone_desserte_a_pied.model3", "preparation_couche.model3"):
        shutil.copy2(RACINE / "qgis" / "modeles" / m, TELECHARGEMENTS / m)
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")
    print(f"pages : docs/couches/index.html, docs/opendata/index.html ; téléchargements : QField chaussées {taille(o)}, "
          f"QField stationnement vélo {taille(v)}, 2 modèles QGIS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
