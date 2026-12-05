"""Exporte les couches des pages web (GeoJSON EPSG:4326) et les données du tableau de bord.

  .venv/Scripts/python.exe scripts/05_rendus/02_export_web.py

Sorties (dans docs/, publiées sur GitHub Pages) :
- couches/<id>.geojson : une couche par fichier, RFC 7946 (EPSG:4326, pas de membre « crs »), avec en membres
  étrangers le titre, la licence, l'attribution et la mention « Projet personnel – démonstration » ;
- couches/catalogue.json et couches/README.md : source, licence, millésime, nombre d'objets, taille et empreinte
  SHA-256 de chaque couche ;
- tableau-de-bord/donnees.json : indicateurs précalculés pour Montreuil et ses 14 quartiers.

Les couches dérivées d'OpenStreetMap (réseau piéton, aménagements cyclables Geovelo, stationnement vélo) sont
publiées sous ODbL ; les autres sous Licence Ouverte 2.0. Les couches simulées portent « DONNEES_FICTIVES » dans
le nom du fichier et « DONNÉES FICTIVES – démonstration » dans le titre et sur chaque objet.
Le fichier ne dépend pas de la date d'exécution : deux exécutions sur la même base donnent des fichiers identiques.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "scripts" / "02_etl"))
from connexion import connecter  # noqa: E402

DOCS = RACINE / "docs"
SORTIE = DOCS / "couches"
MENTION = "Projet personnel – démonstration"
FICTIF = "DONNÉES FICTIVES – démonstration"

LICENCES = {
    "LO2": ("Licence Ouverte 2.0 (Etalab)", "https://www.etalab.gouv.fr/licence-ouverte-open-licence/"),
    "ODBL": ("Open Database License (ODbL) 1.0", "https://opendatacommons.org/licenses/odbl/1-0/"),
}
OSM = "© les contributeurs d'OpenStreetMap"

# Équipements sportifs de pratique libre retenus au cas 4 (même filtre que scripts/04_analyses/06_sport.sql).
TYPES_SPORT_LIBRE = ("1701", "2901", "2905", "2802", "2128", "804", "2603", "1301", "1101")

COUCHES = [
    # --- Référentiel -------------------------------------------------------------------------------------
    dict(id="commune_montreuil", theme="Référentiel", titre="Limite communale de Montreuil",
         description="Contour de la commune (code INSEE 93048).",
         sources=["ign_admin_express_communes"], licence="LO2", simplif=1,
         sql="SELECT 'Montreuil' AS nom, '93048' AS code_insee, geom FROM ref.emprise WHERE code = 'montreuil'"),
    dict(id="masque_montreuil", theme="Référentiel", titre="Masque hors commune",
         description="Tout ce qui est à moins de 6 km de Montreuil sans être dans la commune, pour estomper le fond.",
         sources=["ign_admin_express_communes"], licence="LO2", simplif=2,
         sql="SELECT geom FROM carto.masque WHERE code = 'montreuil'"),
    dict(id="quartiers", theme="Référentiel", titre="Quartiers de Montreuil",
         description="Les 14 quartiers de la Ville (Montreuil Data).",
         sources=["montreuil_quartiers"], licence="LO2", simplif=1,
         sql="SELECT id, nom, antenne, round(surface_ha::numeric, 1) AS surface_ha, geom FROM ref.quartier ORDER BY id"),
    dict(id="gares", theme="Référentiel", titre="Gares et stations de métro",
         description="Gares et stations ferrées de l'emprise d'étude (Montreuil et 500 m autour).",
         sources=["idfm_gares"], licence="LO2", simplif=0,
         sql="""SELECT g.nom, g.ligne, g.mode, g.geom FROM mobilite.gare g
                JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(e.geom, g.geom) ORDER BY g.nom"""),
    # --- Vélo --------------------------------------------------------------------------------------------
    dict(id="amenagements_cyclables", theme="Vélo", titre="Aménagements cyclables",
         description="Aménagements cyclables de l'emprise d'étude, par catégorie (couleurs de la carte du service).",
         sources=["geovelo_amenagements_cyclables"], licence="ODBL", attribution=f"Geovelo, {OSM}", simplif=0.5,
         sql="""SELECT a.id_local, a.categorie, d.libelle, d.couleur, a.nb_cotes_amenages, round(a.longueur_m::numeric) AS longueur_m,
                       a.date_maj_source, a.geom
                FROM mobilite.amenagement_cyclable a
                JOIN mobilite.dom_categorie_cyclable d ON d.code = a.categorie
                JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(e.geom, a.geom)
                WHERE a.categorie <> 'AUCUN' ORDER BY d.ordre, a.id_local"""),
    dict(id="chainons_manquants", theme="Vélo", titre="Chaînons manquants du réseau cyclable",
         description="Liaisons à créer entre réseaux cyclables disjoints (cas d'usage 2), classées par gain de continuité.",
         sources=["geovelo_amenagements_cyclables", "ign_bdtopo_troncon_route"], licence="ODBL",
         attribution=f"Calcul du projet d'après Geovelo ({OSM}) et IGN BD TOPO", simplif=0.5,
         sql="""SELECT c.id, c.voie, c.type_chainon, round(c.ecart_m::numeric) AS ecart_m,
                       round(c.longueur_chainon_m::numeric) AS longueur_chainon_m, round(c.km_raccordes::numeric, 1) AS km_raccordes,
                       round(c.gain_par_metre::numeric, 2) AS gain_par_metre, q.nom AS quartier, c.geom
                FROM mobilite.ana_discontinuite_cyclable c LEFT JOIN ref.quartier q ON q.id = c.id_quartier ORDER BY c.id"""),
    dict(id="velo_troncons_candidats", theme="Vélo", titre="Tronçons cyclables candidats à aménager",
         description="Axes sans aménagement et chaînons manquants, classés séparément sur six critères (cas d'usage 2, "
                     "04_velo_candidats.sql) : une aide à la décision, à valider sur le terrain.",
         sources=["geovelo_amenagements_cyclables", "ign_bdtopo_troncon_route", "baac_accidents",
                  "insee_rp2023_iris_population", "ign_bdtopo_batiment", "education_annuaire", "idfm_gares",
                  "anct_qpv_2024", "region_reseau_velo_vif"], licence="ODBL",
         attribution=f"Calcul du projet d'après Geovelo ({OSM}), IGN BD TOPO, ONISR, INSEE, Éducation nationale, "
                     "IDFM, ANCT et Région Île-de-France", simplif=0.5,
         # morceaux contigus fusionnés, le plus long en premier : la carte web place le repère (A1, C1…) en son milieu
         sql="""SELECT c.id, left(c.id, 1) || c.rang AS repere, c.famille, c.rang,
                       count(*) OVER (PARTITION BY c.famille) AS nb_famille, c.voie, c.nature,
                       round(c.longueur_m) AS longueur_m, c.nb_chainons, c.gestionnaire,
                       round(c.largeur_chaussee_m, 1) AS largeur_chaussee_m, round(c.reseau_km, 1) AS reseau_km,
                       c.accidents_velo, c.habitants_300m, c.poles_300m, c.qpv, c.proche_vif, c.score,
                       c.rang_poids_egaux, c.rang_securite, c.rang_sans_accidents, c.stable, q.nom AS quartier,
                       ST_Collect(ARRAY(SELECT d.geom FROM ST_Dump(ST_LineMerge(c.geom)) d ORDER BY ST_Length(d.geom) DESC)) AS geom
                FROM mobilite.ana_velo_candidat c LEFT JOIN ref.quartier q ON q.id = c.id_quartier
                ORDER BY c.famille, c.rang"""),
    dict(id="zones_accumulation", theme="Vélo", titre="Zones d'accumulation d'accidents piéton ou vélo",
         description="Regroupements d'au moins 3 accidents à moins de 50 m les uns des autres (DBSCAN), 2021-2025. "
                     "Ce ne sont pas des zones d'accumulation réglementaires.",
         sources=["baac_accidents"], licence="LO2", attribution="ONISR (BAAC), calcul du projet", simplif=0.5,
         sql="""SELECT z.id, z.nb_accidents, z.nb_avec_pieton, z.nb_avec_cycliste, z.nb_tues_hospitalises, z.voie,
                       q.nom AS quartier, z.emprise AS geom
                FROM mobilite.ana_zone_accumulation z LEFT JOIN ref.quartier q ON q.id = z.id_quartier ORDER BY z.id"""),
    dict(id="poles_desserte_cyclable", theme="Vélo", titre="Desserte cyclable des écoles, collèges, lycées et gares",
         description="Distance au réseau structurant et stationnement vélo autour de chaque pôle (cas d'usage 2).",
         sources=["education_annuaire", "idfm_gares", "geovelo_amenagements_cyclables", "osm_stationnement_velo",
                  "velib_stations"], licence="ODBL", attribution=f"Éducation nationale, IDFM, Geovelo, Vélib', {OSM}",
         simplif=0,
         sql="""SELECT p.type_pole, p.nom, p.detail, p.rayon_m, round(p.dist_structurant_m::numeric) AS dist_structurant_m,
                       p.places_velo, p.points_stationnement, p.stations_velib_300m, p.desserte, q.nom AS quartier, p.geom
                FROM mobilite.ana_desserte_pole p LEFT JOIN ref.quartier q ON q.id = p.id_quartier ORDER BY p.type_pole, p.nom"""),
    # --- Espaces verts et fraîcheur ------------------------------------------------------------------------
    dict(id="espaces_verts", theme="Espaces verts", titre="Espaces verts publics",
         description="Espaces verts de l'emprise d'étude ; « retenu » = ouvert, en accès libre et de catégorie "
                     "parc, square, jardin, espace boisé ou plaine de jeux (critères du cas d'usage 3).",
         sources=["ipr_espaces_verts_publics"], licence="LO2", simplif=0.5,
         sql="""SELECT v.id_bev, v.nom, d.libelle AS categorie, o.libelle AS ouverture, v.entree_payante,
                       round(v.surface_ha::numeric, 2) AS surface_ha,
                       (v.statut_ouverture = '1' AND v.categorie IN ('11','12','14','21','22','44')
                        AND NOT coalesce(v.entree_payante, false)) AS retenu, v.geom
                FROM espaces_verts.espace_vert v
                JOIN espaces_verts.dom_categorie_ev d ON d.code = v.categorie
                LEFT JOIN espaces_verts.dom_statut_ouverture_ev o ON o.code = v.statut_ouverture
                JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(e.geom, v.geom) ORDER BY v.id_bev"""),
    dict(id="acces_espaces_verts_batiments", theme="Espaces verts",
         titre="Distance à pied du logement à l'espace vert public le plus proche",
         description="Bâtiments d'habitation regroupés quand ils se touchent, dans un même quartier et une même classe de "
                     "distance (1 = 150 m ou moins, 2 = 150 à 300 m, 3 = 300 à 600 m, 4 = plus de 600 m) : nombre de "
                     "bâtiments, population estimée, distance à pied minimale et maximale (cas d'usage 3). Le regroupement "
                     "divise le poids du fichier par deux sans changer la carte.",
         champs={"classe": "classe de distance (1 à 4)", "nb_batiments": "nombre de bâtiments regroupés",
                 "pop": "population estimée 2023", "dist_min": "distance à pied minimale (m)",
                 "dist_max": "distance à pied maximale (m)"},
         sources=["ign_bdtopo_batiment", "insee_rp2023_iris_population", "ipr_espaces_verts_publics", "osm_reseau_pieton"],
         licence="ODBL", attribution=f"IGN, INSEE, L'Institut Paris Region, {OSM} ; calcul du projet", simplif=0.7,
         sql="""WITH b AS (SELECT row_number() OVER (ORDER BY a.cleabs) AS n, a.id_quartier, left(a.classe, 1)::int AS classe,
                                  a.population, a.dist_ev_m, ST_SnapToGrid(t.geom, 0.1) AS geom
                           FROM espaces_verts.ana_acces_ev_batiment a JOIN ref.batiment t USING (cleabs) WHERE a.population > 0),
                     u0 AS (SELECT id_quartier, classe, (ST_Dump(ST_Union(geom))).geom AS geom FROM b GROUP BY 1, 2),
                     u AS (SELECT row_number() OVER (ORDER BY id_quartier, classe, ST_XMin(geom), ST_YMin(geom)) AS id, * FROM u0),
                     agg AS (SELECT u.id, count(*) AS nb_batiments, round(sum(b.population)::numeric, 1) AS pop,
                                    round(min(b.dist_ev_m))::int AS dist_min, round(max(b.dist_ev_m))::int AS dist_max
                             FROM u JOIN b ON b.id_quartier = u.id_quartier AND b.classe = u.classe
                                          AND ST_Intersects(u.geom, ST_PointOnSurface(b.geom))
                             GROUP BY u.id)
                SELECT u.classe, agg.nb_batiments, agg.pop, agg.dist_min, agg.dist_max, u.geom
                FROM u JOIN agg USING (id) ORDER BY u.id"""),
    dict(id="ilots_chaleur", theme="Espaces verts", titre="Îlots de chaleur urbains (aléa de jour et de nuit)",
         description="Îlots morphologiques urbains de L'Institut Paris Region : zone climatique locale et classe d'aléa.",
         sources=["ipr_icu_lcz"], licence="LO2", simplif=2,
         sql="""SELECT i.code_imu, l.libelle AS zone_climatique, i.alea_jour, aj.libelle AS alea_jour_libelle,
                       i.alea_nuit, an.libelle AS alea_nuit_libelle, round(i.surface_ha::numeric, 2) AS surface_ha, i.geom
                FROM espaces_verts.ilot_climatique i
                JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(e.geom, i.geom)
                LEFT JOIN espaces_verts.dom_lcz l ON l.code = i.lcz_dominante
                LEFT JOIN espaces_verts.dom_classe_alea_icu aj ON aj.code = i.alea_jour
                LEFT JOIN espaces_verts.dom_classe_alea_icu an ON an.code = i.alea_nuit ORDER BY i.code_imu"""),
    dict(id="quartiers_espaces_verts_chaleur", theme="Espaces verts",
         titre="Quartiers : manque d'espaces verts et exposition à la chaleur",
         description="Typologie des quartiers (cas d'usage 3) : chaque axe est comparé à la moyenne communale.",
         sources=["ipr_espaces_verts_publics", "ipr_icu_lcz", "insee_rp2023_iris_population", "osm_reseau_pieton"],
         licence="ODBL", attribution=f"L'Institut Paris Region, INSEE, {OSM} ; calcul du projet", simplif=1,
         sql="""SELECT id_quartier, quartier, round(population::numeric) AS population,
                       round(part_sans_acces_300m::numeric, 1) AS part_sans_acces_300m,
                       round(part_sans_acces_1ha_300m::numeric, 1) AS part_sans_acces_1ha_300m,
                       round(part_chaleur_nuit::numeric, 1) AS part_chaleur_nuit,
                       round(part_chaleur_nuit_forte::numeric, 1) AS part_chaleur_nuit_forte,
                       round(population_cumul::numeric) AS population_cumul, round(ev_m2_par_habitant::numeric, 1) AS ev_m2_par_habitant,
                       typologie, geom
                FROM espaces_verts.ana_quartier_ev_chaleur ORDER BY id_quartier"""),
    # --- Équipements sportifs ----------------------------------------------------------------------------
    dict(id="equipements_sportifs_libres", theme="Équipements", titre="Équipements sportifs en accès libre",
         description="City-stades, terrains, aires de fitness, skatepark, parcours et murs en accès libre (cas d'usage 4).",
         sources=["dataes_equipements_sportifs"], licence="LO2", simplif=0,
         sql=f"""SELECT s.equip_numero, s.equip_nom, s.inst_nom, t.libelle AS type, s.nature, s.annee_service, s.geom
                 FROM equipements.equipement_sportif s
                 JOIN equipements.dom_type_equipement_sportif t ON t.code = s.type_equipement
                 JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(e.geom, s.geom)
                 WHERE s.acces_libre AND s.type_equipement IN {TYPES_SPORT_LIBRE} ORDER BY s.equip_numero"""),
    dict(id="sport_iris", theme="Équipements", titre="Desserte sportive des 6-17 ans et pauvreté par IRIS",
         description="Part des 6-17 ans à 500 m à pied d'un équipement en accès libre et taux de pauvreté ; "
                     "classe bivariée en terciles (« p-a » : tercile de pauvreté, tercile d'accès, 1 = le meilleur accès).",
         sources=["dataes_equipements_sportifs", "insee_rp2023_iris_population", "insee_filosofi2019_carreaux200m",
                  "anct_qpv_2024", "ign_iris_ge", "osm_reseau_pieton"], licence="ODBL",
         attribution=f"Ministère des Sports, INSEE, ANCT, IGN, {OSM} ; calcul du projet", simplif=1,
         sql="""SELECT code_iris, nom_iris, id_quartier, round(population::numeric) AS population, round(pop_6_17::numeric) AS pop_6_17,
                       round(part_6_17_acces_500m::numeric, 1) AS part_6_17_acces_500m, round(dist_mediane_m::numeric) AS dist_mediane_m,
                       round(taux_pauvrete::numeric, 1) AS taux_pauvrete, round(part_pop_qpv::numeric, 1) AS part_pop_qpv,
                       nb_equipements_libre, tercile_acces, tercile_pauvrete, classe_bivariee, lecture, geom
                FROM equipements.ana_sport_iris ORDER BY code_iris"""),
    # --- Voirie (données simulées) -------------------------------------------------------------------------
    dict(id="voirie_priorite_troncons_DONNEES_FICTIVES", theme="Voirie", fictif=True,
         titre=f"Priorités de travaux de voirie par tronçon – {FICTIF}",
         description="État de chaussée, interventions et coûts SIMULÉS (graine 93048) sur les tronçons réels de la Ville. "
                     "Seule la méthode de priorisation est démontrée (cas d'usage 1).",
         sources=["montreuil_troncons_voie"], licence="LO2",
         attribution="Géométries : Ville de Montreuil d'après APUR ; attributs simulés par le projet", simplif=0.5,
         sql="""SELECT t.n_sq_tv, t.nom_voie, t.hierarchie_voie, t.domanialite, q.nom AS quartier, round(t.longueur_m::numeric) AS longueur_m,
                       t.etat_chaussee_fictif, t.date_releve, t.enjeu, t.score, t.priorite, t.statut_intervention,
                       t.type_intervention, t.date_intervention, t.donnee_fictive, t.mention, t.geom
                FROM voirie.ana_priorite_troncon_fictif t LEFT JOIN ref.quartier q ON q.id = t.id_quartier ORDER BY t.n_sq_tv"""),
]

ACCIDENTS_OPENDATA = "opendata/accidents_pietons_cyclistes_montreuil_2021_2025.geojson"


def _valeur(v):
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


def _sources(cx, ids: list[str]) -> list[dict]:
    lignes = cx.execute("SELECT id, producteur, nom, url, millesime, date_telechargement FROM ref.source WHERE id = ANY(%s)",
                        (ids,)).fetchall()
    par_id = {r[0]: r for r in lignes}
    manquantes = [i for i in ids if i not in par_id]
    if manquantes:
        raise RuntimeError(f"sources absentes de ref.source : {manquantes}")
    return [{"id": i, "producteur": par_id[i][1], "jeu": par_id[i][2], "url": par_id[i][3], "millesime": par_id[i][4],
             "date_telechargement": _valeur(par_id[i][5])} for i in ids]


def exporter_couche(cx, c: dict) -> dict:
    precision = c.get("precision", 6)
    tol = c.get("simplif", 0)
    geom = f"ST_SimplifyPreserveTopology(s.geom, {tol})" if tol else "s.geom"
    requete = (f"SELECT s.*, ST_AsGeoJSON(ST_Transform({geom}, 4326), {precision}) AS __gj "
               f"FROM ({c['sql']}) s WHERE s.geom IS NOT NULL")
    cur = cx.execute(requete)
    noms = [d.name for d in cur.description]
    i_geom, i_gj = noms.index("geom"), noms.index("__gj")
    proprietes = [(i, n) for i, n in enumerate(noms) if i not in (i_geom, i_gj)]
    entites = []
    for ligne in cur.fetchall():
        props = {n: _valeur(ligne[i]) for i, n in proprietes}
        entites.append('{"type":"Feature","properties":' + json.dumps(props, ensure_ascii=False, separators=(",", ":"))
                       + ',"geometry":' + ligne[i_gj] + "}")
    sources = _sources(cx, c["sources"])
    licence, url_licence = LICENCES[c["licence"]]
    attribution = c.get("attribution") or ", ".join(dict.fromkeys(s["producteur"] for s in sources))
    entete = {"type": "FeatureCollection", "name": c["id"], "titre": c["titre"], "licence": licence,
              "url_licence": url_licence, "attribution": attribution,
              "mention": FICTIF + " – " + MENTION if c.get("fictif") else MENTION}
    texte = json.dumps(entete, ensure_ascii=False, separators=(",", ":"))[:-1] + ',"features":[\n' + ",\n".join(entites) + "\n]}\n"
    fichier = SORTIE / f"{c['id']}.geojson"
    fichier.write_text(texte, encoding="utf-8", newline="\n")
    donnees = fichier.read_bytes()
    return {"id": c["id"], "fichier": f"couches/{fichier.name}", "theme": c["theme"], "titre": c["titre"],
            "description": c["description"], "champs": c.get("champs"), "licence": licence, "code_licence": c["licence"],
            "url_licence": url_licence, "attribution": attribution, "sources": sources, "nb_objets": len(entites),
            "octets": len(donnees), "sha256": hashlib.sha256(donnees).hexdigest(),
            "fictif": bool(c.get("fictif")), "mention": entete["mention"]}


def entree_accidents(cx) -> dict:
    fichier = DOCS / ACCIDENTS_OPENDATA
    donnees = fichier.read_bytes()
    return {"id": "accidents_pietons_cyclistes", "fichier": ACCIDENTS_OPENDATA, "theme": "Vélo",
            "titre": "Accidents corporels impliquant un piéton ou un cycliste, 2021-2025",
            "description": "Jeu open data publié par le projet (cas d'usage 5) ; réutilisé tel quel par les pages web.",
            "champs": None, "licence": LICENCES["LO2"][0], "code_licence": "LO2", "url_licence": LICENCES["LO2"][1],
            "attribution": "ONISR (BAAC), mise en forme du projet", "sources": _sources(cx, ["baac_accidents"]),
            "nb_objets": len(json.loads(donnees)["features"]), "octets": len(donnees),
            "sha256": hashlib.sha256(donnees).hexdigest(), "fictif": False, "mention": MENTION}


# ----------------------------------------------------------------------------------------------------------
# Tableau de bord : indicateurs pour Montreuil (id 0) et les 14 quartiers
# ----------------------------------------------------------------------------------------------------------
# 1re colonne des requêtes GROUPING SETS : 0 pour le total communal, -1 pour les objets hors quartier, sinon le quartier.
# Sans GROUPING(), un objet hors quartier (id_quartier NULL) se confondait avec la ligne du total communal (NULL aussi).
ENTITE = "CASE WHEN GROUPING(id_quartier) = 1 THEN 0 ELSE coalesce(id_quartier, -1) END"
# réseau cyclable structurant, comme dans scripts/04_analyses/04_velo.sql (les doubles sens forment le réseau « apaisé »)
STRUCTURANT = {"PISTE", "BANDE", "BUS_VELO", "VOIE_VERTE", "VELORUE", "MIXTE"}


def _par_entite(cx, sql: str) -> dict:
    """Exécute une requête dont la 1re colonne identifie l'entité (0 = commune, -1 = hors quartier, NULL = commune
    pour les requêtes sans GROUPING SETS) ; renvoie {id: lignes}. Les lignes hors quartier (-1) sont écartées."""
    resultat: dict[int, list] = {}
    for ligne in cx.execute(sql.replace("ENTITE,", ENTITE + ",", 1)).fetchall():
        cle = ligne[0] if ligne[0] is not None else 0
        if cle == -1:
            continue
        resultat.setdefault(cle, []).append([_valeur(v) for v in ligne[1:]])
    return resultat


def donnees_tableau_de_bord(cx) -> dict:
    quartiers = cx.execute("SELECT id, nom FROM ref.quartier ORDER BY id").fetchall()
    entites = [{"id": 0, "nom": "Montreuil"}] + [{"id": i, "nom": n} for i, n in quartiers]

    population = _par_entite(cx, """SELECT ENTITE, round(sum(population)) FROM socio.ana_population_batiment
                                    GROUP BY GROUPING SETS ((id_quartier), ())""")
    # Espaces verts : population par classe de distance (cas 3)
    ev = _par_entite(cx, """SELECT ENTITE, classe, round(sum(population)::numeric, 1)
                            FROM espaces_verts.ana_acces_ev_batiment
                            GROUP BY GROUPING SETS ((id_quartier, classe), (classe)) ORDER BY 1, 2""")
    ev1ha = _par_entite(cx, """SELECT ENTITE, round(100 * coalesce(sum(population) FILTER (WHERE acces_1ha_300m), 0) / sum(population), 1)
                               FROM espaces_verts.ana_acces_ev_batiment GROUP BY GROUPING SETS ((id_quartier), ())""")
    # Chaleur : population par classe d'aléa nocturne
    chaleur = _par_entite(cx, """SELECT ENTITE, coalesce(alea_nuit, 'nd'), round(sum(population)::numeric, 1)
                                 FROM espaces_verts.ana_acces_ev_batiment
                                 GROUP BY GROUPING SETS ((id_quartier, coalesce(alea_nuit, 'nd')), (coalesce(alea_nuit, 'nd')))
                                 ORDER BY 1, 2""")
    # Sport : 6-17 ans par classe de distance (cas 4)
    sport = _par_entite(cx, """SELECT ENTITE, classe, round(sum(pop_6_17)::numeric, 1)
                               FROM equipements.ana_acces_sport_batiment
                               GROUP BY GROUPING SETS ((id_quartier, classe), (classe)) ORDER BY 1, 2""")
    nb_sport = {r[0]: r[1] for r in cx.execute("SELECT id_quartier, nb_equipements_libre FROM equipements.ana_sport_quartier")}
    # Vélo : linéaire par catégorie (intersection exacte avec la commune ou le quartier)
    velo = _par_entite(cx, """WITH z AS (SELECT id, geom FROM ref.quartier
                                         UNION ALL SELECT NULL, geom FROM ref.emprise WHERE code = 'montreuil')
                              SELECT z.id, a.categorie, d.libelle, d.couleur, round((sum(ST_Length(ST_Intersection(a.geom, z.geom))) / 1000)::numeric, 2)
                              FROM mobilite.amenagement_cyclable a JOIN mobilite.dom_categorie_cyclable d ON d.code = a.categorie
                              JOIN z ON ST_Intersects(a.geom, z.geom)
                              WHERE a.categorie <> 'AUCUN' GROUP BY z.id, a.categorie, d.libelle, d.couleur, d.ordre ORDER BY 1, d.ordre""")
    # Vélo : chaînons manquants (cas 2) qui touchent la commune ou le quartier ; longueur de leur union (sans double compte
    # des tracés qui se recouvrent). Un chaînon à cheval sur deux quartiers compte dans les deux.
    chainons = _par_entite(cx, """WITH z AS (SELECT id, geom FROM ref.quartier
                                             UNION ALL SELECT NULL, geom FROM ref.emprise WHERE code = 'montreuil')
                                  SELECT z.id, count(*), round((ST_Length(ST_Union(c.geom)) / 1000)::numeric, 2), array_agg(c.id ORDER BY c.id)
                                  FROM mobilite.ana_discontinuite_cyclable c JOIN z ON ST_Intersects(c.geom, z.geom) GROUP BY z.id""")
    # Accidents par année et usager vulnérable (commune = toutes les lignes, y compris hors quartier)
    accidents = _par_entite(cx, """SELECT ENTITE, annee, mode_actif, count(*),
                                          sum(nb_pietons_tues_hospitalises + nb_cyclistes_tues_hospitalises)
                                   FROM mobilite.ana_accident_mode_actif
                                   GROUP BY GROUPING SETS ((id_quartier, annee, mode_actif), (annee, mode_actif)) ORDER BY 1, 2, 3""")
    # Voirie : priorités SIMULÉES (cas 1)
    voirie = _par_entite(cx, """SELECT ENTITE, round(sum(p1_km)::numeric, 1), round(sum(p2_km)::numeric, 1),
                                       round(sum(p3_km)::numeric, 1), round(sum(longueur_km)::numeric, 1)
                                FROM voirie.ana_priorite_quartier_fictif GROUP BY GROUPING SETS ((id_quartier), ())""")

    for e in entites:
        i = e["id"]
        pop = population[i][0][0]
        classes_ev = {c: p for c, p in ev.get(i, [])}
        acces = sum(p for c, p in classes_ev.items() if c[0] in "12")
        classes_sport = {c: p for c, p in sport.get(i, [])}
        acces_sport = sum(p for c, p in classes_sport.items() if c[0] in "12")
        p1, p2, p3, lin = voirie[i][0]
        e.update({
            "population": pop,
            "espaces_verts": {"classes": classes_ev, "part_acces_300m": round(100 * acces / sum(classes_ev.values()), 1),
                              "part_acces_1ha_300m": ev1ha[i][0][0]},
            "chaleur": {"classes": {c: p for c, p in chaleur.get(i, [])},
                        "part_moyen_fort": round(100 * sum(p for c, p in chaleur.get(i, []) if c in ("2", "3"))
                                                 / sum(p for _, p in chaleur.get(i, [])), 1)},
            "sport": {"classes": classes_sport, "part_6_17_acces_500m": round(100 * acces_sport / sum(classes_sport.values()), 1),
                      "nb_equipements_libres": sum(nb_sport.values()) if i == 0 else nb_sport.get(i, 0)},
            "velo": {"km_par_categorie": [{"code": k, "categorie": c, "couleur": col, "km": km} for k, c, col, km in velo.get(i, [])],
                     # réseau structurant : mêmes catégories que l'analyse de continuité (04_velo.sql)
                     "km_structurant": round(sum(km for k, _, _, km in velo.get(i, []) if k in STRUCTURANT), 2),
                     "chainons": dict(zip(("nb", "km", "ids"), chainons[i][0])) if i in chainons else {"nb": 0, "km": 0, "ids": []},
                     "accidents": [{"annee": a, "usagers": m, "nb": n, "tues_hospitalises": g} for a, m, n, g in accidents.get(i, [])]},
            "voirie_fictif": {"p1_km": p1, "p2_km": p2, "p3_km": p3, "lineaire_km": lin, "mention": FICTIF},
        })
    return {
        "titre": "Tableau de bord des quartiers de Montreuil",
        "mention": MENTION,
        "date_donnees": "Population 2023 (INSEE) ; accidents 2021-2025 (BAAC)",
        # dates lues dans la base (et non écrites dans la page) : elles suivent chaque mise à jour
        "dates": dict(zip(("telechargement_min", "telechargement_max", "calcul"), (_valeur(v) for v in cx.execute("""
            SELECT (SELECT min(date_telechargement) FROM ref.source WHERE date_telechargement IS NOT NULL),
                   (SELECT max(date_telechargement) FROM ref.source WHERE date_telechargement IS NOT NULL),
                   (SELECT max(fin)::date FROM qualite.journal_etl WHERE etape = 'analyses')""").fetchone()))),
        "licence": "Indicateurs calculés par le projet ; données d'entrée sous Licence Ouverte 2.0 et ODbL (voir couches/catalogue.json)",
        "classes": {
            "espaces_verts": ["1. 150 m ou moins", "2. 150 à 300 m", "3. 300 à 600 m", "4. plus de 600 m"],
            "sport": ["1. 250 m ou moins", "2. 250 à 500 m", "3. 500 à 800 m", "4. plus de 800 m"],
            "chaleur": {"-1": "Effet rafraîchissant", "1": "Faible", "2": "Moyen", "3": "Fort", "nd": "Non renseigné"},
        },
        "entites": entites,
    }


def ecrire_readme(catalogue: list[dict]) -> None:
    lignes = ["# Couches des pages web", "",
              "Fichiers GeoJSON (RFC 7946, EPSG:4326) servis par les cartes web, le tableau de bord et le récit. "
              "Générés par `scripts/05_rendus/02_export_web.py` à partir de la base PostGIS du projet. "
              "Le détail (sources, millésimes, empreintes) est dans `catalogue.json`.", "",
              f"**{MENTION}.** Les couches dont le nom contient `DONNEES_FICTIVES` sont simulées : **{FICTIF}**.", "",
              "| Fichier | Contenu | Objets | Licence | Attribution |", "|---|---|---:|---|---|"]
    for c in catalogue:
        lignes.append(f"| `{c['fichier']}` | {c['titre']} | {c['nb_objets']} | {c['licence']} | {c['attribution']} |")
    lignes += ["", "Les couches sous ODbL sont des bases de données dérivées d'OpenStreetMap : leur réutilisation impose "
               "la même licence et la mention « © les contributeurs d'OpenStreetMap »."]
    (SORTIE / "README.md").write_text("\n".join(lignes) + "\n", encoding="utf-8", newline="\n")


def executer() -> str:
    SORTIE.mkdir(parents=True, exist_ok=True)
    catalogue = []
    with connecter() as cx:
        for c in COUCHES:
            entree = exporter_couche(cx, c)
            catalogue.append(entree)
            print(f"{entree['nb_objets']:>6} objets {entree['octets'] / 1e6:6.2f} Mo  {entree['fichier']}")
        catalogue.append(entree_accidents(cx))
        tdb = donnees_tableau_de_bord(cx)
    (SORTIE / "catalogue.json").write_text(json.dumps({"mention": MENTION, "couches": catalogue}, ensure_ascii=False, indent=1),
                                           encoding="utf-8", newline="\n")
    ecrire_readme(catalogue)
    (DOCS / "tableau-de-bord").mkdir(exist_ok=True)
    (DOCS / "tableau-de-bord" / "donnees.json").write_text(json.dumps(tdb, ensure_ascii=False, separators=(",", ":")),
                                                         encoding="utf-8", newline="\n")
    total = sum(c["octets"] for c in catalogue if c["fichier"].startswith("couches/"))
    return f"{len(COUCHES)} couches web ({total / 1e6:.1f} Mo) et les données du tableau de bord"


if __name__ == "__main__":
    print(executer())
