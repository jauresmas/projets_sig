# Portfolio SIG – Montreuil

**Projet personnel – démonstration.** La Ville de Montreuil et Est Ensemble n'ont ni produit ni validé ce travail. Il
n'utilise que des données ouvertes, citées avec leur licence, et ne reprend aucun logo ni aucune charte officielle.

**Site : <https://jauresmas.github.io/sig-portfolio-M/>**

Ce dépôt montre, sur un territoire réel, le travail d'un·e chargé·e de projets SIG dans un service Aménagement et
mobilités durables :
- collecter des données ouvertes et les organiser dans une base PostGIS ;
- contrôler leur qualité ;
- répondre à des questions concrètes du service ;
- produire des cartes imprimées, des cartes web, un tableau de bord et un récit ;
- écrire les procédures qui permettent à un collègue de reprendre le travail.

Tout est fait avec des logiciels libres. Une fiche relie chaque outil à son équivalent ArcGIS.

**Territoire** : Montreuil (Seine-Saint-Denis, code INSEE 93048) avec une bande de 500 m, Est Ensemble en contexte.
Stockage et calculs en Lambert-93 (EPSG:2154), diffusion web en WGS 84.

[![Portail du portfolio : catalogue des rendus](docs/img/captures/portail.jpg)](https://jauresmas.github.io/sig-portfolio-M/)

## Les rendus

| | |
|---|---|
| [![Carte web « Le vélo à Montreuil »](docs/img/captures/carte-velo.jpg)](https://jauresmas.github.io/sig-portfolio-M/cartes/velo/) | [![Tableau de bord des quartiers](docs/img/captures/tableau-de-bord.jpg)](https://jauresmas.github.io/sig-portfolio-M/tableau-de-bord/) |
| **[Le vélo à Montreuil](https://jauresmas.github.io/sig-portfolio-M/cartes/velo/)** : aménagements cyclables, chaînons manquants, tronçons candidats à aménager, desserte des gares et des écoles, accidents ; recherche d'adresse, mesure, export | **[Tableau de bord des 14 quartiers](https://jauresmas.github.io/sig-portfolio-M/tableau-de-bord/)** : espaces verts, chaleur nocturne, sport, accidents, vélo (réseau et chaînons manquants) ; classement des quartiers, tableau triable, export CSV |
| [![Récit « Montreuil à hauteur de piéton »](docs/img/captures/recit.jpg)](https://jauresmas.github.io/sig-portfolio-M/recit/) | [![Carte imprimée des aménagements cyclables](docs/cartes-imprimees/velo_amenagements_chainons.png)](https://jauresmas.github.io/sig-portfolio-M/cartes-imprimees/velo_amenagements_chainons.pdf) |
| **[Montreuil à hauteur de piéton](https://jauresmas.github.io/sig-portfolio-M/recit/)** : récit cartographique en neuf étapes | **Cartes imprimées A4** (QGIS, finition Inkscape) : 5 cartes, dont les [tronçons cyclables candidats à aménager](https://jauresmas.github.io/sig-portfolio-M/cartes-imprimees/velo_troncons_candidats.pdf), et un [atlas des 14 quartiers](https://jauresmas.github.io/sig-portfolio-M/cartes-imprimees/atlas_quartiers_velo_accidents.pdf) |
| [![Modèle « Zone de desserte à pied » dans le Concepteur de modèles de QGIS](docs/img/captures/concepteur-desserte.png)](https://jauresmas.github.io/sig-portfolio-M/methode/#modele-desserte) | [![Modèle « Préparation d'une couche » dans le Concepteur de modèles de QGIS](docs/img/captures/concepteur-preparation.png)](qgis/) |
| **[Modèle graphique « Zone de desserte à pied »](https://jauresmas.github.io/sig-portfolio-M/methode/#modele-desserte)** (équivalent ModelBuilder + Network Analyst) : 4 étapes, contre-validé avec pgRouting (99,96 % d'accord à règle identique) | **[Modèle graphique « Préparation d'une couche »](qgis/)** (équivalent ModelBuilder) : reprojection, réparation, emprise, doublons, traçabilité ; lancé aussi par `qgis_process` |

Également publiés :
- la carte [Espaces verts et fraîcheur](https://jauresmas.github.io/sig-portfolio-M/cartes/fraicheur/) ;
- un [jeu open data des accidents de piétons et de cyclistes](https://jauresmas.github.io/sig-portfolio-M/opendata/) (CSV, GeoJSON, Table Schema, Data Package, fiche ISO 19139) ;
- les [couches web](https://jauresmas.github.io/sig-portfolio-M/couches/) ;
- le [dictionnaire de données](https://jauresmas.github.io/sig-portfolio-M/donnees/dictionnaire.html) et les [métadonnées ISO 19139](https://jauresmas.github.io/sig-portfolio-M/metadonnees/) ;
- le [rapport qualité](https://jauresmas.github.io/sig-portfolio-M/qualite/rapport_qualite.html) ;
- la page [Méthode](https://jauresmas.github.io/sig-portfolio-M/methode/) : modèle QGIS contre-validé, projet QField de relevé terrain ;
- les [procédures](https://jauresmas.github.io/sig-portfolio-M/procedures/) et le [guide utilisateur](https://jauresmas.github.io/sig-portfolio-M/guide/).

## Cas d'usage

| Cas | Question du service | Méthode |
|---|---|---|
| 1. Voirie | Quels tronçons traiter en priorité ? | Score d'état, de hiérarchie et d'usages, sur un état des chaussées **simulé** |
| 2. Vélo | Où le réseau cyclable est-il coupé ? Où se concentrent les accidents de piétons et de cyclistes ? | Continuité par graphe (pgRouting), zones d'accumulation des accidents 2021-2025 |
| 3. Espaces verts et chaleur | Qui habite à plus de 300 m à pied d'un espace vert public ? | Distance sur le réseau piéton, croisée avec les îlots de chaleur |
| 4. Sport | Les 6-17 ans ont-ils un équipement en accès libre à moins de 500 m ? | Desserte à pied, croisée avec les revenus (Filosofi) |

Chaque chiffre publié est recalculé par un script indépendant : 42 vérifications sur les analyses, 45 sur les chiffres
du récit.

## Chaîne de traitement

| Étape | Dossier | Équivalent ArcGIS |
|---|---|---|
| Collecte de 51 jeux ouverts, avec licence et date | `scripts/01_collecte` | ArcPy, Data Interoperability |
| Base PostgreSQL 15 / PostGIS 3.5 : schémas thématiques, domaines de valeurs, contraintes | `db/`, `scripts/02_etl` | Géodatabase d'entreprise, domaines |
| 25 contrôles qualité, rapport, anomalies localisées | `scripts/03_qualite` | Data Reviewer |
| Analyses SQL et pgRouting, vérification indépendante | `scripts/04_analyses` | Network Analyst, géotraitement |
| Cartes QGIS et atlas, pages web MapLibre GL et ECharts, modèle QGIS, projet QField | `scripts/05_rendus`, `cartes/`, `qgis/`, `qfield/`, `docs/` | ArcGIS Pro, Online, Dashboards, StoryMaps, Field Maps |
| Procédures, gouvernance, guide utilisateur | `procedures/` | – |

```
├── README.md, LICENSE, LICENCES-DONNEES.md, JOURNAL.md
├── requirements.txt, requirements.lock.txt, .env.exemple
├── data/          catalogue des sources (les données téléchargées ne sont pas versionnées)
├── db/            structure de la base (DDL), domaines de valeurs, transformations
├── scripts/       00_references, 01_collecte, 02_etl, 03_qualite, 04_analyses, 05_rendus
├── qgis/          modèles graphiques (.model3)
├── qfield/        projet de relevé terrain (DONNÉES FICTIVES – démonstration)
├── cartes/        projet QGIS des cartes imprimées, modèles de mise en page, styles
├── procedures/    mise à jour, contrôle qualité, gouvernance, équivalences ArcGIS
└── docs/          site publié par GitHub Pages
```

## Reproduire

Prérequis :
- PostgreSQL 15 avec PostGIS 3.5 et pgRouting 3.6 ;
- Python 3.12 ;
- QGIS 3.34 LTR ;
- Inkscape 1.4 ;
- Google Chrome (captures et tests des pages).

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
copy .env.exemple .env      # connexion à PostgreSQL, sans mot de passe
```

Le mot de passe de la base n'est jamais dans le dépôt : libpq le lit dans `%APPDATA%\postgresql\pgpass.conf` (Windows)
ou `~/.pgpass`.

```powershell
.venv\Scripts\python.exe scripts\01_collecte\00_emprise.py
.venv\Scripts\python.exe scripts\01_collecte\collecter.py           # environ 4 Go téléchargés dans data/raw/
.venv\Scripts\python.exe scripts\02_etl\etl.py --reinitialiser      # base, qualité, analyses, documentation
```

Les rendus se régénèrent dans l'ordre indiqué par `scripts/05_rendus/README.md`. `scripts/05_rendus/11_tester_portail.py`
teste ensuite tout le site : liens, pages en bureau et en mobile, catalogue, dates citées.

Les données en ligne changent : une collecte faite plus tard donnera des chiffres un peu différents. La procédure
`procedures/01_mise_a_jour_couche.md` explique comment mesurer et expliquer ces écarts.

## Données fictives

Aucune donnée ouverte ne décrit l'état des chaussées de Montreuil. Le cas d'usage voirie et le projet QField utilisent
donc un état **simulé**, reproductible (graine 93048). Il est étiqueté **DONNÉES FICTIVES – démonstration** dans le
nom des fichiers et des tables (`_fictif`), dans les légendes et dans les pages. Il n'entre ni dans le jeu open data ni
dans les exports CSV.

## Licences

- Code : licence MIT (`LICENSE`).
- Données : licence de chaque producteur (Licence Ouverte 2.0 ou ODbL 1.0), détaillée dans `LICENCES-DONNEES.md` et
  `data/catalogue_sources.csv`.

## Pour aller plus loin

- `JOURNAL.md` : décisions, sources, problèmes rencontrés et limites, phase par phase.
- `procedures/04_equivalences_arcgis.md` : correspondance avec ArcGIS Pro, Online, Dashboards et ArcPy.
- `db/README.md` et `scripts/*/README.md` : détails techniques.
