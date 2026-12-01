-- =====================================================================================
-- sig_montreuil — ETL 07 : socio-démographie (recensement 2023 à l'IRIS, Filosofi 2019 carroyé)
-- =====================================================================================
-- cibles : socio.population_iris, socio.carreau_filosofi

-- ---------------------------------------------------------------- population à l'IRIS (RP 2023)
-- Effectifs pondérés de l'INSEE (décimaux) conservés tels quels ; seuls les IRIS du référentiel sont repris.
INSERT INTO socio.population_iris (code_iris, annee, population, pop_moins_2, pop_2_5, pop_6_10, pop_11_14, pop_15_17,
       pop_18_24, pop_25_39, pop_40_54, pop_55_64, pop_65_79, pop_80_plus, pop_0_19, pop_20_64, pop_65_plus,
       pop_hommes, pop_femmes, pop_15_plus, pop_15p_agriculteurs, pop_15p_artisans_commercants, pop_15p_cadres,
       pop_15p_prof_intermediaires, pop_15p_employes, pop_15p_ouvriers, pop_15p_retraites, pop_15p_autres_inactifs,
       pop_francais, pop_etrangers, pop_immigres, pop_menages, pop_hors_menages, source)
SELECT p.code_iris, 2023,
       transit.vers_num(population_princ),
       transit.vers_num(pop_moins_de_2_ans_princ), transit.vers_num(pop_2_5_ans_princ), transit.vers_num(pop_6_10_ans_princ),
       transit.vers_num(pop_11_14_ans_princ), transit.vers_num(pop_15_17_ans_princ), transit.vers_num(pop_18_24_ans_princ),
       transit.vers_num(pop_25_39_ans_princ), transit.vers_num(pop_40_54_ans_princ), transit.vers_num(pop_55_64_ans_princ),
       transit.vers_num(pop_65_79_ans_princ), transit.vers_num(pop_80_ans_ou_plus_princ),
       transit.vers_num(pop_0_19_ans_princ), transit.vers_num(pop_20_64_ans_princ), transit.vers_num(pop_65_ans_ou_plus_princ),
       transit.vers_num(pop_hommes_princ), transit.vers_num(pop_femmes_princ),
       transit.vers_num(pop_15_ans_ou_plus_compl),
       transit.vers_num(pop_15_ans_ou_plus_agriculteurs_exploitants_compl),
       transit.vers_num(pop_15_ans_ou_plus_artisans_comm_chefs_entr_compl),
       transit.vers_num(pop_15_ans_ou_plus_cadres_prof_intel_sup_compl),
       transit.vers_num(pop_15_ans_ou_plus_prof_intermediaires_compl),
       transit.vers_num(pop_15_ans_ou_plus_employes_compl),
       transit.vers_num(pop_15_ans_ou_plus_ouvriers_compl),
       transit.vers_num(pop_15_ans_ou_plus_retraites_compl),
       transit.vers_num(pop_15_ans_ou_plus_autres_compl),
       transit.vers_num(pop_francais_princ), transit.vers_num(pop_etrangers_princ), transit.vers_num(pop_immigres_princ),
       transit.vers_num(pop_menages_princ), transit.vers_num(pop_hors_menages_princ),
       'insee_rp2023_iris_population'
FROM transit.insee_rp2023_iris_population p
JOIN ref.iris i ON i.code_iris = p.code_iris;

DO $$
DECLARE n_rp int; n_iris int;
BEGIN
  SELECT count(*) INTO n_rp FROM transit.insee_rp2023_iris_population;
  SELECT count(*) INTO n_iris FROM socio.population_iris;
  RAISE NOTICE 'population_iris : % IRIS repris sur % lignes du fichier départemental (IRIS hors référentiel ignorés)', n_iris, n_rp;
END $$;

-- ---------------------------------------------------------------- carreaux de 200 m (Filosofi 2019)
INSERT INTO socio.carreau_filosofi (idcar_200m, idcar_1km, idcar_nat, est_impute, lcog_geo, ind, men, men_pauv, men_1ind,
       men_5ind, men_prop, men_fmp, ind_snv, men_surf, men_coll, men_mais, log_av45, log_45_70, log_70_90, log_ap90,
       log_inc, log_soc, ind_0_3, ind_4_5, ind_6_10, ind_11_17, ind_18_24, ind_25_39, ind_40_54, ind_55_64, ind_65_79,
       ind_80p, ind_inc, geom, source)
SELECT idcar_200m, idcar_1km, idcar_nat, i_est_200 = 1, lcog_geo, ind, men, men_pauv, men_1ind,
       men_5ind, men_prop, men_fmp, ind_snv, men_surf, men_coll, men_mais, log_av45, log_45_70, log_70_90, log_ap90,
       log_inc, log_soc, ind_0_3, ind_4_5, ind_6_10, ind_11_17, ind_18_24, ind_25_39, ind_40_54, ind_55_64, ind_65_79,
       ind_80p, ind_inc, geom, 'insee_filosofi2019_carreaux200m'
FROM transit.insee_filosofi2019_carreaux200m;

DO $$
DECLARE n int;
BEGIN
  SELECT count(*) INTO n FROM socio.carreau_filosofi WHERE est_impute;
  RAISE NOTICE 'carreau_filosofi : % carreau(x) aux valeurs imputées par l''INSEE (secret statistique, moins de 11 ménages)', n;
END $$;
