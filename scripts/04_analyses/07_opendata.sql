-- =====================================================================================
-- Phase 4 — 07 Cas d'usage 5 : jeu de données ouvert « accidents impliquant un piéton ou un cycliste à Montreuil »
-- cibles : opendata.v_accident_pieton_cycliste, opendata.jeu_publie
--
-- Vue de publication en WGS84 (EPSG:4326, longitude/latitude) construite sur mobilite.ana_accident_mode_actif (cas 2).
-- Licence : seules des sources sous Licence Ouverte 2.0 entrent dans le jeu (BAAC, ONISR ; quartiers, Ville de Montreuil).
-- L'attribut cycliste_sur_amenagement, dérivé d'OpenStreetMap / Geovelo (ODbL), est volontairement exclu : il
-- imposerait le partage à l'identique (ODbL) à tout le jeu.
-- Les codes BAAC sont publiés avec leur libellé. Export des fichiers : 08_export_opendata.py.
-- Projet personnel – démonstration.
-- =====================================================================================

DROP VIEW IF EXISTS opendata.v_accident_pieton_cycliste;
CREATE VIEW opendata.v_accident_pieton_cycliste AS
SELECT a.num_acc AS id_accident,
       a.date_accident,
       a.annee,
       to_char(a.heure, 'HH24:MI') AS heure,
       a.mode_actif AS usagers_vulnerables,
       a.gravite AS code_gravite, g.libelle AS gravite,
       a.nb_pietons, a.nb_pietons_tues_hospitalises, a.nb_cyclistes, a.nb_cyclistes_tues_hospitalises,
       a.luminosite AS code_luminosite, l.libelle AS luminosite,
       a.intersection AS code_intersection, i.libelle AS intersection,
       q.nom AS quartier,
       a.zone_accumulation,
       round(ST_X(ST_Transform(a.geom, 4326))::numeric, 6) AS longitude,
       round(ST_Y(ST_Transform(a.geom, 4326))::numeric, 6) AS latitude,
       ST_Transform(a.geom, 4326)::geometry(Point, 4326) AS geom
FROM mobilite.ana_accident_mode_actif a
LEFT JOIN mobilite.dom_gravite_accident g ON g.code = a.gravite
LEFT JOIN mobilite.dom_luminosite l ON l.code = a.luminosite
LEFT JOIN mobilite.dom_intersection i ON i.code = a.intersection
LEFT JOIN ref.quartier q ON q.id = a.id_quartier;

COMMENT ON VIEW opendata.v_accident_pieton_cycliste IS
  'Jeu ouvert – accidents corporels de la circulation 2021-2025 localisés à Montreuil (93048) impliquant au moins un piéton '
  'ou un cycliste. Source : BAAC (ministère de l''Intérieur, ONISR), Licence Ouverte 2.0 ; quartiers : Ville de Montreuil, '
  'Licence Ouverte 2.0. WGS84 (EPSG:4326). Projet personnel – démonstration.';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.id_accident IS 'Identifiant BAAC de l''accident (Num_Acc)';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.date_accident IS 'Date de l''accident (AAAA-MM-JJ)';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.annee IS 'Année';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.heure IS 'Heure de l''accident (HH:MM)';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.usagers_vulnerables IS 'Piéton, Cycliste, ou Piéton et cycliste';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.code_gravite IS 'Gravité de l''accident : MORTEL, GRAVE (au moins un hospitalisé), LEGER';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.gravite IS 'Libellé de la gravité';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.nb_pietons IS 'Nombre de piétons impliqués';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.nb_pietons_tues_hospitalises IS 'Piétons tués ou blessés hospitalisés';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.nb_cyclistes IS 'Cyclistes impliqués (bicyclette ou vélo à assistance électrique)';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.nb_cyclistes_tues_hospitalises IS 'Cyclistes tués ou blessés hospitalisés';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.code_luminosite IS 'Code BAAC des conditions d''éclairage (lum, 1 à 5)';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.luminosite IS 'Libellé des conditions d''éclairage';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.code_intersection IS 'Code BAAC du type d''intersection (int, 1 à 9)';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.intersection IS 'Libellé du type d''intersection';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.quartier IS 'Quartier de Montreuil contenant le point';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.zone_accumulation IS
  'Numéro de zone d''accumulation (au moins 3 accidents du jeu à moins de 50 m les uns des autres), vide si isolé. Ce n''est pas une ZAAC réglementaire';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.longitude IS 'Longitude WGS84, degrés décimaux';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.latitude IS 'Latitude WGS84, degrés décimaux';
COMMENT ON COLUMN opendata.v_accident_pieton_cycliste.geom IS 'Localisation déclarée par les forces de l''ordre (WGS84), précision variable';

DELETE FROM opendata.jeu_publie WHERE id = 'accidents_pietons_cyclistes_montreuil';
INSERT INTO opendata.jeu_publie (id, titre, description, vue_source, code_licence, attribution, formats, frequence_maj, date_publication, mots_cles)
VALUES ('accidents_pietons_cyclistes_montreuil',
        'Accidents corporels impliquant un piéton ou un cycliste à Montreuil (2021-2025)',
        'Accidents corporels de la circulation routière localisés à Montreuil (93048) de 2021 à 2025 et impliquant au moins un piéton '
        'ou un cycliste : date, heure, gravité, nombre de piétons et de cyclistes impliqués et tués ou hospitalisés, éclairage, type '
        'd''intersection, quartier et zone d''accumulation. Extrait et enrichi des bases annuelles BAAC de l''ONISR. '
        'Projet personnel – démonstration : ce n''est pas une publication de la Ville de Montreuil.',
        'opendata.v_accident_pieton_cycliste', 'LO2',
        'Ministère de l''Intérieur – ONISR, bases de données annuelles des accidents corporels de la circulation routière (BAAC) 2021-2025 ; '
        'Ville de Montreuil, quartiers ; traitement : portfolio SIG Montreuil (projet personnel – démonstration)',
        ARRAY['GeoJSON', 'CSV'], 'annuelle (publication BAAC de l''année précédente)', current_date,
        ARRAY['sécurité routière', 'accidentologie', 'piétons', 'cyclistes', 'mobilités actives', 'Montreuil']);

DO $$
DECLARE r record;
BEGIN
  SELECT count(*) AS n, count(*) FILTER (WHERE usagers_vulnerables <> 'Cycliste') AS p, count(*) FILTER (WHERE usagers_vulnerables <> 'Piéton') AS c,
         count(*) FILTER (WHERE gravite IS NULL OR luminosite IS NULL OR intersection IS NULL) AS sans_libelle,
         round(min(longitude), 3) AS x0, round(max(longitude), 3) AS x1, round(min(latitude), 3) AS y0, round(max(latitude), 3) AS y1
    INTO r FROM opendata.v_accident_pieton_cycliste;
  RAISE NOTICE 'jeu ouvert : % accidents (% avec piéton, % avec cycliste), emprise lon % à %, lat % à %', r.n, r.p, r.c, r.x0, r.x1, r.y0, r.y1;
  IF r.sans_libelle > 0 THEN RAISE NOTICE 'ATTENTION % accident(s) avec un code sans libellé', r.sans_libelle; END IF;
END $$;
