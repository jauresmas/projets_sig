-- =====================================================================================
-- sig_montreuil — 07 Schéma qualite : contrôles, exécutions, résultats, anomalies, journal ETL
-- =====================================================================================

CALL ref.creer_domaine('qualite', 'dom_famille_controle', 'famille de contrôle qualité');
CALL ref.creer_domaine('qualite', 'dom_severite', 'sévérité d''un contrôle qualité');
CALL ref.creer_domaine('qualite', 'dom_statut_controle', 'statut du résultat d''un contrôle');

CREATE TABLE qualite.controle (
  code           text PRIMARY KEY CONSTRAINT controle_code_ck CHECK (code ~ '^[A-Z]{3}_[0-9]{2}$'),
  libelle        text NOT NULL,
  famille        text NOT NULL CONSTRAINT controle_famille_fk REFERENCES qualite.dom_famille_controle (code),
  severite       text NOT NULL CONSTRAINT controle_severite_fk REFERENCES qualite.dom_severite (code),
  table_cible    text NOT NULL,
  description    text NOT NULL,
  seuil_pct      numeric(6, 2) NOT NULL DEFAULT 0 CONSTRAINT controle_seuil_ck CHECK (seuil_pct BETWEEN 0 AND 100),
  actif          boolean NOT NULL DEFAULT true
);
COMMENT ON TABLE qualite.controle IS 'Catalogue des contrôles qualité (rempli par scripts/03_qualite à partir de leur déclaration).';
COMMENT ON COLUMN qualite.controle.code IS 'Code du contrôle (famille en 3 lettres + numéro, ex. GEO_01)';
COMMENT ON COLUMN qualite.controle.libelle IS 'Intitulé court';
COMMENT ON COLUMN qualite.controle.famille IS 'Famille (domaine qualite.dom_famille_controle)';
COMMENT ON COLUMN qualite.controle.severite IS 'Sévérité (domaine qualite.dom_severite)';
COMMENT ON COLUMN qualite.controle.table_cible IS 'Table ou couple de tables contrôlé';
COMMENT ON COLUMN qualite.controle.description IS 'Règle contrôlée et méthode';
COMMENT ON COLUMN qualite.controle.seuil_pct IS 'Taux d''anomalies toléré (%) au-delà duquel le contrôle passe en alerte';
COMMENT ON COLUMN qualite.controle.actif IS 'Contrôle exécuté par défaut';

CREATE TABLE qualite.execution (
  id           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  debut        timestamptz NOT NULL DEFAULT now(),
  fin          timestamptz,
  utilisateur  text NOT NULL DEFAULT current_user,
  commentaire  text,
  CONSTRAINT execution_dates_ck CHECK (fin IS NULL OR fin >= debut)
);
COMMENT ON TABLE qualite.execution IS 'Exécutions de la chaîne de contrôle qualité.';
COMMENT ON COLUMN qualite.execution.id IS 'Identifiant de l''exécution';
COMMENT ON COLUMN qualite.execution.debut IS 'Début';
COMMENT ON COLUMN qualite.execution.fin IS 'Fin';
COMMENT ON COLUMN qualite.execution.utilisateur IS 'Rôle PostgreSQL ayant lancé les contrôles';
COMMENT ON COLUMN qualite.execution.commentaire IS 'Commentaire libre';

CREATE TABLE qualite.resultat (
  id_execution   integer NOT NULL CONSTRAINT resultat_id_execution_fk REFERENCES qualite.execution (id) ON DELETE CASCADE,
  code_controle  text NOT NULL CONSTRAINT resultat_code_controle_fk REFERENCES qualite.controle (code),
  nb_controles   integer NOT NULL CONSTRAINT resultat_nb_controles_ck CHECK (nb_controles >= 0),
  nb_anomalies   integer NOT NULL CONSTRAINT resultat_nb_anomalies_ck CHECK (nb_anomalies >= 0),
  taux_pct       numeric(7, 3) GENERATED ALWAYS AS (round(100.0 * nb_anomalies / nullif(nb_controles, 0), 3)) STORED,
  statut         text NOT NULL CONSTRAINT resultat_statut_fk REFERENCES qualite.dom_statut_controle (code),
  indicateur     text,
  duree_s        numeric(8, 2),
  CONSTRAINT resultat_pk PRIMARY KEY (id_execution, code_controle)
);
COMMENT ON TABLE qualite.resultat IS 'Résultat de chaque contrôle pour une exécution.';
COMMENT ON COLUMN qualite.resultat.id_execution IS 'Exécution (qualite.execution)';
COMMENT ON COLUMN qualite.resultat.code_controle IS 'Contrôle (qualite.controle)';
COMMENT ON COLUMN qualite.resultat.nb_controles IS 'Nombre d''objets contrôlés';
COMMENT ON COLUMN qualite.resultat.nb_anomalies IS 'Nombre d''objets en anomalie';
COMMENT ON COLUMN qualite.resultat.taux_pct IS 'Taux d''anomalies en % (calculé)';
COMMENT ON COLUMN qualite.resultat.statut IS 'Statut (domaine qualite.dom_statut_controle)';
COMMENT ON COLUMN qualite.resultat.indicateur IS 'Indicateur complémentaire lisible (ex. « 3 composantes connexes »)';
COMMENT ON COLUMN qualite.resultat.duree_s IS 'Durée du contrôle en secondes';

CREATE TABLE qualite.anomalie (
  id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  id_execution   integer NOT NULL CONSTRAINT anomalie_id_execution_fk REFERENCES qualite.execution (id) ON DELETE CASCADE,
  code_controle  text NOT NULL CONSTRAINT anomalie_code_controle_fk REFERENCES qualite.controle (code),
  table_cible    text NOT NULL,
  id_objet       text,
  description    text NOT NULL,
  geom           geometry(Point, 2154)
);
CREATE INDEX anomalie_geom_gix ON qualite.anomalie USING gist (geom);
CREATE INDEX anomalie_execution_controle_idx ON qualite.anomalie (id_execution, code_controle);
COMMENT ON TABLE qualite.anomalie IS 'Objets en anomalie, localisés par un point (point intérieur ou milieu de l''objet) pour la cartographie des défauts.';
COMMENT ON COLUMN qualite.anomalie.id IS 'Identifiant de l''anomalie';
COMMENT ON COLUMN qualite.anomalie.id_execution IS 'Exécution (qualite.execution)';
COMMENT ON COLUMN qualite.anomalie.code_controle IS 'Contrôle (qualite.controle)';
COMMENT ON COLUMN qualite.anomalie.table_cible IS 'Table de l''objet';
COMMENT ON COLUMN qualite.anomalie.id_objet IS 'Clé de l''objet dans sa table';
COMMENT ON COLUMN qualite.anomalie.description IS 'Description de l''anomalie';
COMMENT ON COLUMN qualite.anomalie.geom IS 'Localisation (Point, Lambert-93)';

CREATE TABLE qualite.journal_etl (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  lancement    timestamptz NOT NULL,
  etape        text NOT NULL,
  objet        text NOT NULL,
  debut        timestamptz NOT NULL,
  fin          timestamptz NOT NULL,
  nb_lignes    integer,
  statut       text NOT NULL CONSTRAINT journal_etl_statut_ck CHECK (statut IN ('OK', 'AVERTISSEMENT', 'ERREUR')),
  message      text,
  CONSTRAINT journal_etl_dates_ck CHECK (fin >= debut)
);
CREATE INDEX journal_etl_lancement_idx ON qualite.journal_etl (lancement);
COMMENT ON TABLE qualite.journal_etl IS 'Journal de la chaîne ETL : une ligne par opération (chargement, transformation), avec volumes et durée.';
COMMENT ON COLUMN qualite.journal_etl.id IS 'Identifiant';
COMMENT ON COLUMN qualite.journal_etl.lancement IS 'Horodatage du lancement de la chaîne (regroupe les opérations d''une exécution)';
COMMENT ON COLUMN qualite.journal_etl.etape IS 'Étape (base, domaines, transit, transformation, topologie)';
COMMENT ON COLUMN qualite.journal_etl.objet IS 'Table ou script concerné';
COMMENT ON COLUMN qualite.journal_etl.debut IS 'Début de l''opération';
COMMENT ON COLUMN qualite.journal_etl.fin IS 'Fin de l''opération';
COMMENT ON COLUMN qualite.journal_etl.nb_lignes IS 'Nombre de lignes chargées ou produites';
COMMENT ON COLUMN qualite.journal_etl.statut IS 'OK, AVERTISSEMENT ou ERREUR';
COMMENT ON COLUMN qualite.journal_etl.message IS 'Détail (lignes écartées, corrections appliquées…)';
