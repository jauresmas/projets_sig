"""Construit et vérifie le projet QField « Relevé de l'état des chaussées » – DONNÉES FICTIVES – démonstration.

Lancé par scripts/05_rendus/08_projet_qfield.py après l'export des données (Python de QGIS, profil temporaire) :
  "C:\\Program Files\\QGIS 3.34.12\\bin\\python-qgis-ltr.bat" qfield/creer_projet_qfield.py

Produit qfield/releve_voirie_DONNEES_FICTIVES/releve_voirie_DONNEES_FICTIVES.qgs (chemins relatifs : le dossier se copie
tel quel sur le téléphone ou passe par QFieldSync), puis docs/img/qfield_apercu_carte.png et docs/img/qfield_formulaire.png.
Le projet est relu et contrôlé : couches valides, widgets, valeurs par défaut, contraintes, accrochage, mentions.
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
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsDefaultValue, QgsEditorWidgetSetup, QgsFeature, QgsFeatureRequest,
    QgsFieldConstraints, QgsFillSymbol, QgsGeometry, QgsLayerMetadata, QgsLineSymbol, QgsMapRendererParallelJob, QgsMapRendererSequentialJob,
    QgsMapSettings, QgsMarkerSymbol, QgsPalLayerSettings, QgsPointXY, QgsProject, QgsRasterLayer, QgsRectangle,
    QgsReferencedRectangle, QgsRendererCategory, QgsSettings, QgsSingleSymbolRenderer, QgsSnappingConfig, QgsSpatialIndex, QgsTextBufferSettings, QgsTextFormat, QgsTolerance,
    QgsVectorLayer, QgsVectorLayerSimpleLabeling, QgsVectorLayerUtils,
)
from qgis.PyQt.QtCore import QDateTime, QPointF, QRectF, QSize, Qt  # noqa: E402
from qgis.PyQt.QtGui import QColor, QFont, QImage, QPainter, QPen, QPolygonF  # noqa: E402

RACINE = Path(__file__).resolve().parents[1]
DOSSIER = RACINE / "qfield" / "releve_voirie_DONNEES_FICTIVES"
PROJET = DOSSIER / "releve_voirie_DONNEES_FICTIVES.qgs"
REFERENTIEL = DOSSIER / "referentiel_voirie.gpkg"
RELEVES = DOSSIER / "releve_etat_chaussee_DONNEES_FICTIVES.gpkg"
COUCHE_RELEVES = "releve_etat_chaussee_DONNEES_FICTIVES"
IMAGES = RACINE / "docs" / "img"
FICTIF = "DONNÉES FICTIVES – démonstration"
MENTION = "Projet personnel – démonstration"
DEGRADATIONS = ["Aucune", "Fissures", "Faïençage", "Nids-de-poule", "Orniérage", "Affaissement", "Réparation provisoire", "Autre"]
URL_PLAN_IGN = ("https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0"
                "&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&TILEMATRIXSET=PM&FORMAT=image/png"
                "&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}")
DISTANCE_ACCROCHE = 30  # m : un relevé est rattaché au tronçon le plus proche dans ce rayon

app = QgsApplication([], True, tempfile.mkdtemp(prefix="qgis_profil_sig_montreuil_"))
app.initQgis()
# projet anonymisé : QGIS n'y inscrit ni le nom du compte Windows ni l'auteur par défaut
QgsSettings().setValue("projects/anonymize_saved_projects", True, QgsSettings.Core)
from qgis.gui import QgsAttributeEditorContext, QgsAttributeForm, QgsGui  # noqa: E402

QgsGui.editorWidgetRegistry().initEditors()
# systèmes de coordonnées créés après initQgis() : avant, la base PROJ n'est pas chargée et les reprojections
# échouent sans message (les couches en Lambert-93 disparaîtraient du rendu en EPSG:3857)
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


# ------------------------------------------------------------------------------------------------ couches
domaine = [(int(f["code"]), f["libelle"], f["couleur"]) for f in vecteur(RELEVES, "dom_etat_chaussee", "dom").getFeatures()]

fond = QgsRasterLayer("type=xyz&zmin=0&zmax=19&url=" + urllib.parse.quote(URL_PLAN_IGN, safe=":/?={}"),
                      "Plan IGN v2 (Géoplateforme, en ligne)", "wms")
metadonnees(fond, "Plan IGN v2", "Fond de plan de l'IGN, flux de tuiles de la Géoplateforme (connexion nécessaire).",
            ["IGN – Licence Ouverte 2.0 (Etalab)"])

limite = vecteur(REFERENTIEL, "limite_commune", "Limite communale de Montreuil")
limite.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
    {"style": "no", "outline_color": "#1A1A1A", "outline_width": "0.7", "outline_style": "dash"})))
limite.setReadOnly(True)
metadonnees(limite, "Limite communale de Montreuil (INSEE 93048)", "Limite administrative (IGN Admin Express).",
            ["IGN – Licence Ouverte 2.0 (Etalab)"])

troncons = vecteur(REFERENTIEL, "troncons_voie", "Tronçons de voie (Ville de Montreuil)")
troncons.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"color": "#5E5E5E", "width": "0.45"})))
etiq = QgsPalLayerSettings()
etiq.fieldName = "nom_voie"
etiq.placement = Qgis.LabelPlacement.Curved
etiq.scaleVisibility = True
etiq.minimumScale = 6000  # étiquettes visibles à partir du 1/6 000 (zoom de rue)
etiq.maximumScale = 1
fmt = QgsTextFormat()
fmt.setFont(QFont("Arial"))
fmt.setSize(9)
fmt.setColor(QColor("#1A1A1A"))
tampon_txt = QgsTextBufferSettings()
tampon_txt.setEnabled(True)
tampon_txt.setSize(1)
tampon_txt.setColor(QColor("#FFFFFF"))
fmt.setBuffer(tampon_txt)
etiq.setFormat(fmt)
troncons.setLabeling(QgsVectorLayerSimpleLabeling(etiq))
troncons.setLabelsEnabled(True)
troncons.setReadOnly(True)
metadonnees(troncons, "Tronçons de voie de Montreuil",
            "Référentiel des tronçons de voie de la Ville (n_sq_tv), d'après le référentiel APUR. Données réelles, en lecture seule.",
            ["Ville de Montreuil (Montreuil Data, d'après APUR) – Licence Ouverte 2.0 (Etalab)"])

releves = vecteur(RELEVES, COUCHE_RELEVES, f"Relevés d'état de chaussée – {FICTIF}")
categories = []
for code, libelle, couleur in domaine:
    s = QgsMarkerSymbol.createSimple({"name": "circle", "color": couleur, "outline_color": "#1A1A1A",
                                      "outline_width": "0.45", "size": "4.2"})
    categories.append(QgsRendererCategory(code, s, f"{code} – {libelle}"))
releves.setRenderer(QgsCategorizedSymbolRenderer("etat_chaussee", categories))
metadonnees(releves, f"Relevés d'état de chaussée – {FICTIF}",
            "Couche de saisie terrain (formulaire QField). Les relevés pré-remplis sont fictifs : aucune donnée ouverte ne "
            "décrit l'état des chaussées de Montreuil. Échelle d'état de 1 (très bon) à 5 (très dégradé).",
            [FICTIF, MENTION])

# ------------------------------------------------------------------------------------------------ formulaire
champs = releves.fields()
idx = {f.name(): i for i, f in enumerate(champs)}
ALIAS = {"uuid": "Identifiant", "date_releve": "Date et heure du relevé", "agent": "Agent",
         "n_sq_tv": "Tronçon (n° référentiel)", "nom_voie": "Voie", "etat_chaussee": "État de la chaussée",
         "type_degradation": "Dégradation principale", "urgence": "Mise en sécurité urgente",
         "photo": "Photo", "commentaire": "Commentaire", "donnee_fictive": "Donnée fictive", "mention": "Mention"}
for nom, alias in ALIAS.items():
    releves.setFieldAlias(idx[nom], alias)


def widget(nom: str, type_: str, config: dict | None = None) -> None:
    releves.setEditorWidgetSetup(idx[nom], QgsEditorWidgetSetup(type_, config or {}))


def defaut(nom: str, expression: str, a_la_mise_a_jour: bool = False) -> None:
    releves.setDefaultValueDefinition(idx[nom], QgsDefaultValue(expression, a_la_mise_a_jour))


def contrainte(nom: str, expression: str | None, description: str, forte: bool) -> None:
    force = QgsFieldConstraints.ConstraintStrengthHard if forte else QgsFieldConstraints.ConstraintStrengthSoft
    if expression is None:
        releves.setFieldConstraint(idx[nom], QgsFieldConstraints.ConstraintNotNull, force)
    else:
        releves.setConstraintExpression(idx[nom], expression, description)
        releves.setFieldConstraint(idx[nom], QgsFieldConstraints.ConstraintExpression, force)


plus_proche = ("array_first(overlay_nearest('{id}', \"{champ}\", limit:=1, max_distance:={d}))")
for nom in ("fid", "uuid", "donnee_fictive"):
    if nom in idx:
        widget(nom, "Hidden")
defaut("uuid", "uuid(format:='WithoutBraces')")
widget("date_releve", "DateTime", {"allow_null": False, "calendar_popup": True, "display_format": "dd/MM/yyyy HH:mm",
                                   "field_format": "yyyy-MM-dd HH:mm:ss", "field_iso_format": False})
defaut("date_releve", "now()")
widget("agent", "TextEdit", {"IsMultiline": False, "UseHtml": False})
widget("n_sq_tv", "TextEdit", {"IsMultiline": False, "UseHtml": False})
widget("nom_voie", "TextEdit", {"IsMultiline": False, "UseHtml": False})
defaut("n_sq_tv", plus_proche.format(id=troncons.id(), champ="n_sq_tv", d=DISTANCE_ACCROCHE), True)
defaut("nom_voie", plus_proche.format(id=troncons.id(), champ="nom_voie", d=DISTANCE_ACCROCHE), True)
widget("etat_chaussee", "ValueMap", {"map": [{f"{c} – {l}": str(c)} for c, l, _ in domaine]})
widget("type_degradation", "ValueMap", {"map": [{d: d} for d in DEGRADATIONS]})
defaut("type_degradation", "'Aucune'")
widget("urgence", "CheckBox", {"CheckedState": "", "UncheckedState": "", "TextDisplayMethod": 0})
defaut("urgence", "false")
widget("photo", "ExternalResource", {"DocumentViewer": 1, "DocumentViewerHeight": 0, "DocumentViewerWidth": 0,
                                     "FileWidget": True, "FileWidgetButton": True, "FileWidgetFilter": "",
                                     "RelativeStorage": 1, "StorageMode": 0,
                                     "PropertyCollection": {"name": None, "properties": {}, "type": "collection"}})
widget("commentaire", "TextEdit", {"IsMultiline": True, "UseHtml": False})
widget("mention", "TextEdit", {"IsMultiline": False, "UseHtml": False})
defaut("donnee_fictive", "true")
defaut("mention", f"'{FICTIF}'")

contrainte("agent", None, "", True)
contrainte("etat_chaussee", None, "", True)
contrainte("n_sq_tv", '"n_sq_tv" IS NOT NULL',
           f"Aucun tronçon de voie à moins de {DISTANCE_ACCROCHE} m : rapprocher le point de la chaussée.", False)
contrainte("mention", f"\"mention\" = '{FICTIF}'", "Mention obligatoire tant que le projet sert de démonstration.", True)
contrainte("donnee_fictive", '"donnee_fictive" = true', "Toutes les saisies de ce projet sont fictives.", True)

cfg = releves.editFormConfig()
cfg.setLayout(Qgis.AttributeFormLayout.DragAndDrop)
racine_form = cfg.invisibleRootContainer()
racine_form.clear()
for titre, noms in [("Relevé", ["mention", "date_releve", "agent", "nom_voie", "n_sq_tv", "etat_chaussee",
                                "type_degradation", "urgence"]),
                    ("Photo et commentaire", ["photo", "commentaire"])]:
    onglet = QgsAttributeEditorContainer(titre, racine_form)
    onglet.setType(Qgis.AttributeEditorContainerType.Tab)
    for nom in noms:
        onglet.addChildElement(QgsAttributeEditorField(nom, idx[nom], onglet))
    racine_form.addChildElement(onglet)
for nom in ("mention", "n_sq_tv", "nom_voie"):
    cfg.setReadOnly(idx[nom], True)
cfg.setReuseLastValue(idx["agent"], True)  # l'agent n'a pas à ressaisir son nom à chaque point
releves.setEditFormConfig(cfg)
releves.setDisplayExpression("coalesce(\"nom_voie\", 'Hors voie') || ' – état ' || \"etat_chaussee\"")

# QFieldSync : la couche de relevé est éditable hors ligne, le référentiel copié, le fond reste en ligne ;
# nommage des photos dans le dossier DCIM du projet.
releves.setCustomProperty("QFieldSync/action", "offline")
releves.setCustomProperty("QFieldSync/cloud_action", "offline")
nommage = json.dumps({"photo": "'DCIM/releve_' || format_date(now(), 'yyyyMMdd_HHmmss') || '.{extension}'"})
releves.setCustomProperty("QFieldSync/attachment_naming", nommage)
for couche in (troncons, limite):
    couche.setCustomProperty("QFieldSync/action", "copy")
    couche.setCustomProperty("QFieldSync/cloud_action", "copy")
fond.setCustomProperty("QFieldSync/action", "no_action")
fond.setCustomProperty("QFieldSync/cloud_action", "no_action")

# ------------------------------------------------------------------------------------------------ projet
projet.setCrs(WEB)  # affichage : tuiles du Plan IGN sans rééchantillonnage ; données stockées en Lambert-93
projet.setTitle(f"Relevé de l'état des chaussées – {FICTIF}")
md = projet.metadata()
md.setTitle(projet.title())
md.setAuthor(MENTION)
md.setAbstract("Projet QField de relevé terrain de l'état des chaussées de Montreuil. Formulaire réel ; relevés pré-remplis "
               f"fictifs ({FICTIF}). Données stockées en Lambert-93 (EPSG:2154). Sources et licences : tronçons de voie, "
               "Ville de Montreuil d'après APUR (Licence Ouverte 2.0) ; fond Plan IGN v2 et limite communale, IGN "
               f"(Licence Ouverte 2.0) ; relevés : {FICTIF}.")
md.setLanguage("fra")
projet.setMetadata(md)
for couche in (releves, troncons, limite, fond):
    projet.addMapLayer(couche, False)
racine = projet.layerTreeRoot()
for couche in (releves, troncons, limite, fond):  # de haut en bas
    racine.addLayer(couche)

snap = projet.snappingConfig()
snap.setEnabled(True)
snap.setMode(Qgis.SnappingMode.AdvancedConfiguration)
for couche in (releves, troncons, limite):
    snap.setIndividualLayerSettings(couche, QgsSnappingConfig.IndividualLayerSettings(
        couche is troncons, Qgis.SnappingTypes(Qgis.SnappingType.Segment), 12, QgsTolerance.Pixels, 0.0, 0.0))
projet.setSnappingConfig(snap)

vers_web = QgsCoordinateTransform(L93, WEB, projet)
emprise_releves = vers_web.transformBoundingBox(releves.extent())
emprise_releves.grow(250)
projet.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(emprise_releves, WEB))
DOSSIER.joinpath("DCIM").mkdir(exist_ok=True)
if not projet.write(str(PROJET)):
    sys.exit(f"écriture impossible : {PROJET}")
Path(str(PROJET) + "~").unlink(missing_ok=True)  # copie de sauvegarde automatique de QGIS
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
controle("chemins relatifs dans le projet", "./referentiel_voirie.gpkg" in txt and "./releve_etat_chaussee_DONNEES_FICTIVES.gpkg" in txt
         and str(RACINE).replace("\\", "/") not in txt.replace("\\", "/"))
controle("aucun identifiant ni nom de compte dans le projet",
         not re.search(r"password\s*=|passwd|\buser\s*=\s*'|authcfg=|saveUser", txt, re.I) and os.environ.get("USERNAME", "§") not in txt)
rl = next(c for n, c in couches.items() if n.startswith("Relevés"))
tr = next(c for n, c in couches.items() if n.startswith("Tronçons"))
controle("mention FICTIF : titre du projet et nom de la couche", FICTIF in projet.title() and FICTIF in rl.name())
entites = list(rl.getFeatures())
controle("relevés pré-remplis tous étiquetés fictifs", len(entites) > 0 and all(f["mention"] == FICTIF and f["donnee_fictive"] for f in entites),
         f"{len(entites)} relevés")
i = {f.name(): k for k, f in enumerate(rl.fields())}
attendus = {"date_releve": "DateTime", "etat_chaussee": "ValueMap", "type_degradation": "ValueMap", "urgence": "CheckBox",
            "photo": "ExternalResource", "commentaire": "TextEdit", "uuid": "Hidden", "donnee_fictive": "Hidden"}
reels = {n: rl.editorWidgetSetup(i[n]).type() for n in attendus}
controle("widgets du formulaire", reels == attendus, json.dumps(reels, ensure_ascii=False))
carte_etats = rl.editorWidgetSetup(i["etat_chaussee"]).config()["map"]
controle("liste des états (domaine voirie.dom_etat_chaussee)", len(carte_etats) == 5, str(len(carte_etats)) + " valeurs")
controle("photo en chemin relatif au projet", rl.editorWidgetSetup(i["photo"]).config().get("RelativeStorage") == 1)
cfg_lu = rl.editFormConfig()
onglets = [e.name() for e in cfg_lu.invisibleRootContainer().children()]
controle("formulaire en onglets", onglets == ["Relevé", "Photo et commentaire"], " / ".join(onglets))
controle("champs calculés en lecture seule", all(cfg_lu.readOnly(i[n]) for n in ("mention", "n_sq_tv", "nom_voie")))

# valeurs par défaut évaluées sur deux points de test : au milieu d'un tronçon, puis loin de toute voie
# itérateurs toujours consommés jusqu'au bout : un itérateur OGR resté ouvert bloque la lecture du GeoPackage par le rendu
t0 = list(tr.getFeatures(QgsFeatureRequest().setLimit(1)))[0]
test = QgsFeature(rl.fields())
test.setGeometry(t0.geometry().interpolate(t0.geometry().length() / 2))
for nom in ("uuid", "date_releve", "n_sq_tv", "nom_voie", "mention", "donnee_fictive", "type_degradation"):
    test[nom] = rl.defaultValue(i[nom], test)
controle("rattachement automatique au tronçon le plus proche", test["n_sq_tv"] == t0["n_sq_tv"] and test["nom_voie"] == t0["nom_voie"],
         f"tronçon {t0['n_sq_tv']} « {t0['nom_voie']} » → {test['n_sq_tv']} « {test['nom_voie']} »")
controle("identifiant et horodatage automatiques",
         bool(re.fullmatch(r"[0-9a-f-]{36}", str(test["uuid"]))) and isinstance(test["date_releve"], QDateTime)
         and abs(test["date_releve"].secsTo(QDateTime.currentDateTime())) < 120, f"{test['uuid']} ; {test['date_releve'].toString('dd/MM/yyyy HH:mm')}")
controle("mention et indicateur fictifs par défaut", test["mention"] == FICTIF and test["donnee_fictive"] in (True, 1))
ok_fort, _ = QgsVectorLayerUtils.validateAttribute(rl, test, i["etat_chaussee"], QgsFieldConstraints.ConstraintStrengthHard)
controle("état obligatoire (contrainte forte)", not ok_fort, "refusé tant que l'état n'est pas choisi")
test["etat_chaussee"], test["agent"] = 3, "Agent test"
ok_fort, _ = QgsVectorLayerUtils.validateAttribute(rl, test, i["etat_chaussee"], QgsFieldConstraints.ConstraintStrengthHard)
controle("relevé complet accepté", ok_fort)

# point à plus de 30 m de toute voie (recherche sur une grille dans la commune)
lim = next(c for n, c in couches.items() if n.startswith("Limite"))
geom_commune = list(lim.getFeatures())[0].geometry()
index = QgsSpatialIndex(tr.getFeatures())
geoms = {f.id(): f.geometry() for f in tr.getFeatures()}
loin = None
b = geom_commune.boundingBox()
for gx in range(1, 40):
    for gy in range(1, 40):
        p = QgsGeometry.fromPointXY(QgsPointXY(b.xMinimum() + b.width() * gx / 40, b.yMinimum() + b.height() * gy / 40))
        if geom_commune.contains(p) and all(geoms[k].distance(p) > 60 for k in index.nearestNeighbor(p.asPoint(), 3)):
            loin = p
            break
    if loin:
        break
test2 = QgsFeature(rl.fields())
test2.setGeometry(loin)
test2["n_sq_tv"] = rl.defaultValue(i["n_sq_tv"], test2)
ok_souple, _ = QgsVectorLayerUtils.validateAttribute(rl, test2, i["n_sq_tv"], QgsFieldConstraints.ConstraintStrengthSoft)
controle(f"avertissement si aucun tronçon à {DISTANCE_ACCROCHE} m (contrainte souple)", loin is not None and test2["n_sq_tv"] is None
         or (loin is not None and not ok_souple), "point de test en cœur d'îlot")
reglage = projet.snappingConfig().individualLayerSettings(tr)
controle("accrochage sur les tronçons", projet.snappingConfig().enabled() and reglage.enabled())
controle("QFieldSync : couche de relevé éditable hors ligne", rl.customProperty("QFieldSync/action") == "offline")

# ------------------------------------------------------------------------------------------------ aperçus
IMAGES.mkdir(parents=True, exist_ok=True)
L, H = 720, 1280
reglages = QgsMapSettings()
reglages.setDestinationCrs(WEB)
reglages.setOutputSize(QSize(L, H - 360))
reglages.setOutputDpi(144)
reglages.setBackgroundColor(QColor("#FFFFFF"))
reglages.setLayers([c for c in projet.layerTreeRoot().checkedLayers()])
centre = projet.viewSettings().defaultViewExtent().center()
largeur = 1100  # m (unités 3857) ; hauteur au prorata
reglages.setExtent(QgsRectangle(centre.x() - largeur / 2, centre.y() - largeur * (H - 360) / L / 2,
                                centre.x() + largeur / 2, centre.y() + largeur * (H - 360) / L / 2))
job = QgsMapRendererSequentialJob(reglages)
job.start()
job.waitForFinished()
print("rendu de l'aperçu :", [(e.layerID, e.message) for e in job.errors()] or "sans erreur", "; couches :", [c.name()[:14] for c in reglages.layers()])
carte = job.renderedImage()
img = QImage(L, H, QImage.Format_ARGB32)
img.fill(QColor("#FFFFFF"))
p = QPainter(img)
p.setRenderHint(QPainter.Antialiasing)
p.fillRect(0, 0, L, 110, QColor("#1A1A1A"))
p.setPen(QColor("#FFFFFF"))
p.setFont(QFont("Arial", 15, QFont.Bold))
p.drawText(QRectF(24, 14, L - 48, 40), Qt.AlignLeft | Qt.AlignVCenter, "Relevé de l'état des chaussées")
p.setFont(QFont("Arial", 10))
p.drawText(QRectF(24, 54, L - 48, 24), Qt.AlignLeft | Qt.AlignVCenter, "Montreuil – Centre-ville – projet QField (aperçu)")
p.setPen(QColor("#FFD23F"))
p.setFont(QFont("Arial", 10, QFont.Bold))
p.drawText(QRectF(24, 78, L - 48, 24), Qt.AlignLeft | Qt.AlignVCenter, FICTIF)
p.drawImage(0, 110, carte)
# nord
p.setPen(QPen(QColor("#1A1A1A"), 1.5))
p.setBrush(QColor("#1A1A1A"))
p.drawPolygon(QPolygonF([QPointF(L - 40, 132), QPointF(L - 50, 162), QPointF(L - 40, 155), QPointF(L - 30, 162)]))
p.setFont(QFont("Arial", 10, QFont.Bold))
p.setPen(QColor("#1A1A1A"))
p.drawText(QRectF(L - 60, 164, 40, 20), Qt.AlignCenter, "N")
# échelle : 3857 → mètres au sol (cos de la latitude)
lat = QgsCoordinateTransform(WEB, QgsCoordinateReferenceSystem("EPSG:4326"), projet).transform(centre).y()
m_par_px = reglages.extent().width() * math.cos(math.radians(lat)) / L
px = 200 / m_par_px
y0 = H - 360 + 110 - 34
p.fillRect(QRectF(18, y0 - 22, px + 64, 34), QColor(255, 255, 255, 220))
p.setPen(QPen(QColor("#1A1A1A"), 2))
p.drawLine(QPointF(24, y0), QPointF(24 + px, y0))
for x in (24, 24 + px / 2, 24 + px):
    p.drawLine(QPointF(x, y0 - 6), QPointF(x, y0))
p.setFont(QFont("Arial", 9))
p.drawText(QRectF(24 + px + 6, y0 - 16, 60, 20), Qt.AlignLeft | Qt.AlignVCenter, "200 m")
# légende et sources
p.setPen(QColor("#1A1A1A"))
y = H - 360 + 110 + 12
p.setFont(QFont("Arial", 10, QFont.Bold))
p.drawText(QRectF(24, y, L - 48, 20), Qt.AlignLeft, f"État de la chaussée (relevés fictifs)")
p.setFont(QFont("Arial", 9))
for k, (code, libelle, couleur) in enumerate(domaine):
    cx_, cy_ = 32 + (k % 3) * 225, y + 34 + (k // 3) * 24
    p.setBrush(QColor(couleur))
    p.setPen(QPen(QColor("#1A1A1A"), 1))
    p.drawEllipse(QPointF(cx_, cy_), 7, 7)
    p.setPen(QColor("#1A1A1A"))
    p.drawText(QRectF(cx_ + 14, cy_ - 10, 200, 20), Qt.AlignLeft | Qt.AlignVCenter, f"{code} – {libelle}")
ligne_y = y + 34 + 2 * 24 + 6
p.setPen(QPen(QColor("#5E5E5E"), 2.5))
p.drawLine(QPointF(24, ligne_y), QPointF(42, ligne_y))
p.setPen(QPen(QColor("#1A1A1A"), 2, Qt.DashLine))
p.drawLine(QPointF(24 + 225, ligne_y), QPointF(42 + 225, ligne_y))
p.setPen(QColor("#1A1A1A"))
p.drawText(QRectF(46, ligne_y - 10, 200, 20), Qt.AlignLeft | Qt.AlignVCenter, "Tronçon de voie (réel)")
p.drawText(QRectF(46 + 225, ligne_y - 10, 200, 20), Qt.AlignLeft | Qt.AlignVCenter, "Limite communale")
p.setFont(QFont("Arial", 8))
p.setPen(QColor("#4A4A4A"))
p.drawText(QRectF(24, H - 78, L - 48, 66), Qt.AlignLeft | Qt.TextWordWrap,
           "Sources : tronçons Ville de Montreuil d'après APUR (Licence Ouverte 2.0) ; fond Plan IGN v2 (IGN, Licence Ouverte 2.0) ; "
           f"relevés : {FICTIF}. Rendu du {date.today().strftime('%d/%m/%Y')}. {MENTION}.")
p.end()
img.save(str(IMAGES / "qfield_apercu_carte.png"))

# formulaire tel que QGIS le construit (QField l'affiche avec ses propres composants, même structure)
exemple = [f for f in rl.getFeatures() if f["etat_chaussee"] == 4][0]
rl.startEditing()  # widgets actifs, comme pendant une saisie
form = QgsAttributeForm(rl, exemple, QgsAttributeEditorContext())
form.resize(600, 560)
form.setStyleSheet("QWidget { font-family: Arial; font-size: 10pt; background: #FFFFFF; }")
form.setAttribute(Qt.WA_DontShowOnScreen, True)  # rendu hors écran : aucune fenêtre ne s'affiche
form.show()
for _ in range(5):
    app.processEvents()
form.grab().save(str(IMAGES / "qfield_formulaire.png"))
form.close()
rl.rollBack()
print("aperçus : docs/img/qfield_apercu_carte.png, docs/img/qfield_formulaire.png")

print("RESULTAT=" + json.dumps({"projet": str(PROJET.relative_to(RACINE)), "controles": controles}, ensure_ascii=False))
app.exitQgis()
