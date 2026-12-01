-- =====================================================================================
-- sig_montreuil — ETL 02 : référentiels (communes, emprises, quartiers, IRIS, QPV, adresses, bâtiments)
-- =====================================================================================
-- cibles : ref.commune, ref.emprise, ref.quartier, ref.iris, ref.qpv, ref.adresse, ref.batiment, ref.risque_commune

-- ---------------------------------------------------------------- communes
-- Paris est décrite par ses arrondissements municipaux (codes 751xx utilisés par la BAAC, l'IPR, Data ES…) :
-- la commune 75056 n'est pas chargée pour éviter un double recouvrement.
INSERT INTO ref.commune (code_insee, nom, population, est_arrondissement, est_ensemble, dans_emprise, geom, source)
SELECT c.code_insee, c.nom_officiel, c.population, false,
       ST_Within(ST_PointOnSurface(c.geom), ee.geom),
       ST_Intersects(c.geom, em.geom),
       transit.surface_valide(c.geom), 'ign_admin_express_communes'
FROM transit.emprise__communes_voisinage c
CROSS JOIN transit.emprise__est_ensemble ee
CROSS JOIN transit.emprise__emprise_montreuil_500m em
WHERE c.code_insee <> '75056'
UNION ALL
SELECT a.code_insee, a.nom_officiel, a.population, true, false,
       ST_Intersects(a.geom, em.geom),
       transit.surface_valide(a.geom), 'ign_admin_express_communes'
FROM transit.emprise__arrondissements_paris a
CROSS JOIN transit.emprise__emprise_montreuil_500m em;

-- ---------------------------------------------------------------- emprises d'étude
INSERT INTO ref.emprise (code, libelle, geom, source)
SELECT 'montreuil', 'Commune de Montreuil (93048)', transit.surface_valide(geom), 'ign_admin_express_communes'
FROM transit.emprise__commune_montreuil
UNION ALL
SELECT 'montreuil_500m', 'Montreuil et tampon de 500 m (emprise d''étude)', transit.surface_valide(geom), 'ign_admin_express_communes'
FROM transit.emprise__emprise_montreuil_500m
UNION ALL
SELECT 'est_ensemble', 'Territoire Est Ensemble (9 communes, contexte élargi)', transit.surface_valide(geom), 'ign_admin_express_communes'
FROM transit.emprise__est_ensemble
UNION ALL
SELECT 'est_ensemble_500m', 'Est Ensemble et tampon de 500 m', transit.surface_valide(geom), 'ign_admin_express_communes'
FROM transit.emprise__est_ensemble_500m;

-- ---------------------------------------------------------------- quartiers (ordre alphabétique → identifiants stables)
INSERT INTO ref.quartier (nom, antenne, geom, source)
SELECT nom, antenne, transit.surface_valide(geom), 'montreuil_quartiers'
FROM transit.montreuil_quartiers ORDER BY nom;

-- ---------------------------------------------------------------- IRIS
INSERT INTO ref.iris (code_iris, code_insee, nom_iris, type_iris, geom, source)
SELECT code_iris, code_insee, nom_iris, type_iris, transit.surface_valide(geom), 'ign_iris_ge'
FROM transit.ign_iris_ge;

-- ---------------------------------------------------------------- quartiers prioritaires
INSERT INTO ref.qpv (code_qp, nom, codes_insee, geom, source)
SELECT code_qp, lib_qp, regexp_split_to_array(btrim(insee_com), '\s*[,;]\s*'), transit.surface_valide(geom), 'anct_qpv_2024'
FROM transit.anct_qpv_2024;

-- ---------------------------------------------------------------- adresses BAN (un doublon d'identifiant écarté)
INSERT INTO ref.adresse (id_ban, id_voie, numero, suffixe, nom_voie, code_postal, code_insee, type_position,
                         source_position, certifiee, geom, source)
SELECT DISTINCT ON (id) id, transit.nettoyer(id_fantoir), transit.vers_num(numero)::int, transit.nettoyer(rep),
       nom_voie, code_postal, code_insee, transit.nettoyer(type_position), transit.nettoyer(source_position),
       coalesce(certification_commune = '1', false), geom, 'ban_adresses'
FROM transit.ban_adresses
ORDER BY id, fid_transit;

DO $$
DECLARE n int;
BEGIN
  SELECT count(*) - count(DISTINCT id) INTO n FROM transit.ban_adresses;
  IF n > 0 THEN
    RAISE NOTICE 'ATTENTION ban_adresses : % ligne(s) en double sur l''identifiant BAN écartée(s) (première occurrence conservée)', n;
  END IF;
END $$;

-- ---------------------------------------------------------------- bâtiments BD TOPO
INSERT INTO ref.batiment (cleabs, nature, usage_1, usage_2, nb_logements, nb_etages, hauteur_m, etat_objet, id_rnb, geom, source)
SELECT cleabs, nature, transit.nettoyer(usage_1), transit.nettoyer(usage_2),
       nombre_de_logements::int, nombre_d_etages::int, round(hauteur::numeric, 1),
       etat_de_l_objet, transit.nettoyer(identifiants_rnb), transit.surface_valide(geom), 'ign_bdtopo_batiment'
FROM transit.ign_bdtopo_batiment;

-- ---------------------------------------------------------------- risques recensés par commune (GASPAR)
INSERT INTO ref.risque_commune (code_insee, num_risque, libelle_risque, source)
SELECT DISTINCT code_insee, num_risque, libelle_risque, 'georisques_risques_commune'
FROM transit.georisques_risques_commune;
