-- =====================================================================================
-- sig_montreuil — 02 Schéma voirie : réseau routier, patrimoine de voirie, suivi d'état
-- =====================================================================================

-- ------------------------------------------------------------------ domaines
CALL ref.creer_domaine('voirie', 'dom_nature_troncon', 'nature du tronçon de route (BD TOPO)');
CALL ref.creer_domaine('voirie', 'dom_importance_troncon', 'importance du tronçon dans le réseau (BD TOPO, 1 à 6)');
CALL ref.creer_domaine('voirie', 'dom_sens_circulation', 'sens de circulation (BD TOPO)');
CALL ref.creer_domaine('voirie', 'dom_acces_vl', 'accès des véhicules légers (BD TOPO)');
CALL ref.creer_domaine('voirie', 'dom_classe_voie', 'classe de voie, niveau 1 de la hiérarchie (référentiel Ville / APUR)');
CALL ref.creer_domaine('voirie', 'dom_hierarchie_voie', 'hiérarchie de voie, niveau 2 (référentiel Ville / APUR)');
CALL ref.creer_domaine('voirie', 'dom_niveau_voie', 'position de la voie par rapport au sol (référentiel Ville / APUR)');
CALL ref.creer_domaine('voirie', 'dom_zone_stationnement', 'zone de stationnement payant (Ville)');
CALL ref.creer_domaine('voirie', 'dom_type_mobilier', 'type de mobilier urbain (OpenStreetMap)');
CALL ref.creer_domaine('voirie', 'dom_potelet', 'potelets en approche d''un passage piéton (Ville)');
CALL ref.creer_domaine('voirie', 'dom_bande_podotactile', 'bande d''éveil de vigilance (Ville)');
CALL ref.creer_domaine('voirie', 'dom_abaissement', 'abaissement de bordure au droit d''un passage piéton (Ville)');
CALL ref.creer_domaine('voirie', 'dom_bande_guidage', 'bande de guidage dans un passage piéton (Ville)');
CALL ref.creer_domaine('voirie', 'dom_etat_marquage', 'état du marquage au sol d''un passage piéton (Ville)');
CALL ref.creer_domaine('voirie', 'dom_etat_chaussee', 'note d''état de chaussée, de 1 (très bon) à 5 (très dégradé) – échelle du projet');
CALL ref.creer_domaine('voirie', 'dom_type_intervention', 'type d''intervention sur la voirie – nomenclature du projet');
CALL ref.creer_domaine('voirie', 'dom_statut_intervention', 'statut d''une intervention – nomenclature du projet');

-- ------------------------------------------------------------------ tronçons de route (BD TOPO)
CREATE TABLE voirie.troncon_route (
  cleabs                   text PRIMARY KEY,
  nature                   text NOT NULL CONSTRAINT troncon_route_nature_fk REFERENCES voirie.dom_nature_troncon (code),
  importance               text NOT NULL CONSTRAINT troncon_route_importance_fk REFERENCES voirie.dom_importance_troncon (code),
  nom_voie_gauche          text,
  nom_voie_droite          text,
  id_voie_ban_gauche       text,
  id_voie_ban_droite       text,
  nom_collaboratif         text,
  code_insee_gauche        char(5) CONSTRAINT troncon_route_code_insee_gauche_fk REFERENCES ref.commune (code_insee),
  code_insee_droite        char(5) CONSTRAINT troncon_route_code_insee_droite_fk REFERENCES ref.commune (code_insee),
  sens_circulation         text CONSTRAINT troncon_route_sens_circulation_fk REFERENCES voirie.dom_sens_circulation (code),
  nb_voies                 smallint CONSTRAINT troncon_route_nb_voies_ck CHECK (nb_voies BETWEEN 0 AND 12),
  largeur_chaussee_m       numeric(5, 1) CONSTRAINT troncon_route_largeur_ck CHECK (largeur_chaussee_m BETWEEN 0 AND 60),
  vitesse_moyenne_vl       smallint CONSTRAINT troncon_route_vitesse_ck CHECK (vitesse_moyenne_vl BETWEEN 0 AND 150),
  acces_vl                 text CONSTRAINT troncon_route_acces_vl_fk REFERENCES voirie.dom_acces_vl (code),
  prive                    boolean,
  urbain                   boolean,
  fictif                   boolean NOT NULL DEFAULT false,
  position_sol             smallint NOT NULL DEFAULT 0 CONSTRAINT troncon_route_position_sol_ck CHECK (position_sol BETWEEN -4 AND 4),
  etat_objet               text NOT NULL CONSTRAINT troncon_route_etat_objet_fk REFERENCES ref.dom_etat_objet (code),
  numero_route             text,
  classement_administratif text,
  gestionnaire             text,
  noeud_debut              bigint,
  noeud_fin                bigint,
  longueur_m               numeric(10, 2) GENERATED ALWAYS AS (round(ST_Length(geom)::numeric, 2)) STORED,
  geom                     geometry(LineString, 2154) NOT NULL
                           CONSTRAINT troncon_route_geom_valide_ck CHECK (ST_IsValid(geom))
                           CONSTRAINT troncon_route_geom_non_vide_ck CHECK (NOT ST_IsEmpty(geom) AND ST_Length(geom) > 0),
  source                   text NOT NULL CONSTRAINT troncon_route_source_fk REFERENCES ref.source (id),
  date_import              timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX troncon_route_geom_gix ON voirie.troncon_route USING gist (geom);
CREATE INDEX troncon_route_noeuds_idx ON voirie.troncon_route (noeud_debut, noeud_fin);
CREATE INDEX troncon_route_id_voie_ban_idx ON voirie.troncon_route (id_voie_ban_gauche, id_voie_ban_droite);
COMMENT ON TABLE voirie.troncon_route IS 'Tronçons de route de la BD TOPO (IGN) dans l''emprise : réseau de référence pour la topologie, '
  'le routage et la cohérence avec la BAN.';
COMMENT ON COLUMN voirie.troncon_route.cleabs IS 'Identifiant IGN du tronçon';
COMMENT ON COLUMN voirie.troncon_route.nature IS 'Nature du tronçon (domaine voirie.dom_nature_troncon)';
COMMENT ON COLUMN voirie.troncon_route.importance IS 'Importance dans le réseau, 1 à 6 (domaine voirie.dom_importance_troncon)';
COMMENT ON COLUMN voirie.troncon_route.nom_voie_gauche IS 'Nom de voie BAN côté gauche';
COMMENT ON COLUMN voirie.troncon_route.nom_voie_droite IS 'Nom de voie BAN côté droit';
COMMENT ON COLUMN voirie.troncon_route.id_voie_ban_gauche IS 'Identifiant de voie BAN côté gauche (lien avec ref.adresse.id_voie)';
COMMENT ON COLUMN voirie.troncon_route.id_voie_ban_droite IS 'Identifiant de voie BAN côté droit (lien avec ref.adresse.id_voie)';
COMMENT ON COLUMN voirie.troncon_route.nom_collaboratif IS 'Nom collaboratif (abrégé) côté gauche';
COMMENT ON COLUMN voirie.troncon_route.code_insee_gauche IS 'Commune côté gauche (ref.commune)';
COMMENT ON COLUMN voirie.troncon_route.code_insee_droite IS 'Commune côté droit (ref.commune)';
COMMENT ON COLUMN voirie.troncon_route.sens_circulation IS 'Sens de circulation (domaine voirie.dom_sens_circulation)';
COMMENT ON COLUMN voirie.troncon_route.nb_voies IS 'Nombre de voies de circulation';
COMMENT ON COLUMN voirie.troncon_route.largeur_chaussee_m IS 'Largeur de chaussée en mètres';
COMMENT ON COLUMN voirie.troncon_route.vitesse_moyenne_vl IS 'Vitesse moyenne des véhicules légers (km/h, modélisée par l''IGN)';
COMMENT ON COLUMN voirie.troncon_route.acces_vl IS 'Accès des véhicules légers (domaine voirie.dom_acces_vl)';
COMMENT ON COLUMN voirie.troncon_route.prive IS 'Voie privée';
COMMENT ON COLUMN voirie.troncon_route.urbain IS 'Tronçon en milieu urbain';
COMMENT ON COLUMN voirie.troncon_route.fictif IS 'Tronçon fictif de l''IGN (raccord topologique, ex. traversée de place)';
COMMENT ON COLUMN voirie.troncon_route.position_sol IS 'Position par rapport au sol (0 au sol, 1 pont, -1 souterrain…)';
COMMENT ON COLUMN voirie.troncon_route.etat_objet IS 'État de l''objet (domaine ref.dom_etat_objet)';
COMMENT ON COLUMN voirie.troncon_route.numero_route IS 'Numéro de route (ex. D37)';
COMMENT ON COLUMN voirie.troncon_route.classement_administratif IS 'Classement administratif (départementale, autoroute…)';
COMMENT ON COLUMN voirie.troncon_route.gestionnaire IS 'Gestionnaire de la route classée';
COMMENT ON COLUMN voirie.troncon_route.noeud_debut IS 'Nœud de début (voirie.troncon_route_noeud), calculé par l''ETL – équivalent de source pour pgRouting';
COMMENT ON COLUMN voirie.troncon_route.noeud_fin IS 'Nœud de fin (voirie.troncon_route_noeud), calculé par l''ETL – équivalent de target pour pgRouting';
COMMENT ON COLUMN voirie.troncon_route.longueur_m IS 'Longueur 2D en mètres (calculée)';
COMMENT ON COLUMN voirie.troncon_route.geom IS 'Géométrie 2D (LineString, Lambert-93), Z de la BD TOPO supprimé';
COMMENT ON COLUMN voirie.troncon_route.source IS 'Source (ref.source)';
COMMENT ON COLUMN voirie.troncon_route.date_import IS 'Date de chargement dans la base';

CREATE TABLE voirie.troncon_route_noeud (
  id     bigint PRIMARY KEY,
  degre  smallint NOT NULL CONSTRAINT troncon_route_noeud_degre_ck CHECK (degre >= 1),
  geom   geometry(Point, 2154) NOT NULL
);
CREATE INDEX troncon_route_noeud_geom_gix ON voirie.troncon_route_noeud USING gist (geom);
COMMENT ON TABLE voirie.troncon_route_noeud IS 'Nœuds du réseau BD TOPO (extrémités des tronçons accrochées à une grille de 1 cm), calculés par l''ETL (db/etl/03_voirie.sql).';
COMMENT ON COLUMN voirie.troncon_route_noeud.id IS 'Identifiant du nœud';
COMMENT ON COLUMN voirie.troncon_route_noeud.degre IS 'Nombre de tronçons incidents (1 = impasse ou extrémité pendante)';
COMMENT ON COLUMN voirie.troncon_route_noeud.geom IS 'Position du nœud (Point, Lambert-93)';
ALTER TABLE voirie.troncon_route
  ADD CONSTRAINT troncon_route_noeud_debut_fk FOREIGN KEY (noeud_debut) REFERENCES voirie.troncon_route_noeud (id),
  ADD CONSTRAINT troncon_route_noeud_fin_fk FOREIGN KEY (noeud_fin) REFERENCES voirie.troncon_route_noeud (id);

-- ------------------------------------------------------------------ tronçons de voie (référentiel Ville)
CREATE TABLE voirie.troncon_voie (
  n_sq_tv         bigint PRIMARY KEY,
  n_sq_vo         bigint,
  nom_voie        text,
  classe_voie     text NOT NULL CONSTRAINT troncon_voie_classe_voie_fk REFERENCES voirie.dom_classe_voie (code),
  hierarchie_voie text NOT NULL CONSTRAINT troncon_voie_hierarchie_voie_fk REFERENCES voirie.dom_hierarchie_voie (code),
  niveau          text NOT NULL CONSTRAINT troncon_voie_niveau_fk REFERENCES voirie.dom_niveau_voie (code),
  pente_pct       numeric(6, 2),
  id_quartier     smallint CONSTRAINT troncon_voie_id_quartier_fk REFERENCES ref.quartier (id),
  code_insee      char(5) NOT NULL DEFAULT '93048' CONSTRAINT troncon_voie_code_insee_fk REFERENCES ref.commune (code_insee),
  longueur_m      numeric(10, 2) GENERATED ALWAYS AS (round(ST_Length(geom)::numeric, 2)) STORED,
  geom            geometry(LineString, 2154) NOT NULL
                  CONSTRAINT troncon_voie_geom_valide_ck CHECK (ST_IsValid(geom))
                  CONSTRAINT troncon_voie_geom_non_vide_ck CHECK (NOT ST_IsEmpty(geom) AND ST_Length(geom) > 0),
  source          text NOT NULL CONSTRAINT troncon_voie_source_fk REFERENCES ref.source (id),
  date_import     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX troncon_voie_geom_gix ON voirie.troncon_voie USING gist (geom);
CREATE INDEX troncon_voie_id_quartier_idx ON voirie.troncon_voie (id_quartier);
COMMENT ON TABLE voirie.troncon_voie IS 'Tronçons de voie de Montreuil (Montreuil Data, issu du référentiel APUR) : référentiel du patrimoine '
  'de voirie, avec la hiérarchie de voies de la Ville. Support du suivi d''état et des interventions.';
COMMENT ON COLUMN voirie.troncon_voie.n_sq_tv IS 'Identifiant du tronçon de voie (APUR)';
COMMENT ON COLUMN voirie.troncon_voie.n_sq_vo IS 'Identifiant de la voie (APUR)';
COMMENT ON COLUMN voirie.troncon_voie.nom_voie IS 'Nom de voie déduit par appariement géométrique avec la BD TOPO (tronçon le plus recouvrant à 5 m)';
COMMENT ON COLUMN voirie.troncon_voie.classe_voie IS 'Classe de voie (domaine voirie.dom_classe_voie)';
COMMENT ON COLUMN voirie.troncon_voie.hierarchie_voie IS 'Hiérarchie de voie (domaine voirie.dom_hierarchie_voie)';
COMMENT ON COLUMN voirie.troncon_voie.niveau IS 'Position par rapport au sol (domaine voirie.dom_niveau_voie)';
COMMENT ON COLUMN voirie.troncon_voie.pente_pct IS 'Pente moyenne en %';
COMMENT ON COLUMN voirie.troncon_voie.id_quartier IS 'Quartier contenant le milieu du tronçon (ref.quartier), calculé par l''ETL';
COMMENT ON COLUMN voirie.troncon_voie.code_insee IS 'Commune (ref.commune)';
COMMENT ON COLUMN voirie.troncon_voie.longueur_m IS 'Longueur en mètres (calculée)';
COMMENT ON COLUMN voirie.troncon_voie.geom IS 'Géométrie (LineString, Lambert-93)';
COMMENT ON COLUMN voirie.troncon_voie.source IS 'Source (ref.source)';
COMMENT ON COLUMN voirie.troncon_voie.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ trottoirs (APUR)
CREATE TABLE voirie.trottoir (
  objectid         integer PRIMARY KEY,
  largeur_m        numeric(6, 2) NOT NULL CONSTRAINT trottoir_largeur_ck CHECK (largeur_m >= 0),
  potelets         boolean,
  largeur_reduite  boolean GENERATED ALWAYS AS (largeur_m > 0 AND largeur_m < 1.40) STORED,
  longueur_m       numeric(10, 2) GENERATED ALWAYS AS (round(ST_Length(geom)::numeric, 2)) STORED,
  geom             geometry(LineString, 2154) NOT NULL
                   CONSTRAINT trottoir_geom_valide_ck CHECK (ST_IsValid(geom))
                   CONSTRAINT trottoir_geom_non_vide_ck CHECK (NOT ST_IsEmpty(geom)),
  source           text NOT NULL CONSTRAINT trottoir_source_fk REFERENCES ref.source (id),
  date_import      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX trottoir_geom_gix ON voirie.trottoir USING gist (geom);
COMMENT ON TABLE voirie.trottoir IS 'Largeur des trottoirs (APUR), segments de bordure avec la largeur mesurée.';
COMMENT ON COLUMN voirie.trottoir.objectid IS 'Identifiant APUR du segment';
COMMENT ON COLUMN voirie.trottoir.largeur_m IS 'Largeur de trottoir en mètres (0 = non mesurée)';
COMMENT ON COLUMN voirie.trottoir.potelets IS 'Présence de potelets';
COMMENT ON COLUMN voirie.trottoir.largeur_reduite IS 'Largeur mesurée inférieure à 1,40 m, seuil du cheminement accessible (arrêté du 15 janvier 2007)';
COMMENT ON COLUMN voirie.trottoir.longueur_m IS 'Longueur du segment en mètres (calculée)';
COMMENT ON COLUMN voirie.trottoir.geom IS 'Géométrie (LineString, Lambert-93)';
COMMENT ON COLUMN voirie.trottoir.source IS 'Source (ref.source)';
COMMENT ON COLUMN voirie.trottoir.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ passages piétons (Ville)
CREATE TABLE voirie.passage_pieton (
  id                 integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  numero_adresse     text,
  nom_voie           text NOT NULL,
  longueur_m         numeric(5, 1) CONSTRAINT passage_pieton_longueur_ck CHECK (longueur_m BETWEEN 0 AND 100),
  largeur_m          numeric(5, 1) CONSTRAINT passage_pieton_largeur_ck CHECK (largeur_m BETWEEN 0 AND 20),
  potelet            text CONSTRAINT passage_pieton_potelet_fk REFERENCES voirie.dom_potelet (code),
  bande_podotactile  text CONSTRAINT passage_pieton_bande_podotactile_fk REFERENCES voirie.dom_bande_podotactile (code),
  conforme_pmr       boolean,
  abaissement        text CONSTRAINT passage_pieton_abaissement_fk REFERENCES voirie.dom_abaissement (code),
  bande_guidage      text CONSTRAINT passage_pieton_bande_guidage_fk REFERENCES voirie.dom_bande_guidage (code),
  etat_marquage      text CONSTRAINT passage_pieton_etat_marquage_fk REFERENCES voirie.dom_etat_marquage (code),
  id_quartier        smallint CONSTRAINT passage_pieton_id_quartier_fk REFERENCES ref.quartier (id),
  geom               geometry(Point, 2154) NOT NULL,
  source             text NOT NULL CONSTRAINT passage_pieton_source_fk REFERENCES ref.source (id),
  date_import        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX passage_pieton_geom_gix ON voirie.passage_pieton USING gist (geom);
COMMENT ON TABLE voirie.passage_pieton IS 'Passages piétons de Montreuil (Montreuil Data) avec leur équipement et l''état du marquage.';
COMMENT ON COLUMN voirie.passage_pieton.id IS 'Identifiant technique (la source n''en fournit pas)';
COMMENT ON COLUMN voirie.passage_pieton.numero_adresse IS 'Numéro d''adresse le plus proche';
COMMENT ON COLUMN voirie.passage_pieton.nom_voie IS 'Voie traversée';
COMMENT ON COLUMN voirie.passage_pieton.longueur_m IS 'Longueur de la traversée en mètres';
COMMENT ON COLUMN voirie.passage_pieton.largeur_m IS 'Largeur du passage en mètres';
COMMENT ON COLUMN voirie.passage_pieton.potelet IS 'Potelets en approche (domaine voirie.dom_potelet)';
COMMENT ON COLUMN voirie.passage_pieton.bande_podotactile IS 'Bande d''éveil de vigilance (domaine voirie.dom_bande_podotactile)';
COMMENT ON COLUMN voirie.passage_pieton.conforme_pmr IS 'Conforme aux normes d''accessibilité selon la Ville';
COMMENT ON COLUMN voirie.passage_pieton.abaissement IS 'Abaissement de bordure (domaine voirie.dom_abaissement)';
COMMENT ON COLUMN voirie.passage_pieton.bande_guidage IS 'Bande de guidage (domaine voirie.dom_bande_guidage)';
COMMENT ON COLUMN voirie.passage_pieton.etat_marquage IS 'État du marquage au sol (domaine voirie.dom_etat_marquage) – donnée réelle de la Ville';
COMMENT ON COLUMN voirie.passage_pieton.id_quartier IS 'Quartier (ref.quartier), calculé par l''ETL';
COMMENT ON COLUMN voirie.passage_pieton.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN voirie.passage_pieton.source IS 'Source (ref.source)';
COMMENT ON COLUMN voirie.passage_pieton.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ places PMR (Ville)
CREATE TABLE voirie.place_pmr (
  id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  numero_arrete   text,
  adresse         text NOT NULL,
  id_quartier     smallint CONSTRAINT place_pmr_id_quartier_fk REFERENCES ref.quartier (id),
  geom            geometry(Point, 2154) NOT NULL,
  source          text NOT NULL CONSTRAINT place_pmr_source_fk REFERENCES ref.source (id),
  date_import     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX place_pmr_geom_gix ON voirie.place_pmr USING gist (geom);
COMMENT ON TABLE voirie.place_pmr IS 'Places de stationnement réservées aux personnes à mobilité réduite (Montreuil Data).';
COMMENT ON COLUMN voirie.place_pmr.id IS 'Identifiant technique';
COMMENT ON COLUMN voirie.place_pmr.numero_arrete IS 'Référence de l''arrêté municipal';
COMMENT ON COLUMN voirie.place_pmr.adresse IS 'Adresse de la place';
COMMENT ON COLUMN voirie.place_pmr.id_quartier IS 'Quartier (ref.quartier), calculé par l''ETL';
COMMENT ON COLUMN voirie.place_pmr.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN voirie.place_pmr.source IS 'Source (ref.source)';
COMMENT ON COLUMN voirie.place_pmr.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ stationnement payant (Ville)
CREATE TABLE voirie.stationnement_payant (
  id                integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  cleabs_troncon    text NOT NULL,
  nom_voie          text NOT NULL,
  zone              text NOT NULL CONSTRAINT stationnement_payant_zone_fk REFERENCES voirie.dom_zone_stationnement (code),
  longueur_m        numeric(10, 2) GENERATED ALWAYS AS (round(ST_Length(geom)::numeric, 2)) STORED,
  geom              geometry(MultiLineString, 2154) NOT NULL
                    CONSTRAINT stationnement_payant_geom_valide_ck CHECK (ST_IsValid(geom))
                    CONSTRAINT stationnement_payant_geom_non_vide_ck CHECK (NOT ST_IsEmpty(geom)),
  source            text NOT NULL CONSTRAINT stationnement_payant_source_fk REFERENCES ref.source (id),
  date_import       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX stationnement_payant_geom_gix ON voirie.stationnement_payant USING gist (geom);
CREATE INDEX stationnement_payant_cleabs_idx ON voirie.stationnement_payant (cleabs_troncon);
COMMENT ON TABLE voirie.stationnement_payant IS 'Voies en stationnement payant par zone tarifaire (Montreuil Data), découpées sur les tronçons BD TOPO.';
COMMENT ON COLUMN voirie.stationnement_payant.id IS 'Identifiant technique';
COMMENT ON COLUMN voirie.stationnement_payant.cleabs_troncon IS 'Tronçon BD TOPO d''origine. Référence non contrainte (millésime BD TOPO '
  'de la Ville différent) : sa résolution dans voirie.troncon_route est mesurée par le contrôle qualité.';
COMMENT ON COLUMN voirie.stationnement_payant.nom_voie IS 'Nom de voie (forme abrégée BD TOPO)';
COMMENT ON COLUMN voirie.stationnement_payant.zone IS 'Zone tarifaire (domaine voirie.dom_zone_stationnement)';
COMMENT ON COLUMN voirie.stationnement_payant.longueur_m IS 'Longueur en mètres (calculée)';
COMMENT ON COLUMN voirie.stationnement_payant.geom IS 'Géométrie 2D (MultiLineString, Lambert-93)';
COMMENT ON COLUMN voirie.stationnement_payant.source IS 'Source (ref.source)';
COMMENT ON COLUMN voirie.stationnement_payant.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ mobilier urbain (OSM)
CREATE TABLE voirie.mobilier_urbain (
  osm_id        text PRIMARY KEY CONSTRAINT mobilier_urbain_osm_id_ck CHECK (osm_id ~ '^[nwr][0-9]+$'),
  type_mobilier text NOT NULL CONSTRAINT mobilier_urbain_type_mobilier_fk REFERENCES voirie.dom_type_mobilier (code),
  geom          geometry(Point, 2154) NOT NULL,
  source        text NOT NULL CONSTRAINT mobilier_urbain_source_fk REFERENCES ref.source (id),
  date_import   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX mobilier_urbain_geom_gix ON voirie.mobilier_urbain USING gist (geom);
COMMENT ON TABLE voirie.mobilier_urbain IS 'Bancs, corbeilles, fontaines et toilettes publiques (© les contributeurs d''OpenStreetMap, ODbL).';
COMMENT ON COLUMN voirie.mobilier_urbain.osm_id IS 'Identifiant OSM préfixé par le type d''objet (n nœud, w chemin, r relation)';
COMMENT ON COLUMN voirie.mobilier_urbain.type_mobilier IS 'Type de mobilier (domaine voirie.dom_type_mobilier)';
COMMENT ON COLUMN voirie.mobilier_urbain.geom IS 'Position (Point, Lambert-93) ; point intérieur pour les objets surfaciques';
COMMENT ON COLUMN voirie.mobilier_urbain.source IS 'Source (ref.source)';
COMMENT ON COLUMN voirie.mobilier_urbain.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ suivi d'état et interventions (FICTIF)
CREATE TABLE voirie.releve_etat_fictif (
  id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  n_sq_tv         bigint NOT NULL CONSTRAINT releve_etat_fictif_n_sq_tv_fk REFERENCES voirie.troncon_voie (n_sq_tv),
  date_releve     date NOT NULL,
  etat_chaussee   text NOT NULL CONSTRAINT releve_etat_fictif_etat_chaussee_fk REFERENCES voirie.dom_etat_chaussee (code),
  observation     text,
  donnee_fictive  boolean NOT NULL DEFAULT true CONSTRAINT releve_etat_fictif_donnee_fictive_ck CHECK (donnee_fictive),
  mention         text NOT NULL DEFAULT 'DONNÉES FICTIVES – démonstration'
                  CONSTRAINT releve_etat_fictif_mention_ck CHECK (mention = 'DONNÉES FICTIVES – démonstration'),
  date_import     timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT releve_etat_fictif_uk UNIQUE (n_sq_tv, date_releve)
);
COMMENT ON TABLE voirie.releve_etat_fictif IS 'DONNÉES FICTIVES – démonstration. Relevés d''état de chaussée simulés par tronçon de voie '
  '(aucune donnée ouverte n''existe). Rempli par le script de simulation de la Phase 4.';
COMMENT ON COLUMN voirie.releve_etat_fictif.id IS 'Identifiant technique';
COMMENT ON COLUMN voirie.releve_etat_fictif.n_sq_tv IS 'Tronçon de voie relevé (voirie.troncon_voie)';
COMMENT ON COLUMN voirie.releve_etat_fictif.date_releve IS 'Date du relevé (simulée)';
COMMENT ON COLUMN voirie.releve_etat_fictif.etat_chaussee IS 'Note d''état (domaine voirie.dom_etat_chaussee) – simulée';
COMMENT ON COLUMN voirie.releve_etat_fictif.observation IS 'Observation libre – simulée';
COMMENT ON COLUMN voirie.releve_etat_fictif.donnee_fictive IS 'Toujours vrai : la contrainte interdit d''y stocker des données présentées comme réelles';
COMMENT ON COLUMN voirie.releve_etat_fictif.mention IS 'Mention obligatoire reprise dans les légendes et exports';
COMMENT ON COLUMN voirie.releve_etat_fictif.date_import IS 'Date de chargement dans la base';

CREATE TABLE voirie.intervention_fictif (
  id                 integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  n_sq_tv            bigint NOT NULL CONSTRAINT intervention_fictif_n_sq_tv_fk REFERENCES voirie.troncon_voie (n_sq_tv),
  type_intervention  text NOT NULL CONSTRAINT intervention_fictif_type_intervention_fk REFERENCES voirie.dom_type_intervention (code),
  statut             text NOT NULL CONSTRAINT intervention_fictif_statut_fk REFERENCES voirie.dom_statut_intervention (code),
  date_debut         date NOT NULL,
  date_fin           date,
  cout_estime_eur    numeric(12, 2) CONSTRAINT intervention_fictif_cout_ck CHECK (cout_estime_eur >= 0),
  donnee_fictive     boolean NOT NULL DEFAULT true CONSTRAINT intervention_fictif_donnee_fictive_ck CHECK (donnee_fictive),
  mention            text NOT NULL DEFAULT 'DONNÉES FICTIVES – démonstration'
                     CONSTRAINT intervention_fictif_mention_ck CHECK (mention = 'DONNÉES FICTIVES – démonstration'),
  date_import        timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT intervention_fictif_dates_ck CHECK (date_fin IS NULL OR date_fin >= date_debut)
);
COMMENT ON TABLE voirie.intervention_fictif IS 'DONNÉES FICTIVES – démonstration. Interventions de voirie simulées par tronçon de voie. '
  'Rempli par le script de simulation de la Phase 4.';
COMMENT ON COLUMN voirie.intervention_fictif.id IS 'Identifiant technique';
COMMENT ON COLUMN voirie.intervention_fictif.n_sq_tv IS 'Tronçon de voie concerné (voirie.troncon_voie)';
COMMENT ON COLUMN voirie.intervention_fictif.type_intervention IS 'Type d''intervention (domaine voirie.dom_type_intervention)';
COMMENT ON COLUMN voirie.intervention_fictif.statut IS 'Statut (domaine voirie.dom_statut_intervention)';
COMMENT ON COLUMN voirie.intervention_fictif.date_debut IS 'Date de début – simulée';
COMMENT ON COLUMN voirie.intervention_fictif.date_fin IS 'Date de fin – simulée';
COMMENT ON COLUMN voirie.intervention_fictif.cout_estime_eur IS 'Coût estimé en euros – simulé';
COMMENT ON COLUMN voirie.intervention_fictif.donnee_fictive IS 'Toujours vrai : la contrainte interdit d''y stocker des données présentées comme réelles';
COMMENT ON COLUMN voirie.intervention_fictif.mention IS 'Mention obligatoire reprise dans les légendes et exports';
COMMENT ON COLUMN voirie.intervention_fictif.date_import IS 'Date de chargement dans la base';
