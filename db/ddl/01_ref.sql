-- =====================================================================================
-- sig_montreuil — 01 Schéma ref : sources, licences, référentiels administratifs et adresses
-- =====================================================================================

-- ------------------------------------------------------------------ domaines
CALL ref.creer_domaine('ref', 'dom_licence', 'licence de réutilisation d''un jeu de données');
CALL ref.creer_domaine('ref', 'dom_type_iris', 'type d''IRIS (INSEE)');
CALL ref.creer_domaine('ref', 'dom_type_position_adresse', 'type de position d''une adresse (BAN, format BAL)');
CALL ref.creer_domaine('ref', 'dom_etat_objet', 'état d''un objet de la BD TOPO');
CALL ref.creer_domaine('ref', 'dom_nature_batiment', 'nature du bâtiment (BD TOPO)');
CALL ref.creer_domaine('ref', 'dom_usage_batiment', 'usage du bâtiment (BD TOPO)');

-- ------------------------------------------------------------------ sources et nomenclatures
CREATE TABLE ref.source (
  id                  text PRIMARY KEY,
  theme               text NOT NULL,
  nom                 text NOT NULL,
  producteur          text NOT NULL,
  url                 text NOT NULL,
  licence             text NOT NULL,
  code_licence        text NOT NULL CONSTRAINT source_code_licence_fk REFERENCES ref.dom_licence (code),
  date_telechargement date,
  millesime           text,
  format              text,
  nb_objets           integer CONSTRAINT source_nb_objets_ck CHECK (nb_objets >= 0),
  remarques_qualite   text,
  fichier_local       text,
  statut              text
);
COMMENT ON TABLE ref.source IS 'Catalogue des sources (copie de data/catalogue_sources.csv). Toute table métier y renvoie par sa colonne source.';
COMMENT ON COLUMN ref.source.id IS 'Identifiant de la source dans le projet (ex. ign_bdtopo_troncon_route)';
COMMENT ON COLUMN ref.source.theme IS 'Thème de rattachement (ref, voirie, mobilite, espaces_verts, equipements, socio)';
COMMENT ON COLUMN ref.source.nom IS 'Intitulé du jeu de données';
COMMENT ON COLUMN ref.source.producteur IS 'Organisme producteur';
COMMENT ON COLUMN ref.source.url IS 'Page ou service de diffusion';
COMMENT ON COLUMN ref.source.licence IS 'Licence telle qu''écrite dans le catalogue (avec mention d''attribution)';
COMMENT ON COLUMN ref.source.code_licence IS 'Licence codée (domaine ref.dom_licence)';
COMMENT ON COLUMN ref.source.date_telechargement IS 'Date de la dernière collecte';
COMMENT ON COLUMN ref.source.millesime IS 'Millésime ou date de mise à jour déclarée par le producteur';
COMMENT ON COLUMN ref.source.format IS 'Format ou protocole de collecte';
COMMENT ON COLUMN ref.source.nb_objets IS 'Nombre d''objets collectés dans l''emprise';
COMMENT ON COLUMN ref.source.remarques_qualite IS 'Remarques qualité relevées à la collecte';
COMMENT ON COLUMN ref.source.fichier_local IS 'Chemin relatif de la couche normalisée (non versionnée)';
COMMENT ON COLUMN ref.source.statut IS 'Statut de la dernière collecte';

CREATE TABLE ref.nomenclature (
  id                  text PRIMARY KEY,
  titre               text NOT NULL,
  producteur          text NOT NULL,
  url                 text NOT NULL,
  code_licence        text NOT NULL CONSTRAINT nomenclature_code_licence_fk REFERENCES ref.dom_licence (code),
  date_telechargement date,
  fichier_local       text,
  sha256              char(64),
  usage               text
);
COMMENT ON TABLE ref.nomenclature IS 'Nomenclatures et notices officielles utilisées pour remplir les domaines (copie de data/nomenclatures.csv).';
COMMENT ON COLUMN ref.nomenclature.id IS 'Identifiant de la nomenclature dans le projet';
COMMENT ON COLUMN ref.nomenclature.titre IS 'Intitulé du document';
COMMENT ON COLUMN ref.nomenclature.producteur IS 'Organisme producteur';
COMMENT ON COLUMN ref.nomenclature.url IS 'Adresse de téléchargement';
COMMENT ON COLUMN ref.nomenclature.code_licence IS 'Licence codée (domaine ref.dom_licence)';
COMMENT ON COLUMN ref.nomenclature.date_telechargement IS 'Date de téléchargement';
COMMENT ON COLUMN ref.nomenclature.fichier_local IS 'Chemin relatif du fichier (non versionné)';
COMMENT ON COLUMN ref.nomenclature.sha256 IS 'Empreinte du fichier, pour détecter un changement de version';
COMMENT ON COLUMN ref.nomenclature.usage IS 'Domaines alimentés par ce document';

-- ------------------------------------------------------------------ emprises de travail
CREATE TABLE ref.emprise (
  code        text PRIMARY KEY
              CONSTRAINT emprise_code_ck CHECK (code IN ('montreuil', 'montreuil_500m', 'est_ensemble', 'est_ensemble_500m')),
  libelle     text NOT NULL,
  surface_ha  numeric(10, 1) GENERATED ALWAYS AS (round((ST_Area(geom) / 10000)::numeric, 1)) STORED,
  geom        geometry(MultiPolygon, 2154) NOT NULL
              CONSTRAINT emprise_geom_valide_ck CHECK (ST_IsValid(geom)),
  source      text NOT NULL CONSTRAINT emprise_source_fk REFERENCES ref.source (id),
  date_import timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX emprise_geom_gix ON ref.emprise USING gist (geom);
COMMENT ON TABLE ref.emprise IS 'Emprises de travail : commune, commune + 500 m (emprise d''étude), Est Ensemble, Est Ensemble + 500 m (contexte).';
COMMENT ON COLUMN ref.emprise.code IS 'Code de l''emprise';
COMMENT ON COLUMN ref.emprise.libelle IS 'Libellé';
COMMENT ON COLUMN ref.emprise.surface_ha IS 'Surface en hectares (calculée)';
COMMENT ON COLUMN ref.emprise.geom IS 'Géométrie (MultiPolygon, Lambert-93)';
COMMENT ON COLUMN ref.emprise.source IS 'Source (ref.source)';
COMMENT ON COLUMN ref.emprise.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ communes
CREATE TABLE ref.commune (
  code_insee          char(5) PRIMARY KEY CONSTRAINT commune_code_insee_ck CHECK (code_insee ~ '^[0-9]{5}$'),
  nom                 text NOT NULL,
  population          integer CONSTRAINT commune_population_ck CHECK (population >= 0),
  est_arrondissement  boolean NOT NULL DEFAULT false,
  est_ensemble        boolean NOT NULL DEFAULT false,
  dans_emprise        boolean NOT NULL DEFAULT false,
  surface_ha          numeric(10, 1) GENERATED ALWAYS AS (round((ST_Area(geom) / 10000)::numeric, 1)) STORED,
  geom                geometry(MultiPolygon, 2154) NOT NULL
                      CONSTRAINT commune_geom_valide_ck CHECK (ST_IsValid(geom)),
  source              text NOT NULL CONSTRAINT commune_source_fk REFERENCES ref.source (id),
  date_import         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX commune_geom_gix ON ref.commune USING gist (geom);
COMMENT ON TABLE ref.commune IS 'Communes et arrondissements municipaux du contexte (Est Ensemble + 500 m), ADMIN EXPRESS COG (IGN).';
COMMENT ON COLUMN ref.commune.code_insee IS 'Code officiel géographique (COG) de la commune ou de l''arrondissement';
COMMENT ON COLUMN ref.commune.nom IS 'Nom officiel';
COMMENT ON COLUMN ref.commune.population IS 'Population municipale (ADMIN EXPRESS, recensement 2023)';
COMMENT ON COLUMN ref.commune.est_arrondissement IS 'Vrai pour un arrondissement municipal de Paris';
COMMENT ON COLUMN ref.commune.est_ensemble IS 'Vrai si la commune appartient à l''EPT Est Ensemble';
COMMENT ON COLUMN ref.commune.dans_emprise IS 'Vrai si la commune touche l''emprise d''étude (Montreuil + 500 m)';
COMMENT ON COLUMN ref.commune.surface_ha IS 'Surface en hectares (calculée)';
COMMENT ON COLUMN ref.commune.geom IS 'Géométrie (MultiPolygon, Lambert-93)';
COMMENT ON COLUMN ref.commune.source IS 'Source (ref.source)';
COMMENT ON COLUMN ref.commune.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ quartiers de Montreuil
CREATE TABLE ref.quartier (
  id          smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nom         text NOT NULL CONSTRAINT quartier_nom_uk UNIQUE,
  antenne     text,
  code_insee  char(5) NOT NULL DEFAULT '93048' CONSTRAINT quartier_code_insee_fk REFERENCES ref.commune (code_insee),
  surface_ha  numeric(10, 1) GENERATED ALWAYS AS (round((ST_Area(geom) / 10000)::numeric, 1)) STORED,
  geom        geometry(MultiPolygon, 2154) NOT NULL
              CONSTRAINT quartier_geom_valide_ck CHECK (ST_IsValid(geom)),
  source      text NOT NULL CONSTRAINT quartier_source_fk REFERENCES ref.source (id),
  date_import timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX quartier_geom_gix ON ref.quartier USING gist (geom);
COMMENT ON TABLE ref.quartier IS 'Les 14 quartiers de Montreuil (Montreuil Data), unité de restitution des analyses et de l''atlas.';
COMMENT ON COLUMN ref.quartier.id IS 'Identifiant technique';
COMMENT ON COLUMN ref.quartier.nom IS 'Nom du quartier';
COMMENT ON COLUMN ref.quartier.antenne IS 'Antenne vie de quartier de rattachement';
COMMENT ON COLUMN ref.quartier.code_insee IS 'Commune (ref.commune)';
COMMENT ON COLUMN ref.quartier.surface_ha IS 'Surface en hectares (calculée)';
COMMENT ON COLUMN ref.quartier.geom IS 'Géométrie (MultiPolygon, Lambert-93)';
COMMENT ON COLUMN ref.quartier.source IS 'Source (ref.source)';
COMMENT ON COLUMN ref.quartier.date_import IS 'Date de chargement dans la base';

-- Rattachement d'un objet à son quartier : point lui-même, milieu d'une ligne, point intérieur d'une surface.
-- NULL hors de Montreuil (objets de la bande tampon de 500 m).
CREATE FUNCTION ref.quartier_de(p_geom geometry) RETURNS smallint
LANGUAGE sql STABLE PARALLEL SAFE AS $$
  SELECT q.id
  FROM ref.quartier q
  WHERE ST_Intersects(q.geom,
          CASE WHEN GeometryType(p_geom) = 'POINT' THEN p_geom
               WHEN GeometryType(p_geom) = 'LINESTRING' THEN ST_LineInterpolatePoint(p_geom, 0.5)
               ELSE ST_PointOnSurface(p_geom) END)
  ORDER BY q.id
  LIMIT 1
$$;
COMMENT ON FUNCTION ref.quartier_de(geometry) IS
  'Quartier de Montreuil contenant l''objet (point, milieu de ligne ou point intérieur de surface) ; NULL hors commune.';

-- ------------------------------------------------------------------ IRIS
CREATE TABLE ref.iris (
  code_iris   char(9) PRIMARY KEY CONSTRAINT iris_code_iris_ck CHECK (code_iris ~ '^[0-9]{9}$'),
  code_insee  char(5) NOT NULL CONSTRAINT iris_code_insee_fk REFERENCES ref.commune (code_insee),
  nom_iris    text NOT NULL,
  type_iris   text NOT NULL CONSTRAINT iris_type_iris_fk REFERENCES ref.dom_type_iris (code),
  surface_ha  numeric(10, 1) GENERATED ALWAYS AS (round((ST_Area(geom) / 10000)::numeric, 1)) STORED,
  geom        geometry(MultiPolygon, 2154) NOT NULL
              CONSTRAINT iris_geom_valide_ck CHECK (ST_IsValid(geom)),
  source      text NOT NULL CONSTRAINT iris_source_fk REFERENCES ref.source (id),
  date_import timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT iris_commune_ck CHECK (left(code_iris, 5) = code_insee)
);
CREATE INDEX iris_geom_gix ON ref.iris USING gist (geom);
CREATE INDEX iris_code_insee_idx ON ref.iris (code_insee);
COMMENT ON TABLE ref.iris IS 'IRIS du contexte (IRIS GE, IGN–INSEE), maille des données du recensement.';
COMMENT ON COLUMN ref.iris.code_iris IS 'Code IRIS à 9 caractères (code commune + 4 chiffres)';
COMMENT ON COLUMN ref.iris.code_insee IS 'Commune (ref.commune)';
COMMENT ON COLUMN ref.iris.nom_iris IS 'Nom de l''IRIS';
COMMENT ON COLUMN ref.iris.type_iris IS 'Type d''IRIS (domaine ref.dom_type_iris)';
COMMENT ON COLUMN ref.iris.surface_ha IS 'Surface en hectares (calculée)';
COMMENT ON COLUMN ref.iris.geom IS 'Géométrie (MultiPolygon, Lambert-93)';
COMMENT ON COLUMN ref.iris.source IS 'Source (ref.source)';
COMMENT ON COLUMN ref.iris.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ quartiers prioritaires
CREATE TABLE ref.qpv (
  code_qp     text PRIMARY KEY CONSTRAINT qpv_code_qp_ck CHECK (code_qp ~ '^QN[0-9]{3}[0-9A-Z]{3}$'),
  nom         text NOT NULL,
  codes_insee text[] NOT NULL,
  surface_ha  numeric(10, 1) GENERATED ALWAYS AS (round((ST_Area(geom) / 10000)::numeric, 1)) STORED,
  geom        geometry(MultiPolygon, 2154) NOT NULL
              CONSTRAINT qpv_geom_valide_ck CHECK (ST_IsValid(geom)),
  source      text NOT NULL CONSTRAINT qpv_source_fk REFERENCES ref.source (id),
  date_import timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX qpv_geom_gix ON ref.qpv USING gist (geom);
COMMENT ON TABLE ref.qpv IS 'Quartiers prioritaires de la politique de la ville 2024 (ANCT) du contexte.';
COMMENT ON COLUMN ref.qpv.code_qp IS 'Code du quartier prioritaire (QNxxxxx)';
COMMENT ON COLUMN ref.qpv.nom IS 'Nom du quartier prioritaire';
COMMENT ON COLUMN ref.qpv.codes_insee IS 'Communes concernées (un QPV peut être intercommunal)';
COMMENT ON COLUMN ref.qpv.surface_ha IS 'Surface en hectares (calculée)';
COMMENT ON COLUMN ref.qpv.geom IS 'Géométrie (MultiPolygon, Lambert-93)';
COMMENT ON COLUMN ref.qpv.source IS 'Source (ref.source)';
COMMENT ON COLUMN ref.qpv.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ adresses (BAN)
CREATE TABLE ref.adresse (
  id_ban          text PRIMARY KEY,
  id_voie         text,
  numero          integer CONSTRAINT adresse_numero_ck CHECK (numero >= 0),
  suffixe         text,
  nom_voie        text NOT NULL,
  code_postal     char(5),
  code_insee      char(5) NOT NULL CONSTRAINT adresse_code_insee_fk REFERENCES ref.commune (code_insee),
  type_position   text CONSTRAINT adresse_type_position_fk REFERENCES ref.dom_type_position_adresse (code),
  source_position text,
  certifiee       boolean NOT NULL DEFAULT false,
  geom            geometry(Point, 2154) NOT NULL,
  source          text NOT NULL CONSTRAINT adresse_source_fk REFERENCES ref.source (id),
  date_import     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX adresse_geom_gix ON ref.adresse USING gist (geom);
CREATE INDEX adresse_id_voie_idx ON ref.adresse (id_voie);
CREATE INDEX adresse_code_insee_idx ON ref.adresse (code_insee);
COMMENT ON TABLE ref.adresse IS 'Adresses de la Base Adresse Nationale dans l''emprise d''étude.';
COMMENT ON COLUMN ref.adresse.id_ban IS 'Clé d''interopérabilité BAN (commune_voie_numéro_suffixe)';
COMMENT ON COLUMN ref.adresse.id_voie IS 'Identifiant de la voie (code commune + code FANTOIR ou BAN), lien avec la BD TOPO';
COMMENT ON COLUMN ref.adresse.numero IS 'Numéro dans la voie';
COMMENT ON COLUMN ref.adresse.suffixe IS 'Indice de répétition (bis, ter, a…)';
COMMENT ON COLUMN ref.adresse.nom_voie IS 'Nom de la voie';
COMMENT ON COLUMN ref.adresse.code_postal IS 'Code postal';
COMMENT ON COLUMN ref.adresse.code_insee IS 'Commune (ref.commune)';
COMMENT ON COLUMN ref.adresse.type_position IS 'Type de position (domaine ref.dom_type_position_adresse)';
COMMENT ON COLUMN ref.adresse.source_position IS 'Origine de la position (commune, cadastre, arcep, inconnue)';
COMMENT ON COLUMN ref.adresse.certifiee IS 'Adresse certifiée par la commune';
COMMENT ON COLUMN ref.adresse.geom IS 'Position (Point, Lambert-93)';
COMMENT ON COLUMN ref.adresse.source IS 'Source (ref.source)';
COMMENT ON COLUMN ref.adresse.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ bâtiments (BD TOPO)
CREATE TABLE ref.batiment (
  cleabs        text PRIMARY KEY,
  nature        text NOT NULL CONSTRAINT batiment_nature_fk REFERENCES ref.dom_nature_batiment (code),
  usage_1       text CONSTRAINT batiment_usage_1_fk REFERENCES ref.dom_usage_batiment (code),
  usage_2       text CONSTRAINT batiment_usage_2_fk REFERENCES ref.dom_usage_batiment (code),
  nb_logements  integer CONSTRAINT batiment_nb_logements_ck CHECK (nb_logements >= 0),
  nb_etages     integer CONSTRAINT batiment_nb_etages_ck CHECK (nb_etages >= 0),
  hauteur_m     numeric(6, 1) CONSTRAINT batiment_hauteur_ck CHECK (hauteur_m >= 0),
  etat_objet    text NOT NULL CONSTRAINT batiment_etat_objet_fk REFERENCES ref.dom_etat_objet (code),
  id_rnb        text,
  surface_m2    numeric(12, 1) GENERATED ALWAYS AS (round(ST_Area(geom)::numeric, 1)) STORED,
  geom          geometry(MultiPolygon, 2154) NOT NULL
                CONSTRAINT batiment_geom_valide_ck CHECK (ST_IsValid(geom)),
  source        text NOT NULL CONSTRAINT batiment_source_fk REFERENCES ref.source (id),
  date_import   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX batiment_geom_gix ON ref.batiment USING gist (geom);
COMMENT ON TABLE ref.batiment IS 'Bâtiments de la BD TOPO (IGN) dans l''emprise d''étude ; fond de plan et indicateurs de densité.';
COMMENT ON COLUMN ref.batiment.cleabs IS 'Identifiant IGN de l''objet';
COMMENT ON COLUMN ref.batiment.nature IS 'Nature du bâtiment (domaine ref.dom_nature_batiment)';
COMMENT ON COLUMN ref.batiment.usage_1 IS 'Usage principal (domaine ref.dom_usage_batiment)';
COMMENT ON COLUMN ref.batiment.usage_2 IS 'Usage secondaire (domaine ref.dom_usage_batiment)';
COMMENT ON COLUMN ref.batiment.nb_logements IS 'Nombre de logements (fichiers fonciers, quand apparié)';
COMMENT ON COLUMN ref.batiment.nb_etages IS 'Nombre d''étages';
COMMENT ON COLUMN ref.batiment.hauteur_m IS 'Hauteur du bâtiment en mètres';
COMMENT ON COLUMN ref.batiment.etat_objet IS 'État de l''objet (domaine ref.dom_etat_objet)';
COMMENT ON COLUMN ref.batiment.id_rnb IS 'Identifiant(s) du Référentiel national des bâtiments';
COMMENT ON COLUMN ref.batiment.surface_m2 IS 'Emprise au sol en m² (calculée)';
COMMENT ON COLUMN ref.batiment.geom IS 'Géométrie 2D (MultiPolygon, Lambert-93), Z de la BD TOPO supprimé';
COMMENT ON COLUMN ref.batiment.source IS 'Source (ref.source)';
COMMENT ON COLUMN ref.batiment.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ risques (Géorisques)
CREATE TABLE ref.risque_commune (
  code_insee     char(5) NOT NULL CONSTRAINT risque_commune_code_insee_fk REFERENCES ref.commune (code_insee),
  num_risque     text NOT NULL,
  libelle_risque text NOT NULL,
  source         text NOT NULL CONSTRAINT risque_commune_source_fk REFERENCES ref.source (id),
  date_import    timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT risque_commune_pk PRIMARY KEY (code_insee, num_risque)
);
COMMENT ON TABLE ref.risque_commune IS 'Risques naturels et technologiques recensés par commune (GASPAR, Géorisques).';
COMMENT ON COLUMN ref.risque_commune.code_insee IS 'Commune (ref.commune)';
COMMENT ON COLUMN ref.risque_commune.num_risque IS 'Code du risque (nomenclature GASPAR)';
COMMENT ON COLUMN ref.risque_commune.libelle_risque IS 'Libellé du risque';
COMMENT ON COLUMN ref.risque_commune.source IS 'Source (ref.source)';
COMMENT ON COLUMN ref.risque_commune.date_import IS 'Date de chargement dans la base';
