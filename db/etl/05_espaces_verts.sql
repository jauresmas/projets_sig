-- =====================================================================================
-- sig_montreuil — ETL 05 : espaces verts, arbres, aires de jeux, îlots de chaleur (LCZ)
-- =====================================================================================
-- cibles : espaces_verts.espace_vert, espaces_verts.arbre, espaces_verts.aire_jeux, espaces_verts.ilot_climatique

-- ---------------------------------------------------------------- espaces verts publics (IPR)
-- Années conventionnelles du producteur : 9999 = projet, 1111 = inconnue → NULL (hors bornes 1800-2100).
INSERT INTO espaces_verts.espace_vert (id_bev, nom, categorie, statut_ouverture, proprietaire, entree_payante,
       annee_ouverture, code_insee, geom, source)
SELECT id_bev::int, coalesce(transit.nettoyer(nom), categlib), categorie, statutouv, transit.nettoyer(propriet),
       coalesce(entpaylib = 'Oui', false),
       CASE WHEN dateouvert ~ '^[0-9]{4}$' AND dateouvert::int BETWEEN 1800 AND 2100 THEN dateouvert::smallint END,
       insee, transit.surface_valide(geom), 'ipr_espaces_verts_publics'
FROM transit.ipr_espaces_verts_publics;

DO $$
DECLARE n_projet int; n_inconnu int;
BEGIN
  SELECT count(*) FILTER (WHERE dateouvert = '9999'), count(*) FILTER (WHERE dateouvert = '1111')
  INTO n_projet, n_inconnu FROM transit.ipr_espaces_verts_publics;
  RAISE NOTICE 'espace_vert : année d''ouverture conventionnelle mise à NULL (9999 projet : %, 1111 inconnue : %)', n_projet, n_inconnu;
END $$;

-- ---------------------------------------------------------------- arbres (Ville : arbres de voirie ; OSM : arbres isolés)
-- Les deux sources se recouvrent en partie : l'analyse choisit sa source via la colonne source.
INSERT INTO espaces_verts.arbre (id_source, essence, nom_vernaculaire, annee_plantation, domanialite, nb_sujets,
       type_feuillage, hauteur_m, id_quartier, geom, source)
SELECT fid_transit::text, transit.nettoyer(essence), transit.nettoyer(nom_vernaculaire),
       CASE WHEN date_de_plantation BETWEEN 1700 AND 2100 THEN date_de_plantation::smallint END,
       transit.nettoyer(domanialite), greatest(coalesce(nombre, 1), 1)::smallint, NULL, NULL,
       ref.quartier_de(geom), geom, 'montreuil_arbres_voirie'
FROM transit.montreuil_arbres_voirie
WHERE geom IS NOT NULL;

DO $$
DECLARE n int; s int;
BEGIN
  SELECT count(*), coalesce(sum(nombre), 0) INTO n, s FROM transit.montreuil_arbres_voirie WHERE geom IS NULL;
  IF n > 0 THEN
    RAISE NOTICE 'ATTENTION arbres_voirie : % enregistrement(s) sans géométrie écarté(s) (% arbres)', n, s;
  END IF;
END $$;

INSERT INTO espaces_verts.arbre (id_source, essence, nom_vernaculaire, annee_plantation, domanialite, nb_sujets,
       type_feuillage, hauteur_m, id_quartier, geom, source)
SELECT left(element, 1) || id, coalesce(transit.nettoyer(species), transit.nettoyer(genus)), transit.nettoyer(genus_fr),
       CASE WHEN start_date ~ '^[0-9]{4}' AND left(start_date, 4)::int BETWEEN 1700 AND 2100 THEN left(start_date, 4)::smallint END,
       NULL, 1, transit.nettoyer(leaf_type),
       CASE WHEN transit.vers_num(height) > 0 AND transit.vers_num(height) < 60 THEN transit.vers_num(height) END,
       ref.quartier_de(geom), geom, 'osm_arbres'
FROM transit.osm_arbres;

-- ---------------------------------------------------------------- aires de jeux (Ville)
-- Dans la source, le champ « statut » contient la tranche d'âge (ex. « 3/6 ans ») ; un code postal y est parfois saisi par erreur.
INSERT INTO espaces_verts.aire_jeux (nom, categorie, annee_creation, tranche_age, adresse, id_quartier, geom, source)
SELECT btrim(nom), categorie,
       CASE WHEN annee BETWEEN 1900 AND 2100 THEN annee::smallint END,
       CASE WHEN statut ~ '^[0-9]{5}$' THEN NULL ELSE transit.nettoyer(statut) END,
       transit.nettoyer(adresse), ref.quartier_de(geom), geom, 'montreuil_aires_jeux'
FROM transit.montreuil_aires_jeux
WHERE geom IS NOT NULL;

DO $$
DECLARE n int; g int;
BEGIN
  SELECT count(*) FILTER (WHERE statut ~ '^[0-9]{5}$'), count(*) FILTER (WHERE geom IS NULL)
  INTO n, g FROM transit.montreuil_aires_jeux;
  IF n > 0 THEN
    RAISE NOTICE 'ATTENTION aires_jeux : % code(s) postal(aux) saisi(s) à la place de la tranche d''âge mis à NULL', n;
  END IF;
  IF g > 0 THEN
    RAISE NOTICE 'ATTENTION aires_jeux : % enregistrement(s) sans géométrie écarté(s)', g;
  END IF;
END $$;

-- ---------------------------------------------------------------- îlots morphologiques urbains : LCZ et aléa ICU (IPR 2022)
INSERT INTO espaces_verts.ilot_climatique (code_imu, lcz_dominante, lcz_secondaire, type_lcz, facteur_vue_ciel, rapport_aspect,
       hauteur_moyenne_m, part_permeable_pct, part_voirie_pct, part_bati_pct, albedo, flux_chaleur_wm2,
       note_alea_jour, note_alea_nuit, alea_jour, alea_nuit, sensibilite_jour, sensibilite_nuit,
       incapacite_jour, incapacite_nuit, vulnerabilite_jour, vulnerabilite_nuit, geom, source)
SELECT code_imu, lcz1, transit.nettoyer(lcz2), type_lcz, svf::numeric, aspecratio::numeric,
       hauteurmoy::numeric, permeable::numeric, voirie::numeric, bati::numeric, albedo::numeric, fluchaleur::smallint,
       aleaj_note::smallint, alean_note::smallint, alea_j_cl::text, alea_n_cl::text, sensi_j_cl::text, sensi_n_cl::text,
       incap_j_cl::text, incap_n_cl::text, vulnj_note::smallint, vulnn_note::smallint,
       transit.surface_valide(geom), 'ipr_icu_lcz'
FROM transit.ipr_icu_lcz;
