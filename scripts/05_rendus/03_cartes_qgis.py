"""Construit le projet QGIS des cartes imprimées et exporte les cartes et l'atlas des 14 quartiers.

Exécution (Python de QGIS 3.34 LTR, profil QGIS temporaire : le profil de l'utilisateur n'est ni lu ni modifié) :
  & "C:\\Program Files\\QGIS 3.34.12\\bin\\python-qgis-ltr.bat" scripts\\05_rendus\\03_cartes_qgis.py

Produit :
- cartes/montreuil_cartes.qgz : projet QGIS (couches PostGIS de sig_M, styles, 6 mises en page) ;
- cartes/modeles/A4_paysage_ville.qpt et A4_paysage_est_ensemble.qpt : modèles de mise en page réutilisables ;
- cartes/styles/*.qml : un style par couche ;
- cartes/exports/svg/<carte>.svg et <carte>.json : export SVG par groupes de couches et positions des annotations,
  repris par 04_finition.py (finition Inkscape, équivalent de la reprise Illustrator du service) ;
- cartes/exports/apercu/<carte>.png : aperçu brut avant finition ;
- docs/cartes-imprimees/atlas_quartiers_velo_accidents.pdf : atlas des 14 quartiers (une page par quartier).

Export sélectif : la variable d'environnement CARTES_A_EXPORTER (identifiants séparés par des virgules, « atlas » pour
l'atlas) limite les exports à ces cartes ; le projet QGIS est toujours réécrit en entier. Exemple :
  $env:CARTES_A_EXPORTER = "velo_troncons_candidats"

Connexion PostGIS sans mot de passe : libpq lit le fichier pgpass de l'utilisateur ; aucun identifiant n'est écrit
dans le projet. Le fond Plan IGN des cartes « Est Ensemble » est lu sur le service de tuiles de la Géoplateforme
(connexion internet nécessaire). Projet personnel – démonstration.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import urllib.parse
import zipfile
from datetime import date
from pathlib import Path

from qgis.core import (
    Qgis, QgsApplication, QgsCategorizedSymbolRenderer, QgsCoordinateReferenceSystem, QgsCredentials, QgsDataSourceUri,
    QgsFeature, QgsFeatureRequest, QgsFillSymbol, QgsGeometry, QgsGeometryGeneratorSymbolLayer, QgsMapLayerLegendUtils,
    QgsVectorFileWriter, QgsPointXY, QgsLayerTreeLayer, QgsLayoutExporter,
    QgsLayoutItem, QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap, QgsLayoutItemPage,
    QgsLayoutItemPicture, QgsLayoutItemScaleBar, QgsLayoutItemShape, QgsLayoutPoint, QgsLayoutSize,
    QgsLegendRenderer, QgsLegendStyle, QgsLineSymbol, QgsMarkerSymbol, QgsNullSymbolRenderer, QgsPalLayerSettings,
    QgsPathResolver, QgsPointPatternFillSymbolLayer, QgsPrintLayout, QgsProject, QgsProjectMetadata, QgsRasterLayer,
    QgsReadWriteContext, QgsReferencedRectangle,
    QgsRectangle, QgsRendererCategory, QgsRuleBasedRenderer, QgsScaleBarSettings, QgsSettings, QgsSimpleFillSymbolLayer,
    QgsTextBufferSettings, QgsTextFormat, QgsUnitTypes, QgsVectorLayer, QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import QSize, Qt
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtXml import QDomDocument

RACINE = Path(__file__).resolve().parents[2]
CARTES = RACINE / "cartes"
MODELES = CARTES / "modeles"
STYLES = CARTES / "styles"
EXPORTS = CARTES / "exports"
PUBLIC = RACINE / "docs" / "cartes-imprimees"
PROJET_QGZ = CARTES / "montreuil_cartes.qgz"
NORD = MODELES / "nord.svg"
DATE_EXPORT = date.today().strftime("%d/%m/%Y")
MENTION = "Projet personnel – démonstration"
FICTIF = "DONNÉES FICTIVES – démonstration"
A_EXPORTER = {x.strip() for x in os.environ.get("CARTES_A_EXPORTER", "").split(",") if x.strip()}
MM = QgsUnitTypes.LayoutMillimeters


def _parametres_pg() -> dict:
    """Mêmes règles que scripts/02_etl/connexion.py : .env facultatif, jamais de mot de passe."""
    env = RACINE / ".env"
    if env.exists():
        for ligne in env.read_text(encoding="utf-8").splitlines():
            ligne = ligne.strip()
            if ligne and not ligne.startswith("#") and "=" in ligne:
                cle, val = (s.strip() for s in ligne.split("=", 1))
                if "PASSWORD" in cle.upper():
                    raise RuntimeError("Le fichier .env ne doit pas contenir de mot de passe : utiliser pgpass.")
                os.environ.setdefault(cle, val)
    return {"host": os.environ.get("PGHOST", "localhost"), "port": os.environ.get("PGPORT", "5432"),
            "user": os.environ.get("PGUSER", "postgres"), "dbname": os.environ.get("PGDATABASE", "sig_M")}


PG = _parametres_pg()
profil = tempfile.mkdtemp(prefix="qgis_profil_sig_M_")
app = QgsApplication([], True, profil)
app.initQgis()
# projet sans nom de compte Windows (saveUser) : réglage du profil temporaire, pas du profil de l'utilisateur
QgsSettings().setValue("projects/anonymize_saved_projects", True, QgsSettings.Core)


class SansIdentifiants(QgsCredentials):
    """Refuse toute demande d'identifiants : le script échoue au lieu d'ouvrir une fenêtre qui l'attendrait."""

    def request(self, realm, username, password, message, requestCredentials=True):
        raise RuntimeError(f"identifiants demandés pour {realm} : vérifier le fichier pgpass")

    def requestMasterPassword(self, password, stored=False):
        return False, password


_identifiants = SansIdentifiants()
_identifiants.setInstance(_identifiants)
projet = QgsProject.instance()
projet.setCrs(QgsCoordinateReferenceSystem("EPSG:2154"))

# ==========================================================================================================
# Couches et styles
# ==========================================================================================================

def couche_pg(nom: str, schema: str, table: str, cle: str, filtre: str = "", geom: str | None = "geom",
              type_geom=None) -> QgsVectorLayer:
    uri = QgsDataSourceUri()
    uri.setConnection(PG["host"], PG["port"], PG["dbname"], PG["user"], "")
    uri.setDataSource(schema, table, geom, filtre, cle)
    if geom:
        uri.setSrid("2154")
    if type_geom is not None:
        uri.setWkbType(type_geom)
    couche = QgsVectorLayer(uri.uri(False), nom, "postgres")
    if not couche.isValid():
        raise RuntimeError(f"couche invalide : {schema}.{table}")
    return couche


def ligne(couleur: str, largeur: float, tirets: str | None = None, cap: str = "round") -> QgsLineSymbol:
    props = {"line_color": couleur, "line_width": str(largeur), "line_width_unit": "MM", "capstyle": cap,
             "joinstyle": "round"}
    if tirets:
        props.update({"use_custom_dash": "1", "customdash": tirets, "customdash_unit": "MM"})
    return QgsLineSymbol.createSimple(props)


def surface(couleur: str | None, contour: str | None = None, largeur: float = 0.2, opacite: float = 1.0,
            tirets: str | None = None) -> QgsFillSymbol:
    props = {"color": couleur or "0,0,0,0", "style": "solid" if couleur else "no",
             "outline_style": "solid" if contour else "no", "outline_color": contour or "0,0,0,0",
             "outline_width": str(largeur), "outline_width_unit": "MM", "joinstyle": "round"}
    s = QgsFillSymbol.createSimple(props)
    if tirets and contour:
        s.symbolLayer(0).setStrokeStyle(Qt.DashLine)
    s.setOpacity(opacite)
    return s


def point(remplissage: str, taille: float, contour: str = "#000000", largeur: float = 0.25,
          forme: str = "circle") -> QgsMarkerSymbol:
    return QgsMarkerSymbol.createSimple({"name": forme, "color": remplissage, "size": str(taille), "size_unit": "MM",
                                         "outline_color": contour, "outline_width": str(largeur),
                                         "outline_width_unit": "MM", "outline_style": "solid" if contour else "no"})


def format_texte(taille: float, police: str = "Arial", gras: bool = False, couleur: str = "#000000",
                 tampon: float = 0.0, italique: bool = False) -> QgsTextFormat:
    f = QFont(police)
    f.setBold(gras)
    f.setItalic(italique)
    fmt = QgsTextFormat()
    fmt.setFont(f)
    fmt.setSize(taille)
    fmt.setSizeUnit(QgsUnitTypes.RenderPoints)
    fmt.setColor(QColor(couleur))
    if tampon:
        b = QgsTextBufferSettings()
        b.setEnabled(True)
        b.setSize(tampon)
        b.setSizeUnit(QgsUnitTypes.RenderMillimeters)
        b.setColor(QColor("#FFFFFF"))
        fmt.setBuffer(b)
    return fmt


def etiquettes(couche: QgsVectorLayer, expression: str, fmt: QgsTextFormat, placement, ligne_seule: bool = False):
    s = QgsPalLayerSettings()
    s.fieldName = expression
    s.isExpression = True
    s.placement = placement
    s.setFormat(fmt)
    try:
        s.multilineAlign = Qgis.LabelMultiLineAlignment.Center
    except AttributeError:
        s.multilineAlign = QgsPalLayerSettings.MultiCenter
    if ligne_seule:
        try:
            s.lineSettings().setPlacementFlags(Qgis.LabelLinePlacementFlag.OnLine)
        except AttributeError:
            s.placementFlags = QgsPalLayerSettings.OnLine
        s.maxCurvedCharAngleIn = 25
        s.maxCurvedCharAngleOut = -25
    couche.setLabeling(QgsVectorLayerSimpleLabeling(s))
    couche.setLabelsEnabled(True)


def categorise(champ: str, categories: list[tuple], ordre: str | None = None) -> QgsCategorizedSymbolRenderer:
    r = QgsCategorizedSymbolRenderer(champ, [QgsRendererCategory(v, s, l) for v, s, l in categories])
    if ordre:
        r.setOrderBy(QgsFeatureRequest.OrderBy([QgsFeatureRequest.OrderByClause(ordre, True)]))
        r.setOrderByEnabled(True)
    return r


def regles(liste: list[tuple]) -> QgsRuleBasedRenderer:
    racine = QgsRuleBasedRenderer.Rule(None)
    for symbole, filtre, libelle in liste:
        racine.appendChild(QgsRuleBasedRenderer.Rule(symbole, 0, 0, filtre, libelle))
    return QgsRuleBasedRenderer(racine)


def domaine(schema: str, table: str) -> list[tuple]:
    d = couche_pg(table, schema, table, "code", geom=None)
    return sorted(((f["code"], f["libelle"], f["couleur"], f["ordre"]) for f in d.getFeatures()), key=lambda x: x[3])


COUCHES: dict[str, QgsVectorLayer] = {}


def enregistrer(cle: str, couche, groupe):
    COUCHES[cle] = couche
    projet.addMapLayer(couche, False)
    groupe.addLayer(couche)
    if isinstance(couche, QgsVectorLayer):
        couche.saveNamedStyle(str(STYLES / f"{cle}.qml"))
    return couche


racine_arbre = projet.layerTreeRoot()
g_ville = racine_arbre.addGroup("Fond « Ville » (filaire)")
g_velo = racine_arbre.addGroup("Vélo")
g_voirie = racine_arbre.addGroup(f"Voirie – {FICTIF}")
g_ev = racine_arbre.addGroup("Espaces verts et chaleur")
g_sport = racine_arbre.addGroup("Équipements sportifs")
g_ee = racine_arbre.addGroup("Fond « Est Ensemble » (Plan IGN)")
for d in (STYLES, EXPORTS / "svg", EXPORTS / "apercu", EXPORTS / "atlas", PUBLIC):
    d.mkdir(parents=True, exist_ok=True)

ARIAL, NOTO = "Arial", "Noto Sans"
EV_RETENUS = "statut_ouverture = '1' AND categorie IN ('11','12','14','21','22','44') AND NOT coalesce(entree_payante, false)"

# --- Fond « Ville » : filaire noir, noms de rues, communes voisines, équipements en noir --------------------
c = couche_pg("Bords de chaussée", "carto", "bord_chaussee", "id", "zone = 'montreuil'")
c.setRenderer(QgsCategorizedSymbolRenderer("zone", [QgsRendererCategory("montreuil", ligne("#000000", 0.1), "Bord de chaussée")]))
enregistrer("bord_chaussee", c, g_ville)

c = couche_pg("Noms de voies", "carto", "nom_voie", "id")
c.setRenderer(QgsNullSymbolRenderer())
etiquettes(c, 'upper("nom")', format_texte(4.5, ARIAL, couleur="#1A1A1A", tampon=0.35), QgsPalLayerSettings.Curved, True)
enregistrer("nom_voie", c, g_ville)


c = couche_pg("Écoles, collèges, lycées et gymnases", "carto", "batiment_equipement", "cleabs")
c.setRenderer(regles([(surface("#000000"), "", "École, collège, lycée ou gymnase")]))
enregistrer("batiment_equipement", c, g_ville)

c = couche_pg("Parcs et jardins publics", "espaces_verts", "espace_vert", "id_bev", f"code_insee = '93048' AND {EV_RETENUS}")
trame = QgsPointPatternFillSymbolLayer()
trame.setDistanceX(1.1)
trame.setDistanceY(1.1)
trame.setDistanceXUnit(QgsUnitTypes.RenderMillimeters)
trame.setDistanceYUnit(QgsUnitTypes.RenderMillimeters)
trame.setSubSymbol(point("#36A35F", 0.32, contour=None))
trame.setClipMode(Qgis.MarkerClipMode.CompletelyWithin)  # sans découpe : export SVG propre
s_trame = surface(None, "#36A35F", 0.15)
s_trame.insertSymbolLayer(0, trame)
c.setRenderer(QgsCategorizedSymbolRenderer("statut_ouverture", [QgsRendererCategory("1", s_trame, "Parc ou jardin public")]))
enregistrer("parc_trame", c, g_ville)

c = couche_pg("Limite communale", "ref", "emprise", "code", "code = 'montreuil'")
c.setRenderer(QgsCategorizedSymbolRenderer("code", [QgsRendererCategory("montreuil", surface(None, "#000000", 0.35), "Limite communale")]))
enregistrer("limite_commune", c, g_ville)

# --- Vélo : couleurs de la carte du service (domaine mobilite.dom_categorie_cyclable) ------------------------
cats = []
for code, libelle, couleur, _ in domaine("mobilite", "dom_categorie_cyclable"):
    if code == "AUCUN":
        continue
    largeur = 0.6 if code in ("DOUBLE_SENS", "AUTRE") else 1.2
    libelle = {"MIXTE": "Mixte piéton-vélo", "DOUBLE_SENS": "Double sens cyclable"}.get(code, libelle)
    cats.append((code, ligne(couleur, largeur), libelle))
c = couche_pg("Aménagements cyclables", "mobilite", "amenagement_cyclable", "id_local",
              "code_insee = '93048' AND categorie <> 'AUCUN'")
presentes = c.uniqueValues(c.fields().indexOf("categorie"))
cats = [x for x in cats if x[0] in presentes]
c.setRenderer(categorise("categorie", cats, "CASE WHEN \"categorie\" IN ('DOUBLE_SENS','AUTRE') THEN 0 ELSE 1 END"))
enregistrer("amenagement_cyclable", c, g_velo)

c = couche_pg("Chaînons manquants", "mobilite", "ana_discontinuite_cyclable", "id",
              "ST_Intersects(geom, (SELECT e.geom FROM ref.emprise e WHERE e.code = 'montreuil'))",
              type_geom=Qgis.WkbType.LineString)
anneau = QgsGeometryGeneratorSymbolLayer.create({"geometryModifier": "centroid($geometry)", "SymbolType": "Marker"})
anneau.setSubSymbol(point("0,0,0,0", 3.2, "#1F2937", 0.5))
s_coupure = QgsLineSymbol()
s_coupure.changeSymbolLayer(0, anneau)
c.setRenderer(regles([
    (ligne("#1F2937", 0.9, "1.6;1", cap="flat"), "\"type_chainon\" LIKE 'Liaison%'", "Chaînon à créer (30 à 300 m)"),
    (s_coupure, "\"type_chainon\" LIKE 'Coupure%'", "Coupure en carrefour (< 30 m)"),
]))
enregistrer("chainon_manquant", c, g_velo)

c = couche_pg("Accidents piéton ou vélo 2021-2025", "mobilite", "ana_accident_mode_actif", "num_acc")
c.setRenderer(regles([
    (point("#FFFFFF", 1.7, "#1A1A1A", 0.35), "\"gravite\" = 'LEGER'", "Accident avec blessés légers"),
    (point("#1A1A1A", 2.5, "#FFFFFF", 0.2), "\"gravite\" IN ('GRAVE','MORTEL')", "Accident avec tué ou blessé hospitalisé"),
]))
enregistrer("accident_mode_actif", c, g_velo)

c = couche_pg("Zones d'accumulation d'accidents", "mobilite", "ana_zone_accumulation", "id", geom="emprise")
c.setRenderer(regles([(surface(None, "#1A1A1A", 0.35, tirets="1"), "", "Zone d'accumulation (3 accidents ou plus à moins de 50 m)")]))
enregistrer("zone_accumulation", c, g_velo)

c = couche_pg("Réseau cyclable structurant existant", "mobilite", "ana_continuite_cyclable", "id_local", "a_montreuil",
              type_geom=Qgis.WkbType.LineString)
c.setRenderer(regles([(ligne("#8DB89A", 1.0), "", "Aménagement cyclable structurant existant")]))
enregistrer("reseau_structurant", c, g_velo)

c = couche_pg("Tronçons cyclables candidats", "mobilite", "ana_velo_candidat", "id", type_geom=Qgis.WkbType.MultiLineString)
c.setRenderer(regles([
    (ligne("#E7A59D", 1.3), "\"famille\" LIKE 'Axe%' AND \"rang\" > 5", "Autre axe sans aménagement"),
    (ligne("#1F2937", 0.9, "1.6;1", cap="flat"), "\"famille\" LIKE 'Chaînon%' AND \"rang\" > 5", "Autre chaînon manquant"),
    (ligne("#C0392B", 2.2), "\"famille\" LIKE 'Axe%' AND \"rang\" <= 5", "Axe sans aménagement : 5 premiers (A1 à A5)"),
    (ligne("#1F2937", 2.2), "\"famille\" LIKE 'Chaînon%' AND \"rang\" <= 5", "Chaînon manquant : 5 premiers (C1 à C5)"),
]))
enregistrer("candidat_velo", c, g_velo)

# --- Voirie : priorités SIMULÉES -----------------------------------------------------------------------------
PRIORITES = [
    ("Sans besoin", ligne("#D4D4D4", 0.35), "Sans besoin"),
    ("Gestion départementale ou nationale", ligne("#9E9E9E", 0.5, "1.2;0.8", cap="flat"), "Voie départementale ou nationale"),
    ("Déjà programmé ou en chantier", ligne("#2C7FB8", 0.9), "Déjà programmé ou en chantier"),
    ("P3 – à surveiller", ligne("#FC9272", 0.9), "P3 – à surveiller"),
    ("P2 – à programmer", ligne("#EF3B2C", 1.2), "P2 – à programmer"),
    ("P1 – urgente", ligne("#A50F15", 1.7), "P1 – urgente"),
]
c = couche_pg(f"Priorité de travaux – {FICTIF}", "voirie", "ana_priorite_troncon_fictif", "n_sq_tv")
ordre = "CASE \"priorite\" " + " ".join(f"WHEN '{v}' THEN {i}" for i, (v, _, _) in enumerate(PRIORITES)) + " END"
c.setRenderer(categorise("priorite", list(reversed(PRIORITES)), ordre))
enregistrer("priorite_troncon_FICTIF", c, g_voirie)

# --- Espaces verts et chaleur (variante Est Ensemble) -----------------------------------------------------
CLASSES_EV = [(1, "#43A888", "150 m ou moins"), (2, "#90BD6D", "150 à 300 m"),
              (3, "#F7C54F", "300 à 600 m"), (4, "#F2732E", "plus de 600 m")]
c = couche_pg("Accès à pied à un espace vert public", "carto", "batiment_acces_ev", "cleabs")
c.setRenderer(categorise("classe", [(k, surface(col), lib) for k, col, lib in CLASSES_EV]))
enregistrer("batiment_acces_ev", c, g_ev)

c = couche_pg("Espaces verts publics", "espaces_verts", "espace_vert", "id_bev")
c.setRenderer(regles([
    (surface("#36A35F", "#6E6E6E", 0.1), EV_RETENUS, "Espace vert public en accès libre (retenu)"),
    (surface("#36A35F", "#6E6E6E", 0.1, opacite=0.35), f"NOT ({EV_RETENUS})",
     "Autre espace vert (fermé, payant, familial)"),
]))
enregistrer("espace_vert", c, g_ev)

c = couche_pg("Quartier en carence cumulée", "espaces_verts", "ana_quartier_ev_chaleur", "id_quartier", "typologie = 'Carence cumulée'")
c.setRenderer(regles([(surface(None, "#B3123C", 0.9), "", "Quartier en carence cumulée")]))
enregistrer("quartier_carence_cumulee", c, g_ev)

c = couche_pg("Quartiers", "ref", "quartier", "id")
c.setRenderer(regles([(surface(None, "#828282", 0.35), "", "Limite de quartier")]))
etiquettes(c, '"nom"', format_texte(6.5, NOTO, True, "#3A3A3A", tampon=0.6), QgsPalLayerSettings.OverPoint)
enregistrer("quartier", c, g_ev)

# --- Équipements sportifs (variante Est Ensemble) ----------------------------------------------------------
BIVARIEE = {"1-1": "#E8E8E8", "2-1": "#E4ACAC", "3-1": "#C85A5A",
            "1-2": "#B0D5DF", "2-2": "#AD9EA5", "3-2": "#985356",
            "1-3": "#64ACBE", "2-3": "#627F8C", "3-3": "#574249"}
c = couche_pg("Desserte des 6-17 ans et pauvreté (IRIS)", "equipements", "ana_sport_iris", "code_iris")
c.setRenderer(categorise("classe_bivariee", [(k, surface(v, "#FFFFFF", 0.13, opacite=0.88), k) for k, v in BIVARIEE.items()]))
enregistrer("sport_iris_bivariee", c, g_sport)

c = couche_pg("Quartiers prioritaires (QPV 2024)", "ref", "qpv", "code_qp", "'93048' = ANY(codes_insee)")
c.setRenderer(regles([(surface(None, "#000000", 0.35, tirets="1"), "", "Quartier prioritaire (QPV 2024)")]))
enregistrer("qpv", c, g_sport)

c = couche_pg("Équipements sportifs en accès libre", "carto", "equipement_sport_libre", "equip_numero")
c.setRenderer(regles([(point("#FFFFFF", 2.3, "#000000", 0.35), "", "Équipement sportif en accès libre")]))
enregistrer("equipement_sport_libre", c, g_sport)

# --- Fond « Est Ensemble » : Plan IGN estompé, masque hors commune, contour noir -----------------------------
URL_PLAN_IGN = ("https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0"
                "&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&TILEMATRIXSET=PM&FORMAT=image/png"
                "&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}")
plan_ign = QgsRasterLayer("type=xyz&zmin=0&zmax=19&url=" + urllib.parse.quote(URL_PLAN_IGN, safe=":/?={}"),
                          "Plan IGN v2 (estompé)", "wms")
if not plan_ign.isValid():
    raise RuntimeError("Plan IGN : couche de tuiles invalide")
plan_ign.setOpacity(0.55)
plan_ign.hueSaturationFilter().setGrayscaleMode(plan_ign.hueSaturationFilter().GrayscaleLuminosity)
enregistrer("plan_ign", plan_ign, g_ee)

c = couche_pg("Masque hors commune", "carto", "masque", "code", "code = 'montreuil'")
c.setRenderer(regles([(surface("#FFFFFF", opacite=0.5), "", "Hors commune")]))
enregistrer("masque_commune", c, g_ee)

c = couche_pg("Contour de la commune", "ref", "emprise", "code", "code = 'montreuil'")
c.setRenderer(regles([(surface(None, "#000000", 0.8), "", "Limite communale")]))
enregistrer("contour_commune_ee", c, g_ee)

EMPRISE_COMMUNE = next(COUCHES["limite_commune"].getFeatures()).geometry().boundingBox()

# ==========================================================================================================
# Modèles de mise en page (.qpt)
# ==========================================================================================================

def item_texte(layout, ident: str, texte: str, x, y, l, h, fmt: QgsTextFormat, halign=Qt.AlignLeft,
               valign=Qt.AlignTop, ref=QgsLayoutItem.UpperLeft) -> QgsLayoutItemLabel:
    t = QgsLayoutItemLabel(layout)
    t.setId(ident)
    t.setText(texte)
    try:
        t.setTextFormat(fmt)
    except AttributeError:
        t.setFont(fmt.font())
        t.setFontColor(fmt.color())
    t.setHAlign(halign)
    t.setVAlign(valign)
    t.setReferencePoint(ref)
    layout.addLayoutItem(t)
    t.attemptResize(QgsLayoutSize(l, h, MM))
    t.attemptMove(QgsLayoutPoint(x, y, MM))
    return t


def item_rectangle(layout, ident: str, x, y, l, h, symbole: QgsFillSymbol) -> QgsLayoutItemShape:
    r = QgsLayoutItemShape(layout)
    r.setId(ident)
    r.setShapeType(QgsLayoutItemShape.Rectangle)
    r.setSymbol(symbole)
    layout.addLayoutItem(r)
    r.attemptResize(QgsLayoutSize(l, h, MM))
    r.attemptMove(QgsLayoutPoint(x, y, MM))
    return r


def style_legende(legende: QgsLayoutItemLegend, police: str, taille: float, taille_groupe: float):
    for style, fmt in ((QgsLegendStyle.SymbolLabel, format_texte(taille, police)),
                       (QgsLegendStyle.Group, format_texte(taille_groupe, police, True)),
                       (QgsLegendStyle.Subgroup, format_texte(taille_groupe, police, True)),
                       (QgsLegendStyle.Title, format_texte(taille_groupe + 1, police, True))):
        try:
            legende.rstyle(style).setTextFormat(fmt)
        except AttributeError:
            legende.setStyleFont(style, fmt.font())


def nouvelle_page(nom: str) -> QgsPrintLayout:
    layout = QgsPrintLayout(projet)
    layout.initializeDefaults()
    layout.setName(nom)
    layout.pageCollection().page(0).setPageSize("A4", QgsLayoutItemPage.Landscape)
    return layout


def gabarit_ville() -> QgsPrintLayout:
    """Grille de la carte « Aménagements cyclables 2022 » du service (mesures relevées sur le PDF, en mm)."""
    lay = nouvelle_page("Modèle Ville A4 paysage")
    carte = QgsLayoutItemMap(lay)
    carte.setId("carte")
    carte.setFrameEnabled(False)
    carte.setBackgroundColor(QColor("#FFFFFF"))
    lay.addLayoutItem(carte)
    carte.setCrs(QgsCoordinateReferenceSystem("EPSG:2154"))
    carte.zoomToExtent(EMPRISE_COMMUNE)  # emprise valide avant le redimensionnement (sinon hauteur indéterminée)
    carte.attemptResize(QgsLayoutSize(297, 210, MM))
    carte.attemptMove(QgsLayoutPoint(0, 0, MM))
    carte.zoomToExtent(EMPRISE_COMMUNE)

    leg = QgsLayoutItemLegend(lay)
    leg.setId("legende")
    leg.setTitle("")
    leg.setLinkedMap(carte)
    leg.setFrameEnabled(False)
    leg.setBackgroundEnabled(False)
    leg.setSymbolWidth(9)
    leg.setSymbolHeight(3.2)
    leg.setColumnCount(2)
    leg.setSplitLayer(True)
    leg.setEqualColumnWidth(False)
    leg.setWrapString("|")
    style_legende(leg, ARIAL, 8.5, 8.5)
    leg.setReferencePoint(QgsLayoutItem.LowerRight)
    lay.addLayoutItem(leg)
    leg.attemptMove(QgsLayoutPoint(290, 183, MM))

    item_texte(lay, "sources", "Sources :", 8, 204, 118, 22, format_texte(5.8, ARIAL, couleur="#333333"), Qt.AlignLeft,
               Qt.AlignBottom, QgsLayoutItem.LowerLeft)
    item_rectangle(lay, "cartouche", 177, 185, 110, 18, surface("#FFFFFF", "#000000", 0.3))
    item_texte(lay, "date", DATE_EXPORT, 179, 186, 30, 4, format_texte(7, ARIAL))
    item_texte(lay, "mention", MENTION.upper(), 177, 186, 110, 4, format_texte(7, ARIAL, True), Qt.AlignHCenter)
    item_texte(lay, "titre", "Titre de la carte", 179, 190.5, 106, 12, format_texte(13, ARIAL, True), Qt.AlignHCenter, Qt.AlignVCenter)
    item_texte(lay, "pied", "chemin du projet", 177, 203.6, 110, 3, format_texte(5, ARIAL, couleur="#555555"), Qt.AlignRight)

    sb = QgsLayoutItemScaleBar(lay)
    sb.setId("echelle")
    sb.setStyle("Single Box")
    sb.setLinkedMap(carte)
    sb.setUnits(QgsUnitTypes.DistanceMeters)
    sb.setUnitLabel("m")
    sb.setMapUnitsPerScaleBarUnit(1)
    sb.setSegmentSizeMode(QgsScaleBarSettings.SegmentSizeFixed)
    sb.setUnitsPerSegment(250)
    sb.setNumberOfSegments(2)
    sb.setNumberOfSegmentsLeft(0)
    sb.setHeight(1.6)
    sb.setTextFormat(format_texte(7, ARIAL))
    sb.setReferencePoint(QgsLayoutItem.UpperMiddle)
    lay.addLayoutItem(sb)
    sb.update()
    sb.attemptMove(QgsLayoutPoint(148.5, 192, MM))

    nord = QgsLayoutItemPicture(lay)
    nord.setId("nord")
    nord.setPicturePath(str(NORD))
    lay.addLayoutItem(nord)
    nord.attemptResize(QgsLayoutSize(4.5, 6.75, MM))
    nord.attemptMove(QgsLayoutPoint(166, 190, MM))
    return lay


def gabarit_est_ensemble() -> QgsPrintLayout:
    """Grille des cartes de l'Observatoire (« Les équipements d'Est Ensemble 2026 ») : titre centré en haut,
    légende encadrée en bas à gauche, sources et date en bas à droite, police Noto Sans."""
    lay = nouvelle_page("Modèle Est Ensemble A4 paysage")
    item_texte(lay, "titre", "Titre de la carte", 10, 5, 277, 12, format_texte(22, NOTO, True, "#121212"), Qt.AlignHCenter, Qt.AlignVCenter)
    item_texte(lay, "sous_titre", f"Montreuil (93) – {MENTION}", 10, 17, 277, 5, format_texte(10, NOTO, couleur="#585858"), Qt.AlignHCenter)
    carte = QgsLayoutItemMap(lay)
    carte.setId("carte")
    carte.setFrameEnabled(True)
    carte.setFrameStrokeColor(QColor("#CECECE"))
    carte.setFrameStrokeWidth(QgsLayoutMeasurementMm(0.25))
    lay.addLayoutItem(carte)
    carte.setCrs(QgsCoordinateReferenceSystem("EPSG:2154"))
    carte.zoomToExtent(EMPRISE_COMMUNE)
    carte.attemptResize(QgsLayoutSize(285, 181, MM))
    carte.attemptMove(QgsLayoutPoint(6, 24, MM))
    carte.zoomToExtent(EMPRISE_COMMUNE)

    leg = QgsLayoutItemLegend(lay)
    leg.setId("legende")
    leg.setTitle("Légende")
    leg.setLinkedMap(carte)
    leg.setFrameEnabled(True)
    leg.setFrameStrokeColor(QColor("#CECECE"))
    leg.setFrameStrokeWidth(QgsLayoutMeasurementMm(0.3))
    leg.setBackgroundEnabled(True)
    leg.setBackgroundColor(QColor(255, 255, 255, 235))
    leg.setSymbolWidth(6)
    leg.setSymbolHeight(3.6)
    leg.setBoxSpace(2.5)
    leg.setWrapString("|")
    style_legende(leg, NOTO, 7.5, 8)
    leg.setReferencePoint(QgsLayoutItem.LowerLeft)
    lay.addLayoutItem(leg)
    leg.attemptMove(QgsLayoutPoint(9, 202, MM))

    item_texte(lay, "sources", "Sources", 287, 203, 112, 16, format_texte(6, NOTO, couleur="#333333"), Qt.AlignRight,
               Qt.AlignBottom, QgsLayoutItem.LowerRight)
    sb = QgsLayoutItemScaleBar(lay)
    sb.setId("echelle")
    sb.setStyle("Line Ticks Up")
    sb.setLinkedMap(carte)
    sb.setUnits(QgsUnitTypes.DistanceMeters)
    sb.setUnitLabel("m")
    sb.setMapUnitsPerScaleBarUnit(1)
    sb.setSegmentSizeMode(QgsScaleBarSettings.SegmentSizeFixed)
    sb.setUnitsPerSegment(500)
    sb.setNumberOfSegments(1)
    sb.setNumberOfSegmentsLeft(0)
    sb.setHeight(1.5)
    sb.setTextFormat(format_texte(7, NOTO))
    sb.setReferencePoint(QgsLayoutItem.LowerRight)
    lay.addLayoutItem(sb)
    sb.update()
    sb.attemptMove(QgsLayoutPoint(287, 186, MM))
    nord = QgsLayoutItemPicture(lay)
    nord.setId("nord")
    nord.setPicturePath(str(NORD))
    lay.addLayoutItem(nord)
    nord.attemptResize(QgsLayoutSize(5, 7.5, MM))
    nord.attemptMove(QgsLayoutPoint(281.5, 168, MM))
    return lay


from qgis.core import QgsLayoutMeasurement  # noqa: E402


def QgsLayoutMeasurementMm(v: float) -> QgsLayoutMeasurement:  # noqa: N802
    return QgsLayoutMeasurement(v, MM)


GABARITS = {"ville": MODELES / "A4_paysage_ville.qpt", "est_ensemble": MODELES / "A4_paysage_est_ensemble.qpt"}


def contexte_modele(qpt: Path) -> QgsReadWriteContext:
    """Chemins du modèle (pictogramme du nord) écrits et lus relativement au fichier .qpt : le modèle reste portable
    et ne contient aucun chemin du poste."""
    ctx = QgsReadWriteContext()
    ctx.setPathResolver(QgsPathResolver(str(qpt)))
    return ctx


for cle, fabrique in (("ville", gabarit_ville), ("est_ensemble", gabarit_est_ensemble)):
    if not fabrique().saveAsTemplate(str(GABARITS[cle]), contexte_modele(GABARITS[cle])):
        raise RuntimeError(f"échec de l'écriture du modèle {GABARITS[cle]}")
    if str(RACINE.as_posix()) in GABARITS[cle].read_text(encoding="utf-8").replace("\\", "/"):
        raise RuntimeError(f"chemin absolu dans le modèle {GABARITS[cle]}")


def depuis_modele(cle: str, nom: str) -> QgsPrintLayout:
    """Crée une mise en page à partir du fichier .qpt, comme on le ferait dans QGIS (Projet > Nouvelle depuis un modèle)."""
    lay = QgsPrintLayout(projet)
    doc = QDomDocument()
    doc.setContent(GABARITS[cle].read_text(encoding="utf-8"))
    _, ok = lay.loadFromTemplate(doc, contexte_modele(GABARITS[cle]))
    if not ok:
        raise RuntimeError(f"modèle illisible : {GABARITS[cle]}")
    lay.setName(nom)
    projet.layoutManager().addLayout(lay)
    return lay


# ==========================================================================================================
# Cartes
# ==========================================================================================================
meta = QgsProjectMetadata()
meta.setTitle("Cartes imprimées – SIG Montreuil (Projet personnel – démonstration)")
meta.setAbstract("Projet QGIS des cartes imprimées et de l'atlas des quartiers, construit par scripts/05_rendus/03_cartes_qgis.py. "
                 "Couches lues dans la base PostGIS sig_M (connexion par pgpass, sans mot de passe enregistré). "
                 f"La couche « Voirie » contient des {FICTIF}.")
meta.setAuthor(MENTION)
meta.setHistory(["Licences : code MIT ; données sous Licence Ouverte 2.0 et ODbL selon les couches "
                 "(voir docs/couches/catalogue.json)."])
meta.setLanguage("fr")
projet.setMetadata(meta)
projet.setTitle(meta.title())


def cadrer(carte: QgsLayoutItemMap, echelle: float, gauche_mm: float | None = None, haut_mm: float | None = None,
           droite_mm: float | None = None):
    """Place la commune dans le cadre à gauche_mm (ou droite_mm) et haut_mm du bord du cadre (sinon centrée)."""
    l_mm, h_mm = carte.rect().width(), carte.rect().height()
    m = echelle / 1000.0  # mètres par mm de papier
    e = EMPRISE_COMMUNE
    if droite_mm is not None:
        x0 = e.xMaximum() + droite_mm * m - l_mm * m
    else:
        x0 = e.xMinimum() - gauche_mm * m if gauche_mm is not None else e.center().x() - l_mm * m / 2
    y1 = e.yMaximum() + haut_mm * m if haut_mm is not None else e.center().y() + h_mm * m / 2
    carte.zoomToExtent(QgsRectangle(x0, y1 - h_mm * m, x0 + l_mm * m, y1))
    carte.setScale(echelle)


def legende(lay: QgsPrintLayout, elements: list):
    """elements : (clé de couche, titre affiché ou None pour masquer le titre de couche) ou ('groupe', titre, [...])."""
    leg: QgsLayoutItemLegend = lay.itemById("legende")
    leg.setAutoUpdateModel(False)
    racine = leg.model().rootGroup()
    racine.removeAllChildren()

    def ajouter(parent, cle, titre, libelles=None):
        noeud = parent.addLayer(COUCHES[cle])
        if titre:
            noeud.setCustomProperty("legend/title-label", titre)
            QgsLegendRenderer.setNodeLegendStyle(noeud, QgsLegendStyle.Subgroup)
        else:
            QgsLegendRenderer.setNodeLegendStyle(noeud, QgsLegendStyle.Hidden)
        for i, texte in (libelles or {}).items():  # libellé propre à cette légende (retour à la ligne « | »)
            QgsMapLayerLegendUtils.setLegendNodeUserLabel(noeud, i, texte)
        if libelles:
            leg.model().refreshLayerLegend(noeud)

    for el in elements:
        if el[0] == "groupe":
            grp = racine.addGroup(el[1])
            for sous_el in el[2]:
                ajouter(grp, *sous_el)
        else:
            ajouter(racine, *el)
    # Pas de filtre « selon le contenu de la carte » : en script, son test de visibilité en tâche de fond occupe
    # les connexions PostGIS et bloque l'export. Les catégories sont limitées aux valeurs présentes à la source.
    leg.refresh()
    leg.adjustBoxSize()


ETIQUETTES_GPKG = CARTES / "donnees" / "etiquettes_communes_voisines.gpkg"
COMMUNES_VOISINES = couche_pg("Communes (contexte)", "ref", "commune", "code_insee", "dans_emprise AND code_insee <> '93048'")


def etiquettes_voisines(lay: QgsPrintLayout, carte: QgsLayoutItemMap, ident: str, zones_mm: list) -> QgsVectorLayer:
    """Nom de chaque commune voisine placé, sur cette mise en page, au pôle d'inaccessibilité de la partie de la commune
    visible dans le cadre et libre de tout habillage (légende, cartouche, sources, encadrés), à 150 m au moins de
    Montreuil. Le nom n'est écrit que si son rectangle tient entièrement dans cette partie libre.
    Les points sont enregistrés dans cartes/donnees/etiquettes_communes_voisines.gpkg (une couche par carte)."""
    # La légende ne prend sa taille définitive qu'au premier rendu : rendu d'essai à basse résolution avant le calcul.
    QgsLayoutExporter(lay).renderPageToImage(0, QSize(297 * 2, 210 * 2))
    e = carte.extent()
    m = e.width() / carte.rect().width()  # mètres par mm
    pos = carte.positionWithUnits()

    def zone(x, y, l, h):
        x0 = e.xMinimum() + (x - pos.x()) * m
        y1 = e.yMaximum() - (y - pos.y()) * m
        return QgsGeometry.fromRect(QgsRectangle(x0, y1 - h * m, x0 + l * m, y1))

    libre = QgsGeometry.fromRect(e).buffer(-6 * m, 2)
    for it in lay.items():
        if isinstance(it, QgsLayoutItem) and not isinstance(it, QgsLayoutItemPage) and it.id() not in ("", "carte"):
            r = it.sceneBoundingRect()
            if r.width() > 0 and r.height() > 0:
                libre = libre.difference(zone(r.x() - 2, r.y() - 2, r.width() + 4, r.height() + 4))
                carte.addLabelBlockingItem(it)  # aucune étiquette (rues, communes) sous l'habillage
    for x, y, l, h in zones_mm:
        libre = libre.difference(zone(x - 2, y - 2, l + 4, h + 4))
    libre = libre.difference(next(COUCHES["limite_commune"].getFeatures()).geometry().buffer(150, 8))

    groupes: dict[str, list] = {}
    for f in COMMUNES_VOISINES.getFeatures():
        nom = "Paris" if f["est_arrondissement"] else f["nom"]
        groupes.setdefault(nom, []).append(f.geometry())
    taille_mm = 12 * 0.3528
    sortie = QgsVectorLayer("Point?crs=EPSG:2154&field=nom:string(60)&field=texte:string(80)", ident, "memory")
    entites = []
    for nom, geoms in sorted(groupes.items()):
        z = QgsGeometry.unaryUnion(geoms).intersection(libre)
        if z.isEmpty():
            continue
        texte = nom.upper().replace("-SOUS-", "-SOUS-" + chr(10)).replace("-LE-", "-LE-" + chr(10)) if len(nom) > 10 else nom.upper()
        lignes = texte.split(chr(10))
        demi_l = max(len(x) for x in lignes) * 0.64 * taille_mm * m / 2
        demi_h = len(lignes) * 1.25 * taille_mm * m / 2
        pole, _ = z.poleOfInaccessibility(5)
        candidats = [pole.asPoint()]
        b = z.boundingBox()
        pas = 60.0
        xs = [b.xMinimum() + i * pas for i in range(int(b.width() / pas) + 1)]
        ys = [b.yMinimum() + j * pas for j in range(int(b.height() / pas) + 1)]
        grille = [QgsPointXY(x, y) for x in xs for y in ys]
        grille.sort(key=lambda q: q.sqrDist(candidats[0]))
        for c in candidats + grille:
            rect = QgsGeometry.fromRect(QgsRectangle(c.x() - demi_l, c.y() - demi_h, c.x() + demi_l, c.y() + demi_h))
            if z.contains(rect):
                f = QgsFeature(sortie.fields())
                f.setAttributes([nom, texte])
                f.setGeometry(QgsGeometry.fromPointXY(c))
                entites.append(f)
                break
    sortie.dataProvider().addFeatures(entites)
    ETIQUETTES_GPKG.parent.mkdir(parents=True, exist_ok=True)
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = "GPKG"
    opts.layerName = ident
    opts.actionOnExistingFile = (QgsVectorFileWriter.CreateOrOverwriteLayer if ETIQUETTES_GPKG.exists()
                                 else QgsVectorFileWriter.CreateOrOverwriteFile)
    err = QgsVectorFileWriter.writeAsVectorFormatV3(sortie, str(ETIQUETTES_GPKG), projet.transformContext(), opts)
    if err[0] != QgsVectorFileWriter.NoError:
        raise RuntimeError(f"étiquettes {ident} : {err}")
    couche = QgsVectorLayer(f"{ETIQUETTES_GPKG}|layername={ident}", f"Communes voisines ({ident})", "ogr")
    couche.setRenderer(QgsNullSymbolRenderer())
    etiquettes(couche, '"texte"', format_texte(12, ARIAL), QgsPalLayerSettings.OverPoint)
    enregistrer(f"etiquette_commune_{ident}", couche, g_ville)
    print(f"  noms des communes voisines placés : {', '.join(f['nom'] for f in entites)}")
    return couche


def textes(lay, **valeurs):
    for ident, texte in valeurs.items():
        lay.itemById(ident).setText(texte)


def en_mm(carte: QgsLayoutItemMap, x: float, y: float) -> tuple[float, float]:
    e = carte.extent()
    pos = carte.positionWithUnits()
    return (round(pos.x() + (x - e.xMinimum()) / e.width() * carte.rect().width(), 2),
            round(pos.y() + (e.yMaximum() - y) / e.height() * carte.rect().height(), 2))


def exporter(lay: QgsPrintLayout, ident: str, annotations: dict, dpi: int = 300):
    if A_EXPORTER and ident not in A_EXPORTER:
        print(f"non exporté (CARTES_A_EXPORTER) : {ident}")
        return
    exp = QgsLayoutExporter(lay)
    s = QgsLayoutExporter.SvgExportSettings()
    s.dpi = dpi
    s.exportAsLayers = True
    s.forceVectorOutput = True
    s.exportMetadata = True
    s.simplifyGeometries = False
    try:
        s.textRenderFormat = Qgis.TextRenderFormat.AlwaysText
    except AttributeError:
        from qgis.core import QgsRenderContext
        s.textRenderFormat = QgsRenderContext.TextFormatAlwaysText
    r = exp.exportToSvg(str(EXPORTS / "svg" / f"{ident}.svg"), s)
    if r != QgsLayoutExporter.Success:
        raise RuntimeError(f"échec de l'export SVG de {ident} ({r})")
    img = QgsLayoutExporter.ImageExportSettings()
    img.dpi = 100
    exp.exportToImage(str(EXPORTS / "apercu" / f"{ident}.png"), img)
    c = lay.itemById("carte")
    annotations.update({"carte": ident, "mise_en_page": lay.name(), "page_mm": [297, 210], "dpi_export": dpi,
                        "date_export": DATE_EXPORT,
                        "cadre_carte_mm": [round(c.pos().x(), 3), round(c.pos().y(), 3), round(c.rect().width(), 3),
                                           round(c.rect().height(), 3)]})
    (EXPORTS / "svg" / f"{ident}.json").write_text(json.dumps(annotations, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"exporté : {ident}")


def pied(lay, nom):
    textes(lay, pied=f"cartes/montreuil_cartes.qgz – mise en page « {nom} » – export du {DATE_EXPORT}")


SOURCE_FOND_VILLE = "Fond : IGN, BD TOPO 2026 (bords de chaussée dérivés des tronçons de route, noms de voies), Licence Ouverte 2.0."

# --- Carte 1 : vélo (modèle Ville) -------------------------------------------------------------------------
NOM = "Vélo – aménagements et chaînons manquants"
lay = depuis_modele("ville", NOM)
carte = lay.itemById("carte")
carte.setLayers([COUCHES[k] for k in ("nom_voie", "chainon_manquant", "amenagement_cyclable",
                                      "batiment_equipement", "parc_trame", "bord_chaussee", "limite_commune")])
carte.setKeepLayerSet(True)
cadrer(carte, 20000, gauche_mm=30, haut_mm=9)
legende(lay, [("amenagement_cyclable", None), ("chainon_manquant", None), ("parc_trame", None),
              ("batiment_equipement", None)])
textes(lay, titre="Aménagements cyclables et chaînons manquants du réseau",
       sources="Sources : aménagements cyclables Geovelo d'après OpenStreetMap, extraction du 03/11/2026 "
               "(© contributeurs OpenStreetMap, ODbL) ; espaces verts : L'Institut Paris Region (LO 2.0). "
               "Chaînons manquants : calcul du projet, plus court chemin entre deux réseaux sur les routes BD TOPO ; "
               "seuils de 30 et 300 m (cas d'usage 2). " + SOURCE_FOND_VILLE + " Catégories : nomenclature de la carte "
               "du service (2022), complétée pour les double-sens et voies vertes.")
pied(lay, NOM)
annot = []
deja = set()
for f in sorted(COUCHES["chainon_manquant"].getFeatures(), key=lambda f: -float(f["gain_par_metre"])):
    if f["voie"] in deja or len(annot) == 5:
        continue
    deja.add(f["voie"])
    p = f.geometry().centroid().asPoint()
    km = str(round(float(f["km_raccordes"]), 1)).replace(".", ",")
    annot.append({"num": len(annot) + 1, "xy_mm": en_mm(carte, p.x(), p.y()),
                  "texte": f"{f['voie']} : {round(float(f['longueur_chainon_m']))} m à créer pour raccorder {km} km"})
ENCADRE = [8, 8, 52, 40]
carte.setLayers([etiquettes_voisines(lay, carte, "velo", [ENCADRE])] + carte.layers())
exporter(lay, "velo_amenagements_chainons", {"titre_encadre": "Chaînons au meilleur gain de continuité",
                                              "encadre_mm": ENCADRE, "annotations": annot})

# --- Carte 1 bis : vélo, tronçons candidats classés (modèle Ville) ----------------------------------------
NOM = "Vélo – tronçons candidats à aménager"
lay = depuis_modele("ville", NOM)
carte = lay.itemById("carte")
carte.setLayers([COUCHES[k] for k in ("nom_voie", "candidat_velo", "reseau_structurant", "batiment_equipement",
                                      "parc_trame", "bord_chaussee", "limite_commune")])
carte.setKeepLayerSet(True)
cadrer(carte, 20000, gauche_mm=30, haut_mm=9)
legende(lay, [("reseau_structurant", None), ("candidat_velo", None), ("parc_trame", None), ("batiment_equipement", None)])
textes(lay, titre="Tronçons cyclables candidats : une aide à la décision",
       sources="Sources : aménagements cyclables Geovelo d'après OpenStreetMap, extraction du 03/11/2026 "
               "(© contributeurs OpenStreetMap, ODbL) ; accidents BAAC 2021-2025 (ONISR), population INSEE 2023, "
               "établissements scolaires, QPV 2024 (ANCT), réseau Vélo Île-de-France (Région), Licence Ouverte 2.0. "
               "Classement du projet par famille : continuité 30, sécurité 25, habitants 20, pôles 15, QPV 5, VIF 5 "
               "(cas d'usage 2). À croiser avec le Plan vélo et le terrain. " + SOURCE_FOND_VILLE)
pied(lay, NOM)
annot = []
for f in sorted(COUCHES["candidat_velo"].getFeatures(), key=lambda f: (str(f["id"])[0], int(f["rang"]))):
    if int(f["rang"]) > 5:
        continue
    # pastille au milieu de la plus longue partie du tracé
    parties = sorted(f.geometry().asGeometryCollection(), key=lambda g: -g.length())
    p = parties[0].interpolate(parties[0].length() / 2).asPoint()
    voie = str(f["voie"]).split(" / ")[0]
    rd = " – Département" if str(f["gestionnaire"]).startswith("Département") else ""
    annot.append({"num": str(f["id"])[0] + str(int(f["rang"])), "xy_mm": en_mm(carte, p.x(), p.y()),
                  "texte": f"{voie}, {round(float(f['longueur_m']))} m{rd}"})
ENCADRE = [8, 8, 70, 44]
carte.setLayers([etiquettes_voisines(lay, carte, "velo_candidats", [ENCADRE])] + carte.layers())
exporter(lay, "velo_troncons_candidats", {"titre_encadre": "Cinq premiers candidats par famille",
                                          "encadre_mm": ENCADRE, "annotations": annot})

# --- Carte 2 : voirie, priorités SIMULÉES (modèle Ville) ---------------------------------------------------
NOM = f"Voirie – priorités de travaux – {FICTIF}"
lay = depuis_modele("ville", NOM)
carte = lay.itemById("carte")
carte.setLayers([COUCHES[k] for k in ("nom_voie", "priorite_troncon_FICTIF",
                                      "batiment_equipement", "bord_chaussee", "limite_commune")])
carte.setKeepLayerSet(True)
cadrer(carte, 20000, gauche_mm=30, haut_mm=9)
legende(lay, [("priorite_troncon_FICTIF", f"Priorité – {FICTIF}"), ("batiment_equipement", None)])
textes(lay, titre=f"Priorités de travaux de voirie\n{FICTIF}",
       sources="Sources : tronçons de voie de la Ville de Montreuil d'après APUR (LO 2.0). ÉTAT DES CHAUSSÉES, "
               "INTERVENTIONS ET COÛTS SIMULÉS (graine 93048). Classes de priorité : état simulé × enjeu (hiérarchie, "
               "écoles, transports, vélo, accidents), règles du cas d'usage 1. Voies départementales hors programme "
               "communal. " + SOURCE_FOND_VILLE)
pied(lay, NOM)
bandeau = item_rectangle(lay, "bandeau_fictif", 8, 8, 96, 11, surface("#FFFFFF", "#B2182B", 0.5))
item_texte(lay, "texte_fictif", f"{FICTIF}\nÉtat des chaussées, interventions et coûts simulés : seule la méthode est réelle.",
           10, 9, 92, 9, format_texte(7.5, ARIAL, True, "#B2182B"))
annot, deja = [], set()
for f in sorted(COUCHES["priorite_troncon_FICTIF"].getFeatures(QgsFeatureRequest().setFilterExpression("\"priorite\" = 'P1 – urgente'")),
                key=lambda f: (-int(f["score"]), f["nom_voie"])):
    if f["nom_voie"] in deja or len(annot) == 5:
        continue
    deja.add(f["nom_voie"])
    p = f.geometry().interpolate(f.geometry().length() / 2).asPoint()
    annot.append({"num": len(annot) + 1, "xy_mm": en_mm(carte, p.x(), p.y()),
                  "texte": f"{f['nom_voie']} : score {f['score']}/100 (fictif)"})
ENCADRE = [8, 22, 52, 26]
carte.setLayers([etiquettes_voisines(lay, carte, "voirie", [ENCADRE])] + carte.layers())
exporter(lay, "voirie_priorites_DONNEES_FICTIVES", {"titre_encadre": f"Tronçons P1 au score le plus élevé – {FICTIF}",
                                                    "encadre_mm": ENCADRE, "annotations": annot})

# --- Carte 3 : espaces verts et chaleur (modèle Est Ensemble) ----------------------------------------------
NOM = "Espaces verts – accès à pied"
lay = depuis_modele("est_ensemble", NOM)
carte = lay.itemById("carte")
carte.setLayers([COUCHES[k] for k in ("quartier", "quartier_carence_cumulee", "contour_commune_ee", "masque_commune",
                                      "batiment_acces_ev", "espace_vert", "plan_ign")])
carte.setKeepLayerSet(True)
cadrer(carte, 23000, droite_mm=3, haut_mm=3)
legende(lay, [("groupe", "Distance à pied du logement|à l'espace vert public le plus proche", [("batiment_acces_ev", None)]),
              ("groupe", "Espaces verts", [("espace_vert", None)]),
              ("groupe", "Limites", [("quartier_carence_cumulee", None), ("quartier", None), ("contour_commune_ee", None)])])
textes(lay, titre="Accès à pied aux espaces verts publics",
       sources=f"Distances à pied sur le réseau piéton OpenStreetMap (© contributeurs OSM, ODbL),\n"
               "calcul du projet (cas d'usage 3). "
               "Seuil de 300 m : indicateur de l'OMS Europe ; 150 et 600 m encadrent ce seuil.\n"
               "Espaces verts et îlots de chaleur : L'Institut Paris Region (LO 2.0) ; bâtiments : IGN BD TOPO ; "
               "population 2023 : INSEE (LO 2.0).\nFond : Plan IGN v2 © IGN, Licence Ouverte 2.0. "
               f"Réalisation : {DATE_EXPORT}.")
pied_ee = item_texte(lay, "pied", f"cartes/montreuil_cartes.qgz – mise en page « {NOM} » – export du {DATE_EXPORT}",
                     6, 205.5, 200, 3, format_texte(5, NOTO, couleur="#555555"))
q = next(COUCHES["quartier_carence_cumulee"].getFeatures())
p = q.geometry().pointOnSurface().asPoint()
x_mm, y_mm = en_mm(carte, p.x(), p.y())
annot = [{"num": 1, "xy_mm": [x_mm, round(y_mm - 4.8, 2)],  # au-dessus de l'étiquette du quartier
          "texte": f"{q['quartier']} : {str(round(float(q['part_sans_acces_300m']))).replace('.', ',')} % des habitants à plus "
                   f"de 300 m d'un espace vert public et {str(round(float(q['part_chaleur_nuit']))).replace('.', ',')} % en aléa "
                   "de chaleur nocturne moyen ou fort : seul quartier qui cumule les deux handicaps."}]
exporter(lay, "espaces_verts_acces_a_pied", {"titre_encadre": "Carence cumulée", "encadre_mm": [9, 28, 61, 26],
                                             "annotations": annot}, dpi=250)

# --- Carte 4 : sport × pauvreté (modèle Est Ensemble, carte bivariée) -------------------------------------
NOM = "Équipements sportifs – desserte et pauvreté"
lay = depuis_modele("est_ensemble", NOM)
carte = lay.itemById("carte")
carte.setLayers([COUCHES[k] for k in ("equipement_sport_libre", "qpv", "contour_commune_ee", "masque_commune",
                                      "sport_iris_bivariee", "plan_ign")])
carte.setKeepLayerSet(True)
cadrer(carte, 23000, droite_mm=3, haut_mm=3)
legende(lay, [("equipement_sport_libre", None), ("qpv", None), ("contour_commune_ee", None)])
leg = lay.itemById("legende")
leg.setTitle("")
leg.attemptMove(QgsLayoutPoint(9, 202, MM))
# Légende bivariée 3 × 3 construite dans la mise en page (QGIS n'a pas de légende bivariée native)
x0, y0, cote = 22, 42, 6.5
item_rectangle(lay, "cadre_bivariee", 9, 28, 61, 48, surface("#FFFFFF", "#CECECE", 0.3, opacite=0.92))
item_texte(lay, "titre_bivariee", "Desserte des 6-17 ans × pauvreté (IRIS)", 11, 29.5, 58, 4, format_texte(8, NOTO, True))
for cle, couleur in BIVARIEE.items():
    pauv, acces = (int(v) for v in cle.split("-"))
    item_rectangle(lay, f"biv_{cle}", x0 + (pauv - 1) * cote, y0 + (acces - 1) * cote, cote, cote, surface(couleur, "#FFFFFF", 0.15))
item_texte(lay, "axe_x", "Taux de pauvreté →", x0, y0 + 3 * cote + 0.8, 3 * cote + 22, 4, format_texte(6.5, NOTO))
item_texte(lay, "axe_y", "Desserte\nmoins\nbonne\n↓", 11, y0 + 1, 10, 16, format_texte(6.5, NOTO))
item_texte(lay, "lecture_bivariee", "Terciles sur les 41 IRIS\n(un tiers des IRIS par classe).\n"
           "Desserte : part des 6-17 ans\nà 500 m à pied d'un équipement\nen accès libre.", x0 + 3 * cote + 2, y0, 27, 22, format_texte(5.5, NOTO, couleur="#333333"))
textes(lay, titre="Équipements sportifs en accès libre : desserte des 6-17 ans et pauvreté",
       sources="Équipements : Data ES, ministère des Sports (LO 2.0) ; population 2023 et revenus Filosofi 2019 : INSEE (LO 2.0) ; "
               "QPV 2024 : ANCT (LO 2.0).\nDistances à pied sur le réseau piéton OpenStreetMap (© contributeurs OSM, ODbL),\n"
               "calcul du projet (cas d'usage 4). Fond : Plan IGN v2 © IGN, Licence Ouverte 2.0. "
               f"Réalisation : {DATE_EXPORT}.")
item_texte(lay, "pied", f"cartes/montreuil_cartes.qgz – mise en page « {NOM} » – export du {DATE_EXPORT}",
           6, 205.5, 200, 3, format_texte(5, NOTO, couleur="#555555"))
tdb = json.loads((RACINE / "docs" / "tableau-de-bord" / "donnees.json").read_text(encoding="utf-8"))
part = {e["nom"]: e["sport"]["part_6_17_acces_500m"] for e in tdb["entites"]}
annot = []
for f in COUCHES["quartier"].getFeatures():
    if f["nom"] in ("Montreau - Le Morillon", "Villiers - Barbusse"):
        p = f.geometry().pointOnSurface().asPoint()
        annot.append({"num": len(annot) + 1, "xy_mm": en_mm(carte, p.x(), p.y()),
                      "texte": f"{f['nom']} : {str(part[f['nom']]).replace('.', ',')} % des 6-17 ans à moins de 500 m à pied"})
annot.append({"num": None, "xy_mm": None,
              "texte": "Corrélation pauvreté × desserte : ρ = +0,36 (Spearman, p = 0,02) ; les IRIS pauvres sont plutôt mieux desservis."})
exporter(lay, "sport_desserte_pauvrete", {"titre_encadre": "Les deux quartiers les moins desservis", "encadre_mm": [9, 82, 61, 36],
                                          "annotations": annot}, dpi=250)

# ==========================================================================================================
# Atlas des 14 quartiers (modèle Ville, une page par quartier)
# ==========================================================================================================
atlas_couv = couche_pg("Quartiers (atlas)", "carto", "atlas_quartier", "id")
atlas_couv.setRenderer(regles([
    (surface("#FFFFFF", opacite=0.62), "\"id\" <> @atlas_featureid", "Autres quartiers (estompés)"),
    (surface(None, "#000000", 0.7), "\"id\" = @atlas_featureid", "Quartier de la page"),
]))
enregistrer("atlas_quartier", atlas_couv, g_velo)
situation = couche_pg("Situation du quartier", "carto", "atlas_quartier", "id")
situation.setRenderer(regles([
    (surface("#E3E3E3", "#FFFFFF", 0.2), "\"id\" <> @atlas_featureid", "Autre quartier"),
    (surface("#1A1A1A", "#FFFFFF", 0.2), "\"id\" = @atlas_featureid", "Quartier de la page"),
]))
enregistrer("atlas_situation", situation, g_velo)

NOM = "Atlas des quartiers – vélo et accidents"
lay = depuis_modele("ville", NOM)
carte = lay.itemById("carte")
carte.attemptResize(QgsLayoutSize(232, 172, MM))
carte.attemptMove(QgsLayoutPoint(8, 8, MM))
carte.setFrameEnabled(True)
carte.setFrameStrokeWidth(QgsLayoutMeasurementMm(0.25))
carte.setLayers([COUCHES[k] for k in ("nom_voie", "atlas_quartier", "accident_mode_actif", "zone_accumulation",
                                      "amenagement_cyclable", "batiment_equipement", "parc_trame", "bord_chaussee",
                                      "limite_commune")])
carte.setKeepLayerSet(True)
carte.setAtlasDriven(True)
carte.setAtlasScalingMode(QgsLayoutItemMap.Auto)
carte.setAtlasMargin(0.08)
atlas = lay.atlas()
atlas.setCoverageLayer(atlas_couv)
atlas.setEnabled(True)
atlas.setHideCoverage(False)
atlas.setPageNameExpression('"nom"')
atlas.setFilenameExpression("'quartier_' || lpad(to_string(\"id\"), 2, '0')")
atlas.setSortFeatures(True)
atlas.setSortExpression('"id"')

vue = QgsLayoutItemMap(lay)
vue.setId("situation")
vue.setFrameEnabled(True)
vue.setFrameStrokeWidth(QgsLayoutMeasurementMm(0.2))
lay.addLayoutItem(vue)
vue.attemptResize(QgsLayoutSize(48, 33, MM))
vue.attemptMove(QgsLayoutPoint(244, 8, MM))
vue.setLayers([situation])
vue.setKeepLayerSet(True)
vue.zoomToExtent(EMPRISE_COMMUNE.buffered(150))

item_texte(lay, "chiffres",
           "[% \"nom\" %]\n"
           "Population 2023 : [% replace(format_number(\"population\", 0), ',', ' ') %] hab.\n"
           "Aménagements cyclables : [% replace(to_string(\"km_cyclables\"), '.', ',') %] km\n"
           "Accidents piéton ou vélo 2021-2025 : [% \"accidents_2021_2025\" %]\n"
           "dont tués ou blessés hospitalisés : [% \"tues_hospitalises\" %]",
           244, 43, 48, 22, format_texte(7, ARIAL))
lay.itemById("chiffres").setVAlign(Qt.AlignTop)
legende(lay, [("amenagement_cyclable", None),
              ("accident_mode_actif", None, {0: "Accident avec|blessés légers", 1: "Accident avec tué ou|blessé hospitalisé"}),
              ("zone_accumulation", None, {0: "Zone d'accumulation|(3 accidents ou plus)"}),
              ("parc_trame", None), ("batiment_equipement", None, {0: "École, collège, lycée|ou gymnase"})])
leg = lay.itemById("legende")
leg.setColumnCount(1)
leg.setReferencePoint(QgsLayoutItem.LowerLeft)
style_legende(leg, ARIAL, 7.5, 7.5)
leg.setSymbolWidth(7)
leg.setSymbolHeight(2.8)
leg.attemptMove(QgsLayoutPoint(244, 182, MM))
textes(lay, titre="Quartier [% \"nom\" %]\nAménagements cyclables et accidents piéton ou vélo 2021-2025",
       sources="Sources : Geovelo d'après OpenStreetMap (© contributeurs OSM, ODbL), 03/11/2026 ; accidents : ONISR, BAAC 2021-2025 "
               "(LO 2.0), gravité la plus forte parmi les piétons et cyclistes ; zones d'accumulation : DBSCAN 50 m, "
               "3 accidents ou plus (calcul du projet, pas des ZAAC réglementaires). " + SOURCE_FOND_VILLE)
lay.itemById("titre").setTextFormat(format_texte(9.5, ARIAL, True))
sb = lay.itemById("echelle")
sb.setSegmentSizeMode(QgsScaleBarSettings.SegmentSizeFitWidth)
sb.setMinimumBarWidth(18)
sb.setMaximumBarWidth(36)
sb.attemptMove(QgsLayoutPoint(148, 189, MM))
lay.itemById("nord").attemptMove(QgsLayoutPoint(169, 187, MM))
pied(lay, NOM)

if A_EXPORTER and "atlas" not in A_EXPORTER:
    print("non exporté (CARTES_A_EXPORTER) : atlas")
else:
    pdf = QgsLayoutExporter.PdfExportSettings()
    pdf.dpi = 300
    pdf.forceVectorOutput = True
    pdf.exportMetadata = True
    try:
        pdf.textRenderFormat = Qgis.TextRenderFormat.AlwaysText
    except AttributeError:
        pass
    res, err = QgsLayoutExporter.exportToPdf(atlas, str(PUBLIC / "atlas_quartiers_velo_accidents.pdf"), pdf)
    if res != QgsLayoutExporter.Success:
        raise RuntimeError(f"échec de l'export de l'atlas : {err}")
    # L'export d'un atlas laisse le dictionnaire d'information du PDF vide : titre, auteur et licences écrits par GDAL
    # (mise à jour incrémentale, le contenu des pages n'est pas modifié).
    from osgeo import gdal  # noqa: E402
    gdal.UseExceptions()
    ds = gdal.Open(str(PUBLIC / "atlas_quartiers_velo_accidents.pdf"), gdal.GA_Update)
    for cle, valeur in {"TITLE": "Atlas des quartiers – vélo et accidents piéton ou vélo 2021-2025 – Montreuil",
                        "AUTHOR": MENTION, "CREATOR": "QGIS 3.34 (scripts/05_rendus/03_cartes_qgis.py)",
                        "SUBJECT": "Données : Geovelo d'après OpenStreetMap (ODbL) ; ONISR, IGN, INSEE, L'Institut Paris Region "
                                   "(Licence Ouverte 2.0)",
                        "KEYWORDS": "Montreuil; vélo; accidents; atlas; SIG"}.items():
        ds.SetMetadataItem(cle, valeur)
    ds = None
    img = QgsLayoutExporter.ImageExportSettings()
    img.dpi = 110
    res, err = QgsLayoutExporter.exportToImage(atlas, str(EXPORTS / "atlas" / "atlas"), "png", img)
    if res != QgsLayoutExporter.Success:
        raise RuntimeError(f"échec de l'export des pages de l'atlas : {err}")
    print("exporté : atlas des 14 quartiers")

# ==========================================================================================================
# Projet
# ==========================================================================================================
projet.writeEntryBool("Paths", "/Absolute", False)
# Vue de départ à l'ouverture dans QGIS : Montreuil et sa bande de 500 m (sans elle, QGIS ouvre le projet hors de la
# commune). Un enregistrement depuis QGIS la remplace par la vue du moment : voir nettoyer_projet_qgis.py.
projet.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(EMPRISE_COMMUNE.buffered(500), projet.crs()))
if not projet.write(str(PROJET_QGZ)):
    raise RuntimeError("échec de l'écriture du projet QGIS")
# Les cartes des mises en page mémorisent la source de chaque couche en chemin absolu (QgsLayoutItemMap, <LayerSet>),
# même avec des chemins relatifs. Le lien se fait d'abord par l'identifiant de couche : on remplace ce chemin par
# le chemin relatif, pour qu'aucun chemin local ne soit publié.
with zipfile.ZipFile(PROJET_QGZ) as z:
    contenus = {n: z.read(n) for n in z.namelist()}
nom_qgs = next(n for n in contenus if n.endswith(".qgs"))
xml = contenus[nom_qgs].decode("utf-8")
for absolu in {str(CARTES) + os.sep, str(CARTES).replace(os.sep, "/") + "/"}:
    xml = xml.replace(absolu, "./")
if str(RACINE) in xml or str(RACINE).replace(os.sep, "/") in xml:
    raise RuntimeError("chemin absolu restant dans le projet QGIS")
contenus[nom_qgs] = xml.encode("utf-8")
with zipfile.ZipFile(PROJET_QGZ, "w", zipfile.ZIP_DEFLATED) as z:
    for n, octets in contenus.items():
        z.writestr(n, octets)
print(f"projet : {PROJET_QGZ.relative_to(RACINE)} ({len(projet.layoutManager().layouts())} mises en page)")
app.exitQgis()
shutil.rmtree(profil, ignore_errors=True)
