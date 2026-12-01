-- =====================================================================================
-- sig_montreuil — 03 Schéma mobilite : vélo, transports collectifs, accidents, recharge, réseau piéton
-- =====================================================================================

-- ------------------------------------------------------------------ domaines
CALL ref.creer_domaine('mobilite', 'dom_categorie_cyclable', 'catégorie cartographique d''aménagement cyclable (légende des cartes SAMD)');
CALL ref.creer_domaine('mobilite', 'dom_amenagement_cyclable', 'type d''aménagement cyclable (schéma national BNAC, Etalab)');
ALTER TABLE mobilite.dom_amenagement_cyclable
  ADD COLUMN categorie text CONSTRAINT dom_amenagement_cyclable_categorie_fk REFERENCES mobilite.dom_categorie_cyclable (code);
COMMENT ON COLUMN mobilite.dom_amenagement_cyclable.categorie IS
  'Regroupement cartographique (mobilite.dom_categorie_cyclable), équivalent d''un sous-type Esri';
CALL ref.creer_domaine('mobilite', 'dom_regime_circulation', 'régime de circulation de la voie (schéma BNAC)');
CALL ref.creer_domaine('mobilite', 'dom_sens_amenagement', 'sens de l''aménagement cyclable (schéma BNAC)');
CALL ref.creer_domaine('mobilite', 'dom_localisation_amenagement', 'position de l''aménagement cyclable (schéma BNAC)');
CALL ref.creer_domaine('mobilite', 'dom_revetement_cyclable', 'qualité du revêtement cyclable (schéma BNAC)');
CALL ref.creer_domaine('mobilite', 'dom_type_stationnement_velo', 'type de stationnement vélo – nomenclature du projet');
CALL ref.creer_domaine('mobilite', 'dom_mode_tc', 'mode de transport collectif');
CALL ref.creer_domaine('mobilite', 'dom_accessibilite_arret', 'accessibilité d''un arrêt de transport collectif (IDFM)');
CALL ref.creer_domaine('mobilite', 'dom_luminosite', 'conditions d''éclairage de l''accident (BAAC, ONISR)');
CALL ref.creer_domaine('mobilite', 'dom_agglomeration', 'localisation en ou hors agglomération (BAAC, ONISR)');
CALL ref.creer_domaine('mobilite', 'dom_intersection', 'type d''intersection (BAAC, ONISR)');
CALL ref.creer_domaine('mobilite', 'dom_conditions_atmo', 'conditions atmosphériques (BAAC, ONISR)');
CALL ref.creer_domaine('mobilite', 'dom_type_collision', 'type de collision (BAAC, ONISR)');
CALL ref.creer_domaine('mobilite', 'dom_gravite_accident', 'gravité de l''accident, déduite de la victime la plus atteinte – nomenclature du projet');
CALL ref.creer_domaine('mobilite', 'dom_categorie_usager', 'catégorie d''usager (BAAC, ONISR)');
CALL ref.creer_domaine('mobilite', 'dom_gravite_usager', 'gravité de blessure de l''usager (BAAC, ONISR)');
CALL ref.creer_domaine('mobilite', 'dom_sexe', 'sexe de l''usager (BAAC, ONISR)');
CALL ref.creer_domaine('mobilite', 'dom_motif_trajet', 'motif du déplacement au moment de l''accident (BAAC, ONISR)');
CALL ref.creer_domaine('mobilite', 'dom_categorie_vehicule', 'catégorie du véhicule (BAAC, ONISR)');
ALTER TABLE mobilite.dom_categorie_vehicule ADD COLUMN groupe text;
COMMENT ON COLUMN mobilite.dom_categorie_vehicule.groupe IS 'Regroupement d''analyse du projet (vélo, EDP, deux-roues motorisé, VL, VU-PL, TC, autre)';
CALL ref.creer_domaine('mobilite', 'dom_implantation_irve', 'implantation de la station de recharge (schéma IRVE statique)');
CALL ref.creer_domaine('mobilite', 'dom_condition_acces_irve', 'condition d''accès au point de recharge (schéma IRVE statique)');
CALL ref.creer_domaine('mobilite', 'dom_accessibilite_pmr_irve', 'accessibilité PMR du point de recharge (schéma IRVE statique)');
CALL ref.creer_domaine('mobilite', 'dom_avancement_vif', 'état d''avancement d''un tronçon du réseau Vélo Île-de-France (Région)');

-- ------------------------------------------------------------------ aménagements cyclables (BNAC / Geovelo)
CREATE TABLE mobilite.amenagement_cyclable (
  id_local            text PRIMARY KEY,
  id_osm              text,
  code_insee          char(5) NOT NULL CONSTRAINT amenagement_cyclable_code_insee_fk REFERENCES ref.commune (code_insee),
  amenagement_droit   text NOT NULL CONSTRAINT amenagement_cyclable_amenagement_droit_fk REFERENCES mobilite.dom_amenagement_cyclable (code),
  amenagement_gauche  text NOT NULL CONSTRAINT amenagement_cyclable_amenagement_gauche_fk REFERENCES mobilite.dom_amenagement_cyclable (code),
  regime_droit        text CONSTRAINT amenagement_cyclable_regime_droit_fk REFERENCES mobilite.dom_regime_circulation (code),
  regime_gauche       text CONSTRAINT amenagement_cyclable_regime_gauche_fk REFERENCES mobilite.dom_regime_circulation (code),
  sens_droit          text CONSTRAINT amenagement_cyclable_sens_droit_fk REFERENCES mobilite.dom_sens_amenagement (code),
  sens_gauche         text CONSTRAINT amenagement_cyclable_sens_gauche_fk REFERENCES mobilite.dom_sens_amenagement (code),
  localisation_droit  text CONSTRAINT amenagement_cyclable_localisation_droit_fk REFERENCES mobilite.dom_localisation_amenagement (code),
  localisation_gauche text CONSTRAINT amenagement_cyclable_localisation_gauche_fk REFERENCES mobilite.dom_localisation_amenagement (code),
  revetement_droit    text CONSTRAINT amenagement_cyclable_revetement_droit_fk REFERENCES mobilite.dom_revetement_cyclable (code),
  revetement_gauche   text CONSTRAINT amenagement_cyclable_revetement_gauche_fk REFERENCES mobilite.dom_revetement_cyclable (code),
  numero_itineraire   text,
  vitesse_trafic      smallint CONSTRAINT amenagement_cyclable_vitesse_ck CHECK (vitesse_trafic BETWEEN 0 AND 130),
  eclairage           boolean,
  categorie           text NOT NULL CONSTRAINT amenagement_cyclable_categorie_fk REFERENCES mobilite.dom_categorie_cyclable (code),
  nb_cotes_amenages   smallint NOT NULL CONSTRAINT amenagement_cyclable_nb_cotes_ck CHECK (nb_cotes_amenages BETWEEN 0 AND 2),
  date_maj_source     date,
  id_quartier         smallint CONSTRAINT amenagement_cyclable_id_quartier_fk REFERENCES ref.quartier (id),
  longueur_m          numeric(10, 2) GENERATED ALWAYS AS (round(ST_Length(geom)::numeric, 2)) STORED,
  geom                geometry(LineString, 2154) NOT NULL
                      CONSTRAINT amenagement_cyclable_geom_valide_ck CHECK (ST_IsValid(geom))
                      CONSTRAINT amenagement_cyclable_geom_non_vide_ck CHECK (NOT ST_IsEmpty(geom) AND ST_Length(geom) > 0),
  source              text NOT NULL CONSTRAINT amenagement_cyclable_source_fk REFERENCES ref.source (id),
  date_import         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX amenagement_cyclable_geom_gix ON mobilite.amenagement_cyclable USING gist (geom);
CREATE INDEX amenagement_cyclable_categorie_idx ON mobilite.amenagement_cyclable (categorie);
COMMENT ON TABLE mobilite.amenagement_cyclable IS 'Aménagements cyclables au format national BNAC (Geovelo, issu d''OpenStreetMap, ODbL). '
  'Chaque tronçon décrit ses deux côtés (droit / gauche par rapport au sens de numérisation).';
COMMENT ON COLUMN mobilite.amenagement_cyclable.id_local IS 'Identifiant BNAC du tronçon';
COMMENT ON COLUMN mobilite.amenagement_cyclable.id_osm IS 'Identifiant du chemin OpenStreetMap d''origine';
COMMENT ON COLUMN mobilite.amenagement_cyclable.code_insee IS 'Commune (ref.commune)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.amenagement_droit IS 'Aménagement côté droit (domaine mobilite.dom_amenagement_cyclable)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.amenagement_gauche IS 'Aménagement côté gauche (domaine mobilite.dom_amenagement_cyclable)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.regime_droit IS 'Régime de circulation côté droit (domaine mobilite.dom_regime_circulation)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.regime_gauche IS 'Régime de circulation côté gauche (domaine mobilite.dom_regime_circulation)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.sens_droit IS 'Sens de l''aménagement droit (domaine mobilite.dom_sens_amenagement)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.sens_gauche IS 'Sens de l''aménagement gauche (domaine mobilite.dom_sens_amenagement)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.localisation_droit IS 'Position de l''aménagement droit (domaine mobilite.dom_localisation_amenagement)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.localisation_gauche IS 'Position de l''aménagement gauche (domaine mobilite.dom_localisation_amenagement)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.revetement_droit IS 'Revêtement côté droit (domaine mobilite.dom_revetement_cyclable)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.revetement_gauche IS 'Revêtement côté gauche (domaine mobilite.dom_revetement_cyclable)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.numero_itineraire IS 'Numéro d''itinéraire (ex. RCO, V9)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.vitesse_trafic IS 'Vitesse maximale autorisée de la voie support (km/h)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.eclairage IS 'Voie éclairée';
COMMENT ON COLUMN mobilite.amenagement_cyclable.categorie IS 'Catégorie cartographique retenue pour le tronçon (aménagement le plus protecteur des deux côtés), '
  'calculée par l''ETL (domaine mobilite.dom_categorie_cyclable)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.nb_cotes_amenages IS 'Nombre de côtés aménagés (0, 1 ou 2), pour le calcul du linéaire cyclable';
COMMENT ON COLUMN mobilite.amenagement_cyclable.date_maj_source IS 'Date de mise à jour déclarée par la source';
COMMENT ON COLUMN mobilite.amenagement_cyclable.id_quartier IS 'Quartier contenant le milieu du tronçon (ref.quartier), calculé par l''ETL';
COMMENT ON COLUMN mobilite.amenagement_cyclable.longueur_m IS 'Longueur de voirie en mètres (calculée)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.geom IS 'Géométrie (LineString, Lambert-93)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.source IS 'Source (ref.source)';
COMMENT ON COLUMN mobilite.amenagement_cyclable.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ réseau Vélo Île-de-France (Région)
CREATE TABLE mobilite.itineraire_vif (
  gidtroncon        text PRIMARY KEY,
  lignes            text NOT NULL,
  avancement        text NOT NULL CONSTRAINT itineraire_vif_avancement_fk REFERENCES mobilite.dom_avancement_vif (code),
  type_amenagement  text,
  longueur_m        numeric(10, 2) GENERATED ALWAYS AS (round(ST_Length(geom)::numeric, 2)) STORED,
  geom              geometry(MultiLineString, 2154) NOT NULL
                    CONSTRAINT itineraire_vif_geom_valide_ck CHECK (ST_IsValid(geom)),
  source            text NOT NULL CONSTRAINT itineraire_vif_source_fk REFERENCES ref.source (id),
  date_import       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX itineraire_vif_geom_gix ON mobilite.itineraire_vif USING gist (geom);
COMMENT ON TABLE mobilite.itineraire_vif IS 'Tronçons du réseau Vélo Île-de-France (VIF) dans l''emprise (Région Île-de-France).';
COMMENT ON COLUMN mobilite.itineraire_vif.gidtroncon IS 'Identifiant régional du tronçon';
COMMENT ON COLUMN mobilite.itineraire_vif.lignes IS 'Lignes VIF empruntant le tronçon (ex. V4, V9)';
COMMENT ON COLUMN mobilite.itineraire_vif.avancement IS 'État d''avancement (domaine mobilite.dom_avancement_vif)';
COMMENT ON COLUMN mobilite.itineraire_vif.type_amenagement IS 'Type d''aménagement déclaré';
COMMENT ON COLUMN mobilite.itineraire_vif.longueur_m IS 'Longueur en mètres (calculée)';
COMMENT ON COLUMN mobilite.itineraire_vif.geom IS 'Géométrie (MultiLineString, Lambert-93)';
COMMENT ON COLUMN mobilite.itineraire_vif.source IS 'Source (ref.source)';
COMMENT ON COLUMN mobilite.itineraire_vif.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ stationnement vélo (multi-sources)
CREATE TABLE mobilite.stationnement_velo (
  id                 integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  id_source          text NOT NULL,
  type_stationnement text NOT NULL CONSTRAINT stationnement_velo_type_fk REFERENCES mobilite.dom_type_stationnement_velo (code),
  nb_places          integer CONSTRAINT stationnement_velo_nb_places_ck CHECK (nb_places >= 0),
  couvert            boolean,
  acces_public       boolean,
  date_maj_source    date,
  id_quartier        smallint CONSTRAINT stationnement_velo_id_quartier_fk REFERENCES ref.quartier (id),
  geom               geometry(Point, 2154) NOT NULL,
  source             text NOT NULL CONSTRAINT stationnement_velo_source_fk REFERENCES ref.source (id),
  date_import        timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT stationnement_velo_source_uk UNIQUE (source, id_source)
);
CREATE INDEX stationnement_velo_geom_gix ON mobilite.stationnement_velo USING gist (geom);
COMMENT ON TABLE mobilite.stationnement_velo IS 'Stationnement vélo : arceaux et vélobox de la Ville, stationnements OpenStreetMap. Les sources se recouvrent : '
  'les doublons probables entre sources sont mesurés par le contrôle qualité, pas supprimés.';
COMMENT ON COLUMN mobilite.stationnement_velo.id IS 'Identifiant technique';
COMMENT ON COLUMN mobilite.stationnement_velo.id_source IS 'Identifiant dans la source (OSM préfixé, n° Ville)';
COMMENT ON COLUMN mobilite.stationnement_velo.type_stationnement IS 'Type de stationnement (domaine mobilite.dom_type_stationnement_velo)';
COMMENT ON COLUMN mobilite.stationnement_velo.nb_places IS 'Nombre de places vélo';
COMMENT ON COLUMN mobilite.stationnement_velo.couvert IS 'Stationnement abrité';
COMMENT ON COLUMN mobilite.stationnement_velo.acces_public IS 'Ouvert au public (faux : clients, résidents, privé)';
COMMENT ON COLUMN mobilite.stationnement_velo.date_maj_source IS 'Date de mise à jour dans la source';
COMMENT ON COLUMN mobilite.stationnement_velo.id_quartier IS 'Quartier (ref.quartier), calculé par l''ETL';
COMMENT ON COLUMN mobilite.stationnement_velo.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN mobilite.stationnement_velo.source IS 'Source (ref.source)';
COMMENT ON COLUMN mobilite.stationnement_velo.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ Vélib'
CREATE TABLE mobilite.station_velib (
  stationcode  text PRIMARY KEY,
  nom          text NOT NULL,
  capacite     integer CONSTRAINT station_velib_capacite_ck CHECK (capacite >= 0),
  geom         geometry(Point, 2154) NOT NULL,
  source       text NOT NULL CONSTRAINT station_velib_source_fk REFERENCES ref.source (id),
  date_import  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX station_velib_geom_gix ON mobilite.station_velib USING gist (geom);
COMMENT ON TABLE mobilite.station_velib IS 'Stations Vélib'' Métropole (emplacement et capacité).';
COMMENT ON COLUMN mobilite.station_velib.stationcode IS 'Code de la station';
COMMENT ON COLUMN mobilite.station_velib.nom IS 'Nom de la station';
COMMENT ON COLUMN mobilite.station_velib.capacite IS 'Nombre de bornettes';
COMMENT ON COLUMN mobilite.station_velib.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN mobilite.station_velib.source IS 'Source (ref.source)';
COMMENT ON COLUMN mobilite.station_velib.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ transports collectifs (IDFM)
CREATE TABLE mobilite.arret_tc (
  arrid          text PRIMARY KEY,
  nom            text NOT NULL,
  mode           text NOT NULL CONSTRAINT arret_tc_mode_fk REFERENCES mobilite.dom_mode_tc (code),
  id_zone_arret  text,
  code_insee     char(5) CONSTRAINT arret_tc_code_insee_fk REFERENCES ref.commune (code_insee),
  accessibilite  text CONSTRAINT arret_tc_accessibilite_fk REFERENCES mobilite.dom_accessibilite_arret (code),
  geom           geometry(Point, 2154) NOT NULL,
  source         text NOT NULL CONSTRAINT arret_tc_source_fk REFERENCES ref.source (id),
  date_import    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX arret_tc_geom_gix ON mobilite.arret_tc USING gist (geom);
COMMENT ON TABLE mobilite.arret_tc IS 'Arrêts de transport collectif (référentiel des arrêts IDFM) : bus, métro, tramway, train.';
COMMENT ON COLUMN mobilite.arret_tc.arrid IS 'Identifiant IDFM de l''arrêt';
COMMENT ON COLUMN mobilite.arret_tc.nom IS 'Nom de l''arrêt';
COMMENT ON COLUMN mobilite.arret_tc.mode IS 'Mode (domaine mobilite.dom_mode_tc)';
COMMENT ON COLUMN mobilite.arret_tc.id_zone_arret IS 'Zone d''arrêt (ZdA) de rattachement';
COMMENT ON COLUMN mobilite.arret_tc.code_insee IS 'Commune (ref.commune)';
COMMENT ON COLUMN mobilite.arret_tc.accessibilite IS 'Accessibilité UFR (domaine mobilite.dom_accessibilite_arret)';
COMMENT ON COLUMN mobilite.arret_tc.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN mobilite.arret_tc.source IS 'Source (ref.source)';
COMMENT ON COLUMN mobilite.arret_tc.date_import IS 'Date de chargement dans la base';

CREATE TABLE mobilite.gare (
  id_gare            integer PRIMARY KEY,
  nom                text NOT NULL,
  ligne              text NOT NULL,
  mode               text NOT NULL CONSTRAINT gare_mode_fk REFERENCES mobilite.dom_mode_tc (code),
  exploitant         text,
  date_mise_service  date,
  geom               geometry(Point, 2154) NOT NULL,
  source             text NOT NULL CONSTRAINT gare_source_fk REFERENCES ref.source (id),
  date_import        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX gare_geom_gix ON mobilite.gare USING gist (geom);
COMMENT ON TABLE mobilite.gare IS 'Gares et stations du réseau ferré (métro, RER, tramway), une ligne par couple gare × ligne (IDFM).';
COMMENT ON COLUMN mobilite.gare.id_gare IS 'Identifiant IDFM du couple gare × ligne';
COMMENT ON COLUMN mobilite.gare.nom IS 'Nom de la gare';
COMMENT ON COLUMN mobilite.gare.ligne IS 'Ligne desservie (ex. METRO 9)';
COMMENT ON COLUMN mobilite.gare.mode IS 'Mode (domaine mobilite.dom_mode_tc)';
COMMENT ON COLUMN mobilite.gare.exploitant IS 'Exploitant';
COMMENT ON COLUMN mobilite.gare.date_mise_service IS 'Date de mise en service';
COMMENT ON COLUMN mobilite.gare.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN mobilite.gare.source IS 'Source (ref.source)';
COMMENT ON COLUMN mobilite.gare.date_import IS 'Date de chargement dans la base';

CREATE TABLE mobilite.ligne_tc (
  id            integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  id_ligne      text NOT NULL,
  ligne         text NOT NULL,
  mode          text NOT NULL CONSTRAINT ligne_tc_mode_fk REFERENCES mobilite.dom_mode_tc (code),
  exploitant    text,
  couleur       char(7) CONSTRAINT ligne_tc_couleur_ck CHECK (couleur ~ '^#[0-9A-F]{6}$'),
  geom          geometry(MultiLineString, 2154) NOT NULL
                CONSTRAINT ligne_tc_geom_valide_ck CHECK (ST_IsValid(geom)),
  source        text NOT NULL CONSTRAINT ligne_tc_source_fk REFERENCES ref.source (id),
  date_import   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ligne_tc_geom_gix ON mobilite.ligne_tc USING gist (geom);
COMMENT ON TABLE mobilite.ligne_tc IS 'Tracés des lignes ferrées (métro, RER, train, tramway) avec la couleur officielle de ligne (IDFM).';
COMMENT ON COLUMN mobilite.ligne_tc.id IS 'Identifiant technique (une ligne peut avoir plusieurs tracés)';
COMMENT ON COLUMN mobilite.ligne_tc.id_ligne IS 'Identifiant IDFM de la ligne commerciale';
COMMENT ON COLUMN mobilite.ligne_tc.ligne IS 'Nom commercial (ex. METRO 9)';
COMMENT ON COLUMN mobilite.ligne_tc.mode IS 'Mode (domaine mobilite.dom_mode_tc)';
COMMENT ON COLUMN mobilite.ligne_tc.exploitant IS 'Exploitant';
COMMENT ON COLUMN mobilite.ligne_tc.couleur IS 'Couleur web officielle de la ligne (#RRGGBB)';
COMMENT ON COLUMN mobilite.ligne_tc.geom IS 'Géométrie (MultiLineString, Lambert-93)';
COMMENT ON COLUMN mobilite.ligne_tc.source IS 'Source (ref.source)';
COMMENT ON COLUMN mobilite.ligne_tc.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ accidents corporels (BAAC)
CREATE TABLE mobilite.accident (
  num_acc            text PRIMARY KEY CONSTRAINT accident_num_acc_ck CHECK (num_acc ~ '^[0-9]{12}$'),
  date_accident      date NOT NULL,
  heure              time,
  annee              smallint NOT NULL CONSTRAINT accident_annee_ck CHECK (annee BETWEEN 2005 AND 2100),
  code_insee         char(5) NOT NULL CONSTRAINT accident_code_insee_fk REFERENCES ref.commune (code_insee),
  agglomeration      text CONSTRAINT accident_agglomeration_fk REFERENCES mobilite.dom_agglomeration (code),
  luminosite         text CONSTRAINT accident_luminosite_fk REFERENCES mobilite.dom_luminosite (code),
  intersection       text CONSTRAINT accident_intersection_fk REFERENCES mobilite.dom_intersection (code),
  conditions_atmo    text CONSTRAINT accident_conditions_atmo_fk REFERENCES mobilite.dom_conditions_atmo (code),
  type_collision     text CONSTRAINT accident_type_collision_fk REFERENCES mobilite.dom_type_collision (code),
  adresse            text,
  nb_usagers         smallint NOT NULL CONSTRAINT accident_nb_usagers_ck CHECK (nb_usagers >= 0),
  nb_tues            smallint NOT NULL CONSTRAINT accident_nb_tues_ck CHECK (nb_tues >= 0),
  nb_hospitalises    smallint NOT NULL CONSTRAINT accident_nb_hospitalises_ck CHECK (nb_hospitalises >= 0),
  nb_blesses_legers  smallint NOT NULL CONSTRAINT accident_nb_blesses_legers_ck CHECK (nb_blesses_legers >= 0),
  nb_vehicules       smallint NOT NULL CONSTRAINT accident_nb_vehicules_ck CHECK (nb_vehicules >= 0),
  pieton_implique    boolean NOT NULL,
  velo_implique      boolean NOT NULL,
  edp_implique       boolean NOT NULL,
  gravite            text NOT NULL CONSTRAINT accident_gravite_fk REFERENCES mobilite.dom_gravite_accident (code),
  id_quartier        smallint CONSTRAINT accident_id_quartier_fk REFERENCES ref.quartier (id),
  geom               geometry(Point, 2154) NOT NULL,
  source             text NOT NULL CONSTRAINT accident_source_fk REFERENCES ref.source (id),
  date_import        timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT accident_victimes_ck CHECK (nb_tues + nb_hospitalises + nb_blesses_legers <= nb_usagers)
);
CREATE INDEX accident_geom_gix ON mobilite.accident USING gist (geom);
CREATE INDEX accident_annee_idx ON mobilite.accident (annee);
COMMENT ON TABLE mobilite.accident IS 'Accidents corporels de la circulation 2021-2025 dans l''emprise (BAAC, ONISR – ministère de l''Intérieur).';
COMMENT ON COLUMN mobilite.accident.num_acc IS 'Numéro d''accident (identifiant BAAC)';
COMMENT ON COLUMN mobilite.accident.date_accident IS 'Date de l''accident';
COMMENT ON COLUMN mobilite.accident.heure IS 'Heure de l''accident';
COMMENT ON COLUMN mobilite.accident.annee IS 'Année';
COMMENT ON COLUMN mobilite.accident.code_insee IS 'Commune (ref.commune)';
COMMENT ON COLUMN mobilite.accident.agglomeration IS 'En ou hors agglomération (domaine mobilite.dom_agglomeration)';
COMMENT ON COLUMN mobilite.accident.luminosite IS 'Éclairage (domaine mobilite.dom_luminosite)';
COMMENT ON COLUMN mobilite.accident.intersection IS 'Type d''intersection (domaine mobilite.dom_intersection)';
COMMENT ON COLUMN mobilite.accident.conditions_atmo IS 'Conditions atmosphériques (domaine mobilite.dom_conditions_atmo)';
COMMENT ON COLUMN mobilite.accident.type_collision IS 'Type de collision (domaine mobilite.dom_type_collision)';
COMMENT ON COLUMN mobilite.accident.adresse IS 'Adresse saisie par les forces de l''ordre';
COMMENT ON COLUMN mobilite.accident.nb_usagers IS 'Nombre d''usagers impliqués';
COMMENT ON COLUMN mobilite.accident.nb_tues IS 'Nombre de tués (décès à 30 jours)';
COMMENT ON COLUMN mobilite.accident.nb_hospitalises IS 'Nombre de blessés hospitalisés plus de 24 h';
COMMENT ON COLUMN mobilite.accident.nb_blesses_legers IS 'Nombre de blessés légers';
COMMENT ON COLUMN mobilite.accident.nb_vehicules IS 'Nombre de véhicules impliqués';
COMMENT ON COLUMN mobilite.accident.pieton_implique IS 'Au moins un piéton impliqué';
COMMENT ON COLUMN mobilite.accident.velo_implique IS 'Au moins une bicyclette ou un VAE impliqué';
COMMENT ON COLUMN mobilite.accident.edp_implique IS 'Au moins un engin de déplacement personnel impliqué';
COMMENT ON COLUMN mobilite.accident.gravite IS 'Gravité de l''accident (domaine mobilite.dom_gravite_accident), calculée par l''ETL';
COMMENT ON COLUMN mobilite.accident.id_quartier IS 'Quartier (ref.quartier), calculé par l''ETL';
COMMENT ON COLUMN mobilite.accident.geom IS 'Position déclarée (Point, Lambert-93)';
COMMENT ON COLUMN mobilite.accident.source IS 'Source (ref.source)';
COMMENT ON COLUMN mobilite.accident.date_import IS 'Date de chargement dans la base';

CREATE TABLE mobilite.accident_vehicule (
  id_vehicule         text PRIMARY KEY,
  num_acc             text NOT NULL CONSTRAINT accident_vehicule_num_acc_fk REFERENCES mobilite.accident (num_acc) ON DELETE CASCADE,
  num_veh             text NOT NULL,
  categorie_vehicule  text CONSTRAINT accident_vehicule_categorie_fk REFERENCES mobilite.dom_categorie_vehicule (code),
  date_import         timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT accident_vehicule_uk UNIQUE (num_acc, num_veh)
);
COMMENT ON TABLE mobilite.accident_vehicule IS 'Véhicules impliqués dans les accidents (BAAC) – relation 1-n avec mobilite.accident.';
COMMENT ON COLUMN mobilite.accident_vehicule.id_vehicule IS 'Identifiant BAAC du véhicule';
COMMENT ON COLUMN mobilite.accident_vehicule.num_acc IS 'Accident (mobilite.accident)';
COMMENT ON COLUMN mobilite.accident_vehicule.num_veh IS 'Lettre du véhicule dans l''accident (A01, B01…)';
COMMENT ON COLUMN mobilite.accident_vehicule.categorie_vehicule IS 'Catégorie du véhicule (domaine mobilite.dom_categorie_vehicule)';
COMMENT ON COLUMN mobilite.accident_vehicule.date_import IS 'Date de chargement dans la base';

CREATE TABLE mobilite.accident_usager (
  id_usager         text PRIMARY KEY,
  num_acc           text NOT NULL CONSTRAINT accident_usager_num_acc_fk REFERENCES mobilite.accident (num_acc) ON DELETE CASCADE,
  id_vehicule       text CONSTRAINT accident_usager_id_vehicule_fk REFERENCES mobilite.accident_vehicule (id_vehicule) ON DELETE CASCADE,
  categorie_usager  text NOT NULL CONSTRAINT accident_usager_categorie_fk REFERENCES mobilite.dom_categorie_usager (code),
  gravite           text NOT NULL CONSTRAINT accident_usager_gravite_fk REFERENCES mobilite.dom_gravite_usager (code),
  sexe              text CONSTRAINT accident_usager_sexe_fk REFERENCES mobilite.dom_sexe (code),
  annee_naissance   smallint CONSTRAINT accident_usager_annee_naissance_ck CHECK (annee_naissance BETWEEN 1900 AND 2100),
  motif_trajet      text CONSTRAINT accident_usager_motif_trajet_fk REFERENCES mobilite.dom_motif_trajet (code),
  date_import       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX accident_usager_num_acc_idx ON mobilite.accident_usager (num_acc);
COMMENT ON TABLE mobilite.accident_usager IS 'Usagers impliqués dans les accidents (BAAC) – relation 1-n avec mobilite.accident ; '
  'un piéton est rattaché au véhicule qui l''a heurté.';
COMMENT ON COLUMN mobilite.accident_usager.id_usager IS 'Identifiant BAAC de l''usager';
COMMENT ON COLUMN mobilite.accident_usager.num_acc IS 'Accident (mobilite.accident)';
COMMENT ON COLUMN mobilite.accident_usager.id_vehicule IS 'Véhicule de l''usager ou ayant heurté le piéton (mobilite.accident_vehicule)';
COMMENT ON COLUMN mobilite.accident_usager.categorie_usager IS 'Conducteur, passager ou piéton (domaine mobilite.dom_categorie_usager)';
COMMENT ON COLUMN mobilite.accident_usager.gravite IS 'Gravité (domaine mobilite.dom_gravite_usager)';
COMMENT ON COLUMN mobilite.accident_usager.sexe IS 'Sexe (domaine mobilite.dom_sexe)';
COMMENT ON COLUMN mobilite.accident_usager.annee_naissance IS 'Année de naissance';
COMMENT ON COLUMN mobilite.accident_usager.motif_trajet IS 'Motif du déplacement (domaine mobilite.dom_motif_trajet)';
COMMENT ON COLUMN mobilite.accident_usager.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ recharge des véhicules électriques (IRVE)
CREATE TABLE mobilite.point_recharge (
  id_pdc_itinerance      text PRIMARY KEY,
  id_station_itinerance  text NOT NULL,
  nom_station            text NOT NULL,
  nom_amenageur          text,
  nom_operateur          text,
  implantation           text NOT NULL CONSTRAINT point_recharge_implantation_fk REFERENCES mobilite.dom_implantation_irve (code),
  puissance_kw           numeric(7, 2) NOT NULL CONSTRAINT point_recharge_puissance_ck CHECK (puissance_kw > 0 AND puissance_kw <= 1000),
  condition_acces        text NOT NULL CONSTRAINT point_recharge_condition_acces_fk REFERENCES mobilite.dom_condition_acces_irve (code),
  accessibilite_pmr      text NOT NULL CONSTRAINT point_recharge_accessibilite_pmr_fk REFERENCES mobilite.dom_accessibilite_pmr_irve (code),
  date_mise_service      date,
  date_maj_source        date,
  code_insee             char(5) CONSTRAINT point_recharge_code_insee_fk REFERENCES ref.commune (code_insee),
  geom                   geometry(Point, 2154) NOT NULL,
  source                 text NOT NULL CONSTRAINT point_recharge_source_fk REFERENCES ref.source (id),
  date_import            timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX point_recharge_geom_gix ON mobilite.point_recharge USING gist (geom);
COMMENT ON TABLE mobilite.point_recharge IS 'Points de recharge pour véhicules électriques (base nationale IRVE consolidée, Etalab).';
COMMENT ON COLUMN mobilite.point_recharge.id_pdc_itinerance IS 'Identifiant national du point de charge';
COMMENT ON COLUMN mobilite.point_recharge.id_station_itinerance IS 'Identifiant national de la station';
COMMENT ON COLUMN mobilite.point_recharge.nom_station IS 'Nom de la station';
COMMENT ON COLUMN mobilite.point_recharge.nom_amenageur IS 'Aménageur';
COMMENT ON COLUMN mobilite.point_recharge.nom_operateur IS 'Opérateur';
COMMENT ON COLUMN mobilite.point_recharge.implantation IS 'Implantation (domaine mobilite.dom_implantation_irve)';
COMMENT ON COLUMN mobilite.point_recharge.puissance_kw IS 'Puissance nominale en kW';
COMMENT ON COLUMN mobilite.point_recharge.condition_acces IS 'Condition d''accès (domaine mobilite.dom_condition_acces_irve)';
COMMENT ON COLUMN mobilite.point_recharge.accessibilite_pmr IS 'Accessibilité PMR (domaine mobilite.dom_accessibilite_pmr_irve)';
COMMENT ON COLUMN mobilite.point_recharge.date_mise_service IS 'Date de mise en service';
COMMENT ON COLUMN mobilite.point_recharge.date_maj_source IS 'Date de mise à jour dans la base nationale';
COMMENT ON COLUMN mobilite.point_recharge.code_insee IS 'Commune déclarée (ref.commune)';
COMMENT ON COLUMN mobilite.point_recharge.geom IS 'Position (Point, Lambert-93), coordonnées consolidées par Etalab';
COMMENT ON COLUMN mobilite.point_recharge.source IS 'Source (ref.source)';
COMMENT ON COLUMN mobilite.point_recharge.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ réseau piéton routable (OSM)
CREATE TABLE mobilite.reseau_pieton_noeud (
  osm_id       bigint PRIMARY KEY,
  nb_rues      smallint NOT NULL CONSTRAINT reseau_pieton_noeud_nb_rues_ck CHECK (nb_rues >= 0),
  type_noeud   text,
  geom         geometry(Point, 2154) NOT NULL,
  source       text NOT NULL CONSTRAINT reseau_pieton_noeud_source_fk REFERENCES ref.source (id),
  date_import  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX reseau_pieton_noeud_geom_gix ON mobilite.reseau_pieton_noeud USING gist (geom);
COMMENT ON TABLE mobilite.reseau_pieton_noeud IS 'Nœuds du graphe piéton (intersections et extrémités), issus d''OpenStreetMap via OSMnx (ODbL).';
COMMENT ON COLUMN mobilite.reseau_pieton_noeud.osm_id IS 'Identifiant du nœud OSM';
COMMENT ON COLUMN mobilite.reseau_pieton_noeud.nb_rues IS 'Nombre de rues physiques connectées (OSMnx street_count)';
COMMENT ON COLUMN mobilite.reseau_pieton_noeud.type_noeud IS 'Valeur highway du nœud (crossing, traffic_signals, elevator…)';
COMMENT ON COLUMN mobilite.reseau_pieton_noeud.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN mobilite.reseau_pieton_noeud.source IS 'Source (ref.source)';
COMMENT ON COLUMN mobilite.reseau_pieton_noeud.date_import IS 'Date de chargement dans la base';

CREATE TABLE mobilite.reseau_pieton_arc (
  id           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  noeud_debut  bigint NOT NULL CONSTRAINT reseau_pieton_arc_noeud_debut_fk REFERENCES mobilite.reseau_pieton_noeud (osm_id),
  noeud_fin    bigint NOT NULL CONSTRAINT reseau_pieton_arc_noeud_fin_fk REFERENCES mobilite.reseau_pieton_noeud (osm_id),
  osm_id       text NOT NULL,
  type_voie    text NOT NULL,
  nom          text,
  longueur_m   numeric(10, 2) GENERATED ALWAYS AS (round(ST_Length(geom)::numeric, 2)) STORED,
  geom         geometry(LineString, 2154) NOT NULL
               CONSTRAINT reseau_pieton_arc_geom_valide_ck CHECK (ST_IsValid(geom))
               CONSTRAINT reseau_pieton_arc_geom_non_vide_ck CHECK (NOT ST_IsEmpty(geom)),
  source       text NOT NULL CONSTRAINT reseau_pieton_arc_source_fk REFERENCES ref.source (id),
  date_import  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX reseau_pieton_arc_geom_gix ON mobilite.reseau_pieton_arc USING gist (geom);
CREATE INDEX reseau_pieton_arc_noeuds_idx ON mobilite.reseau_pieton_arc (noeud_debut, noeud_fin);
COMMENT ON TABLE mobilite.reseau_pieton_arc IS 'Arcs du graphe piéton, un arc par tronçon (non orienté), prêts pour pgRouting '
  '(noeud_debut = source, noeud_fin = target, longueur_m = coût). © les contributeurs d''OpenStreetMap, ODbL.';
COMMENT ON COLUMN mobilite.reseau_pieton_arc.id IS 'Identifiant technique de l''arc';
COMMENT ON COLUMN mobilite.reseau_pieton_arc.noeud_debut IS 'Nœud de départ (mobilite.reseau_pieton_noeud)';
COMMENT ON COLUMN mobilite.reseau_pieton_arc.noeud_fin IS 'Nœud d''arrivée (mobilite.reseau_pieton_noeud)';
COMMENT ON COLUMN mobilite.reseau_pieton_arc.osm_id IS 'Identifiant(s) du ou des chemins OSM fusionnés';
COMMENT ON COLUMN mobilite.reseau_pieton_arc.type_voie IS 'Valeur highway OSM (footway, residential…)';
COMMENT ON COLUMN mobilite.reseau_pieton_arc.nom IS 'Nom de la voie';
COMMENT ON COLUMN mobilite.reseau_pieton_arc.longueur_m IS 'Longueur en mètres (calculée), coût de déplacement';
COMMENT ON COLUMN mobilite.reseau_pieton_arc.geom IS 'Géométrie (LineString, Lambert-93)';
COMMENT ON COLUMN mobilite.reseau_pieton_arc.source IS 'Source (ref.source)';
COMMENT ON COLUMN mobilite.reseau_pieton_arc.date_import IS 'Date de chargement dans la base';
