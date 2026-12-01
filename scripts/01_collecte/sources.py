"""Déclaration unique des jeux de données collectés (Phase 2).

Chaque entrée indique le producteur, la page de référence, la **licence vérifiée**
le 30/11/2026, la méthode d'accès et la zone de sélection :
- `emprise` = Montreuil + 500 m (par défaut) ;
- `contexte` = Est Ensemble + 500 m ;
- `None` = jeu déjà limité à Montreuil (Montreuil Data), pris en entier.

Méthodes : `wfs_ign`, `ods`, `arcgis`, `osm_features`, `osm_reseau`, `fichier`
(lecteur dédié dans `lecteurs.py`), `emprise`, `service` (flux consulté en ligne,
non téléchargé).
"""
from __future__ import annotations

LO2 = "Licence Ouverte 2.0 (Etalab)"
LO1 = "Licence Ouverte 1.0 (Etalab)"
ODBL = "ODbL 1.0"
ODBL_OSM = "ODbL 1.0 – © les contributeurs d'OpenStreetMap"

GEOPF_WFS = "https://data.geopf.fr/wfs/ows"
MON = "data.montreuil.fr"
IDF = "data.iledefrance.fr"
IDFM = "data.iledefrance-mobilites.fr"
EDU = "data.education.gouv.fr"
APUR = "https://carto2.apur.org/apur/rest/services/OPENDATA"
IPR = "https://geoweb.iau-idf.fr/agsmap1/rest/services/OPENDATA/OpendataIAU4/MapServer"


def ods(ident, theme, nom, producteur, domaine, dataset, licence, zone="emprise", notes="", where=None):
    return dict(id=ident, theme=theme, nom=nom, producteur=producteur, methode="ods", licence=licence,
                url=f"https://{domaine}/explore/dataset/{dataset}/", domaine=domaine, dataset=dataset,
                zone=zone, notes=notes, where=where, format="GeoJSON (API Explore v2.1)")


def ign(ident, theme, nom, typename, zone="emprise", notes=""):
    return dict(id=ident, theme=theme, nom=nom, producteur="IGN", methode="wfs_ign", licence=LO2,
                url=f"{GEOPF_WFS}?SERVICE=WFS&REQUEST=GetCapabilities  (couche {typename})",
                typename=typename, zone=zone, notes=notes, format="GeoJSON (WFS 2.0 Géoplateforme)")


def arcgis(ident, theme, nom, producteur, url_couche, licence, page, zone="emprise", notes=""):
    return dict(id=ident, theme=theme, nom=nom, producteur=producteur, methode="arcgis", licence=licence,
                url=page, url_couche=url_couche, zone=zone, notes=notes, format="GeoJSON (ArcGIS REST query)")


def osm(ident, theme, nom, tags, notes=""):
    return dict(id=ident, theme=theme, nom=nom, producteur="OpenStreetMap (Overpass API)", methode="osm_features",
                licence=ODBL_OSM, url="https://www.openstreetmap.org", tags=tags, zone="emprise",
                notes=notes, format="JSON Overpass (osmnx)")


def fichier(ident, theme, nom, producteur, url, licence, lecteur, zone="emprise", notes="", fmt="", **kw):
    return dict(id=ident, theme=theme, nom=nom, producteur=producteur, methode="fichier", licence=licence,
                url=url, lecteur=lecteur, zone=zone, notes=notes, format=fmt, **kw)


SOURCES: list[dict] = [
    # ------------------------------------------------------------------ référentiels
    dict(id="ign_admin_express_communes", theme="ref", nom="Communes et arrondissements municipaux (ADMIN EXPRESS COG)",
         producteur="IGN", methode="emprise", licence=LO2, zone="contexte", format="GeoJSON (WFS 2.0 Géoplateforme)",
         url=f"{GEOPF_WFS}  (couches ADMINEXPRESS-COG.LATEST:commune et :arrondissement_municipal)",
         notes="Sert aussi à construire les emprises (00_emprise.py)."),
    ign("ign_iris_ge", "ref", "Contours IRIS (IRIS GE)", "STATISTICALUNITS.IRISGE:iris_ge", zone="contexte"),
    fichier("anct_qpv_2024", "ref", "Quartiers prioritaires de la politique de la ville 2024", "ANCT",
            "https://www.data.gouv.fr/datasets/quartiers-prioritaires-de-la-politique-de-la-ville-qpv", LO2,
            "qpv", zone="contexte", fmt="GeoPackage (zip)", dataset_id="5a561801c751df42d7fca9b6"),
    ods("montreuil_quartiers", "ref", "Secteurs et quartiers de Montreuil", "Ville de Montreuil", MON, "quartiers",
        LO2, zone=None, notes="Découpage en 14 quartiers, publié en 2019."),
    fichier("etalab_cadastre_parcelles", "ref", "Parcelles cadastrales (cadastre Etalab)", "DGFiP / Etalab",
            "https://cadastre.data.gouv.fr/datasets/cadastre-etalab", LO2, "cadastre", fmt="GeoJSON gzip par commune",
            couche_cadastre="parcelles"),
    fichier("etalab_cadastre_batiments", "ref", "Bâtiments du cadastre (cadastre Etalab)", "DGFiP / Etalab",
            "https://cadastre.data.gouv.fr/datasets/cadastre-etalab", LO2, "cadastre", fmt="GeoJSON gzip par commune",
            couche_cadastre="batiments"),
    fichier("ban_adresses", "ref", "Base Adresse Nationale (BAN)", "IGN, DGFiP, La Poste, communes (BAN)",
            "https://adresse.data.gouv.fr/donnees-nationales", LO2, "ban", fmt="CSV gzip par département"),
    ign("ign_bdtopo_batiment", "ref", "Bâtiments (BD TOPO)", "BDTOPO_V3:batiment"),
    dict(id="ign_wmts_orthophoto", theme="ref", nom="Orthophotographie BD ORTHO et Plan IGN v2 (flux WMTS et tuiles vectorielles)",
         producteur="IGN", methode="service", licence=LO2, zone=None, format="WMTS / tuiles vectorielles (non téléchargé)",
         url="https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetCapabilities  (ORTHOIMAGERY.ORTHOPHOTOS, "
             "GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2) ; styles https://data.geopf.fr/annexes/ressources/vectorTiles/styles/PLAN.IGN/",
         notes="Fonds de plan consultés en flux, pas de copie locale. Styles « standard » et « gris » vérifiés (HTTP 200)."),
    # ------------------------------------------------------------------ voirie
    ign("ign_bdtopo_troncon_route", "voirie", "Tronçons de route (BD TOPO)", "BDTOPO_V3:troncon_de_route"),
    ign("ign_bdtopo_voie_ferree", "voirie", "Tronçons de voie ferrée (BD TOPO)", "BDTOPO_V3:troncon_de_voie_ferree"),
    arcgis("apur_troncon_voie", "voirie", "Tronçons de voie (Paris et petite couronne)", "APUR",
           f"{APUR}/TRONCON_VOIE/MapServer/0", ODBL, "https://opendata.apur.org/datasets/troncon-voie",
           notes="Doublons géométriques à analyser en Phase 3 (même tronçon décrit plusieurs fois ?)."),
    arcgis("apur_largeur_trottoir", "voirie", "Trottoirs et largeurs de trottoir", "APUR",
           f"{APUR}/LARGEUR_TROTTOIR/MapServer/0", ODBL, "https://opendata.apur.org/datasets/trottoir"),
    ods("montreuil_troncons_voie", "voirie", "Tronçons de voie de Montreuil", "Ville de Montreuil (d'après APUR)", MON,
        "troncons-de-voie", LO2, zone=None),
    ods("montreuil_passages_pieton", "voirie", "Emplacement des passages piétons", "Ville de Montreuil", MON,
        "passages-pieton", LO2, zone=None),
    ods("montreuil_places_pmr", "voirie", "Places de stationnement PMR", "Ville de Montreuil", MON,
        "places-de-stationnement-pmr", LO2, zone=None),
    ods("montreuil_stationnement_payant", "voirie", "Zones de stationnement payant", "Ville de Montreuil", MON,
        "zones-de-stationnement-payant", LO2, zone=None),
    ods("montreuil_arbres_voirie", "voirie", "Arbres de la voirie communale", "Ville de Montreuil", MON,
        "arbres-voirie-communale", LO2, zone=None,
        notes="À ANALYSER en Phase 3 : forte part de doublons géométriques (plusieurs arbres au même point), "
              "probable localisation à l'adresse plutôt qu'au pied d'arbre. Jeu de 2019."),
    osm("osm_voirie", "voirie", "Voies (highway=*)", {"highway": True}),
    dict(id="osm_reseau_pieton", theme="voirie", nom="Réseau piéton routable (osmnx, network_type=walk)",
         producteur="OpenStreetMap (Overpass API)", methode="osm_reseau", licence=ODBL_OSM,
         url="https://www.openstreetmap.org", zone="emprise", format="JSON Overpass (osmnx) → graphe nœuds/arcs",
         notes="Graphe pour les calculs d'accessibilité de la Phase 4."),
    osm("osm_mobilier", "voirie", "Mobilier urbain (bancs, corbeilles, fontaines, toilettes)",
        {"amenity": ["bench", "waste_basket", "drinking_water", "toilets"]}),
    # ------------------------------------------------------------------ mobilités
    fichier("geovelo_amenagements_cyclables", "mobilite", "Aménagements cyclables (base nationale, schéma BNAC)",
            "Geovelo (d'après OpenStreetMap)",
            "https://www.data.gouv.fr/datasets/amenagements-cyclables-france-metropolitaine", ODBL_OSM, "geovelo",
            fmt="GeoJSON national", dataset_id="60a37b7f303fdf4f2654b73d"),
    ods("cd93_amenagements_cyclables", "mobilite", "Aménagements cyclables sur les routes départementales",
        "Département de la Seine-Saint-Denis", "data.seinesaintdenis.fr", "dvd_amenagement_cyclable", LO2),
    ods("region_reseau_velo_vif", "mobilite", "Réseau Vélo Île-de-France (VIF)", "Région Île-de-France", IDF,
        "reseau-vif-velo-ile-de-france", LO2),
    ods("montreuil_amenagements_velo_2019", "mobilite", "Aménagements vélo à Montreuil", "Ville de Montreuil", MON,
        "amenagement-velo-a-montreuil", LO2, zone=None,
        notes="Jeu de 2019, antérieur à la carte SAMD 2022, lui-même tiré d'OSM (champ osm_id). Linéaire dans "
              "Montreuil : 63,5 km en 2019, contre 75,1 km de tronçons aménagés dans Geovelo en 11/2026 "
              "(calcul du 30/11/2026)."),
    ods("montreuil_arceaux_velo", "mobilite", "Arceaux vélo", "Ville de Montreuil", MON, "arceaux-velo", LO2, zone=None),
    ods("montreuil_velobox", "mobilite", "Abris sécurisés pour vélos (Vélobox)", "Ville de Montreuil", MON,
        "abris-securises-pour-les-velos", LO2, zone=None),
    osm("osm_stationnement_velo", "mobilite", "Stationnement vélo (amenity=bicycle_parking)",
        {"amenity": "bicycle_parking"}),
    ods("velib_stations", "mobilite", "Stations Vélib' (localisation et caractéristiques)", "Vélib' Métropole",
        "opendata.paris.fr", "velib-emplacement-des-stations", ODBL),
    ods("idfm_arrets", "mobilite", "Référentiel des arrêts (bus, tram, métro, train)", "Île-de-France Mobilités", IDFM,
        "arrets", LO2),
    ods("idfm_gares", "mobilite", "Gares et stations du réseau ferré", "Île-de-France Mobilités", IDFM,
        "emplacement-des-gares-idf", LO2),
    ods("idfm_traces_ferres", "mobilite", "Tracés du réseau ferré", "Île-de-France Mobilités", IDFM,
        "traces-du-reseau-ferre-idf", LO2),
    fichier("baac_accidents", "mobilite", "Accidents corporels de la circulation (BAAC) 2021-2025",
            "Ministère de l'Intérieur (ONISR)",
            "https://www.data.gouv.fr/datasets/bases-de-donnees-annuelles-des-accidents-corporels-de-la-circulation-routiere-annees-de-2005-a-2025",
            LO2, "baac", fmt="CSV annuels (caractéristiques, lieux, véhicules, usagers)",
            dataset_id="53698f4ca3a729239d2036df", annees=[2021, 2022, 2023, 2024, 2025],
            notes="Doublons géométriques attendus : plusieurs accidents au même carrefour. Contrôle : 705 accidents "
                  "à Montreuil sur 2021-2025, dont 111 avec un vélo et 191 avec un piéton (calcul du 30/11/2026)."),
    fichier("irve_base_nationale", "mobilite", "Bornes de recharge pour véhicules électriques (base nationale IRVE)",
            "data.gouv.fr (consolidation)", "https://www.data.gouv.fr/datasets/base-nationale-des-irve-data-gouv-infrastructures-de-recharge-pour-vehicules-electriques-donnees-statiques",
            LO2, "irve", fmt="CSV national (schéma IRVE statique 2.3.1)", dataset_id="5448d3e0c751df01f85d0572"),
    ods("education_annuaire", "mobilite", "Annuaire de l'éducation (écoles, collèges, lycées)",
        "Ministère de l'Éducation nationale", EDU, "fr-en-annuaire-education", LO2,
        notes="Utilisé pour la desserte des écoles (cas vélo). Doublons géométriques attendus : écoles "
              "maternelle et élémentaire d'un même groupe scolaire au même point."),
    # ------------------------------------------------------------------ espaces verts et chaleur
    ods("ipr_espaces_verts_publics", "espaces_verts", "Espaces verts et boisés surfaciques ouverts au public",
        "L'Institut Paris Region", IDF, "espaces-verts-et-boises-surfaciques-ouverts-ou-en-projets-douverture-au-public", LO2),
    ods("ipr_icu_lcz", "espaces_verts", "Îlots de chaleur urbains : zones climatiques locales (LCZ), aléas et vulnérabilités",
        "L'Institut Paris Region", IDF, "ilots-de-chaleur-urbains-icu-classification-des-imu-en-zone-climatique-locale-lc", LO2),
    arcgis("ipr_mos_2021_2025", "espaces_verts", "Occupation du sol 2021 et 2025 en 79 postes (MOS)",
           "L'Institut Paris Region", f"{IPR}/25", "Licence Ouverte (L'Institut Paris Region)",
           "https://data-iau-idf.opendata.arcgis.com", notes="Nomenclature 79 postes ; regroupement en 11 postes en Phase 3."),
    ign("ign_bdtopo_zone_vegetation", "espaces_verts", "Zones de végétation (BD TOPO)", "BDTOPO_V3:zone_de_vegetation"),
    osm("osm_espaces_verts", "espaces_verts", "Parcs, jardins, aires de jeux (leisure=*)",
        {"leisure": ["park", "garden", "playground", "nature_reserve"]}),
    osm("osm_arbres", "espaces_verts", "Arbres isolés (natural=tree)", {"natural": "tree"}),
    ods("montreuil_aires_jeux", "espaces_verts", "Aires de jeux pour enfants", "Ville de Montreuil", MON,
        "aire-de-jeux-enfants", LO2, zone=None),
    ods("montreuil_est_notre_jardin", "espaces_verts", "Montreuil est notre jardin (permis de végétaliser)",
        "Ville de Montreuil", MON, "montreuil-est-notre-jardin", LO2, zone=None),
    # ------------------------------------------------------------------ équipements, santé, socio, risques
    ods("dataes_equipements_sportifs", "equipements", "Équipements sportifs et lieux de pratique (Data ES)",
        "Ministère chargé des Sports", EDU, "data-es-recensement-des-equipements-sportifs-et-lieux-de-pratique-complet",
        LO2, zone="contexte", notes="Doublons géométriques attendus : les équipements d'une même installation "
                                    "(gymnase, salles, terrains) partagent souvent le point de l'installation."),
    fichier("insee_bpe_2025", "equipements", "Base permanente des équipements 2025 (équipements géolocalisés)", "INSEE",
            "https://www.insee.fr/fr/statistiques/8217525", LO2, "bpe", zone="contexte", fmt="CSV (zip)",
            url_fichier="https://www.insee.fr/fr/statistiques/fichier/8217525/BPE25.zip"),
    ods("montreuil_centres_sante", "equipements", "Centres de santé", "Ville de Montreuil", MON, "centres-de-sante",
        LO2, zone=None),
    fichier("insee_rp2023_iris_population", "socio", "Recensement 2023 : population par IRIS", "INSEE",
            "https://www.insee.fr/fr/statistiques/9054332", LO2, "rp_iris", zone="contexte", fmt="XLSX (zip)",
            url_fichier="https://www.insee.fr/fr/statistiques/fichier/9054332/base_ic_population_2023_xlsx.zip"),
    fichier("insee_filosofi2019_carreaux200m", "socio", "Revenus et population au carreau de 200 m (Filosofi 2019)", "INSEE",
            "https://www.insee.fr/fr/statistiques/7655475", LO2, "filosofi", zone="contexte", fmt="GeoPackage (zip)",
            url_fichier="https://www.insee.fr/fr/statistiques/fichier/7655475/Filosofi2019_carreaux_200m_gpkg.zip",
            notes="Millésime 200 m le plus récent : l'édition 2021 n'est diffusée qu'au « niveau naturel ». Carreaux "
                  "définis dans la grille européenne LAEA (EPSG:3035, cf. idcar_200m) et diffusés reprojetés en "
                  "Lambert-93 : ils apparaissent légèrement inclinés, c'est normal."),
    fichier("georisques_cavites", "socio", "Cavités souterraines localisées", "BRGM / Géorisques",
            "https://www.georisques.gouv.fr/donnees/bases-de-donnees/inventaire-des-cavites-souterraines", LO2,
            "georisques_wfs", fmt="GML (WFS Géorisques)", typename="ms:CAVITE_LOCALISEE",
            notes="0 cavité dans l'emprise, confirmé par l'API Géorisques (cavites?code_insee=93048 : 0 résultat). "
                  "Or GASPAR déclare pour Montreuil le risque « affaissements et effondrements liés aux anciennes "
                  "carrières souterraines » : ces carrières ne figurent pas dans BDCavité. Limite à signaler, pas d'alternative ouverte "
                  "localisée trouvée à ce stade."),
    fichier("georisques_mouvements_terrain", "socio", "Mouvements de terrain localisés", "BRGM / Géorisques",
            "https://www.georisques.gouv.fr/donnees/bases-de-donnees/base-de-donnees-mouvements-de-terrain", LO2,
            "georisques_wfs", fmt="GML (WFS Géorisques)", typename="ms:MVT_LOCALISE"),
    fichier("georisques_risques_commune", "socio", "Risques recensés par commune (GASPAR)", "Ministère de la Transition écologique / Géorisques",
            "https://www.georisques.gouv.fr/doc-api", LO2, "georisques_gaspar", zone=None, fmt="JSON (API Géorisques v1)"),
]

# Sources examinées mais non retenues (écrites dans data/sources_non_retenues.csv).
NON_RETENUES: list[dict] = [
    dict(nom="Couches publiques du SIG mutualisé d'Est Ensemble (106 services : équipements, espaces verts, PLUi, projets…)",
         producteur="Est Ensemble", url="https://sigterritorial.est-ensemble.fr/portal",
         raison="Consultables sans authentification, mais aucune licence ni condition de réutilisation n'est indiquée "
                "(champs licenseInfo et accessInformation vides sur les 106 services). Est Ensemble n'a pas de portail open data.",
         alternative="Mêmes thèmes depuis des sources sous licence : BPE et Data ES (équipements), Institut Paris Region "
                     "(espaces verts, MOS), ANCT (QPV), IGN (BD TOPO)."),
    dict(nom="Application « Signalisation vélo » et couches de voirie de la Ville (panneaux M12, ralentisseurs, feux sonores, entrées de ville)",
         producteur="Ville de Montreuil", url="https://sigterritorial.est-ensemble.fr/portal",
         raison="Accès restreint (authentification requise). Aucun contournement.",
         alternative="Patrimoine de voirie reconstitué depuis la BD TOPO, l'APUR et OSM ; état et interventions simulés et "
                     "étiquetés « DONNÉES FICTIVES – démonstration » (Phase 4)."),
    dict(nom="Accidents corporels de la circulation 2005-2016 (Montreuil Data)", producteur="Ville de Montreuil",
         url="https://data.montreuil.fr/explore/dataset/accidents-corporels-de-la-circulation-2005-2016/",
         raison="Série arrêtée en 2016.", alternative="BAAC nationale 2021-2025 (ONISR)."),
    dict(nom="Recensement des équipements sportifs (Montreuil Data, 2019)", producteur="Ville de Montreuil",
         url="https://data.montreuil.fr/explore/dataset/recensement-des-equipements-sportifs-espaces-et-sites-de-pratiques/",
         raison="Copie de 2019 du recensement national.", alternative="Data ES à jour (novembre 2026)."),
    dict(nom="QPV de Montreuil (Montreuil Data, 2019)", producteur="Ville de Montreuil",
         url="https://data.montreuil.fr/explore/dataset/quartiers-prioritaires-de-la-politique-de-la-ville-qpv/",
         raison="Géographie 2015, remplacée par la géographie prioritaire 2024 ; 0 enregistrement exposé par l'API.",
         alternative="QPV 2024 de l'ANCT."),
    dict(nom="Bornes IRVE de Montreuil (Montreuil Data)", producteur="Ville de Montreuil",
         url="https://data.montreuil.fr/explore/dataset/bornes-de-recharge-pour-vehicules-electriques-irve-montreuil/",
         raison="Extrait communal de la base nationale ; ne couvre pas le tampon de 500 m.",
         alternative="Base nationale IRVE, filtrée sur l'emprise."),
    dict(nom="MOS 2021 en 11 postes (data.iledefrance.fr)", producteur="L'Institut Paris Region",
         url="https://data.iledefrance.fr/explore/dataset/mos2021-11/",
         raison="Fiche sans données (0 enregistrement), qui renvoie vers le portail de l'Institut.",
         alternative="MOS 2021 et 2025 en 79 postes (service de l'Institut), regroupés en 11 postes."),
    dict(nom="Filosofi 2021 au carreau", producteur="INSEE", url="https://www.insee.fr/fr/statistiques/8735108",
         raison="Diffusé au « niveau naturel » (carreaux de taille variable), pas au carreau de 200 m demandé.",
         alternative="Filosofi 2019 au carreau de 200 m."),
    dict(nom="Plan Vélib' en PDF", producteur="Vélib' Métropole", url="(lien relevé en Phase 1)",
         raison="Lien mort (HTTP 404).", alternative="Stations Vélib' en open data (opendata.paris.fr)."),
    dict(nom="Comptages vélo de Montreuil (Eco-Visio)", producteur="Ville de Montreuil",
         url="https://data.montreuil.fr/explore/?q=comptage",
         raison="Séries temporelles sans géométrie, un jeu par sens et par site : non nécessaires aux 4 cas d'usage "
                "en l'état. Réserve pour le tableau de bord vélo si besoin.",
         alternative="—"),
]
