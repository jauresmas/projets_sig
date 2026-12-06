"""Construit et vérifie le projet QField « Inventaire du stationnement vélo » de Montreuil (données réelles).

Lancé par scripts/05_rendus/08_projet_qfield.py après l'export des données (Python de QGIS, profil temporaire) :
  "C:\\Program Files\\QGIS 3.34.12\\bin\\python-qgis-ltr.bat" qfield/creer_projet_stationnement_velo.py

Principe : la couche de référence montre ce que disent les sources (arceaux et Vélobox de la Ville, OpenStreetMap,
Vélib'), qui se recoupent et datent pour partie de 2016-2019. L'agent relève sur place ce qu'il constate dans une couche
d'inventaire, vide au départ. Chaque relevé est rattaché automatiquement à l'emplacement de référence le plus proche
(15 m au plus), ce qui donne au retour l'écart entre les sources et le terrain.

Produit qfield/inventaire_stationnement_velo/inventaire_stationnement_velo.qgs (chemins relatifs), puis
docs/img/qfield_velo_apercu_carte.png et docs/img/qfield_velo_formulaire.png. Le projet est relu et contrôlé.
Dernière ligne de sortie : RESULTAT={json}. Projet personnel – démonstration.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import tempfile
import urllib.parse
from datetime import date
from pathlib import Path

from qgis.core import (  # noqa: E402
    Qgis, QgsApplication, QgsAttributeEditorContainer, QgsAttributeEditorField, QgsCategorizedSymbolRenderer,
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsDefaultValue, QgsEditorWidgetSetup, QgsFeature,
    QgsFieldConstraints, QgsFillSymbol, QgsGeometry, QgsLayerMetadata, QgsMapRendererSequentialJob, QgsMapSettings,
    QgsMarkerSymbol, QgsPalLayerSettings, QgsPointXY, QgsProject, QgsRasterLayer, QgsRectangle, QgsReferencedRectangle,
    QgsRendererCategory, QgsSettings, QgsSingleSymbolRenderer, QgsSnappingConfig, QgsSpatialIndex, QgsTextBufferSettings,
    QgsTextFormat, QgsTolerance, QgsVectorLayer, QgsVectorLayerSimpleLabeling, QgsVectorLayerUtils,
)
from qgis.PyQt.QtCore import QDateTime, QPointF, QRectF, QSize, Qt  # noqa: E402
from qgis.PyQt.QtGui import QColor, QFont, QImage, QPainter, QPen, QPolygonF  # noqa: E402

RACINE = Path(__file__).resolve().parents[1]
DOSSIER = RACINE / "qfield" / "inventaire_stationnement_velo"
PROJET = DOSSIER / "inventaire_stationnement_velo.qgs"
REFERENCE = DOSSIER / "reference_stationnement_velo.gpkg"
INVENTAIRE = DOSSIER / "inventaire_stationnement_velo.gpkg"
IMAGES = RACINE / "docs" / "img"
MENTION = "Projet personnel – démonstration"
ETATS = ["Bon état", "Abîmé", "Hors d'usage", "Disparu"]
COULEURS_ETAT = {"Bon état": "#1B7F3B", "Abîmé": "#E3A21A", "Hors d'usage": "#C0392B", "Disparu": "#1A1A1A"}
OCCUPATIONS = ["Non notée", "Vide", "Moins de la moitié", "Plus de la moitié", "Complet ou saturé"]
DISTANCE_REF = 15  # m : un relevé est rattaché à l'emplacement de référence le plus proche dans ce rayon
PLACES_MAX = 300
# symbole par source : forme et couleur distinctes, lisibles en extérieur
SOURCES = {
    "montreuil_arceaux_velo": ("Ville de Montreuil – arceaux", "square", "#244BB9", 3.4),
    "montreuil_velobox": ("Ville de Montreuil – Vélobox", "diamond", "#C84F44", 4.0),
    "osm_stationnement_velo": ("OpenStreetMap", "circle", "#2E9E5B", 3.0),
    "velib_stations": ("Vélib' Métropole", "triangle", "#E08A00", 4.4),
}
URL_PLAN_IGN = ("https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0"
                "&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&TILEMATRIXSET=PM&FORMAT=image/png"
                "&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}")
DROITS_REFERENCE = ["Ville de Montreuil (arceaux vélo, Vélobox) – Licence Ouverte 2.0 (Etalab)",
                    "© contributeurs OpenStreetMap – ODbL 1.0", "Vélib' Métropole – ODbL 1.0",
                    "Couche combinée diffusée sous ODbL 1.0"]

app = QgsApplication([], True, tempfile.mkdtemp(prefix="qgis_profil_sig_M_"))
app.initQgis()
QgsSettings().setValue("projects/anonymize_saved_projects", True, QgsSettings.Core)
from qgis.gui import QgsAttributeEditorContext, QgsAttributeForm, QgsGui  # noqa: E402

QgsGui.editorWidgetRegistry().initEditors()
L93, WEB = QgsCoordinateReferenceSystem("EPSG:2154"), QgsCoordinateReferenceSystem("EPSG:3857")
projet = QgsProject.instance()


def vecteur(chemin: Path, couche: str, nom: str) -> QgsVectorLayer:
    c = QgsVectorLayer(f"{chemin}|layername={couche}", nom, "ogr")
    if not c.isValid():
        sys.exit(f"couche invalide : {chemin.name}|{couche}")
    return c


def metadonnees(couche, titre: str, resume: str, droits: list[str]) -> None:
    m = QgsLayerMetadata()
    m.setTitle(titre)
    m.setAbstract(resume)
    m.setRights(droits)
    m.setLanguage("fra")
    couche.setMetadata(m)


def format_texte(taille: float, couleur: str = "#1A1A1A") -> QgsTextFormat:
    fmt = QgsTextFormat()
    fmt.setFont(QFont("Arial"))
    fmt.setSize(taille)
    fmt.setColor(QColor(couleur))
    tampon = QgsTextBufferSettings()
    tampon.setEnabled(True)
    tampon.setSize(1)
    tampon.setColor(QColor("#FFFFFF"))
    fmt.setBuffer(tampon)
    return fmt


# ------------------------------------------------------------------------------------------------ couches
types = [(f["code"], f["libelle"], f["couleur"]) for f in vecteur(INVENTAIRE, "dom_type_equipement", "dom").getFeatures()]

fond = QgsRasterLayer("type=xyz&zmin=0&zmax=19&url=" + urllib.parse.quote(URL_PLAN_IGN, safe=":/?={}"),
                      "Plan IGN v2 (Géoplateforme, en ligne)", "wms")
metadonnees(fond, "Plan IGN v2", "Fond de plan de l'IGN, flux de tuiles de la Géoplateforme (connexion nécessaire).",
            ["IGN – Licence Ouverte 2.0 (Etalab)"])

limite = vecteur(REFERENCE, "limite_commune", "Limite communale de Montreuil")
limite.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
    {"style": "no", "outline_color": "#1A1A1A", "outline_width": "0.7", "outline_style": "dash"})))
limite.setReadOnly(True)
metadonnees(limite, "Limite communale de Montreuil (INSEE 93048)", "Limite administrative (IGN Admin Express).",
            ["IGN – Licence Ouverte 2.0 (Etalab)"])

reference = vecteur(REFERENCE, "stationnement_velo_reference", "Stationnement vélo selon les sources (référence)")
categories = []
for code, (libelle, forme, couleur, taille) in SOURCES.items():
    s = QgsMarkerSymbol.createSimple({"name": forme, "color": couleur, "outline_color": "#FFFFFF",
                                      "outline_width": "0.35", "size": str(taille)})
    categories.append(QgsRendererCategory(code, s, libelle))
reference.setRenderer(QgsCategorizedSymbolRenderer("source", categories))
etiq = QgsPalLayerSettings()
etiq.fieldName = "coalesce(\"nb_places\", '?') || ' pl.'"
etiq.isExpression = True
etiq.placement = Qgis.LabelPlacement.AroundPoint
etiq.dist = 1.2
etiq.scaleVisibility = True
etiq.minimumScale = 2500  # nombre de places lisible à partir du 1/2 500
etiq.maximumScale = 1
etiq.setFormat(format_texte(8, "#333333"))
reference.setLabeling(QgsVectorLayerSimpleLabeling(etiq))
reference.setLabelsEnabled(True)
reference.setReadOnly(True)
reference.setDisplayExpression("\"source_libelle\" || ' – ' || \"type_libelle\" || ' – ' || coalesce(\"nb_places\", '?') || ' places'")
metadonnees(reference, "Stationnement vélo selon les sources",
            "Emplacements de stationnement vélo de la commune tels que les décrivent les sources : arceaux et Vélobox "
            "de la Ville (relevés de 2016 à 2019), OpenStreetMap, stations Vélib'. Les sources se recoupent : un même "
            "emplacement peut apparaître deux fois. Données réelles, en lecture seule.", DROITS_REFERENCE)

inventaire = vecteur(INVENTAIRE, "inventaire_stationnement_velo", "Inventaire du stationnement vélo (relevés terrain)")
categories = []
for etat in ETATS:
    if etat == "Disparu":
        s = QgsMarkerSymbol.createSimple({"name": "cross2", "color": COULEURS_ETAT[etat], "outline_color": "#1A1A1A",
                                          "outline_width": "0.8", "size": "4.6"})
    else:
        s = QgsMarkerSymbol.createSimple({"name": "circle", "color": COULEURS_ETAT[etat], "outline_color": "#1A1A1A",
                                          "outline_width": "0.5", "size": "4.6"})
    categories.append(QgsRendererCategory(etat, s, etat))
inventaire.setRenderer(QgsCategorizedSymbolRenderer("etat", categories))
metadonnees(inventaire, "Inventaire du stationnement vélo – relevés terrain",
            "Couche de saisie terrain (formulaire QField), vide au départ. Chaque relevé décrit ce que l'agent constate "
            "et garde la référence de l'emplacement le plus proche dans les sources (15 m au plus).",
            [MENTION, "Relevés : licence à fixer par le service (Licence Ouverte 2.0 recommandée)"])

# ------------------------------------------------------------------------------------------------ formulaire
champs = inventaire.fields()
idx = {f.name(): i for i, f in enumerate(champs)}
ALIAS = {"uuid": "Identifiant", "date_releve": "Date et heure du relevé", "agent": "Agent",
         "ref_source": "Source", "ref_id": "Identifiant dans la source", "ref_type": "Type selon la source",
         "ref_places": "Places selon la source", "type_equipement": "Type d'équipement",
         "places_constatees": "Places constatées", "etat": "État", "couvert": "Couvert",
         "occupation": "Occupation au moment du relevé", "photo": "Photo", "commentaire": "Commentaire"}
for nom, alias in ALIAS.items():
    inventaire.setFieldAlias(idx[nom], alias)


def widget(nom: str, type_: str, config: dict | None = None) -> None:
    inventaire.setEditorWidgetSetup(idx[nom], QgsEditorWidgetSetup(type_, config or {}))


def defaut(nom: str, expression: str, a_la_mise_a_jour: bool = False) -> None:
    inventaire.setDefaultValueDefinition(idx[nom], QgsDefaultValue(expression, a_la_mise_a_jour))


def obligatoire(nom: str) -> None:
    inventaire.setFieldConstraint(idx[nom], QgsFieldConstraints.ConstraintNotNull, QgsFieldConstraints.ConstraintStrengthHard)


def regle(nom: str, expression: str, description: str, forte: bool) -> None:
    force = QgsFieldConstraints.ConstraintStrengthHard if forte else QgsFieldConstraints.ConstraintStrengthSoft
    inventaire.setConstraintExpression(idx[nom], expression, description)
    inventaire.setFieldConstraint(idx[nom], QgsFieldConstraints.ConstraintExpression, force)


plus_proche = "array_first(overlay_nearest('{id}', \"{champ}\", limit:=1, max_distance:={d}))"
for nom in ("fid", "uuid"):
    if nom in idx:
        widget(nom, "Hidden")
defaut("uuid", "uuid(format:='WithoutBraces')")
widget("date_releve", "DateTime", {"allow_null": False, "calendar_popup": True, "display_format": "dd/MM/yyyy HH:mm",
                                   "field_format": "yyyy-MM-dd HH:mm:ss", "field_iso_format": False})
defaut("date_releve", "now()")
widget("agent", "TextEdit", {"IsMultiline": False, "UseHtml": False})
# ce que disent les sources : recalculé si le point est déplacé, en lecture seule
for nom, champ in (("ref_source", "source_libelle"), ("ref_id", "id_source"), ("ref_type", "type_libelle"),
                   ("ref_places", "nb_places")):
    widget(nom, "TextEdit", {"IsMultiline": False, "UseHtml": False})
    defaut(nom, plus_proche.format(id=reference.id(), champ=champ, d=DISTANCE_REF), True)
# ce que l'agent constate : le type est proposé d'après la source, à corriger si besoin
widget("type_equipement", "ValueMap", {"map": [{libelle: code} for code, libelle, _ in types]})
defaut("type_equipement", plus_proche.format(id=reference.id(), champ="type", d=DISTANCE_REF))
widget("places_constatees", "Range", {"AllowNull": False, "Min": 0, "Max": PLACES_MAX, "Step": 1, "Style": "SpinBox"})
widget("etat", "ValueMap", {"map": [{e: e} for e in ETATS]})
widget("couvert", "CheckBox", {"CheckedState": "", "UncheckedState": "", "TextDisplayMethod": 0})
defaut("couvert", "coalesce(" + plus_proche.format(id=reference.id(), champ="couvert", d=DISTANCE_REF) + " = 'oui', false)")
widget("occupation", "ValueMap", {"map": [{o: o} for o in OCCUPATIONS]})
defaut("occupation", "'Non notée'")
widget("photo", "ExternalResource", {"DocumentViewer": 1, "DocumentViewerHeight": 0, "DocumentViewerWidth": 0,
                                     "FileWidget": True, "FileWidgetButton": True, "FileWidgetFilter": "",
                                     "RelativeStorage": 1, "StorageMode": 0,
                                     "PropertyCollection": {"name": None, "properties": {}, "type": "collection"}})
widget("commentaire", "TextEdit", {"IsMultiline": True, "UseHtml": False})

for nom in ("agent", "type_equipement", "places_constatees", "etat"):
    obligatoire(nom)
regle("places_constatees", f"\"places_constatees\" >= 0 AND \"places_constatees\" <= {PLACES_MAX}",
      f"Nombre de places entre 0 et {PLACES_MAX}.", True)
regle("ref_id", "\"ref_id\" IS NOT NULL",
      f"Aucun stationnement connu à moins de {DISTANCE_REF} m : nouvel équipement ? Le préciser en commentaire.", False)
regle("etat", "\"etat\" IS NULL OR \"etat\" <> 'Disparu' OR \"places_constatees\" = 0",
      "Équipement disparu : indiquer 0 place constatée.", False)

cfg = inventaire.editFormConfig()
cfg.setLayout(Qgis.AttributeFormLayout.DragAndDrop)
racine_form = cfg.invisibleRootContainer()
racine_form.clear()


def conteneur(titre: str, parent, type_, noms: list[str]):
    c = QgsAttributeEditorContainer(titre, parent)
    c.setType(type_)
    for nom in noms:
        c.addChildElement(QgsAttributeEditorField(nom, idx[nom], c))
    return c


onglet = conteneur("Équipement", racine_form, Qgis.AttributeEditorContainerType.Tab, ["date_releve", "agent"])
onglet.addChildElement(conteneur("Selon les sources (automatique)", onglet, Qgis.AttributeEditorContainerType.GroupBox,
                                 ["ref_source", "ref_id", "ref_type", "ref_places"]))
onglet.addChildElement(conteneur("Constaté sur place", onglet, Qgis.AttributeEditorContainerType.GroupBox,
                                 ["type_equipement", "places_constatees", "etat", "couvert", "occupation"]))
racine_form.addChildElement(onglet)
racine_form.addChildElement(conteneur("Photo et commentaire", racine_form, Qgis.AttributeEditorContainerType.Tab,
                                      ["photo", "commentaire"]))
for nom in ("ref_source", "ref_id", "ref_type", "ref_places"):
    cfg.setReadOnly(idx[nom], True)
cfg.setReuseLastValue(idx["agent"], True)
inventaire.setEditFormConfig(cfg)
inventaire.setDisplayExpression("represent_value(\"type_equipement\") || ' – ' || coalesce(\"places_constatees\", '?') "
                                "|| ' places – ' || coalesce(\"etat\", '')")

# QFieldSync : inventaire éditable hors ligne, référence et limite copiées, fond en ligne ; photos dans DCIM
inventaire.setCustomProperty("QFieldSync/action", "offline")
inventaire.setCustomProperty("QFieldSync/cloud_action", "offline")
inventaire.setCustomProperty("QFieldSync/attachment_naming",
                             json.dumps({"photo": "'DCIM/velo_' || format_date(now(), 'yyyyMMdd_HHmmss') || '.{extension}'"}))
for couche in (reference, limite):
    couche.setCustomProperty("QFieldSync/action", "copy")
    couche.setCustomProperty("QFieldSync/cloud_action", "copy")
fond.setCustomProperty("QFieldSync/action", "no_action")
fond.setCustomProperty("QFieldSync/cloud_action", "no_action")

# ------------------------------------------------------------------------------------------------ projet
projet.setCrs(WEB)
projet.setTitle("Inventaire du stationnement vélo – Montreuil")
md = projet.metadata()
md.setTitle(projet.title())
md.setAuthor(MENTION)
md.setAbstract("Projet QField d'inventaire terrain du stationnement vélo de Montreuil : l'agent vérifie sur place les "
               "emplacements connus des sources et ajoute les manquants. Données stockées en Lambert-93 (EPSG:2154). "
               "Sources et licences : arceaux et Vélobox, Ville de Montreuil (Licence Ouverte 2.0) ; stationnement vélo, "
               "© contributeurs OpenStreetMap (ODbL) ; stations, Vélib' Métropole (ODbL) ; la couche de référence "
               "combinée est diffusée sous ODbL. Fond Plan IGN v2 et limite communale, IGN (Licence Ouverte 2.0). " + MENTION + ".")
md.setLanguage("fra")
projet.setMetadata(md)
for couche in (inventaire, reference, limite, fond):
    projet.addMapLayer(couche, False)
racine = projet.layerTreeRoot()
for couche in (inventaire, reference, limite, fond):  # de haut en bas
    racine.addLayer(couche)

snap = projet.snappingConfig()
snap.setEnabled(True)
snap.setMode(Qgis.SnappingMode.AdvancedConfiguration)
for couche in (inventaire, reference, limite):
    snap.setIndividualLayerSettings(couche, QgsSnappingConfig.IndividualLayerSettings(
        couche is reference, Qgis.SnappingTypes(Qgis.SnappingType.Vertex), 12, QgsTolerance.Pixels, 0.0, 0.0))
projet.setSnappingConfig(snap)

vers_web = QgsCoordinateTransform(L93, WEB, projet)
emprise = vers_web.transformBoundingBox(limite.extent())
emprise.grow(150)
projet.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(emprise, WEB))
DOSSIER.joinpath("DCIM").mkdir(exist_ok=True)
if not projet.write(str(PROJET)):
    sys.exit(f"écriture impossible : {PROJET}")
Path(str(PROJET) + "~").unlink(missing_ok=True)
print(f"projet écrit : {PROJET.relative_to(RACINE)}")

# ------------------------------------------------------------------------------------------------ vérification
projet.clear()
controles: list[dict] = []


def controle(nom: str, ok: bool, detail: str = "") -> None:
    controles.append({"controle": nom, "ok": bool(ok), "detail": detail})
    print(f"[{'OK ' if ok else 'ÉCHEC'}] {nom}" + (f" : {detail}" if detail else ""))


controle("projet relu", projet.read(str(PROJET)))
couches = {c.name(): c for c in projet.mapLayers().values()}
controle("4 couches, toutes valides", len(couches) == 4 and all(c.isValid() for c in couches.values()), ", ".join(couches))
txt = PROJET.read_text(encoding="utf-8")
controle("chemins relatifs dans le projet", "./reference_stationnement_velo.gpkg" in txt and "./inventaire_stationnement_velo.gpkg" in txt
         and str(RACINE).replace("\\", "/") not in txt.replace("\\", "/"))
controle("aucun identifiant ni nom de compte dans le projet",
         not re.search(r"password\s*=|passwd|\buser\s*=\s*'|authcfg=|saveUser", txt, re.I) and os.environ.get("USERNAME", "§") not in txt)
inv = next(c for n, c in couches.items() if n.startswith("Inventaire"))
ref = next(c for n, c in couches.items() if n.startswith("Stationnement"))
lim = next(c for n, c in couches.items() if n.startswith("Limite"))
controle("référence en lecture seule, inventaire modifiable", ref.readOnly() and lim.readOnly() and not inv.readOnly())
sources_lues = {f["source"] for f in ref.getFeatures()}
controle("référence : 4 sources présentes", sources_lues == set(SOURCES), f"{ref.featureCount()} emplacements")
controle("inventaire vide au départ (aucune donnée inventée)", inv.featureCount() == 0)
i = {f.name(): k for k, f in enumerate(inv.fields())}
attendus = {"date_releve": "DateTime", "type_equipement": "ValueMap", "places_constatees": "Range", "etat": "ValueMap",
            "couvert": "CheckBox", "occupation": "ValueMap", "photo": "ExternalResource", "commentaire": "TextEdit",
            "uuid": "Hidden"}
reels = {n: inv.editorWidgetSetup(i[n]).type() for n in attendus}
controle("widgets du formulaire", reels == attendus, json.dumps(reels, ensure_ascii=False))
liste_types = [list(d.values())[0] for d in inv.editorWidgetSetup(i["type_equipement"]).config()["map"]]
controle("liste des types d'équipement (domaine de la base + Vélib')", liste_types == [c for c, _, _ in types],
         ", ".join(liste_types))
controle("photo en chemin relatif au projet", inv.editorWidgetSetup(i["photo"]).config().get("RelativeStorage") == 1)
cfg_lu = inv.editFormConfig()
onglets = [e.name() for e in cfg_lu.invisibleRootContainer().children()]
controle("formulaire en onglets", onglets == ["Équipement", "Photo et commentaire"], " / ".join(onglets))
controle("champs des sources en lecture seule", all(cfg_lu.readOnly(i[n]) for n in ("ref_source", "ref_id", "ref_type", "ref_places")))

# point de test : à 3 m d'un emplacement isolé (aucun autre à moins de 25 m), pour un rattachement sans ambiguïté
index = QgsSpatialIndex(ref.getFeatures())
geoms = {f.id(): f for f in ref.getFeatures()}
isole = next(f for f in geoms.values() if f["nb_places"] and f["source"] == "montreuil_arceaux_velo"
             and all(k == f.id() or geoms[k].geometry().distance(f.geometry()) > 25
                     for k in index.nearestNeighbor(f.geometry().asPoint(), 2)))
p = isole.geometry().asPoint()
test = QgsFeature(inv.fields())
test.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(p.x() + 3, p.y())))
for nom in ("uuid", "date_releve", "ref_source", "ref_id", "ref_type", "ref_places", "type_equipement", "couvert", "occupation"):
    test[nom] = inv.defaultValue(i[nom], test)
controle("rattachement automatique à l'emplacement le plus proche",
         str(test["ref_id"]) == str(isole["id_source"]) and test["ref_source"] == isole["source_libelle"]
         and int(test["ref_places"]) == int(isole["nb_places"]),
         f"{isole['source_libelle']} n° {isole['id_source']} ({isole['nb_places']} places) → n° {test['ref_id']}")
controle("type d'équipement proposé d'après la source", test["type_equipement"] == isole["type"], str(test["type_equipement"]))
controle("identifiant et horodatage automatiques",
         bool(re.fullmatch(r"[0-9a-f-]{36}", str(test["uuid"]))) and isinstance(test["date_releve"], QDateTime)
         and abs(test["date_releve"].secsTo(QDateTime.currentDateTime())) < 120, str(test["uuid"]))


def valide(feature, nom: str, forte: bool = True) -> bool:
    force = QgsFieldConstraints.ConstraintStrengthHard if forte else QgsFieldConstraints.ConstraintStrengthSoft
    return QgsVectorLayerUtils.validateAttribute(inv, feature, i[nom], force)[0]


controle("état, nombre de places et agent obligatoires",
         not valide(test, "etat") and not valide(test, "places_constatees") and not valide(test, "agent"))
test["agent"], test["places_constatees"], test["etat"] = "Agent test", int(isole["nb_places"]), "Bon état"
controle("relevé complet accepté", all(valide(test, n) for n in ("agent", "type_equipement", "places_constatees", "etat")))
test["places_constatees"] = PLACES_MAX + 1
controle(f"nombre de places hors bornes refusé (> {PLACES_MAX})", not valide(test, "places_constatees"))
test["places_constatees"], test["etat"] = 4, "Disparu"
controle("avertissement : équipement disparu avec des places", not valide(test, "etat", forte=False))
# point loin de tout stationnement connu (grille dans la commune)
geom_commune = list(lim.getFeatures())[0].geometry()
b = geom_commune.boundingBox()
loin = None
for gx in range(1, 40):
    for gy in range(1, 40):
        q = QgsGeometry.fromPointXY(QgsPointXY(b.xMinimum() + b.width() * gx / 40, b.yMinimum() + b.height() * gy / 40))
        if geom_commune.contains(q) and all(geoms[k].geometry().distance(q) > 60 for k in index.nearestNeighbor(q.asPoint(), 3)):
            loin = q
            break
    if loin:
        break
test2 = QgsFeature(inv.fields())
test2.setGeometry(loin)
ref_loin = inv.defaultValue(i["ref_id"], test2)  # None ici ; relu sur l'entité, ce serait le NULL de QGIS
test2["ref_id"] = ref_loin
controle(f"avertissement si aucun stationnement connu à {DISTANCE_REF} m", loin is not None and ref_loin is None
         and not valide(test2, "ref_id", forte=False), "point de test sans emplacement proche")
reglage = projet.snappingConfig().individualLayerSettings(ref)
controle("accrochage sur les emplacements de référence", projet.snappingConfig().enabled() and reglage.enabled())
controle("QFieldSync : inventaire hors ligne, référence copiée",
         inv.customProperty("QFieldSync/action") == "offline" and ref.customProperty("QFieldSync/action") == "copy")

# ------------------------------------------------------------------------------------------------ aperçus
IMAGES.mkdir(parents=True, exist_ok=True)
L, H = 720, 1280
HC = H - 380  # hauteur de la carte
# centre : l'emplacement qui a le plus de voisins à moins de 250 m (secteur le plus dense de la commune)
centre_l93 = max(geoms.values(), key=lambda f: sum(
    1 for k in index.intersects(f.geometry().buffer(250, 8).boundingBox())
    if geoms[k].geometry().distance(f.geometry()) <= 250)).geometry().asPoint()
centre = vers_web.transform(centre_l93)
reglages = QgsMapSettings()
reglages.setDestinationCrs(WEB)
reglages.setOutputSize(QSize(L, HC))
reglages.setOutputDpi(144)
reglages.setBackgroundColor(QColor("#FFFFFF"))
reglages.setLayers([c for c in projet.layerTreeRoot().checkedLayers()])
largeur = 900  # unités EPSG:3857
reglages.setExtent(QgsRectangle(centre.x() - largeur / 2, centre.y() - largeur * HC / L / 2,
                                centre.x() + largeur / 2, centre.y() + largeur * HC / L / 2))
job = QgsMapRendererSequentialJob(reglages)
job.start()
job.waitForFinished()
print("rendu de l'aperçu :", [(e.layerID, e.message) for e in job.errors()] or "sans erreur")
carte = job.renderedImage()
img = QImage(L, H, QImage.Format_ARGB32)
img.fill(QColor("#FFFFFF"))
p = QPainter(img)
p.setRenderHint(QPainter.Antialiasing)
p.fillRect(0, 0, L, 110, QColor("#1A1A1A"))
p.setPen(QColor("#FFFFFF"))
p.setFont(QFont("Arial", 15, QFont.Bold))
p.drawText(QRectF(24, 14, L - 48, 40), Qt.AlignLeft | Qt.AlignVCenter, "Inventaire du stationnement vélo")
p.setFont(QFont("Arial", 10))
p.drawText(QRectF(24, 54, L - 48, 24), Qt.AlignLeft | Qt.AlignVCenter, "Montreuil – projet QField (aperçu)")
p.setPen(QColor("#9FD3AE"))
p.setFont(QFont("Arial", 10, QFont.Bold))
p.drawText(QRectF(24, 78, L - 48, 24), Qt.AlignLeft | Qt.AlignVCenter, "Données réelles des sources, à vérifier sur le terrain")
p.drawImage(0, 110, carte)
p.setPen(QPen(QColor("#1A1A1A"), 1.5))
p.setBrush(QColor("#1A1A1A"))
p.drawPolygon(QPolygonF([QPointF(L - 40, 132), QPointF(L - 50, 162), QPointF(L - 40, 155), QPointF(L - 30, 162)]))
p.setFont(QFont("Arial", 10, QFont.Bold))
p.setPen(QColor("#1A1A1A"))
p.drawText(QRectF(L - 60, 164, 40, 20), Qt.AlignCenter, "N")
lat = QgsCoordinateTransform(WEB, QgsCoordinateReferenceSystem("EPSG:4326"), projet).transform(centre).y()
m_par_px = reglages.extent().width() * math.cos(math.radians(lat)) / L
px = 100 / m_par_px
y0 = HC + 110 - 34
p.fillRect(QRectF(18, y0 - 22, px + 64, 34), QColor(255, 255, 255, 220))
p.setPen(QPen(QColor("#1A1A1A"), 2))
p.drawLine(QPointF(24, y0), QPointF(24 + px, y0))
for x in (24, 24 + px / 2, 24 + px):
    p.drawLine(QPointF(x, y0 - 6), QPointF(x, y0))
p.setFont(QFont("Arial", 9))
p.drawText(QRectF(24 + px + 6, y0 - 16, 60, 20), Qt.AlignLeft | Qt.AlignVCenter, "100 m")


def symbole(forme: str, x: float, y: float, couleur: str, r: float = 7) -> None:
    p.setBrush(QColor(couleur))
    p.setPen(QPen(QColor("#FFFFFF"), 1))
    if forme == "square":
        p.drawRect(QRectF(x - r * 0.8, y - r * 0.8, r * 1.6, r * 1.6))
    elif forme == "diamond":
        p.drawPolygon(QPolygonF([QPointF(x, y - r), QPointF(x + r, y), QPointF(x, y + r), QPointF(x - r, y)]))
    elif forme == "triangle":
        p.drawPolygon(QPolygonF([QPointF(x, y - r), QPointF(x + r, y + r * 0.8), QPointF(x - r, y + r * 0.8)]))
    else:
        p.drawEllipse(QPointF(x, y), r * 0.85, r * 0.85)


y = HC + 110 + 12
p.setPen(QColor("#1A1A1A"))
p.setFont(QFont("Arial", 10, QFont.Bold))
p.drawText(QRectF(24, y, L - 48, 20), Qt.AlignLeft, "Stationnement vélo selon les sources (nombre de places au zoom de rue)")
p.setFont(QFont("Arial", 9))
for k, (code, (libelle, forme, couleur, _)) in enumerate(SOURCES.items()):
    cx_, cy_ = 32 + (k % 2) * 340, y + 34 + (k // 2) * 24
    symbole(forme, cx_, cy_, couleur)
    p.setPen(QColor("#1A1A1A"))
    p.drawText(QRectF(cx_ + 14, cy_ - 10, 320, 20), Qt.AlignLeft | Qt.AlignVCenter, libelle)
y2 = y + 34 + 2 * 24 + 8
p.setFont(QFont("Arial", 10, QFont.Bold))
p.drawText(QRectF(24, y2, L - 48, 20), Qt.AlignLeft, "Relevés de l'agent (couche vide au départ)")
p.setFont(QFont("Arial", 9))
for k, etat in enumerate(ETATS):
    cx_, cy_ = 32 + k * 170, y2 + 32
    if etat == "Disparu":
        p.setPen(QPen(QColor("#1A1A1A"), 2.5))
        p.drawLine(QPointF(cx_ - 6, cy_ - 6), QPointF(cx_ + 6, cy_ + 6))
        p.drawLine(QPointF(cx_ - 6, cy_ + 6), QPointF(cx_ + 6, cy_ - 6))
    else:
        p.setBrush(QColor(COULEURS_ETAT[etat]))
        p.setPen(QPen(QColor("#1A1A1A"), 1))
        p.drawEllipse(QPointF(cx_, cy_), 7, 7)
    p.setPen(QColor("#1A1A1A"))
    p.drawText(QRectF(cx_ + 14, cy_ - 10, 150, 20), Qt.AlignLeft | Qt.AlignVCenter, etat)
p.setFont(QFont("Arial", 8))
p.setPen(QColor("#4A4A4A"))
p.drawText(QRectF(24, H - 84, L - 48, 72), Qt.AlignLeft | Qt.TextWordWrap,
           "Sources : arceaux et Vélobox, Ville de Montreuil (Licence Ouverte 2.0) ; © contributeurs OpenStreetMap et "
           "Vélib' Métropole (ODbL) ; fond Plan IGN v2 (IGN, Licence Ouverte 2.0). Les sources se recoupent : un même "
           f"emplacement peut figurer deux fois. Rendu du {date.today().strftime('%d/%m/%Y')}. {MENTION}.")
p.end()
img.save(str(IMAGES / "qfield_velo_apercu_carte.png"))

# formulaire d'un relevé en cours de saisie, à côté de l'emplacement isolé (exemple, rien n'est enregistré)
inv.startEditing()
exemple = QgsFeature(inv.fields())
exemple.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(p_x := isole.geometry().asPoint().x() + 3, isole.geometry().asPoint().y())))
for nom in ("uuid", "date_releve", "ref_source", "ref_id", "ref_type", "ref_places", "type_equipement", "couvert", "occupation"):
    exemple[nom] = inv.defaultValue(i[nom], exemple)
exemple["agent"] = "Agent (exemple)"
exemple["places_constatees"] = max(int(isole["nb_places"]) - 2, 0)
exemple["etat"] = "Abîmé"
exemple["occupation"] = "Complet ou saturé"
form = QgsAttributeForm(inv, exemple, QgsAttributeEditorContext())
form.setMode(QgsAttributeEditorContext.AddFeatureMode)
form.resize(600, 570)
form.setStyleSheet("QWidget { font-family: Arial; font-size: 10pt; background: #FFFFFF; }")
form.setAttribute(Qt.WA_DontShowOnScreen, True)
form.show()
for _ in range(5):
    app.processEvents()
form.grab().save(str(IMAGES / "qfield_velo_formulaire.png"))
form.close()
inv.rollBack()
controle("aucun relevé enregistré par la fabrication des aperçus", inv.featureCount() == 0)
print("aperçus : docs/img/qfield_velo_apercu_carte.png, docs/img/qfield_velo_formulaire.png")

print("RESULTAT=" + json.dumps({"projet": str(PROJET.relative_to(RACINE)), "controles": controles}, ensure_ascii=False))
app.exitQgis()
