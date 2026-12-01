# Accidents corporels impliquant un piéton ou un cycliste à Montreuil (2021-2025)

> Projet personnel – démonstration. Ce jeu n'est pas publié par la Ville de Montreuil ni par Est Ensemble.

Accidents corporels de la circulation routière localisés à Montreuil (93048) de 2021 à 2025 et impliquant au moins un piéton ou un cycliste : date, heure, gravité, nombre de piétons et de cyclistes impliqués et tués ou hospitalisés, éclairage, type d'intersection, quartier et zone d'accumulation. Extrait et enrichi des bases annuelles BAAC de l'ONISR. Projet personnel – démonstration : ce n'est pas une publication de la Ville de Montreuil.

| | |
|---|---|
| Objets | 296 accidents (191 avec au moins un piéton, 111 avec au moins un cycliste), dont 1 mortel et 38 graves |
| Période | du 02/01/2021 au 31/12/2025 |
| Emprise | commune de Montreuil (INSEE 93048) |
| Système de coordonnées | WGS 84 (EPSG:4326), longitude/latitude en degrés décimaux |
| Mise à jour | annuelle (publication BAAC de l'année précédente) |
| Date de production | 01/12/2026 |
| Licence | [Licence Ouverte / Open Licence version 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/) |

## Mention d'attribution

Toute réutilisation doit mentionner : « Ministère de l'Intérieur – ONISR, bases de données annuelles des accidents corporels de la circulation routière (BAAC) 2021-2025 ; Ville de Montreuil, quartiers ; traitement : portfolio SIG Montreuil (projet personnel – démonstration) », avec la date de production.

## Fichiers

| Fichier | Contenu |
|---|---|
| [`accidents_pietons_cyclistes_montreuil_2021_2025.geojson`](accidents_pietons_cyclistes_montreuil_2021_2025.geojson) | GeoJSON (RFC 7946), une entité ponctuelle par accident |
| [`accidents_pietons_cyclistes_montreuil_2021_2025.csv`](accidents_pietons_cyclistes_montreuil_2021_2025.csv) | CSV UTF-8, séparateur virgule, colonnes `longitude` et `latitude` |
| [`schema.json`](schema.json) | schéma [Table Schema](https://specs.frictionlessdata.io/table-schema/) du CSV (types, contraintes, valeurs permises) |
| [`datapackage.json`](datapackage.json) | [Data Package](https://specs.frictionlessdata.io/data-package/) : licence, sources, tailles et empreintes SHA-256 |
| [`accidents_pietons_cyclistes_montreuil.xml`](accidents_pietons_cyclistes_montreuil.xml) | fiche de métadonnées ISO 19115/19139 (profil INSPIRE) |

## Champs

| Champ | Type | Description |
|---|---|---|
| `id_accident` | string | Identifiant BAAC de l'accident (Num_Acc) |
| `date_accident` | date | Date de l'accident (AAAA-MM-JJ) |
| `annee` | integer | Année |
| `heure` | string | Heure de l'accident (HH:MM) |
| `usagers_vulnerables` | string | Piéton, Cycliste, ou Piéton et cycliste |
| `code_gravite` | string | Gravité de l'accident : MORTEL, GRAVE (au moins un hospitalisé), LEGER |
| `gravite` | string | Libellé de la gravité |
| `nb_pietons` | integer | Nombre de piétons impliqués |
| `nb_pietons_tues_hospitalises` | integer | Piétons tués ou blessés hospitalisés |
| `nb_cyclistes` | integer | Cyclistes impliqués (bicyclette ou vélo à assistance électrique) |
| `nb_cyclistes_tues_hospitalises` | integer | Cyclistes tués ou blessés hospitalisés |
| `code_luminosite` | string | Code BAAC des conditions d'éclairage (lum, 1 à 5) |
| `luminosite` | string | Libellé des conditions d'éclairage |
| `code_intersection` | string | Code BAAC du type d'intersection (int, 1 à 9) |
| `intersection` | string | Libellé du type d'intersection |
| `quartier` | string | Quartier de Montreuil contenant le point |
| `zone_accumulation` | integer | Numéro de zone d'accumulation (au moins 3 accidents du jeu à moins de 50 m les uns des autres), vide si isolé. Ce n'est pas une ZAAC réglementaire |
| `longitude` | number | Longitude WGS84, degrés décimaux |
| `latitude` | number | Latitude WGS84, degrés décimaux |

## Méthode

1. Accidents corporels des bases annuelles BAAC 2021 à 2025 (ONISR), localisés dans la commune de Montreuil.
2. Conservation des accidents impliquant au moins un piéton (catégorie d'usager 3) ou un cycliste (conducteur ou passager
   d'une bicyclette ou d'un vélo à assistance électrique). Les victimes sont comptées à partir de la table des usagers :
   tué (gravité 2) ou blessé hospitalisé (gravité 3).
3. Gravité de l'accident : MORTEL s'il y a au moins un tué, GRAVE s'il y a au moins un blessé hospitalisé, sinon LEGER.
4. Zone d'accumulation : au moins 3 accidents du jeu à moins de 50 m les uns des autres (DBSCAN). Ce n'est pas une zone
   d'accumulation d'accidents corporels (ZAAC) au sens réglementaire.
5. Reprojection en WGS 84, libellés des codes BAAC, export par `scripts/04_analyses/08_export_opendata.py`.

## Limites

- Les BAAC ne recensent que les accidents corporels ayant fait l'objet d'un procès-verbal des forces de l'ordre : les
  accidents sans blessé et une partie des accidents de vélo seuls ne sont pas comptés.
- Les coordonnées sont celles saisies par les forces de l'ordre : leur précision varie de quelques mètres à plusieurs
  dizaines de mètres.
- Depuis 2018, l'ONISR ne qualifie plus les blessés hospitalisés de « blessés graves » au sens de la norme européenne ;
  le libellé « grave » de ce jeu signifie seulement « au moins un blessé hospitalisé ».
- L'attribut « accident à proximité d'un aménagement cyclable », calculé dans l'analyse à partir de données
  OpenStreetMap (ODbL), n'est pas publié : il aurait imposé la licence ODbL à l'ensemble du jeu.
