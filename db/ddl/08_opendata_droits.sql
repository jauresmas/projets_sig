-- =====================================================================================
-- sig_montreuil — 08 Schéma opendata et droits d'accès
-- =====================================================================================

CREATE TABLE opendata.jeu_publie (
  id                text PRIMARY KEY,
  titre             text NOT NULL,
  description       text NOT NULL,
  vue_source        text NOT NULL,
  code_licence      text NOT NULL CONSTRAINT jeu_publie_code_licence_fk REFERENCES ref.dom_licence (code),
  attribution       text NOT NULL,
  formats           text[] NOT NULL,
  frequence_maj     text,
  date_publication  date,
  mots_cles         text[]
);
COMMENT ON TABLE opendata.jeu_publie IS 'Catalogue des jeux publiés en open data par le projet (rempli en Phase 4, cas d''usage open data).';
COMMENT ON COLUMN opendata.jeu_publie.id IS 'Identifiant du jeu publié';
COMMENT ON COLUMN opendata.jeu_publie.titre IS 'Titre';
COMMENT ON COLUMN opendata.jeu_publie.description IS 'Description';
COMMENT ON COLUMN opendata.jeu_publie.vue_source IS 'Vue du schéma opendata qui produit le jeu';
COMMENT ON COLUMN opendata.jeu_publie.code_licence IS 'Licence du jeu publié (ref.dom_licence), compatible avec celle des sources';
COMMENT ON COLUMN opendata.jeu_publie.attribution IS 'Mention d''attribution obligatoire';
COMMENT ON COLUMN opendata.jeu_publie.formats IS 'Formats diffusés (GeoJSON, CSV…)';
COMMENT ON COLUMN opendata.jeu_publie.frequence_maj IS 'Fréquence de mise à jour';
COMMENT ON COLUMN opendata.jeu_publie.date_publication IS 'Date de publication';
COMMENT ON COLUMN opendata.jeu_publie.mots_cles IS 'Mots-clés';

-- ------------------------------------------------------------------ droits
-- Lecture : schémas métier, référentiels, qualité (consultation du rapport) et opendata. Pas de transit.
GRANT USAGE ON SCHEMA ref, voirie, mobilite, espaces_verts, equipements, socio, qualite, opendata TO sig_montreuil_lecture;
GRANT SELECT ON ALL TABLES IN SCHEMA ref, voirie, mobilite, espaces_verts, equipements, socio, qualite, opendata TO sig_montreuil_lecture;
ALTER DEFAULT PRIVILEGES IN SCHEMA ref, voirie, mobilite, espaces_verts, equipements, socio, qualite, opendata
  GRANT SELECT ON TABLES TO sig_montreuil_lecture;

-- Édition : données métier des services (voirie, mobilite, espaces_verts, equipements). Les référentiels, les domaines
-- et la qualité restent alimentés par l'ETL (procédure de mise à jour), ce qui garantit leur traçabilité.
GRANT INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA voirie, mobilite, espaces_verts, equipements TO sig_montreuil_edition;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA voirie, mobilite, espaces_verts, equipements TO sig_montreuil_edition;
-- Les domaines (dom_*) ne sont modifiables que par la procédure de gouvernance (fichiers db/domaines + ETL).
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT schemaname, tablename FROM pg_tables
           WHERE schemaname IN ('voirie', 'mobilite', 'espaces_verts', 'equipements') AND tablename LIKE 'dom\_%'
  LOOP
    EXECUTE format('REVOKE INSERT, UPDATE, DELETE ON %I.%I FROM sig_montreuil_edition', t.schemaname, t.tablename);
  END LOOP;
END $$;
