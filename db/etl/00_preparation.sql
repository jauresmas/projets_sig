-- =====================================================================================
-- sig_montreuil — ETL 00 : fonctions utilitaires du schéma transit et vidage des tables métier
-- Exécuté par scripts/02_etl/etl.py (étape transformation), une transaction par fichier.
-- Les domaines (dom_*), ref.source, ref.nomenclature, le schéma qualite et opendata sont conservés.
-- =====================================================================================

-- Texte nettoyé : espaces retirés ; '', '-', 'NR' (non renseigné) → NULL
CREATE OR REPLACE FUNCTION transit.nettoyer(p text) RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT CASE WHEN btrim(p) IN ('', '-', 'NR', 'nan') THEN NULL ELSE btrim(p) END
$$;

-- Booléen tolérant : true/True/TRUE/1/oui/yes/vrai → true ; false/0/non/no/faux → false ; autre → NULL
CREATE OR REPLACE FUNCTION transit.vers_bool(p text) RETURNS boolean
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT CASE WHEN lower(btrim(p)) IN ('true', 't', '1', '1.0', 'oui', 'yes', 'vrai', 'o') THEN true
              WHEN lower(btrim(p)) IN ('false', 'f', '0', '0.0', 'non', 'no', 'faux', 'n') THEN false END
$$;

-- Nombre tolérant : virgule décimale acceptée ; texte non numérique → NULL
CREATE OR REPLACE FUNCTION transit.vers_num(p text) RETURNS numeric
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT CASE WHEN replace(btrim(p), ',', '.') ~ '^-?[0-9]+(\.[0-9]+)?$' THEN replace(btrim(p), ',', '.')::numeric END
$$;

-- Surface valide et multiple : ST_MakeValid seulement si nécessaire, puis extraction des polygones
CREATE OR REPLACE FUNCTION transit.surface_valide(g geometry) RETURNS geometry
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT ST_Multi(CASE WHEN ST_IsValid(g) THEN g ELSE ST_CollectionExtract(ST_MakeValid(g), 3) END)
$$;

-- Point représentatif d'un objet OSM (nœud, chemin fermé ou relation)
CREATE OR REPLACE FUNCTION transit.point_representatif(g geometry) RETURNS geometry
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT CASE WHEN GeometryType(g) = 'POINT' THEN g ELSE ST_PointOnSurface(g) END
$$;

-- Commune (ref.commune) contenant un point ; les arrondissements de Paris remplacent la commune 75056
CREATE OR REPLACE FUNCTION transit.commune_de(g geometry) RETURNS char(5)
LANGUAGE sql STABLE PARALLEL SAFE AS $$
  SELECT c.code_insee FROM ref.commune c WHERE ST_Intersects(c.geom, g) ORDER BY c.est_arrondissement DESC LIMIT 1
$$;

-- Vidage des tables métier (ordre indifférent grâce à CASCADE ; les séquences repartent à 1)
DO $$
DECLARE l text;
BEGIN
  SELECT string_agg(format('%I.%I', schemaname, tablename), ', ' ORDER BY schemaname, tablename) INTO l
  FROM pg_tables
  WHERE schemaname IN ('ref', 'voirie', 'mobilite', 'espaces_verts', 'equipements', 'socio')
    AND tablename NOT LIKE 'dom\_%'
    AND tablename NOT IN ('source', 'nomenclature');
  EXECUTE 'TRUNCATE ' || l || ' RESTART IDENTITY CASCADE';
  RAISE NOTICE 'tables métier vidées avant rechargement';
END $$;
