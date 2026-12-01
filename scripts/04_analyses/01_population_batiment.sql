-- =====================================================================================
-- Phase 4 — 01 Population au bâtiment (méthode dasymétrique), socle des cas 3 et 4
-- cibles : socio.ana_population_batiment
-- La population IRIS 2023 (INSEE) est répartie sur les bâtiments d'habitation de la BD TOPO
-- au prorata de leur surface de plancher estimée : emprise au sol × nombre de niveaux.
-- Niveaux : nb_etages s'il est connu, sinon hauteur / 3 m, sinon 1 (BD TOPO incomplète).
-- Périmètre : les 41 IRIS de Montreuil (les IRIS voisins ne sont couverts qu'en partie par le bâti collecté).
-- Projet personnel – démonstration.
-- =====================================================================================

DROP TABLE IF EXISTS socio.ana_population_batiment CASCADE;

CREATE TABLE socio.ana_population_batiment AS
WITH bati AS (
  SELECT b.cleabs, ST_PointOnSurface(b.geom) AS geom,
         greatest(coalesce(b.nb_etages, round(b.hauteur_m / 3.0)::int, 1), 1) AS niveaux,
         b.surface_m2
  FROM ref.batiment b
  WHERE (b.usage_1 = 'Résidentiel' OR b.nb_logements > 0)
    AND b.surface_m2 > 0
),
localise AS (
  SELECT bt.*, i.code_iris, bt.surface_m2 * bt.niveaux AS plancher_m2
  FROM bati bt
  JOIN ref.iris i ON i.code_insee = '93048' AND ST_Intersects(i.geom, bt.geom)
),
poids AS (
  SELECT l.*, l.plancher_m2 / sum(l.plancher_m2) OVER (PARTITION BY l.code_iris) AS part
  FROM localise l
)
SELECT p.cleabs, p.code_iris, ref.quartier_de(p.geom) AS id_quartier, p.niveaux,
       round(p.plancher_m2::numeric, 1) AS surface_plancher_m2,
       (pi.population * p.part)::numeric(10, 3) AS population,
       ((coalesce(pi.pop_6_10, 0) + coalesce(pi.pop_11_14, 0) + coalesce(pi.pop_15_17, 0)) * p.part)::numeric(10, 3) AS pop_6_17,
       ((coalesce(pi.pop_65_79, 0) + coalesce(pi.pop_80_plus, 0)) * p.part)::numeric(10, 3) AS pop_65_plus,
       p.geom::geometry(Point, 2154) AS geom
FROM poids p
JOIN socio.population_iris pi ON pi.code_iris = p.code_iris;

-- bâtiments en limite de commune hors des quartiers 2019 : quartier le plus proche
UPDATE socio.ana_population_batiment b
SET id_quartier = (SELECT q.id FROM ref.quartier q ORDER BY q.geom <-> b.geom LIMIT 1)
WHERE b.id_quartier IS NULL;

ALTER TABLE socio.ana_population_batiment ADD CONSTRAINT ana_population_batiment_pk PRIMARY KEY (cleabs);
CREATE INDEX ana_population_batiment_geom_gix ON socio.ana_population_batiment USING gist (geom);
CREATE INDEX ana_population_batiment_quartier_idx ON socio.ana_population_batiment (id_quartier);

COMMENT ON TABLE socio.ana_population_batiment IS
  'Analyse (Phase 4) – population estimée par bâtiment d''habitation de Montreuil : population IRIS 2023 (INSEE) répartie '
  'au prorata de la surface de plancher estimée (BD TOPO). Estimation statistique, pas un comptage : à n''utiliser qu''agrégée.';
COMMENT ON COLUMN socio.ana_population_batiment.cleabs IS 'Identifiant du bâtiment BD TOPO';
COMMENT ON COLUMN socio.ana_population_batiment.code_iris IS 'IRIS contenant le point du bâtiment';
COMMENT ON COLUMN socio.ana_population_batiment.id_quartier IS 'Quartier (point représentatif ; quartier le plus proche en limite de commune)';
COMMENT ON COLUMN socio.ana_population_batiment.niveaux IS 'Nombre de niveaux retenu : nb_etages, sinon hauteur / 3 m, sinon 1';
COMMENT ON COLUMN socio.ana_population_batiment.surface_plancher_m2 IS 'Surface de plancher estimée (emprise × niveaux), m²';
COMMENT ON COLUMN socio.ana_population_batiment.population IS 'Population estimée (habitants, décimale)';
COMMENT ON COLUMN socio.ana_population_batiment.pop_6_17 IS 'Population estimée de 6 à 17 ans';
COMMENT ON COLUMN socio.ana_population_batiment.pop_65_plus IS 'Population estimée de 65 ans et plus';
COMMENT ON COLUMN socio.ana_population_batiment.geom IS 'Point représentatif du bâtiment (Lambert-93)';

DO $$
DECLARE
  v_iris numeric; v_bati numeric; v_perdus int;
BEGIN
  SELECT sum(pi.population) INTO v_iris FROM socio.population_iris pi JOIN ref.iris i USING (code_iris) WHERE i.code_insee = '93048';
  SELECT sum(population) INTO v_bati FROM socio.ana_population_batiment;
  SELECT count(*) INTO v_perdus FROM socio.population_iris pi JOIN ref.iris i USING (code_iris)
  WHERE i.code_insee = '93048' AND pi.population > 0
    AND NOT EXISTS (SELECT 1 FROM socio.ana_population_batiment b WHERE b.code_iris = pi.code_iris);
  RAISE NOTICE 'population répartie : % habitants sur % (IRIS de Montreuil), % IRIS peuplé(s) sans bâtiment d''habitation',
    round(v_bati), round(v_iris), v_perdus;
  IF abs(v_bati - v_iris) > 1 THEN
    RAISE NOTICE 'ATTENTION écart de répartition de % habitants', round(v_iris - v_bati);
  END IF;
END $$;
