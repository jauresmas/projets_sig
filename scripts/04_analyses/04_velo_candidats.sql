-- =====================================================================================
-- Phase 4 — 04 Cas d'usage 2, suite : tronçons cyclables candidats, classés pour une aide à la décision
-- cibles : mobilite.ana_velo_candidat
--
-- À lancer après 04_velo.sql (réseaux, chaînons, desserte des pôles, accidents) et 01 (population au bâtiment).
-- Deux familles, classées séparément parce qu'elles ne se comparent pas (quelques mètres contre un boulevard) :
--  * chaînon manquant : les chaînons de ana_discontinuite_cyclable qui touchent Montreuil. Plusieurs chaînons suivent
--    souvent les mêmes rues (un réseau morcelé donne une paire par fragment) : ceux qui se touchent ou se recouvrent
--    (à 2 m) forment un seul candidat, dont la longueur est celle de leur union, sans double compte ;
--  * axe sans aménagement : voie principale BD TOPO de Montreuil (importance 1 à 3, hors autoroutes et bretelles,
--    au sol, publique) sans aménagement cyclable structurant à 15 m ni chaînon déjà proposé. Les morceaux d'une même
--    voie distants de 40 m au plus sont réunis (deux chaussées d'un boulevard, coupures aux carrefours aménagés) ;
--    un axe est retenu s'il mesure 100 m au moins (une chaussée séparée compte pour moitié).
-- Six critères, ramenés entre 0 et 1 par rang centile dans la famille (0 ou 1 pour les deux derniers) :
--   continuité 30 : km de réseau structurant existant raccordé (réseaux à 20 m, plus les deux réseaux d'un chaînon) ;
--   sécurité   25 : accidents impliquant un vélo à 20 m, 2021-2025 (BAAC) ;
--   habitants  20 : population estimée à 300 m (socio.ana_population_batiment) ;
--   pôles      15 : écoles, collèges, lycées et gares à desserte vélo insuffisante ou partielle à 300 m ;
--   QPV         5 : touche un quartier prioritaire de la politique de la ville (2024) ;
--   VIF         5 : à 500 m au plus d'une ligne du réseau Vélo Île-de-France.
-- Score sur 100. Sensibilité : rang avec des poids égaux, avec la sécurité d'abord (20/40/20/10/5/5) et sans les
-- accidents (40/0/30/20/5/5). Un candidat est « stable » s'il reste dans les 5 premiers de sa famille dans les
-- quatre jeux de poids : ce sont les cinq mis en avant par famille sur les cartes. Un seuil de 10 ne testerait presque
-- rien pour une famille de 14 axes.
-- Faisabilité, non notée : gestionnaire (route départementale ou Ville) et largeur de chaussée BD TOPO (indicative).
-- Limites : pas croisé par script avec le Plan vélo 2023-2026 (publié en PDF seulement ; comparaison manuelle dans
-- JOURNAL.md, 05/12/2026), ni avec des comptages, le stationnement ou les lignes de bus. C'est une aide à la
-- décision, pas une liste de travaux.
-- Projet personnel – démonstration.
-- =====================================================================================

CREATE TEMP TABLE commune ON COMMIT DROP AS SELECT geom FROM ref.commune WHERE code_insee = '93048';

CREATE TEMP TABLE reseau ON COMMIT DROP AS
SELECT composante, longueur_composante_km::float AS km, geom FROM mobilite.ana_continuite_cyclable;
CREATE INDEX ON reseau USING gist (geom);

-- ------------------------------------------------------------------ candidats : chaînons manquants
CREATE TEMP TABLE candidat (
  id_source text PRIMARY KEY,
  famille text NOT NULL,
  nature text NOT NULL,
  voie text NOT NULL,
  longueur_m float NOT NULL,
  nb_chainons int NOT NULL,
  composantes int[] NOT NULL,
  geom geometry(MultiLineString, 2154) NOT NULL
) ON COMMIT DROP;

CREATE TEMP TABLE chainon ON COMMIT DROP AS
SELECT d.id, coalesce(d.voie, 'Voie sans nom') AS voie, d.comp_a, d.comp_b, d.geom,
       ST_ClusterDBSCAN(d.geom, eps := 2, minpoints := 1) OVER () AS groupe
FROM mobilite.ana_discontinuite_cyclable d, commune c
WHERE ST_Intersects(c.geom, d.geom);

INSERT INTO candidat
SELECT 'chainons:' || string_agg(ch.id::text, ',' ORDER BY ch.id), 'Chaînon manquant',
       CASE WHEN ST_Length(ST_Union(ch.geom)) < 30 THEN 'Coupure en carrefour (moins de 30 m)'
            ELSE 'Liaison à créer (30 m ou plus)' END,
       (SELECT string_agg(t.voie, ' / ' ORDER BY t.l DESC, t.voie)
        FROM (SELECT c2.voie, sum(ST_Length(c2.geom)) AS l FROM chainon c2 WHERE c2.groupe = ch.groupe
              GROUP BY c2.voie ORDER BY 2 DESC, 1 LIMIT 2) t),
       ST_Length(ST_Union(ch.geom)), count(*),
       array_agg(DISTINCT ch.comp_a) || array_agg(DISTINCT ch.comp_b),
       ST_Multi(ST_CollectionExtract(ST_Union(ch.geom), 2))
FROM chainon ch
GROUP BY ch.groupe;

-- ------------------------------------------------------------------ candidats : axes sans aménagement
CREATE TEMP TABLE retire ON COMMIT DROP AS
SELECT ST_Union(geom) AS geom FROM (
  SELECT ST_Buffer(r.geom, 15) AS geom FROM reseau r, commune c WHERE ST_DWithin(r.geom, c.geom, 100)
  UNION ALL
  SELECT ST_Buffer(geom, 15) FROM candidat
) x;

CREATE TEMP TABLE morceau ON COMMIT DROP AS
SELECT coalesce(r.nom_voie_gauche, r.nom_voie_droite, r.nom_collaboratif, r.numero_route || ' (voie sans nom)',
                'Voie sans nom') AS voie, r.nature,
       (ST_Dump(ST_CollectionExtract(ST_Difference(r.geom, x.geom), 2))).geom AS geom
FROM voirie.troncon_route r, retire x
WHERE r.importance IN ('1', '2', '3') AND r.nature IN ('Route à 1 chaussée', 'Route à 2 chaussées', 'Rond-point')
  AND r.position_sol = 0 AND NOT coalesce(r.prive, false) AND NOT coalesce(r.fictif, false)
  AND '93048' IN (r.code_insee_gauche, r.code_insee_droite);

-- une chaussée sans nom qui longe une voie nommée (plus de la moitié de sa longueur à 20 m) prend son nom
UPDATE morceau m SET voie = (
  SELECT n.voie FROM morceau n
  WHERE n.voie NOT LIKE '%oie sans nom%' AND ST_DWithin(n.geom, m.geom, 20)
  ORDER BY ST_Length(ST_Intersection(m.geom, ST_Buffer(n.geom, 20))) DESC LIMIT 1)
WHERE m.voie LIKE '%oie sans nom%' AND EXISTS (
  SELECT 1 FROM morceau n
  WHERE n.voie NOT LIKE '%oie sans nom%' AND ST_DWithin(n.geom, m.geom, 20)
    AND ST_Length(ST_Intersection(m.geom, ST_Buffer(n.geom, 20))) > 0.5 * ST_Length(m.geom));

INSERT INTO candidat
SELECT 'axe:' || g.voie || ':' || g.grappe, 'Axe sans aménagement', 'Voie principale sans aménagement structurant',
       g.voie, sum(ST_Length(g.geom) * CASE WHEN g.nature = 'Route à 2 chaussées' THEN 0.5 ELSE 1 END), 0,
       '{}', ST_Multi(ST_CollectionExtract(ST_Union(g.geom), 2))
FROM (SELECT m.*, ST_ClusterDBSCAN(m.geom, eps := 40, minpoints := 1) OVER (PARTITION BY m.voie) AS grappe
      FROM morceau m) g
GROUP BY g.voie, g.grappe
HAVING sum(ST_Length(g.geom) * CASE WHEN g.nature = 'Route à 2 chaussées' THEN 0.5 ELSE 1 END) >= 100;

-- ------------------------------------------------------------------ critères et faisabilité
CREATE TEMP TABLE critere ON COMMIT DROP AS
SELECT c.*,
  (SELECT coalesce(sum(x.km), 0) FROM (
     SELECT DISTINCT r.composante, r.km FROM reseau r
     WHERE r.composante = ANY (c.composantes) OR ST_DWithin(r.geom, c.geom, 20)) x) AS reseau_km,
  (SELECT count(*) FROM mobilite.ana_accident_mode_actif a
   WHERE a.mode_actif <> 'Piéton' AND ST_DWithin(a.geom, c.geom, 20))::int AS accidents_velo,
  (SELECT coalesce(sum(b.population), 0) FROM socio.ana_population_batiment b
   WHERE ST_DWithin(b.geom, c.geom, 300))::float AS habitants_300m,
  (SELECT count(*) FROM mobilite.ana_desserte_pole p
   WHERE p.desserte <> 'Bonne' AND ST_DWithin(p.geom, c.geom, 300))::int AS poles_300m,
  EXISTS (SELECT 1 FROM ref.qpv q WHERE ST_Intersects(q.geom, c.geom)) AS qpv,
  EXISTS (SELECT 1 FROM mobilite.itineraire_vif v WHERE ST_DWithin(v.geom, c.geom, 500)) AS proche_vif,
  f.part_rd, f.largeur_m
FROM candidat c
CROSS JOIN LATERAL (
  SELECT sum(l) FILTER (WHERE r.classement_administratif = 'Départementale') / nullif(sum(l), 0) AS part_rd,
         sum(l * r.largeur_chaussee_m) FILTER (WHERE r.largeur_chaussee_m > 0)
           / nullif(sum(l) FILTER (WHERE r.largeur_chaussee_m > 0), 0) AS largeur_m
  FROM voirie.troncon_route r
  CROSS JOIN LATERAL (SELECT ST_Length(ST_Intersection(c.geom, ST_Buffer(r.geom, 2))) AS l) i
  WHERE ST_DWithin(r.geom, c.geom, 2) AND r.position_sol = 0 AND i.l > 0
) f;

CREATE TEMP TABLE note ON COMMIT DROP AS
SELECT k.*, s.ref, s.egal, s.secu, s.sans_acc
FROM (
  SELECT c.*,
    percent_rank() OVER (PARTITION BY famille ORDER BY reseau_km) AS n_c,
    percent_rank() OVER (PARTITION BY famille ORDER BY accidents_velo) AS n_s,
    percent_rank() OVER (PARTITION BY famille ORDER BY habitants_300m) AS n_h,
    percent_rank() OVER (PARTITION BY famille ORDER BY poles_300m) AS n_p
  FROM critere c
) k
CROSS JOIN LATERAL (SELECT
  30 * k.n_c + 25 * k.n_s + 20 * k.n_h + 15 * k.n_p + 5 * k.qpv::int + 5 * k.proche_vif::int AS ref,
  100 * (k.n_c + k.n_s + k.n_h + k.n_p + k.qpv::int + k.proche_vif::int) / 6 AS egal,
  20 * k.n_c + 40 * k.n_s + 20 * k.n_h + 10 * k.n_p + 5 * k.qpv::int + 5 * k.proche_vif::int AS secu,
  40 * k.n_c + 30 * k.n_h + 20 * k.n_p + 5 * k.qpv::int + 5 * k.proche_vif::int AS sans_acc) s;

-- ------------------------------------------------------------------ table de résultat
DROP TABLE IF EXISTS mobilite.ana_velo_candidat CASCADE;
CREATE TABLE mobilite.ana_velo_candidat AS
WITH r AS (
  SELECT n.*,
    row_number() OVER (PARTITION BY famille ORDER BY ref DESC, longueur_m, id_source) AS rang,
    row_number() OVER (PARTITION BY famille ORDER BY egal DESC, longueur_m, id_source) AS rang_poids_egaux,
    row_number() OVER (PARTITION BY famille ORDER BY secu DESC, longueur_m, id_source) AS rang_securite,
    row_number() OVER (PARTITION BY famille ORDER BY sans_acc DESC, longueur_m, id_source) AS rang_sans_accidents
  FROM note n
)
SELECT CASE famille WHEN 'Chaînon manquant' THEN 'C' ELSE 'A' END || lpad(rang::text, 2, '0') AS id,
       famille, rang::int, nature,
       CASE WHEN voie <> 'Voie sans nom' THEN voie
            ELSE coalesce((SELECT t.numero_route || ' (voie sans nom)' FROM voirie.troncon_route t
                           WHERE t.numero_route IS NOT NULL AND ST_DWithin(t.geom, r.geom, 5)
                           ORDER BY t.geom <-> ST_PointOnSurface(r.geom) LIMIT 1), voie) END AS voie,
       ref.quartier_de(ST_PointOnSurface(geom)) AS id_quartier,
       round(longueur_m::numeric) AS longueur_m, nb_chainons,
       CASE WHEN part_rd > 0.5 THEN 'Département (route départementale)' ELSE 'Ville' END AS gestionnaire,
       round(largeur_m::numeric, 1) AS largeur_chaussee_m,
       round(reseau_km::numeric, 2) AS reseau_km, accidents_velo, round(habitants_300m)::int AS habitants_300m,
       poles_300m, qpv, proche_vif,
       round(ref::numeric)::int AS score,
       rang_poids_egaux::int, rang_securite::int, rang_sans_accidents::int,
       greatest(rang, rang_poids_egaux, rang_securite, rang_sans_accidents) <= 5 AS stable,
       id_source,
       geom::geometry(MultiLineString, 2154) AS geom
FROM r;

ALTER TABLE mobilite.ana_velo_candidat ADD CONSTRAINT ana_velo_candidat_pk PRIMARY KEY (id);
CREATE INDEX ana_velo_candidat_geom_gix ON mobilite.ana_velo_candidat USING gist (geom);
COMMENT ON TABLE mobilite.ana_velo_candidat IS
  'Analyse (Phase 4, cas 2, suite) – tronçons cyclables candidats de Montreuil, classés par famille (chaînon manquant, '
  'axe sans aménagement) selon six critères pondérés : continuité 30, sécurité 25, habitants 20, pôles 15, QPV 5, VIF 5. '
  'Aide à la décision à valider par le service : non croisé avec le Plan vélo 2023-2026 ni avec des comptages. '
  'Sources : Geovelo (ODbL), IGN BD TOPO, ONISR, INSEE, Éducation nationale, ANCT, Île-de-France Mobilités / Région (LO 2.0).';
COMMENT ON COLUMN mobilite.ana_velo_candidat.id IS 'C = chaînon manquant, A = axe sans aménagement, suivi du rang dans la famille';
COMMENT ON COLUMN mobilite.ana_velo_candidat.famille IS 'Chaînon manquant ou Axe sans aménagement (classées séparément)';
COMMENT ON COLUMN mobilite.ana_velo_candidat.rang IS 'Rang dans la famille avec les poids de référence (1 = priorité la plus forte)';
COMMENT ON COLUMN mobilite.ana_velo_candidat.nature IS 'Coupure en carrefour, liaison à créer, ou voie principale sans aménagement structurant';
COMMENT ON COLUMN mobilite.ana_velo_candidat.voie IS 'Nom de la voie (BD TOPO)';
COMMENT ON COLUMN mobilite.ana_velo_candidat.id_quartier IS 'Quartier d''un point du tronçon (ref.quartier)';
COMMENT ON COLUMN mobilite.ana_velo_candidat.longueur_m IS 'Longueur à aménager, m (union des chaînons sans double compte ; une chaussée séparée compte pour moitié)';
COMMENT ON COLUMN mobilite.ana_velo_candidat.nb_chainons IS 'Chaînons de ana_discontinuite_cyclable regroupés dans le candidat (0 pour un axe)';
COMMENT ON COLUMN mobilite.ana_velo_candidat.gestionnaire IS 'Département si plus de la moitié du tronçon suit une route départementale, sinon Ville';
COMMENT ON COLUMN mobilite.ana_velo_candidat.largeur_chaussee_m IS 'Largeur de chaussée moyenne BD TOPO, m (indicative, souvent absente)';
COMMENT ON COLUMN mobilite.ana_velo_candidat.reseau_km IS 'Critère continuité : km de réseau structurant existant raccordé';
COMMENT ON COLUMN mobilite.ana_velo_candidat.accidents_velo IS 'Critère sécurité : accidents impliquant un vélo à 20 m, 2021-2025';
COMMENT ON COLUMN mobilite.ana_velo_candidat.habitants_300m IS 'Critère habitants : population estimée à 300 m';
COMMENT ON COLUMN mobilite.ana_velo_candidat.poles_300m IS 'Critère pôles : établissements et gares à desserte insuffisante ou partielle à 300 m';
COMMENT ON COLUMN mobilite.ana_velo_candidat.qpv IS 'Critère équité : touche un quartier prioritaire';
COMMENT ON COLUMN mobilite.ana_velo_candidat.proche_vif IS 'Critère réseau régional : à 500 m au plus d''une ligne Vélo Île-de-France';
COMMENT ON COLUMN mobilite.ana_velo_candidat.score IS 'Score sur 100 avec les poids de référence (rangs centiles dans la famille)';
COMMENT ON COLUMN mobilite.ana_velo_candidat.rang_poids_egaux IS 'Rang dans la famille si les six critères pèsent autant';
COMMENT ON COLUMN mobilite.ana_velo_candidat.rang_securite IS 'Rang dans la famille avec la sécurité d''abord (20/40/20/10/5/5)';
COMMENT ON COLUMN mobilite.ana_velo_candidat.rang_sans_accidents IS 'Rang dans la famille sans le critère accidents (40/0/30/20/5/5)';
COMMENT ON COLUMN mobilite.ana_velo_candidat.stable IS 'Vrai si le candidat reste dans les 5 premiers de sa famille dans les quatre jeux de poids';
COMMENT ON COLUMN mobilite.ana_velo_candidat.id_source IS 'Origine : chainons:<id de ana_discontinuite_cyclable, …> ou axe:<voie>:<groupe>';
COMMENT ON COLUMN mobilite.ana_velo_candidat.geom IS 'Tracé à aménager (Lambert-93)';

DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT famille, count(*) AS n, round(sum(longueur_m) / 1000, 1) AS km, count(*) FILTER (WHERE stable) AS stables,
                  count(*) FILTER (WHERE gestionnaire LIKE 'Département%') AS rd
           FROM mobilite.ana_velo_candidat GROUP BY 1 ORDER BY 1 LOOP
    RAISE NOTICE '% : % candidats (% km), % stables dans le top 5, % sur route départementale', r.famille, r.n, r.km, r.stables, r.rd;
  END LOOP;
  FOR r IN SELECT id, voie, score, longueur_m, stable FROM mobilite.ana_velo_candidat WHERE rang <= 5 ORDER BY id LOOP
    RAISE NOTICE '% % : score %, % m%', r.id, r.voie, r.score, r.longueur_m, CASE WHEN r.stable THEN ', stable' ELSE '' END;
  END LOOP;
  IF (SELECT count(DISTINCT famille) FROM mobilite.ana_velo_candidat) < 2 THEN
    RAISE NOTICE 'ATTENTION une famille de candidats est vide';
  END IF;
END $$;
