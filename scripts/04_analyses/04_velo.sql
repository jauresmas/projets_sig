-- =====================================================================================
-- Phase 4 — 04 Cas d'usage 2 : vélo (continuité, discontinuités, desserte, accidentologie)
-- cibles : mobilite.ana_continuite_cyclable, mobilite.ana_discontinuite_cyclable, mobilite.ana_desserte_pole,
-- cibles : mobilite.ana_accident_mode_actif, mobilite.ana_zone_accumulation, mobilite.ana_accident_quartier
--
-- Réseau structurant = pistes, bandes, couloirs bus-vélo, voies vertes, vélorues, aménagements mixtes (BNAC Geovelo,
-- ODbL). Les doubles sens cyclables, zones de rencontre et aires piétonnes forment le réseau « apaisé ».
-- Continuité : deux aménagements structurants appartiennent au même réseau s'ils se touchent (tolérance 1 m).
-- Discontinuité : deux réseaux distincts séparés de 5 à 200 m à vol d'oiseau ; le chaînon manquant est tracé sur
-- le réseau routier BD TOPO (plus court chemin pgRouting) et conservé s'il mesure 300 m au plus.
-- Accidentologie : accidents corporels 2021-2025 (BAAC) localisés à Montreuil impliquant un piéton ou un vélo.
-- Zones d'accumulation : au moins 3 accidents à moins de 50 m les uns des autres (ST_ClusterDBSCAN).
-- Projet personnel – démonstration.
-- =====================================================================================

CREATE TEMP TABLE structurant ON COMMIT DROP AS
SELECT c.id_local, c.categorie, c.longueur_m, c.geom
FROM mobilite.amenagement_cyclable c JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(e.geom, c.geom)
WHERE c.categorie IN ('PISTE', 'BANDE', 'BUS_VELO', 'VOIE_VERTE', 'VELORUE', 'MIXTE');
CREATE INDEX ON structurant USING gist (geom);

-- ------------------------------------------------------------------ continuité
DROP TABLE IF EXISTS mobilite.ana_continuite_cyclable CASCADE;
CREATE TABLE mobilite.ana_continuite_cyclable AS
WITH c AS (
  SELECT s.*, ST_ClusterDBSCAN(s.geom, eps := 1, minpoints := 1) OVER () AS composante FROM structurant s
)
SELECT c.id_local, c.categorie, c.longueur_m, c.composante,
       round((sum(c.longueur_m) OVER (PARTITION BY c.composante) / 1000)::numeric, 3) AS longueur_composante_km,
       ST_Intersects(m.geom, c.geom) AS a_montreuil,
       c.geom::geometry(LineString, 2154) AS geom
FROM c JOIN ref.commune m ON m.code_insee = '93048';
-- rang des réseaux par longueur (1 = le plus long)
CREATE TEMP TABLE rang ON COMMIT DROP AS
SELECT composante, dense_rank() OVER (ORDER BY longueur_composante_km DESC, composante) AS rang
FROM (SELECT DISTINCT composante, longueur_composante_km FROM mobilite.ana_continuite_cyclable) x;
ALTER TABLE mobilite.ana_continuite_cyclable ADD COLUMN rang_composante int;
UPDATE mobilite.ana_continuite_cyclable a SET rang_composante = r.rang FROM rang r WHERE r.composante = a.composante;
ALTER TABLE mobilite.ana_continuite_cyclable ADD CONSTRAINT ana_continuite_cyclable_pk PRIMARY KEY (id_local);
CREATE INDEX ana_continuite_cyclable_geom_gix ON mobilite.ana_continuite_cyclable USING gist (geom);
COMMENT ON TABLE mobilite.ana_continuite_cyclable IS
  'Analyse (Phase 4, cas 2) – aménagements cyclables structurants de l''emprise et réseau connexe auquel ils appartiennent. '
  'Source : BNAC Geovelo (© les contributeurs d''OpenStreetMap, ODbL).';
COMMENT ON COLUMN mobilite.ana_continuite_cyclable.id_local IS 'Identifiant BNAC du tronçon aménagé';
COMMENT ON COLUMN mobilite.ana_continuite_cyclable.categorie IS 'Catégorie la plus protectrice (mobilite.dom_categorie_cyclable)';
COMMENT ON COLUMN mobilite.ana_continuite_cyclable.longueur_m IS 'Longueur du tronçon, m';
COMMENT ON COLUMN mobilite.ana_continuite_cyclable.composante IS 'Identifiant du réseau connexe (tronçons qui se touchent à 1 m près)';
COMMENT ON COLUMN mobilite.ana_continuite_cyclable.longueur_composante_km IS 'Longueur totale du réseau connexe, km';
COMMENT ON COLUMN mobilite.ana_continuite_cyclable.rang_composante IS 'Rang du réseau connexe par longueur (1 = le plus long)';
COMMENT ON COLUMN mobilite.ana_continuite_cyclable.a_montreuil IS 'Vrai si le tronçon touche le territoire de Montreuil';
COMMENT ON COLUMN mobilite.ana_continuite_cyclable.geom IS 'Géométrie (Lambert-93)';

-- ------------------------------------------------------------------ discontinuités : chaînons manquants
CREATE TEMP TABLE composante ON COMMIT DROP AS
SELECT composante, max(longueur_composante_km) AS km, bool_or(a_montreuil) AS a_montreuil, ST_Collect(geom) AS geom
FROM mobilite.ana_continuite_cyclable GROUP BY composante;

CREATE TEMP TABLE paire ON COMMIT DROP AS
SELECT a.composante AS comp_a, b.composante AS comp_b, a.km AS km_a, b.km AS km_b,
       ST_Distance(a.geom, b.geom) AS ecart_m,
       ST_ClosestPoint(a.geom, b.geom) AS pa, ST_ClosestPoint(b.geom, a.geom) AS pb
FROM composante a JOIN composante b ON a.composante < b.composante AND ST_DWithin(a.geom, b.geom, 200)
WHERE (a.a_montreuil OR b.a_montreuil) AND ST_Distance(a.geom, b.geom) >= 5;

-- graphe routier BD TOPO (hors autoroutes, bretelles et souterrains) avec identifiant entier
CREATE TEMP TABLE route ON COMMIT DROP AS
SELECT row_number() OVER (ORDER BY cleabs) AS id, noeud_debut AS source, noeud_fin AS target, longueur_m::float AS cost, geom
FROM voirie.troncon_route
WHERE nature NOT IN ('Type autoroutier', 'Bretelle') AND position_sol >= 0 AND noeud_debut IS NOT NULL AND noeud_fin IS NOT NULL;
CREATE INDEX ON route USING gist (geom);

CREATE TEMP TABLE paire_noeud ON COMMIT DROP AS
SELECT p.*, na.id AS noeud_a, nb.id AS noeud_b, ST_Distance(na.geom, p.pa) + ST_Distance(nb.geom, p.pb) AS accroche_m
FROM paire p
CROSS JOIN LATERAL (SELECT n.id, n.geom FROM voirie.troncon_route_noeud n ORDER BY n.geom <-> p.pa LIMIT 1) na
CROSS JOIN LATERAL (SELECT n.id, n.geom FROM voirie.troncon_route_noeud n ORDER BY n.geom <-> p.pb LIMIT 1) nb;

CREATE TEMP TABLE chemin ON COMMIT DROP AS
SELECT d.start_vid AS noeud_a, d.end_vid AS noeud_b, sum(r.cost) AS longueur_m, ST_LineMerge(ST_Collect(r.geom)) AS geom
FROM pgr_dijkstra('SELECT id, source, target, cost, cost AS reverse_cost FROM route',
                  'SELECT DISTINCT noeud_a AS source, noeud_b AS target FROM paire_noeud WHERE noeud_a <> noeud_b',
                  directed := false) d
JOIN route r ON r.id = d.edge
GROUP BY d.start_vid, d.end_vid;

DROP TABLE IF EXISTS mobilite.ana_discontinuite_cyclable CASCADE;
CREATE TABLE mobilite.ana_discontinuite_cyclable AS
SELECT row_number() OVER (ORDER BY least(p.km_a, p.km_b) / greatest(coalesce(c.longueur_m, p.ecart_m), 1) DESC)::int AS id,
       p.comp_a, p.comp_b, round(p.ecart_m::numeric, 1) AS ecart_m,
       round(coalesce(c.longueur_m, p.ecart_m)::numeric, 1) AS longueur_chainon_m,
       CASE WHEN coalesce(c.longueur_m, p.ecart_m) < 30 THEN 'Coupure en carrefour (moins de 30 m)'
            ELSE 'Liaison à créer (30 à 300 m)' END AS type_chainon,
       round(least(p.km_a, p.km_b), 3) AS km_raccordes,
       round((least(p.km_a, p.km_b) * 1000 / greatest(coalesce(c.longueur_m, p.ecart_m), 1))::numeric, 1) AS gain_par_metre,
       (SELECT coalesce(r.nom_voie_gauche, r.nom_voie_droite, r.nom_collaboratif) FROM voirie.troncon_route r
         ORDER BY r.geom <-> ST_LineInterpolatePoint(ST_MakeLine(p.pa, p.pb), 0.5) LIMIT 1) AS voie,
       ref.quartier_de(ST_LineInterpolatePoint(ST_MakeLine(p.pa, p.pb), 0.5)) AS id_quartier,
       c.geom IS NOT NULL AS trace_sur_reseau,
       coalesce(c.geom, ST_MakeLine(p.pa, p.pb))::geometry(Geometry, 2154) AS geom
FROM paire_noeud p LEFT JOIN chemin c ON c.noeud_a = p.noeud_a AND c.noeud_b = p.noeud_b
WHERE coalesce(c.longueur_m, p.ecart_m) <= 300;
ALTER TABLE mobilite.ana_discontinuite_cyclable ADD CONSTRAINT ana_discontinuite_cyclable_pk PRIMARY KEY (id);
CREATE INDEX ana_discontinuite_cyclable_geom_gix ON mobilite.ana_discontinuite_cyclable USING gist (geom);
COMMENT ON TABLE mobilite.ana_discontinuite_cyclable IS
  'Analyse (Phase 4, cas 2) – chaînons manquants entre deux réseaux cyclables structurants distincts (écart de 5 à 200 m, '
  'tracé de 300 m au plus sur le réseau routier BD TOPO). Classés par gain : km de réseau raccordé par mètre à aménager.';
COMMENT ON COLUMN mobilite.ana_discontinuite_cyclable.id IS 'Rang du chaînon (1 = meilleur gain)';
COMMENT ON COLUMN mobilite.ana_discontinuite_cyclable.comp_a IS 'Premier réseau connexe (ana_continuite_cyclable.composante)';
COMMENT ON COLUMN mobilite.ana_discontinuite_cyclable.comp_b IS 'Second réseau connexe';
COMMENT ON COLUMN mobilite.ana_discontinuite_cyclable.ecart_m IS 'Écart à vol d''oiseau entre les deux réseaux, m';
COMMENT ON COLUMN mobilite.ana_discontinuite_cyclable.longueur_chainon_m IS 'Longueur du chaînon à aménager le long des voies, m';
COMMENT ON COLUMN mobilite.ana_discontinuite_cyclable.type_chainon IS 'Coupure en carrefour (moins de 30 m : l''aménagement s''interrompt au croisement) ou liaison à créer (30 à 300 m)';
COMMENT ON COLUMN mobilite.ana_discontinuite_cyclable.km_raccordes IS 'Longueur du plus petit des deux réseaux, km (linéaire gagné en continuité)';
COMMENT ON COLUMN mobilite.ana_discontinuite_cyclable.gain_par_metre IS 'Mètres de réseau raccordés par mètre de chaînon';
COMMENT ON COLUMN mobilite.ana_discontinuite_cyclable.voie IS 'Voie BD TOPO la plus proche du milieu du chaînon';
COMMENT ON COLUMN mobilite.ana_discontinuite_cyclable.id_quartier IS 'Quartier du milieu du chaînon (NULL hors Montreuil)';
COMMENT ON COLUMN mobilite.ana_discontinuite_cyclable.trace_sur_reseau IS 'Vrai si le chaînon suit le réseau routier ; faux = segment direct (nœuds confondus)';
COMMENT ON COLUMN mobilite.ana_discontinuite_cyclable.geom IS 'Tracé du chaînon (Lambert-93)';

-- ------------------------------------------------------------------ desserte des gares et des établissements scolaires
CREATE TEMP TABLE stationnement ON COMMIT DROP AS  -- OSM, plus les points Ville sans point OSM à 15 m (doublons probables)
SELECT s.id, coalesce(s.nb_places, 0) AS places, s.geom FROM mobilite.stationnement_velo s WHERE s.source LIKE 'osm%'
UNION ALL
SELECT s.id, coalesce(s.nb_places, 0), s.geom FROM mobilite.stationnement_velo s
WHERE s.source LIKE 'montreuil%' AND NOT EXISTS (
  SELECT 1 FROM mobilite.stationnement_velo o WHERE o.source LIKE 'osm%' AND ST_DWithin(o.geom, s.geom, 15));
CREATE INDEX ON stationnement USING gist (geom);

DROP TABLE IF EXISTS mobilite.ana_desserte_pole CASCADE;
CREATE TABLE mobilite.ana_desserte_pole AS
WITH pole AS (
  SELECT 'Gare'::text AS type_pole, 'gare:' || nom AS id_pole, nom, string_agg(DISTINCT ligne, ', ' ORDER BY ligne) AS detail,
         ST_Centroid(ST_Collect(geom)) AS geom, 150 AS rayon_m, 20 AS seuil_places
  FROM mobilite.gare GROUP BY nom
  UNION ALL
  SELECT CASE type_etablissement WHEN 'Ecole' THEN 'École' ELSE type_etablissement END, 'uai:' || uai, nom, secteur, geom, 100, 10
  FROM equipements.etablissement_scolaire
  WHERE code_insee = '93048' AND type_etablissement IN ('Ecole', 'Collège', 'Lycée')
),
mesure AS (
  SELECT p.*,
    (SELECT round(ST_Distance(s.geom, p.geom)::numeric) FROM structurant s ORDER BY s.geom <-> p.geom LIMIT 1) AS dist_structurant_m,
    (SELECT round(ST_Distance(c.geom, p.geom)::numeric) FROM mobilite.amenagement_cyclable c ORDER BY c.geom <-> p.geom LIMIT 1) AS dist_amenagement_m,
    (SELECT coalesce(sum(st.places), 0) FROM stationnement st WHERE ST_DWithin(st.geom, p.geom, p.rayon_m))::int AS places_velo,
    (SELECT count(*) FROM stationnement st WHERE ST_DWithin(st.geom, p.geom, p.rayon_m))::int AS points_stationnement,
    (SELECT count(*) FROM mobilite.station_velib v WHERE ST_DWithin(v.geom, p.geom, 300))::int AS stations_velib_300m
  FROM pole p
)
SELECT m.type_pole, m.id_pole, m.nom, m.detail, m.rayon_m, m.dist_structurant_m, m.dist_amenagement_m,
       m.places_velo, m.points_stationnement, m.stations_velib_300m,
       CASE (m.dist_structurant_m <= 100)::int + (m.places_velo >= m.seuil_places)::int
         WHEN 2 THEN 'Bonne' WHEN 1 THEN 'Partielle' ELSE 'Insuffisante' END AS desserte,
       ref.quartier_de(m.geom) AS id_quartier,
       m.geom::geometry(Point, 2154) AS geom
FROM mesure m;
ALTER TABLE mobilite.ana_desserte_pole ADD CONSTRAINT ana_desserte_pole_pk PRIMARY KEY (id_pole);
CREATE INDEX ana_desserte_pole_geom_gix ON mobilite.ana_desserte_pole USING gist (geom);
COMMENT ON TABLE mobilite.ana_desserte_pole IS
  'Analyse (Phase 4, cas 2) – desserte cyclable des gares de l''emprise et des écoles, collèges et lycées de Montreuil. '
  'Bonne = aménagement structurant à 100 m au plus ET stationnement suffisant (20 places à 150 m pour une gare, 10 places à 100 m '
  'pour un établissement) ; Partielle = un des deux ; Insuffisante = aucun. Distances à vol d''oiseau.';
COMMENT ON COLUMN mobilite.ana_desserte_pole.type_pole IS 'Gare, École, Collège ou Lycée';
COMMENT ON COLUMN mobilite.ana_desserte_pole.id_pole IS 'Identifiant : gare:<nom> ou uai:<UAI>';
COMMENT ON COLUMN mobilite.ana_desserte_pole.nom IS 'Nom de la gare ou de l''établissement';
COMMENT ON COLUMN mobilite.ana_desserte_pole.detail IS 'Lignes desservies (gare) ou secteur public / privé (établissement)';
COMMENT ON COLUMN mobilite.ana_desserte_pole.rayon_m IS 'Rayon de recherche du stationnement vélo, m';
COMMENT ON COLUMN mobilite.ana_desserte_pole.dist_structurant_m IS 'Distance à l''aménagement cyclable structurant le plus proche, m';
COMMENT ON COLUMN mobilite.ana_desserte_pole.dist_amenagement_m IS 'Distance à l''aménagement cyclable le plus proche, toutes catégories, m';
COMMENT ON COLUMN mobilite.ana_desserte_pole.places_velo IS 'Places de stationnement vélo dans le rayon (OSM + Ville dédoublonnés ; places inconnues comptées 0)';
COMMENT ON COLUMN mobilite.ana_desserte_pole.points_stationnement IS 'Points de stationnement vélo dans le rayon';
COMMENT ON COLUMN mobilite.ana_desserte_pole.stations_velib_300m IS 'Stations Vélib'' à moins de 300 m';
COMMENT ON COLUMN mobilite.ana_desserte_pole.desserte IS 'Bonne, Partielle ou Insuffisante (règle dans le commentaire de table)';
COMMENT ON COLUMN mobilite.ana_desserte_pole.id_quartier IS 'Quartier (NULL hors Montreuil)';
COMMENT ON COLUMN mobilite.ana_desserte_pole.geom IS 'Position (centroïde des quais pour une gare), Lambert-93';

-- ------------------------------------------------------------------ accidentologie piétons et cyclistes
DROP TABLE IF EXISTS mobilite.ana_accident_mode_actif CASCADE;
CREATE TABLE mobilite.ana_accident_mode_actif AS
WITH victime AS (
  SELECT u.num_acc,
    count(*) FILTER (WHERE u.categorie_usager = '3') AS pietons,
    count(*) FILTER (WHERE u.categorie_usager = '3' AND u.gravite = '2') AS pietons_tues,
    count(*) FILTER (WHERE u.categorie_usager = '3' AND u.gravite = '3') AS pietons_hospitalises,
    count(*) FILTER (WHERE u.categorie_usager IN ('1', '2') AND v.categorie_vehicule IN ('1', '80')) AS cyclistes,
    count(*) FILTER (WHERE u.categorie_usager IN ('1', '2') AND v.categorie_vehicule IN ('1', '80') AND u.gravite = '2') AS cyclistes_tues,
    count(*) FILTER (WHERE u.categorie_usager IN ('1', '2') AND v.categorie_vehicule IN ('1', '80') AND u.gravite = '3') AS cyclistes_hospitalises
  FROM mobilite.accident_usager u LEFT JOIN mobilite.accident_vehicule v ON v.id_vehicule = u.id_vehicule
  GROUP BY u.num_acc
)
SELECT a.num_acc, a.date_accident, a.annee, a.heure, a.luminosite, a.intersection, a.gravite,
       CASE WHEN a.pieton_implique AND a.velo_implique THEN 'Piéton et cycliste'
            WHEN a.pieton_implique THEN 'Piéton' ELSE 'Cycliste' END AS mode_actif,
       v.pietons::int AS nb_pietons, (v.pietons_tues + v.pietons_hospitalises)::int AS nb_pietons_tues_hospitalises,
       v.cyclistes::int AS nb_cyclistes, (v.cyclistes_tues + v.cyclistes_hospitalises)::int AS nb_cyclistes_tues_hospitalises,
       a.velo_implique AND EXISTS (SELECT 1 FROM structurant s WHERE ST_DWithin(s.geom, a.geom, 15)) AS cycliste_sur_amenagement,
       coalesce(a.id_quartier, ref.quartier_de(a.geom)) AS id_quartier,
       a.geom
FROM mobilite.accident a
JOIN ref.commune m ON m.code_insee = '93048' AND ST_Intersects(m.geom, a.geom)
JOIN victime v ON v.num_acc = a.num_acc
WHERE a.pieton_implique OR a.velo_implique;
ALTER TABLE mobilite.ana_accident_mode_actif ADD COLUMN zone_accumulation int;
-- numérotation stable à partir de 1 : zone la plus chargée d'abord (à égalité, plus petit identifiant BAAC)
UPDATE mobilite.ana_accident_mode_actif a SET zone_accumulation = r.zone
FROM (
  SELECT c.num_acc, dense_rank() OVER (ORDER BY c.n DESC, c.premier) AS zone
  FROM (SELECT d.num_acc, count(*) OVER (PARTITION BY d.grappe) AS n, min(d.num_acc) OVER (PARTITION BY d.grappe) AS premier
        FROM (SELECT num_acc, ST_ClusterDBSCAN(geom, eps := 50, minpoints := 3) OVER () AS grappe
              FROM mobilite.ana_accident_mode_actif) d
        WHERE d.grappe IS NOT NULL) c
) r
WHERE r.num_acc = a.num_acc;
ALTER TABLE mobilite.ana_accident_mode_actif ADD CONSTRAINT ana_accident_mode_actif_pk PRIMARY KEY (num_acc);
CREATE INDEX ana_accident_mode_actif_geom_gix ON mobilite.ana_accident_mode_actif USING gist (geom);
COMMENT ON TABLE mobilite.ana_accident_mode_actif IS
  'Analyse (Phase 4, cas 2) – accidents corporels 2021-2025 localisés à Montreuil impliquant au moins un piéton ou un vélo '
  '(BAAC, ONISR, Licence Ouverte 2.0). Victimes comptées à partir des usagers ; cycliste = conducteur ou passager d''une bicyclette ou d''un VAE.';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.num_acc IS 'Identifiant BAAC de l''accident';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.date_accident IS 'Date';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.annee IS 'Année';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.heure IS 'Heure';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.luminosite IS 'Conditions d''éclairage (mobilite.dom_luminosite)';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.intersection IS 'Type d''intersection (mobilite.dom_intersection)';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.gravite IS 'Gravité de l''accident (mobilite.dom_gravite_accident)';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.mode_actif IS 'Piéton, Cycliste, ou Piéton et cycliste';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.nb_pietons IS 'Piétons impliqués';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.nb_pietons_tues_hospitalises IS 'Piétons tués ou hospitalisés';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.nb_cyclistes IS 'Cyclistes impliqués (bicyclette ou VAE)';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.nb_cyclistes_tues_hospitalises IS 'Cyclistes tués ou hospitalisés';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.cycliste_sur_amenagement IS 'Accident impliquant un vélo à moins de 15 m d''un aménagement structurant (Geovelo, ODbL)';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.id_quartier IS 'Quartier (ref.quartier)';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.zone_accumulation IS 'Zone d''accumulation (au moins 3 accidents à moins de 50 m), NULL si isolé';
COMMENT ON COLUMN mobilite.ana_accident_mode_actif.geom IS 'Localisation déclarée (Lambert-93), précision variable';

DROP TABLE IF EXISTS mobilite.ana_zone_accumulation CASCADE;
CREATE TABLE mobilite.ana_zone_accumulation AS
SELECT a.zone_accumulation AS id, count(*)::int AS nb_accidents,
       count(*) FILTER (WHERE a.mode_actif <> 'Cycliste')::int AS nb_avec_pieton,
       count(*) FILTER (WHERE a.mode_actif <> 'Piéton')::int AS nb_avec_cycliste,
       sum(a.nb_pietons_tues_hospitalises + a.nb_cyclistes_tues_hospitalises)::int AS nb_tues_hospitalises,
       (SELECT coalesce(r.nom_voie_gauche, r.nom_voie_droite, r.nom_collaboratif) FROM voirie.troncon_route r
         WHERE coalesce(r.nom_voie_gauche, r.nom_voie_droite, r.nom_collaboratif) IS NOT NULL
         ORDER BY r.geom <-> ST_Centroid(ST_Collect(a.geom)) LIMIT 1) AS voie,
       ref.quartier_de(ST_Centroid(ST_Collect(a.geom))) AS id_quartier,
       ST_Centroid(ST_Collect(a.geom))::geometry(Point, 2154) AS geom,
       ST_Buffer(ST_ConvexHull(ST_Collect(a.geom)), 25)::geometry(Polygon, 2154) AS emprise
FROM mobilite.ana_accident_mode_actif a WHERE a.zone_accumulation IS NOT NULL
GROUP BY a.zone_accumulation;
ALTER TABLE mobilite.ana_zone_accumulation ADD CONSTRAINT ana_zone_accumulation_pk PRIMARY KEY (id);
CREATE INDEX ana_zone_accumulation_geom_gix ON mobilite.ana_zone_accumulation USING gist (geom);
COMMENT ON TABLE mobilite.ana_zone_accumulation IS
  'Analyse (Phase 4, cas 2) – zones d''accumulation d''accidents impliquant un piéton ou un cycliste (2021-2025, BAAC) : '
  'groupes d''au moins 3 accidents distants de 50 m au plus. Ce n''est pas la définition réglementaire d''une ZAAC.';
COMMENT ON COLUMN mobilite.ana_zone_accumulation.id IS 'Identifiant de la zone';
COMMENT ON COLUMN mobilite.ana_zone_accumulation.nb_accidents IS 'Accidents de la zone';
COMMENT ON COLUMN mobilite.ana_zone_accumulation.nb_avec_pieton IS 'Accidents impliquant un piéton';
COMMENT ON COLUMN mobilite.ana_zone_accumulation.nb_avec_cycliste IS 'Accidents impliquant un vélo';
COMMENT ON COLUMN mobilite.ana_zone_accumulation.nb_tues_hospitalises IS 'Piétons et cyclistes tués ou hospitalisés';
COMMENT ON COLUMN mobilite.ana_zone_accumulation.voie IS 'Voie BD TOPO la plus proche du centre de la zone';
COMMENT ON COLUMN mobilite.ana_zone_accumulation.id_quartier IS 'Quartier du centre de la zone';
COMMENT ON COLUMN mobilite.ana_zone_accumulation.geom IS 'Centre de la zone (Lambert-93)';
COMMENT ON COLUMN mobilite.ana_zone_accumulation.emprise IS 'Enveloppe des accidents élargie de 25 m (Lambert-93)';

DROP TABLE IF EXISTS mobilite.ana_accident_quartier CASCADE;
CREATE TABLE mobilite.ana_accident_quartier AS
WITH pop AS (SELECT id_quartier, sum(population) AS population FROM socio.ana_population_batiment GROUP BY 1)
SELECT q.id AS id_quartier, q.nom AS quartier, round(p.population)::int AS population,
       count(a.num_acc) FILTER (WHERE a.mode_actif <> 'Cycliste')::int AS accidents_pieton,
       count(a.num_acc) FILTER (WHERE a.mode_actif <> 'Piéton')::int AS accidents_cycliste,
       coalesce(sum(a.nb_pietons_tues_hospitalises + a.nb_cyclistes_tues_hospitalises), 0)::int AS tues_hospitalises,
       round(10000.0 * count(a.num_acc) / p.population / 5, 2) AS accidents_par_10000_hab_an,
       q.geom
FROM ref.quartier q JOIN pop p ON p.id_quartier = q.id
LEFT JOIN mobilite.ana_accident_mode_actif a ON a.id_quartier = q.id
GROUP BY q.id, q.nom, p.population, q.geom;
ALTER TABLE mobilite.ana_accident_quartier ADD CONSTRAINT ana_accident_quartier_pk PRIMARY KEY (id_quartier);
COMMENT ON TABLE mobilite.ana_accident_quartier IS
  'Analyse (Phase 4, cas 2) – accidents impliquant un piéton ou un cycliste par quartier, 2021-2025 (BAAC), rapportés à la population estimée.';
COMMENT ON COLUMN mobilite.ana_accident_quartier.id_quartier IS 'Quartier (ref.quartier)';
COMMENT ON COLUMN mobilite.ana_accident_quartier.quartier IS 'Nom du quartier';
COMMENT ON COLUMN mobilite.ana_accident_quartier.population IS 'Population estimée 2023 (socio.ana_population_batiment)';
COMMENT ON COLUMN mobilite.ana_accident_quartier.accidents_pieton IS 'Accidents impliquant un piéton, 2021-2025';
COMMENT ON COLUMN mobilite.ana_accident_quartier.accidents_cycliste IS 'Accidents impliquant un vélo, 2021-2025';
COMMENT ON COLUMN mobilite.ana_accident_quartier.tues_hospitalises IS 'Piétons et cyclistes tués ou hospitalisés, 2021-2025';
COMMENT ON COLUMN mobilite.ana_accident_quartier.accidents_par_10000_hab_an IS 'Accidents piéton ou vélo par an pour 10 000 habitants (moyenne 2021-2025)';
COMMENT ON COLUMN mobilite.ana_accident_quartier.geom IS 'Contour du quartier (Lambert-93)';

DO $$
DECLARE r record;
BEGIN
  SELECT count(DISTINCT composante) AS n, round(sum(longueur_m) / 1000, 1) AS km,
         round(100 * sum(longueur_m) FILTER (WHERE rang_composante = 1) / sum(longueur_m), 1) AS part1
    INTO r FROM mobilite.ana_continuite_cyclable;
  RAISE NOTICE 'réseau structurant de l''emprise : % km en % réseaux distincts, le plus long en porte % %%', r.km, r.n, r.part1;
  -- longueur de l'union des tracés : plusieurs chaînons suivent souvent les mêmes rues (pas de double compte)
  SELECT count(*) AS n, round(ST_Length(ST_Union(geom))) AS m FROM mobilite.ana_discontinuite_cyclable INTO r;
  RAISE NOTICE 'chaînons manquants de 300 m au plus : %, soit % m de voies à aménager (sans double compte)', r.n, r.m;
  FOR r IN SELECT type_pole, desserte, count(*) AS n FROM mobilite.ana_desserte_pole GROUP BY 1, 2 ORDER BY 1, 2 LOOP
    RAISE NOTICE 'desserte % : % = %', r.type_pole, r.desserte, r.n;
  END LOOP;
  SELECT count(*) AS n, count(*) FILTER (WHERE mode_actif <> 'Cycliste') AS p, count(*) FILTER (WHERE mode_actif <> 'Piéton') AS c,
         (SELECT count(*) FROM mobilite.ana_zone_accumulation) AS z
    INTO r FROM mobilite.ana_accident_mode_actif;
  RAISE NOTICE 'accidents piéton ou vélo à Montreuil 2021-2025 : % (piéton %, vélo %), % zones d''accumulation', r.n, r.p, r.c, r.z;
END $$;
