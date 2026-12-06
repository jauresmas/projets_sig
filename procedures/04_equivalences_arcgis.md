# Fiche 04 – Équivalences ArcGIS ↔ open source

*Projet personnel – démonstration. Version 1.0 du 01/12/2026.*

La Ville travaille sous ArcGIS, à travers le SIG mutualisé d'Est Ensemble. J'ai utilisé ArcGIS Pro, ArcGIS Online,
ArcGIS Dashboards et ArcPy. Ce portfolio est fait entièrement en open source. Cette fiche donne, pour chaque outil
ArcGIS, son équivalent, l'endroit où il est utilisé dans ce dépôt, et l'écart réel entre les deux.

Versions utilisées : QGIS 3.34 LTR, PostgreSQL 15, PostGIS 3.5, pgRouting 3.6, Python 3.12, MapLibre GL JS 5.24,
ECharts 5.6, Inkscape 1.4.

## 1. Les outils que j'ai pratiqués

| ArcGIS | Open source | Dans ce dépôt | Écart à connaître |
|---|---|---|---|
| **ArcGIS Pro** : cartographie, géotraitement | QGIS 3.34 LTR | `cartes/montreuil_cartes.qgz`, `qgis/` | Même logique de projet, de couches et de boîte à outils. Les styles ArcGIS (`.lyrx`) ne s'ouvrent pas dans QGIS sans extension tierce : on refait le style |
| Mise en page, série de cartes | Mise en page et atlas QGIS | `cartes/modeles/*.qpt`, atlas des 14 quartiers | Équivalent direct |
| Reprise des cartes sous Illustrator | Inkscape, en ligne de commande | `scripts/05_rendus/04_finition.py` | Scriptée : la finition se rejoue à chaque mise à jour, sans retouche manuelle |
| ModelBuilder | Modeleur graphique de QGIS | `qgis/modeles/*.model3`, lancés par `qgis_process` | Équivalent direct. Un modèle s'exporte aussi en script Python |
| Expressions Arcade | Expressions QGIS ; JavaScript sur le web | `cartes/styles/*.qml` (étiquettes), valeurs par défaut du formulaire QField ; `docs/assets/*.js` | Deux langages au lieu d'un seul pour le bureau et le web |
| **ArcGIS Online** : carte web, Experience Builder | MapLibre GL JS, page HTML statique | `docs/cartes/velo/`, `docs/cartes/fraicheur/` | Rien à configurer, mais tout est codé : un changement passe par le code, pas par une interface |
| Couches hébergées | Fichiers GeoJSON et CSV en EPSG:4326, servis par GitHub Pages | `docs/couches/`, `docs/opendata/` | Pas de serveur : ni requête en direct, ni saisie en ligne ; une mise à jour est une republication |
| Fonds de carte et géocodeur Esri | Géoplateforme de l'IGN : Plan IGN, photographies aériennes, autocomplétion d'adresse (BAN) | `docs/assets/carte-web.js` | Gratuit et sans crédits ; données françaises de référence |
| StoryMaps | Récit HTML avec carte qui suit la lecture | `docs/recit/` | Mise en forme libre, mais rédaction dans le code |
| ArcGIS Hub, open data | Portail statique avec catalogue filtrable ; jeu open data (Data Package, Table Schema, fiche ISO) | `docs/index.html`, `docs/opendata/` | Pas de moissonnage automatique. Publication possible sur data.gouv.fr |
| Groupes et partage | Rôles PostgreSQL pour la base ; site Pages public | `db/ddl/08_opendata_droits.sql` | Pages ne sait pas restreindre l'accès : un contenu interne demande un autre hébergement |
| **ArcGIS Dashboards** | Page HTML et ECharts | `docs/tableau-de-bord/` | Dashboards se configure sans code et lit les couches en direct ; ici, les chiffres sont recalculés par la chaîne, puis exportés en JSON. En contrepartie, chaque chiffre est vérifié (55 contrôles) et la page fonctionne sans licence |
| **ArcPy** | PyQGIS pour les projets et les mises en page ; GeoPandas, pyogrio, psycopg pour les données | `scripts/05_rendus/03_cartes_qgis.py`, `scripts/01_collecte`, `scripts/02_etl` | `arcpy.mp` ↔ `QgsLayout` ; curseurs ArcPy ↔ GeoDataFrame ou SQL. Le traitement lourd est fait en SQL dans PostGIS |

## 2. Gestion de la donnée

| ArcGIS | Open source | Dans ce dépôt | Écart à connaître |
|---|---|---|---|
| Géodatabase d'entreprise | PostgreSQL 15 et PostGIS 3.5 | `db/ddl/`, base `sig_M` | Pas de versionnement des données en base. L'historique est tenu par Git (fichiers publiés) et par la photo avant mise à jour |
| Domaines de valeurs codées | Tables `dom_*` et clés étrangères | `db/domaines/*.csv` (72 domaines, 725 valeurs) | Même effet : la base refuse une valeur hors liste. Les domaines « plage » sont des contraintes CHECK |
| Règles attributaires | Contraintes CHECK (géométrie valide, non vide, valeurs bornées) | `db/ddl/*.sql` | Contrôle à l'écriture ; pas de règle de calcul automatique en place (possible par déclencheur) |
| Topologie de géodatabase | Contrôles SQL PostGIS (familles TOP et GEO) | `scripts/03_qualite/controles.py` | Détection et carte des anomalies, mais pas d'inspecteur d'erreurs intégré. QGIS a un vérificateur de topologie |
| Data Reviewer | 25 contrôles SQL, sévérités, seuils, rapport HTML, anomalies localisées | procédure 02, `docs/qualite/rapport_qualite.html` | Même démarche ; les contrôles s'écrivent en SQL |
| Network Analyst | pgRouting (`pgr_drivingDistance`, `pgr_dijkstra`) ; zone de desserte de QGIS | `scripts/04_analyses/04_velo.sql`, `05_espaces_verts.sql`, `06_sport.sql` ; modèle `zone_desserte_a_pied` | Pas de jeu de données réseau géré : le graphe (arcs, nœuds) est reconstruit par script |
| Éditeur de métadonnées | Fiches ISO 19115 / 19139 générées depuis la base | `scripts/02_etl/metadonnees.py`, `docs/metadonnees/` | Générées, donc jamais en retard sur la base |
| Data Interoperability, outils de conversion | GDAL / OGR (par pyogrio), requêtes HTTP en Python | `scripts/01_collecte/` | Lecture directe des services WFS, ArcGIS REST, Opendatasoft et Overpass |
| **Field Maps, Survey123** | QField (formulaire de QGIS, hors ligne) | `qfield/releve_voirie_DONNEES_FICTIVES/`, `qfield/inventaire_stationnement_velo/` | Projet préparé et vérifié, pas testé sur le terrain. Synchronisation par QFieldCloud ou par câble (extension QFieldSync) |

## 3. Passer de l'un à l'autre

Le travail fait ici reste utilisable dans l'environnement ArcGIS de la Ville :

- **ArcGIS Pro** se connecte à une base PostgreSQL / PostGIS et lit ses tables spatiales. Il ouvre aussi les GeoPackage
  du dépôt (`qfield/`, `data/interim/`). Les droits d'édition dans la base restent à voir avec l'administrateur SIG.
- **ArcGIS Online** ajoute une couche à partir d'une URL GeoJSON ou CSV, et d'un service WMTS. Les couches publiées
  dans `docs/couches/`, le jeu open data et les fonds de la Géoplateforme peuvent donc entrer dans une carte ArcGIS.
- **QGIS** lit les géodatabases fichier (`.gdb`) avec GDAL et lit les services ArcGIS REST. La collecte de ce projet
  lit d'ailleurs des services ArcGIS publics (APUR, L'Institut Paris Region).
- Ne passent pas d'un monde à l'autre : les styles, les règles attributaires, les topologies, les versions de
  géodatabase et les tableaux de bord. Ils sont à refaire.

## 4. Ce que l'open source fait moins bien ici

- **Autonomie des non-développeurs.** Un agent formé crée un tableau de bord Dashboards sans écrire de code. Ici, il
  faut modifier le code.
- **Partage et droits intégrés.** ArcGIS Online gère dans un seul outil les groupes, les comptes, les couches privées et
  la saisie en ligne. Ici, ces fonctions sont réparties entre PostgreSQL, Git et l'hébergeur.
- **Terrain à grande échelle.** Field Maps et Survey123 gèrent la synchronisation, les comptes et le suivi des
  équipes. QField le fait aussi avec QFieldCloud, mais ce n'est pas l'outil en place.
- **Support éditeur.** Esri a un support contractuel. Ici, on s'appuie sur la documentation et la communauté, ou sur
  un prestataire.

## 5. Ma position pour le poste

Je travaillerais avec les outils de la Ville et d'Est Ensemble : ArcGIS Pro, ArcGIS Online, Dashboards, et Illustrator
pour la finition. Ce portfolio montre la méthode, qui ne dépend pas du logiciel :

- une chaîne de traitement scriptée et rejouable ;
- des contrôles qualité écrits ;
- des chiffres vérifiés ;
- des procédures qu'un collègue peut suivre.

Avec ArcPy et ModelBuilder, la même chaîne s'écrit comme ici. Les outils libres restent utiles en complément, sans
coût de licence : PostGIS pour les traitements lourds, QGIS sur un poste sans licence ArcGIS, GDAL pour les
conversions.
