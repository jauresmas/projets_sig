-- =====================================================================================
-- sig_montreuil — ETL 06 : équipements (sportifs, BPE, établissements scolaires, centres de santé)
-- =====================================================================================
-- cibles : equipements.equipement_sportif, equipements.equipement_bpe, equipements.etablissement_scolaire, equipements.centre_sante

-- ---------------------------------------------------------------- équipements sportifs (Data ES)
INSERT INTO equipements.equipement_sportif (equip_numero, inst_numero, inst_nom, equip_nom, type_equipement, nature,
       type_proprietaire, type_gestionnaire, acces_libre, ouvert_public, accessible_handicap, surface_m2,
       annee_service, code_insee, date_maj_source, geom, source)
SELECT equip_numero, inst_numero, inst_nom, equip_nom, equip_type_code, transit.nettoyer(equip_nature),
       transit.nettoyer(equip_prop_type), transit.nettoyer(equip_gest_type),
       transit.vers_bool(equip_acc_libre), transit.vers_bool(equip_ouv_public_bool), transit.vers_bool(inst_acc_handi_bool),
       equip_surf::numeric,
       CASE WHEN equip_service_date ~ '^[0-9]{4}' THEN left(equip_service_date, 4)::smallint END,
       new_code, equip_maj_date::date, geom, 'dataes_equipements_sportifs'
FROM transit.dataes_equipements_sportifs;

-- ---------------------------------------------------------------- base permanente des équipements (INSEE 2025)
INSERT INTO equipements.equipement_bpe (type_equipement, nom, siret, code_insee, code_iris, qualite_xy, annee, geom, source)
SELECT typequ, transit.nettoyer(nomrs),
       CASE WHEN siret ~ '^[0-9]{14}$' THEN siret END,
       depcom, CASE WHEN dciris ~ '^[0-9]{9}$' THEN dciris END,
       qualite_xy, an::smallint, geom, 'insee_bpe_2025'
FROM transit.insee_bpe_2025;

-- ---------------------------------------------------------------- établissements scolaires (annuaire de l'Éducation)
INSERT INTO equipements.etablissement_scolaire (uai, nom, type_etablissement, nature_uai, secteur, education_prioritaire,
       ecole_maternelle, ecole_elementaire, restauration, date_ouverture, precision_localisation, code_insee,
       id_quartier, geom, source)
SELECT identifiant_de_l_etablissement, nom_etablissement, type_etablissement, code_nature::text,
       transit.nettoyer(statut_public_prive), transit.nettoyer(appartenance_education_prioritaire),
       ecole_maternelle = 1, ecole_elementaire = 1, restauration = 1,
       date_ouverture::date, transit.nettoyer(precision_localisation), code_commune,
       ref.quartier_de(geom), geom, 'education_annuaire'
FROM transit.education_annuaire;

-- ---------------------------------------------------------------- centres de santé (Ville)
INSERT INTO equipements.centre_sante (num_finess, nom, adresse, id_quartier, geom, source)
SELECT lpad(num_finess_et::text, 9, '0'), nom, adresse, ref.quartier_de(geom), geom, 'montreuil_centres_sante'
FROM transit.montreuil_centres_sante;
