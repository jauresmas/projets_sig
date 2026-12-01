"""Catalogue des contrôles qualité de la base sig_montreuil.

Chaque contrôle déclare :
  - son code (famille en 3 lettres + numéro), son libellé, sa famille, sa sévérité, la table visée ;
  - le taux d'anomalies toléré (seuil_pct) ;
  - une requête « total » (nombre d'objets contrôlés) ;
  - une requête « anomalies » qui renvoie (table_cible, id_objet, description, geom) — geom est un point
    Lambert-93 servant à cartographier le défaut (NULL si l'objet n'a pas de géométrie) ;
  - éventuellement une requête « indicateur » (texte lisible ajouté au rapport).

Familles : GEO géométrie, DBL doublons, TOP topologie, CPL complétude, COH cohérence entre jeux.
Les requêtes peuvent être des fonctions recevant la connexion (listes de tables construites à l'exécution).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Union

Requete = Union[str, Callable[..., str]]

SCHEMAS_METIER = ("ref", "voirie", "mobilite", "espaces_verts", "equipements", "socio")


@dataclass(frozen=True)
class Controle:
    code: str
    libelle: str
    famille: str
    severite: str
    table_cible: str
    description: str
    seuil_pct: float
    total: Requete
    anomalies: Requete
    indicateur: Requete | None = None


# ----------------------------------------------------------------------------- outils
def tables_geo(cx, schemas: tuple[str, ...]) -> list[tuple[str, str]]:
    """Tables géographiques des schémas ; en transit, seules les copies brutes chargées par etl.py (colonne fid_transit),
    pas les sorties du modèle QGIS (<source>__modele)."""
    return cx.execute(
        "SELECT g.f_table_schema, g.f_table_name FROM geometry_columns g "
        "WHERE g.f_table_schema = ANY(%s) AND g.f_geometry_column = 'geom' "
        "AND (g.f_table_schema <> 'transit' OR EXISTS (SELECT 1 FROM information_schema.columns c "
        "     WHERE c.table_schema = 'transit' AND c.table_name = g.f_table_name AND c.column_name = 'fid_transit')) "
        "ORDER BY 1, 2", (list(schemas),)).fetchall()


def cle_primaire(cx, schema: str, table: str) -> str:
    cols = [r[0] for r in cx.execute(
        "SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey) "
        "WHERE i.indrelid = %s::regclass AND i.indisprimary ORDER BY a.attnum", (f"{schema}.{table}",)).fetchall()]
    return " || '/' || ".join(f"{c}::text" for c in cols) if cols else "NULL::text"


def union(requetes: list[str]) -> str:
    return "\nUNION ALL\n".join(requetes) if requetes else "SELECT NULL::text, NULL::text, NULL::text, NULL::geometry WHERE false"


def somme(requetes: list[str]) -> str:
    return "SELECT " + (" + ".join(f"({r})" for r in requetes) if requetes else "0")


def point(expr: str = "geom") -> str:
    """Point représentatif d'une géométrie quelconque (point, milieu de ligne, point intérieur)."""
    return (f"CASE WHEN {expr} IS NULL OR ST_IsEmpty({expr}) THEN NULL "
            f"WHEN GeometryType({expr}) IN ('POINT') THEN {expr} "
            f"WHEN GeometryType({expr}) = 'LINESTRING' THEN ST_LineInterpolatePoint({expr}, 0.5) "
            f"ELSE ST_PointOnSurface({expr}) END")


# ----------------------------------------------------------------------------- GEO : géométries
def _geo_invalides(schemas):
    def total(cx):
        return somme([f"SELECT count(*) FROM {s}.{t} WHERE geom IS NOT NULL" for s, t in tables_geo(cx, schemas)])

    def anomalies(cx):
        req = []
        for s, t in tables_geo(cx, schemas):
            cle = "fid_transit::text" if s == "transit" else cle_primaire(cx, s, t)
            req.append(f"SELECT '{s}.{t}'::text, {cle}, 'Géométrie invalide : ' || ST_IsValidReason(geom), "
                       f"(ST_IsValidDetail(geom)).location FROM {s}.{t} WHERE geom IS NOT NULL AND NOT ST_IsValid(geom)")
        return union(req)
    return total, anomalies


def _geo_absentes():
    def total(cx):
        return somme([f"SELECT count(*) FROM transit.{t}" for _, t in tables_geo(cx, ("transit",))])

    def anomalies(cx):
        return union([f"SELECT 'transit.{t}'::text, fid_transit::text, 'Objet sans géométrie dans la source', NULL::geometry "
                      f"FROM transit.{t} WHERE geom IS NULL OR ST_IsEmpty(geom)" for _, t in tables_geo(cx, ("transit",))])
    return total, anomalies


_g1_total, _g1_anom = _geo_invalides(("transit",))
_g2_total, _g2_anom = _geo_invalides(SCHEMAS_METIER)
_g3_total, _g3_anom = _geo_absentes()

# ----------------------------------------------------------------------------- DBL : doublons
# Identifiants attendus uniques dans les données reçues (la clé de la source, pas celle de la base)
CLES_SOURCES = [
    ("ban_adresses", "id"), ("irve_base_nationale", "id_pdc_itinerance"), ("ign_bdtopo_troncon_route", "cleabs"),
    ("ign_bdtopo_batiment", "cleabs"), ("geovelo_amenagements_cyclables", "id_local"),
    ("dataes_equipements_sportifs", "equip_numero"), ("education_annuaire", "identifiant_de_l_etablissement"),
    ("idfm_arrets", "arrid"), ("ipr_espaces_verts_publics", "id_bev"), ("baac_accidents", "num_acc"),
    ("velib_stations", "stationcode"), ("osm_mobilier", "element || id"), ("osm_stationnement_velo", "element || id"),
    ("osm_arbres", "element || id"), ("montreuil_troncons_voie", "n_sq_tv"), ("apur_largeur_trottoir", "objectid"),
]
_d1_total = somme([f"SELECT count(*) FROM transit.{t}" for t, _ in CLES_SOURCES])
_d1_anom = union([
    f"SELECT 'transit.{t}'::text, fid_transit::text, format('Identifiant %s présent %s fois', k, n), {point()} "
    f"FROM (SELECT fid_transit, geom, ({c})::text AS k, count(*) OVER (PARTITION BY {c}) AS n, "
    f"row_number() OVER (PARTITION BY {c} ORDER BY fid_transit) AS r FROM transit.{t}) x WHERE n > 1 AND r > 1"
    for t, c in CLES_SOURCES])

# Doublons géométriques exacts dans une même table et une même source
TABLES_POINTS = [("voirie", "passage_pieton", "id"), ("voirie", "place_pmr", "id"), ("voirie", "mobilier_urbain", "osm_id"),
                 ("mobilite", "stationnement_velo", "id"), ("espaces_verts", "aire_jeux", "id"),
                 ("equipements", "centre_sante", "num_finess")]
_d3_total = somme([f"SELECT count(*) FROM {s}.{t}" for s, t, _ in TABLES_POINTS])
_d3_anom = union([
    f"SELECT '{s}.{t}'::text, {k}::text, format('Même position qu''un autre objet de la même source (%s)', premier), geom "
    f"FROM (SELECT {k}, geom, first_value({k}::text) OVER w AS premier, row_number() OVER w AS r "
    f"FROM {s}.{t} WINDOW w AS (PARTITION BY source, geom ORDER BY {k})) x WHERE r > 1"
    for s, t, k in TABLES_POINTS])

# ----------------------------------------------------------------------------- TOP : topologie
def _connexite(table_arcs: str, table_noeuds: str, filtre: str, cle_noeud: str) -> tuple[str, str, str]:
    arcs = (f"SELECT row_number() OVER ()::bigint AS id, noeud_debut AS source, noeud_fin AS target, "
            f"longueur_m::float AS cost, longueur_m::float AS reverse_cost FROM {table_arcs} WHERE {filtre}").replace("'", "''")
    cte = f"""WITH cc AS (SELECT component, node FROM pgr_connectedComponents('{arcs}')),
taille AS (SELECT component, count(*) AS n FROM cc GROUP BY component),
principale AS (SELECT component FROM taille ORDER BY n DESC LIMIT 1),
bord AS (SELECT DISTINCT cc.component FROM cc JOIN {table_noeuds} nd ON nd.{cle_noeud} = cc.node
         JOIN ref.emprise e ON e.code = 'montreuil_500m' WHERE ST_DWithin(nd.geom, ST_Boundary(e.geom), 25))"""
    total = f"{cte} SELECT count(*) FROM cc"
    anomalies = (f"{cte} SELECT '{table_noeuds}'::text, nd.{cle_noeud}::text, "
                 f"format('Nœud hors du réseau principal (composante isolée de %s nœuds)', t.n), nd.geom "
                 f"FROM cc JOIN taille t USING (component) JOIN {table_noeuds} nd ON nd.{cle_noeud} = cc.node "
                 f"WHERE cc.component NOT IN (SELECT component FROM principale) AND cc.component NOT IN (SELECT component FROM bord)")
    indicateur = (f"{cte} SELECT format('%s composantes connexes, dont %s touchant la limite d''emprise ; la principale "
                  f"regroupe %s %% des nœuds', (SELECT count(*) FROM taille), (SELECT count(*) FROM bord), "
                  f"(SELECT round(100.0 * max(n) / sum(n), 1) FROM taille))")
    return total, anomalies, indicateur


_t1 = _connexite("voirie.troncon_route", "voirie.troncon_route_noeud", "etat_objet = 'En service'", "id")
_t2 = _connexite("mobilite.reseau_pieton_arc", "mobilite.reseau_pieton_noeud", "true", "osm_id")

_t3_anom = """SELECT 'voirie.troncon_route_noeud'::text, n.id::text, 'Impasse (nœud de degré 1)', n.geom
FROM voirie.troncon_route_noeud n JOIN ref.emprise e ON e.code = 'montreuil_500m'
WHERE n.degre = 1 AND NOT ST_DWithin(n.geom, ST_Boundary(e.geom), 25)"""

_t4_anom = """SELECT 'voirie.troncon_route_noeud'::text, n.id::text,
       format('Extrémité libre à %s m du tronçon %s sans y être raccordée', round(ST_Distance(n.geom, t.geom)::numeric, 2), t.cleabs),
       n.geom
FROM voirie.troncon_route_noeud n
JOIN LATERAL (SELECT t.cleabs, t.geom FROM voirie.troncon_route t
              WHERE ST_DWithin(t.geom, n.geom, 1) AND n.id NOT IN (t.noeud_debut, t.noeud_fin)
              ORDER BY t.geom <-> n.geom LIMIT 1) t ON true
WHERE n.degre = 1"""

_t5_anom = """SELECT 'ref.quartier'::text, a.nom || ' / ' || b.nom,
       format('Recouvrement de %s m²', round(ST_Area(ST_Intersection(a.geom, b.geom))::numeric)),
       ST_PointOnSurface(ST_Intersection(a.geom, b.geom))
FROM ref.quartier a JOIN ref.quartier b ON a.id < b.id AND ST_Intersects(a.geom, b.geom)
WHERE ST_Area(ST_Intersection(a.geom, b.geom)) > 1"""

_t6_cte = """WITH c AS (SELECT geom FROM ref.commune WHERE code_insee = '93048'),
q AS (SELECT ST_Union(geom) AS geom FROM ref.quartier),
parties AS (SELECT 'Trou : surface communale hors quartier' AS nature, (ST_Dump(ST_Difference(c.geom, q.geom))).geom FROM c, q
            UNION ALL
            SELECT 'Débord : quartier hors limite communale', (ST_Dump(ST_Difference(q.geom, c.geom))).geom FROM c, q)"""

# ----------------------------------------------------------------------------- COH : cohérence entre jeux
SOURCES_VILLE = ("'montreuil_passages_pieton', 'montreuil_places_pmr', 'montreuil_arbres_voirie', 'montreuil_aires_jeux', "
                 "'montreuil_arceaux_velo', 'montreuil_velobox', 'montreuil_centres_sante', 'montreuil_troncons_voie'")
TABLES_VILLE = [("voirie", "passage_pieton", "id"), ("voirie", "place_pmr", "id"), ("voirie", "troncon_voie", "n_sq_tv"),
                ("espaces_verts", "arbre", "id"), ("espaces_verts", "aire_jeux", "id"),
                ("mobilite", "stationnement_velo", "id"), ("equipements", "centre_sante", "num_finess")]

DOMAINES_PASSAGES = [("potelet", "voirie.dom_potelet"), ("bande_podo", "voirie.dom_bande_podotactile"),
                     ("abaisse", "voirie.dom_abaissement"), ("bande_guid", "voirie.dom_bande_guidage"),
                     ("etat_peint", "voirie.dom_etat_marquage")]
_c7_conditions = " OR ".join(f"(p.{col} IS NOT NULL AND p.{col} NOT IN (SELECT code FROM {dom}))" for col, dom in DOMAINES_PASSAGES)
_c7_detail = ", ".join([f"CASE WHEN p.{col} IS NOT NULL AND p.{col} NOT IN (SELECT code FROM {dom}) THEN '{col} = « ' || p.{col} || ' »' END"
                        for col, dom in DOMAINES_PASSAGES]
                       + ["CASE WHEN p.norme_pmr IS NOT NULL AND p.norme_pmr NOT IN ('Oui', 'Non') THEN 'norme_pmr = « ' || p.norme_pmr || ' »' END"])

CONTROLES: list[Controle] = [
    # ---------------------------------------------------------------- GEO
    Controle("GEO_01", "Géométries invalides dans les données reçues", "GEO", "MINEUR", "transit.*",
             "Validité OGC (ST_IsValid) de chaque géométrie des couches reçues, avant transformation. Les géométries "
             "invalides sont corrigées par l'ETL (ST_MakeValid) ou restent en transit (MOS).", 1.0, _g1_total, _g1_anom),
    Controle("GEO_02", "Géométries invalides dans la base métier", "GEO", "BLOQUANT", "schémas métier",
             "Validité OGC de toutes les géométries des schémas ref, voirie, mobilite, espaces_verts, equipements et socio. "
             "Les contraintes CHECK (ST_IsValid) l'imposent : toute anomalie signale une contrainte manquante.", 0.0,
             _g2_total, _g2_anom),
    Controle("GEO_03", "Objets sans géométrie dans les données reçues", "GEO", "MINEUR", "transit.*",
             "Enregistrements dont la géométrie est nulle ou vide : ils ne peuvent pas être chargés dans la base métier "
             "(géométrie obligatoire) et sont écartés par l'ETL avec un avertissement.", 1.0, _g3_total, _g3_anom),
    Controle("GEO_04", "Tronçons routiers de moins de 1 m", "GEO", "INFO", "voirie.troncon_route",
             "Micro-tronçons BD TOPO (longueur < 1 m) : souvent des artefacts de découpage, à signaler au producteur.", 0.0,
             "SELECT count(*) FROM voirie.troncon_route",
             f"SELECT 'voirie.troncon_route'::text, cleabs, format('Longueur %s m', round(longueur_m, 2)), {point()} "
             "FROM voirie.troncon_route WHERE longueur_m < 1"),
    # ---------------------------------------------------------------- DBL
    Controle("DBL_01", "Identifiants en double dans les données reçues", "DBL", "MAJEUR", "transit.*",
             "Unicité de l'identifiant du producteur (BAN, IRVE, BD TOPO, Géovélo, Data ES, annuaire, IDFM, IPR, BAAC, "
             "Vélib', OSM, Ville). Les doublons sont résolus par l'ETL (version la plus récente ou première occurrence).",
             0.1, _d1_total, _d1_anom),
    Controle("DBL_02", "Arbres de voirie de la Ville superposés", "DBL", "INFO", "espaces_verts.arbre",
             "Plusieurs enregistrements au même point. Le jeu de la Ville localise les arbres à l'adresse : plusieurs "
             "essences peuvent partager un point. Signalé pour vérification terrain, sans suppression automatique.", 0.0,
             "SELECT count(*) FROM espaces_verts.arbre WHERE source = 'montreuil_arbres_voirie'",
             "SELECT 'espaces_verts.arbre'::text, id::text, format('Même point que l''arbre %s (%s)', premier, coalesce(essence, 'essence inconnue')), geom "
             "FROM (SELECT id, essence, geom, first_value(id) OVER w AS premier, row_number() OVER w AS r FROM espaces_verts.arbre "
             "WHERE source = 'montreuil_arbres_voirie' WINDOW w AS (PARTITION BY geom ORDER BY id)) x WHERE r > 1"),
    Controle("DBL_03", "Doublons géométriques (mobilier, stationnement, passages, PMR)", "DBL", "MINEUR",
             "voirie, mobilite, espaces_verts, equipements",
             "Deux objets d'une même source à la même position exacte dans les couches ponctuelles : passages piétons, "
             "places PMR, mobilier urbain, stationnement vélo, aires de jeux, centres de santé.", 1.0, _d3_total, _d3_anom),
    # ---------------------------------------------------------------- TOP
    Controle("TOP_01", "Connexité du réseau routier (BD TOPO)", "TOP", "MINEUR", "voirie.troncon_route",
             "Composantes connexes du graphe des tronçons en service (pgr_connectedComponents). Les composantes qui touchent "
             "la limite de l'emprise sont un effet de découpage et ne sont pas comptées comme anomalies.", 2.0,
             _t1[0], _t1[1], _t1[2]),
    Controle("TOP_02", "Connexité du réseau piéton (OSM)", "TOP", "MAJEUR", "mobilite.reseau_pieton_arc",
             "Composantes connexes du graphe piéton utilisé pour les calculs d'accessibilité (300 m à pied) : un réseau "
             "fragmenté fausserait les distances.", 1.0, _t2[0], _t2[1], _t2[2]),
    Controle("TOP_03", "Impasses du réseau routier", "TOP", "INFO", "voirie.troncon_route_noeud",
             "Nœuds de degré 1 à plus de 25 m de la limite d'emprise : impasses réelles ou raccordements manquants.", 0.0,
             "SELECT count(*) FROM voirie.troncon_route_noeud", _t3_anom),
    Controle("TOP_04", "Extrémités non raccordées à moins de 1 m", "TOP", "MINEUR", "voirie.troncon_route",
             "Extrémité libre située à moins de 1 m d'un autre tronçon sans le toucher (« undershoot ») : raccordement "
             "probablement manquant dans le graphe.", 0.5,
             "SELECT count(*) FROM voirie.troncon_route_noeud WHERE degre = 1", _t4_anom),
    Controle("TOP_05", "Recouvrements entre quartiers", "TOP", "MINEUR", "ref.quartier",
             "Les 14 quartiers doivent former une partition de la commune : aucune surface partagée entre deux quartiers "
             "(tolérance 1 m²).", 0.0,
             "SELECT count(*) FROM ref.quartier a JOIN ref.quartier b ON a.id < b.id AND ST_Intersects(a.geom, b.geom)", _t5_anom),
    Controle("TOP_06", "Écart entre les quartiers et la limite communale", "TOP", "INFO", "ref.quartier / ref.commune",
             "Différence entre l'union des quartiers (Ville) et la commune (IGN Admin Express) : trous et débords de plus "
             "de 500 m², dus à des référentiels de précision différente.", 0.0,
             f"{_t6_cte} SELECT count(*) FROM parties",
             f"{_t6_cte} SELECT 'ref.quartier'::text, NULL::text, format('%s (%s m²)', nature, round(ST_Area(geom)::numeric)), "
             "ST_PointOnSurface(geom) FROM parties WHERE ST_Area(geom) > 500",
             f"{_t6_cte} SELECT format('trous : %s ha ; débords : %s ha', "
             "round(coalesce(sum(ST_Area(geom)) FILTER (WHERE nature LIKE 'Trou%'), 0)::numeric / 10000, 2), "
             "round(coalesce(sum(ST_Area(geom)) FILTER (WHERE nature LIKE 'Débord%'), 0)::numeric / 10000, 2)) FROM parties"),
    # ---------------------------------------------------------------- CPL
    Controle("CPL_01", "Tronçons de voie de la Ville sans nom de voie", "CPL", "MINEUR", "voirie.troncon_voie",
             "Le nom est repris du tronçon BD TOPO nommé le plus proche (moins de 5 m du milieu du tronçon). Un tronçon sans "
             "nom ne peut pas être restitué par rue dans le tableau de bord patrimoine.", 5.0,
             "SELECT count(*) FROM voirie.troncon_voie",
             f"SELECT 'voirie.troncon_voie'::text, n_sq_tv::text, format('Aucun tronçon BD TOPO nommé à moins de 5 m (%s, %s m)', "
             f"hierarchie_voie, round(longueur_m)), {point()} FROM voirie.troncon_voie WHERE nom_voie IS NULL"),
    Controle("CPL_02", "Passages piétons : accessibilité non renseignée", "CPL", "MINEUR", "voirie.passage_pieton",
             "Au moins un attribut d'accessibilité vide (potelet, bande podotactile, conformité PMR, abaissement, bande de "
             "guidage, état du marquage) : diagnostic PMR incomplet.", 5.0,
             "SELECT count(*) FROM voirie.passage_pieton",
             "SELECT 'voirie.passage_pieton'::text, id::text, 'Attributs vides : ' || concat_ws(', ', "
             "CASE WHEN potelet IS NULL THEN 'potelet' END, CASE WHEN bande_podotactile IS NULL THEN 'bande podotactile' END, "
             "CASE WHEN conforme_pmr IS NULL THEN 'conformité PMR' END, CASE WHEN abaissement IS NULL THEN 'abaissement' END, "
             "CASE WHEN bande_guidage IS NULL THEN 'bande de guidage' END, CASE WHEN etat_marquage IS NULL THEN 'état du marquage' END), geom "
             "FROM voirie.passage_pieton WHERE num_nulls(potelet, bande_podotactile, conforme_pmr, abaissement, bande_guidage, etat_marquage) > 0"),
    Controle("CPL_03", "Stationnement vélo : capacité non renseignée", "CPL", "INFO", "mobilite.stationnement_velo",
             "Nombre de places absent (fréquent dans OSM, non publié pour les Vélobox) : l'offre en places est sous-estimée.",
             0.0, "SELECT count(*) FROM mobilite.stationnement_velo",
             "SELECT 'mobilite.stationnement_velo'::text, id::text, format('Capacité inconnue (%s, %s)', type_stationnement, source), geom "
             "FROM mobilite.stationnement_velo WHERE nb_places IS NULL"),
    Controle("CPL_04", "Arbres : essence non renseignée", "CPL", "MINEUR", "espaces_verts.arbre",
             "Essence (nom scientifique) absente : l'arbre ne peut pas être qualifié (allergénicité, ombrage, résilience).", 10.0,
             "SELECT count(*) FROM espaces_verts.arbre",
             "SELECT 'espaces_verts.arbre'::text, id::text, format('Essence inconnue (%s)', source), geom "
             "FROM espaces_verts.arbre WHERE essence IS NULL"),
    Controle("CPL_05", "IRIS de l'emprise sans données de population", "CPL", "MAJEUR", "socio.population_iris",
             "Chaque IRIS intersectant l'emprise d'étude doit avoir sa population 2023, base des indicateurs par habitant.", 0.0,
             "SELECT count(*) FROM ref.iris i JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(i.geom, e.geom)",
             "SELECT 'ref.iris'::text, i.code_iris::text, 'IRIS sans ligne dans socio.population_iris', ST_PointOnSurface(i.geom) "
             "FROM ref.iris i JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(i.geom, e.geom) "
             "WHERE NOT EXISTS (SELECT 1 FROM socio.population_iris p WHERE p.code_iris = i.code_iris)"),
    # ---------------------------------------------------------------- COH
    Controle("COH_01", "Adresses BAN sans tronçon BD TOPO de la même voie", "COH", "MINEUR", "ref.adresse / voirie.troncon_route",
             "Pour chaque adresse de Montreuil, un tronçon BD TOPO portant le même identifiant de voie BAN doit exister à moins "
             "de 50 m. Sinon : voie privée, lieu-dit, adresse mal positionnée ou décalage de millésime.", 2.0,
             "SELECT count(*) FROM ref.adresse WHERE code_insee = '93048' AND id_voie IS NOT NULL",
             "SELECT 'ref.adresse'::text, a.id_ban, format('%s %s%s : aucun tronçon de la voie %s à moins de 50 m', a.numero, "
             "coalesce(a.suffixe || ' ', ''), a.nom_voie, a.id_voie), a.geom FROM ref.adresse a "
             "WHERE a.code_insee = '93048' AND a.id_voie IS NOT NULL AND NOT EXISTS (SELECT 1 FROM voirie.troncon_route t "
             "WHERE ST_DWithin(t.geom, a.geom, 50) AND a.id_voie IN (t.id_voie_ban_gauche, t.id_voie_ban_droite))"),
    Controle("COH_02", "Libellés de voie BAN / BD TOPO divergents", "COH", "MINEUR", "ref.adresse / voirie.troncon_route",
             "Pour un même identifiant de voie, le libellé BAN et le libellé porté par la BD TOPO sont comparés après "
             "normalisation (majuscules, accents, abréviations : ref.normaliser_nom_voie).", 1.0,
             "SELECT count(DISTINCT a.id_voie) FROM ref.adresse a WHERE a.code_insee = '93048' AND EXISTS (SELECT 1 FROM "
             "voirie.troncon_route t WHERE a.id_voie IN (t.id_voie_ban_gauche, t.id_voie_ban_droite))",
             """WITH ban AS (SELECT id_voie, min(nom_voie) AS nom, ST_PointOnSurface(ST_Collect(geom)) AS geom
                FROM ref.adresse WHERE code_insee = '93048' AND id_voie IS NOT NULL GROUP BY id_voie),
             bdt AS (SELECT DISTINCT id, nom FROM (SELECT id_voie_ban_gauche AS id, nom_voie_gauche AS nom FROM voirie.troncon_route
                     UNION ALL SELECT id_voie_ban_droite, nom_voie_droite FROM voirie.troncon_route) x WHERE id IS NOT NULL AND nom IS NOT NULL)
             SELECT 'ref.adresse'::text, ban.id_voie, format('BAN « %s » / BD TOPO « %s »', ban.nom, bdt.nom), ban.geom
             FROM ban JOIN bdt ON bdt.id = ban.id_voie
             WHERE ref.normaliser_nom_voie(ban.nom) <> ref.normaliser_nom_voie(bdt.nom)"""),
    Controle("COH_03", "Stationnement payant : tronçon BD TOPO introuvable", "COH", "MAJEUR", "voirie.stationnement_payant",
             "Le jeu de la Ville référence le tronçon BD TOPO porteur (cleabs). Un identifiant absent de la BD TOPO actuelle "
             "révèle un tronçon modifié depuis la saisie : la jointure par identifiant n'est plus fiable.", 2.0,
             "SELECT count(*) FROM voirie.stationnement_payant",
             f"SELECT 'voirie.stationnement_payant'::text, s.id::text, format('Tronçon %s absent de la BD TOPO (%s)', s.cleabs_troncon, s.nom_voie), "
             f"{point('s.geom')} FROM voirie.stationnement_payant s "
             "WHERE NOT EXISTS (SELECT 1 FROM voirie.troncon_route t WHERE t.cleabs = s.cleabs_troncon)"),
    Controle("COH_04", "Stationnement payant : nom de voie différent de la BD TOPO", "COH", "MINEUR", "voirie.stationnement_payant",
             "Libellé abrégé de la Ville (ex. « R COLMET LEPINAY ») comparé au libellé BAN du tronçon BD TOPO référencé, avec "
             "une clé tolérante (ref.cle_nom_voie : normalisation, sans articles). Seuls les tronçons BD TOPO nommés sont comparés.",
             5.0,
             "SELECT count(*) FROM voirie.stationnement_payant s JOIN voirie.troncon_route t ON t.cleabs = s.cleabs_troncon "
             "WHERE coalesce(t.nom_voie_gauche, t.nom_voie_droite) IS NOT NULL",
             f"SELECT 'voirie.stationnement_payant'::text, s.id::text, format('Ville « %s » / BD TOPO « %s »', s.nom_voie, "
             f"coalesce(t.nom_voie_gauche, t.nom_voie_droite)), {point('s.geom')} "
             "FROM voirie.stationnement_payant s JOIN voirie.troncon_route t ON t.cleabs = s.cleabs_troncon "
             "WHERE coalesce(t.nom_voie_gauche, t.nom_voie_droite) IS NOT NULL "
             "AND ref.cle_nom_voie(s.nom_voie) NOT IN (coalesce(ref.cle_nom_voie(t.nom_voie_gauche), ''), "
             "coalesce(ref.cle_nom_voie(t.nom_voie_droite), ''))"),
    Controle("COH_05", "Accidents : commune déclarée différente de la localisation", "COH", "MINEUR", "mobilite.accident",
             "La commune saisie dans le BAAC est comparée à la commune (ou à l'arrondissement) contenant le point géolocalisé.",
             2.0, "SELECT count(*) FROM mobilite.accident",
             "SELECT 'mobilite.accident'::text, a.num_acc, format('Déclaré %s, localisé %s', a.code_insee, coalesce(c.code_insee, 'hors communes')), a.geom "
             "FROM mobilite.accident a LEFT JOIN LATERAL (SELECT code_insee FROM ref.commune c WHERE ST_Intersects(c.geom, a.geom) "
             "ORDER BY est_arrondissement DESC LIMIT 1) c ON true WHERE c.code_insee IS DISTINCT FROM a.code_insee"),
    Controle("COH_06", "Données de la Ville localisées hors des quartiers", "COH", "MINEUR", "données Ville",
             "Les jeux de la Ville (passages piétons, places PMR, typologie de voirie, arbres, aires de jeux, stationnement vélo, "
             "centres de santé) doivent tomber dans l'un des 14 quartiers de Montreuil.", 1.0,
             somme([f"SELECT count(*) FROM {s}.{t} WHERE source IN ({SOURCES_VILLE})" for s, t, _ in TABLES_VILLE]),
             union([f"SELECT '{s}.{t}'::text, {k}::text, format('Hors quartier (%s)', source), {point()} FROM {s}.{t} "
                    f"WHERE source IN ({SOURCES_VILLE}) AND id_quartier IS NULL" for s, t, k in TABLES_VILLE])),
    Controle("COH_07", "Valeurs hors domaine dans l'inventaire des passages piétons", "COH", "MINEUR",
             "transit.montreuil_passages_pieton",
             "Valeurs reçues absentes des domaines de valeurs (ex. « - ») : remplacées par NULL à l'import, comme un domaine "
             "de géodatabase refuse une valeur non codée.", 2.0,
             "SELECT count(*) FROM transit.montreuil_passages_pieton",
             f"SELECT 'transit.montreuil_passages_pieton'::text, p.fid_transit::text, 'Hors domaine : ' || concat_ws(', ', {_c7_detail}), p.geom "
             f"FROM transit.montreuil_passages_pieton p WHERE {_c7_conditions} "
             "OR (p.norme_pmr IS NOT NULL AND p.norme_pmr NOT IN ('Oui', 'Non'))"),
]
