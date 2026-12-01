-- =====================================================================================
-- sig_montreuil — 04 Schéma espaces_verts : espaces verts, arbres, aires de jeux, îlots de chaleur
-- =====================================================================================

-- ------------------------------------------------------------------ domaines
CALL ref.creer_domaine('espaces_verts', 'dom_categorie_generale_ev', 'catégorie générale d''espace vert (L''Institut Paris Region)');
CALL ref.creer_domaine('espaces_verts', 'dom_categorie_ev', 'catégorie détaillée d''espace vert (L''Institut Paris Region)');
ALTER TABLE espaces_verts.dom_categorie_ev
  ADD COLUMN categorie_generale text CONSTRAINT dom_categorie_ev_categorie_generale_fk
      REFERENCES espaces_verts.dom_categorie_generale_ev (code);
COMMENT ON COLUMN espaces_verts.dom_categorie_ev.categorie_generale IS 'Catégorie générale de rattachement (espaces_verts.dom_categorie_generale_ev)';
CALL ref.creer_domaine('espaces_verts', 'dom_statut_ouverture_ev', 'statut d''ouverture au public (L''Institut Paris Region)');
CALL ref.creer_domaine('espaces_verts', 'dom_proprietaire_ev', 'propriétaire de l''espace vert (L''Institut Paris Region)');
CALL ref.creer_domaine('espaces_verts', 'dom_lcz', 'zone climatique locale (Local Climate Zone, Stewart et Oke) – libellés de L''Institut Paris Region');
CALL ref.creer_domaine('espaces_verts', 'dom_classe_alea_icu', 'classe d''intensité de l''effet d''îlot de chaleur (L''Institut Paris Region)');
CALL ref.creer_domaine('espaces_verts', 'dom_classe_intensite', 'classe d''intensité de sensibilité ou d''incapacité face à la chaleur (L''Institut Paris Region)');
CALL ref.creer_domaine('espaces_verts', 'dom_domanialite_arbre', 'domanialité de l''arbre (Ville)');
CALL ref.creer_domaine('espaces_verts', 'dom_type_feuillage', 'type de feuillage (OpenStreetMap leaf_type)');
CALL ref.creer_domaine('espaces_verts', 'dom_categorie_aire_jeux', 'catégorie d''aire de jeux (Ville)');

-- ------------------------------------------------------------------ espaces verts publics (IPR)
CREATE TABLE espaces_verts.espace_vert (
  id_bev            integer PRIMARY KEY,
  nom               text NOT NULL,
  categorie         text NOT NULL CONSTRAINT espace_vert_categorie_fk REFERENCES espaces_verts.dom_categorie_ev (code),
  statut_ouverture  text NOT NULL CONSTRAINT espace_vert_statut_ouverture_fk REFERENCES espaces_verts.dom_statut_ouverture_ev (code),
  proprietaire      text CONSTRAINT espace_vert_proprietaire_fk REFERENCES espaces_verts.dom_proprietaire_ev (code),
  entree_payante    boolean NOT NULL DEFAULT false,
  annee_ouverture   smallint CONSTRAINT espace_vert_annee_ouverture_ck CHECK (annee_ouverture BETWEEN 1800 AND 2100),
  code_insee        char(5) NOT NULL CONSTRAINT espace_vert_code_insee_fk REFERENCES ref.commune (code_insee),
  surface_ha        numeric(10, 2) GENERATED ALWAYS AS (round((ST_Area(geom) / 10000)::numeric, 2)) STORED,
  geom              geometry(MultiPolygon, 2154) NOT NULL
                    CONSTRAINT espace_vert_geom_valide_ck CHECK (ST_IsValid(geom))
                    CONSTRAINT espace_vert_geom_non_vide_ck CHECK (NOT ST_IsEmpty(geom)),
  source            text NOT NULL CONSTRAINT espace_vert_source_fk REFERENCES ref.source (id),
  date_import       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX espace_vert_geom_gix ON espaces_verts.espace_vert USING gist (geom);
COMMENT ON TABLE espaces_verts.espace_vert IS 'Espaces verts et boisés ouverts ou en projet d''ouverture au public (L''Institut Paris Region, 2024).';
COMMENT ON COLUMN espaces_verts.espace_vert.id_bev IS 'Identifiant IPR de l''espace vert';
COMMENT ON COLUMN espaces_verts.espace_vert.nom IS 'Nom de l''espace vert';
COMMENT ON COLUMN espaces_verts.espace_vert.categorie IS 'Catégorie (domaine espaces_verts.dom_categorie_ev)';
COMMENT ON COLUMN espaces_verts.espace_vert.statut_ouverture IS 'Statut d''ouverture (domaine espaces_verts.dom_statut_ouverture_ev)';
COMMENT ON COLUMN espaces_verts.espace_vert.proprietaire IS 'Propriétaire (domaine espaces_verts.dom_proprietaire_ev)';
COMMENT ON COLUMN espaces_verts.espace_vert.entree_payante IS 'Entrée payante';
COMMENT ON COLUMN espaces_verts.espace_vert.annee_ouverture IS 'Année d''ouverture (1970 = 1970 ou avant ; vide si inconnue ou en projet)';
COMMENT ON COLUMN espaces_verts.espace_vert.code_insee IS 'Commune (ref.commune)';
COMMENT ON COLUMN espaces_verts.espace_vert.surface_ha IS 'Surface en hectares (calculée)';
COMMENT ON COLUMN espaces_verts.espace_vert.geom IS 'Géométrie (MultiPolygon, Lambert-93)';
COMMENT ON COLUMN espaces_verts.espace_vert.source IS 'Source (ref.source)';
COMMENT ON COLUMN espaces_verts.espace_vert.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ arbres (multi-sources)
CREATE TABLE espaces_verts.arbre (
  id                integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  id_source         text NOT NULL,
  essence           text,
  nom_vernaculaire  text,
  annee_plantation  smallint CONSTRAINT arbre_annee_plantation_ck CHECK (annee_plantation BETWEEN 1700 AND 2100),
  domanialite       text CONSTRAINT arbre_domanialite_fk REFERENCES espaces_verts.dom_domanialite_arbre (code),
  nb_sujets         smallint NOT NULL DEFAULT 1 CONSTRAINT arbre_nb_sujets_ck CHECK (nb_sujets >= 1),
  type_feuillage    text CONSTRAINT arbre_type_feuillage_fk REFERENCES espaces_verts.dom_type_feuillage (code),
  hauteur_m         numeric(5, 1) CONSTRAINT arbre_hauteur_ck CHECK (hauteur_m > 0 AND hauteur_m < 60),
  id_quartier       smallint CONSTRAINT arbre_id_quartier_fk REFERENCES ref.quartier (id),
  geom              geometry(Point, 2154) NOT NULL,
  source            text NOT NULL CONSTRAINT arbre_source_fk REFERENCES ref.source (id),
  date_import       timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT arbre_source_uk UNIQUE (source, id_source)
);
CREATE INDEX arbre_geom_gix ON espaces_verts.arbre USING gist (geom);
COMMENT ON TABLE espaces_verts.arbre IS 'Arbres : patrimoine arboré de voirie de la Ville et arbres cartographiés dans OpenStreetMap. Sources non exhaustives '
  'et qui se recouvrent : à utiliser par source, les doublons probables sont mesurés par le contrôle qualité.';
COMMENT ON COLUMN espaces_verts.arbre.id IS 'Identifiant technique';
COMMENT ON COLUMN espaces_verts.arbre.id_source IS 'Identifiant dans la source (OSM préfixé, rang de la ligne pour la Ville qui n''en fournit pas)';
COMMENT ON COLUMN espaces_verts.arbre.essence IS 'Nom scientifique (genre, espèce, cultivar)';
COMMENT ON COLUMN espaces_verts.arbre.nom_vernaculaire IS 'Nom français';
COMMENT ON COLUMN espaces_verts.arbre.annee_plantation IS 'Année de plantation';
COMMENT ON COLUMN espaces_verts.arbre.domanialite IS 'Domanialité (domaine espaces_verts.dom_domanialite_arbre)';
COMMENT ON COLUMN espaces_verts.arbre.nb_sujets IS 'Nombre d''arbres représentés par le point (alignements de la Ville)';
COMMENT ON COLUMN espaces_verts.arbre.type_feuillage IS 'Type de feuillage (domaine espaces_verts.dom_type_feuillage)';
COMMENT ON COLUMN espaces_verts.arbre.hauteur_m IS 'Hauteur en mètres';
COMMENT ON COLUMN espaces_verts.arbre.id_quartier IS 'Quartier (ref.quartier), calculé par l''ETL';
COMMENT ON COLUMN espaces_verts.arbre.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN espaces_verts.arbre.source IS 'Source (ref.source)';
COMMENT ON COLUMN espaces_verts.arbre.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ aires de jeux (Ville)
CREATE TABLE espaces_verts.aire_jeux (
  id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nom             text NOT NULL,
  categorie       text NOT NULL CONSTRAINT aire_jeux_categorie_fk REFERENCES espaces_verts.dom_categorie_aire_jeux (code),
  annee_creation  smallint CONSTRAINT aire_jeux_annee_ck CHECK (annee_creation BETWEEN 1900 AND 2100),
  tranche_age     text,
  adresse         text,
  id_quartier     smallint CONSTRAINT aire_jeux_id_quartier_fk REFERENCES ref.quartier (id),
  geom            geometry(Point, 2154) NOT NULL,
  source          text NOT NULL CONSTRAINT aire_jeux_source_fk REFERENCES ref.source (id),
  date_import     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX aire_jeux_geom_gix ON espaces_verts.aire_jeux USING gist (geom);
COMMENT ON TABLE espaces_verts.aire_jeux IS 'Aires de jeux pour enfants, publiques et non publiques (Montreuil Data).';
COMMENT ON COLUMN espaces_verts.aire_jeux.id IS 'Identifiant technique';
COMMENT ON COLUMN espaces_verts.aire_jeux.nom IS 'Nom du site';
COMMENT ON COLUMN espaces_verts.aire_jeux.categorie IS 'Catégorie (domaine espaces_verts.dom_categorie_aire_jeux)';
COMMENT ON COLUMN espaces_verts.aire_jeux.annee_creation IS 'Année d''installation';
COMMENT ON COLUMN espaces_verts.aire_jeux.tranche_age IS 'Tranche d''âge (ex. 3/6 ans)';
COMMENT ON COLUMN espaces_verts.aire_jeux.adresse IS 'Adresse';
COMMENT ON COLUMN espaces_verts.aire_jeux.id_quartier IS 'Quartier (ref.quartier), calculé par l''ETL';
COMMENT ON COLUMN espaces_verts.aire_jeux.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN espaces_verts.aire_jeux.source IS 'Source (ref.source)';
COMMENT ON COLUMN espaces_verts.aire_jeux.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ îlots de chaleur (IPR, LCZ 2022)
CREATE TABLE espaces_verts.ilot_climatique (
  code_imu               bigint PRIMARY KEY,
  lcz_dominante          text NOT NULL CONSTRAINT ilot_climatique_lcz_dominante_fk REFERENCES espaces_verts.dom_lcz (code),
  lcz_secondaire         text CONSTRAINT ilot_climatique_lcz_secondaire_fk REFERENCES espaces_verts.dom_lcz (code),
  type_lcz               text NOT NULL,
  facteur_vue_ciel       numeric(4, 2) CONSTRAINT ilot_climatique_svf_ck CHECK (facteur_vue_ciel BETWEEN 0 AND 1),
  rapport_aspect         numeric(5, 2) CONSTRAINT ilot_climatique_aspect_ck CHECK (rapport_aspect >= 0),
  hauteur_moyenne_m      numeric(6, 1) CONSTRAINT ilot_climatique_hauteur_ck CHECK (hauteur_moyenne_m >= 0),
  part_permeable_pct     numeric(5, 1) CONSTRAINT ilot_climatique_permeable_ck CHECK (part_permeable_pct BETWEEN 0 AND 100),
  part_voirie_pct        numeric(5, 1) CONSTRAINT ilot_climatique_voirie_ck CHECK (part_voirie_pct BETWEEN 0 AND 100),
  part_bati_pct          numeric(5, 1) CONSTRAINT ilot_climatique_bati_ck CHECK (part_bati_pct BETWEEN 0 AND 100),
  albedo                 numeric(5, 3) CONSTRAINT ilot_climatique_albedo_ck CHECK (albedo BETWEEN 0 AND 1),
  flux_chaleur_wm2       smallint CONSTRAINT ilot_climatique_flux_ck CHECK (flux_chaleur_wm2 >= 0),
  note_alea_jour         smallint,
  note_alea_nuit         smallint,
  alea_jour              text NOT NULL CONSTRAINT ilot_climatique_alea_jour_fk REFERENCES espaces_verts.dom_classe_alea_icu (code),
  alea_nuit              text NOT NULL CONSTRAINT ilot_climatique_alea_nuit_fk REFERENCES espaces_verts.dom_classe_alea_icu (code),
  sensibilite_jour       text CONSTRAINT ilot_climatique_sensibilite_jour_fk REFERENCES espaces_verts.dom_classe_intensite (code),
  sensibilite_nuit       text CONSTRAINT ilot_climatique_sensibilite_nuit_fk REFERENCES espaces_verts.dom_classe_intensite (code),
  incapacite_jour        text CONSTRAINT ilot_climatique_incapacite_jour_fk REFERENCES espaces_verts.dom_classe_intensite (code),
  incapacite_nuit        text CONSTRAINT ilot_climatique_incapacite_nuit_fk REFERENCES espaces_verts.dom_classe_intensite (code),
  vulnerabilite_jour     smallint CONSTRAINT ilot_climatique_vuln_jour_ck CHECK (vulnerabilite_jour BETWEEN 0 AND 9),
  vulnerabilite_nuit     smallint CONSTRAINT ilot_climatique_vuln_nuit_ck CHECK (vulnerabilite_nuit BETWEEN 0 AND 9),
  surface_ha             numeric(10, 2) GENERATED ALWAYS AS (round((ST_Area(geom) / 10000)::numeric, 2)) STORED,
  geom                   geometry(MultiPolygon, 2154) NOT NULL
                         CONSTRAINT ilot_climatique_geom_valide_ck CHECK (ST_IsValid(geom))
                         CONSTRAINT ilot_climatique_geom_non_vide_ck CHECK (NOT ST_IsEmpty(geom)),
  source                 text NOT NULL CONSTRAINT ilot_climatique_source_fk REFERENCES ref.source (id),
  date_import            timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ilot_climatique_geom_gix ON espaces_verts.ilot_climatique USING gist (geom);
COMMENT ON TABLE espaces_verts.ilot_climatique IS 'Îlots morphologiques urbains classés en zones climatiques locales, avec aléa et vulnérabilité '
  'à la chaleur de jour et de nuit (L''Institut Paris Region, situation 2022).';
COMMENT ON COLUMN espaces_verts.ilot_climatique.code_imu IS 'Identifiant de l''îlot morphologique urbain (IMU)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.lcz_dominante IS 'LCZ dominante (domaine espaces_verts.dom_lcz)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.lcz_secondaire IS 'LCZ secondaire, si représentative (domaine espaces_verts.dom_lcz)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.type_lcz IS 'Type LCZ cartographiable (dominante.secondaire, ex. 6.5)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.facteur_vue_ciel IS 'Facteur de vue du ciel (SVF), de 0 à 1';
COMMENT ON COLUMN espaces_verts.ilot_climatique.rapport_aspect IS 'Indice rue canyon (aspect ratio hauteur / largeur)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.hauteur_moyenne_m IS 'Hauteur moyenne du bâti et des arbres (m)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.part_permeable_pct IS 'Part de surface perméable (%)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.part_voirie_pct IS 'Part de voirie revêtue (%)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.part_bati_pct IS 'Part de surface bâtie (%)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.albedo IS 'Albédo moyen';
COMMENT ON COLUMN espaces_verts.ilot_climatique.flux_chaleur_wm2 IS 'Flux de chaleur anthropique (W/m²)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.note_alea_jour IS 'Note d''effet d''îlot de chaleur diurne (-5 à 18)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.note_alea_nuit IS 'Note d''effet d''îlot de chaleur nocturne (-4 à 23)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.alea_jour IS 'Classe d''effet d''îlot de chaleur de jour (domaine espaces_verts.dom_classe_alea_icu)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.alea_nuit IS 'Classe d''effet d''îlot de chaleur de nuit (domaine espaces_verts.dom_classe_alea_icu)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.sensibilite_jour IS 'Sensibilité des personnes et du lieu de vie, jour (domaine espaces_verts.dom_classe_intensite)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.sensibilite_nuit IS 'Sensibilité des personnes et du lieu de vie, nuit (domaine espaces_verts.dom_classe_intensite)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.incapacite_jour IS 'Incapacité à faire face, jour (domaine espaces_verts.dom_classe_intensite)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.incapacite_nuit IS 'Incapacité à faire face, nuit (domaine espaces_verts.dom_classe_intensite)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.vulnerabilite_jour IS 'Vulnérabilité de jour : somme des classes aléa + sensibilité + incapacité (1 à 8 selon la notice)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.vulnerabilite_nuit IS 'Vulnérabilité de nuit : somme des classes aléa + sensibilité + incapacité (1 à 8 selon la notice)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.surface_ha IS 'Surface en hectares (calculée)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.geom IS 'Géométrie (MultiPolygon, Lambert-93)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.source IS 'Source (ref.source)';
COMMENT ON COLUMN espaces_verts.ilot_climatique.date_import IS 'Date de chargement dans la base';
