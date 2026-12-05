"""Construit le modèle graphique QGIS « Préparation d'une couche pour sig_M » (équivalent ModelBuilder).

Le modèle est écrit par script pour rester versionné et reproductible : on ne le dessine pas à la main.
Il s'ouvre ensuite normalement dans le Concepteur de modèles de QGIS (Traitement > Concepteur de modèles > Ouvrir).

Chaîne : reprojection en Lambert-93 → réparation des géométries → extraction sur l'emprise d'étude →
suppression des géométries en double → champ « source » (identifiant ref.source) → champ « date_import ».

Exécution (Python de QGIS, profil QGIS isolé dans un dossier temporaire : le profil de l'utilisateur n'est pas touché) :
  "C:\\Program Files\\QGIS 3.34.12\\bin\\python-qgis-ltr.bat" qgis/modeles/creer_modele_preparation.py
Produit : qgis/modeles/preparation_couche.model3 et docs/img/modele_preparation_couche.svg/.png (schéma du modèle).
"""
from __future__ import annotations

import os
import sys
import tempfile
import uuid
from pathlib import Path

# Ordre des attributs XML du .model3 stable d'une exécution à l'autre (Qt le tire sinon au hasard) : le fichier
# versionné ne change que si le modèle change.
os.environ["QT_HASH_SEED"] = "0"

from qgis.core import (  # noqa: E402
    QgsApplication, QgsCoordinateReferenceSystem, QgsProcessing, QgsProcessingContext,
    QgsProcessingModelAlgorithm, QgsProcessingModelChildAlgorithm, QgsProcessingModelChildParameterSource as Src,
    QgsProcessingModelGroupBox, QgsProcessingModelOutput, QgsProcessingModelParameter,
    QgsProcessingParameterFeatureSource, QgsProcessingParameterString,
)
from qgis.PyQt.QtCore import QPointF, QRectF, QSizeF  # noqa: E402
from qgis.PyQt.QtGui import QColor, QImage, QPainter  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "qgis" / "modeles" / "preparation_couche.model3"
IMAGES = RACINE / "docs" / "img"

profil = tempfile.mkdtemp(prefix="qgis_profil_sig_M_")
app = QgsApplication([], True, profil)
app.initQgis()
from qgis.analysis import QgsNativeAlgorithms  # noqa: E402

QgsApplication.processingRegistry().addProvider(QgsNativeAlgorithms())

m = QgsProcessingModelAlgorithm("Préparation d'une couche pour sig_M", "sig_M", "sig_M")
m.setHelpContent({
    "ALG_DESC": ("Prépare une couche source avant son chargement dans la base sig_M : reprojection en "
                 "Lambert-93 (EPSG:2154), réparation des géométries, extraction sur l'emprise d'étude (Montreuil + 500 m), "
                 "suppression des géométries en double, ajout des champs « source » et « date_import ». "
                 "Équivalent d'un modèle ModelBuilder ; exécutable en ligne de commande avec qgis_process. "
                 "Projet personnel – démonstration."),
    "ALG_CREATOR": "Projet personnel – démonstration (portfolio SIG Montreuil)",
    "ALG_VERSION": "1.0",
    "couche_source": "Couche vectorielle à préparer, dans n'importe quel système de coordonnées.",
    "emprise": "Polygone de l'emprise d'étude (data/interim/emprise.gpkg, couche emprise_montreuil_500m).",
    "identifiant_source": "Identifiant de la source dans ref.source (ex. osm_arbres) ; il est écrit dans le champ « source ».",
})


# Décalage horizontal de tout le modèle : le Concepteur de modèles de QGIS ne montre rien à gauche de l'origine,
# et les commentaires, placés à gauche des étapes, y seraient coupés. Bord gauche du modèle à x = 40.
DX = 300


def parametre(param, x: float, y: float, description: str = "") -> None:
    p = QgsProcessingModelParameter(param.name())
    p.setPosition(QPointF(x + DX, y))
    p.setSize(QSizeF(290, 32))
    p.setDescription(description or param.description())
    m.addModelParameter(param, p)


parametre(QgsProcessingParameterFeatureSource("couche_source", "Couche source",
                                              [QgsProcessing.TypeVectorAnyGeometry]), 200, 40)
parametre(QgsProcessingParameterFeatureSource("emprise", "Emprise d'étude (polygone)",
                                              [QgsProcessing.TypeVectorPolygon]), 560, 390)
parametre(QgsProcessingParameterString("identifiant_source", "Identifiant de la source (ref.source.id)"), 560, 610)


def enfant(id_: str, algo: str, description: str, x: float, y: float, sources: dict, commentaire: str = ""):
    c = QgsProcessingModelChildAlgorithm(algo)
    c.setChildId(id_)
    c.setDescription(description)
    c.setPosition(QPointF(x + DX, y))
    c.setSize(QSizeF(270, 32))
    for nom, src in sources.items():
        c.addParameterSources(nom, [src])
    if commentaire:
        c.comment().setDescription(commentaire)
        c.comment().setPosition(QPointF(x + DX - 340, y))  # commentaires à gauche, paramètres à droite
        c.comment().setSize(QSizeF(240, 50))
    m.addChildAlgorithm(c)
    return c


enfant("reprojeter", "native:reprojectlayer", "1. Reprojeter en Lambert-93", 200, 150,
       {"INPUT": Src.fromModelParameter("couche_source"),
        "TARGET_CRS": Src.fromStaticValue(QgsCoordinateReferenceSystem("EPSG:2154"))},
       "Stockage et traitements en EPSG:2154 (convention du projet)")
enfant("reparer", "native:fixgeometries", "2. Réparer les géométries", 200, 280,
       {"INPUT": Src.fromChildOutput("reprojeter", "OUTPUT")},
       "Équivalent de « Réparer la géométrie » (ArcGIS)")
enfant("extraire", "native:extractbylocation", "3. Extraire sur l'emprise d'étude", 200, 390,
       {"INPUT": Src.fromChildOutput("reparer", "OUTPUT"),
        "PREDICATE": Src.fromStaticValue([0]),
        "INTERSECT": Src.fromModelParameter("emprise")},
       "Prédicat : intersecte l'emprise Montreuil + 500 m")
enfant("dedoublonner", "native:deleteduplicategeometries", "4. Supprimer les géométries en double", 200, 500,
       {"INPUT": Src.fromChildOutput("extraire", "OUTPUT")},
       "Le nombre de doublons supprimés est renvoyé (DUPLICATE_COUNT)")
enfant("champ_source", "native:fieldcalculator", "5. Ajouter le champ source", 200, 610,
       {"INPUT": Src.fromChildOutput("dedoublonner", "OUTPUT"),
        "FIELD_NAME": Src.fromStaticValue("source"),
        "FIELD_TYPE": Src.fromStaticValue(2),
        "FIELD_LENGTH": Src.fromStaticValue(80),
        "FIELD_PRECISION": Src.fromStaticValue(0),
        "FORMULA": Src.fromExpression("char(39) || @identifiant_source || char(39)")},
       "Traçabilité : clé étrangère vers ref.source")
horodater = enfant("horodater", "native:fieldcalculator", "6. Ajouter la date d'import", 200, 720,
                   {"INPUT": Src.fromChildOutput("champ_source", "OUTPUT"),
                    "FIELD_NAME": Src.fromStaticValue("date_import"),
                    "FIELD_TYPE": Src.fromStaticValue(5),
                    "FIELD_LENGTH": Src.fromStaticValue(0),
                    "FIELD_PRECISION": Src.fromStaticValue(0),
                    "FORMULA": Src.fromStaticValue("now()")},
                   "Horodatage du chargement (colonne date_import)")

sortie = QgsProcessingModelOutput("couche_de_sortie", "Couche de sortie")  # QGIS dérive le nom du paramètre du libellé : rester en ASCII
sortie.setChildId("horodater")
sortie.setChildOutputName("OUTPUT")
sortie.setPosition(QPointF(200 + DX, 830))
sortie.setSize(QSizeF(270, 32))
horodater = m.childAlgorithm("horodater")
horodater.setModelOutputs({"couche_de_sortie": sortie})
m.setChildAlgorithm(horodater)

boite = QgsProcessingModelGroupBox("Contrôles géométriques")
boite.setPosition(QPointF(200 + DX, 378))
boite.setSize(QSizeF(330, 340))
boite.setColor(QColor(225, 177, 170, 90))
boite.setDescription("Contrôles géométriques")
v = boite.toVariant()  # identifiant fixe, dérivé du nom du modèle : QGIS le tire sinon au hasard à chaque exécution
v["uuid"] = "{" + str(uuid.uuid5(uuid.NAMESPACE_URL, "sig_M/qgis/modeles/preparation_couche/groupe")) + "}"
boite.loadVariant(v)
m.addGroupBox(boite)

m.updateDestinationParameters()

anomalies = []
for cid in m.childAlgorithms():
    ok, problemes = m.validateChildAlgorithm(cid)
    if not ok:
        anomalies.append(f"{cid} : {'; '.join(problemes)}")
if anomalies:
    sys.exit("Modèle invalide :\n" + "\n".join(anomalies))

SORTIE.parent.mkdir(parents=True, exist_ok=True)
if not m.toFile(str(SORTIE)):
    sys.exit(f"Écriture impossible : {SORTIE}")
print(f"modèle écrit : {SORTIE.relative_to(RACINE)}")
print("paramètres :", ", ".join(p.name() for p in m.parameterDefinitions()))

# ---------------------------------------------------------------- schéma du modèle (SVG + PNG) pour la documentation
try:
    from qgis.gui import QgsModelGraphicsScene
    from qgis.PyQt.QtSvg import QSvgGenerator

    scene = QgsModelGraphicsScene()
    scene.setModel(m)
    scene.createItems(m, QgsProcessingContext())
    cadre = scene.itemsBoundingRect().adjusted(-20, -20, 20, 20)
    IMAGES.mkdir(parents=True, exist_ok=True)
    svg_chemin = IMAGES / "modele_preparation_couche.svg"
    gen = QSvgGenerator()
    gen.setFileName(str(svg_chemin))
    gen.setSize(cadre.size().toSize())
    gen.setViewBox(QRectF(0, 0, cadre.width(), cadre.height()))
    gen.setTitle("Modèle QGIS – préparation d'une couche (Projet personnel – démonstration)")
    p = QPainter(gen)
    scene.render(p, QRectF(0, 0, cadre.width(), cadre.height()), cadre)
    p.end()
    echelle = 2
    img = QImage(int(cadre.width() * echelle), int(cadre.height() * echelle), QImage.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    scene.render(p, QRectF(0, 0, img.width(), img.height()), cadre)
    p.end()
    png_chemin = IMAGES / "modele_preparation_couche.png"
    img.save(str(png_chemin))
    print(f"schéma écrit : {svg_chemin.relative_to(RACINE)}, {png_chemin.relative_to(RACINE)}")
except Exception as exc:  # le schéma est un plus : le modèle reste utilisable sans lui
    print(f"schéma non produit : {exc}")

app.exitQgis()
