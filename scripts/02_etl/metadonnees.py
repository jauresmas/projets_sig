"""Génère les fiches de métadonnées ISO 19115 / 19139 conformes au profil INSPIRE (guide technique 2.0).

Une fiche par jeu de données (un jeu peut regrouper plusieurs tables, ex. accidents + véhicules + usagers),
dans docs/metadonnees/<id>.xml, plus un catalogue docs/metadonnees/index.html.

Le contenu est lu dans la base : résumé (COMMENT ON TABLE), emprise géographique (calculée), nombre et type
d'objets, sources et licences (ref.source), traitements (fichier db/etl qui alimente la table) et résultat
du dernier contrôle qualité. Seuls le titre, le thème INSPIRE et la catégorie ISO sont fixés ici.

Les 19 éléments obligatoires INSPIRE sont vérifiés après écriture (verifier_fiche). La validation contre
les schémas XSD officiels n'est pas faite (elle demande de télécharger les XSD ou un validateur en ligne).
Projet personnel – démonstration.
"""
from __future__ import annotations

import html
import re
import uuid
from datetime import date

from lxml import etree
from psycopg import sql

from connexion import RACINE, connecter

SORTIE = RACINE / "docs" / "metadonnees"
NS = {
    "gmd": "http://www.isotc211.org/2005/gmd", "gco": "http://www.isotc211.org/2005/gco",
    "gmx": "http://www.isotc211.org/2005/gmx", "gml": "http://www.opengis.net/gml/3.2",
    "xlink": "http://www.w3.org/1999/xlink", "xsi": "http://www.w3.org/2001/XMLSchema-instance",
}
CODELISTES = "http://standards.iso.org/iso/19139/resources/gmxCodelists.xml"
# Contact générique : aucune adresse personnelle dans le dépôt public (example.org est réservé à la documentation).
CONTACT = {"organisation": "Portfolio SIG Montreuil – projet personnel (démonstration)", "courriel": "contact@example.org"}
ESPACE_IDENTIFIANTS = "fr.portfolio-sig-montreuil.demonstration"

THEMES = {  # thèmes INSPIRE (GEMET – INSPIRE themes, version 1.0), libellés officiels français
    "au": "Unités administratives", "su": "Unités statistiques", "ad": "Adresses", "bu": "Bâtiments",
    "am": "Zones de gestion, de restriction ou de réglementation et unités de déclaration",
    "nz": "Zones à risque naturel", "tn": "Réseaux de transport", "us": "Services d'utilité publique et services publics",
    "lu": "Usage des sols", "lc": "Occupation des terres", "sd": "Répartition des espèces",
    "pd": "Répartition de la population — démographie", "hh": "Santé et sécurité des personnes",
}

# id, titre, tables, thème INSPIRE, catégorie thématique ISO 19115 (MD_TopicCategoryCode)
JEUX = [
    ("commune", "Communes et arrondissements municipaux – contexte Est Ensemble", ["ref.commune"], "au", "boundaries"),
    ("emprise", "Emprises d'étude (Montreuil + 500 m, Est Ensemble)", ["ref.emprise"], "au", "boundaries"),
    ("quartier", "Quartiers de Montreuil", ["ref.quartier"], "au", "boundaries"),
    ("iris", "Contours IRIS du contexte", ["ref.iris"], "su", "boundaries"),
    ("qpv", "Quartiers prioritaires de la politique de la ville 2024", ["ref.qpv"], "am", "planningCadastre"),
    ("adresse", "Adresses (Base Adresse Nationale)", ["ref.adresse"], "ad", "location"),
    ("batiment", "Bâtiments (BD TOPO)", ["ref.batiment"], "bu", "structure"),
    ("risque_commune", "Risques recensés par commune (GASPAR)", ["ref.risque_commune"], "nz", "geoscientificInformation"),
    ("reseau_routier", "Réseau routier de référence (BD TOPO) et ses nœuds",
     ["voirie.troncon_route", "voirie.troncon_route_noeud"], "tn", "transportation"),
    ("troncon_voie", "Tronçons de voie de Montreuil (référentiel de voirie)", ["voirie.troncon_voie"], "tn", "transportation"),
    ("trottoir", "Largeur des trottoirs", ["voirie.trottoir"], "tn", "transportation"),
    ("passage_pieton", "Passages piétons de Montreuil", ["voirie.passage_pieton"], "tn", "transportation"),
    ("place_pmr", "Places de stationnement réservées PMR", ["voirie.place_pmr"], "tn", "transportation"),
    ("stationnement_payant", "Stationnement payant par zone tarifaire", ["voirie.stationnement_payant"], "tn", "transportation"),
    ("mobilier_urbain", "Mobilier urbain (bancs, corbeilles, fontaines, toilettes)", ["voirie.mobilier_urbain"], "us", "structure"),
    ("etat_voirie_fictif", "DONNÉES FICTIVES – démonstration – état de chaussée et interventions de voirie",
     ["voirie.releve_etat_fictif", "voirie.intervention_fictif"], "tn", "transportation"),
    ("amenagement_cyclable", "Aménagements cyclables (format BNAC)", ["mobilite.amenagement_cyclable"], "tn", "transportation"),
    ("itineraire_vif", "Réseau Vélo Île-de-France (VIF)", ["mobilite.itineraire_vif"], "tn", "transportation"),
    ("stationnement_velo", "Stationnement vélo", ["mobilite.stationnement_velo"], "tn", "transportation"),
    ("station_velib", "Stations Vélib' Métropole", ["mobilite.station_velib"], "tn", "transportation"),
    ("transport_collectif", "Transports collectifs : arrêts, gares et lignes ferrées",
     ["mobilite.arret_tc", "mobilite.gare", "mobilite.ligne_tc"], "tn", "transportation"),
    ("accident", "Accidents corporels de la circulation 2021-2025 (BAAC)",
     ["mobilite.accident", "mobilite.accident_vehicule", "mobilite.accident_usager"], "hh", "transportation"),
    ("point_recharge", "Points de recharge pour véhicules électriques (IRVE)", ["mobilite.point_recharge"], "us", "transportation"),
    ("reseau_pieton", "Réseau piéton routable (graphe OpenStreetMap)",
     ["mobilite.reseau_pieton_arc", "mobilite.reseau_pieton_noeud"], "tn", "transportation"),
    ("espace_vert", "Espaces verts et boisés ouverts au public", ["espaces_verts.espace_vert"], "lu", "environment"),
    ("arbre", "Arbres (patrimoine arboré de voirie et OpenStreetMap)", ["espaces_verts.arbre"], "sd", "biota"),
    ("aire_jeux", "Aires de jeux pour enfants", ["espaces_verts.aire_jeux"], "us", "society"),
    ("ilot_climatique", "Îlots de chaleur : zones climatiques locales et vulnérabilité",
     ["espaces_verts.ilot_climatique"], "lc", "climatologyMeteorologyAtmosphere"),
    ("equipement_sportif", "Équipements sportifs (Data ES)", ["equipements.equipement_sportif"], "us", "society"),
    ("equipement_bpe", "Base permanente des équipements 2025", ["equipements.equipement_bpe"], "us", "society"),
    ("etablissement_scolaire", "Établissements scolaires et médico-sociaux", ["equipements.etablissement_scolaire"], "us", "society"),
    ("centre_sante", "Centres de santé de Montreuil", ["equipements.centre_sante"], "us", "health"),
    ("population_iris", "Population par IRIS – recensement 2023", ["socio.population_iris"], "pd", "society"),
    ("carreau_filosofi", "Revenus et pauvreté au carreau de 200 m (Filosofi 2019)", ["socio.carreau_filosofi"], "pd", "society"),
]
OBJETS = {"POINT": "point", "MULTIPOINT": "point", "LINESTRING": "curve", "MULTILINESTRING": "curve",
          "POLYGON": "surface", "MULTIPOLYGON": "surface"}
# table attributaire sans géométrie → table qui la localise (emprise géographique)
LOCALISATION = {"code_insee": "ref.commune", "code_iris": "ref.iris", "n_sq_tv": "voirie.troncon_voie", "num_acc": "mobilite.accident"}


# ----------------------------------------------------------------------------- construction XML
def q(nom: str) -> str:
    pre, local = nom.split(":")
    return f"{{{NS[pre]}}}{local}"


def el(parent, chemin: str, texte=None, **attrs):
    """Crée la chaîne d'éléments « a/b/c » sous parent et renvoie le dernier ; texte en gco:CharacterString si demandé."""
    noeud = parent
    for nom in chemin.split("/"):
        noeud = etree.SubElement(noeud, q(nom))
    for k, v in attrs.items():
        noeud.set(q(k.replace("__", ":")) if "__" in k else k, v)
    if texte is not None:
        etree.SubElement(noeud, q("gco:CharacterString")).text = str(texte)
    return noeud


def code(parent, chemin: str, liste: str, valeur: str, libelle: str | None = None):
    n = el(parent, chemin)
    c = etree.SubElement(n, q(f"gmd:{liste}"), codeList=f"{CODELISTES}#{liste}", codeListValue=valeur)
    c.text = libelle or valeur
    return c


def ancre(parent, chemin: str, href: str, texte: str):
    n = el(parent, chemin)
    a = etree.SubElement(n, q("gmx:Anchor"))
    a.set(q("xlink:href"), href)
    a.text = texte
    return a


def date_ci(parent, valeur: str, type_date: str):
    d = el(parent, "gmd:date/gmd:CI_Date")
    el(d, "gmd:date/gco:Date").text = valeur
    code(d, "gmd:dateType", "CI_DateTypeCode", type_date)


def contact(parent, chemin: str, role: str, organisation: str, courriel: str | None = None, url: str | None = None):
    rp = el(parent, chemin + "/gmd:CI_ResponsibleParty")
    el(rp, "gmd:organisationName", organisation)
    ci = el(rp, "gmd:contactInfo/gmd:CI_Contact")
    if courriel:
        el(ci, "gmd:address/gmd:CI_Address/gmd:electronicMailAddress", courriel)
    if url:
        el(ci, "gmd:onlineResource/gmd:CI_OnlineResource/gmd:linkage/gmd:URL").text = url
    code(rp, "gmd:role", "CI_RoleCode", role)


def premiere_url(texte: str) -> str:
    """Le catalogue peut lister plusieurs URL ou ajouter un commentaire : on garde la première URL."""
    m = re.search(r"https?://[^\s;,()]+", texte or "")
    return m.group(0) if m else ""


def langue(parent, chemin: str):
    n = el(parent, chemin)
    etree.SubElement(n, q("gmd:LanguageCode"), codeList="http://www.loc.gov/standards/iso639-2/",
                     codeListValue="fre").text = "français"


# ----------------------------------------------------------------------------- lecture de la base
def decrire_jeu(cx, tables: list[str], id_exec: int | None) -> dict:
    info = {"tables": [], "sources": {}, "bbox": None, "objets": [], "fichiers_etl": set(), "anomalies": 0, "controles": set()}
    for nom in tables:
        schema, table = nom.split(".")
        ident = sql.Identifier(schema, table)
        commentaire = cx.execute("SELECT obj_description(%s::regclass, 'pg_class')", (nom,)).fetchone()[0]
        nb = cx.execute(sql.SQL("SELECT count(*) FROM {}").format(ident)).fetchone()[0]
        colonnes = [r[0] for r in cx.execute("SELECT column_name FROM information_schema.columns "
                                             "WHERE table_schema = %s AND table_name = %s", (schema, table))]
        geom = cx.execute("SELECT type FROM geometry_columns WHERE f_table_schema = %s AND f_table_name = %s",
                          (schema, table)).fetchone()
        info["tables"].append({"nom": nom, "commentaire": commentaire, "nb": nb, "geom": geom[0] if geom else None})
        if geom:
            info["objets"].append((OBJETS.get(geom[0], "complex"), nb))
            bbox = cx.execute(sql.SQL("SELECT ST_XMin(e), ST_XMax(e), ST_YMin(e), ST_YMax(e) FROM "
                                      "(SELECT ST_Transform(ST_SetSRID(ST_Extent(geom)::geometry, 2154), 4326) e FROM {}) s "
                                      "WHERE e IS NOT NULL").format(ident)).fetchone()
        else:
            cle = next((c for c in LOCALISATION if c in colonnes), None)
            bbox = None
            if cle and nb:
                bbox = cx.execute(sql.SQL(
                    "SELECT ST_XMin(e), ST_XMax(e), ST_YMin(e), ST_YMax(e) FROM (SELECT ST_Transform(ST_SetSRID("
                    "ST_Extent(l.geom)::geometry, 2154), 4326) e FROM {} l WHERE l.{} IN (SELECT {} FROM {})) s WHERE e IS NOT NULL"
                ).format(sql.Identifier(*LOCALISATION[cle].split(".")), sql.Identifier(cle), sql.Identifier(cle), ident)).fetchone()
        if bbox:
            b = info["bbox"]
            info["bbox"] = bbox if b is None else (min(b[0], bbox[0]), max(b[1], bbox[1]), min(b[2], bbox[2]), max(b[3], bbox[3]))
        if "source" in colonnes:
            for r in cx.execute(sql.SQL("SELECT s.id, s.nom, s.producteur, s.licence, s.code_licence, s.url, s.millesime "
                                        "FROM ref.source s WHERE s.id IN (SELECT DISTINCT source FROM {})").format(ident)):
                info["sources"][r[0]] = dict(zip(["id", "nom", "producteur", "licence", "code_licence", "url", "millesime"], r))
        for f in sorted((RACINE / "db" / "etl").glob("*.sql")):
            if re.search(rf"^-- cibles\s*:.*\b{re.escape(nom)}\b", f.read_text(encoding="utf-8"), flags=re.M):
                info["fichiers_etl"].add(f"db/etl/{f.name}")
        if id_exec:
            for code_c, n in cx.execute("SELECT code_controle, count(*) FROM qualite.anomalie WHERE id_execution = %s "
                                        "AND table_cible = %s GROUP BY 1", (id_exec, nom)):
                info["anomalies"] += n
                info["controles"].add(code_c)
    if info["bbox"] is None:  # table vide (jeu fictif rempli en Phase 4) : emprise d'étude
        info["bbox"] = cx.execute("SELECT ST_XMin(e), ST_XMax(e), ST_YMin(e), ST_YMax(e) FROM (SELECT ST_Transform(geom, 4326) e "
                                  "FROM ref.emprise WHERE code = 'montreuil_500m') s").fetchone()
    return info


# ----------------------------------------------------------------------------- fiche
LAMBERT93 = ("http://www.opengis.net/def/crs/EPSG/0/2154", "EPSG:2154 – RGF93 v1 / Lambert-93")
POSTGIS = [("Table PostGIS (PostgreSQL)", "PostgreSQL 15 / PostGIS 3.5")]


def construire_fiche(ident: str, titre: str, theme: str, categorie: str, info: dict, date_maj: str, id_exec: int | None,
                     crs: tuple[str, str] = LAMBERT93, formats: list[tuple[str, str]] = POSTGIS,
                     genealogie: str | None = None, mots_cles: list[str] | None = None):
    """Fiche ISO 19139. Par défaut : table PostGIS en Lambert-93 ; le jeu ouvert (Phase 4) passe WGS84, ses formats
    de fichiers, sa généalogie et ses mots-clés."""
    fictif = "fictif" in ident
    racine = etree.Element(q("gmd:MD_Metadata"), nsmap=NS)
    racine.set(q("xsi:schemaLocation"), "http://www.isotc211.org/2005/gmd "
               "http://schemas.opengis.net/csw/2.0.2/profiles/apiso/1.0.0/apiso.xsd")
    el(racine, "gmd:fileIdentifier", str(uuid.uuid5(uuid.NAMESPACE_URL, f"sig_montreuil/metadonnees/{ident}")))
    langue(racine, "gmd:language")
    code(racine, "gmd:characterSet", "MD_CharacterSetCode", "utf8")
    code(racine, "gmd:hierarchyLevel", "MD_ScopeCode", "dataset")
    contact(racine, "gmd:contact", "pointOfContact", CONTACT["organisation"], CONTACT["courriel"])
    el(racine, "gmd:dateStamp/gco:Date").text = date.today().isoformat()
    el(racine, "gmd:metadataStandardName", "ISO 19115:2003/19139")
    el(racine, "gmd:metadataStandardVersion", "1.0")

    # représentation spatiale : objets vecteur par type
    if info["objets"]:
        vsr = el(racine, "gmd:spatialRepresentationInfo/gmd:MD_VectorSpatialRepresentation")
        code(vsr, "gmd:topologyLevel", "MD_TopologyLevelCode", "geometryOnly")
        for type_objet, nb in info["objets"]:
            go = el(vsr, "gmd:geometricObjects/gmd:MD_GeometricObjects")
            code(go, "gmd:geometricObjectType", "MD_GeometricObjectTypeCode", type_objet)
            el(go, "gmd:geometricObjectCount/gco:Integer").text = str(nb)
    rs = el(racine, "gmd:referenceSystemInfo/gmd:MD_ReferenceSystem/gmd:referenceSystemIdentifier/gmd:RS_Identifier")
    ancre(rs, "gmd:code", *crs)

    # identification
    di = el(racine, "gmd:identificationInfo/gmd:MD_DataIdentification")
    cit = el(di, "gmd:citation/gmd:CI_Citation")
    el(cit, "gmd:title", titre)
    date_ci(cit, date_maj, "revision")
    rid = el(cit, "gmd:identifier/gmd:RS_Identifier")
    el(rid, "gmd:code", ident)
    el(rid, "gmd:codeSpace", ESPACE_IDENTIFIANTS)
    for s in info["sources"].values():
        contact(cit, "gmd:citedResponsibleParty", "originator", s["producteur"], url=premiere_url(s["url"]))
    resume = " ".join(f"{t['nom']} : {t['commentaire']}" for t in info["tables"])
    if fictif:
        resume = "DONNÉES FICTIVES – démonstration. Aucune donnée réelle : jeu simulé pour illustrer un cas d'usage interne. " + resume
    el(di, "gmd:abstract", resume + " Projet personnel – démonstration.")
    el(di, "gmd:purpose", "Portfolio SIG (projet personnel – démonstration) : base PostGIS sig_montreuil, analyses "
                          "d'aménagement et de mobilités durables à Montreuil (93048) et dans un tampon de 500 m.")
    code(di, "gmd:status", "MD_ProgressCode", "onGoing")
    contact(di, "gmd:pointOfContact", "pointOfContact", CONTACT["organisation"], CONTACT["courriel"])
    code(di, "gmd:resourceMaintenance/gmd:MD_MaintenanceInformation/gmd:maintenanceAndUpdateFrequency",
         "MD_MaintenanceFrequencyCode", "asNeeded")
    # mot-clé INSPIRE (thésaurus GEMET – INSPIRE themes) + mots-clés libres
    kw = el(di, "gmd:descriptiveKeywords/gmd:MD_Keywords")
    ancre(kw, "gmd:keyword", f"http://inspire.ec.europa.eu/theme/{theme}", THEMES[theme])
    th = el(kw, "gmd:thesaurusName/gmd:CI_Citation")
    ancre(th, "gmd:title", "http://www.eionet.europa.eu/gemet/inspire_themes", "GEMET - INSPIRE themes, version 1.0")
    date_ci(th, "2008-06-01", "publication")
    kw2 = el(di, "gmd:descriptiveKeywords/gmd:MD_Keywords")
    for mot in ["Montreuil", "Est Ensemble", "Seine-Saint-Denis"] + (["données fictives"] if fictif else []):
        el(kw2, "gmd:keyword", mot)
    code(kw2, "gmd:type", "MD_KeywordTypeCode", "place")
    if mots_cles:
        kw3 = el(di, "gmd:descriptiveKeywords/gmd:MD_Keywords")
        for mot in mots_cles:
            el(kw3, "gmd:keyword", mot)
        code(kw3, "gmd:type", "MD_KeywordTypeCode", "theme")
    # contraintes : accès public (INSPIRE) puis conditions d'utilisation (licences)
    lc = el(di, "gmd:resourceConstraints/gmd:MD_LegalConstraints")
    code(lc, "gmd:accessConstraints", "MD_RestrictionCode", "otherRestrictions")
    ancre(lc, "gmd:otherConstraints", "http://inspire.ec.europa.eu/metadata-codelist/LimitationsOnPublicAccess/noLimitations",
          "Pas de restriction d'accès public")
    lc2 = el(di, "gmd:resourceConstraints/gmd:MD_LegalConstraints")
    code(lc2, "gmd:useConstraints", "MD_RestrictionCode", "otherRestrictions")
    licences = sorted({(s["licence"], s["code_licence"]) for s in info["sources"].values()})
    if licences:
        for lib, cl in licences:
            url = {"ODBL": "https://opendatacommons.org/licenses/odbl/1-0/",
                   "LO2": "https://www.etalab.gouv.fr/licence-ouverte-open-licence/"}.get(cl)
            (ancre(lc2, "gmd:otherConstraints", url, lib) if url else el(lc2, "gmd:otherConstraints", lib))
        if any(cl == "ODBL" for _, cl in licences):
            el(lc2, "gmd:otherConstraints", "© les contributeurs d'OpenStreetMap : toute base dérivée diffusée reste sous ODbL.")
    else:
        el(lc2, "gmd:otherConstraints", "Données simulées : réutilisation libre (MIT), à ne jamais présenter comme réelles.")
    code(di, "gmd:spatialRepresentationType", "MD_SpatialRepresentationTypeCode", "vector" if info["objets"] else "textTable")
    langue(di, "gmd:language")
    code(di, "gmd:characterSet", "MD_CharacterSetCode", "utf8")
    el(di, "gmd:topicCategory/gmd:MD_TopicCategoryCode").text = categorie
    bb = el(di, "gmd:extent/gmd:EX_Extent/gmd:geographicElement/gmd:EX_GeographicBoundingBox")
    for nom, v in zip(["westBoundLongitude", "eastBoundLongitude", "southBoundLatitude", "northBoundLatitude"], info["bbox"]):
        el(bb, f"gmd:{nom}/gco:Decimal").text = f"{v:.5f}"

    # distribution
    dist = el(racine, "gmd:distributionInfo/gmd:MD_Distribution")
    for nom_format, version in formats:
        fmt = el(dist, "gmd:distributionFormat/gmd:MD_Format")
        el(fmt, "gmd:name", nom_format)
        el(fmt, "gmd:version", version)

    # qualité : conformité INSPIRE + généalogie
    dq = el(racine, "gmd:dataQualityInfo/gmd:DQ_DataQuality")
    code(dq, "gmd:scope/gmd:DQ_Scope/gmd:level", "MD_ScopeCode", "dataset")
    cr = el(dq, "gmd:report/gmd:DQ_DomainConsistency/gmd:result/gmd:DQ_ConformanceResult")
    spec = el(cr, "gmd:specification/gmd:CI_Citation")
    ancre(spec, "gmd:title", "http://data.europa.eu/eli/reg/2010/1089",
          "Règlement (UE) n° 1089/2010 de la Commission du 23 novembre 2010 portant modalités d'application de la directive "
          "2007/2/CE en ce qui concerne l'interopérabilité des séries et des services de données géographiques")
    date_ci(spec, "2010-12-08", "publication")
    el(cr, "gmd:explanation", "Conformité non évaluée : jeu de démonstration, non harmonisé selon les spécifications de données INSPIRE.")
    el(cr, "gmd:pass").set(q("gco:nilReason"), "unknown")
    if genealogie is None and fictif:
        genealogie = ("DONNÉES FICTIVES – démonstration. Jeu simulé par script (Phase 4), étiqueté comme tel dans le nom des tables, "
                      "les légendes et les supports. Il s'appuie sur le référentiel réel voirie.troncon_voie.")
    elif genealogie is None:
        genealogie = "Sources : " + " ; ".join(
            f"{s['nom']} ({s['producteur']}, {s['millesime']}, {s['licence']}, {premiere_url(s['url'])})"
            for s in info["sources"].values()) + ". "
        genealogie += ("Collecte automatisée (scripts/01_collecte), chargement en zone de transit puis transformation SQL versionnée ("
                       + ", ".join(sorted(info["fichiers_etl"])) + ") : reprojection en Lambert-93 (EPSG:2154), découpage à "
                       "l'emprise d'étude, typage, codification sur les domaines de valeurs, rattachement aux référentiels.")
    if id_exec:
        genealogie += (f" Contrôle qualité (exécution n° {id_exec}) : {info['anomalies']} anomalie(s) signalée(s)"
                       + (f" par les contrôles {', '.join(sorted(info['controles']))}" if info["controles"] else "")
                       + ", détail dans docs/qualite/rapport_qualite.html.")
    el(dq, "gmd:lineage/gmd:LI_Lineage/gmd:statement", genealogie)
    return etree.ElementTree(racine)


# ----------------------------------------------------------------------------- vérification INSPIRE
OBLIGATOIRES = {  # éléments obligatoires du profil INSPIRE (règlement 1205/2008), XPath relatif à MD_Metadata
    "1 Intitulé": "gmd:identificationInfo/*/gmd:citation/*/gmd:title/*",
    "2 Résumé": "gmd:identificationInfo/*/gmd:abstract/*",
    "3 Type de ressource": "gmd:hierarchyLevel/gmd:MD_ScopeCode/@codeListValue",
    "5 Identificateur de ressource unique": "gmd:identificationInfo/*/gmd:citation/*/gmd:identifier/*/gmd:code/*",
    "7 Langue de la ressource": "gmd:identificationInfo/*/gmd:language/gmd:LanguageCode/@codeListValue",
    "8 Catégorie thématique": "gmd:identificationInfo/*/gmd:topicCategory/gmd:MD_TopicCategoryCode",
    "9 Mot-clé thème INSPIRE": "gmd:identificationInfo/*/gmd:descriptiveKeywords/*[gmd:thesaurusName]/gmd:keyword/*",
    "10 Rectangle de délimitation": "gmd:identificationInfo/*/gmd:extent/*/gmd:geographicElement/gmd:EX_GeographicBoundingBox/gmd:westBoundLongitude/*",
    "11 Référence temporelle": "gmd:identificationInfo/*/gmd:citation/*/gmd:date/*/gmd:date/*",
    "12 Généalogie": "gmd:dataQualityInfo/*/gmd:lineage/*/gmd:statement/*",
    "14 Conformité": "gmd:dataQualityInfo/*/gmd:report/*/gmd:result/*/gmd:specification/*/gmd:title/*",
    "15 Conditions d'accès et d'utilisation": "gmd:identificationInfo/*/gmd:resourceConstraints/*[gmd:useConstraints]/gmd:otherConstraints/*",
    "16 Restrictions d'accès public": "gmd:identificationInfo/*/gmd:resourceConstraints/*[gmd:accessConstraints]/gmd:otherConstraints/*",
    "17 Partie responsable": "gmd:identificationInfo/*/gmd:pointOfContact/*/gmd:contactInfo/*/gmd:address/*/gmd:electronicMailAddress/*",
    "18 Point de contact des métadonnées": "gmd:contact/*/gmd:contactInfo/*/gmd:address/*/gmd:electronicMailAddress/*",
    "19 Date des métadonnées": "gmd:dateStamp/gco:Date",
    "20 Langue des métadonnées": "gmd:language/gmd:LanguageCode/@codeListValue",
    "Système de référence (guide technique)": "gmd:referenceSystemInfo/*/gmd:referenceSystemIdentifier/*/gmd:code/*",
    "Encodage (guide technique)": "gmd:distributionInfo/*/gmd:distributionFormat/*/gmd:name/*",
}


def verifier_fiche(arbre) -> list[str]:
    r = arbre.getroot()
    return [nom for nom, xp in OBLIGATOIRES.items() if not r.xpath(xp, namespaces=NS)]


# ----------------------------------------------------------------------------- catalogue HTML
def ecrire_index(fiches: list[dict]) -> None:
    e = html.escape
    lignes = "".join(
        f"<tr><td><a href='{e(f['id'])}.xml'>{e(f['titre'])}</a>"
        + (" <span class='fictif'>DONNÉES FICTIVES</span>" if "fictif" in f["id"] else "")
        + f"</td><td>{e(THEMES[f['theme']])}</td><td>{'<br>'.join(f'<code>{e(t)}</code>' for t in f['tables'])}</td>"
        f"<td>{e(', '.join(f['licences']) or 'MIT (simulé)')}</td></tr>" for f in fiches)
    (SORTIE / "index.html").write_text(f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Métadonnées sig_montreuil</title>
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
<style>
body {{ margin:0; background:#f6f4f0; color:#1f2430; font:15px/1.5 system-ui,"Segoe UI",Roboto,Arial,sans-serif; }}
header {{ background:#244BB9; color:#fff; padding:28px 16px 22px; }} header div, main {{ max-width:1120px; margin:0 auto; }}
h1 {{ margin:0 0 4px; font-size:1.7rem; }} main {{ padding:20px 16px 40px; }}
.mention {{ display:inline-block; margin-top:10px; padding:3px 10px; border:1px solid rgba(255,255,255,.7); border-radius:3px; font-size:.85rem; }}
.defile {{ overflow-x:auto; background:#fff; border:1px solid #dcd7cf; border-radius:6px; }}
table {{ border-collapse:collapse; width:100%; font-size:.9rem; }} th, td {{ padding:6px 8px; border-bottom:1px solid #dcd7cf; text-align:left; vertical-align:top; }}
th {{ background:#efece6; }} code {{ font-family:Consolas,monospace; font-size:.88em; }}
.fictif {{ background:#C84F44; color:#fff; font-size:.75rem; padding:1px 6px; border-radius:3px; }}
</style></head><body>
<header><div><h1>Catalogue de métadonnées – sig_montreuil</h1>
<p>{len(fiches)} fiches ISO 19115 / 19139, profil INSPIRE · générées le {date.today():%d/%m/%Y}</p>
<span class="mention">Projet personnel – démonstration</span>
<p><a href="../" style="color:inherit">← Portfolio SIG – Montreuil</a></p></div></header>
<main><p>Chaque fiche XML est générée depuis la base par <code>scripts/02_etl/metadonnees.py</code> (résumé, emprise, sources, licences,
traitements, résultat du contrôle qualité). Elle peut être importée dans GeoNetwork ou lue par l'extension MetaSearch de QGIS.
Les éléments obligatoires INSPIRE sont vérifiés à la génération ; la conformité aux spécifications de données INSPIRE n'est pas évaluée.</p>
<div class="defile"><table><tr><th>Jeu de données</th><th>Thème INSPIRE</th><th>Tables</th><th>Licence(s)</th></tr>{lignes}</table></div>
</main></body></html>""", encoding="utf-8")


def generer() -> list[dict]:
    SORTIE.mkdir(parents=True, exist_ok=True)
    fiches = []
    with connecter() as cx:
        id_exec = cx.execute("SELECT max(id_execution) FROM qualite.resultat").fetchone()[0]
        lancement = cx.execute("SELECT max(debut)::date FROM qualite.journal_etl WHERE etape = 'transformation'").fetchone()[0]
        date_maj = (lancement or date.today()).isoformat()
        for ident, titre, tables, theme, categorie in JEUX:
            info = decrire_jeu(cx, tables, id_exec)
            arbre = construire_fiche(ident, titre, theme, categorie, info, date_maj, id_exec)
            manquants = verifier_fiche(arbre)
            if manquants:
                raise RuntimeError(f"{ident} : éléments INSPIRE manquants : {', '.join(manquants)}")
            arbre.write(str(SORTIE / f"{ident}.xml"), encoding="utf-8", xml_declaration=True, pretty_print=True)
            fiches.append({"id": ident, "titre": titre, "theme": theme, "tables": tables,
                           "licences": sorted({s["licence"] for s in info["sources"].values()})})
    ecrire_index(fiches)
    print(f"{len(fiches)} fiches de métadonnées dans {SORTIE} (éléments obligatoires INSPIRE vérifiés)")
    return fiches


if __name__ == "__main__":
    generer()
