-- =====================================================================================
-- Phase 4 — 05 Cas d'usage 3 : accès aux espaces verts à pied et îlots de chaleur
-- cibles : espaces_verts.ana_acces_ev_batiment, espaces_verts.ana_quartier_ev_chaleur
--
-- Question : quelle part des habitants de Montreuil a un espace vert ouvert au public à moins de 300 m À PIED,
-- mesurés sur le réseau piéton (et non à vol d'oiseau), et quels quartiers cumulent manque d'accès et chaleur ?
-- Espaces verts retenus (L'Institut Paris Region, 2024) : ouverts au public (statut 1), squares et jardins, parcs,
-- grands parcs, espaces naturels, boisés et plaines de jeux, entrée gratuite ; jardins familiaux ou partagés, projets
-- et « autres » exclus. Variante : espaces verts de 1 ha et plus.
-- Accès : les entrées réelles ne sont pas publiées. Toute portion d'arc piéton OSM située à 15 m au plus du contour
-- est un accès (à défaut, l'arc le plus proche, avec l'écart en plus). Un nœud virtuel 0 est relié aux deux extrémités
-- de chaque arc d'accès, au coût de la distance le long de l'arc jusqu'à la portion d'accès ; pgr_drivingDistance
-- part de ce nœud (réseau non orienté, coupure 1 200 m).
-- Distance d'un bâtiment = accroche perpendiculaire à l'arc le plus proche + min(chemin par l'une ou l'autre
-- extrémité de cet arc, trajet direct le long de l'arc s'il est lui-même un arc d'accès).
-- Chaleur : aléa de nuit de l'îlot morphologique contenant le bâtiment (ICU, L'Institut Paris Region),
-- -1 rafraîchissant, 1 faible, 2 moyen, 3 fort.
-- Population : socio.ana_population_batiment (estimation au bâtiment). Projet personnel – démonstration.
-- =====================================================================================

CREATE TEMP TABLE ev ON COMMIT DROP AS
SELECT v.id_bev, v.nom, v.surface_ha, v.geom
FROM espaces_verts.espace_vert v JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(e.geom, v.geom)
WHERE v.statut_ouverture = '1' AND v.categorie IN ('11', '12', '14', '21', '22', '44') AND NOT coalesce(v.entree_payante, false);

CREATE TEMP TABLE acces_arc ON COMMIT DROP AS
WITH proche AS (
  SELECT ev.id_bev, ev.surface_ha, a.id AS arc, a.noeud_debut, a.noeud_fin, a.longueur_m, a.geom AS g_arc,
         ST_Intersection(a.geom, ST_Buffer(ev.geom, 15)) AS g_acces
  FROM ev JOIN mobilite.reseau_pieton_arc a ON ST_DWithin(a.geom, ev.geom, 15)
)
SELECT p.id_bev, p.surface_ha, p.arc, p.noeud_debut, p.noeud_fin, p.longueur_m, 0::float AS ecart,
       min(ST_LineLocatePoint(p.g_arc, d.geom)) AS f_min, max(ST_LineLocatePoint(p.g_arc, d.geom)) AS f_max
FROM proche p CROSS JOIN LATERAL ST_DumpPoints(p.g_acces) d
GROUP BY p.id_bev, p.surface_ha, p.arc, p.noeud_debut, p.noeud_fin, p.longueur_m;
INSERT INTO acces_arc
SELECT ev.id_bev, ev.surface_ha, a.id, a.noeud_debut, a.noeud_fin, a.longueur_m, ST_Distance(a.geom, ev.geom), a.f, a.f
FROM ev CROSS JOIN LATERAL (
  SELECT a.*, ST_LineLocatePoint(a.geom, ST_ClosestPoint(a.geom, ev.geom)) AS f
  FROM mobilite.reseau_pieton_arc a ORDER BY a.geom <-> ev.geom LIMIT 1) a
WHERE NOT EXISTS (SELECT 1 FROM acces_arc x WHERE x.id_bev = ev.id_bev);
CREATE INDEX ON acces_arc (arc);

CREATE TEMP TABLE virtuel ON COMMIT DROP AS
SELECT -row_number() OVER () AS id, 0::bigint AS source, target, cost, grand FROM (
  SELECT noeud_debut AS target, ecart + f_min * longueur_m AS cost, surface_ha >= 1 AS grand FROM acces_arc
  UNION ALL
  SELECT noeud_fin, ecart + (1 - f_max) * longueur_m, surface_ha >= 1 FROM acces_arc) t;

CREATE TEMP TABLE dist_tous ON COMMIT DROP AS
SELECT node, agg_cost AS d FROM pgr_drivingDistance(
  'SELECT id, noeud_debut AS source, noeud_fin AS target, longueur_m AS cost, longueur_m AS reverse_cost FROM mobilite.reseau_pieton_arc
   UNION ALL SELECT id, source, target, cost, cost FROM virtuel', 0, 1200, directed := false)
WHERE node <> 0;
CREATE INDEX ON dist_tous (node);
CREATE TEMP TABLE dist_1ha ON COMMIT DROP AS
SELECT node, agg_cost AS d FROM pgr_drivingDistance(
  'SELECT id, noeud_debut AS source, noeud_fin AS target, longueur_m AS cost, longueur_m AS reverse_cost FROM mobilite.reseau_pieton_arc
   UNION ALL SELECT id, source, target, cost, cost FROM virtuel WHERE grand', 0, 1200, directed := false)
WHERE node <> 0;
CREATE INDEX ON dist_1ha (node);

DROP TABLE IF EXISTS espaces_verts.ana_acces_ev_batiment CASCADE;
CREATE TABLE espaces_verts.ana_acces_ev_batiment AS
WITH accroche AS (
  SELECT b.cleabs, b.id_quartier, b.population, b.pop_65_plus, b.geom,
         a.id AS arc, a.noeud_debut, a.noeud_fin, a.longueur_m, ST_LineLocatePoint(a.geom, b.geom) AS f, ST_Distance(a.geom, b.geom) AS d_accroche
  FROM socio.ana_population_batiment b
  CROSS JOIN LATERAL (SELECT * FROM mobilite.reseau_pieton_arc a ORDER BY a.geom <-> b.geom LIMIT 1) a
),
meme_arc AS (  -- bâtiment accroché à un arc d'accès : trajet direct le long de l'arc
  SELECT x.cleabs,
         min(c.ecart + greatest(0, c.f_min - x.f, x.f - c.f_max) * x.longueur_m) AS d_tous,
         min(c.ecart + greatest(0, c.f_min - x.f, x.f - c.f_max) * x.longueur_m) FILTER (WHERE c.surface_ha >= 1) AS d_1ha
  FROM accroche x JOIN acces_arc c ON c.arc = x.arc GROUP BY x.cleabs
),
distance AS (
  SELECT x.*,
    x.d_accroche + least(t1.d + x.f * x.longueur_m, t2.d + (1 - x.f) * x.longueur_m, m.d_tous) AS d_tous,
    x.d_accroche + least(g1.d + x.f * x.longueur_m, g2.d + (1 - x.f) * x.longueur_m, m.d_1ha) AS d_1ha
  FROM accroche x
  LEFT JOIN dist_tous t1 ON t1.node = x.noeud_debut LEFT JOIN dist_tous t2 ON t2.node = x.noeud_fin
  LEFT JOIN dist_1ha g1 ON g1.node = x.noeud_debut LEFT JOIN dist_1ha g2 ON g2.node = x.noeud_fin
  LEFT JOIN meme_arc m ON m.cleabs = x.cleabs
)
SELECT d.cleabs, d.id_quartier, d.population, d.pop_65_plus,
       round(d.d_accroche::numeric, 1) AS accroche_m,
       round(d.d_tous::numeric)::int AS dist_ev_m, round(d.d_1ha::numeric)::int AS dist_ev_1ha_m,
       coalesce(d.d_tous <= 300, false) AS acces_300m,
       coalesce(d.d_1ha <= 300, false) AS acces_1ha_300m,
       CASE WHEN d.d_tous <= 150 THEN '1. 150 m ou moins' WHEN d.d_tous <= 300 THEN '2. 150 à 300 m'
            WHEN d.d_tous <= 600 THEN '3. 300 à 600 m' ELSE '4. plus de 600 m' END AS classe,
       i.alea_jour, i.alea_nuit, i.vulnerabilite_nuit,
       d.geom::geometry(Point, 2154) AS geom
FROM distance d
LEFT JOIN LATERAL (SELECT ic.alea_jour, ic.alea_nuit, ic.vulnerabilite_nuit FROM espaces_verts.ilot_climatique ic
                   WHERE ST_Intersects(ic.geom, d.geom) LIMIT 1) i ON true;
ALTER TABLE espaces_verts.ana_acces_ev_batiment ADD CONSTRAINT ana_acces_ev_batiment_pk PRIMARY KEY (cleabs);
CREATE INDEX ana_acces_ev_batiment_geom_gix ON espaces_verts.ana_acces_ev_batiment USING gist (geom);
COMMENT ON TABLE espaces_verts.ana_acces_ev_batiment IS
  'Analyse (Phase 4, cas 3) – distance à pied, sur le réseau piéton OSM, de chaque bâtiment d''habitation de Montreuil à '
  'l''espace vert ouvert au public le plus proche, et aléa de chaleur nocturne de son îlot. Sources : IPR (espaces verts, '
  'ICU), OSM (ODbL), INSEE, IGN. Méthode dans scripts/04_analyses/05_espaces_verts.sql.';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.cleabs IS 'Bâtiment BD TOPO (socio.ana_population_batiment)';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.id_quartier IS 'Quartier (ref.quartier)';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.population IS 'Population estimée du bâtiment';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.pop_65_plus IS 'Population estimée de 65 ans et plus';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.accroche_m IS 'Distance du bâtiment à l''arc piéton le plus proche, m';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.dist_ev_m IS 'Distance à pied à l''espace vert ouvert le plus proche, m (NULL au-delà de 1 200 m)';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.dist_ev_1ha_m IS 'Distance à pied à l''espace vert ouvert de 1 ha ou plus le plus proche, m';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.acces_300m IS 'Espace vert ouvert à 300 m à pied ou moins';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.acces_1ha_300m IS 'Espace vert ouvert de 1 ha ou plus à 300 m à pied ou moins';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.classe IS 'Classe de distance (seuils 150, 300, 600 m)';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.alea_jour IS 'Aléa îlot de chaleur de jour (espaces_verts.dom_classe_alea_icu)';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.alea_nuit IS 'Aléa îlot de chaleur de nuit (espaces_verts.dom_classe_alea_icu)';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.vulnerabilite_nuit IS 'Vulnérabilité de nuit de l''îlot (IPR)';
COMMENT ON COLUMN espaces_verts.ana_acces_ev_batiment.geom IS 'Point représentatif du bâtiment (Lambert-93)';

DROP TABLE IF EXISTS espaces_verts.ana_quartier_ev_chaleur CASCADE;
CREATE TABLE espaces_verts.ana_quartier_ev_chaleur AS
WITH q AS (
  SELECT b.id_quartier, sum(b.population) AS pop,
         sum(b.population) FILTER (WHERE NOT b.acces_300m) AS pop_sans,
         sum(b.population) FILTER (WHERE NOT b.acces_1ha_300m) AS pop_sans_1ha,
         sum(b.population) FILTER (WHERE b.alea_nuit IN ('2', '3')) AS pop_chaleur,
         sum(b.population) FILTER (WHERE b.alea_nuit = '3') AS pop_chaleur_forte,
         sum(b.population) FILTER (WHERE NOT b.acces_300m AND b.alea_nuit IN ('2', '3')) AS pop_cumul,
         sum(b.pop_65_plus) FILTER (WHERE NOT b.acces_300m AND b.alea_nuit IN ('2', '3')) AS pop65_cumul
  FROM espaces_verts.ana_acces_ev_batiment b GROUP BY b.id_quartier
),
commune AS (SELECT sum(pop_sans) / sum(pop) AS t_sans, sum(pop_chaleur) / sum(pop) AS t_chaleur FROM q),
surface AS (
  SELECT qu.id, sum(ST_Area(ST_Intersection(qu.geom, ev.geom))) AS m2
  FROM ref.quartier qu JOIN ev ON ST_Intersects(qu.geom, ev.geom) GROUP BY qu.id
)
SELECT qu.id AS id_quartier, qu.nom AS quartier, round(q.pop)::int AS population,
       round(100 * coalesce(q.pop_sans, 0) / q.pop, 1) AS part_sans_acces_300m,
       round(100 * coalesce(q.pop_sans_1ha, 0) / q.pop, 1) AS part_sans_acces_1ha_300m,
       round(100 * coalesce(q.pop_chaleur, 0) / q.pop, 1) AS part_chaleur_nuit,
       round(100 * coalesce(q.pop_chaleur_forte, 0) / q.pop, 1) AS part_chaleur_nuit_forte,
       round(coalesce(q.pop_cumul, 0))::int AS population_cumul, round(coalesce(q.pop65_cumul, 0))::int AS pop_65_plus_cumul,
       round((coalesce(s.m2, 0) / q.pop)::numeric, 1) AS ev_m2_par_habitant,
       CASE WHEN coalesce(q.pop_sans, 0) / q.pop > c.t_sans AND coalesce(q.pop_chaleur, 0) / q.pop > c.t_chaleur THEN 'Carence cumulée'
            WHEN coalesce(q.pop_sans, 0) / q.pop > c.t_sans THEN 'Carence d''accès'
            WHEN coalesce(q.pop_chaleur, 0) / q.pop > c.t_chaleur THEN 'Exposition à la chaleur'
            ELSE 'Situation plus favorable' END AS typologie,
       qu.geom
FROM ref.quartier qu JOIN q ON q.id_quartier = qu.id CROSS JOIN commune c LEFT JOIN surface s ON s.id = qu.id;
ALTER TABLE espaces_verts.ana_quartier_ev_chaleur ADD CONSTRAINT ana_quartier_ev_chaleur_pk PRIMARY KEY (id_quartier);
CREATE INDEX ana_quartier_ev_chaleur_geom_gix ON espaces_verts.ana_quartier_ev_chaleur USING gist (geom);
COMMENT ON TABLE espaces_verts.ana_quartier_ev_chaleur IS
  'Analyse (Phase 4, cas 3) – par quartier : part des habitants sans espace vert ouvert à 300 m à pied, part exposée à un aléa de chaleur '
  'nocturne moyen ou fort, et typologie (au-dessus ou au-dessous de la moyenne communale sur chaque axe).';
COMMENT ON COLUMN espaces_verts.ana_quartier_ev_chaleur.id_quartier IS 'Quartier (ref.quartier)';
COMMENT ON COLUMN espaces_verts.ana_quartier_ev_chaleur.quartier IS 'Nom du quartier';
COMMENT ON COLUMN espaces_verts.ana_quartier_ev_chaleur.population IS 'Population estimée 2023';
COMMENT ON COLUMN espaces_verts.ana_quartier_ev_chaleur.part_sans_acces_300m IS 'Part des habitants sans espace vert ouvert à 300 m à pied, %';
COMMENT ON COLUMN espaces_verts.ana_quartier_ev_chaleur.part_sans_acces_1ha_300m IS 'Part des habitants sans espace vert ouvert de 1 ha ou plus à 300 m à pied, %';
COMMENT ON COLUMN espaces_verts.ana_quartier_ev_chaleur.part_chaleur_nuit IS 'Part des habitants dans un îlot d''aléa de chaleur nocturne moyen ou fort, %';
COMMENT ON COLUMN espaces_verts.ana_quartier_ev_chaleur.part_chaleur_nuit_forte IS 'Part des habitants dans un îlot d''aléa de chaleur nocturne fort, %';
COMMENT ON COLUMN espaces_verts.ana_quartier_ev_chaleur.population_cumul IS 'Habitants cumulant absence d''espace vert à 300 m et aléa nocturne moyen ou fort';
COMMENT ON COLUMN espaces_verts.ana_quartier_ev_chaleur.pop_65_plus_cumul IS 'Dont 65 ans et plus';
COMMENT ON COLUMN espaces_verts.ana_quartier_ev_chaleur.ev_m2_par_habitant IS 'Surface d''espaces verts ouverts retenus située dans le quartier, m² par habitant';
COMMENT ON COLUMN espaces_verts.ana_quartier_ev_chaleur.typologie IS 'Carence cumulée, Carence d''accès, Exposition à la chaleur ou Situation plus favorable (référence : moyenne communale)';
COMMENT ON COLUMN espaces_verts.ana_quartier_ev_chaleur.geom IS 'Contour du quartier (Lambert-93)';

DO $$
DECLARE r record;
BEGIN
  SELECT (SELECT count(*) FROM ev) AS n, count(DISTINCT id_bev) FILTER (WHERE ecart = 0) AS direct,
         count(DISTINCT id_bev) FILTER (WHERE ecart > 0) AS repli, max(ecart) AS ecart_max FROM acces_arc INTO r;
  RAISE NOTICE 'espaces verts retenus : % ; % bordés par le réseau piéton à 15 m, % raccordés à l''arc le plus proche (écart max % m)',
    r.n, r.direct, r.repli, round(coalesce(r.ecart_max, 0)::numeric);
  IF r.ecart_max > 50 THEN RAISE NOTICE 'ATTENTION un espace vert est à plus de 50 m du réseau piéton'; END IF;
  SELECT round(100 * sum(population) FILTER (WHERE acces_300m) / sum(population), 1) AS p,
         round(100 * sum(population) FILTER (WHERE acces_1ha_300m) / sum(population), 1) AS p1,
         round(avg(accroche_m), 1) AS acc, count(*) FILTER (WHERE accroche_m > 50) AS loin
    INTO r FROM espaces_verts.ana_acces_ev_batiment;
  RAISE NOTICE 'habitants avec un espace vert ouvert à 300 m à pied : % %% (% %% pour 1 ha et plus) ; accroche moyenne % m, % bâtiment(s) à plus de 50 m du réseau',
    r.p, r.p1, r.acc, r.loin;
  FOR r IN SELECT typologie, string_agg(quartier, ', ' ORDER BY quartier) AS q FROM espaces_verts.ana_quartier_ev_chaleur GROUP BY 1 ORDER BY 1 LOOP
    RAISE NOTICE '% : %', r.typologie, r.q;
  END LOOP;
END $$;
