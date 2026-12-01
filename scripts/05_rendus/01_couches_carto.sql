-- Couches d'habillage cartographique (Phase 5) : schéma carto, recalculé à chaque exécution.
-- Elles reproduisent le fond des cartes du service (filaire noir des bords de chaussée, noms de rues,
-- bâtiments d'équipement en noir) à partir de données ouvertes.
-- Sources : IGN BD TOPO (tronçons de route, bâtiments) et ADMIN EXPRESS, Licence Ouverte 2.0 ;
-- annuaire de l'Éducation nationale et Data ES (Licence Ouverte 2.0).
-- Projet personnel – démonstration.
-- Reproductibilité : chaque union reçoit ses objets dans un ordre fixé (cleabs) et chaque numérotation suit un tri
-- explicite. Sans cela, le résultat suit l'ordre physique des lignes, qui change d'une base à l'autre, et QGIS place
-- autrement certaines étiquettes.
BEGIN;

CREATE SCHEMA IF NOT EXISTS carto;
COMMENT ON SCHEMA carto IS 'Couches d''habillage cartographique dérivées (Phase 5), recalculées par scripts/05_rendus. Projet personnel – démonstration.';

-- Cadre de travail : la commune et 1 500 m autour, assez pour remplir une page A4 au 1/18 000.
DROP TABLE IF EXISTS carto.cadre CASCADE;
CREATE TABLE carto.cadre AS
SELECT 'montreuil'::text AS code, ST_Buffer(geom, 1500)::geometry(Polygon, 2154) AS geom
FROM ref.emprise WHERE code = 'montreuil';

-- 1. Chaussées : tampon d'une demi-largeur autour de chaque tronçon routier en surface.
--    Largeur BD TOPO, ou valeur par défaut selon la nature quand elle manque (22 % des tronçons) ;
--    3 m au minimum. Sentiers, chemins et escaliers exclus ; tronçons souterrains exclus.
DROP TABLE IF EXISTS carto.chaussee CASCADE;
CREATE TABLE carto.chaussee AS
SELECT row_number() OVER (ORDER BY ST_AsBinary(d.geom))::int AS id, d.geom::geometry(Polygon, 2154) AS geom
FROM (
  SELECT (ST_Dump(ST_Union(ST_Buffer(t.geom,
            greatest(coalesce(t.largeur_chaussee_m,
                              CASE t.nature WHEN 'Route à 2 chaussées' THEN 7 WHEN 'Rond-point' THEN 8
                                            WHEN 'Type autoroutier' THEN 12 WHEN 'Bretelle' THEN 6 ELSE 5 END), 3) / 2.0,
            'quad_segs=4') ORDER BY t.cleabs))).geom
  FROM voirie.troncon_route t JOIN carto.cadre c ON ST_Intersects(t.geom, c.geom)
  WHERE t.nature IN ('Route à 1 chaussée', 'Route à 2 chaussées', 'Rond-point', 'Bretelle', 'Type autoroutier', 'Route empierrée')
    AND t.position_sol >= 0
) d
ORDER BY id;
CREATE INDEX ON carto.chaussee USING gist (geom);
COMMENT ON TABLE carto.chaussee IS 'Emprise des chaussées : tampon de demi-largeur autour des tronçons BD TOPO (IGN, Licence Ouverte 2.0). Habillage cartographique, pas une donnée de voirie.';

-- 2. Bords de chaussée : contour des chaussées, coupé à la limite communale (noir dans Montreuil, gris au-delà).
DROP TABLE IF EXISTS carto.bord_chaussee CASCADE;
CREATE TABLE carto.bord_chaussee AS
WITH b AS (SELECT id, ST_Boundary(geom) AS g FROM carto.chaussee),
     m AS (SELECT geom FROM ref.emprise WHERE code = 'montreuil'),
     z AS (
       SELECT 'montreuil'::text AS zone, ST_Intersection(b.g, m.geom) AS g FROM b, m WHERE ST_Intersects(b.g, m.geom)
       UNION ALL
       SELECT 'voisinage', ST_Difference(b.g, m.geom) FROM b, m)
SELECT row_number() OVER (ORDER BY zone, ST_AsBinary(d.geom))::int AS id, zone, d.geom::geometry(LineString, 2154) AS geom
FROM z CROSS JOIN LATERAL ST_Dump(ST_CollectionExtract(z.g, 2)) d
WHERE ST_Length(d.geom) > 0.5
ORDER BY id;
CREATE INDEX ON carto.bord_chaussee USING gist (geom);
COMMENT ON TABLE carto.bord_chaussee IS 'Filaire des bords de chaussée (fond des cartes « Ville ») ; zone = montreuil ou voisinage. Dérivé de la BD TOPO (IGN, Licence Ouverte 2.0).';

-- 3. Noms de voies : tronçons fusionnés par nom, pour l'étiquetage le long des voies.
DROP TABLE IF EXISTS carto.nom_voie CASCADE;
CREATE TABLE carto.nom_voie AS
WITH s AS (
  SELECT coalesce(t.nom_voie_gauche, t.nom_voie_droite) AS nom, t.importance, t.cleabs, t.geom
  FROM voirie.troncon_route t JOIN ref.emprise m ON m.code = 'montreuil' AND ST_Intersects(t.geom, m.geom)
  WHERE coalesce(t.nom_voie_gauche, t.nom_voie_droite) IS NOT NULL AND t.position_sol >= 0
    AND t.nature IN ('Route à 1 chaussée', 'Route à 2 chaussées', 'Rond-point', 'Bretelle', 'Type autoroutier', 'Route empierrée'))
SELECT row_number() OVER (ORDER BY x.nom, ST_AsBinary(x.geom))::int AS id, x.nom, x.importance,
       round(ST_Length(x.geom)::numeric, 1) AS longueur_m, x.geom::geometry(LineString, 2154) AS geom
FROM (SELECT nom, min(importance) AS importance, (ST_Dump(ST_LineMerge(ST_Union(geom ORDER BY cleabs)))).geom AS geom
      FROM s GROUP BY nom) x
ORDER BY id;
CREATE INDEX ON carto.nom_voie USING gist (geom);
COMMENT ON TABLE carto.nom_voie IS 'Voies fusionnées par nom pour l''étiquetage (noms BD TOPO, IGN, Licence Ouverte 2.0).';

-- 4. Noms des communes voisines : placés par scripts/05_rendus/03_cartes_qgis.py, carte par carte, dans la
--    partie libre de chaque mise en page (cartes/donnees/etiquettes_communes_voisines.gpkg).
DROP TABLE IF EXISTS carto.etiquette_commune CASCADE;

-- 5. Bâtiments d'équipement public, dessinés en noir comme sur la carte du service : pour chaque établissement
--    scolaire ou équipement sportif couvert, le bâtiment de plus de 150 m² le plus proche, à 30 m au plus
--    (les points de l'annuaire sont souvent placés à l'adresse, sur le trottoir).
DROP TABLE IF EXISTS carto.batiment_equipement CASCADE;
CREATE TABLE carto.batiment_equipement AS
WITH e AS (
  SELECT 'Établissement scolaire'::text AS type, geom FROM equipements.etablissement_scolaire
  UNION ALL
  SELECT 'Équipement sportif couvert', geom FROM equipements.equipement_sportif WHERE nature = 'Intérieur')
SELECT DISTINCT ON (b.cleabs) b.cleabs, e.type, b.geom::geometry(MultiPolygon, 2154) AS geom
FROM e
CROSS JOIN LATERAL (SELECT b.cleabs, b.geom FROM ref.batiment b
                    WHERE b.surface_m2 >= 150 AND ST_DWithin(b.geom, e.geom, 30)
                    ORDER BY b.geom <-> e.geom LIMIT 1) b
JOIN ref.emprise m ON m.code = 'montreuil' AND ST_Intersects(b.geom, m.geom)
ORDER BY b.cleabs, e.type;
CREATE INDEX ON carto.batiment_equipement USING gist (geom);
COMMENT ON TABLE carto.batiment_equipement IS 'Bâtiments d''écoles, collèges, lycées et équipements sportifs couverts (BD TOPO, annuaire de l''Éducation nationale, Data ES ; Licence Ouverte 2.0).';

-- 6. Masques : tout ce qui est hors de la commune ou du territoire, pour estomper le fond hors du sujet.
DROP TABLE IF EXISTS carto.masque CASCADE;
CREATE TABLE carto.masque AS
SELECT code, ST_Multi(ST_Difference(ST_Buffer(geom, 6000), geom))::geometry(MultiPolygon, 2154) AS geom
FROM ref.emprise WHERE code IN ('montreuil', 'est_ensemble');
COMMENT ON TABLE carto.masque IS 'Masque extérieur à la commune (code montreuil) ou au territoire (code est_ensemble), pour l''estompage.';

-- 7. Quartiers avec indicateurs, couverture de l'atlas QGIS (une page par quartier).
DROP TABLE IF EXISTS carto.atlas_quartier CASCADE;
CREATE TABLE carto.atlas_quartier AS
SELECT q.id, q.nom, q.antenne, round(q.surface_ha::numeric, 1) AS surface_ha,
       round(coalesce(p.population, 0)::numeric) AS population,
       coalesce(v.km, 0) AS km_cyclables,
       coalesce(a.nb, 0) AS accidents_2021_2025,
       coalesce(a.graves, 0) AS tues_hospitalises,
       q.geom::geometry(MultiPolygon, 2154) AS geom
FROM ref.quartier q
LEFT JOIN (SELECT id_quartier, sum(population) AS population FROM socio.ana_population_batiment GROUP BY 1) p ON p.id_quartier = q.id
LEFT JOIN (SELECT q2.id, round((sum(ST_Length(ST_Intersection(c.geom, q2.geom))) / 1000)::numeric, 1) AS km
           FROM mobilite.amenagement_cyclable c JOIN ref.quartier q2 ON ST_Intersects(c.geom, q2.geom)
           WHERE c.categorie <> 'AUCUN' GROUP BY q2.id) v ON v.id = q.id
LEFT JOIN (SELECT id_quartier, count(*) AS nb,
                  sum(nb_pietons_tues_hospitalises + nb_cyclistes_tues_hospitalises) AS graves
           FROM mobilite.ana_accident_mode_actif GROUP BY 1) a ON a.id_quartier = q.id
ORDER BY q.id;
COMMENT ON TABLE carto.atlas_quartier IS 'Couverture de l''atlas des 14 quartiers : linéaire cyclable (Geovelo d''après OSM, ODbL), accidents piéton ou vélo 2021-2025 (BAAC, Licence Ouverte 2.0), population 2023 (INSEE).';

-- 8. Bâtiments d'habitation avec leur classe de distance à pied à l'espace vert public le plus proche (cas 3),
--    sous forme de polygones pour la carte imprimée (le résultat d'analyse est stocké en points).
DROP TABLE IF EXISTS carto.batiment_acces_ev CASCADE;
CREATE TABLE carto.batiment_acces_ev AS
SELECT a.cleabs, left(a.classe, 1)::int AS classe, a.classe AS libelle_classe, round(a.dist_ev_m)::int AS dist_m,
       a.population, ST_Multi(b.geom)::geometry(MultiPolygon, 2154) AS geom
FROM espaces_verts.ana_acces_ev_batiment a JOIN ref.batiment b USING (cleabs)
WHERE a.population > 0;
CREATE INDEX ON carto.batiment_acces_ev USING gist (geom);
COMMENT ON TABLE carto.batiment_acces_ev IS 'Bâtiments d''habitation et classe de distance à pied à un espace vert public (cas d''usage 3 ; dérivé d''OSM, ODbL).';

-- 9. Équipements sportifs de pratique libre retenus au cas 4 (même filtre que scripts/04_analyses/06_sport.sql).
DROP TABLE IF EXISTS carto.equipement_sport_libre CASCADE;
CREATE TABLE carto.equipement_sport_libre AS
SELECT s.equip_numero, s.equip_nom, s.type_equipement, s.geom::geometry(Point, 2154) AS geom
FROM equipements.equipement_sportif s
JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(e.geom, s.geom)
WHERE s.acces_libre AND s.type_equipement IN ('1701', '2901', '2905', '2802', '2128', '804', '2603', '1301', '1101');
COMMENT ON TABLE carto.equipement_sport_libre IS 'Équipements sportifs en accès libre retenus au cas d''usage 4 (Data ES, ministère des Sports, Licence Ouverte 2.0).';

-- Clés primaires : QGIS en a besoin pour identifier les objets des couches PostGIS.
ALTER TABLE carto.cadre ADD PRIMARY KEY (code);
ALTER TABLE carto.chaussee ADD PRIMARY KEY (id);
ALTER TABLE carto.bord_chaussee ADD PRIMARY KEY (id);
ALTER TABLE carto.nom_voie ADD PRIMARY KEY (id);
ALTER TABLE carto.batiment_equipement ADD PRIMARY KEY (cleabs);
ALTER TABLE carto.masque ADD PRIMARY KEY (code);
ALTER TABLE carto.atlas_quartier ADD PRIMARY KEY (id);
ALTER TABLE carto.batiment_acces_ev ADD PRIMARY KEY (cleabs);
ALTER TABLE carto.equipement_sport_libre ADD PRIMARY KEY (equip_numero);

COMMIT;
