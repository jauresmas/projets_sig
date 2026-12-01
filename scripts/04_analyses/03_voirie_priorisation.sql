-- =====================================================================================
-- Phase 4 — 03 Cas d'usage 1 : patrimoine de voirie et priorisation des travaux
-- cibles : voirie.ana_lineaire_voirie, voirie.ana_priorite_troncon_fictif, voirie.ana_priorite_quartier_fictif
--
-- 1) Linéaire RÉEL par quartier, hiérarchie de la Ville et domanialité (BD TOPO) : données ouvertes.
-- 2) Priorisation : DONNÉES FICTIVES – démonstration, car elle repose sur l'état de chaussée simulé (02_…).
--    Matrice besoin × enjeu :
--      besoin = état simulé (1 très bon … 5 très dégradé) ;
--      enjeu (0 à 1, données réelles) = 0,35 hiérarchie (VSS 1 / VLQ 0,5) + 0,20 école à 100 m
--        + 0,15 arrêt de bus à 30 m ou gare à 100 m + 0,15 aménagement cyclable structurant à 10 m
--        + 0,15 accidents corporels 2021-2025 à 20 m (3 accidents ou plus = 1).
--    Classes : P1 urgente (état ≥ 4 et enjeu ≥ 0,5) ; P2 à programmer (état ≥ 4, ou état 3 et enjeu ≥ 0,5) ;
--      P3 à surveiller (état 3) ; sans besoin (état ≤ 2). Les tronçons déjà programmés ou en chantier et les routes
--      départementales (gérées par le Département) sont classés à part.
--    Score 0-100 pour trier à l'intérieur d'une classe : 60 % besoin + 40 % enjeu.
-- Projet personnel – démonstration.
-- =====================================================================================

-- ------------------------------------------------------------------ rattachements communs
CREATE TEMP TABLE tv ON COMMIT DROP AS
SELECT t.n_sq_tv, t.nom_voie, t.hierarchie_voie, t.classe_voie, t.niveau, t.longueur_m, t.geom,
       coalesce(t.id_quartier, (SELECT q.id FROM ref.quartier q ORDER BY q.geom <-> ST_LineInterpolatePoint(t.geom, 0.5) LIMIT 1)) AS id_quartier,
       coalesce((SELECT r.classement_administratif FROM voirie.troncon_route r
                 WHERE ST_DWithin(r.geom, ST_LineInterpolatePoint(t.geom, 0.5), 5)
                 ORDER BY r.geom <-> ST_LineInterpolatePoint(t.geom, 0.5) LIMIT 1), 'Non classée') AS domanialite
FROM voirie.troncon_voie t;

-- ------------------------------------------------------------------ 1) linéaire réel
DROP TABLE IF EXISTS voirie.ana_lineaire_voirie CASCADE;
CREATE TABLE voirie.ana_lineaire_voirie AS
SELECT tv.id_quartier, q.nom AS quartier, tv.hierarchie_voie, h.libelle AS hierarchie_libelle, tv.domanialite,
       count(*)::int AS nb_troncons, round(sum(tv.longueur_m) / 1000, 3) AS longueur_km
FROM tv JOIN ref.quartier q ON q.id = tv.id_quartier
JOIN voirie.dom_hierarchie_voie h ON h.code = tv.hierarchie_voie
GROUP BY 1, 2, 3, 4, 5;
ALTER TABLE voirie.ana_lineaire_voirie ADD CONSTRAINT ana_lineaire_voirie_pk PRIMARY KEY (id_quartier, hierarchie_voie, domanialite);
COMMENT ON TABLE voirie.ana_lineaire_voirie IS
  'Analyse (Phase 4, cas 1) – linéaire de voirie par quartier, hiérarchie de la Ville et domanialité BD TOPO. Données réelles '
  '(Montreuil Data / APUR, IGN BD TOPO, Licence Ouverte 2.0). Tronçon affecté au quartier de son milieu.';
COMMENT ON COLUMN voirie.ana_lineaire_voirie.id_quartier IS 'Quartier (ref.quartier) contenant le milieu du tronçon, ou le plus proche en limite de commune';
COMMENT ON COLUMN voirie.ana_lineaire_voirie.quartier IS 'Nom du quartier';
COMMENT ON COLUMN voirie.ana_lineaire_voirie.hierarchie_voie IS 'Hiérarchie de la voie (voirie.dom_hierarchie_voie)';
COMMENT ON COLUMN voirie.ana_lineaire_voirie.hierarchie_libelle IS 'Libellé de la hiérarchie';
COMMENT ON COLUMN voirie.ana_lineaire_voirie.domanialite IS 'Classement administratif du tronçon BD TOPO le plus proche (5 m) : Départementale, Autoroute, Non classée (voie communale ou privée)';
COMMENT ON COLUMN voirie.ana_lineaire_voirie.nb_troncons IS 'Nombre de tronçons de voie';
COMMENT ON COLUMN voirie.ana_lineaire_voirie.longueur_km IS 'Linéaire, km';

-- ------------------------------------------------------------------ 2) priorisation (FICTIF)
DROP TABLE IF EXISTS voirie.ana_priorite_troncon_fictif CASCADE;
CREATE TABLE voirie.ana_priorite_troncon_fictif AS
WITH releve AS (
  SELECT DISTINCT ON (n_sq_tv) n_sq_tv, etat_chaussee::int AS etat, date_releve
  FROM voirie.releve_etat_fictif ORDER BY n_sq_tv, date_releve DESC
),
programme AS (
  SELECT DISTINCT ON (n_sq_tv) n_sq_tv, statut, type_intervention, date_debut
  FROM voirie.intervention_fictif WHERE statut IN ('PROGRAMMEE', 'EN_COURS') ORDER BY n_sq_tv, date_debut
),
enjeux AS (
  SELECT tv.n_sq_tv,
    (SELECT count(*) FROM equipements.etablissement_scolaire e
      WHERE e.type_etablissement IN ('Ecole', 'Collège', 'Lycée') AND ST_DWithin(e.geom, tv.geom, 100))::int AS nb_ecoles_100m,
    (EXISTS (SELECT 1 FROM mobilite.arret_tc a WHERE ST_DWithin(a.geom, tv.geom, 30))
     OR EXISTS (SELECT 1 FROM mobilite.gare g WHERE ST_DWithin(g.geom, tv.geom, 100))) AS desserte_tc,
    EXISTS (SELECT 1 FROM mobilite.amenagement_cyclable c
            WHERE c.categorie IN ('PISTE', 'BANDE', 'BUS_VELO', 'VOIE_VERTE', 'VELORUE')
              AND ST_DWithin(c.geom, ST_LineInterpolatePoint(tv.geom, 0.5), 10)) AS amenagement_cyclable,
    (SELECT count(*) FROM mobilite.accident a WHERE ST_DWithin(a.geom, tv.geom, 20))::int AS nb_accidents_20m
  FROM tv
  WHERE tv.hierarchie_voie IN ('VSS', 'VLQ') AND tv.niveau IN ('SOL', 'PONT1')
),
calcul AS (
  SELECT tv.n_sq_tv, tv.nom_voie, tv.hierarchie_voie, tv.domanialite, tv.id_quartier, tv.longueur_m, r.etat, r.date_releve,
         e.nb_ecoles_100m, e.desserte_tc, e.amenagement_cyclable, e.nb_accidents_20m,
         p.statut AS statut_intervention, p.type_intervention, p.date_debut AS date_intervention,
         round((0.35 * CASE tv.hierarchie_voie WHEN 'VSS' THEN 1 ELSE 0.5 END
              + 0.20 * (e.nb_ecoles_100m > 0)::int + 0.15 * e.desserte_tc::int + 0.15 * e.amenagement_cyclable::int
              + 0.15 * least(e.nb_accidents_20m / 3.0, 1))::numeric, 3) AS enjeu,
         tv.geom
  FROM tv JOIN enjeux e USING (n_sq_tv) JOIN releve r USING (n_sq_tv)
  LEFT JOIN programme p USING (n_sq_tv)
)
SELECT c.n_sq_tv, c.nom_voie, c.hierarchie_voie, c.domanialite, c.id_quartier, c.longueur_m,
       c.etat AS etat_chaussee_fictif, c.date_releve, c.nb_ecoles_100m, c.desserte_tc, c.amenagement_cyclable, c.nb_accidents_20m,
       c.enjeu, round(100 * (0.6 * (c.etat - 1) / 4.0 + 0.4 * c.enjeu))::smallint AS score,
       CASE
         WHEN c.domanialite IN ('Départementale', 'Autoroute') THEN 'Gestion départementale ou nationale'
         WHEN c.statut_intervention IS NOT NULL THEN 'Déjà programmé ou en chantier'
         WHEN c.etat >= 4 AND c.enjeu >= 0.5 THEN 'P1 – urgente'
         WHEN c.etat >= 4 OR (c.etat = 3 AND c.enjeu >= 0.5) THEN 'P2 – à programmer'
         WHEN c.etat = 3 THEN 'P3 – à surveiller'
         ELSE 'Sans besoin'
       END AS priorite,
       c.statut_intervention, c.type_intervention, c.date_intervention,
       true AS donnee_fictive, 'DONNÉES FICTIVES – démonstration'::text AS mention,
       c.geom::geometry(LineString, 2154) AS geom
FROM calcul c;

ALTER TABLE voirie.ana_priorite_troncon_fictif ADD CONSTRAINT ana_priorite_troncon_fictif_pk PRIMARY KEY (n_sq_tv);
ALTER TABLE voirie.ana_priorite_troncon_fictif ADD CONSTRAINT ana_priorite_troncon_fictif_mention_ck
  CHECK (donnee_fictive AND mention = 'DONNÉES FICTIVES – démonstration');
CREATE INDEX ana_priorite_troncon_fictif_geom_gix ON voirie.ana_priorite_troncon_fictif USING gist (geom);
COMMENT ON TABLE voirie.ana_priorite_troncon_fictif IS
  'DONNÉES FICTIVES – démonstration. Analyse (Phase 4, cas 1) – priorité de travaux par tronçon : état de chaussée SIMULÉ '
  '× enjeux calculés sur données réelles (hiérarchie, écoles, transports, vélo, accidents). Méthode dans scripts/04_analyses/03_voirie_priorisation.sql.';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.n_sq_tv IS 'Identifiant du tronçon de voie (voirie.troncon_voie)';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.nom_voie IS 'Nom de voie';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.hierarchie_voie IS 'Hiérarchie de la voie (VSS structurante, VLQ locale)';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.domanialite IS 'Classement administratif BD TOPO (Départementale, Autoroute, Non classée)';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.id_quartier IS 'Quartier (ref.quartier)';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.longueur_m IS 'Longueur du tronçon, m';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.etat_chaussee_fictif IS 'FICTIF – état de chaussée simulé, 1 très bon à 5 très dégradé (voirie.dom_etat_chaussee)';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.date_releve IS 'FICTIF – date du relevé simulé';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.nb_ecoles_100m IS 'Écoles, collèges et lycées à moins de 100 m (annuaire de l''Éducation nationale)';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.desserte_tc IS 'Arrêt de transport collectif à moins de 30 m ou gare à moins de 100 m (IDFM)';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.amenagement_cyclable IS 'Aménagement cyclable structurant (piste, bande, couloir bus-vélo, voie verte, vélorue) à moins de 10 m du milieu du tronçon';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.nb_accidents_20m IS 'Accidents corporels 2021-2025 à moins de 20 m (BAAC)';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.enjeu IS 'Indice d''enjeu 0-1 (données réelles, pondération dans l''en-tête du script)';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.score IS 'FICTIF – score 0-100 = 60 % besoin (état simulé) + 40 % enjeu';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.priorite IS 'FICTIF – classe de priorité (matrice état × enjeu)';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.statut_intervention IS 'FICTIF – intervention déjà programmée ou en cours';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.type_intervention IS 'FICTIF – type de cette intervention';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.date_intervention IS 'FICTIF – date de début de cette intervention';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.donnee_fictive IS 'Toujours vrai : table construite sur des données simulées';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.mention IS 'Mention obligatoire « DONNÉES FICTIVES – démonstration »';
COMMENT ON COLUMN voirie.ana_priorite_troncon_fictif.geom IS 'Géométrie du tronçon (Lambert-93)';

DROP TABLE IF EXISTS voirie.ana_priorite_quartier_fictif CASCADE;
CREATE TABLE voirie.ana_priorite_quartier_fictif AS
SELECT q.id AS id_quartier, q.nom AS quartier,
       round(sum(p.longueur_m) / 1000, 2) AS longueur_km,
       round(sum(p.longueur_m) FILTER (WHERE p.priorite = 'P1 – urgente') / 1000, 2) AS p1_km,
       round(sum(p.longueur_m) FILTER (WHERE p.priorite = 'P2 – à programmer') / 1000, 2) AS p2_km,
       round(sum(p.longueur_m) FILTER (WHERE p.priorite = 'P3 – à surveiller') / 1000, 2) AS p3_km,
       count(*) FILTER (WHERE p.priorite = 'P1 – urgente')::int AS p1_nb_troncons,
       round(100 * sum(p.longueur_m) FILTER (WHERE p.priorite = 'P1 – urgente') / nullif(sum(p.longueur_m) FILTER (
             WHERE p.priorite NOT IN ('Gestion départementale ou nationale')), 0), 1) AS p1_pct_lineaire_communal,
       round(sum(p.longueur_m * p.etat_chaussee_fictif) / sum(p.longueur_m), 2) AS etat_moyen_fictif,
       true AS donnee_fictive, 'DONNÉES FICTIVES – démonstration'::text AS mention,
       q.geom
FROM ref.quartier q JOIN voirie.ana_priorite_troncon_fictif p ON p.id_quartier = q.id
GROUP BY q.id, q.nom, q.geom;
UPDATE voirie.ana_priorite_quartier_fictif SET p1_km = coalesce(p1_km, 0), p2_km = coalesce(p2_km, 0), p3_km = coalesce(p3_km, 0),
  p1_pct_lineaire_communal = coalesce(p1_pct_lineaire_communal, 0);
ALTER TABLE voirie.ana_priorite_quartier_fictif ADD CONSTRAINT ana_priorite_quartier_fictif_pk PRIMARY KEY (id_quartier);
CREATE INDEX ana_priorite_quartier_fictif_geom_gix ON voirie.ana_priorite_quartier_fictif USING gist (geom);
COMMENT ON TABLE voirie.ana_priorite_quartier_fictif IS
  'DONNÉES FICTIVES – démonstration. Analyse (Phase 4, cas 1) – synthèse de la priorisation des travaux par quartier.';
COMMENT ON COLUMN voirie.ana_priorite_quartier_fictif.id_quartier IS 'Quartier (ref.quartier)';
COMMENT ON COLUMN voirie.ana_priorite_quartier_fictif.quartier IS 'Nom du quartier';
COMMENT ON COLUMN voirie.ana_priorite_quartier_fictif.longueur_km IS 'Linéaire étudié (VSS et VLQ au sol ou en ouvrage), km';
COMMENT ON COLUMN voirie.ana_priorite_quartier_fictif.p1_km IS 'FICTIF – linéaire en priorité 1, km';
COMMENT ON COLUMN voirie.ana_priorite_quartier_fictif.p2_km IS 'FICTIF – linéaire en priorité 2, km';
COMMENT ON COLUMN voirie.ana_priorite_quartier_fictif.p3_km IS 'FICTIF – linéaire en priorité 3, km';
COMMENT ON COLUMN voirie.ana_priorite_quartier_fictif.p1_nb_troncons IS 'FICTIF – nombre de tronçons en priorité 1';
COMMENT ON COLUMN voirie.ana_priorite_quartier_fictif.p1_pct_lineaire_communal IS 'FICTIF – part du linéaire communal du quartier en priorité 1, %';
COMMENT ON COLUMN voirie.ana_priorite_quartier_fictif.etat_moyen_fictif IS 'FICTIF – état moyen pondéré par la longueur (1 à 5)';
COMMENT ON COLUMN voirie.ana_priorite_quartier_fictif.donnee_fictive IS 'Toujours vrai';
COMMENT ON COLUMN voirie.ana_priorite_quartier_fictif.mention IS 'Mention obligatoire « DONNÉES FICTIVES – démonstration »';
COMMENT ON COLUMN voirie.ana_priorite_quartier_fictif.geom IS 'Contour du quartier (Lambert-93)';

DO $$
DECLARE r record;
BEGIN
  SELECT round(sum(longueur_km), 1) AS total, round(sum(longueur_km) FILTER (WHERE domanialite = 'Départementale'), 1) AS rd
    INTO r FROM voirie.ana_lineaire_voirie;
  RAISE NOTICE 'linéaire de voirie : % km, dont % km de routes départementales', r.total, r.rd;
  FOR r IN SELECT priorite, count(*) AS n, round(sum(longueur_m) / 1000, 1) AS km FROM voirie.ana_priorite_troncon_fictif GROUP BY 1 ORDER BY 1 LOOP
    RAISE NOTICE 'FICTIF – % : % tronçons, % km', r.priorite, r.n, r.km;
  END LOOP;
END $$;
