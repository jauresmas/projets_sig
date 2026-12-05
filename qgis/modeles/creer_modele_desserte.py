"""Construit le modèle graphique QGIS « Zone de desserte à pied » (équivalent ModelBuilder + Network Analyst).

Le modèle est écrit par script pour rester versionné et reproductible ; il s'ouvre ensuite dans le Concepteur de modèles
de QGIS (Traitement > Concepteur de modèles > Ouvrir).

Chaîne : zone de desserte sur le réseau piéton depuis des points de destination (équipements, entrées de parc…) →
tampon fusionné autour des tronçons atteints → point à l'intérieur de chaque bâtiment → bâtiments desservis.
Il reproduit en version « bureau » le calcul pgRouting du cas d'usage 4 (sport des 6-17 ans à 500 m) ; le script
scripts/05_rendus/07_modele_desserte.py l'exécute et compare les deux méthodes bâtiment par bâtiment.

Exécution (Python de QGIS, profil temporaire : le profil de l'utilisateur n'est ni lu ni modifié) :
  "C:\\Program Files\\QGIS 3.34.12\\bin\\python-qgis-ltr.bat" qgis/modeles/creer_modele_desserte.py
Produit : qgis/modeles/zone_desserte_a_pied.model3 et docs/img/modele_zone_desserte.svg/.png.
Projet personnel – démonstration.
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
    QgsApplication, QgsProcessing, QgsProcessingContext, QgsProcessingModelAlgorithm, QgsProcessingModelChildAlgorithm,
    QgsProcessingModelChildParameterSource as Src, QgsProcessingModelGroupBox, QgsProcessingModelOutput,
    QgsProcessingModelParameter, QgsProcessingParameterDistance, QgsProcessingParameterFeatureSource,
)
from qgis.PyQt.QtCore import QPointF, QRectF, QSizeF  # noqa: E402
from qgis.PyQt.QtGui import QColor, QImage, QPainter  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "qgis" / "modeles" / "zone_desserte_a_pied.model3"
IMAGES = RACINE / "docs" / "img"

app = QgsApplication([], True, tempfile.mkdtemp(prefix="qgis_profil_sig_M_"))
app.initQgis()
from qgis.analysis import QgsNativeAlgorithms  # noqa: E402

QgsApplication.processingRegistry().addProvider(QgsNativeAlgorithms())

m = QgsProcessingModelAlgorithm("Zone de desserte à pied", "sig_M", "sig_M")
m.setHelpContent({
    "ALG_DESC": ("Calcule la zone desservie à pied depuis des points de destination, en suivant le réseau piéton "
                 "(et non à vol d'oiseau), puis sélectionne les bâtiments desservis. Données en Lambert-93 (EPSG:2154). "
                 "Équivalent d'un modèle ModelBuilder utilisant la zone de desserte de Network Analyst. "
                 "Projet personnel – démonstration."),
    "ALG_CREATOR": "Projet personnel – démonstration (portfolio SIG Montreuil)",
    "ALG_VERSION": "1.0",
    "reseau": "Réseau piéton (lignes), topologie nœud à nœud : ici mobilite.reseau_pieton_arc (OpenStreetMap, ODbL).",
    "destinations": "Points de destination : équipements sportifs en accès libre, entrées de parcs, écoles…",
    "batiments": "Bâtiments ou logements (points ou polygones) ; un point intérieur à chaque objet est testé.",
    "distance": "Distance maximale à parcourir sur le réseau, en mètres (500 m pour le sport des 6-17 ans, 300 m pour les espaces verts).",
    "tampon": "Largeur de la bande autour des tronçons atteints où un bâtiment est considéré comme desservi (accès depuis la rue).",
})


# Décalage horizontal de tout le modèle : le Concepteur de modèles de QGIS ne montre rien à gauche de l'origine,
# et les commentaires, placés à gauche des étapes, y seraient coupés. Bord gauche du modèle à x = 45.
DX = 250


def parametre(param, x: float, y: float) -> None:
    p = QgsProcessingModelParameter(param.name())
    p.setPosition(QPointF(x + DX, y))
    p.setSize(QSizeF(250, 32))
    p.setDescription(param.description())
    m.addModelParameter(param, p)


parametre(QgsProcessingParameterFeatureSource("reseau", "Réseau piéton (lignes)", [QgsProcessing.TypeVectorLine]), 140, 40)
parametre(QgsProcessingParameterFeatureSource("destinations", "Points de destination", [QgsProcessing.TypeVectorPoint]), 440, 40)
distance = QgsProcessingParameterDistance("distance", "Distance à pied maximale (m)", 500, "reseau", False, 10, 5000)
parametre(distance, 760, 40)
tampon = QgsProcessingParameterDistance("tampon", "Bande d'accès autour des rues (m)", 30, "reseau", False, 0, 200)
parametre(tampon, 760, 200)
parametre(QgsProcessingParameterFeatureSource("batiments", "Bâtiments ou logements", [QgsProcessing.TypeVectorAnyGeometry]), 760, 420)


def enfant(id_: str, algo: str, description: str, x: float, y: float, sources: dict, commentaire: str = ""):
    c = QgsProcessingModelChildAlgorithm(algo)
    c.setChildId(id_)
    c.setDescription(description)
    c.setPosition(QPointF(x + DX, y))
    c.setSize(QSizeF(280, 32))
    for nom, src in sources.items():
        c.addParameterSources(nom, [src])
    if commentaire:
        c.comment().setDescription(commentaire)
        c.comment().setPosition(QPointF(x + DX - 350, y))
        c.comment().setSize(QSizeF(250, 54))
    m.addChildAlgorithm(c)
    return c


enfant("desserte", "native:serviceareafromlayer", "1. Zone de desserte sur le réseau", 270, 160,
       {"INPUT": Src.fromModelParameter("reseau"),
        "START_POINTS": Src.fromModelParameter("destinations"),
        "STRATEGY": Src.fromStaticValue(0),            # plus court chemin (distance)
        "DEFAULT_DIRECTION": Src.fromStaticValue(2),   # piétons : tous les tronçons dans les deux sens
        "TOLERANCE": Src.fromStaticValue(0.5),         # tolérance topologique (m)
        "TRAVEL_COST2": Src.fromModelParameter("distance"),
        "INCLUDE_BOUNDS": Src.fromStaticValue(False)},
       "Network Analyst : Service Area. Point de départ accroché au tronçon le plus proche")
enfant("bande", "native:buffer", "2. Bande d'accès fusionnée", 270, 260,
       {"INPUT": Src.fromChildOutput("desserte", "OUTPUT_LINES"),
        "DISTANCE": Src.fromModelParameter("tampon"),
        "SEGMENTS": Src.fromStaticValue(8),
        "END_CAP_STYLE": Src.fromStaticValue(0),
        "DISSOLVE": Src.fromStaticValue(True)},
       "Tampon fusionné autour des tronçons atteints (Buffer, Dissolve)")
enfant("points", "native:pointonsurface", "3. Point intérieur des bâtiments", 270, 380,
       {"INPUT": Src.fromModelParameter("batiments"), "ALL_PARTS": Src.fromStaticValue(False)},
       "Feature To Point (Inside)")
enfant("desservis", "native:extractbylocation", "4. Bâtiments desservis", 270, 490,
       {"INPUT": Src.fromChildOutput("points", "OUTPUT"),
        "PREDICATE": Src.fromStaticValue([0]),
        "INTERSECT": Src.fromChildOutput("bande", "OUTPUT")},
       "Select Layer By Location : intersecte la zone desservie")


def sortie(child: str, nom: str, libelle: str, x: float, y: float) -> None:
    s = QgsProcessingModelOutput(nom, libelle)
    s.setChildId(child)
    s.setChildOutputName("OUTPUT")
    s.setPosition(QPointF(x + DX, y))
    s.setSize(QSizeF(250, 32))
    c = m.childAlgorithm(child)
    sorties = c.modelOutputs()
    sorties[nom] = s
    c.setModelOutputs(sorties)
    m.setChildAlgorithm(c)


sortie("bande", "zone_desservie", "Zone desservie", 760, 310)
sortie("desservis", "batiments_desservis", "Batiments desservis", 270, 600)  # ASCII : QGIS dérive le nom du libellé

boite = QgsProcessingModelGroupBox("Réseau")
boite.setPosition(QPointF(270 + DX, 195))  # haut du cadre au-dessus de l'entrée de l'étape 1 : titre lisible
boite.setSize(QSizeF(340, 230))
boite.setColor(QColor(240, 230, 140, 90))
boite.setDescription("Analyse de réseau")
v = boite.toVariant()  # identifiant fixe, dérivé du nom du modèle : QGIS le tire sinon au hasard à chaque exécution
v["uuid"] = "{" + str(uuid.uuid5(uuid.NAMESPACE_URL, "sig_M/qgis/modeles/zone_desserte_a_pied/groupe")) + "}"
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
    svg_chemin = IMAGES / "modele_zone_desserte.svg"
    gen = QSvgGenerator()
    gen.setFileName(str(svg_chemin))
    gen.setSize(cadre.size().toSize())
    gen.setViewBox(QRectF(0, 0, cadre.width(), cadre.height()))
    gen.setTitle("Modèle QGIS – zone de desserte à pied (Projet personnel – démonstration)")
    p = QPainter(gen)
    scene.render(p, QRectF(0, 0, cadre.width(), cadre.height()), cadre)
    p.end()
    img = QImage(int(cadre.width() * 2), int(cadre.height() * 2), QImage.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    scene.render(p, QRectF(0, 0, img.width(), img.height()), cadre)
    p.end()
    png_chemin = IMAGES / "modele_zone_desserte.png"
    img.save(str(png_chemin))
    print(f"schéma écrit : {svg_chemin.relative_to(RACINE)}, {png_chemin.relative_to(RACINE)}")
except Exception as exc:  # le schéma est un plus : le modèle reste utilisable sans lui
    print(f"schéma non produit : {exc}")

app.exitQgis()
