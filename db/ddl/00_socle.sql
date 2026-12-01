-- =====================================================================================
-- sig_M — 00 Socle : extensions, schémas, rôles et outils communs
-- Projet personnel – démonstration. Exécuté par scripts/02_etl/etl.py (étape « base »).
-- Base PostgreSQL 15 / PostGIS 3.5 / pgRouting 3.6. Aucun mot de passe dans ce fichier :
-- la connexion passe par le fichier pgpass de l'utilisateur (libpq).
-- =====================================================================================

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgrouting;
CREATE EXTENSION IF NOT EXISTS unaccent;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Le nom de la base n'est écrit nulle part : les commandes visent la base où le script s'exécute (current_database()).
DO $$
BEGIN
  EXECUTE format('COMMENT ON DATABASE %I IS %L', current_database(),
    'Base SIG de démonstration – Ville de Montreuil (93048) et emprise de 500 m, contexte Est Ensemble. '
    'Projet personnel – démonstration. Stockage en Lambert-93 (EPSG:2154).');
END $$;

-- ------------------------------------------------------------------ schémas thématiques
CREATE SCHEMA IF NOT EXISTS transit;
CREATE SCHEMA IF NOT EXISTS ref;
CREATE SCHEMA IF NOT EXISTS voirie;
CREATE SCHEMA IF NOT EXISTS mobilite;
CREATE SCHEMA IF NOT EXISTS espaces_verts;
CREATE SCHEMA IF NOT EXISTS equipements;
CREATE SCHEMA IF NOT EXISTS socio;
CREATE SCHEMA IF NOT EXISTS qualite;
CREATE SCHEMA IF NOT EXISTS opendata;

COMMENT ON SCHEMA transit IS 'Zone de transit de l''ETL : copie brute des couches collectées (Phase 2), toutes colonnes, '
  'rechargée à chaque exécution. Jamais utilisée directement par les cartes ni les analyses.';
COMMENT ON SCHEMA ref IS 'Référentiels : sources et licences, limites administratives, quartiers, IRIS, QPV, adresses, bâti.';
COMMENT ON SCHEMA voirie IS 'Patrimoine de voirie : tronçons (BD TOPO et référentiel Ville), trottoirs, passages piétons, '
  'stationnement, mobilier, suivi d''état (fictif).';
COMMENT ON SCHEMA mobilite IS 'Mobilités : aménagements cyclables, stationnement vélo, transports collectifs, accidents, '
  'recharge électrique, réseau piéton routable.';
COMMENT ON SCHEMA espaces_verts IS 'Espaces verts, arbres, aires de jeux et îlots de chaleur (zones climatiques locales).';
COMMENT ON SCHEMA equipements IS 'Équipements : sportifs (Data ES), BPE (INSEE), établissements scolaires, centres de santé.';
COMMENT ON SCHEMA socio IS 'Socio-démographie : recensement par IRIS, revenus au carreau de 200 m (Filosofi).';
COMMENT ON SCHEMA qualite IS 'Contrôle qualité et traçabilité : catalogue des contrôles, exécutions, résultats, anomalies, journal ETL.';
COMMENT ON SCHEMA opendata IS 'Jeux publiés en open data : vues de diffusion (EPSG:4326) et catalogue de publication.';

-- ------------------------------------------------------------------ rôles (groupes sans connexion)
-- Rôles de groupe NOLOGIN, donc sans mot de passe. Les comptes nominatifs éventuels en héritent.
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sig_m_lecture') THEN
    CREATE ROLE sig_m_lecture NOLOGIN;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sig_m_edition') THEN
    CREATE ROLE sig_m_edition NOLOGIN IN ROLE sig_m_lecture;
  END IF;
END $$;
COMMENT ON ROLE sig_m_lecture IS 'sig_M : lecture des schémas thématiques et opendata (cartes, tableaux de bord).';
COMMENT ON ROLE sig_m_edition IS 'sig_M : mise à jour des données métier (hors transit et qualité, réservés à l''ETL).';

DO $$
BEGIN
  EXECUTE format('REVOKE ALL ON DATABASE %I FROM PUBLIC', current_database());
  EXECUTE format('GRANT CONNECT, TEMPORARY ON DATABASE %I TO sig_m_lecture', current_database());
END $$;

-- ------------------------------------------------------------------ outils communs (schéma ref)
-- Création normalisée d'une table de domaine (équivalent d'un domaine de valeurs codées Esri).
CREATE OR REPLACE PROCEDURE ref.creer_domaine(p_schema text, p_table text, p_commentaire text)
LANGUAGE plpgsql AS $$
BEGIN
  IF p_table NOT LIKE 'dom\_%' THEN
    RAISE EXCEPTION 'Convention : une table de domaine commence par dom_ (reçu : %)', p_table;
  END IF;
  EXECUTE format($f$
    CREATE TABLE IF NOT EXISTS %1$I.%2$I (
      code        text PRIMARY KEY,
      libelle     text NOT NULL,
      description text,
      ordre       smallint,
      couleur     char(7) CHECK (couleur ~ '^#[0-9A-F]{6}$'),
      actif       boolean NOT NULL DEFAULT true,
      CONSTRAINT %3$I UNIQUE (libelle)
    )$f$, p_schema, p_table, p_table || '_libelle_uk');
  EXECUTE format('COMMENT ON TABLE %I.%I IS %L', p_schema, p_table, 'Domaine – ' || p_commentaire);
  EXECUTE format('COMMENT ON COLUMN %I.%I.code IS %L', p_schema, p_table,
                 'Code stocké dans les tables métier (valeur officielle du producteur quand elle existe)');
  EXECUTE format('COMMENT ON COLUMN %I.%I.libelle IS %L', p_schema, p_table, 'Libellé affiché (légendes, filtres, fenêtres)');
  EXECUTE format('COMMENT ON COLUMN %I.%I.description IS %L', p_schema, p_table, 'Définition détaillée de la valeur');
  EXECUTE format('COMMENT ON COLUMN %I.%I.ordre IS %L', p_schema, p_table, 'Ordre d''affichage dans les légendes et listes');
  EXECUTE format('COMMENT ON COLUMN %I.%I.couleur IS %L', p_schema, p_table,
                 'Couleur de symbologie de référence (#RRGGBB), reprise par les styles QGIS et web');
  EXECUTE format('COMMENT ON COLUMN %I.%I.actif IS %L', p_schema, p_table,
                 'Faux si la valeur est conservée pour l''historique mais ne doit plus être saisie');
END $$;
COMMENT ON PROCEDURE ref.creer_domaine(text, text, text) IS
  'Crée une table de domaine normalisée (code, libellé, description, ordre, couleur, actif).';

-- Normalisation d'un nom de voie pour les comparaisons (BAN, BD TOPO, Ville).
CREATE OR REPLACE FUNCTION ref.normaliser_nom_voie(p text) RETURNS text
LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE AS $$
DECLARE
  s text;
  -- abréviations usuelles (BD TOPO « nom collaboratif », Ville) → forme développée de la BAN
  type_voie constant text[][] := ARRAY[
    ['R','RUE'], ['AV','AVENUE'], ['BD','BOULEVARD'], ['PL','PLACE'], ['ALL','ALLEE'], ['IMP','IMPASSE'],
    ['CHE','CHEMIN'], ['CHEM','CHEMIN'], ['SQ','SQUARE'], ['PAS','PASSAGE'], ['PASS','PASSAGE'], ['VLA','VILLA'],
    ['SEN','SENTE'], ['SENT','SENTE'], ['CTE','CITE'], ['RTE','ROUTE'], ['QU','QUAI'], ['PROM','PROMENADE'],
    ['RPT','ROND POINT'], ['CRS','COURS'], ['PRV','PARVIS'], ['ESPL','ESPLANADE'], ['RLE','RUELLE']];
  mots constant text[][] := ARRAY[
    ['ST','SAINT'], ['STE','SAINTE'], ['GAL','GENERAL'], ['MAL','MARECHAL'], ['DR','DOCTEUR'],
    ['PDT','PRESIDENT'], ['PROF','PROFESSEUR'], ['CDT','COMMANDANT'], ['LT','LIEUTENANT']];
  i int;
BEGIN
  IF p IS NULL THEN RETURN NULL; END IF;
  s := upper(public.unaccent('public.unaccent'::regdictionary, p));
  s := regexp_replace(s, '[^A-Z0-9]+', ' ', 'g');
  s := ' ' || trim(s) || ' ';
  FOR i IN 1 .. array_length(type_voie, 1) LOOP
    IF s LIKE ' ' || type_voie[i][1] || ' %' THEN
      s := ' ' || type_voie[i][2] || substr(s, length(type_voie[i][1]) + 2);
      EXIT;
    END IF;
  END LOOP;
  FOR i IN 1 .. array_length(mots, 1) LOOP
    s := replace(s, ' ' || mots[i][1] || ' ', ' ' || mots[i][2] || ' ');
  END LOOP;
  RETURN nullif(trim(regexp_replace(s, '\s+', ' ', 'g')), '');
END $$;
COMMENT ON FUNCTION ref.normaliser_nom_voie(text) IS
  'Nom de voie en majuscules, sans accents ni ponctuation, abréviations développées (R → RUE, BD → BOULEVARD, ST → SAINT…). '
  'Sert aux contrôles de cohérence entre la BAN, la BD TOPO et les données de la Ville.';

-- Clé de rapprochement tolérante : nom normalisé sans articles ni prépositions (« BD CHANZY » = « Boulevard de Chanzy »)
CREATE OR REPLACE FUNCTION ref.cle_nom_voie(p text) RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT nullif(trim(regexp_replace(
           regexp_replace(
             regexp_replace(ref.normaliser_nom_voie(p), '^SENTE ', 'SENTIER '),  -- « SEN » désigne une sente ou un sentier
             '\m(DE|DU|DES|LA|LE|LES|L|D|AU|AUX)\M', ' ', 'g'),
           '\s+', ' ', 'g')), '')
$$;
COMMENT ON FUNCTION ref.cle_nom_voie(text) IS
  'Clé de rapprochement de noms de voie : ref.normaliser_nom_voie sans articles ni prépositions (DE, DU, DES, LA, LE, LES, L, D, AU, AUX), '
  'sente et sentier confondus (abréviation SEN ambiguë). Utilisée quand une source abrège les libellés (stationnement payant de la Ville).';
