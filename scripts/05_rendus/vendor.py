"""Télécharge les bibliothèques et polices des pages web dans docs/vendor/ (versions et empreintes figées).

Les pages de GitHub Pages n'appellent ainsi aucun CDN ni Google Fonts à l'exécution. Chaque fichier est vérifié
contre l'empreinte SHA-256 publiée par jsDelivr (API data.jsdelivr.com) et inscrit dans docs/vendor/MANIFEST.json.
Un fichier déjà présent avec la bonne empreinte n'est pas retéléchargé.

  .venv/Scripts/python.exe scripts/05_rendus/vendor.py

Licences : MapLibre GL JS (BSD-3-Clause), Apache ECharts (Apache-2.0), Nunito Sans et Noto Serif (SIL OFL 1.1),
fichiers de licence copiés à côté des bibliothèques. Projet personnel – démonstration.
"""
from __future__ import annotations

import base64
import hashlib
import json
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "docs" / "vendor"
CDN = "https://cdn.jsdelivr.net/npm/"

# (paquet@version, fichier dans le paquet, destination, sha256 base64 publiée par jsDelivr)
FICHIERS = [
    ("maplibre-gl@5.24.1", "dist/maplibre-gl.js", "maplibre-gl/maplibre-gl.js", "qcniqjbU1bY7Ex8nwScvGiiIPu7MDt3R4Nv65AM7x8k="),
    ("maplibre-gl@5.24.1", "dist/maplibre-gl.css", "maplibre-gl/maplibre-gl.css", "qx5w1Z7EBGW65+cDDaLzzPKBM/1QLmK9WY7vut/XpzI="),
    ("maplibre-gl@5.24.1", "LICENSE.txt", "maplibre-gl/LICENSE.txt", "7l/AWgZ36vaWAdLH2w2ezWzCfDq8HQczvJ7TRwfPjvI="),
    ("echarts@5.6.0", "dist/echarts.min.js", "echarts/echarts.min.js", "v0oiNSTkC3fDBL7GfhIiz1UfFIgM9Cxp3ARlWOEcB7E="),
    ("echarts@5.6.0", "LICENSE", "echarts/LICENSE", "Y0KTg1tDpt0glPo5GCo9mmucpDt/25rDVOgDevKjCTo="),
    ("echarts@5.6.0", "NOTICE", "echarts/NOTICE", "+pmsOvhZ0OExZpBtxTpzrTSgiJjaforoNAcnVJbp4ww="),
    ("@fontsource-variable/nunito-sans@5.3.0", "files/nunito-sans-latin-wght-normal.woff2",
     "polices/nunito-sans-latin-wght-normal.woff2", "KeOJBJaESp6oGXXFJ3HFh8hytOsxcCZCLRmVuI0htX0="),
    ("@fontsource-variable/nunito-sans@5.3.0", "files/nunito-sans-latin-wght-italic.woff2",
     "polices/nunito-sans-latin-wght-italic.woff2", "iQTZU3JrQ97RoWv9QzmDJdI4LdUHgMEPGNBI4Oc/hKg="),
    ("@fontsource-variable/nunito-sans@5.3.0", "LICENSE", "polices/LICENSE-nunito-sans.txt", "ZjLmxF/MGMwDkJoKU9hOl3UYXgYgP/gNY2fPk5Wbkag="),
    ("@fontsource/noto-serif@5.3.0", "files/noto-serif-latin-400-normal.woff2",
     "polices/noto-serif-latin-400-normal.woff2", "TAy+PuxQ0mB1TWgcF+4q9JpD1/2TzkKHf2ZfyxqIm4c="),
    ("@fontsource/noto-serif@5.3.0", "files/noto-serif-latin-700-normal.woff2",
     "polices/noto-serif-latin-700-normal.woff2", "DQtEB2DJPm/sRArUONEM6mxwNnoPXs/PoVzvCoXGcJM="),
    ("@fontsource/noto-serif@5.3.0", "files/noto-serif-latin-400-italic.woff2",
     "polices/noto-serif-latin-400-italic.woff2", "pzhvdy3iW2KjpEn6XZ8+CZFrZc9qbfxS9aEDwnb+4Vc="),
    ("@fontsource/noto-serif@5.3.0", "LICENSE", "polices/LICENSE-noto-serif.txt", "RdVFRpEiNIuRa/pNNi9pHD9/OvcWn9RvkghFyul5I98="),
]

POLICES_CSS = """/* Polices auto-hébergées (SIL Open Font License 1.1) – voir LICENSE-*.txt. Projet personnel – démonstration. */
@font-face { font-family: "Nunito Sans"; font-style: normal; font-display: swap; font-weight: 200 1000;
  src: url("nunito-sans-latin-wght-normal.woff2") format("woff2-variations"); }
@font-face { font-family: "Nunito Sans"; font-style: italic; font-display: swap; font-weight: 200 1000;
  src: url("nunito-sans-latin-wght-italic.woff2") format("woff2-variations"); }
@font-face { font-family: "Noto Serif"; font-style: normal; font-display: swap; font-weight: 400;
  src: url("noto-serif-latin-400-normal.woff2") format("woff2"); }
@font-face { font-family: "Noto Serif"; font-style: normal; font-display: swap; font-weight: 700;
  src: url("noto-serif-latin-700-normal.woff2") format("woff2"); }
@font-face { font-family: "Noto Serif"; font-style: italic; font-display: swap; font-weight: 400;
  src: url("noto-serif-latin-400-italic.woff2") format("woff2"); }
"""


def empreinte(donnees: bytes) -> str:
    return base64.b64encode(hashlib.sha256(donnees).digest()).decode()


def main() -> None:
    manifeste = []
    for paquet, chemin, dest, attendu in FICHIERS:
        cible = SORTIE / dest
        if cible.exists() and empreinte(cible.read_bytes()) == attendu:
            statut = "déjà présent"
        else:
            url = CDN + paquet + "/" + chemin
            with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310 (URL figée ci-dessus)
                donnees = r.read()
            if empreinte(donnees) != attendu:
                raise RuntimeError(f"empreinte inattendue pour {url}")
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_bytes(donnees)
            statut = "téléchargé"
        manifeste.append({"paquet": paquet, "source": CDN + paquet + "/" + chemin, "fichier": dest,
                          "octets": cible.stat().st_size, "sha256": attendu})
        print(f"{statut:13} {dest} ({cible.stat().st_size:,} o)".replace(",", " "))
    (SORTIE / "polices" / "polices.css").write_text(POLICES_CSS, encoding="utf-8")
    (SORTIE / "MANIFEST.json").write_text(json.dumps(manifeste, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
