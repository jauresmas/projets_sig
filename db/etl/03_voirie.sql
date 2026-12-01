-- =====================================================================================
-- sig_montreuil — ETL 03 : voirie (BD TOPO, typologie de la Ville, trottoirs APUR, données Ville, OSM)
-- =====================================================================================
-- cibles : voirie.troncon_route, voirie.troncon_route_noeud, voirie.troncon_voie, voirie.trottoir
-- cibles : voirie.passage_pieton, voirie.place_pmr, voirie.stationnement_payant, voirie.mobilier_urbain

-- ---------------------------------------------------------------- tronçons de route BD TOPO
INSERT INTO voirie.troncon_route (cleabs, nature, importance, nom_voie_gauche, nom_voie_droite, id_voie_ban_gauche,
       id_voie_ban_droite, nom_collaboratif, code_insee_gauche, code_insee_droite, sens_circulation, nb_voies,
       largeur_chaussee_m, vitesse_moyenne_vl, acces_vl, prive, urbain, fictif, position_sol, etat_objet,
       numero_route, classement_administratif, gestionnaire, geom, source)
SELECT cleabs, nature, importance,
       transit.nettoyer(nom_voie_ban_gauche), transit.nettoyer(nom_voie_ban_droite),
       transit.nettoyer(identifiant_voie_ban_gauche), transit.nettoyer(identifiant_voie_ban_droite),
       CASE WHEN transit.nettoyer(nom_collaboratif_gauche) IS DISTINCT FROM transit.nettoyer(nom_collaboratif_droite)
                 AND transit.nettoyer(nom_collaboratif_gauche) IS NOT NULL AND transit.nettoyer(nom_collaboratif_droite) IS NOT NULL
            THEN nom_collaboratif_gauche || ' / ' || nom_collaboratif_droite
            ELSE coalesce(transit.nettoyer(nom_collaboratif_gauche), transit.nettoyer(nom_collaboratif_droite)) END,
       transit.nettoyer(insee_commune_gauche), transit.nettoyer(insee_commune_droite),
       transit.nettoyer(sens_de_circulation), nombre_de_voies::smallint, largeur_de_chaussee::numeric,
       vitesse_moyenne_vl::smallint, transit.nettoyer(acces_vehicule_leger), transit.vers_bool(prive), urbain,
       coalesce(fictif, false), coalesce(transit.vers_num(position_par_rapport_au_sol)::smallint, 0), etat_de_l_objet,
       transit.nettoyer(cpx_numero), transit.nettoyer(cpx_classement_administratif), transit.nettoyer(cpx_gestionnaire),
       geom, 'ign_bdtopo_troncon_route'
FROM transit.ign_bdtopo_troncon_route;

-- ---------------------------------------------------------------- nœuds du graphe routier
-- Extrémités calées sur une grille de 1 cm : deux tronçons qui se touchent partagent le même nœud.
CREATE TEMP TABLE extremite ON COMMIT DROP AS
SELECT cleabs, ST_SnapToGrid(ST_StartPoint(geom), 0.01) AS p_debut, ST_SnapToGrid(ST_EndPoint(geom), 0.01) AS p_fin
FROM voirie.troncon_route;

INSERT INTO voirie.troncon_route_noeud (id, degre, geom)
SELECT row_number() OVER (ORDER BY ST_X(p), ST_Y(p)), n, p
FROM (SELECT p, count(*)::smallint AS n
      FROM (SELECT p_debut AS p FROM extremite UNION ALL SELECT p_fin FROM extremite) x
      GROUP BY p) y;

UPDATE voirie.troncon_route t
SET noeud_debut = nd.id, noeud_fin = nf.id
FROM extremite e
JOIN voirie.troncon_route_noeud nd ON nd.geom = e.p_debut
JOIN voirie.troncon_route_noeud nf ON nf.geom = e.p_fin
WHERE t.cleabs = e.cleabs;

-- ---------------------------------------------------------------- tronçons de voie (typologie de la Ville)
-- Les libellés de la Ville sont codés selon les domaines du projet (dom_classe_voie, dom_hierarchie_voie, dom_niveau_voie).
INSERT INTO voirie.troncon_voie (n_sq_tv, n_sq_vo, classe_voie, hierarchie_voie, niveau, pente_pct, id_quartier, code_insee, geom, source)
SELECT n_sq_tv, n_sq_vo::bigint,
       CASE c_tvniv1 WHEN 'Voie autoroutière constituant l''armature régionale' THEN 'VAR'
                     WHEN 'Voie structurante secondaire' THEN 'VSS'
                     WHEN 'Voie locale' THEN 'VL' END,
       CASE c_tvniv2 WHEN 'Autoroute' THEN 'AUT'
                     WHEN 'Voie à caractère autoroutier sur un linéaire limité à l''intérieur d''une commune' THEN 'VCA'
                     WHEN 'Voie structurante secondaire' THEN 'VSS'
                     WHEN 'Voie locale de quartier circulée publique' THEN 'VLQ' END,
       CASE c_niveau WHEN 'Voie au niveau du sol' THEN 'SOL'
                     WHEN 'Voie souterraine (sol -1)' THEN 'SOUT1'
                     WHEN 'Pont, viaduc (sol +1)' THEN 'PONT1' END,
       round(pct_pente::numeric, 2), ref.quartier_de(geom), lpad(c_coinsee::text, 5, '0'), geom, 'montreuil_troncons_voie'
FROM transit.montreuil_troncons_voie;

-- Nom de voie : tronçon BD TOPO nommé le plus proche du milieu du tronçon de voie, à moins de 5 m
UPDATE voirie.troncon_voie v
SET nom_voie = (
  SELECT coalesce(t.nom_voie_gauche, t.nom_voie_droite)
  FROM voirie.troncon_route t
  WHERE coalesce(t.nom_voie_gauche, t.nom_voie_droite) IS NOT NULL
    AND ST_DWithin(t.geom, ST_LineInterpolatePoint(v.geom, 0.5), 5)
  ORDER BY t.geom <-> ST_LineInterpolatePoint(v.geom, 0.5)
  LIMIT 1);

DO $$
DECLARE n int; total int;
BEGIN
  SELECT count(*) FILTER (WHERE nom_voie IS NULL), count(*) INTO n, total FROM voirie.troncon_voie;
  RAISE NOTICE 'troncon_voie : nom de voie BD TOPO trouvé pour % tronçon(s) sur % (% sans tronçon nommé à moins de 5 m)', total - n, total, n;
END $$;

-- ---------------------------------------------------------------- largeurs de trottoir (APUR)
INSERT INTO voirie.trottoir (objectid, largeur_m, potelets, geom, source)
SELECT objectid, round(largeur_trottoir::numeric, 2),
       CASE b_potelet WHEN 'O' THEN true WHEN 'N' THEN false END,
       geom, 'apur_largeur_trottoir'
FROM transit.apur_largeur_trottoir
WHERE largeur_trottoir IS NOT NULL;

DO $$
DECLARE n int;
BEGIN
  SELECT count(*) INTO n FROM voirie.trottoir WHERE largeur_m = 0;
  RAISE NOTICE 'trottoir : % tronçon(s) de largeur 0 m conservé(s) (absence de trottoir ou largeur non mesurée, à qualifier)', n;
END $$;

-- ---------------------------------------------------------------- passages piétons (inventaire de la Ville)
INSERT INTO voirie.passage_pieton (numero_adresse, nom_voie, longueur_m, largeur_m, potelet, bande_podotactile, conforme_pmr,
       abaissement, bande_guidage, etat_marquage, id_quartier, geom, source)
SELECT transit.nettoyer(numero), nom_voie, long_p_p::numeric, larg_p_p::numeric,
       transit.nettoyer(potelet), transit.nettoyer(bande_podo), transit.vers_bool(norme_pmr),
       transit.nettoyer(abaisse), transit.nettoyer(bande_guid), transit.nettoyer(etat_peint),
       ref.quartier_de(geom), geom, 'montreuil_passages_pieton'
FROM transit.montreuil_passages_pieton
WHERE transit.nettoyer(nom_voie) IS NOT NULL;

DO $$
DECLARE n int;
BEGIN
  SELECT count(*) INTO n FROM transit.montreuil_passages_pieton WHERE transit.nettoyer(nom_voie) IS NULL;
  IF n > 0 THEN
    RAISE NOTICE 'ATTENTION passages_pieton : % enregistrement(s) sans nom de voie écarté(s)', n;
  END IF;
END $$;

-- ---------------------------------------------------------------- places de stationnement PMR
INSERT INTO voirie.place_pmr (numero_arrete, adresse, id_quartier, geom, source)
SELECT transit.nettoyer(narrete), btrim(concat), ref.quartier_de(geom), geom, 'montreuil_places_pmr'
FROM transit.montreuil_places_pmr;

-- ---------------------------------------------------------------- stationnement payant
-- L'identifiant source est celui du tronçon BD TOPO porteur ; deux segments peuvent partager le même tronçon.
INSERT INTO voirie.stationnement_payant (cleabs_troncon, nom_voie, zone, geom, source)
SELECT id, nom_voie_d,
       CASE stat_actue WHEN 'Zone verte' THEN 'VERTE' WHEN 'Zone rouge' THEN 'ROUGE' END,
       ST_Multi(geom), 'montreuil_stationnement_payant'
FROM transit.montreuil_stationnement_payant
WHERE geom IS NOT NULL
ORDER BY fid_transit;

DO $$
DECLARE n int;
BEGIN
  SELECT count(*) INTO n FROM transit.montreuil_stationnement_payant WHERE geom IS NULL;
  IF n > 0 THEN
    RAISE NOTICE 'ATTENTION stationnement_payant : % enregistrement(s) sans géométrie écarté(s)', n;
  END IF;
END $$;

-- ---------------------------------------------------------------- mobilier urbain (OSM)
INSERT INTO voirie.mobilier_urbain (osm_id, type_mobilier, geom, source)
SELECT left(element, 1) || id, amenity, transit.point_representatif(geom), 'osm_mobilier'
FROM transit.osm_mobilier;
