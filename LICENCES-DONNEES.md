# Licences : code, données, bibliothèques

*Projet personnel – démonstration.*

## Code

Le code du dépôt est sous **licence MIT** (fichier `LICENSE`) :
- scripts Python et SQL ;
- modèles et styles QGIS ;
- pages web et feuilles de style.

## Données sources

Le dépôt n'utilise que des **données ouvertes**. Chaque jeu garde la licence de son producteur. Le détail jeu par jeu
(producteur, page de référence, licence, date de téléchargement, millésime) est dans `data/catalogue_sources.csv`.

| Licence | Producteurs |
|---|---|
| Licence Ouverte 2.0 (Etalab) | IGN, INSEE, DGFiP et Etalab, base adresse nationale, ANCT, ONISR (ministère de l'Intérieur), ministère de l'Éducation nationale, ministère chargé des Sports, Géorisques (BRGM, ministère de la Transition écologique), Île-de-France Mobilités, Région Île-de-France, Département de la Seine-Saint-Denis, Ville de Montreuil, L'Institut Paris Region, data.gouv.fr (bornes de recharge) |
| Licence Ouverte de L'Institut Paris Region | L'Institut Paris Region (un jeu) |
| Open Database License (ODbL) 1.0 | OpenStreetMap (© les contributeurs d'OpenStreetMap), Geovelo (d'après OpenStreetMap), APUR, Vélib' Métropole |

Les fonds de carte (Plan IGN, photographies aériennes) et l'autocomplétion d'adresse sont appelés en direct depuis la
Géoplateforme de l'IGN : ils ne sont pas copiés dans le dépôt.

## Données produites par le projet (`docs/`)

| Produit | Licence | Pourquoi |
|---|---|---|
| Couches web calculées avec OpenStreetMap, Geovelo ou Vélib' (`docs/couches/`, 6 couches) | ODbL 1.0 | Bases dérivées de bases sous ODbL : même licence, avec la mention « © les contributeurs d'OpenStreetMap » |
| Autres couches web, jeu open data des accidents (`docs/opendata/`) | Licence Ouverte 2.0 | Dérivées de données sous Licence Ouverte |
| Données simulées (voirie) | Licence Ouverte 2.0 | Créées par le projet et étiquetées **DONNÉES FICTIVES – démonstration** ; sans valeur réelle |
| Cartes, captures, PDF | Mentions de source à conserver en cas de réutilisation | Chaque document cite ses sources et leurs licences |

La licence de chaque couche web est écrite dans `docs/couches/catalogue.json` et dans la couche elle-même.

## Bibliothèques et polices copiées dans `docs/vendor/`

| Élément | Licence | Texte de licence |
|---|---|---|
| MapLibre GL JS | BSD 3 clauses | `docs/vendor/maplibre-gl/LICENSE.txt` |
| Apache ECharts | Apache 2.0 | `docs/vendor/echarts/LICENSE`, `NOTICE` |
| Nunito Sans, Noto Serif | SIL Open Font License 1.1 | `docs/vendor/polices/LICENSE-*.txt` |

Les versions et les empreintes des fichiers sont dans `docs/vendor/MANIFEST.json`.

## Ce que le dépôt ne contient pas

- Aucun logo ni charte officielle de la Ville de Montreuil ou d'Est Ensemble.
- Aucune capture ni aucun fichier récupéré sur leurs sites : ces références de travail restent hors du dépôt (`references/`
  est exclu par `.gitignore`).
- Aucun mot de passe : la connexion à la base lit le fichier `pgpass` de l'utilisateur (voir `.env.exemple`).
