-- =====================================================================================
-- sig_montreuil — 06 Schéma socio : recensement par IRIS, revenus au carreau de 200 m
-- =====================================================================================

-- ------------------------------------------------------------------ recensement 2023 par IRIS (INSEE)
CREATE TABLE socio.population_iris (
  code_iris                     char(9) PRIMARY KEY CONSTRAINT population_iris_code_iris_fk REFERENCES ref.iris (code_iris),
  annee                         smallint NOT NULL DEFAULT 2023,
  population                    numeric(10, 2) NOT NULL CONSTRAINT population_iris_population_ck CHECK (population >= 0),
  pop_moins_2                   numeric(10, 2),
  pop_2_5                       numeric(10, 2),
  pop_6_10                      numeric(10, 2),
  pop_11_14                     numeric(10, 2),
  pop_15_17                     numeric(10, 2),
  pop_18_24                     numeric(10, 2),
  pop_25_39                     numeric(10, 2),
  pop_40_54                     numeric(10, 2),
  pop_55_64                     numeric(10, 2),
  pop_65_79                     numeric(10, 2),
  pop_80_plus                   numeric(10, 2),
  pop_0_19                      numeric(10, 2),
  pop_20_64                     numeric(10, 2),
  pop_65_plus                   numeric(10, 2),
  pop_hommes                    numeric(10, 2),
  pop_femmes                    numeric(10, 2),
  pop_15_plus                   numeric(10, 2),
  pop_15p_agriculteurs          numeric(10, 2),
  pop_15p_artisans_commercants  numeric(10, 2),
  pop_15p_cadres                numeric(10, 2),
  pop_15p_prof_intermediaires   numeric(10, 2),
  pop_15p_employes              numeric(10, 2),
  pop_15p_ouvriers              numeric(10, 2),
  pop_15p_retraites             numeric(10, 2),
  pop_15p_autres_inactifs       numeric(10, 2),
  pop_francais                  numeric(10, 2),
  pop_etrangers                 numeric(10, 2),
  pop_immigres                  numeric(10, 2),
  pop_menages                   numeric(10, 2),
  pop_hors_menages              numeric(10, 2),
  source                        text NOT NULL CONSTRAINT population_iris_source_fk REFERENCES ref.source (id),
  date_import                   timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE socio.population_iris IS 'Population par IRIS, recensement de la population 2023 (INSEE, base infracommunale « Population »). '
  'Valeurs pondérées, donc décimales. Table attributaire : la géométrie est celle de ref.iris (jointure sur code_iris).';
COMMENT ON COLUMN socio.population_iris.code_iris IS 'IRIS (ref.iris)';
COMMENT ON COLUMN socio.population_iris.annee IS 'Millésime du recensement';
COMMENT ON COLUMN socio.population_iris.population IS 'Population (exploitation principale) – « Population (princ) »';
COMMENT ON COLUMN socio.population_iris.pop_moins_2 IS 'Population de moins de 2 ans';
COMMENT ON COLUMN socio.population_iris.pop_2_5 IS 'Population de 2 à 5 ans';
COMMENT ON COLUMN socio.population_iris.pop_6_10 IS 'Population de 6 à 10 ans';
COMMENT ON COLUMN socio.population_iris.pop_11_14 IS 'Population de 11 à 14 ans';
COMMENT ON COLUMN socio.population_iris.pop_15_17 IS 'Population de 15 à 17 ans';
COMMENT ON COLUMN socio.population_iris.pop_18_24 IS 'Population de 18 à 24 ans';
COMMENT ON COLUMN socio.population_iris.pop_25_39 IS 'Population de 25 à 39 ans';
COMMENT ON COLUMN socio.population_iris.pop_40_54 IS 'Population de 40 à 54 ans';
COMMENT ON COLUMN socio.population_iris.pop_55_64 IS 'Population de 55 à 64 ans';
COMMENT ON COLUMN socio.population_iris.pop_65_79 IS 'Population de 65 à 79 ans';
COMMENT ON COLUMN socio.population_iris.pop_80_plus IS 'Population de 80 ans ou plus';
COMMENT ON COLUMN socio.population_iris.pop_0_19 IS 'Population de 0 à 19 ans';
COMMENT ON COLUMN socio.population_iris.pop_20_64 IS 'Population de 20 à 64 ans';
COMMENT ON COLUMN socio.population_iris.pop_65_plus IS 'Population de 65 ans ou plus';
COMMENT ON COLUMN socio.population_iris.pop_hommes IS 'Hommes';
COMMENT ON COLUMN socio.population_iris.pop_femmes IS 'Femmes';
COMMENT ON COLUMN socio.population_iris.pop_15_plus IS 'Population de 15 ans ou plus (exploitation complémentaire)';
COMMENT ON COLUMN socio.population_iris.pop_15p_agriculteurs IS '15 ans ou plus : agriculteurs exploitants';
COMMENT ON COLUMN socio.population_iris.pop_15p_artisans_commercants IS '15 ans ou plus : artisans, commerçants, chefs d''entreprise';
COMMENT ON COLUMN socio.population_iris.pop_15p_cadres IS '15 ans ou plus : cadres et professions intellectuelles supérieures';
COMMENT ON COLUMN socio.population_iris.pop_15p_prof_intermediaires IS '15 ans ou plus : professions intermédiaires';
COMMENT ON COLUMN socio.population_iris.pop_15p_employes IS '15 ans ou plus : employés';
COMMENT ON COLUMN socio.population_iris.pop_15p_ouvriers IS '15 ans ou plus : ouvriers';
COMMENT ON COLUMN socio.population_iris.pop_15p_retraites IS '15 ans ou plus : retraités';
COMMENT ON COLUMN socio.population_iris.pop_15p_autres_inactifs IS '15 ans ou plus : autres personnes sans activité professionnelle';
COMMENT ON COLUMN socio.population_iris.pop_francais IS 'Population de nationalité française';
COMMENT ON COLUMN socio.population_iris.pop_etrangers IS 'Population étrangère';
COMMENT ON COLUMN socio.population_iris.pop_immigres IS 'Population immigrée';
COMMENT ON COLUMN socio.population_iris.pop_menages IS 'Population des ménages';
COMMENT ON COLUMN socio.population_iris.pop_hors_menages IS 'Population hors ménages (communautés)';
COMMENT ON COLUMN socio.population_iris.source IS 'Source (ref.source)';
COMMENT ON COLUMN socio.population_iris.date_import IS 'Date de chargement dans la base';

-- ------------------------------------------------------------------ Filosofi 2019, carreaux de 200 m (INSEE)
CREATE TABLE socio.carreau_filosofi (
  idcar_200m   text PRIMARY KEY CONSTRAINT carreau_filosofi_id_ck CHECK (idcar_200m ~ '^CRS3035RES200mN[0-9]+E[0-9]+$'),
  idcar_1km    text NOT NULL,
  idcar_nat    text,
  est_impute   boolean NOT NULL,
  lcog_geo     text NOT NULL,
  ind          numeric(10, 1) NOT NULL CONSTRAINT carreau_filosofi_ind_ck CHECK (ind >= 0),
  men          numeric(10, 1),
  men_pauv     numeric(10, 1),
  men_1ind     numeric(10, 1),
  men_5ind     numeric(10, 1),
  men_prop     numeric(10, 1),
  men_fmp      numeric(10, 1),
  ind_snv      numeric(14, 1),
  men_surf     numeric(12, 1),
  men_coll     numeric(10, 1),
  men_mais     numeric(10, 1),
  log_av45     numeric(10, 1),
  log_45_70    numeric(10, 1),
  log_70_90    numeric(10, 1),
  log_ap90     numeric(10, 1),
  log_inc      numeric(10, 1),
  log_soc      numeric(10, 1),
  ind_0_3      numeric(10, 1),
  ind_4_5      numeric(10, 1),
  ind_6_10     numeric(10, 1),
  ind_11_17    numeric(10, 1),
  ind_18_24    numeric(10, 1),
  ind_25_39    numeric(10, 1),
  ind_40_54    numeric(10, 1),
  ind_55_64    numeric(10, 1),
  ind_65_79    numeric(10, 1),
  ind_80p      numeric(10, 1),
  ind_inc      numeric(10, 1),
  niveau_vie_moyen      numeric(10, 0) GENERATED ALWAYS AS (round(ind_snv / nullif(ind, 0))) STORED,
  part_menages_pauvres  numeric(5, 1) GENERATED ALWAYS AS (round(100 * men_pauv / nullif(men, 0), 1)) STORED,
  part_logements_sociaux numeric(5, 1) GENERATED ALWAYS AS (round(100 * log_soc / nullif(men, 0), 1)) STORED,
  geom         geometry(Polygon, 2154) NOT NULL
               CONSTRAINT carreau_filosofi_geom_valide_ck CHECK (ST_IsValid(geom)),
  source       text NOT NULL CONSTRAINT carreau_filosofi_source_fk REFERENCES ref.source (id),
  date_import  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX carreau_filosofi_geom_gix ON socio.carreau_filosofi USING gist (geom);
COMMENT ON TABLE socio.carreau_filosofi IS 'Revenus, pauvreté et logement au carreau de 200 m, Filosofi 2019 (INSEE). Les noms de variables INSEE '
  'sont conservés (exception à la convention de nommage, pour la traçabilité). Grille LAEA (EPSG:3035) diffusée en Lambert-93 : '
  'les carreaux y apparaissent légèrement inclinés.';
COMMENT ON COLUMN socio.carreau_filosofi.idcar_200m IS 'Identifiant INSPIRE du carreau de 200 m';
COMMENT ON COLUMN socio.carreau_filosofi.idcar_1km IS 'Identifiant du carreau de 1 km contenant';
COMMENT ON COLUMN socio.carreau_filosofi.idcar_nat IS 'Identifiant du carreau naturel (agrégat de carreaux respectant le secret statistique)';
COMMENT ON COLUMN socio.carreau_filosofi.est_impute IS 'Vrai si les valeurs du carreau ont été imputées (secret statistique, i_est_200 = 1)';
COMMENT ON COLUMN socio.carreau_filosofi.lcog_geo IS 'Code(s) commune(s) recouvertes par le carreau, concaténés';
COMMENT ON COLUMN socio.carreau_filosofi.ind IS 'Nombre d''individus';
COMMENT ON COLUMN socio.carreau_filosofi.men IS 'Nombre de ménages';
COMMENT ON COLUMN socio.carreau_filosofi.men_pauv IS 'Nombre de ménages pauvres (sous le seuil de 60 % du niveau de vie médian)';
COMMENT ON COLUMN socio.carreau_filosofi.men_1ind IS 'Nombre de ménages d''un seul individu';
COMMENT ON COLUMN socio.carreau_filosofi.men_5ind IS 'Nombre de ménages de 5 individus ou plus';
COMMENT ON COLUMN socio.carreau_filosofi.men_prop IS 'Nombre de ménages propriétaires';
COMMENT ON COLUMN socio.carreau_filosofi.men_fmp IS 'Nombre de ménages monoparentaux';
COMMENT ON COLUMN socio.carreau_filosofi.ind_snv IS 'Somme des niveaux de vie winsorisés des individus (€)';
COMMENT ON COLUMN socio.carreau_filosofi.men_surf IS 'Somme des surfaces des logements du carreau (m²)';
COMMENT ON COLUMN socio.carreau_filosofi.men_coll IS 'Nombre de ménages en logement collectif';
COMMENT ON COLUMN socio.carreau_filosofi.men_mais IS 'Nombre de ménages en maison';
COMMENT ON COLUMN socio.carreau_filosofi.log_av45 IS 'Nombre de logements construits avant 1945';
COMMENT ON COLUMN socio.carreau_filosofi.log_45_70 IS 'Nombre de logements construits entre 1945 et 1969';
COMMENT ON COLUMN socio.carreau_filosofi.log_70_90 IS 'Nombre de logements construits entre 1970 et 1989';
COMMENT ON COLUMN socio.carreau_filosofi.log_ap90 IS 'Nombre de logements construits depuis 1990';
COMMENT ON COLUMN socio.carreau_filosofi.log_inc IS 'Nombre de logements de date de construction inconnue';
COMMENT ON COLUMN socio.carreau_filosofi.log_soc IS 'Nombre de logements sociaux';
COMMENT ON COLUMN socio.carreau_filosofi.ind_0_3 IS 'Nombre d''individus de 0 à 3 ans';
COMMENT ON COLUMN socio.carreau_filosofi.ind_4_5 IS 'Nombre d''individus de 4 à 5 ans';
COMMENT ON COLUMN socio.carreau_filosofi.ind_6_10 IS 'Nombre d''individus de 6 à 10 ans';
COMMENT ON COLUMN socio.carreau_filosofi.ind_11_17 IS 'Nombre d''individus de 11 à 17 ans';
COMMENT ON COLUMN socio.carreau_filosofi.ind_18_24 IS 'Nombre d''individus de 18 à 24 ans';
COMMENT ON COLUMN socio.carreau_filosofi.ind_25_39 IS 'Nombre d''individus de 25 à 39 ans';
COMMENT ON COLUMN socio.carreau_filosofi.ind_40_54 IS 'Nombre d''individus de 40 à 54 ans';
COMMENT ON COLUMN socio.carreau_filosofi.ind_55_64 IS 'Nombre d''individus de 55 à 64 ans';
COMMENT ON COLUMN socio.carreau_filosofi.ind_65_79 IS 'Nombre d''individus de 65 à 79 ans';
COMMENT ON COLUMN socio.carreau_filosofi.ind_80p IS 'Nombre d''individus de 80 ans ou plus';
COMMENT ON COLUMN socio.carreau_filosofi.ind_inc IS 'Nombre d''individus d''âge inconnu';
COMMENT ON COLUMN socio.carreau_filosofi.niveau_vie_moyen IS 'Niveau de vie moyen par individu (€/an) = ind_snv / ind (calculé)';
COMMENT ON COLUMN socio.carreau_filosofi.part_menages_pauvres IS 'Part des ménages pauvres (%) = men_pauv / men (calculée)';
COMMENT ON COLUMN socio.carreau_filosofi.part_logements_sociaux IS 'Logements sociaux rapportés aux ménages (%) = log_soc / men (calculée, approximation)';
COMMENT ON COLUMN socio.carreau_filosofi.geom IS 'Carreau (Polygon, Lambert-93)';
COMMENT ON COLUMN socio.carreau_filosofi.source IS 'Source (ref.source)';
COMMENT ON COLUMN socio.carreau_filosofi.date_import IS 'Date de chargement dans la base';
