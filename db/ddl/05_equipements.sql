-- =====================================================================================
-- sig_montreuil — 05 Schéma equipements : équipements sportifs, BPE, établissements scolaires, santé
-- =====================================================================================

-- ------------------------------------------------------------------ domaines
CALL ref.creer_domaine('equipements', 'dom_famille_equipement_sportif', 'famille d''équipement sportif (Data ES, ministère des Sports)');
CALL ref.creer_domaine('equipements', 'dom_type_equipement_sportif', 'type d''équipement sportif (Data ES, ministère des Sports)');
ALTER TABLE equipements.dom_type_equipement_sportif
  ADD COLUMN famille text CONSTRAINT dom_type_equipement_sportif_famille_fk
      REFERENCES equipements.dom_famille_equipement_sportif (code);
COMMENT ON COLUMN equipements.dom_type_equipement_sportif.famille IS 'Famille de rattachement (equipements.dom_famille_equipement_sportif)';
CALL ref.creer_domaine('equipements', 'dom_nature_equipement_sportif', 'nature de l''équipement sportif (Data ES)');
CALL ref.creer_domaine('equipements', 'dom_type_proprietaire', 'type de propriétaire ou de gestionnaire (Data ES)');
CALL ref.creer_domaine('equipements', 'dom_domaine_bpe', 'domaine d''équipement de la BPE (INSEE)');
CALL ref.creer_domaine('equipements', 'dom_sous_domaine_bpe', 'sous-domaine d''équipement de la BPE (INSEE)');
ALTER TABLE equipements.dom_sous_domaine_bpe
  ADD COLUMN domaine text CONSTRAINT dom_sous_domaine_bpe_domaine_fk REFERENCES equipements.dom_domaine_bpe (code);
COMMENT ON COLUMN equipements.dom_sous_domaine_bpe.domaine IS 'Domaine de rattachement (equipements.dom_domaine_bpe)';
CALL ref.creer_domaine('equipements', 'dom_type_equipement_bpe', 'type d''équipement de la BPE 2025 (INSEE, TYPEQU)');
ALTER TABLE equipements.dom_type_equipement_bpe
  ADD COLUMN sous_domaine text CONSTRAINT dom_type_equipement_bpe_sous_domaine_fk REFERENCES equipements.dom_sous_domaine_bpe (code);
COMMENT ON COLUMN equipements.dom_type_equipement_bpe.sous_domaine IS 'Sous-domaine de rattachement (equipements.dom_sous_domaine_bpe)';
-- Plusieurs types BPE portent le même libellé dans des sous-domaines différents : unicité du libellé levée pour ce domaine.
ALTER TABLE equipements.dom_type_equipement_bpe DROP CONSTRAINT dom_type_equipement_bpe_libelle_uk;
CALL ref.creer_domaine('equipements', 'dom_qualite_xy_bpe', 'qualité de géolocalisation de l''équipement BPE (INSEE)');
CALL ref.creer_domaine('equipements', 'dom_nature_uai', 'nature d''établissement (annuaire de l''Éducation nationale)');
CALL ref.creer_domaine('equipements', 'dom_type_etablissement_scolaire', 'type d''établissement (annuaire de l''Éducation nationale)');
CALL ref.creer_domaine('equipements', 'dom_secteur_enseignement', 'secteur public ou privé (annuaire de l''Éducation nationale)');
CALL ref.creer_domaine('equipements', 'dom_education_prioritaire', 'appartenance à l''éducation prioritaire (annuaire de l''Éducation nationale)');

-- ------------------------------------------------------------------ équipements sportifs (Data ES)
CREATE TABLE equipements.equipement_sportif (
  equip_numero        text PRIMARY KEY,
  inst_numero         text NOT NULL,
  inst_nom            text NOT NULL,
  equip_nom           text NOT NULL,
  type_equipement     text NOT NULL CONSTRAINT equipement_sportif_type_fk REFERENCES equipements.dom_type_equipement_sportif (code),
  nature              text CONSTRAINT equipement_sportif_nature_fk REFERENCES equipements.dom_nature_equipement_sportif (code),
  type_proprietaire   text CONSTRAINT equipement_sportif_type_proprietaire_fk REFERENCES equipements.dom_type_proprietaire (code),
  type_gestionnaire   text CONSTRAINT equipement_sportif_type_gestionnaire_fk REFERENCES equipements.dom_type_proprietaire (code),
  acces_libre         boolean,
  ouvert_public       boolean,
  accessible_handicap boolean,
  surface_m2          numeric(10, 1) CONSTRAINT equipement_sportif_surface_ck CHECK (surface_m2 >= 0),
  annee_service       smallint CONSTRAINT equipement_sportif_annee_ck CHECK (annee_service BETWEEN 1800 AND 2100),
  code_insee          char(5) NOT NULL CONSTRAINT equipement_sportif_code_insee_fk REFERENCES ref.commune (code_insee),
  date_maj_source     date,
  geom                geometry(Point, 2154) NOT NULL,
  source              text NOT NULL CONSTRAINT equipement_sportif_source_fk REFERENCES ref.source (id),
  date_import         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX equipement_sportif_geom_gix ON equipements.equipement_sportif USING gist (geom);
CREATE INDEX equipement_sportif_inst_numero_idx ON equipements.equipement_sportif (inst_numero);
COMMENT ON TABLE equipements.equipement_sportif IS 'Équipements sportifs du contexte Est Ensemble (Data ES, ministère des Sports). '
  'Une installation (inst_numero) regroupe plusieurs équipements au même point.';
COMMENT ON COLUMN equipements.equipement_sportif.equip_numero IS 'Numéro national de l''équipement';
COMMENT ON COLUMN equipements.equipement_sportif.inst_numero IS 'Numéro de l''installation sportive de rattachement';
COMMENT ON COLUMN equipements.equipement_sportif.inst_nom IS 'Nom de l''installation';
COMMENT ON COLUMN equipements.equipement_sportif.equip_nom IS 'Nom de l''équipement';
COMMENT ON COLUMN equipements.equipement_sportif.type_equipement IS 'Type d''équipement (domaine equipements.dom_type_equipement_sportif)';
COMMENT ON COLUMN equipements.equipement_sportif.nature IS 'Nature : intérieur, découvert… (domaine equipements.dom_nature_equipement_sportif)';
COMMENT ON COLUMN equipements.equipement_sportif.type_proprietaire IS 'Type de propriétaire (domaine equipements.dom_type_proprietaire)';
COMMENT ON COLUMN equipements.equipement_sportif.type_gestionnaire IS 'Type de gestionnaire (domaine equipements.dom_type_proprietaire)';
COMMENT ON COLUMN equipements.equipement_sportif.acces_libre IS 'Équipement en accès libre';
COMMENT ON COLUMN equipements.equipement_sportif.ouvert_public IS 'Ouvert au public';
COMMENT ON COLUMN equipements.equipement_sportif.accessible_handicap IS 'Installation déclarée accessible aux personnes handicapées';
COMMENT ON COLUMN equipements.equipement_sportif.surface_m2 IS 'Surface de l''aire d''évolution (m²)';
COMMENT ON COLUMN equipements.equipement_sportif.annee_service IS 'Année de mise en service';
COMMENT ON COLUMN equipements.equipement_sportif.code_insee IS 'Commune (ref.commune)';
COMMENT ON COLUMN equipements.equipement_sportif.date_maj_source IS 'Date de mise à jour de la fiche';
COMMENT ON COLUMN equipements.equipement_sportif.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN equipements.equipement_sportif.source IS 'Source (ref.source)';
COMMENT ON COLUMN equipements.equipement_sportif.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ Base permanente des équipements (INSEE)
CREATE TABLE equipements.equipement_bpe (
  id               integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  type_equipement  text NOT NULL CONSTRAINT equipement_bpe_type_fk REFERENCES equipements.dom_type_equipement_bpe (code),
  nom              text,
  siret            char(14) CONSTRAINT equipement_bpe_siret_ck CHECK (siret ~ '^[0-9]{14}$'),
  code_insee       char(5) NOT NULL CONSTRAINT equipement_bpe_code_insee_fk REFERENCES ref.commune (code_insee),
  code_iris        char(9),
  qualite_xy       text NOT NULL CONSTRAINT equipement_bpe_qualite_xy_fk REFERENCES equipements.dom_qualite_xy_bpe (code),
  annee            smallint NOT NULL,
  geom             geometry(Point, 2154) NOT NULL,
  source           text NOT NULL CONSTRAINT equipement_bpe_source_fk REFERENCES ref.source (id),
  date_import      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX equipement_bpe_geom_gix ON equipements.equipement_bpe USING gist (geom);
CREATE INDEX equipement_bpe_type_idx ON equipements.equipement_bpe (type_equipement);
COMMENT ON TABLE equipements.equipement_bpe IS 'Équipements et services géolocalisés de la Base permanente des équipements 2025 (INSEE), contexte Est Ensemble.';
COMMENT ON COLUMN equipements.equipement_bpe.id IS 'Identifiant technique (la BPE diffusée n''a pas d''identifiant)';
COMMENT ON COLUMN equipements.equipement_bpe.type_equipement IS 'Type d''équipement TYPEQU (domaine equipements.dom_type_equipement_bpe)';
COMMENT ON COLUMN equipements.equipement_bpe.nom IS 'Raison sociale ou nom de l''équipement (NOMRS)';
COMMENT ON COLUMN equipements.equipement_bpe.siret IS 'SIRET de l''établissement, si diffusable';
COMMENT ON COLUMN equipements.equipement_bpe.code_insee IS 'Commune (ref.commune)';
COMMENT ON COLUMN equipements.equipement_bpe.code_iris IS 'IRIS d''affectation INSEE (non contraint : les IRIS parisiens hors contexte ne sont pas chargés)';
COMMENT ON COLUMN equipements.equipement_bpe.qualite_xy IS 'Qualité de géolocalisation (domaine equipements.dom_qualite_xy_bpe)';
COMMENT ON COLUMN equipements.equipement_bpe.annee IS 'Millésime de la BPE';
COMMENT ON COLUMN equipements.equipement_bpe.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN equipements.equipement_bpe.source IS 'Source (ref.source)';
COMMENT ON COLUMN equipements.equipement_bpe.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ établissements scolaires (Éducation nationale)
CREATE TABLE equipements.etablissement_scolaire (
  uai                    char(8) PRIMARY KEY CONSTRAINT etablissement_scolaire_uai_ck CHECK (uai ~ '^[0-9]{7}[A-Z]$'),
  nom                    text NOT NULL,
  type_etablissement     text NOT NULL CONSTRAINT etablissement_scolaire_type_fk REFERENCES equipements.dom_type_etablissement_scolaire (code),
  nature_uai             text NOT NULL CONSTRAINT etablissement_scolaire_nature_uai_fk REFERENCES equipements.dom_nature_uai (code),
  secteur                text CONSTRAINT etablissement_scolaire_secteur_fk REFERENCES equipements.dom_secteur_enseignement (code),
  education_prioritaire  text CONSTRAINT etablissement_scolaire_education_prioritaire_fk REFERENCES equipements.dom_education_prioritaire (code),
  ecole_maternelle       boolean,
  ecole_elementaire      boolean,
  restauration           boolean,
  date_ouverture         date,
  precision_localisation text,
  code_insee             char(5) NOT NULL CONSTRAINT etablissement_scolaire_code_insee_fk REFERENCES ref.commune (code_insee),
  id_quartier            smallint CONSTRAINT etablissement_scolaire_id_quartier_fk REFERENCES ref.quartier (id),
  geom                   geometry(Point, 2154) NOT NULL,
  source                 text NOT NULL CONSTRAINT etablissement_scolaire_source_fk REFERENCES ref.source (id),
  date_import            timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX etablissement_scolaire_geom_gix ON equipements.etablissement_scolaire USING gist (geom);
COMMENT ON TABLE equipements.etablissement_scolaire IS 'Établissements ouverts de l''annuaire de l''Éducation nationale dans l''emprise (écoles, collèges, lycées, '
  'médico-social, services).';
COMMENT ON COLUMN equipements.etablissement_scolaire.uai IS 'Unité administrative immatriculée (identifiant national)';
COMMENT ON COLUMN equipements.etablissement_scolaire.nom IS 'Nom de l''établissement';
COMMENT ON COLUMN equipements.etablissement_scolaire.type_etablissement IS 'Type (domaine equipements.dom_type_etablissement_scolaire)';
COMMENT ON COLUMN equipements.etablissement_scolaire.nature_uai IS 'Nature (domaine equipements.dom_nature_uai)';
COMMENT ON COLUMN equipements.etablissement_scolaire.secteur IS 'Public ou privé (domaine equipements.dom_secteur_enseignement)';
COMMENT ON COLUMN equipements.etablissement_scolaire.education_prioritaire IS 'REP ou REP+ (domaine equipements.dom_education_prioritaire)';
COMMENT ON COLUMN equipements.etablissement_scolaire.ecole_maternelle IS 'Comporte des classes maternelles';
COMMENT ON COLUMN equipements.etablissement_scolaire.ecole_elementaire IS 'Comporte des classes élémentaires';
COMMENT ON COLUMN equipements.etablissement_scolaire.restauration IS 'Restauration scolaire';
COMMENT ON COLUMN equipements.etablissement_scolaire.date_ouverture IS 'Date d''ouverture';
COMMENT ON COLUMN equipements.etablissement_scolaire.precision_localisation IS 'Précision de la localisation déclarée par l''annuaire';
COMMENT ON COLUMN equipements.etablissement_scolaire.code_insee IS 'Commune (ref.commune)';
COMMENT ON COLUMN equipements.etablissement_scolaire.id_quartier IS 'Quartier (ref.quartier), calculé par l''ETL';
COMMENT ON COLUMN equipements.etablissement_scolaire.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN equipements.etablissement_scolaire.source IS 'Source (ref.source)';
COMMENT ON COLUMN equipements.etablissement_scolaire.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ centres de santé (Ville)
CREATE TABLE equipements.centre_sante (
  num_finess   char(9) PRIMARY KEY CONSTRAINT centre_sante_finess_ck CHECK (num_finess ~ '^[0-9]{9}$'),
  nom          text NOT NULL,
  adresse      text NOT NULL,
  id_quartier  smallint CONSTRAINT centre_sante_id_quartier_fk REFERENCES ref.quartier (id),
  geom         geometry(Point, 2154) NOT NULL,
  source       text NOT NULL CONSTRAINT centre_sante_source_fk REFERENCES ref.source (id),
  date_import  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX centre_sante_geom_gix ON equipements.centre_sante USING gist (geom);
COMMENT ON TABLE equipements.centre_sante IS 'Centres de santé de Montreuil (Montreuil Data).';
COMMENT ON COLUMN equipements.centre_sante.num_finess IS 'Numéro FINESS de l''établissement';
COMMENT ON COLUMN equipements.centre_sante.nom IS 'Nom du centre';
COMMENT ON COLUMN equipements.centre_sante.adresse IS 'Adresse';
COMMENT ON COLUMN equipements.centre_sante.id_quartier IS 'Quartier (ref.quartier), calculé par l''ETL';
COMMENT ON COLUMN equipements.centre_sante.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN equipements.centre_sante.source IS 'Source (ref.source)';
COMMENT ON COLUMN equipements.centre_sante.date_import IS 'Date de chargement dans la base';
