-- =====================================================================================
-- sig_montreuil — ETL 04 : mobilité (vélo, transports en commun, accidents, recharge, réseau piéton)
-- =====================================================================================
-- cibles : mobilite.amenagement_cyclable, mobilite.itineraire_vif, mobilite.stationnement_velo, mobilite.station_velib
-- cibles : mobilite.arret_tc, mobilite.gare, mobilite.ligne_tc
-- cibles : mobilite.accident, mobilite.accident_vehicule, mobilite.accident_usager, mobilite.point_recharge
-- cibles : mobilite.reseau_pieton_noeud, mobilite.reseau_pieton_arc

-- ---------------------------------------------------------------- aménagements cyclables (Géovélo / BNAC)
-- Catégorie du tronçon = côté le plus protecteur (ordre de dom_categorie_cyclable) ; sans aménagement,
-- une zone de rencontre ou une aire piétonne est classée comme telle (circulation apaisée ouverte aux vélos).
INSERT INTO mobilite.amenagement_cyclable (id_local, id_osm, code_insee, amenagement_droit, amenagement_gauche,
       regime_droit, regime_gauche, sens_droit, sens_gauche, localisation_droit, localisation_gauche,
       revetement_droit, revetement_gauche, numero_itineraire, vitesse_trafic, eclairage, categorie,
       nb_cotes_amenages, date_maj_source, id_quartier, geom, source)
SELECT g.id_local, transit.nettoyer(g.id_osm), coalesce(g.code_com_d, g.code_com_g),
       coalesce(g.ame_d, 'AUCUN'), coalesce(g.ame_g, 'AUCUN'),
       g.regime_d, g.regime_g, g.sens_d, g.sens_g, g.local_d, g.local_g, g.revet_d, g.revet_g,
       transit.nettoyer(g.num_iti), g.trafic_vit::smallint,
       CASE WHEN g.lumiere IS NULL THEN NULL ELSE g.lumiere <> 0 END,
       CASE WHEN meilleur.code = 'AUCUN' AND 'AIRE PIETONNE' IN (g.regime_d, g.regime_g) THEN 'AIRE_PIETONNE'
            WHEN meilleur.code = 'AUCUN' AND 'ZONE DE RENCONTRE' IN (g.regime_d, g.regime_g) THEN 'ZONE_RENCONTRE'
            ELSE meilleur.code END,
       (coalesce(g.ame_d, 'AUCUN') <> 'AUCUN')::int + (coalesce(g.ame_g, 'AUCUN') <> 'AUCUN')::int,
       g.date_maj::date, ref.quartier_de(g.geom), g.geom, 'geovelo_amenagements_cyclables'
FROM transit.geovelo_amenagements_cyclables g
CROSS JOIN LATERAL (
  SELECT c.code
  FROM mobilite.dom_amenagement_cyclable a
  JOIN mobilite.dom_categorie_cyclable c ON c.code = a.categorie
  WHERE a.code IN (coalesce(g.ame_d, 'AUCUN'), coalesce(g.ame_g, 'AUCUN'))
  ORDER BY c.ordre
  LIMIT 1) meilleur;

-- ---------------------------------------------------------------- Vélo Île-de-France (RER V)
INSERT INTO mobilite.itineraire_vif (gidtroncon, lignes, avancement, type_amenagement, geom, source)
SELECT gidtroncon,
       array_to_string(ARRAY(SELECT m[1] FROM regexp_matches(j_num_ligne, '(V[0-9]+)', 'g') AS m), ', '),
       niveau_valid_amenag,
       CASE WHEN transit.nettoyer(type_amenag) = 'Pas d''information' THEN NULL ELSE transit.nettoyer(type_amenag) END,
       ST_Multi(geom), 'region_reseau_velo_vif'
FROM transit.region_reseau_velo_vif;

-- ---------------------------------------------------------------- stationnement vélo (OSM + Ville)
-- OSM : bicycle_parking → domaine du projet ; nœuds et chemins ramenés à un point.
INSERT INTO mobilite.stationnement_velo (id_source, type_stationnement, nb_places, couvert, acces_public, date_maj_source,
       id_quartier, geom, source)
SELECT left(element, 1) || id,
       CASE WHEN bicycle_parking IN ('stands', 'wide_stands') THEN 'ARCEAU'
            WHEN bicycle_parking IN ('rack', 'two-tier', 'wall_loops', 'bollard') THEN 'RATELIER'
            WHEN bicycle_parking IN ('shed', 'building') THEN 'ABRI'
            WHEN bicycle_parking = 'lockers' THEN 'BOX'
            WHEN bicycle_parking IS NULL THEN 'NON_PRECISE'
            ELSE 'AUTRE' END,
       CASE WHEN capacity ~ '^[0-9]+$' THEN capacity::int END,
       transit.vers_bool(covered),
       CASE WHEN access IN ('yes', 'permissive', 'public') THEN true
            WHEN access IN ('customers', 'private', 'members', 'permit', 'no', 'destination') THEN false END,
       CASE WHEN check_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN check_date::date END,
       ref.quartier_de(transit.point_representatif(geom)), transit.point_representatif(geom), 'osm_stationnement_velo'
FROM transit.osm_stationnement_velo;

-- Ville : arceaux (hors archivés) ; « Abri » = arceaux sous abri
INSERT INTO mobilite.stationnement_velo (id_source, type_stationnement, nb_places, couvert, acces_public, date_maj_source,
       id_quartier, geom, source)
SELECT fid_transit::text,
       CASE WHEN localisati = 'Abri' THEN 'ABRI' ELSE 'ARCEAU' END,
       nbr_places::int,
       CASE WHEN localisati IN ('Abri', 'Bâtiment') THEN true WHEN localisati IN ('Trottoir', 'Chaussée') THEN false END,
       CASE WHEN localisati IN ('Trottoir', 'Chaussée', 'Abri') THEN true END,
       date_maj::date, ref.quartier_de(geom), geom, 'montreuil_arceaux_velo'
FROM transit.montreuil_arceaux_velo
WHERE archivage IS DISTINCT FROM 'Archivé';

-- Ville : Vélobox (box sécurisés sur abonnement ; capacité non publiée)
INSERT INTO mobilite.stationnement_velo (id_source, type_stationnement, nb_places, couvert, acces_public, date_maj_source,
       id_quartier, geom, source)
SELECT numero::text, 'BOX', NULL, true, NULL, NULL, ref.quartier_de(geom), geom, 'montreuil_velobox'
FROM transit.montreuil_velobox;

DO $$
DECLARE n int;
BEGIN
  SELECT count(*) INTO n FROM transit.montreuil_arceaux_velo WHERE archivage = 'Archivé';
  RAISE NOTICE 'stationnement_velo : % emplacement(s) Ville archivé(s) non repris', n;
END $$;

-- ---------------------------------------------------------------- Vélib'
INSERT INTO mobilite.station_velib (stationcode, nom, capacite, geom, source)
SELECT stationcode, name, capacity::int, geom, 'velib_stations'
FROM transit.velib_stations;

-- ---------------------------------------------------------------- arrêts, gares et lignes de transport en commun (IDFM)
INSERT INTO mobilite.arret_tc (arrid, nom, mode, id_zone_arret, code_insee, accessibilite, geom, source)
SELECT arrid, arrname,
       CASE arrtype WHEN 'bus' THEN 'BUS' WHEN 'metro' THEN 'METRO' WHEN 'tram' THEN 'TRAM' WHEN 'rail' THEN 'FER' END,
       transit.nettoyer(zdaid), transit.commune_de(geom), transit.nettoyer(arraccessibility), geom, 'idfm_arrets'
FROM transit.idfm_arrets;

INSERT INTO mobilite.gare (id_gare, nom, ligne, mode, exploitant, date_mise_service, geom, source)
SELECT id_gares, nom_gares, res_com, CASE mode WHEN 'TRAMWAY' THEN 'TRAM' ELSE mode END,
       exploitant, date_mise::date, geom, 'idfm_gares'
FROM transit.idfm_gares;

INSERT INTO mobilite.ligne_tc (id_ligne, ligne, mode, exploitant, couleur, geom, source)
SELECT idrefliga, res_com, CASE mode WHEN 'TRAMWAY' THEN 'TRAM' ELSE mode END, exploitant,
       CASE WHEN colourweb_hexa ~* '^[0-9a-f]{6}$' THEN '#' || upper(colourweb_hexa) END,
       ST_Multi(geom), 'idfm_traces_ferres'
FROM transit.idfm_traces_ferres
ORDER BY res_com, objectid_1;

-- ---------------------------------------------------------------- accidents corporels (BAAC 2021-2025)
INSERT INTO mobilite.accident (num_acc, date_accident, heure, annee, code_insee, agglomeration, luminosite, intersection,
       conditions_atmo, type_collision, adresse, nb_usagers, nb_tues, nb_hospitalises, nb_blesses_legers, nb_vehicules,
       pieton_implique, velo_implique, edp_implique, gravite, id_quartier, geom, source)
SELECT num_acc, make_date(an::int, mois::int, jour::int), hrmn::time, annee::smallint, com,
       transit.nettoyer(agg), transit.nettoyer(lum), transit.nettoyer(int_), transit.nettoyer(atm), transit.nettoyer(col),
       transit.nettoyer(adr), nb_usagers, nb_tues, nb_hospitalises, nb_blesses_legers, nb_vehicules,
       pieton_implique > 0, velo_implique > 0, edp_implique > 0,
       CASE WHEN nb_tues > 0 THEN 'MORTEL' WHEN nb_hospitalises > 0 THEN 'GRAVE'
            WHEN nb_blesses_legers > 0 THEN 'LEGER' ELSE 'INDEMNE' END,
       ref.quartier_de(geom), geom, 'baac_accidents'
FROM transit.baac_accidents;

-- Véhicules et usagers : seuls ceux des accidents localisés dans l'emprise (les fichiers annuels couvrent plus large)
INSERT INTO mobilite.accident_vehicule (id_vehicule, num_acc, num_veh, categorie_vehicule)
SELECT replace(v.id_vehicule, ' ', ''), v.num_acc, v.num_veh, transit.nettoyer(v.catv)
FROM transit.baac_vehicules v
WHERE v.num_acc IN (SELECT num_acc FROM mobilite.accident);

INSERT INTO mobilite.accident_usager (id_usager, num_acc, id_vehicule, categorie_usager, gravite, sexe, annee_naissance, motif_trajet)
SELECT replace(u.id_usager, ' ', ''), u.num_acc, nullif(replace(u.id_vehicule, ' ', ''), ''),
       u.catu, u.grav, transit.nettoyer(u.sexe),
       CASE WHEN u.an_nais ~ '^[0-9]{4}$' THEN u.an_nais::smallint END,
       transit.nettoyer(u.trajet)
FROM transit.baac_usagers u
WHERE u.num_acc IN (SELECT num_acc FROM mobilite.accident);

-- ---------------------------------------------------------------- points de recharge (IRVE consolidée)
-- Un même point peut figurer plusieurs fois (fichiers successifs d'un aménageur) : la ligne la plus récente est retenue.
INSERT INTO mobilite.point_recharge (id_pdc_itinerance, id_station_itinerance, nom_station, nom_amenageur, nom_operateur,
       implantation, puissance_kw, condition_acces, accessibilite_pmr, date_mise_service, date_maj_source, code_insee, geom, source)
SELECT DISTINCT ON (id_pdc_itinerance)
       id_pdc_itinerance, id_station_itinerance, nom_station, transit.nettoyer(nom_amenageur), transit.nettoyer(nom_operateur),
       implantation_station, transit.vers_num(puissance_nominale), condition_acces, accessibilite_pmr,
       CASE WHEN date_mise_en_service ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}' THEN left(date_mise_en_service, 10)::date END,
       CASE WHEN date_maj ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}' THEN left(date_maj, 10)::date END,
       transit.commune_de(geom), geom, 'irve_base_nationale'
FROM transit.irve_base_nationale
ORDER BY id_pdc_itinerance, date_maj DESC NULLS LAST, last_modified DESC NULLS LAST, fid_transit;

DO $$
DECLARE n int;
BEGIN
  SELECT count(*) - count(DISTINCT id_pdc_itinerance) INTO n FROM transit.irve_base_nationale;
  IF n > 0 THEN
    RAISE NOTICE 'ATTENTION irve_base_nationale : % ligne(s) en double sur id_pdc_itinerance (version la plus récente conservée)', n;
  END IF;
END $$;

-- ---------------------------------------------------------------- réseau piéton (OSM, graphe osmnx)
INSERT INTO mobilite.reseau_pieton_noeud (osm_id, nb_rues, type_noeud, geom, source)
SELECT osmid, coalesce(street_count, 0), transit.nettoyer(highway), geom, 'osm_reseau_pieton'
FROM transit.osm_reseau_pieton__noeuds;

-- osmnx exporte chaque arête dans les deux sens : un seul arc non orienté est conservé par couple de nœuds et longueur.
-- Les attributs multivalués (arêtes simplifiées) sont des listes JSON : premier type de voie, noms joints par « / ».
INSERT INTO mobilite.reseau_pieton_arc (noeud_debut, noeud_fin, osm_id, type_voie, nom, geom, source)
SELECT DISTINCT ON (least(u, v), greatest(u, v), round(length::numeric, 1))
       u, v, regexp_replace(osmid, '[\[\] ]', '', 'g'),
       (regexp_match(highway, '[a-z_]+'))[1],
       CASE WHEN name LIKE '[%' THEN replace(replace(btrim(name, '[]'), '", "', ' / '), '"', '') ELSE transit.nettoyer(name) END,
       geom, 'osm_reseau_pieton'
FROM transit.osm_reseau_pieton
ORDER BY least(u, v), greatest(u, v), round(length::numeric, 1), fid_transit;

DO $$
DECLARE n_brut int; n_arc int;
BEGIN
  SELECT count(*) INTO n_brut FROM transit.osm_reseau_pieton;
  SELECT count(*) INTO n_arc FROM mobilite.reseau_pieton_arc;
  RAISE NOTICE 'reseau_pieton_arc : % arêtes orientées osmnx → % arcs non orientés', n_brut, n_arc;
END $$;
