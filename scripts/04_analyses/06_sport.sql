-- =====================================================================================
-- Phase 4 — 06 Cas d'usage 4 : équipements sportifs de proximité en accès libre × profil socio-démographique
-- cibles : equipements.ana_acces_sport_batiment, equipements.ana_sport_iris, equipements.ana_sport_quartier
--
-- Question : les 6-17 ans de Montreuil ont-ils un équipement sportif en accès libre à moins de 500 m à pied,
-- et les IRIS les plus pauvres sont-ils moins bien desservis ?
-- Équipements retenus (Data ES, ministère des Sports) : accès libre et pratique de proximité en extérieur
-- (city-stades, terrains de basket et de basket 3x3, de football et de soccer, aires de fitness, skatepark,
-- parcours sportifs, murs et frontons). Gymnases, piscines, salles et terrains réservés aux clubs exclus
-- (accès encadré) ; boucles de randonnée exclues (itinéraires). Équipements de toute l'emprise (tampon 500 m).
-- Seuil de 500 m : environ 7 à 10 minutes à pied pour un enfant (3 à 4 km/h).
-- Distance : même méthode que le cas 3 (05_espaces_verts.sql) : chaque équipement est rattaché à l'arc piéton
-- le plus proche (écart ajouté), nœud virtuel 0, pgr_drivingDistance, accroche perpendiculaire des bâtiments.
-- Pauvreté : taux de ménages pauvres du carreau Filosofi 2019 contenant le bâtiment, moyenne pondérée par la
-- population estimée des bâtiments (socio.ana_population_batiment). QPV : géographie prioritaire 2024.
-- Discrétisation bivariée : terciles sur les 41 IRIS (effectifs égaux, lecture « bas / moyen / haut »).
-- Projet personnel – démonstration.
-- =====================================================================================

CREATE TEMP TABLE eq ON COMMIT DROP AS
SELECT s.equip_numero, s.type_equipement, s.geom
FROM equipements.equipement_sportif s JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(e.geom, s.geom)
WHERE s.acces_libre AND s.type_equipement IN ('1701', '2901', '2905', '2802', '2128', '804', '2603', '1301', '1101');

CREATE TEMP TABLE acces_arc ON COMMIT DROP AS
SELECT eq.equip_numero, a.id AS arc, a.noeud_debut, a.noeud_fin, a.longueur_m, ST_Distance(a.geom, eq.geom) AS ecart,
       ST_LineLocatePoint(a.geom, eq.geom) AS f
FROM eq CROSS JOIN LATERAL (SELECT * FROM mobilite.reseau_pieton_arc a ORDER BY a.geom <-> eq.geom LIMIT 1) a;
CREATE INDEX ON acces_arc (arc);

CREATE TEMP TABLE virtuel ON COMMIT DROP AS
SELECT -row_number() OVER () AS id, 0::bigint AS source, target, cost FROM (
  SELECT noeud_debut AS target, ecart + f * longueur_m AS cost FROM acces_arc
  UNION ALL
  SELECT noeud_fin, ecart + (1 - f) * longueur_m FROM acces_arc) t;

CREATE TEMP TABLE dist ON COMMIT DROP AS
SELECT node, agg_cost AS d FROM pgr_drivingDistance(
  'SELECT id, noeud_debut AS source, noeud_fin AS target, longueur_m AS cost, longueur_m AS reverse_cost FROM mobilite.reseau_pieton_arc
   UNION ALL SELECT id, source, target, cost, cost FROM virtuel', 0, 2000, directed := false)
WHERE node <> 0;
CREATE INDEX ON dist (node);

DROP TABLE IF EXISTS equipements.ana_acces_sport_batiment CASCADE;
CREATE TABLE equipements.ana_acces_sport_batiment AS
WITH accroche AS (
  SELECT b.cleabs, b.code_iris, b.id_quartier, b.population, b.pop_6_17, b.geom,
         a.id AS arc, a.noeud_debut, a.noeud_fin, a.longueur_m, ST_LineLocatePoint(a.geom, b.geom) AS f, ST_Distance(a.geom, b.geom) AS d_accroche
  FROM socio.ana_population_batiment b
  CROSS JOIN LATERAL (SELECT * FROM mobilite.reseau_pieton_arc a ORDER BY a.geom <-> b.geom LIMIT 1) a
),
meme_arc AS (
  SELECT x.cleabs, min(c.ecart + abs(c.f - x.f) * x.longueur_m) AS d
  FROM accroche x JOIN acces_arc c ON c.arc = x.arc GROUP BY x.cleabs
),
distance AS (
  SELECT x.*, x.d_accroche + least(t1.d + x.f * x.longueur_m, t2.d + (1 - x.f) * x.longueur_m, m.d) AS d
  FROM accroche x
  LEFT JOIN dist t1 ON t1.node = x.noeud_debut LEFT JOIN dist t2 ON t2.node = x.noeud_fin
  LEFT JOIN meme_arc m ON m.cleabs = x.cleabs
)
SELECT d.cleabs, d.code_iris, d.id_quartier, d.population, d.pop_6_17,
       round(d.d::numeric)::int AS dist_sport_m,
       coalesce(d.d <= 500, false) AS acces_500m,
       CASE WHEN d.d <= 250 THEN '1. 250 m ou moins' WHEN d.d <= 500 THEN '2. 250 à 500 m'
            WHEN d.d <= 800 THEN '3. 500 à 800 m' ELSE '4. plus de 800 m' END AS classe,
       c.part_menages_pauvres AS taux_pauvrete_carreau,
       EXISTS (SELECT 1 FROM ref.qpv q WHERE ST_Intersects(q.geom, d.geom)) AS en_qpv,
       d.geom::geometry(Point, 2154) AS geom
FROM distance d
LEFT JOIN LATERAL (SELECT c.men_pauv / nullif(c.men, 0) * 100 AS part_menages_pauvres FROM socio.carreau_filosofi c
                   WHERE ST_Intersects(c.geom, d.geom) LIMIT 1) c ON true;
ALTER TABLE equipements.ana_acces_sport_batiment ADD CONSTRAINT ana_acces_sport_batiment_pk PRIMARY KEY (cleabs);
CREATE INDEX ana_acces_sport_batiment_geom_gix ON equipements.ana_acces_sport_batiment USING gist (geom);
COMMENT ON TABLE equipements.ana_acces_sport_batiment IS
  'Analyse (Phase 4, cas 4) – distance à pied, sur le réseau piéton OSM, de chaque bâtiment d''habitation de Montreuil à '
  'l''équipement sportif de proximité en accès libre le plus proche (Data ES). Sources : ministère des Sports (Data ES), '
  'OSM (ODbL), INSEE (RP 2023, Filosofi 2019), ANCT (QPV 2024), IGN. Méthode dans scripts/04_analyses/06_sport.sql.';
COMMENT ON COLUMN equipements.ana_acces_sport_batiment.cleabs IS 'Bâtiment BD TOPO (socio.ana_population_batiment)';
COMMENT ON COLUMN equipements.ana_acces_sport_batiment.code_iris IS 'IRIS (ref.iris)';
COMMENT ON COLUMN equipements.ana_acces_sport_batiment.id_quartier IS 'Quartier (ref.quartier)';
COMMENT ON COLUMN equipements.ana_acces_sport_batiment.population IS 'Population estimée du bâtiment';
COMMENT ON COLUMN equipements.ana_acces_sport_batiment.pop_6_17 IS 'Population estimée de 6 à 17 ans';
COMMENT ON COLUMN equipements.ana_acces_sport_batiment.dist_sport_m IS 'Distance à pied à l''équipement en accès libre le plus proche, m (NULL au-delà de 2 000 m)';
COMMENT ON COLUMN equipements.ana_acces_sport_batiment.acces_500m IS 'Équipement en accès libre à 500 m à pied ou moins';
COMMENT ON COLUMN equipements.ana_acces_sport_batiment.classe IS 'Classe de distance (seuils 250, 500, 800 m)';
COMMENT ON COLUMN equipements.ana_acces_sport_batiment.taux_pauvrete_carreau IS 'Part des ménages pauvres du carreau Filosofi 2019 de 200 m contenant le bâtiment, %';
COMMENT ON COLUMN equipements.ana_acces_sport_batiment.en_qpv IS 'Bâtiment situé dans un quartier prioritaire (QPV 2024)';
COMMENT ON COLUMN equipements.ana_acces_sport_batiment.geom IS 'Point représentatif du bâtiment (Lambert-93)';

DROP TABLE IF EXISTS equipements.ana_sport_iris CASCADE;
CREATE TABLE equipements.ana_sport_iris AS
WITH agg AS (
  SELECT b.code_iris, sum(b.population) AS pop, sum(b.pop_6_17) AS jeunes,
         sum(b.pop_6_17) FILTER (WHERE b.acces_500m) AS jeunes_acces,
         sum(b.population * b.taux_pauvrete_carreau) FILTER (WHERE b.taux_pauvrete_carreau IS NOT NULL)
           / nullif(sum(b.population) FILTER (WHERE b.taux_pauvrete_carreau IS NOT NULL), 0) AS pauvrete,
         sum(b.population) FILTER (WHERE b.en_qpv) AS pop_qpv,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY b.dist_sport_m) AS dist_mediane
  FROM equipements.ana_acces_sport_batiment b GROUP BY b.code_iris
),
classe AS (
  SELECT a.*, 100 * coalesce(a.jeunes_acces, 0) / nullif(a.jeunes, 0) AS part_acces,
         ntile(3) OVER (ORDER BY 100 * coalesce(a.jeunes_acces, 0) / nullif(a.jeunes, 0) DESC) AS t_acces,
         ntile(3) OVER (ORDER BY a.pauvrete) AS t_pauvrete
  FROM agg a
)
SELECT i.code_iris, i.nom_iris,
       (SELECT q.id FROM ref.quartier q ORDER BY ST_Area(ST_Intersection(q.geom, i.geom)) DESC LIMIT 1) AS id_quartier,
       round(c.pop)::int AS population, round(c.jeunes)::int AS pop_6_17,
       round(c.part_acces::numeric, 1) AS part_6_17_acces_500m,
       round(c.dist_mediane::numeric)::int AS dist_mediane_m,
       round(c.pauvrete::numeric, 1) AS taux_pauvrete,
       round((100 * coalesce(c.pop_qpv, 0) / c.pop)::numeric, 1) AS part_pop_qpv,
       (SELECT count(*) FROM eq WHERE ST_Intersects(eq.geom, i.geom))::int AS nb_equipements_libre,
       c.t_acces AS tercile_acces, c.t_pauvrete AS tercile_pauvrete,
       c.t_pauvrete::text || '-' || c.t_acces::text AS classe_bivariee,
       CASE WHEN c.t_pauvrete = 3 AND c.t_acces = 3 THEN 'Pauvreté élevée, desserte faible'
            WHEN c.t_pauvrete = 3 AND c.t_acces = 1 THEN 'Pauvreté élevée, bonne desserte'
            WHEN c.t_pauvrete = 1 AND c.t_acces = 3 THEN 'Pauvreté faible, desserte faible'
            WHEN c.t_pauvrete = 1 AND c.t_acces = 1 THEN 'Pauvreté faible, bonne desserte'
            ELSE 'Situation intermédiaire' END AS lecture,
       i.geom
FROM ref.iris i JOIN classe c ON c.code_iris = i.code_iris;
ALTER TABLE equipements.ana_sport_iris ADD CONSTRAINT ana_sport_iris_pk PRIMARY KEY (code_iris);
CREATE INDEX ana_sport_iris_geom_gix ON equipements.ana_sport_iris USING gist (geom);
COMMENT ON TABLE equipements.ana_sport_iris IS
  'Analyse (Phase 4, cas 4) – par IRIS de Montreuil : part des 6-17 ans à 500 m à pied d''un équipement sportif en accès libre, '
  'taux de pauvreté (Filosofi 2019), part de la population en QPV et classe bivariée pauvreté × desserte (terciles).';
COMMENT ON COLUMN equipements.ana_sport_iris.code_iris IS 'Code IRIS';
COMMENT ON COLUMN equipements.ana_sport_iris.nom_iris IS 'Nom de l''IRIS';
COMMENT ON COLUMN equipements.ana_sport_iris.id_quartier IS 'Quartier recouvrant la plus grande partie de l''IRIS (ref.quartier)';
COMMENT ON COLUMN equipements.ana_sport_iris.population IS 'Population estimée 2023';
COMMENT ON COLUMN equipements.ana_sport_iris.pop_6_17 IS 'Population estimée de 6 à 17 ans';
COMMENT ON COLUMN equipements.ana_sport_iris.part_6_17_acces_500m IS 'Part des 6-17 ans à 500 m à pied ou moins d''un équipement en accès libre, %';
COMMENT ON COLUMN equipements.ana_sport_iris.dist_mediane_m IS 'Distance médiane à pied (bâtiments) à l''équipement le plus proche, m';
COMMENT ON COLUMN equipements.ana_sport_iris.taux_pauvrete IS 'Part des ménages pauvres, %, Filosofi 2019 ramené à l''IRIS par la population des bâtiments';
COMMENT ON COLUMN equipements.ana_sport_iris.part_pop_qpv IS 'Part de la population estimée résidant en QPV 2024, %';
COMMENT ON COLUMN equipements.ana_sport_iris.nb_equipements_libre IS 'Équipements en accès libre retenus situés dans l''IRIS';
COMMENT ON COLUMN equipements.ana_sport_iris.tercile_acces IS 'Tercile de desserte : 1 meilleure, 3 plus faible';
COMMENT ON COLUMN equipements.ana_sport_iris.tercile_pauvrete IS 'Tercile de pauvreté : 1 plus faible, 3 plus élevée';
COMMENT ON COLUMN equipements.ana_sport_iris.classe_bivariee IS 'Classe bivariée « tercile pauvreté-tercile desserte » (1-1 à 3-3)';
COMMENT ON COLUMN equipements.ana_sport_iris.lecture IS 'Lecture des classes extrêmes de la carte bivariée';
COMMENT ON COLUMN equipements.ana_sport_iris.geom IS 'Contour de l''IRIS (Lambert-93)';

DROP TABLE IF EXISTS equipements.ana_sport_quartier CASCADE;
CREATE TABLE equipements.ana_sport_quartier AS
WITH agg AS (
  SELECT b.id_quartier, sum(b.population) AS pop, sum(b.pop_6_17) AS jeunes,
         sum(b.pop_6_17) FILTER (WHERE b.acces_500m) AS jeunes_acces,
         sum(b.population * b.taux_pauvrete_carreau) FILTER (WHERE b.taux_pauvrete_carreau IS NOT NULL)
           / nullif(sum(b.population) FILTER (WHERE b.taux_pauvrete_carreau IS NOT NULL), 0) AS pauvrete,
         sum(b.population) FILTER (WHERE b.en_qpv) AS pop_qpv
  FROM equipements.ana_acces_sport_batiment b GROUP BY b.id_quartier
)
SELECT q.id AS id_quartier, q.nom AS quartier, round(a.pop)::int AS population, round(a.jeunes)::int AS pop_6_17,
       (SELECT count(*) FROM eq WHERE ST_Intersects(eq.geom, q.geom))::int AS nb_equipements_libre,
       (SELECT count(*) FROM equipements.equipement_sportif s WHERE ST_Intersects(s.geom, q.geom))::int AS nb_equipements_tous,
       round((10000.0 * (SELECT count(*) FROM eq WHERE ST_Intersects(eq.geom, q.geom)) / a.pop)::numeric, 1) AS libre_pour_10000_hab,
       round((100 * coalesce(a.jeunes_acces, 0) / a.jeunes)::numeric, 1) AS part_6_17_acces_500m,
       round(a.pauvrete::numeric, 1) AS taux_pauvrete,
       round((100 * coalesce(a.pop_qpv, 0) / a.pop)::numeric, 1) AS part_pop_qpv,
       q.geom
FROM ref.quartier q JOIN agg a ON a.id_quartier = q.id;
ALTER TABLE equipements.ana_sport_quartier ADD CONSTRAINT ana_sport_quartier_pk PRIMARY KEY (id_quartier);
CREATE INDEX ana_sport_quartier_geom_gix ON equipements.ana_sport_quartier USING gist (geom);
COMMENT ON TABLE equipements.ana_sport_quartier IS
  'Analyse (Phase 4, cas 4) – par quartier : équipements sportifs (tous et en accès libre), taux pour 10 000 habitants, '
  'desserte des 6-17 ans à 500 m à pied, pauvreté et part en QPV.';
COMMENT ON COLUMN equipements.ana_sport_quartier.id_quartier IS 'Quartier (ref.quartier)';
COMMENT ON COLUMN equipements.ana_sport_quartier.quartier IS 'Nom du quartier';
COMMENT ON COLUMN equipements.ana_sport_quartier.population IS 'Population estimée 2023';
COMMENT ON COLUMN equipements.ana_sport_quartier.pop_6_17 IS 'Population estimée de 6 à 17 ans';
COMMENT ON COLUMN equipements.ana_sport_quartier.nb_equipements_libre IS 'Équipements de proximité en accès libre retenus dans le quartier';
COMMENT ON COLUMN equipements.ana_sport_quartier.nb_equipements_tous IS 'Équipements sportifs recensés par Data ES dans le quartier (tous types)';
COMMENT ON COLUMN equipements.ana_sport_quartier.libre_pour_10000_hab IS 'Équipements en accès libre pour 10 000 habitants';
COMMENT ON COLUMN equipements.ana_sport_quartier.part_6_17_acces_500m IS 'Part des 6-17 ans à 500 m à pied ou moins d''un équipement en accès libre, %';
COMMENT ON COLUMN equipements.ana_sport_quartier.taux_pauvrete IS 'Part des ménages pauvres, %, Filosofi 2019 pondéré par la population';
COMMENT ON COLUMN equipements.ana_sport_quartier.part_pop_qpv IS 'Part de la population estimée résidant en QPV 2024, %';
COMMENT ON COLUMN equipements.ana_sport_quartier.geom IS 'Contour du quartier (Lambert-93)';

DO $$
DECLARE r record;
BEGIN
  SELECT count(*) AS n, round(max(ecart)::numeric) AS ecart_max FROM acces_arc INTO r;
  RAISE NOTICE 'équipements en accès libre retenus : % (écart max au réseau piéton % m)', r.n, r.ecart_max;
  SELECT round(100 * sum(pop_6_17) FILTER (WHERE acces_500m) / sum(pop_6_17), 1) AS p,
         count(*) FILTER (WHERE taux_pauvrete_carreau IS NULL) AS sans_carreau INTO r FROM equipements.ana_acces_sport_batiment;
  RAISE NOTICE '6-17 ans à 500 m à pied d''un équipement en accès libre : % %% ; % bâtiment(s) hors carreau Filosofi', r.p, r.sans_carreau;
  FOR r IN SELECT lecture, count(*) AS n, string_agg(nom_iris, ', ' ORDER BY nom_iris) AS l FROM equipements.ana_sport_iris
           WHERE lecture <> 'Situation intermédiaire' GROUP BY 1 ORDER BY 1 LOOP
    RAISE NOTICE '% (% IRIS) : %', r.lecture, r.n, r.l;
  END LOOP;
END $$;
