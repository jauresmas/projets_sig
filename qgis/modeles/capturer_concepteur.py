"""Captures du Concepteur de modèles de QGIS (modeleur graphique, équivalent de ModelBuilder), un modèle par image.

La vraie fenêtre du Concepteur de modèles est ouverte, en français, avec le modèle chargé, puis capturée. Les panneaux
latéraux (entrées, algorithmes, propriétés, historique) sont masqués : le menu et la barre d'outils restent, et le
modèle occupe toute la largeur, lisible une fois réduit sur une page ou une diapositive. La fenêtre n'est jamais
affichée à l'écran (attribut Qt WA_DontShowOnScreen). Le QGIS de l'utilisateur n'est pas touché : le script
tourne dans un processus à part, avec un profil QGIS temporaire.

Exécution :
  "C:\\Program Files\\QGIS 3.34.12\\bin\\python-qgis-ltr.bat" qgis/modeles/capturer_concepteur.py
Produit : docs/img/captures/concepteur-desserte.png et docs/img/captures/concepteur-preparation.png.
À relancer après chaque modification d'un modèle (qgis/modeles/creer_modele_*.py).
Projet personnel – démonstration.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

# Rendu net : Qt dessine la fenêtre à l'échelle 1,5 (texte mis en page à cette résolution, pas une image agrandie).
os.environ["QT_SCALE_FACTOR"] = "1.5"

from qgis.core import QgsApplication, QgsProcessingModelAlgorithm  # noqa: E402
from qgis.PyQt.QtCore import QLibraryInfo, QLocale, QRectF, Qt, QTranslator  # noqa: E402
from qgis.PyQt.QtWidgets import QDockWidget  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
SORTIES = RACINE / "docs" / "img" / "captures"
MODELES = [  # (fichier du modèle, image produite)
    ("zone_desserte_a_pied.model3", "concepteur-desserte.png"),
    ("preparation_couche.model3", "concepteur-preparation.png"),
]
LARGEUR, HAUTEUR = 1280, 760  # taille logique (hauteur minimale de la fenêtre), soit 1920 × 1140 pixels à l'échelle 1,5

app = QgsApplication([], True, tempfile.mkdtemp(prefix="qgis_profil_sig_M_"))
app.initQgis()

# Interface en français, comme sur un poste configuré en français : traductions de QGIS et de Qt, installées avant la
# création de la fenêtre.
QLocale.setDefault(QLocale(QLocale.French, QLocale.France))
traducteurs = []
for nom, dossiers in (("qgis_fr", [QgsApplication.i18nPath()]),
                      ("qt_fr", [QLibraryInfo.location(QLibraryInfo.TranslationsPath),
                                 str(Path(QgsApplication.prefixPath()).parent / "qt5" / "translations")])):
    traducteur = QTranslator()
    if any(traducteur.load(nom, d) for d in dossiers):
        app.installTranslator(traducteur)
        traducteurs.append(traducteur)
    else:
        sys.exit(f"traduction introuvable : {nom} ({', '.join(dossiers)})")
sys.path.append(str(Path(QgsApplication.pkgDataPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
from processing.modeler.ModelerDialog import ModelerDialog  # noqa: E402

Processing.initialize()
SORTIES.mkdir(parents=True, exist_ok=True)

erreurs = []
for fichier, image in MODELES:
    modele = QgsProcessingModelAlgorithm()
    if not modele.fromFile(str(RACINE / "qgis" / "modeles" / fichier)):
        erreurs.append(f"lecture impossible : {fichier}")
        continue
    fenetre = ModelerDialog.create(modele)
    fenetre.setAttribute(Qt.WA_DontShowOnScreen, True)
    for panneau in fenetre.findChildren(QDockWidget):
        panneau.hide()
    fenetre.resize(LARGEUR, HAUTEUR)
    fenetre.show()
    for _ in range(5):
        app.processEvents()
    # cadrage sur le modèle entier, centré, avec une marge (équivalent de « Zoom sur l'ensemble »)
    scene = fenetre.view().scene()
    cadre = scene.itemsBoundingRect().adjusted(-30, -30, 30, 30)
    scene.setSceneRect(cadre)  # sinon la vue reste calée en haut à gauche du canevas
    fenetre.view().fitInView(QRectF(cadre), Qt.KeepAspectRatio)
    for _ in range(5):
        app.processEvents()
    chemin = SORTIES / image
    if not fenetre.grab().save(str(chemin)):
        erreurs.append(f"écriture impossible : {chemin}")
    else:
        print(f"capture écrite : {chemin.relative_to(RACINE).as_posix()}")
    fenetre.setWindowModified(False)  # pas de question « enregistrer les modifications ? » à la fermeture
    fenetre.close()
    app.processEvents()

app.exitQgis()
if erreurs:
    sys.exit("\n".join(erreurs))
