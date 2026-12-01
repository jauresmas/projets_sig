-- =====================================================================================
-- sig_montreuil — ETL 01 : domaines dérivés des couples code/libellé publiés par les producteurs
-- (Institut Paris Region, Data ES, annuaire de l'Éducation nationale). Les domaines figés sont
-- dans db/domaines/*.csv ; ceux-ci suivent les nomenclatures de la source à chaque mise à jour.
-- Une valeur disparue de la source reste dans le domaine (historique) : seule la procédure de
-- gouvernance peut la passer à actif = false.
-- =====================================================================================
-- cibles : espaces_verts.dom_categorie_generale_ev, espaces_verts.dom_categorie_ev, espaces_verts.dom_statut_ouverture_ev, espaces_verts.dom_proprietaire_ev
-- cibles : equipements.dom_famille_equipement_sportif, equipements.dom_type_equipement_sportif, equipements.dom_nature_equipement_sportif, equipements.dom_type_proprietaire
-- cibles : equipements.dom_nature_uai, equipements.dom_type_etablissement_scolaire

-- ---------------------------------------------------------------- espaces verts (IPR)
INSERT INTO espaces_verts.dom_categorie_generale_ev (code, libelle, ordre)
SELECT categgene, min(catggenlib), row_number() OVER (ORDER BY categgene::int)
FROM transit.ipr_espaces_verts_publics WHERE categgene IS NOT NULL GROUP BY categgene
ON CONFLICT (code) DO UPDATE SET libelle = EXCLUDED.libelle, ordre = EXCLUDED.ordre;

INSERT INTO espaces_verts.dom_categorie_ev (code, libelle, categorie_generale, ordre)
SELECT categorie, min(categlib), min(categgene), row_number() OVER (ORDER BY categorie::int)
FROM transit.ipr_espaces_verts_publics WHERE categorie IS NOT NULL GROUP BY categorie
ON CONFLICT (code) DO UPDATE SET libelle = EXCLUDED.libelle, categorie_generale = EXCLUDED.categorie_generale, ordre = EXCLUDED.ordre;

INSERT INTO espaces_verts.dom_statut_ouverture_ev (code, libelle, ordre)
SELECT statutouv, min(statouvlib), row_number() OVER (ORDER BY statutouv::int)
FROM transit.ipr_espaces_verts_publics WHERE statutouv IS NOT NULL GROUP BY statutouv
ON CONFLICT (code) DO UPDATE SET libelle = EXCLUDED.libelle, ordre = EXCLUDED.ordre;

INSERT INTO espaces_verts.dom_proprietaire_ev (code, libelle, ordre)
SELECT propriet, min(proplib), row_number() OVER (ORDER BY propriet::int)
FROM transit.ipr_espaces_verts_publics WHERE propriet IS NOT NULL GROUP BY propriet
ON CONFLICT (code) DO UPDATE SET libelle = EXCLUDED.libelle, ordre = EXCLUDED.ordre;

-- ---------------------------------------------------------------- équipements sportifs (Data ES)
-- La famille n'a pas de code chez le producteur : le libellé sert de code (comme les valeurs BD TOPO).
INSERT INTO equipements.dom_famille_equipement_sportif (code, libelle, ordre)
SELECT equip_type_famille, equip_type_famille, row_number() OVER (ORDER BY equip_type_famille)
FROM transit.dataes_equipements_sportifs WHERE equip_type_famille IS NOT NULL GROUP BY equip_type_famille
ON CONFLICT (code) DO UPDATE SET libelle = EXCLUDED.libelle, ordre = EXCLUDED.ordre;

INSERT INTO equipements.dom_type_equipement_sportif (code, libelle, famille, ordre)
SELECT equip_type_code, min(equip_type_name), min(equip_type_famille), row_number() OVER (ORDER BY equip_type_code::int)
FROM transit.dataes_equipements_sportifs WHERE equip_type_code IS NOT NULL GROUP BY equip_type_code
ON CONFLICT (code) DO UPDATE SET libelle = EXCLUDED.libelle, famille = EXCLUDED.famille, ordre = EXCLUDED.ordre;

INSERT INTO equipements.dom_nature_equipement_sportif (code, libelle, ordre)
SELECT equip_nature, equip_nature, row_number() OVER (ORDER BY equip_nature)
FROM transit.dataes_equipements_sportifs WHERE equip_nature IS NOT NULL GROUP BY equip_nature
ON CONFLICT (code) DO UPDATE SET libelle = EXCLUDED.libelle, ordre = EXCLUDED.ordre;

-- Propriétaire et gestionnaire partagent la même liste de types
INSERT INTO equipements.dom_type_proprietaire (code, libelle, ordre)
SELECT t, t, row_number() OVER (ORDER BY t)
FROM (SELECT equip_prop_type AS t FROM transit.dataes_equipements_sportifs
      UNION SELECT equip_gest_type FROM transit.dataes_equipements_sportifs) u
WHERE t IS NOT NULL
ON CONFLICT (code) DO UPDATE SET libelle = EXCLUDED.libelle, ordre = EXCLUDED.ordre;

-- ---------------------------------------------------------------- établissements scolaires (annuaire)
INSERT INTO equipements.dom_nature_uai (code, libelle, ordre)
SELECT code_nature::text, min(libelle_nature), row_number() OVER (ORDER BY code_nature)
FROM transit.education_annuaire WHERE code_nature IS NOT NULL GROUP BY code_nature
ON CONFLICT (code) DO UPDATE SET libelle = EXCLUDED.libelle, ordre = EXCLUDED.ordre;

INSERT INTO equipements.dom_type_etablissement_scolaire (code, libelle, ordre)
SELECT type_etablissement, type_etablissement, row_number() OVER (ORDER BY type_etablissement)
FROM transit.education_annuaire WHERE type_etablissement IS NOT NULL GROUP BY type_etablissement
ON CONFLICT (code) DO UPDATE SET libelle = EXCLUDED.libelle, ordre = EXCLUDED.ordre;
