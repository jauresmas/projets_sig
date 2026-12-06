# JOURNAL — Portfolio SIG Montreuil (projet personnel – démonstration)

Journal des décisions, des sources et des limites, tenu phase par phase.

---

## Phase 0 — Inventaire de l'environnement (30/11/2026)

### Dossier de travail
- Le Bureau Windows est redirigé vers un dossier du disque D:. C'est la valeur de la clé de registre *User Shell Folders* et de `[Environment]::GetFolderPath('Desktop')`.
- Le dossier `Desktop` du profil, sur C:, existe mais ne s'affiche pas sur le Bureau. `OneDrive\Desktop` n'existe pas.
- **Décision** : le projet vit dans `Montreuil_SIG_Portfolio`, sur le Bureau (disque D:), un dossier neuf qui ne réutilise aucun projet existant.
- ⚠️ Il ne reste que **2,8 Go libres sur C:** (586 Go sur D:). Les données, la base de travail, l'environnement Python et les caches restent donc sur D:.

### Tableau d'inventaire

| Outil | État | Version / détail | Action |
|---|---|---|---|
| QGIS | ✅ disponible | 3.34.12 LTR « Prizren », Qt 5.15, Python 3.12.7 | — |
| ↳ Modeleur graphique | ✅ | provider `model` actif, `qgis_process` en ligne de commande | — |
| ↳ Atlas / export SVG | ✅ | `QgsLayoutAtlas`, `QgsLayoutExporter.exportToSvg` | — |
| ↳ Extensions utiles actives | ✅ | QuickOSM, QNEAT3 (réseau), ORS Tools, QFieldSync, Lizmap, Topology Checker, DB Manager, QuickMapServices, MetaSearch, BD TOPO Extractor, Mask | — |
| ↳ qgis2web | ⚠️ installée, inactive | | À activer seulement si utile |
| ↳ MCP QGIS | ✅ | pilotage de QGIS depuis Claude | — |
| PostgreSQL | ✅ disponible | 15.10, service actif sur localhost:5432, connexion par `pgpass.conf` | `psql` absent du PATH : chemin complet `C:\Program Files\PostgreSQL\15\bin` |
| PostGIS | ✅ disponible | 3.5.0 (+ raster, topology, sfcgal) | Extension à créer dans `sig_montreuil` |
| pgRouting | ✅ disponible | 3.6.3 | Utile pour l'accessibilité sur réseau (300 m) |
| pg_trgm / unaccent | ✅ | 1.6 / 1.1 | Pour le rapprochement des adresses BAN |
| pgAdmin 4 | ✅ | livré avec PostgreSQL 15 | — |
| GDAL/OGR | ✅ via QGIS | 3.9.3, PROJ 9.5 | Absent du PATH : passer par `OSGeo4W` ou par `o4w_env.bat` |
| Python QGIS | ✅ | 3.12.7 : geopandas 1.0, shapely 2.0.6, pandas 2.2, psycopg2, plotly 5.20, matplotlib, networkx, owslib, rasterio, jinja2, Pillow | Pas d'osmnx, python-pptx, mapclassify ni contextily |
| Python 3.10 (Microsoft Store) | ✅ | geopandas 1.1.2, osmnx 1.9.1, mapclassify, folium, psycopg2, Pillow, lxml, playwright | Pas de plotly, python-pptx ni psycopg 3. Version du Store, peu reproductible |
| Python 3.12 (python.org) | ⚠️ quasi vide | fiona, sqlalchemy, openpyxl seulement | Base idéale pour un `.venv` de projet |
| Playwright | ⚠️ module seul | aucun navigateur téléchargé | On peut utiliser le Chrome installé (`channel="chrome"`), sans téléchargement |
| R | ❌ manquant | — | Optionnel |
| Inkscape | ✅ disponible | 1.4.4 (absent du PATH : `C:\Program Files\Inkscape\bin`) | — |
| Git | ✅ disponible | 2.47.1, identité globale configurée | — |
| GitHub CLI (`gh`) | ❌ manquant | — | Optionnel (création du dépôt et de Pages) |
| Node.js / npm | ✅ disponible | 22.13.1 / 10.9.2 | — |
| Outils de dashboard | ⚠️ | Pas de Power BI Desktop. Docker 29.9 installé, démon arrêté | Dashboard statique MapLibre + ECharts, sans serveur |
| PowerPoint | ✅ | Office 16 | — |
| LibreOffice | ✅ | 24.2.4 | Conversions MD/DOCX → PDF |
| Pandoc / Quarto | ❌ manquants | — | Non nécessaires |
| Navigateurs | ✅ | Chrome 158, Edge 158, navigateur intégré de Claude | Pour la Phase 1 (Experience Builder) |
| Polices | ⚠️ | Open Sans, Noto Sans, Arial, Segoe UI et Calibri présentes. **Avenir Next (police Esri) absente** | Choisir un équivalent libre en Phase 1 |

### Points d'attention
- Les connexions PostgreSQL déjà enregistrées dans QGIS (sig_ccst, sig_chantier…) appartiennent à d'autres projets : on n'y touche pas.
- Les modèles graphiques présents dans le profil QGIS appartiennent aussi à d'autres projets. Les modèles de ce portfolio seront versionnés dans `qgis/`.

### Validation
- 30/11/2026 : l'utilisateur valide **le `.venv` seul**, sans R ni GitHub CLI, et le passage à la Phase 1.

---

## Phase 1 — Rendus de référence et choix des gabarits (30/11/2026)

### Environnement
- `.venv` en Python 3.12 (python.org), avec `requirements.txt` (bornes minimales) et `requirements.lock.txt` (versions figées). Le cache pip et les fichiers temporaires vont dans `.cache/`, exclu du dépôt, car `C:` n'a que 2,8 Go libres.
- Les captures passent par Playwright piloté sur le **Chrome installé** (`channel="chrome"`), sans téléchargement de navigateur.

### Sources consultées (toutes publiques, sans authentification)
| Source | Ce qui a été récupéré |
|---|---|
| Portail du SIG mutualisé `sigterritorial.est-ensemble.fr/portal` (API REST, `q=orgid:…`) | 707 éléments publics recensés ; 70 configurations JSON (37 Web Maps, 2 Dashboards, 3 StoryMaps, 13 Experiences, 14 applications Web AppBuilder, dont 3 de la Ville) ; 39 miniatures ; renderers des services |
| Pages du portail et applications | 21 captures d'écran (14 d'Est Ensemble, 7 de la Ville ou de Montreuil Data) |
| Cartes PDF | 6 d'Est Ensemble (cartes « portail_cartepdf ») ; 3 de la Ville (Aménagements cyclables 2022, Plan Vélo 2023-2026, plan de stationnement 2024) |
| Montreuil Data (Huwise / Opendatasoft, API Explore v2.1) | Catalogue de 157 jeux : licence, producteur, nombre d'objets, date de mise à jour |

Tout est rangé dans `references/`, exclu du dépôt et du PowerPoint.

### Scripts versionnés (`scripts/00_references/`)
- `extraire_symbologie_arcgis.py` : configurations des éléments publics et symbologie aplatie (1 040 lignes, 186 signatures distinctes).
- `capturer_pages.py` : captures pilotées par `references/captures_cibles.csv`.
- `couleurs_pdf_vectoriel.py` : couleurs des PDF vectoriels. Il n'a rien trouvé, car les PDF de référence sont rastérisés.
- `echantillonner_couleurs.py` : couleur médiane des pastilles de légende sur les rendus PNG.
- `planche_gabarits.py` : planche de contrôle `references/gabarits_planche.png`.

### Livrables
- `references/benchmark.csv` : 30 rendus avec titre, URL, producteur, type, thème, date, accès, points forts et éléments à reproduire. Encodage UTF-8 avec BOM pour Excel.
- `references/charte_extraite.md` : palettes HEX exactes, polices et équivalents libres, structure des en-têtes et panneaux, pop-ups, légendes, fonds de plan et équivalents ouverts, symbologie par thème.
- `references/gabarits.md` : un gabarit par type, avec grille mesurée, composants et notre transposition.

### Décisions
| Type | Gabarit retenu | Variante |
|---|---|---|
| Carte imprimée | Ville, DEPM/SAMD « Aménagements cyclables 2022 » (A4 paysage, QGIS) | Est Ensemble « Les équipements 2026 » (échelle intercommunale) |
| Carte web | Ville, « Plan canicule (appli) » (Web AppBuilder Foldable, bandeau thématique) | Est Ensemble « Lieux de rafraîchissement » (Experience Builder, grand public) |
| Tableau de bord | Est Ensemble « Évolution de l'occupation du sol 1982-2021 » (thème sombre) | Est Ensemble « Chiffres clés 2024 » (thème clair) |
| Récit | Est Ensemble, StoryMap « Eau dans la ville » | — |
| Portail | Est Ensemble, « Observatoire du territoire », page Applications | — |

Choix transverses :
- La symbologie thématique est reprise à l'identique.
- L'accent d'interface est **voisin** du rouge d'Est Ensemble (`#B3123C` au lieu de `#D0043C`), pour respecter la règle « jamais une charte officielle à l'identique ».
- Aucun logo n'est repris.
- Avenir Next est remplacée par Nunito Sans (web) ou Noto Sans (QGIS), et Arial est conservée pour les cartes de la Ville.
- Les fonds Esri sont remplacés par Plan IGN v2 et BD ORTHO (Géoplateforme, Licence Ouverte).

### Constats utiles pour la suite
- **La carte cyclable 2022 du SAMD est faite sous QGIS** : son pied de page montre le chemin d'un projet `.qgs`. Un modèle de mise en page `.qpt` est donc directement réutilisable par le service.
- La Ville monte en 2026 un inventaire patrimonial de la voirie sur le SIG mutualisé : couches de panneaux M12, ralentisseurs, feux sonores, entrées de ville, et l'application « Signalisation vélo » du 24/11/2026.
- Est Ensemble a déjà calculé une offre d'espaces verts par habitant sur une grille de 500 m. Un cas d'usage « espaces verts » doit donc apporter autre chose, par exemple un temps d'accès par le réseau piéton à l'échelle de Montreuil.
- Les pop-ups des applications de la Ville affichent des noms de champs bruts : c'est une amélioration facile à démontrer.
- La base de la Ville suit la convention `bddmontreuil.mon_<thème>.<table>`, à reprendre pour nommer nos schémas en Phase 3.

### Problèmes rencontrés et limites
| Problème | Traitement |
|---|---|
| Application « Signalisation vélo » et services de voirie de la Ville (ralentisseurs, feux sonores, panneaux M12, entrées de ville) en accès restreint | Aucune tentative de connexion ni de contournement. Seuls la configuration publique et le nom des couches ont été relevés. |
| PDF de référence rastérisés (aucune couleur vectorielle) | Couleurs prélevées sur les pastilles de légende, à ±2 ou 3 unités RVB près. C'est signalé dans la charte. |
| Données de Montreuil Data souvent anciennes (aménagements cyclables 2019, contre la carte SAMD de 2022) | À signaler en Phase 2 : millésime affiché sur chaque rendu, et recherche d'une source plus récente (OSM, BD TOPO) avec sa licence. |
| Lien du PDF Vélib introuvable (erreur 404) | Non récupéré, pas de substitut. |
| Avenir Next absente du poste | Équivalent libre choisi (Nunito Sans). Le téléchargement des fichiers de police sera demandé en Phase 5. |
| URL du style « gris » de Plan IGN v2 | À vérifier en Phase 2, avant tout usage. |
| Incidents techniques | La recherche `q=*` du portail renvoie 0 résultat ; on passe par `orgid:`. Les URL de services accentuées sont encodées. La console PowerShell affiche mal l'UTF-8 : les sorties sont écrites dans des fichiers. |

### Validation
- 30/11/2026 : l'utilisateur valide les 5 gabarits et l'accent voisin `#B3123C`.
- Correction faite en début de Phase 2 : le cahier des charges impose un **nord** sur chaque rendu. Le gabarit SAMD n'en a pas ; on ajoute donc une petite flèche discrète (`gabarits.md` est à jour).

---

## Phase 2 — Collecte des données ouvertes (30/11/2026)

### Démarche
1. **Priorité aux données de leurs rendus.** On vérifie d'abord les 106 services publics du SIG mutualisé d'Est Ensemble. Résultat : ils sont **consultables mais sans licence**, car `licenseInfo` et `accessInformation` sont vides partout. Il n'y a pas non plus de portail open data d'Est Ensemble : ni `data.est-ensemble.fr` ni `opendata.est-ensemble.fr` n'existent, et un seul jeu non géographique figure sur data.gouv.fr. Ces services ne sont donc **pas collectés**. Les mêmes thèmes sont pris chez des producteurs qui publient sous licence ; le détail est dans `data/sources_non_retenues.csv`.
2. **Chaque source de la liste du cahier des charges a été testée en direct** avant d'écrire le code : URL, réponse HTTP, licence affichée par le portail et taille des fichiers.
3. **Tout est scripté** dans `scripts/01_collecte/`. `sources.py` déclare chaque jeu une seule fois, avec sa licence vérifiée. `collecter.py` télécharge, reprojette en Lambert-93, sélectionne les objets qui intersectent la zone, contrôle, puis écrit le catalogue.

### Emprises (`00_emprise.py`, d'après ADMIN EXPRESS COG)
- Montreuil fait **891 ha** ; l'emprise avec le tampon de 500 m fait **1 726 ha**. Elle touche 10 communes ou arrondissements : Paris 12e et 20e, Bagnolet, Montreuil, Noisy-le-Sec, Romainville, Rosny-sous-Bois, Fontenay-sous-Bois, Saint-Mandé et Vincennes.
- Est Ensemble fait **3 919 ha**, exactement le chiffre clé affiché par leur tableau de bord MOS : c'est un bon contrôle croisé. Le contexte « Est Ensemble + 500 m » touche 23 communes ou arrondissements.

### Résultat : 51 jeux dans `data/catalogue_sources.csv`
| Thème | Jeux (nombre d'objets dans la zone) |
|---|---|
| Référentiels | Communes (23), IRIS GE (303), QPV 2024 (30), quartiers de Montreuil (14), parcelles (27 563), bâtiments du cadastre (42 727), BAN (27 546 adresses), bâtiments BD TOPO (41 377), orthophotographie et Plan IGN (flux, non téléchargés) |
| Voirie | Tronçons de route BD TOPO (6 444), voies ferrées (56), tronçons APUR (3 853), trottoirs APUR (6 553), tronçons de Montreuil (1 695), passages piétons (1 512), places PMR (266), stationnement payant (878), arbres de voirie (505), voies OSM (14 487), réseau piéton OSM routable (20 370 arcs), mobilier OSM (1 214) |
| Mobilités | Geovelo / base nationale des aménagements cyclables (1 189), CD93 (58), réseau VIF (9), aménagements vélo de Montreuil en 2019 (478), arceaux (306), Vélobox (38), stationnement vélo OSM (642), Vélib' (52), arrêts IDFM (356), gares (12), tracés ferrés (21), BAAC 2021-2025 (1 772 accidents), IRVE (232 points de recharge), annuaire de l'éducation (175) |
| Espaces verts et chaleur | Espaces verts publics de l'Institut Paris Region (206), îlots de chaleur et zones climatiques locales (1 248), MOS 2021-2025 en 79 postes (4 138), végétation BD TOPO (589), parcs OSM (258), arbres OSM (2 933), aires de jeux (77), « Montreuil est notre jardin » (527) |
| Équipements, socio, risques | Data ES (937 équipements), BPE 2025 (26 038), centres de santé (9), recensement 2023 par IRIS (585 IRIS), Filosofi 2019 au carreau de 200 m (1 298), Géorisques : cavités (0), mouvements de terrain (2), risques GASPAR (8) |

Licences : **40 jeux sous Licence Ouverte 2.0**, 1 sous Licence Ouverte de l'Institut Paris Region, **10 sous ODbL** (7 OSM, Geovelo, APUR ×2, Vélib').

### Contrôles croisés (recalculés)
| Contrôle | Résultat |
|---|---|
| Population 2023 de Montreuil (somme des 41 IRIS) | 111 934 habitants ; les 41 codes IRIS ont tous leur contour IRIS GE |
| Filosofi 2019 (carreaux centrés sur Montreuil) | 109 597 habitants et 45 518 ménages, cohérent avec le recensement |
| Surface des 14 quartiers de Montreuil Data | 892 ha, pour 891 ha de commune |
| IRVE nationale filtrée sur Montreuil | **118 points de recharge**, exactement le jeu communal de Montreuil Data (17 stations) |
| BAAC à Montreuil | 176, 165, 137, 107 et 120 accidents de 2021 à 2025, soit 705 au total, dont 111 avec un vélo, 191 avec un piéton et 4 tués |
| Linéaire cyclable | Jeu de la Ville de 2019 : 63,5 km. Geovelo 11/2026 : 75,1 km de tronçons aménagés |
| Reproductibilité | Une relance complète donne les mêmes effectifs pour les 51 sources (environ 5 minutes avec les caches) |
| Contrôle visuel | Deux rendus QGIS hors projet (`.cache/controle_phase2_couches*.png`) : superposition correcte, rien hors emprise |

### Problèmes rencontrés et traitement
| Problème | Traitement |
|---|---|
| Services d'Est Ensemble sans licence | Non collectés. Sources alternatives sous licence ; justification dans `sources_non_retenues.csv`. |
| Overpass saturé (HTTP 502) au premier essai | Relances avec délai croissant et bascule sur deux miroirs, plus un cache osmnx. La collecte OSM est passée au second lancement. |
| Recensement 2023 : nouveau format INSEE (feuille `IRIS_2023`, en-têtes en clair, plus de colonne COM) | Lecteur adapté ; le code commune est déduit du code IRIS. |
| Filosofi : le zip INSEE contient une archive **.7z** avec 3 GeoPackage (métropole, Martinique, Réunion) | Extraction avec **7-Zip, déjà installé** (`C:\Program Files\7-Zip`, rien d'installé). Le fichier `_met` est choisi explicitement. |
| BAAC : noms de fichiers variables selon les années (`carcteristiques-2022`, `Caract_2025`, `Accident_Id` / `Num_Acc`) | Fichiers résolus via l'API data.gouv.fr, par identifiant stable du jeu et motif de titre. Indicateurs vélo et piéton typés en 0/1. |
| Cavités : 0 objet dans BDCavité, alors que GASPAR déclare un risque d'« anciennes carrières souterraines » | Limite documentée dans le catalogue : les carrières de gypse ne figurent pas dans BDCavité. Pas d'alternative ouverte localisée trouvée. |
| MOS 2021 en 11 postes : fiche vide sur data.iledefrance.fr | MOS 2021-2025 en 79 postes, pris directement sur le service de l'Institut. |

### Limites et points de vigilance (pour la Phase 3)
- **ODbL** (OSM, Geovelo, APUR, Vélib') : la mention « © les contributeurs d'OpenStreetMap » est obligatoire sur les rendus. Une base dérivée qui mélange des données ODbL et diffusée en open data (cas 5) devra rester sous ODbL.
- **Montreuil Data est souvent ancien** (2019-2021) : quartiers, arbres, arceaux, aménagements vélo. Le millésime de chaque jeu est affiché dans le catalogue et devra figurer sur les rendus.
- **Qualité à traiter en Phase 3** :
  - 317 des 505 arbres de voirie partagent un point avec un autre (localisation probable à l'adresse) ;
  - 179 doublons parmi les tronçons de l'APUR ;
  - 7 polygones MOS invalides ;
  - doublons attendus et documentés dans Data ES, l'annuaire de l'éducation et la BAAC.
- **Volume** : `data/raw/` pèse 3,8 Go, dont la BPE et Filosofi nationaux décompressés. Rien n'est versionné, tout se régénère par script. `data/interim/collecte/` pèse 112 Mo.
- **Outil externe** : 7-Zip, uniquement pour Filosofi. À signaler dans le README du dépôt.

### En attente
Validation de l'utilisateur avant la Phase 3 (base PostGIS `sig_montreuil`, modèle et qualité).

---

## Phase 3 — Base PostGIS, modèle, qualité et chaîne ETL (30/11/2026)

### Démarche
Phase 3 lancée sur la validation « Oui, Phase 3 ».

**Principe de la chaîne** : tout passe par une seule commande, sans manipulation manuelle :
```powershell
.venv\Scripts\python.exe scripts\02_etl\etl.py --reinitialiser
```
Elle enchaîne `base → domaines → transit → transformation → qualite → documentation`. Un run complet prend **168 s** et repart de zéro.

**Isolement des autres projets** :
- seule la base `sig_montreuil` est créée ou modifiée ; les autres bases PostgreSQL de la machine ne sont pas touchées ;
- les scripts QGIS tournent dans un profil temporaire : aucune connexion ni aucun modèle n'est ajouté au profil de l'utilisateur ;
- aucun mot de passe : libpq lit le fichier `pgpass` de l'utilisateur, et les scripts refusent un `.env` qui contiendrait une variable `*PASSWORD*`.

### Modèle (`db/ddl`, `db/README.md`)
- **Schémas** : 9 au total, à savoir `transit` plus les 8 schémas demandés.
- **Volume** : 49 tables métier, 72 domaines (725 valeurs), 1 016 colonnes, toutes commentées.
- **Clés et index** : 36 index GiST et 165 clés étrangères.
- **Contraintes** : 97 contraintes CHECK nommées `_ck` (règles métier et géométrie). Les tables `dom_*` portent en plus 72 CHECK de format de couleur, au nom par défaut `_check`.
- **Domaines** : équivalent des domaines de valeurs codées Esri. Chaque domaine est une table `dom_*` (code, libellé, description, ordre, couleur, actif) créée par `ref.creer_domaine`. Les plages de valeurs (domaines « range ») sont des CHECK.
- **Géométries** : typées et en EPSG:2154, `NOT NULL`, avec des CHECK `ST_IsValid` et `NOT ST_IsEmpty`.
- **Réseaux routables pour pgRouting** :
  - BD TOPO : 6 444 tronçons, 4 557 nœuds ;
  - réseau piéton OSM : 10 185 arcs non orientés, 7 230 nœuds.
- **Rôles** : `sig_montreuil_lecture` et `sig_montreuil_edition`, en NOLOGIN.
- **Tables fictives** : `voirie.releve_etat_fictif` et `voirie.intervention_fictif`. Elles sont créées vides et seront remplies en Phase 4, avec le suffixe `_fictif` et des colonnes `donnee_fictive` / `mention` obligatoires.

### Chaîne ETL (`scripts/02_etl`, `db/etl`)
**Transit** : 59 couches, 273 811 lignes, copiées brutes par `COPY`.

**Transformation** : 8 fichiers SQL versionnés, une transaction par fichier, 155 830 lignes dans les schémas thématiques.

**Corrections tracées dans `qualite.journal_etl`** (statut AVERTISSEMENT, messages « ATTENTION ») :

| Donnée | Correction |
|---|---|
| BAN | 1 doublon d'identifiant écarté |
| Ville (stationnement payant, arbres, aire de jeux) | 1 tronçon de stationnement payant, 25 enregistrements d'arbres (61 arbres) et 1 aire de jeux sans géométrie, écartés |
| IRVE | 5 doublons de point de charge ; la mise à jour la plus récente est gardée |
| Espaces verts IPR | Années d'ouverture conventionnelles (9999, 1111) passées à NULL |
| Trottoirs APUR | 608 segments de largeur 0 signalés |
| Tronçons de voie de la Ville | Le nom de voie est pris sur le tronçon BD TOPO nommé le plus proche dans un rayon de 5 m : 1 531 trouvés sur 1 695 |

**Modèle graphique QGIS** (`qgis/modeles/preparation_couche.model3`, équivalent ModelBuilder) : six étapes, de la reprojection à l'horodatage.
- Le `.model3` et son schéma (`docs/img/modele_preparation_couche.*`) sont générés par script.
- L'exécution passe par `qgis_process`, appelé depuis Python, avec une sortie GeoPackage ou PostGIS.

### Contrôle qualité (`scripts/03_qualite`, `docs/qualite/rapport_qualite.html`)
**Catalogue** : 25 contrôles en 5 familles.

| Famille | Objet | Nombre |
|---|---|---:|
| GEO | Géométrie | 4 |
| DBL | Doublons | 3 |
| TOP | Topologie | 6 |
| CPL | Complétude | 5 |
| COH | Cohérence, dont BAN / BD TOPO | 7 |

**Méthode** : chaque contrôle porte une sévérité (BLOQUANT, MAJEUR, MINEUR, INFO) et un seuil. Les anomalies sont localisées dans `qualite.anomalie`.

**Rapport HTML autonome** :
- carte SVG avec nord, échelle, source, date et licence ;
- export `anomalies.csv`.

**Exécution n° 1** (base reconstruite) : **14 conformes, 6 alertes, 1 échec, 4 informations** ; 3 273 anomalies, dont 3 148 cartographiées dans l'emprise.

| Contrôle | Statut | Résultat | Lecture |
|---|---|---|---|
| COH_03 Stationnement payant : tronçon BD TOPO introuvable | ÉCHEC (MAJEUR) | 46 / 877 (5,25 %) | Les `cleabs` du jeu de la Ville (2021) n'existent plus dans la BD TOPO actuelle. Ce sont les identifiants IGN qui ont évolué, pas une erreur de chargement ; un rapprochement géométrique est à prévoir. |
| CPL_04 Arbres : essence non renseignée | ALERTE | 1 593 / 3 413 | Surtout des arbres OSM |
| CPL_01 Tronçons Ville sans nom | ALERTE | 164 / 1 695 | Pas de tronçon BD TOPO nommé à moins de 5 m |
| COH_06 Données Ville hors quartiers | ALERTE | 112 / 4 379 | Objets en limite de commune |
| COH_07 Passages piétons : valeurs hors domaine | ALERTE | 71 / 1 512 | Saisies hors nomenclature, gardées en transit |
| TOP_04 Extrémités non raccordées (< 1 m) | ALERTE | 15 / 526 | |
| TOP_05 Recouvrements entre quartiers | ALERTE | 6 / 25 | Le découpage 2019 de la Ville n'est pas topologique |

**Cohérence BAN / BD TOPO** :
- COH_01 : 261 adresses sur 14 183 sans tronçon de la même voie à moins de 50 m (1,84 %) ;
- COH_02 : 4 libellés divergents sur 430 voies.

### Documentation générée (étape `documentation`)
- **Dictionnaire de données** : `docs/donnees/dictionnaire.html`, plus `dictionnaire_colonnes.csv` et `domaines.csv`. Le contenu est lu dans le catalogue PostgreSQL et ne peut donc pas diverger du modèle physique.
- **Métadonnées** : **34 fiches ISO 19115 / 19139, profil INSPIRE** (`docs/metadonnees/*.xml` et `index.html`), une par jeu de données. Un jeu peut regrouper plusieurs tables, par exemple accidents, véhicules et usagers.
  - Les éléments obligatoires du règlement 1205/2008 sont vérifiés à chaque génération.
  - L'identifiant de fiche est un UUID déterministe, stable d'une génération à l'autre.
  - Les sources sont citées comme « originator ».
  - Les licences sont décrites comme conditions d'utilisation, avec la mention ODbL quand elle s'applique.
  - La généalogie reprend les sources, les traitements et le résultat du dernier contrôle qualité.
- **Schémas** :
  - **MCD** en notation Merise (`docs/img/mcd_sig_montreuil.svg` / `.png`, 1920 × 1080 pour une diapo) ;
  - **8 MPD**, un par schéma (`docs/img/mpd_<schema>.*`), avec PK, FK, NOT NULL, renvoi aux domaines, index GiST et contraintes géométriques.
  - La mise en page est faite en Python pur (Graphviz n'est pas installé) et les PNG sont produits par Inkscape. Tous ont été vérifiés visuellement.
- **README** : `db/README.md` (conventions de nommage, domaines, clés, droits), `scripts/02_etl/README.md`, `qgis/README.md`.

### Décisions
- **Paris** : la commune 75056 est exclue de `ref.commune` au profit de ses arrondissements, pour éviter les doubles comptes.
- **MOS 2021-2025** : reste en `transit`, sans table métier ni domaine. Aucun cas d'usage ne le demande, et ses 79 postes justifieraient un domaine dédié.
- **Typologie APUR** : les libellés de la Ville (VAR, VSS, VL…) sont codés dans des domaines `voirie`, sans reprendre la typologie APUR complète.
- **Arbres de voirie de la Ville** : la suppression générique des doublons du modèle QGIS ne leur est pas appliquée. Plusieurs arbres réels partagent un même point (505 objets → 163 si on dédoublonnait) ; on les signale par le contrôle DBL_02 (INFO).
- **Noms de voie** : comparés via `ref.normaliser_nom_voie` (majuscules, sans accents, abréviations développées) et `ref.cle_nom_voie` (sans articles, « SEN » = sente ou sentier). Les faux positifs de COH_04 passent ainsi de 51 à 7.
- **Contact des métadonnées** : `contact@example.org`, domaine réservé à la documentation, pour ne publier aucune adresse personnelle. À remplacer si le dépôt doit fournir un vrai contact.

### Problèmes rencontrés et traitement
| Problème | Traitement |
|---|---|
| `;` parasite dans un CSV de domaine (`TypeError` à l'upsert) | CSV corrigé ; `lire_csv` refuse désormais une ligne au mauvais nombre de champs |
| Fin de journal antérieure d'1 µs au début (deux horloges) | `fin = max(maintenant, début)` |
| Enregistrements sans géométrie refusés par `NOT NULL` | Écartés avec un message ATTENTION et comptés |
| `qgis_process` : la barre verticale de l'URI coupée par le `.bat`, nom de paramètre dérivé d'un libellé accentué, fonction `quote_literal` absente de QGIS 3.34 | Paramètres en JSON sur l'entrée standard ; libellé de sortie en ASCII ; concaténation `char(39)` |
| psql : `séquence d'octets invalide 0x92` avec des littéraux accentués en ligne de commande | Requêtes passées par psycopg |
| Le rapport affichait un rechargement des seuls domaines | Sélection du dernier lancement comportant l'étape `transformation` |
| Commentaire de `voirie.troncon_route_noeud` inexact (citait `pgr_extractVertices`) | Corrigé dans le DDL et dans la base : les nœuds viennent des extrémités accrochées à une grille de 1 cm |

### Limites
- **Validation XSD des fiches XML** : pas faite. Elle demande de télécharger les schémas ISO ou de passer par le validateur INSPIRE en ligne. Seule la présence des éléments obligatoires est vérifiée, et la conformité aux spécifications de données INSPIRE est déclarée « non évaluée ».
- **Ressource en ligne des métadonnées** : pas encore renseignée. L'URL GitHub Pages sera connue en Phase 7.
- **URL de la BAN dans le catalogue des sources** : modèle `adresses-<dep>.csv.gz`. La fiche reprend cette URL telle quelle.
- **`cleabs` BD TOPO** : ils évoluent d'une édition à l'autre (COH_03). Toute jointure entre un jeu Ville daté et la BD TOPO doit passer par la géométrie.
- **Quartiers 2019** : non topologiques (6 recouvrements, 11 écarts avec la limite communale). Une agrégation par quartier doit affecter chaque objet par point représentatif, ce que fait `ref.quartier_de`.

### En attente
Validation de l'utilisateur avant la Phase 4 (cas d'usage).


## Phase 4 — Cas d'usage (30/11/2026)

### Démarche
Cinq cas, tous scriptés dans `scripts/04_analyses` (fichiers `01` à `10`, exécutés dans l'ordre par `analyses.py`) et intégrés à la chaîne comme étape `analyses`, entre `qualite` et `documentation`. Chaque résultat est une table `ana_*` recalculée à chaque exécution ; ce qui dépend de données simulées porte en plus le suffixe `_fictif` et la mention sur chaque ligne. Méthodes, poids et seuils : `scripts/04_analyses/README.md`.

Pour chaque cas : une carte de contrôle (interne, non publiée), le recalcul des chiffres, puis la vérification indépendante de l'étape `10_verification.py`.

### Socle commun
- **Population au bâtiment** (`01`) : la population 2023 des 41 IRIS est répartie sur 18 447 bâtiments d'habitation au prorata de la surface de plancher. 111 934 habitants, aucun perdu.
- **Distances à pied sur le réseau piéton OSM** (cas 3 et 4) : accroche perpendiculaire des bâtiments, destinations rattachées aux arcs, un nœud virtuel et un seul `pgr_drivingDistance` pour toutes les destinations.

### Résultats
| Cas | Question | Résultat principal |
|---|---|---|
| 1 Voirie | Où prioriser les travaux ? | 152,2 km de voies, dont 24,4 km départementales. **DONNÉES FICTIVES – démonstration** : 22 tronçons en P1 (3,2 km), 24,9 km en P2, 29,1 km en P3 ; travaux programmés en 2027 pour 1,79 M€ (fictif) |
| 2 Vélo | Le réseau est-il continu, dessert-il les pôles, où sont les accidents ? | 53,3 km structurants en 59 réseaux, le plus grand = 46 % ; 64 chaînons manquants (5,5 km, dont 26 coupures en carrefour) ; 17 écoles sur 56 à la desserte cyclable insuffisante ; 296 accidents piéton ou vélo 2021-2025, 40 tués ou hospitalisés, 25 zones d'accumulation (Rue de Paris en tête) |
| 3 Espaces verts | Qui a un espace vert à 300 m à pied ? Où le manque croise-t-il la chaleur ? | 71,4 % des habitants (20,5 % pour 1 ha et plus) ; 78,1 % en aléa nocturne moyen ou fort ; Bobillot cumule les deux handicaps |
| 4 Sport × socio | Les jeunes ont-ils un équipement en accès libre à 500 m ? Les IRIS pauvres sont-ils moins bien servis ? | 51,5 % des 6-17 ans ; corrélation pauvreté × desserte ρ = +0,36 (p = 0,02, n = 41) : les IRIS pauvres sont plutôt mieux desservis ; Montreau – Le Morillon le moins desservi (6 %) |
| 5 Open data | Publier un jeu propre et documenté | `docs/opendata/` : accidents piéton ou vélo, 296 objets, GeoJSON RFC 7946 et CSV, Table Schema, Data Package, fiche ISO 19139, README ; Licence Ouverte 2.0 |

### Vérification indépendante (`10_verification.py`, `docs/analyses/verification.json`)
Reconstruction complète depuis zéro (`etl.py --reinitialiser`, analyses comprises) : 99 s, code retour 0, aucune analyse en avertissement.

42 contrôles sur 42 réussis. Chaque chiffre clé est recalculé sans le SQL de l'analyse :
- population ;
- linéaire, recalculé sur les géométries ;
- enjeu, score et classe de priorité, recalculés ligne à ligne ;
- accidents à 20 m, recomptés par jointure spatiale ;
- réseaux cyclables, recomptés par union de tampons ;
- écarts des chaînons ;
- accidents, recomptés depuis `mobilite.accident` ;
- distances à pied, recalculées avec NetworkX sur 400 bâtiments par cas, avec un écart maximal de 0,6 m ;
- parts desservies par IRIS, et ρ de Spearman recalculé avec NumPy et SciPy ;
- fichiers open data : empreintes, conformité au schéma, points dans la commune, licence de la fiche ;
- étiquetage des données fictives.

### Décisions
- **Préfixe `ana_`** pour les résultats d'analyse. Ces tables sont décrites dans le dictionnaire (badge « résultat d'analyse ») mais restent hors du MCD et des MPD, qui décrivent le modèle de données. Les vues de publication portent le préfixe `v_` dans `opendata`.
- **Cas 4 : sport plutôt que santé.** Data ES indique l'accès libre équipement par équipement, alors que la santé ne compte que 9 centres. Seuls les équipements de pratique libre en extérieur sont retenus ; gymnases et piscines sont exclus, leur accès étant encadré.
- **Seuils** :
  - 300 m pour les espaces verts, en référence à l'indicateur OMS Europe ; la mesure se fait sur le réseau, avec une variante 1 ha ;
  - 500 m pour le sport (7 à 10 minutes à pied pour un enfant) ;
  - classes de distance 150 / 300 / 600 m et 250 / 500 / 800 m.

  Le tampon de 500 m de l'emprise couvre ces seuils sans effet de bord.
- **Accès aux espaces verts** : toute portion d'arc à 15 m au plus du contour. Faute de données sur les entrées, une première version passait par les nœuds proches ; elle sous-estimait l'accès (64,8 %) et laissait 2 squares sans accès.
- **Carte bivariée en terciles** : effectifs égaux par classe sur les 41 IRIS, lecture « bas / moyen / haut » sur chaque axe.
- **Open data** :
  - seules des sources sous Licence Ouverte 2.0 ; l'attribut « vélo à moins de 15 m d'un aménagement », dérivé d'OSM (ODbL), est exclu ;
  - codes BAAC publiés avec leur libellé ;
  - zones d'accumulation numérotées de 1 (la plus chargée) à 25.
- **Simulation de l'état des chaussées** (graine 93048) : l'effet quartier et le surcroît d'usure des voies structurantes donnent une répartition spatiale crédible. Le jeu reste étiqueté « DONNÉES FICTIVES – démonstration » dans :
  - le nom des tables ;
  - chaque ligne ;
  - le dictionnaire, les métadonnées et les chiffres clés.

### Problèmes rencontrés et traitement
| Problème | Traitement |
|---|---|
| `round(double precision, integer)` inexistant (05) | Conversion en `numeric` |
| Accès aux espaces verts par les nœuds du graphe : 2 squares à plus de 60 m d'un nœud, accès sous-estimé | Accès par portions d'arcs et nœud virtuel ; trajet direct quand bâtiment et espace vert sont sur le même arc |
| Titres du schéma Table Schema tronqués (« Gravité de l'accident : MORTEL ») | Titres explicites dans le script |
| Source BAAC du Data Package pointant vers un seul fichier annuel | Page du jeu sur data.gouv.fr, reprise de `scripts/01_collecte/sources.py` |
| La vérification a trouvé des zones d'accumulation numérotées à partir de 0 (numéros DBSCAN bruts) | Renumérotation stable de 1 à 25 par nombre d'accidents |
| Écart de 0,018 habitant par IRIS signalé par la vérification | Arrondi de stockage au centième : tolérance fixée à 0,5 habitant et documentée |
| Suppression en cascade de la vue open data quand `04_velo.sql` recrée la table des accidents | `07_opendata.sql` la recrée ; la chaîne exécute toujours les deux (noté dans le README) |
| Barres obliques inverses altérées en passant du code par le shell | Correctifs écrits dans des fichiers Python, puis exécutés |

### Limites
- **Entrées des parcs** : non publiées. Un parc bordé par une rue sans entrée de ce côté est compté comme accessible depuis cette rue.
- **Réseau piéton OSM** : complet sur les rues, moins dans les cœurs d'îlots. 377 bâtiments sont à plus de 50 m du réseau ; leur distance est un peu allongée.
- **Données sources** :
  - Data ES est déclaratif : un city-stade non déclaré manque à l'analyse ;
  - Filosofi date de 2019 et le recensement de 2023 ; la pauvreté est rapportée au bâtiment via le carreau de 200 m.
- **Accidents** : les BAAC sous-déclarent les accidents de vélo seul et localisent les accidents avec une précision variable. Les zones d'accumulation ne sont pas des ZAAC réglementaires.
- **Cas 1** : seule la méthode est démontrée. État, interventions et coûts sont fictifs, et les poids de l'enjeu sont un choix d'auteur, à discuter avec le service.
- **Vérifications non faites** :
  - pas de validation XSD de la fiche ISO open data, ni de validation Frictionless du Data Package : la bibliothèque `frictionless` n'est pas installée ; le CSV est contrôlé contre `schema.json` par un validateur écrit dans `10_verification.py` ;
  - l'URL publique des fichiers sera ajoutée en Phase 7.

### En attente
Validation de l'utilisateur avant la Phase 5 (rendus).

## Phase 5 — Rendus (01/12/2026)

### Démarche
Rendus organisés et stylés comme les gabarits observés en Phase 1, sans logo ni charte officielle. Tout est scripté dans `scripts/05_rendus` (procédure : `scripts/05_rendus/README.md`). Bibliothèques web et polices copiées dans `docs/vendor` (accord de l'utilisateur) ; planches « gabarit d'origine | notre version » en deux versions (internes dans `references/planches/`, publiques en schémas de grille).

### Cartes imprimées (QGIS 3.34 + Inkscape 1.4)
- **Deux modèles de mise en page** (`cartes/modeles/*.qpt`) :
  - « Ville » : filaire noir des bords de chaussée, noms de rues en capitales, cartouche, barre d'échelle alternée ;
  - « Est Ensemble » : titre centré, Plan IGN estompé, légende encadrée en bas à gauche, sources en bas à droite.
- **Quatre cartes et un atlas** : vélo (chaînons manquants), voirie (**DONNÉES FICTIVES – démonstration**), accès aux espaces verts, sport × pauvreté (bivariée), atlas des 14 quartiers (vélo et accidents, 14 pages).
- **Finition** : `04_finition.py` reprend le SVG en calques exporté par QGIS, comme la reprise sous Illustrator du service. Le script ajoute :
  - la découpe au cadre ;
  - des pastilles numérotées, écartées si elles se chevauchent ;
  - un encadré de lecture, dont les textes sont calculés à partir des données ;
  - les métadonnées.

  Inkscape exporte ensuite en PDF et en PNG (`docs/cartes-imprimees/`).
- Discrétisations justifiées dans `scripts/05_rendus/README.md` (150/300/600 m OMS, terciles, règles P1-P3, nomenclature du service).

### Décisions
- **Noms des communes voisines** : leur position dépend de chaque mise en page (légende, cartouche, encadrés). Un point fixe en base (`carto.etiquette_commune`) ne convient donc pas : il est remplacé par un placement au pôle d'inaccessibilité de la zone libre, calculé carte par carte. Un nom qui ne tient pas est omis.
- **Noms de voies** : le nom complet (`nom_voie_gauche`, « Rue Parmentier ») passe avant le nom abrégé de la BD TOPO (`nom_collaboratif`, « R PARMENTIER »). Ce changement porte sur `04_velo.sql` (Phase 4) ; les analyses 04, 07, 08, 09 et 10 ont été rejouées (42/42 vérifications réussies).
- **Pas de filtre de légende par la carte** : il bloquait l'export avec des couches PostGIS. Les catégories sont limitées dès le style aux valeurs présentes.

### Problèmes rencontrés et traitement (cartes imprimées)
| Problème | Traitement |
|---|---|
| Export bloqué plus de 10 min, SVG presque vide | Diagnostic par scripts isolés : le filtre de légende « éléments visibles » retient des connexions PostGIS. Filtre retiré |
| Fond Plan IGN blanc | Encodage partiel de l'URL XYZ (`safe=":/?={}"`) |
| Hauteur de carte indéterminée dans le modèle Ville | Emprise initialisée avant le redimensionnement |
| Noms des communes voisines sous la légende | La légende n'a sa taille définitive qu'au premier rendu : un rendu d'essai à basse résolution précède le calcul de la zone libre |
| Fond, masque et QPV débordant du cadre après Inkscape, jusque sur le titre | Le générateur SVG de Qt n'écrit aucune découpe. `clipPath` au cadre ajouté par la finition sur les calques « carte: » |
| Trame de points des parcs remplissant leur rectangle englobant | Même cause : un point n'est dessiné que s'il tient entièrement dans le parc (`CompletelyWithin`), sans découpe |
| Pastilles superposées (deux chaînons au même carrefour) | Décalage automatique à 6 mm avec trait de rappel |
| PDF de l'atlas sans titre ni auteur | Dictionnaire d'information complété par GDAL (mise à jour incrémentale) |
| Rendu GDAL du PDF avec des artefacts | Rendu indépendant par Inkscape (poppler) : PDF correct, artefacts propres au moteur de GDAL |

### Rendus web (MapLibre GL 5.24, ECharts 5.6, `docs/`)
- **Cartes web** : vélo (`docs/cartes/velo/`) et espaces verts et fraîcheur (`docs/cartes/fraicheur/`). Elles suivent l'organisation de l'application cartographique de la Ville : fenêtre d'accueil, outils à droite (légende, couches, mesure, export), recherche d'adresse de la Géoplateforme.
- **Tableau de bord des quartiers** (`docs/tableau-de-bord/`), dans le style sombre du tableau de bord de l'intercommunalité. Il montre la commune et les 14 quartiers : chiffres clés, carte choroplèthe, graphiques, tableau et export CSV.
- **Récit cartographique** « Montreuil à hauteur de piéton » (`docs/recit/`) : cartes synchronisées au défilement. `06_verifier_recit.py` retrouve chaque chiffre cité dans les données publiées.
- **Portail** (`docs/index.html`) : catalogue de 15 rendus avec recherche, filtres Thématique et Type, tri et pagination. Pages Méthode, Gabarits (5 planches « gabarit d'origine | notre version »), Couches web et Open data.

### Modèle graphique QGIS et projet QField
- **Modèle « Zone de desserte à pied »** (`qgis/modeles/`) : zone de service sur le réseau, tampon, bâtiments desservis. Exécuté par `qgis_process` et contre-validé avec pgRouting (`docs/analyses/contre_validation_desserte.json`) :
  - à règle égale, accord sur 99,96 % des 18 447 bâtiments. Les 8 résidus sont entre 29,83 et 29,99 m de la rue : effet du tampon polygonal (écart de corde 0,14 m) et de la tolérance du graphe (0,5 m) ;
  - face au résultat publié en Phase 4, accord sur 85,6 % des bâtiments, avec 55,2 % des 6-17 ans desservis contre 51,5 %. L'écart vient de la règle : la Phase 4 compte l'accroche de la porte à la rue.
- **Projet QField** de relevé de l'état de la chaussée (`qfield/`), **DONNÉES FICTIVES – démonstration** : 12 relevés simulés (graine 93048, quartier Centre-ville). Le formulaire a deux onglets, des listes de valeurs et des contraintes ; le tronçon le plus proche (30 m) et l'identifiant sont renseignés automatiquement, et une photo peut être jointe. 19 contrôles automatiques à la relecture du projet, tous réussis. Le projet est téléchargeable en zip depuis le portail.

### Captures et tests
- `10_captures_portail.py` : captures des pages, vignettes du catalogue, planches publiques (schéma redessiné | notre rendu) et internes (capture d'origine, dans `references/`, jamais publiées).
- `11_tester_portail.py` : 489 liens internes et ancres ; 12 pages ouvertes en bureau et en mobile (erreurs JavaScript, ressources en erreur, langue, mention, images, débordement horizontal) ; 42 vérifications du catalogue. Résultat final : aucun échec.

### Décisions (rendus web, modèle, QField)
- **Couleurs validées par calcul**, pas à l'œil : le validateur de palette (contraste, écart perceptuel, simulation des daltonismes) est lancé sur le fond réel de chaque rendu (#2B2B2B pour le tableau de bord sombre, #F2F2F2 pour sa carte).
- **Choroplèthes du tableau de bord en quartiles** des 14 quartiers (3 ou 4 par classe). Avec 14 unités, des seuils ronds laissent des classes vides. La légende donne les plages réelles et précise qu'il s'agit d'un rang relatif.
- **Export CSV sans les données fictives** : la voirie simulée reste affichée et étiquetée, mais n'est pas exportée. Un fichier réutilisé ne mélange jamais réel et simulé.
- **Commune et quartiers ne se somment pas exactement**, ce que le tableau de bord explique sous le tableau :
  - 1 accident est localisé hors des limites des quartiers. Il compte dans le total communal (296) mais dans aucun quartier (295) ;
  - les limites des quartiers (Ville) et de la commune (IGN) ne coïncident pas tout à fait : 75,4 km d'aménagements cyclables par quartiers contre 75,1 km pour la commune.
- **Voirie (fictif)** : le linéaire évalué (146,7 km) est inférieur au total des voies (152,2 km), car certains tronçons n'ont pas d'état simulé. Le panneau le précise.
- **Étiquettes des quartiers au pôle d'inaccessibilité**, et non au centroïde, qui peut tomber hors d'un quartier en croissant.
- **53,3 km d'aménagements structurants** (Phase 4) portent sur Montreuil et sa bande de 500 m : le récit le dit explicitement, pour ne pas les confondre avec les 75,1 km d'aménagements de la seule commune.
- **QField** : le projet est en EPSG:3857 pour afficher le fond Plan IGN sans reprojection sur le terminal ; les données restent stockées en Lambert-93 (EPSG:2154).
- **Modèle** : la Phase 4 reste la référence des chiffres publiés, car elle compte le trajet réel. Le modèle sert à explorer de nouvelles destinations ; son écart (+3,7 points) est signalé.

### Problèmes rencontrés et traitement (web, modèle, QField, portail)
| Problème | Traitement |
|---|---|
| Totaux communaux du tableau de bord faussés : l'accident hors quartier et la ligne « commune » valent tous deux NULL dans les GROUPING SETS | Requêtes réécrites avec `GROUPING()` pour distinguer la ligne de total d'un quartier absent |
| `qgis_process` plante (code 3221225477) sur les algorithmes de réseau | Ces algorithmes exigent un projet : le script écrit un projet minimal et passe `project_path` |
| Résidus du contrôle 2 (0,17 m) supérieurs à l'écart de corde (0,14 m), d'où un statut « à examiner » | Critère corrigé : écart de corde + tolérance du graphe (0,5 m) |
| Couches vectorielles absentes de l'aperçu QField | Systèmes de coordonnées créés avant `initQgis()`, donc invalides : création déplacée après l'initialisation |
| Nom du compte Windows enregistré dans les projets QGIS (`saveUser`) | Réglage « projets anonymisés » activé dans le profil temporaire des scripts (QField et cartes) |
| Chemin absolu local dans le projet des cartes : les cartes des mises en page mémorisent la source de chaque couche | Chemin remplacé par le chemin relatif après l'écriture (lien d'abord par identifiant de couche) ; relecture contrôlée, 24 couches valides |
| Capture du récit : délai dépassé en attendant « réseau au repos » (tuiles chargées en continu) | Attente du chargement de la page, puis de la carte (`areTilesLoaded`) |
| Ancres du menu du portail sans cible hors JavaScript | Cibles ajoutées ; `portail.js` applique en plus le filtre Type |
| Dictionnaire de données : débordement horizontal en mobile (identifiants longs) | Coupure des identifiants hors tableaux ; tableaux des domaines dans un bloc à défilement |
| Rapport qualité : icône manquante (404) | Icône et lien retour vers le portail ajoutés au gabarit |

### Limites
- Tuiles du Plan IGN : des 404 ponctuels ont été observés pendant les essais. Ils ne viennent pas du site ; le dernier passage des tests n'en a relevé aucun.
- Projet QField non testé sur un terminal : il est contrôlé par relecture automatique, sans essai de saisie sur le terrain.
- Le modèle QGIS est plus optimiste que la méthode de la Phase 4 (+3,7 points pour les 6-17 ans) : ses chiffres ne sont pas publiés comme résultats.
- Les chiffres du texte du récit et de la page Méthode sont écrits dans les pages : ils doivent être revérifiés (`06_verifier_recit.py`, `contre_validation_desserte.json`) après toute mise à jour des données.
- Les captures sont faites par Chrome sans écran, avec un rendu WebGL logiciel. Elles sont fidèles, mais pas au pixel près d'un écran réel.

### En attente
Feu vert pour la Phase 6 donné le 01/12/2026.

## Phase 6 — Procédures et accompagnement (01/12/2026)

### Démarche
- Le Markdown de `procedures/` est la seule source. `scripts/05_rendus/12_procedures.py` le convertit en pages du portail
  (`docs/procedures/`) ; il ne faut donc jamais modifier ces pages à la main.
- Chaque commande citée dans une procédure a été exécutée, et chaque chiffre cité vient de la base ou des fichiers
  produits.
- Pour que la procédure de mise à jour ne repose sur aucune étape manuelle, il manquait trois outils :
  - une veille des sources ;
  - une mesure des écarts avant et après mise à jour ;
  - un test des dates écrites dans les pages.

### Livrables
- `procedures/01_mise_a_jour_couche.md` : 9 étapes, de la veille à la publication, avec un point de contrôle et un
  retour arrière à chaque étape. Exemple suivi : les aménagements cyclables Geovelo.
- `procedures/02_controle_qualite.md` :
  - 4 niveaux de contrôle et les 25 contrôles, avec sévérité et seuil relus dans la base ;
  - règle de statut, lecture des résultats (rapport, CSV, QGIS, tendance en SQL, requêtes testées), décision selon le
    statut ;
  - liste de vérification avant publication.
- `procedures/03_gouvernance.md` : rôles et matrice « qui fait quoi », cycle de vie, calendrier de rafraîchissement
  par famille de sources, conventions, droits PostgreSQL, données personnelles, indicateurs de suivi.
- `procedures/04_equivalences_arcgis.md` : 22 outils ArcGIS (Pro, Online, Dashboards, ArcPy, puis gestion de la
  donnée). Pour chacun : l'équivalent, l'endroit où il est utilisé dans le dépôt, l'écart réel. S'y ajoutent les
  passerelles entre les deux mondes et ce que l'open source fait moins bien.
- **Guide utilisateur** `docs/guide/` (PDF : `docs/guide/guide_utilisateur.pdf`, 2 pages A4) pour un agent non
  géomaticien :
  - une page pour la carte vélo, une page pour le tableau de bord ;
  - captures annotées générées : les pastilles numérotées sont placées par sélecteur CSS sur les éléments réels, et non
    dessinées à la main.
- Outils :
  - `scripts/01_collecte/veille.py` : au 01/12/2026, sur 51 sources, 8 nouvelles versions, 18 à jour, 25 flux continus ;
  - `scripts/03_qualite/ecarts_mise_a_jour.py` : photo, comparaison, restauration ;
  - 4e groupe de `11_tester_portail.py` : dates citées dans les pages, comparées au catalogue des sources ;
  - bloc `dates` dans les données du tableau de bord, dont le pied de page n'a plus de date écrite à la main.
- Page Méthode : section « Procédures et accompagnement » et lien vers le rapport qualité, jusque-là publié sans lien.
  Le portail renvoie vers les procédures et le guide.

### Répétition de la procédure 01 (01/12/2026)
Rejouée sur les données déjà collectées. Deux étapes n'ont pas été rejouées : l'étape 3, car l'extraction Geovelo du
01/12/2026 n'est pas appliquée (voir Décisions), et l'étape 9, car le dépôt n'existe pas encore (Phase 7).

| Étape | Résultat | Durée |
|---|---|---|
| 1. Veille | 51 sources lues, 8 nouvelles versions | 5 s |
| 2. Photo | Chiffres clés, catalogue, couche Geovelo copiés | < 1 s |
| 4. Intégration | `transit` puis `transformation` : 0 erreur ; 4 avertissements déjà connus (doublons écartés, tronçons sans nom, objets sans géométrie) | 77 s |
| 5. Qualité | Exécution n° 2 : même résultat que la n° 1 (COH_03 en échec, documenté) | 8 s |
| 6. Analyses, documentation, écarts | 42 vérifications indépendantes réussies ; 152 effectifs et chiffres clés identiques à la photo | 40 s |
| 7. Rendus | 02, 03, 04, 06 (45 chiffres du récit retrouvés), 07 (accord de 99,96 % avec PostGIS, inchangé), 08 (19 contrôles sur 19), 09, 12, 10 : sans erreur | 7 à 8 min, dont modèle QGIS 110 s, cartes 59 s, finition 46 s |
| 8. Site | 605 liens, 18 pages × 2 affichages, 42 vérifications du catalogue, 3 dates : 0 échec | 87 s |

### Décisions
- **Nouvelle extraction Geovelo non appliquée** : elle changerait des chiffres déjà publiés (récit, tableau de bord,
  cartes). Elle attend la décision de l'utilisateur, comme les 7 autres nouvelles versions signalées par la veille.
- **Rythmes de rafraîchissement présentés comme des choix du projet**, pas comme le calendrier des producteurs, qui
  n'a pas été vérifié source par source.
- **Rôles de la fiche de gouvernance présentés comme une hypothèse de travail** : l'organisation réelle du service et
  du SIG mutualisé d'Est Ensemble n'est pas connue.
- **Pas de lien vers un dossier sans page d'index** (`docs/cartes-imprimees/`, `docs/qualite/`), car GitHub Pages y
  répondrait 404. Les chemins du dépôt restent du texte tant que l'adresse du dépôt n'est pas connue (`DEPOT` dans
  `12_procedures.py`, Phase 7).
- **Guide limité à deux pages** : le script échoue si le PDF n'a pas exactement 2 pages ou si un contenu dépasse
  d'une feuille.

### Problèmes rencontrés et traitement
| Problème | Traitement |
|---|---|
| Guide : bas des pages coupé à l'impression, pastilles masquant du texte ou hors cadrage (repère 4 du tableau de bord) | Mise en page resserrée, pastilles déplacées ; contrôle automatique du débordement de chaque feuille (tolérance 1 px) |
| Pages des procédures : listes numérotées qui repartaient à 1 après un bloc de code, blocs de code sans style, débordement en mobile, 2 liens vers des dossiers sans index | Convertisseur corrigé (numéro de départ, alignement des colonnes), styles ajoutés à `portail.css`, liens limités aux pages publiées ; tests relancés sans échec |
| Page Méthode : la phrase « Aucun chiffre n'est recopié à la main » était inexacte (le récit et cette page citent des chiffres) | Phrase réécrite : elle dit quels chiffres sont lus dans les fichiers et comment les autres sont contrôlés |

### Limites
- Procédure 01 rejouée sans nouvelle donnée : le cas d'un écart réel à expliquer n'a pas été exercé.
- Le rôle `sig_montreuil_edition` a des droits plus larges que nécessaire ; ils seront restreints quand la Ville produira
  ses propres tables.
- Guide utilisateur non testé auprès d'un agent.

### En attente
Feu vert pour la Phase 7 donné le 01/12/2026, avec le nom du compte GitHub. La décision sur la nouvelle extraction
Geovelo et les 7 autres nouvelles versions reste en attente.

## Phase 7 — Dépôt Git et GitHub Pages (01/12/2026)

### Démarche
Le dépôt est préparé et vérifié en local avant toute publication : les fichiers à publier sont scannés, le dépôt est
cloné, puis le site est testé depuis ce clone. La publication sur GitHub (création du dépôt, envoi, activation de
Pages) attend l'accord de l'utilisateur.

### Contenu
- **Dépôt `jauresmas/sig-portfolio-M`, branche `main`** : 359 fichiers au premier commit, dont 45 Mo pour `docs/`. Aucun
  fichier ne dépasse 5 Mo.
- **Exclus par `.gitignore`** :
  - `references/` (captures et fichiers des sites officiels) ;
  - `.env`, `.venv/` et les caches ;
  - `data/raw/` (3,8 Go) et `data/interim/`, reconstruits par les scripts ;
  - `cartes/exports/` (rendus intermédiaires).
- **Ajoutés** :
  - `README.md` vitrine : contexte, captures de nos rendus, liens vers le site, cas d'usage, chaîne de traitement,
    reproduction, données fictives, licences ;
  - `LICENSE` (MIT, au nom du compte `jauresmas`) ;
  - `LICENCES-DONNEES.md` : licence par producteur, par produit publié et par bibliothèque copiée ;
  - `data/README.md`.
- **Site** : GitHub Pages servira le dossier `docs/` de `main` (fichier `.nojekyll` présent), à l'adresse
  `https://jauresmas.github.io/sig-portfolio-M/`. Les pages des procédures et le pied des pages Portail et
  Méthode renvoient vers le dépôt.

### Vérifications
- **Scan de confidentialité** des 359 fichiers : textes, binaires, archives zip et projets qgz dépliés, flux
  compressés des PDF. On y cherche les chemins du poste, le nom réel, l'e-mail et les mots de passe : 0 constat après
  correction.
- **Clone propre** :
  - tests du site lancés depuis le clone : 755 liens, 18 pages en bureau et en mobile, 42 vérifications du catalogue,
    3 dates, 0 échec ;
  - liens vers le dépôt : tous visent des fichiers versionnés ;
  - chemins et images cités dans les README : tous présents.
- **Nouveau test de casse** dans `11_tester_portail.py` : GitHub Pages distingue majuscules et minuscules, Windows non.
  Un lien écrit avec une autre casse que le fichier est signalé. Essai sur un lien volontairement faux : détecté.

### Décisions
- **Identité Git propre au dépôt** : `jauresmas` avec l'adresse « noreply » de GitHub. La configuration globale du poste
  contient le nom réel et l'e-mail, qui seraient sinon publiés dans l'historique. Commits sans ligne de co-auteur, à la
  demande de l'utilisateur.
- **Nom du dépôt** `sig-portfolio-M`, choisi par l'utilisateur. Le nom proposé d'abord (`montreuil-sig-portfolio`) a
  été remplacé dans `DEPOT` (`12_procedures.py`), le README et les pieds de page. L'adresse du site garde la majuscule
  du nom du dépôt : `…/sig-portfolio-M/`.
- **`scripts/00_references/` reste versionné**, comme décidé en Phase 1 : ce sont des outils génériques. Leurs
  résultats (captures, JSON) restent dans `references/`, hors du dépôt.
- **Liens vers le dépôt réservés aux chemins versionnés**, vérifiés par `git check-ignore` : un chemin du poste comme
  `data/interim/` n'a pas de page sur GitHub.

### Problèmes rencontrés et traitement
| Problème | Traitement |
|---|---|
| Chemins du poste dans les 2 modèles de mise en page (`.qpt`, pictogramme du nord) et dans le JOURNAL (Phase 0) | Modèles écrits et relus avec des chemins relatifs au fichier (`QgsPathResolver`), contrôle ajouté dans `03_cartes_qgis.py`, cartes régénérées ; JOURNAL reformulé |
| Liens des procédures vers des dossiers absents du dépôt (`data/interim/`) | Liens limités aux chemins versionnés |
| Faux échec des tests : le serveur local de test refusait des connexions (file d'attente de 5 requêtes) | File portée à 128 dans les trois scripts qui servent `docs/` ; tests relancés sans échec |

### Limites
- Le site en ligne n'est pas encore testé : il le sera après publication.
- Le README est écrit pour l'affichage de GitHub et n'a pas pu être prévisualisé hors de GitHub.

### En attente
- Dépôt créé sur GitHub et envoyé le 01/12/2026 (branche `main`), commits sans ligne de co-auteur.
- Pages activé par l'utilisateur : le site est en ligne à `https://jauresmas.github.io/sig-portfolio-M/`. Les 24
  adresses citées dans la présentation répondent (Phase 8). Le test complet du site en ligne reste à faire.

Ensuite : Phase 8 (plan de la présentation).

## Changement de base : `sig_M` (01/12/2026)

### Démarche
L'utilisateur a créé dans son PostgreSQL une base vide, `sig_M`, et l'a désignée comme base du projet. La chaîne ETL l'a
remplie, puis tous les rendus ont été régénérés depuis elle. L'ancienne base `sig_montreuil` n'a pas été modifiée. Elle
reste en place jusqu'à ce que l'utilisateur autorise sa suppression. Plus haut dans ce JOURNAL, les mentions de
`sig_montreuil` décrivent l'historique et sont conservées telles quelles.

### Modifications
- **Script de création indépendant du nom de la base** (`db/ddl/00_socle.sql`) : `COMMENT ON DATABASE`, `REVOKE` et
  `GRANT CONNECT` visent `current_database()`. Le nom y était écrit en dur : remplir une autre base aurait modifié les
  droits de `sig_montreuil`.
- **`connexion.py`** : base par défaut `sig_M`. La constante `BASE`, qui sert à créer la base, est lue après le fichier
  `.env` ; avant, une base indiquée dans `.env` était ignorée à cette étape.
- **Rôles** `sig_m_lecture` et `sig_m_edition` (sans connexion). Les rôles PostgreSQL sont communs à tout le serveur :
  les anciens rôles `sig_montreuil_*` restent attachés à l'ancienne base.
- **Nom remplacé dans 47 fichiers sources** : scripts, SQL, modèles QGIS, projet QField, procédures, pages. Le MCD
  devient `docs/img/mcd_sig_M.svg` / `.png`.
- **Identifiants des fiches ISO 19139** (`fileIdentifier`) : calculés à partir du nom de la base, ils changent. Le site
  n'est pas encore en ligne, donc aucun lien extérieur ne les cite.
- **Couches d'habillage reproductibles** (`scripts/05_rendus/01_couches_carto.sql`) : unions et numérotations suivent un
  ordre fixé (voir le tableau des problèmes).

### Vérifications
- **Base** : 198 tables et vues comparées entre les deux bases (lignes, surfaces, longueurs, sommets) ; toutes sont
  identiques, sauf l'historique des contrôles qualité (2 exécutions dans l'ancienne base, 1 dans `sig_M`). L'état
  simulé des 1 637 tronçons (DONNÉES FICTIVES) est identique tronçon par tronçon.
- **Chiffres** : 189 chiffres clés sans écart avec la version publiée ; 42/42 vérifications ; 45/45 chiffres du récit ;
  modèle QGIS d'accord à 99,96 % avec PostGIS ; 19/19 contrôles QField.
- **Droits** : `sig_m_lecture` peut se connecter à `sig_M` ; les droits de `sig_montreuil` sont inchangés.
- **Site et publication** : 755 liens, 18 pages en bureau et en mobile, 42 vérifications du catalogue, 0 échec. Aucune
  mention de `sig_montreuil` hors du JOURNAL ; scan de confidentialité des 141 fichiers modifiés : 0 constat.
- **Cartes imprimées** : comparées pixel par pixel à la version précédente, puis relues. Seules des étiquettes de noms
  de rue changent de place, sur les cartes vélo et voirie (0,3 % des pixels).

### Problèmes rencontrés et traitement
| Problème | Traitement |
|---|---|
| Nom de l'ancienne base écrit en dur dans le script de création | Commandes appliquées à `current_database()` |
| Dans la nouvelle base, QGIS plaçait autrement des noms de rue : la couche des noms était fusionnée et numérotée dans l'ordre physique des lignes, qui change d'une base à l'autre | Ordre fixé (`cleabs`, tri explicite) pour les noms de voies, les chaussées et les bords de chaussée. Résultat identique après déplacement de la moitié des lignes, testé dans une transaction annulée. Cartes régénérées et relues |
| QGIS réécrit ses styles avec un ordre d'attributs, des identifiants internes et des couleurs de profil altimétrique tirés au hasard | Aucun effet sur les cartes : les 23 styles et les 2 modèles de mise en page, comparés sous forme canonique, gardent leur version précédente |

### Limites
- `sig_montreuil` et ses deux rôles restent sur le poste. Leur suppression attend l'accord de l'utilisateur.

## Phase 8 — Présentation (01/12/2026)

### Démarche
La présentation suit l'offre d'emploi : chaque attente de l'offre renvoie vers un rendu consultable en ligne, d'un
clic. Le fichier PowerPoint est généré par un script versionné. Les chiffres sont relus à chaque construction dans
`docs/analyses/chiffres_cles.json`, `verification.json` et `data/catalogue_sources.csv`.

### Contenu
- **`presentation/construire_presentation.py`** produit trois sorties :
  - `portfolio_SIG_Montreuil.pptx` : 16 diapositives, 10 minutes de notes orales ;
  - `plan_slides.md` : pour chaque diapositive, titre, message clé, durée, visuels, liens et notes ;
  - avec `--png`, `png/diapo_01.png` à `diapo_16.png` en 1920 × 1080 (LibreOffice vers PDF, puis Inkscape vers PNG).
- **Déroulé** :
  1. titre ;
  2. ce que le poste demande, ce que je montre (6 attentes de l'offre) ;
  3. observation des sites publics, sans capture ;
  4. sources ;
  5. base et qualité ;
  6. à 9. les quatre cas d'usage ;
  10. modèle graphique QGIS, l'équivalent de ModelBuilder (capture du Concepteur de modèles) ;
  11. tableau de bord ;
  12. carte web et récit ;
  13. gouvernance, documentation, open data, accompagnement ;
  14. équivalences ArcGIS ;
  15. proposition pour les trois premiers mois ;
  16. remerciements et liens.
- **39 liens cliquables vers 26 adresses** : boutons, cartes et images ouvrent la page ou le PDF du site, ou le dépôt.
- **Mentions** :
  - « Projet personnel – démonstration » en pied de chaque diapositive, avec les sources et leur licence ;
  - sur le cas voirie, bandeau « DONNÉES FICTIVES – démonstration » et « (fictif) » après chaque chiffre simulé ;
  - aucun logo officiel ; aucune image issue de `references/`.
- **Nouvelle capture** `docs/img/captures/recit-chapitre.jpg` (chapitre « Respirer » du récit). Pour la produire,
  `10_captures_portail.py` sait désormais faire défiler une page jusqu'à un élément avant la capture.
- **Propriétés du fichier** : auteur vide, langue française.

### Vérifications
- **Format** : validateur de la compétence PowerPoint (schéma, relations, types de contenu, graphique) : aucune
  erreur. Sa dépendance `defusedxml` n'est pas installée sur le poste. Je ne l'ai pas installée : une cale temporaire,
  hors du dépôt, la remplace, ce qui est sans risque pour un fichier produit par nos scripts.
- **Liens** : les 26 adresses répondent en ligne (code 200, contenu non vide).
- **Rendu** : les diapositives relues en image, en deux tours, puis après chaque correction. Aucun débordement ni
  chevauchement.
- **Chiffres** :
  - lus dans les fichiers du projet à chaque construction ;
  - valeurs écrites dans le script recoupées avec `sig_M` et le site : 72 domaines et 725 valeurs, 25 contrôles,
    137 tables du dictionnaire (49 + 72 + 16), 34 fiches ISO 19139, 9 étapes du récit, guide de 2 pages, desserte
    sportive de 6,3 % à 87,5 % selon le quartier.
- **Confidentialité** :
  - mention présente sur chaque diapositive ;
  - nom réel et e-mail absents ;
  - aucun chemin du poste dans le XML ;
  - aucune image commune avec `references/` (comparaison des empreintes SHA-256).
- **Site après la nouvelle capture** : 755 liens, 18 pages en bureau et en mobile, 42 vérifications du catalogue,
  3 dates, 0 échec.

### Décisions
- **python-pptx** plutôt que pptxgenjs, qui n'est pas installé.
- **Liens posés sur les formes**, pas sur le texte : un lien sur le texte prend la couleur du thème (bleu souligné).
- **L'offre est résumée** en six attentes, sans la recopier.
- **Diapositive 3** : constats chiffrés sur la partie publique des sites, sans capture, puisque les captures restent
  une référence interne.
- **Trois premiers mois** : présentés comme une proposition à ajuster avec le service, pas comme un engagement.
- **Captures du site gardées dans leur version publiée.** La relance du script de captures avait réécrit 5 images. Les
  écarts touchaient au plus 0,19 % des pixels, dans la mini-carte de situation, selon le chargement des tuiles. Seule
  la capture du récit est ajoutée.

### Problèmes rencontrés et traitement
| Problème | Traitement |
|---|---|
| L'export PNG de LibreOffice rendait 15 fois la première diapositive | PDF par LibreOffice, puis une image par page avec Inkscape |
| Relecture visuelle : coupures de ligne mal placées (« 500 / m », « Lambert- / 93 »), boutons hors cadre ou sur le pied de page, cartes vides, frise qui traversait les titres | Espaces insécables posés par le script ; largeur des boutons calculée, avec passage à la ligne ; boutons empilés sur la diapositive de la base ; diapositives voirie, carte web et récit, gouvernance et trois premiers mois recomposées ; tout relu en image |
| Libellé inexact « 9 schémas thématiques » : la base compte 10 schémas, dont la zone de transit de l'ETL, et trois ne sont pas thématiques (qualité, open data, habillage) | Libellé « par thème ou par usage, hors zone de transit » |

### Limites
- **Rendu vérifié avec LibreOffice, pas avec PowerPoint.** La police Arial est commune aux deux, mais de légers écarts
  de mise en page restent possibles.
- **Liens et connexion** : les liens exigent une connexion. Sans réseau, les diapositives restent lisibles, mais les
  pages ne s'ouvrent pas.
- **Nom du candidat** : absent du fichier. Il est à ajouter sur la diapositive 1 si l'utilisateur le souhaite.

### Captures du modeleur graphique (demande de l'utilisateur, 01/12/2026)
L'utilisateur a relevé l'absence de captures des modèles graphiques dans le dépôt et la présentation. Les schémas
existants (`docs/img/modele_*.png`) n'étaient que des exports nus du dessin. Ils n'étaient montrés que par
`qgis/README.md` et la page Méthode.

- **`qgis/modeles/capturer_concepteur.py`** (nouveau) : il ouvre la vraie fenêtre du Concepteur de modèles de QGIS,
  en français, avec le modèle chargé, puis la capture.
  - La fenêtre n'est jamais affichée et le profil QGIS est temporaire : la session QGIS ouverte n'est pas touchée.
  - Les panneaux latéraux sont masqués : le menu et la barre d'outils restent, et le modèle occupe toute la largeur.
  - Sorties : `docs/img/captures/concepteur-desserte.png` et `concepteur-preparation.png`, en 1920 × 1140.
    Deux exécutions donnent des fichiers identiques.
- **Où elles apparaissent** :
  - README d'accueil : une ligne de plus dans le tableau des rendus ;
  - `qgis/README.md` : les captures remplacent les schémas, qui restent liés en SVG ;
  - page Méthode : la capture remplace le schéma, avec un lien vers le schéma SVG ;
  - présentation : nouvelle diapositive 10, après le cas 4, dont le modèle refait le calcul. Elle annonce 4 étapes,
    99,96 % d'accord avec pgRouting à règle identique (8 bâtiments sur 18 447) et 2 modèles. Ces chiffres sont lus
    dans `contre_validation_desserte.json`.
- **Durée** : la nouvelle diapositive compte 35 s. Pour rester à 10 minutes, 5 s ont été retirées à sept
  diapositives dont le débit était le plus lent ; toutes restent sous 115 mots par minute.
- **Tableau des équivalences** : « Modeleur QGIS » devient « Modeleur graphique QGIS ».

| Problème | Traitement |
|---|---|
| Commentaires des modèles à des abscisses négatives : le Concepteur ne montre rien à gauche de l'origine, ils étaient coupés à l'ouverture dans QGIS | Tout le modèle décalé vers la droite dans `creer_modele_*.py`. Comparaison sous forme canonique : seules les abscisses et l'identifiant du cadre de groupe changent, le calcul est identique |
| `.model3` différents à chaque exécution : ordre des attributs XML et identifiant du cadre de groupe tirés au hasard | Graine de hachage de Qt fixée (`QT_HASH_SEED=0`) et identifiant dérivé du nom du modèle (UUID v5) : deux exécutions donnent des fichiers identiques |
| Interface en anglais, titre du groupe « Analyse de réseau » sur l'entrée de l'étape 1, modèle trop petit dans la fenêtre | Traductions de QGIS et de Qt chargées ; cadre du groupe agrandi vers le haut ; cadrage centré sur le modèle et panneaux latéraux masqués |

Vérifications :
- tests du site : 759 liens, 18 pages en bureau et en mobile, 42 vérifications du catalogue, 0 échec ;
- validateur PowerPoint : aucune erreur ;
- scan de confidentialité des 38 fichiers modifiés : 0 constat ;
- images régénérées par la relance des captures du portail : seule la miniature du modèle de desserte change (titre du
  groupe déplacé), les autres écarts sont du bruit de tuiles et gardent leur version publiée.

Limite : 16 diapositives au lieu des 12 à 15 prévues par le plan initial, à la demande de l'utilisateur.

### Restructuration par mission (demande de l'utilisateur, 02/12/2026)
L'utilisateur a demandé que, pour chaque mission de l'offre, la présentation montre d'abord les traitements qui mènent
au résultat, pour prouver qu'il sait les faire. Le plan lui a été soumis et validé : 17 diapositives, 10 minutes.

- **Déroulé** :
  1. titre ;
  2. les six missions de l'offre, chacune en deux temps : chaque carte renvoie à la diapositive de sa mission ;
  3. observation des sites publics ;
  4. et 5. acquérir et structurer : les traitements, puis la base `sig_M` ;
  6. et 7. qualité et documentation : les traitements, puis rapport qualité, dictionnaire et métadonnées ;
  8. et 9. patrimoine de voirie, DONNÉES FICTIVES : les traitements, puis la carte des priorités ;
  10. et 11. aide à la décision : les traitements, puis vélo, espaces verts et sport sur une même diapositive ;
  12. et 13. cartes, web maps, tableaux de bord : les traitements, puis tableau de bord, carte web et récit ;
  14. gouvernance et accompagnement : la procédure de mise à jour, chronométrée, puis gouvernance, open data et guide ;
  15. équivalences ArcGIS ;
  16. trois premiers mois ;
  17. remerciements.
- **Diapositive « traitements »** (fonction `chaine()` du script) :
  - 5 étapes lues de haut en bas, reliées par un fil ;
  - chaque rangée dit ce que fait l'étape, l'outil libre utilisé et son équivalent ArcGIS, et ouvre le script de
    l'étape sur GitHub ;
  - la colonne de droite apporte une preuve : capture du Concepteur de modèles (missions 1 et 4), statuts du dernier
    contrôle qualité (2), poids des enjeux en graphique natif sous le bandeau DONNÉES FICTIVES (3), volume des
    rendus (5), fiches de gouvernance, d'open data et de guide (6).
- **Chiffres lus à la construction**, en plus des sources déjà utilisées :
  - statuts du rapport qualité et code du contrôle en échec, effectifs du dictionnaire, nombre de fiches ISO, lus
    dans les pages publiées de `docs/` ;
  - poids du score voirie vérifiés dans l'en-tête de `03_voirie_priorisation.sql` : la construction s'arrête s'ils
    changent ;
  - durées de la diapositive 14 : tableau de la répétition du 01/12/2026 (procédure 01).
- **Deux nouvelles captures** : `docs/img/captures/rapport-qualite.jpg` et `dictionnaire.jpg`.
  `10_captures_portail.py` accepte désormais `--pages a,b` pour ne refaire que ces captures, sans réécrire les autres
  images.
- **Liens** : 50 adresses, 28 vers le dépôt, 21 vers le site, 1 vers le SIG territorial ; 6 renvois internes depuis
  la diapositive 2.

| Problème | Traitement |
|---|---|
| Relecture en image : descriptions d'étapes sur trois lignes, hors de leur rangée ; noms d'outils coupés sur quatre lignes ; titres des diapositives 7 et 12 sur deux lignes, par-dessus le message | Colonne des outils élargie, descriptions ramenées à deux lignes, titres raccourcis, texte agrandi sous les vignettes ; tout relu en image |
| Script d'essai lancé avec un argument mal placé : un dossier `--png` créé à la racine du projet | Supprimé aussitôt ; il ne contenait que la copie d'essai |
| Fichier final verrouillé : PowerPoint l'a rouvert pendant les contrôles | Construction et contrôles faits sur une copie d'essai, avec le même script ; à la demande de l'utilisateur, la version finale porte un nouveau nom, `portfolio_SIG_Montreuil_missions.pptx`, sortie par défaut du script ; son fichier de verrou `~$…` ajouté au `.gitignore` pour qu'il n'entre pas dans un commit |

Vérifications (copie d'essai) :
- validateur PowerPoint : aucune erreur ;
- liens : les 50 adresses répondent en 200 ; les renvois mènent aux diapositives 4, 6, 8, 10, 12 et 14 ;
- mention « Projet personnel – démonstration » sur les 17 diapositives ; « DONNÉES FICTIVES – démonstration » sur les
  diapositives 8 et 9 seulement ; auteur vide ;
- chiffres recoupés : 51 jeux = 41 sous Licence Ouverte + 10 sous ODbL ; 42 vérifications sur 42 ; explication de
  COH_03 conforme à sa définition dans `controles.py` ; durées conformes au tableau de la procédure 01 ;
- confidentialité : script, nouvelles captures et XML du PowerPoint déplié, 128 fichiers, 0 constat.

Fichier final `presentation/portfolio_SIG_Montreuil_missions.pptx` (02/12/2026), avec son plan et ses 17 images :
validateur sans erreur ; mêmes textes, notes et formes que la copie d'essai sur les 17 diapositives ; images
identiques au pixel près, sauf 7 pixels de lissage sur la diapositive 17 ; 50 adresses en 200 (GitHub a d'abord
répondu 503 sur 9 d'entre elles, interrogées en parallèle ; toutes en 200 une fois retestées une par une) ; mentions,
renvois et auteur conformes.

Limites :
- 600 s de notes pour 17 diapositives : aucune marge pour les démonstrations en direct, à prendre sur les
  diapositives 3 et 15 si besoin ;
- les diapositives « traitements » sont denses (texte en 12 points) : elles se commentent, elles ne se lisent pas
  en entier.

### Projet QGIS ouvert et enregistré depuis QGIS Desktop (demande de l'utilisateur, 02/12/2026)
- `cartes/montreuil_cartes.qgz` ouvert dans le QGIS déjà lancé de l'utilisateur (projet vide, sans titre et non
  modifié auparavant : rien perdu), puis enregistré en place. La vue est centrée sur Montreuil : le projet écrit par
  `03_cartes_qgis.py` n'avait pas de vue de départ, et QGIS l'ouvrait hors de la commune, à 1:2 000 000 environ.
- Écarts réels avec la version versionnée (comparaison du XML mis en forme canonique, attributs triés) :
  - vue du canevas sur Montreuil ;
  - état du panneau des couches (groupes repliés, couche active) ;
  - adresse du Plan IGN réécrite par QGIS sous une forme équivalente ;
  - largeur des barres d'échelle recalculée (0,3 mm d'écart) ;
  - séparateur `\` devenu `/` dans deux chemins relatifs.
  Ni les couches, ni les styles, ni les mises en page ne changent. Les quelque 8 300 lignes de différence brute
  viennent de l'ordre des attributs XML, que QGIS écrit différemment à chaque session.
- **Nouveau script** `scripts/05_rendus/nettoyer_projet_qgis.py` : procédure écrite pour tout enregistrement depuis
  QGIS Desktop. Il retire `saveUser`, `saveUserFull` et `saveDateTime`, ajoutés par QGIS, et remplace les chemins
  absolus des mises en page par des chemins relatifs, comme `03_cartes_qgis.py`.
- **`03_cartes_qgis.py`** : vue de départ fixée à Montreuil et sa bande de 500 m
  (`QgsProjectViewSettings.setDefaultViewExtent`), pour qu'une régénération garde une ouverture sur la commune.

| Problème | Traitement |
|---|---|
| Un enregistrement depuis QGIS ajoute le nom du compte Windows et deux chemins absolus vers le disque | Retirés par `nettoyer_projet_qgis.py` ; le nom git de l'utilisateur n'apparaissait pas |
| Projet sans vue de départ : ouverture hors de la commune | Vue enregistrée, et vue de départ ajoutée au script |

Vérifications :
- projet nettoyé rouvert dans un QGIS séparé (profil temporaire) : 24 couches valides, 5 mises en page, aucune
  couche manquante dans leurs cartes ;
- vue de départ testée sur une copie du projet versionné, rouverte dans un canevas de carte : elle couvre la
  commune et sa bande de 500 m ;
- script de nettoyage testé sur une copie salie exprès (3 attributs, 4 chemins absolus) : XML rendu identique à
  l'original ; sur le projet réel, aucun changement ;
- confidentialité : projet déplié, script, README et `.gitignore`, 0 constat.

Limite : `03_cartes_qgis.py` n'a pas été relancé, ce qui aurait refait toutes les cartes à la date du jour ; la vue
de départ n'a été testée que sur une copie.

### En attente
- L'ancienne version de 16 diapositives, `presentation/portfolio_SIG_Montreuil.pptx`, reste ouverte dans PowerPoint :
  à ne pas versionner, et à supprimer une fois fermée, sur accord de l'utilisateur.
- Accord de l'utilisateur pour versionner et envoyer :
  - `presentation/` (script, `portfolio_SIG_Montreuil_missions.pptx`, plan, images), sans l'ancienne version ;
  - `10_captures_portail.py`, son README et les captures du récit, du rapport qualité et du dictionnaire ;
  - les modèles QGIS, leurs schémas, leur script de capture et les deux captures du Concepteur ;
  - le projet QGIS enregistré, `03_cartes_qgis.py` et `nettoyer_projet_qgis.py` ;
  - les README, la page Méthode, le `.gitignore` et ce JOURNAL.

## Correction : nom d'un outil ArcGIS (03/12/2026)

- `scripts/04_analyses/README.md`, tableau des équivalences ArcGIS : pour la répartition de la population, l'outil
  était appelé « Répartir à l'aide de surfaces ». Ce nom n'existe pas dans la documentation Esri. Il est remplacé par
  « Polygone de répartition » (Apportion Polygon), pondéré par la surface de plancher. Nom vérifié sur
  https://pro.arcgis.com/fr/pro-app/latest/tool-reference/analysis/apportion-polygon.htm. La présentation citait
  déjà « Apportion Polygon ».
- Chiffres de la population au bâtiment recalculés dans `sig_M` : 18 447 bâtiments, 111 934 habitants, écart maximal
  de 0,018 habitant par IRIS.
- Limite à ajouter : 3 913 bâtiments (21 %) n'ont ni nombre d'étages ni hauteur et sont comptés à 1 niveau. Les
  9 506 autres prennent leur nombre d'étages et 5 028 leur hauteur divisée par 3 m. Un bâtiment plus haut qu'indiqué
  reçoit trop peu d'habitants au profit de ses voisins. Le total de chaque IRIS reste juste.

## Cas vélo : tronçons cyclables candidats à aménager (05/12/2026)

Demande : proposer aux élus, avec les seules données déjà réunies, des tronçons cyclables à réaliser. Ajouté au cas
vélo : un script, une carte A4, une diapositive, une fiche du portail.

### Méthode (détail dans `scripts/04_analyses/README.md`, cas 2)
- `04_velo_candidats.sql` → `mobilite.ana_velo_candidat`. Deux familles classées séparément :
  - chaînons manquants touchant Montreuil, réunis quand ils suivent les mêmes rues (DBSCAN 2 m) ;
  - axes sans aménagement : voies principales BD TOPO (importance 1 à 3, au sol, publiques), sans aménagement
    structurant ni chaînon à 15 m ; morceaux réunis par voie à 40 m, gardés à partir de 100 m.
- Six critères en rang centile : continuité 30, accidents impliquant un vélo à 20 m 25, habitants à 300 m 20, pôles
  mal desservis à 300 m 15, QPV 5, Vélo Île-de-France à 500 m 5. Trois autres jeux de poids pour la robustesse.
- Résultats : 14 axes (7,2 km, 11 surtout sur route départementale) et 26 chaînons (3,1 km sans double compte,
  8 départementaux) ; 16 candidats restent dans les 10 premiers avec les quatre jeux de poids (9 axes, 7 chaînons).
- `09_chiffres_cles.py` publie ces chiffres et les 5 premiers de chaque famille ; `10_verification.py` les recalcule
  (accidents, habitants, QPV, longueurs en union, notes, scores, rangs, stabilité) : 54 vérifications sur 54.

### Comparaison avec le Plan vélo 2023-2026 (procédure manuelle)
1. Source : *Plan Vélo de Montreuil 2023-2026*, Ville de Montreuil (DGST / DEPM / SAMD), juin 2023 (V5), PDF public
   de 18 pages : https://www.montreuil.fr/sites/default/files/medias/document/2025/05/montreuil_plan_velo_2023_2026.pdf.
   Copie dans `references/montreuil/pdf/`, non versionnée.
2. Texte extrait avec Ghostscript (`gswin64c -sDEVICE=txtwrite`) ; recherche du nom de chaque voie des 10 premiers
   candidats de chaque famille ; lecture du passage pour retenir les seules mentions de demandes des cyclistes
   (baromètre) ou d'aménagements prévus et non réalisés.
3. Résultat :
   - axes : 7 sur 10 cités (A01 à A06, A08) ; non cités : A07 boulevard de la Boissière, A09 boulevard Théophile
     Sueur, A10 D186 (voie sans nom, à vérifier sur place) ;
   - chaînons : 7 sur 10 cités (C01, C02, C04, C07 à C10) ; non cités : C03 rue de Villiers / avenue Faidherbe,
     C05 rue Baudin / rue Victor Beausse, C06 rue de la Demi-Lune.
4. Aucune donnée tirée du PDF n'est versionnée ; seul le décompte « 7 sur 10 » est cité (diapositive 12 et notes),
   avec la mention « lecture manuelle ».

### Carte, diapositive, portail
- Carte « Tronçons cyclables candidats à aménager » (modèle Ville, 1/20 000) : 5 premiers de chaque famille
  épaissis et numérotés A1 à A5 et C1 à C5, autres candidats en trait fin, réseau structurant en vert pâle.
  `docs/cartes-imprimees/velo_troncons_candidats.pdf` et `.png`. Projet QGIS : 6 mises en page.
- `03_cartes_qgis.py` : la variable `CARTES_A_EXPORTER` limite l'export aux cartes nommées, pour ne pas refaire les
  autres à la date du jour.
- Présentation : diapositive 12 « Quels tronçons cyclables aménager ensuite ? », 18 diapositives, toujours
  10 minutes. Les 35 s de la nouvelle diapositive sont prises sur six diapositives au débit le plus lent : 5, 9
  (10 s), 10, 14, 15 et 17. Mission 5 : « 5 cartes et un atlas ».
- Retouches faites à la main dans PowerPoint le 04/12 reportées dans le générateur, sinon perdues à la régénération :
  - message des diapositives 2 et 3 ;
  - étape 1 de la diapositive 6 ;
  - notes de la diapositive 8 (classes d'état) ;
  - « Polygone de répartition » (diapositive 10) ;
  - étape 3 de la diapositive 13 et texte de la diapositive 14 ;
  - titre, tableau et encadré de la diapositive 16.

  Texte gardé tel que saisi, sauf « QGIS » en capitales, espaces et accents des notes. Deux zones de texte vides
  ne sont pas reprises. Copie du deck retouché gardée hors du dépôt avant régénération.
- Portail : fiche de la nouvelle carte (16 rendus) et sa vignette ; récit : « Cinq cartes A4 ».
- Nombre de vérifications des analyses passé de 42 à 54 dans les procédures 01 à 04 et la page Méthode. Les
  mesures datées du 01/12 restent telles quelles.

| Problème | Traitement |
|---|---|
| Les mêmes rues listées jusqu'à 13 fois parmi les chaînons (une paire par fragment de réseau) | Chaînons réunis par DBSCAN à 2 m ; longueur de leur union |
| Une chaussée sans nom doublait le boulevard Théophile Sueur | Une chaussée sans nom prend le nom de la voie qu'elle longe sur plus de la moitié de sa longueur, à 20 m |
| QGIS réécrit 25 styles et modèles à chaque passage (ordre des attributs, identifiants, couleurs aléatoires des symboles de profil, date) | Fichiers restaurés ; seuls les 3 nouveaux styles, le projet et le GeoPackage des étiquettes sont gardés |
| Repères « A1 » trop larges pour les petites pastilles de l'encadré | Corps réduit à 5 pt pour un repère de deux caractères (`04_finition.py`) ; cartes déjà publiées inchangées |

Vérifications :
- carte ouverte et relue (encadré, pastilles, légende, sources, mention) ;
- texte du PDF : mention, titre et licences présents ;
- deck rendu en images : les 18 diapositives sont relues, les renvois du sommaire mènent aux diapositives 4, 6, 8,
  10, 13 et 15 ;
- comparaison au deck retouché : les seules différences sont les ajouts voulus ;
- tests du site : 767 liens, 18 pages × 2 affichages, 42 vérifications du catalogue, 0 échec ;
- récit : 45 chiffres sur 45 conformes.

Limites :
- ni l'emprise disponible, ni le stationnement, ni les bus, ni le trafic, ni les projets en cours ne sont connus ;
- la longueur n'est pas notée : un chaînon de 16 m (C01, rue Condorcet) peut passer devant un de 400 m. C'est un
  petit coût pour un raccordement utile, à dire ;
- la comparaison au Plan vélo est manuelle et ne vaut que pour les 10 premiers de chaque famille.

### Constats sur l'existant, non corrigés (décision de l'utilisateur)
- « 64 chaînons, 5,5 km » (chiffres clés, diapositive 11, site, fiche d'entretien) additionne des chaînons qui se
  recouvrent. Longueur réelle, en union : 3,85 km, dont 3,12 km pour ceux qui touchent Montreuil.
- Sources de la carte vélo : chaînons calculés « sur le réseau cyclable et le réseau piéton OSM », alors que le plus
  court chemin est calculé sur la voirie BD TOPO.
- Retouches PowerPoint : deux accords semblent à revoir, « valeur hors de son domaine refusé » (diapositive 6) et
  « pastilles et encadré de lecture ajoutée » (diapositive 13).

## Correction : longueur des chaînons manquants et source de la carte vélo (05/12/2026)

Les deux premiers constats ci-dessus sont corrigés, sur accord de l'utilisateur.

- **Longueur des chaînons** : 3 852 m, soit 3,9 km, au lieu de 5 519 m. La longueur publiée est celle de l'union des
  tracés : plusieurs chaînons suivent les mêmes rues, et la somme les comptait plusieurs fois. Le nombre de chaînons
  (64) et de coupures en carrefour (26) ne change pas.
  - `09_chiffres_cles.py` : `ST_Length(ST_Union(geom))` au lieu de la somme ; libellé précisé.
  - `10_verification.py` : nouveau contrôle, union des tracés recalculée avec Shapely : 55 vérifications sur 55.
  - `04_velo.sql` : message de fin de script aligné. La table n'est pas recalculée, ce qui aurait supprimé la vue
    open data.
  - Mis à jour : récit (contrôlé : 45 sur 45), README des analyses, diapositive 11, fiche d'entretien.
- **Source de la carte vélo** : « calcul du projet sur le réseau cyclable et le réseau piéton OSM » devient « plus
  court chemin entre deux réseaux sur les routes BD TOPO », ce que fait `04_velo.sql` (`pgr_dijkstra` sur
  `voirie.troncon_route`). Carte réexportée seule (`CARTES_A_EXPORTER`), datée du 05/12/2026 ; vignette du portail
  et deck refaits. Les styles et modèles réécrits par QGIS sans changement utile sont restaurés.
- **Nombre de vérifications** : 55 dans les procédures 01 à 04, la page Méthode, le deck et la fiche d'entretien.
  La fiche passe aussi à « 18 diapositives ». Les mesures datées du 01/12 restent telles quelles.

Vérifications :
- tests du site : 767 liens, 18 pages × 2 affichages, 0 échec ;
- carte relue : le bloc des sources tient en 5 lignes ;
- deck relu : diapositive 6 à 55 chiffres, diapositive 11 à 3,9 km.

Limite : les planches « gabarit d'origine | notre version » (`docs/img/planches/`) gardent l'ancienne image de la
carte vélo. La source y est illisible à cette taille ; elles seront refaites au prochain passage complet de
`10_captures_portail.py`.

## Carte web vélo : tronçons candidats à aménager (05/12/2026)

Les tronçons candidats n'existaient qu'en carte A4 et en diapositive. Ils sont ajoutés à la carte web « Le vélo à
Montreuil », sur demande de l'utilisateur.

- **Couche** `velo_troncons_candidats` (`02_export_web.py`) : 40 objets, 14 axes sans aménagement et 26 chaînons,
  sous ODbL (dérivée d'OSM via Geovelo). Elle porte le repère (A1, C1…), le rang dans la famille, le score, la
  robustesse et les six critères. Les morceaux contigus sont fusionnés (`ST_LineMerge`) et le plus long passe en
  premier : la carte web place le repère en son milieu, comme la carte A4.
- **Représentation** : contour bleu de part et d'autre de la voie (`line-gap-width`), pour garder visibles la
  chaussée et le tireté des chaînons. Le bleu n'est pas utilisé par les aménagements. Les cinq premiers de chaque
  famille ont un trait épais et un repère toujours visible ; les autres ont un trait fin et leur repère apparaît en
  zoomant (zoom 14,5). La taille des repères suit le zoom, pour éviter les chevauchements en vue d'ensemble et sur
  téléphone.
- **Fiche** : 11 lignes au plus. La ligne « À proximité » (quartier prioritaire, réseau Vélo Île-de-France)
  disparaît quand elle est vide. L'accueil de la carte explique les lettres A et C et rappelle que le classement est
  à valider sur le terrain.
- **Clic** : le contour recouvrait les accidents des mêmes rues, et un clic sur l'un d'eux ouvrait la fiche du
  tronçon. Le moteur commun (`docs/assets/carte-web.js`) donne désormais la priorité au point, puis à la ligne, puis
  à la surface. Sur la carte fraîcheur, rien ne change : elle n'a pas de points, et ses lignes cliquables étaient
  déjà au-dessus de ses surfaces.
- **Corrigé au passage** : dans le catalogue des couches, la source des chaînons manquants citait encore le réseau
  piéton OSM. Elle cite désormais les tronçons de route BD TOPO, comme la carte A4 corrigée le même jour.
- **Export rejoué** : les données du tableau de bord ne changent que par leur date de calcul (05/12/2026).
- **Mis à jour** :
  - page Couches web (17 couches, dont 7 sous ODbL) ;
  - accueil et date des données de la carte ;
  - fiche du portail ;
  - README d'accueil et des rendus ;
  - récit ;
  - guide utilisateur : introduction et capture annotée, toujours sur 2 pages ;
  - capture et vignette de la carte ;
  - deck : diapositive 14 refaite avec la nouvelle capture. Le deck était ouvert dans PowerPoint : la génération a
    attendu sa fermeture par l'utilisateur, et le fichier était identique à la version commitée (aucune retouche à
    reporter). Ensuite, sur demande : bouton « Carte web » sur la diapositive 12, à côté de la carte A4 ; les notes des
    diapositives 12 et 14 citent les tronçons candidats de la carte web. Les durées de parole ne changent pas.

Vérifications (Chrome piloté par Playwright, ordinateur 1600 × 1000 et téléphone 390 × 844) :
- aucune erreur JavaScript ;
- fiches de A1 et C1 relues ;
- légende et export PNG relus ;
- même clic que le guide : fiche de l'accident, plus celle du tronçon ;
- tests du site : 769 liens, 18 pages × 2 affichages, 0 échec ; récit : 45 chiffres sur 45.

## Revue exigeante des analyses du deck (05/12/2026)

Demande de l'utilisateur avant envoi : relire les analyses des 18 diapositives avec exigence. Chaque chiffre a été
recalculé en base ou relu dans `docs/analyses/chiffres_cles.json`, puis comparé d'une diapositive à l'autre.

Constats corrigés :
- **Robustesse du classement vélo** : « stable » voulait dire « dans les 10 premiers de sa famille avec les quatre
  jeux de poids ». Pour une famille de 14 axes, ce seuil ne teste presque rien (10 sur 14). Le seuil passe à 5, soit
  les cinq candidats mis en avant par famille sur les cartes. Résultat : 5 des 10 restent dans les 5 premiers (A1,
  A2, A3, C1, C4), et les 10 restent dans les 10 premiers. Corrélation de rang entre le classement de référence et
  les variantes : 0,85 à 0,98.
  - Mis à jour : `04_velo_candidats.sql` (relancé seul : `analyses.py 04_velo_c`), `09_chiffres_cles.py`,
    `10_verification.py` (toujours 55 sur 55), README des analyses, couche web.
  - Fiche web : « stable / sensible » est remplacé par le rang minimal et maximal selon les quatre jeux de poids
    (C1 : de 1 à 3).
  - Diapositive 12 : « 5 sur 10 » remplace « 16 candidats ».
- **64 chaînons (diapositive 11) contre 26 (diapositive 12)** : les deux chiffres ne couvrent pas le même périmètre.
  - Les 64 chaînons (3,9 km) couvrent Montreuil et sa bande de 500 m.
  - Les candidats ne gardent que les 53 chaînons qui touchent Montreuil. Les 11 autres (730 m) sont entièrement
    hors de la commune.
  - Les 53 chaînons sont regroupés par rue en 26 tronçons (3,1 km). Par exemple, 13 chaînons sur le boulevard
    Henri Barbusse.
  - Le périmètre est maintenant écrit sur les deux diapositives et dans le README des analyses. La valeur de la
    diapositive 12 devient « 26 tronçons ».
- **Repère de l'OMS Europe** : il retient un espace vert d'au moins 0,5 à 1 ha (1 ha par défaut dans l'article
  d'origine) à 300 m à vol d'oiseau. Annerstedt van den Bosch et al., *Scandinavian Journal of Public Health*, 2016 :
  https://pubmed.ncbi.nlm.nih.gov/26573907/.
  - Le 71,4 % (tout espace vert public, à pied) n'est donc pas l'indicateur de l'OMS. Le 20,5 % (1 ha ou plus) en
    est proche, et plus exigeant puisque mesuré à pied.
  - Précisé sur la diapositive 11 (texte, notes, pied de page), dans le récit (chapitre « Respirer », capture
    refaite) et dans l'accueil de la carte fraîcheur.
  - La fiche d'entretien le disait déjà correctement.
- **Dictionnaire en retard sur la base** : la table `mobilite.ana_velo_candidat` (créée le 05/12) en était absente.
  Or la diapositive 7 affirme que la documentation n'est jamais en retard.
  - `etl.py --etapes documentation` relancé : 17 résultats d'analyse et vues, 1 237 colonnes.
  - Les fiches ISO et les schémas, réécrits avec la seule date du jour, sont restaurés.
- **Précisions** :
  - diapositive 9 : les 24,4 km de routes départementales sont classés à part (gérés par le Département) ;
  - diapositive 10, notes : les chaînons sont tracés sur le graphe routier BD TOPO, pas sur le graphe piéton ;
  - diapositive 12 : « 7,2 km, dont 11 sur route départementale » pouvait se lire en km, d'où « 14 axes
    (7,2 km), dont 11 sur route départementale » ;
  - sources : IDFM ajouté sur la diapositive 12 (gares), ANCT sur la 11 (QPV de la carte sport), ONISR retiré de
    la 11 (aucun chiffre d'accident) ;
  - notes de la diapositive 11 : 20,5 % n'est plus arrondi à 20 %, et la corrélation est donnée avec son effectif
    (0,36 sur 41 IRIS ; p = 0,02 dans les chiffres clés).

Vérifiés sans changement :
- population (111 934 habitants, 18 447 bâtiments) ;
- règles et poids de la priorisation voirie (P1 si état ≥ 4 et enjeu ≥ 0,5 ; score 60 / 40) ;
- 152,2 km, 22 tronçons P1, 3,2 km et 1,79 M€ (ces trois derniers fictifs) ;
- 25 contrôles (14 + 6 + 1 + 4) ;
- licences : 41 + 10 = 51 ;
- desserte sport (51,5 % ; de 6 % à 88 %) et espaces verts (71,4 % ; 20,5 %) ;
- 296 accidents ; 99,96 % d'accord avec pgRouting ; 45 chiffres du récit.

Rendu et envoi :
- diapositive 11 : après ces précisions, le texte de la carte « Espaces verts » débordait sur son bouton et le pied
  de page passait sur deux lignes. Les deux sont raccourcis, sans perte d'information (le repère OMS complet reste
  dans le pied de page et les notes) ;
- captures refaites : dictionnaire (diapositive 7, nouvel en-tête : 17 résultats d'analyse et vues, 1 237 colonnes)
  et chapitre « Respirer » du récit (diapositive 14) ;
- `construire_presentation.py --pdf` garde le PDF produit par LibreOffice :
  `presentation/portfolio_SIG_Montreuil_missions.pdf`, 18 pages, sans les notes de l'orateur. C'est la version à
  envoyer, puisque le PowerPoint contient le script oral. Les 52 adresses web du deck y sont cliquables. Les six
  renvois du sommaire (diapositive 2) vers les missions ne le sont pas : LibreOffice n'exporte pas ces sauts de
  diapositive. Les signets du PDF (une entrée par diapositive) les remplacent ;
- métadonnées du PDF : titre, sujet et mots-clés du deck, aucun auteur ;
- tests : site (769 liens internes, 18 pages × 2 affichages, catalogue, dates : 0 erreur), récit (45 sur 45),
  vérifications (55 sur 55).

Non traité : les formulations reprises telles quelles des retouches de l'utilisateur (diapositives 2, 6 et 13,
voir 04/12/2026).

## Tableau de bord : refonte (05/12/2026)

Demande de l'utilisateur : toutes les cartes avaient la même couleur, des éléments utiles étaient tout en bas de la
page, et le tableau de bord ne montrait rien sur le vélo. Parmi les dispositions proposées, l'utilisateur a choisi
« tout sur un écran ».

Disposition :
- les tuiles des chiffres clés servent d'onglets : un clic choisit l'indicateur de la carte et du classement ;
- à gauche la carte des quartiers, à droite le classement des 14 quartiers et, dessous, le détail du territoire
  choisi. Un clic sur une barre ou un nom du classement affiche le quartier ;
- en bas, trois blocs repliés : le tableau des 14 quartiers (tri, export CSV), les priorités de voirie (titre,
  bandeau et étiquette « DONNÉES FICTIVES – démonstration ») et la méthode. Le lien « Méthode » de l'en-tête ouvre
  son bloc ;
- à 1 440 × 900, carte, classement et détail tiennent dans l'écran. En dessous de 1 280 px, une colonne ; sur
  téléphone, deux tuiles par ligne.

Couleurs : une rampe séquentielle à 4 classes par indicateur, du clair au foncé (quartiles, comme avant), calculée
en OKLCH puis validée par `validate_palette.js --ordinal --mode light --surface "#F2F2F2"` (toutes les
vérifications passent : écart de clarté, chroma, daltonisme entre classes voisines, contraste).
- espaces verts : vert `#62bb78` `#319751` `#197037` `#024b1f` ;
- chaleur nocturne : orangé `#f38c48` `#d26707` `#a24e04` `#713401` ;
- sport des 6-17 ans : violet `#b396e8` `#926bcf` `#7044ac` `#4d267d` ;
- accidents : rouge `#f98e88` `#e15151` `#b3222b` `#7c0213` ;
- vélo : bleu `#6da7ec` `#2a78d6` `#1c5cab` `#0d366b` (barres du classement seulement, voir ci-dessous).

Indicateur vélo (`02_export_web.py`, données déjà en base, aucune nouvelle source) :
- valeur classée : km de réseau structurant par km² de quartier. Structurant = piste, bande, voie bus-vélo, voie
  verte, vélorue, mixte, comme dans `04_velo.sql` ;
- Montreuil : 28,49 km de réseau structurant sur 75,1 km d'aménagements cyclables (Geovelo d'après OpenStreetMap, ODbL), 53 chaînons
  manquants (3,12 km, longueur de leur union) ;
- la carte ne colore pas les quartiers : elle trace les aménagements dans les couleurs de la carte vélo et les
  53 chaînons en tirets noirs sur halo blanc. Le détail donne les km par type d'aménagement ;
- un chaînon à cheval sur deux quartiers compte dans les deux : la somme des quartiers (62) dépasse donc le total de
  Montreuil (53). Une note le dit sous le tableau.

Autres changements :
- méthode du tableau de bord : le texte sur les espaces verts reprend la formulation corrigée du repère de l'OMS
  Europe (0,5 à 1 ha à 300 m à vol d'oiseau, mesuré ici à pied ; voir la revue ci-dessus) ; nouvelles entrées
  « Vélo » et « Carte » (une teinte par indicateur) ;
- la tuile population disparaît : la population passe dans le sous-titre du territoire ;
- guide utilisateur (page 2) : cinq repères au lieu de six, textes et recette « quartier le moins bien desservi »
  réécrits (`12_procedures.py`, capture annotée refaite, PDF toujours sur 2 pages) ;
- captures et vignette du portail refaites, README (ligne du tableau de bord) et date de la fiche mis à jour.

Problèmes rencontrés et traitement :
- les propriétés CSS personnalisées passées par `style` étaient ignorées (anneau de la tuile active, traits de
  légende invisibles) : l'aide `el()` utilise maintenant `setProperty` pour les noms en `--` ;
- au passage à l'onglet vélo, les quartiers clignotaient en bleu : la couleur de remplissage n'est plus changée
  pour cet indicateur, seule l'opacité passe à 0 ;
- un nom de quartier était coupé à gauche du classement (marge élargie) ; une case vide apparaissait à 900 px
  (grille à 6 colonnes) ; la ligne active du tableau portait une bande latérale signalée par le détecteur de
  défauts de mise en page (remplacée par le nom souligné).

Vérifications : dans le navigateur à 1 440 × 900, 900 × 800 et 375 px (cinq indicateurs, choix d'un quartier par
la carte, le classement et le tableau, tri, CSV, lien « Méthode »), aucune erreur de console ; tests du site
(772 liens internes, 18 pages × 2 affichages, 42 vérifications du catalogue, dates : 0 erreur) ; récit (45 sur 45).

Diapositive 12 : l'utilisateur a retouché le surtitre dans PowerPoint (« Mission 4 · Proposition » au lieu de
« Mission 4 · Proposer aux élus »). C'est la seule différence de texte avec le deck généré : elle est reportée dans
`construire_presentation.py` pour survivre à la prochaine génération.

Après l'envoi : l'utilisateur voyait encore l'ancien tableau de bord. Le site en ligne servait bien la nouvelle
version, mais GitHub Pages autorise les navigateurs à garder chaque fichier 10 minutes, et le script portait le même
nom. Les liens vers le script et la feuille de style portent désormais un numéro de version (`?v=2026-12-05`), repris
par le script pour `donnees.json` : à changer à chaque mise à jour du tableau de bord (commentaire en tête de
`tableau-de-bord.js`).

## Dépôt renommé `projets_sig` (06/12/2026)

Demande de l'utilisateur : remplacer « portfolio » par « projets_sig » dans l'adresse du site et dans le PDF.
- Adresses : `https://jauresmas.github.io/projets_sig/` pour le site, `https://github.com/jauresmas/projets_sig`
  pour le dépôt. Remplacées dans le README, le pied des pages Portail et Méthode, `12_procedures.py` (procédures
  et guide régénérés) et `construire_presentation.py` (deck, plan, images et PDF régénérés). Les mentions
  ci-dessus de `sig-portfolio-M` sont gardées : elles datent d'avant ce changement.
- Fichiers de la présentation : `presentation/projets_sig_Montreuil_missions.pptx` et `.pdf` (anciennement
  `portfolio_SIG_Montreuil_missions`).
- GitHub ne redirige pas l'ancienne adresse du site après un renommage : tout PDF ou lien envoyé avant ce jour
  pointe vers une page introuvable. Le dépôt lui-même est renommé par l'utilisateur sur GitHub (Settings →
  General → Repository name), puis l'adresse du dépôt distant est mise à jour en local (`git remote set-url`).
- Copies faites par l'utilisateur le 05/12 (`presentation/SIG_Montreuil_missions.pptx` et `.pdf`, non versionnées) :
  contenu identique au deck généré (textes, notes, liens, images), donc rien à reporter dans le générateur. Elles
  portent les anciennes adresses.

## PDF à envoyer : sommaire cliquable et vérification des liens (06/12/2026)

- Nom : `presentation/projets_sig_Montreuil.pdf`, choisi par l'utilisateur (renommage fait à la main), repris dans le
  générateur (`PDF_ENVOI`).
- Vérification de chaque lien du PDF, page par page : les 207 liens web sont bien posés sur leur bouton ou leur
  flèche (rectangle du lien comparé à la forme du PowerPoint), et les 52 adresses distinctes répondent (code 200).
- Défaut trouvé : en page 2, le pied de page annonce « chaque carte ouvre la mission correspondante », mais les six
  cartes n'étaient pas cliquables. LibreOffice exporte les liens web, pas les sauts vers une autre diapositive.
  `ajouter_sauts_pdf()` (dans `construire_presentation.py`, appelé par `--pdf`) les ajoute par mise à jour
  incrémentale du PDF : une annotation de lien par carte, vers les pages 4, 6, 8, 10, 13 et 15. Rien n'est réécrit
  dans le PDF de LibreOffice. Contrôles : table des objets relue (1 725 entrées, aucune décalée), pages rendues par
  Poppler (Inkscape) sans erreur.
- Limite : le clic n'a pas pu être essayé dans un lecteur PDF depuis la session (le navigateur intégré télécharge
  les PDF au lieu de les afficher). À essayer une fois dans Edge, Chrome ou Acrobat.

## QField : projet d'inventaire du stationnement vélo et guide de 4 pages (07/12/2026)

Demande de l'utilisateur : ajouter au guide utilisateur la collecte de données avec QField, et un guide pour les
stations vélo. Choix retenu avec l'utilisateur : un second projet QField, « Stationnement vélo », sur données réelles.

- **Projet** `qfield/inventaire_stationnement_velo/`, construit par `qfield/creer_projet_stationnement_velo.py`
  (lancé par `08_projet_qfield.py`, après celui des chaussées). Deux couches :
  - référence en lecture seule : les 725 emplacements de la commune tels que les décrivent les sources (304 arceaux
    de la Ville relevés du 18/08/2016 au 29/10/2019, 37 Vélobox sans nombre de places, 361 stationnements OSM,
    23 stations Vélib'), une forme et une couleur par source ;
  - inventaire vide au départ : rien n'est simulé, donc pas de mention « fictif » sur ce projet.
- **Formulaire** : chaque relevé reprend source, identifiant, type et places de l'emplacement le plus proche
  (`overlay_nearest`, 15 m), puis ce que l'agent constate : type (proposé d'après la source), places (0 à 300),
  état (bon, abîmé, hors d'usage, disparu), couvert, occupation, photo, commentaire. Avertissements sans blocage :
  aucun emplacement connu à 15 m, équipement disparu avec des places.
- **Contrôles** : 23 sur 23 conformes ; ceux du projet des chaussées restent à 19 sur 19. Un contrôle échouait au
  premier passage pour une raison de test, pas de projet : une valeur nulle relue sur une entité QGIS vaut `NULL`
  et non `None` ; le test compare désormais la valeur calculée avant affectation.
- **Licences** : la couche de référence mêle Licence Ouverte 2.0 (Ville) et ODbL (OSM, Vélib'). Elle est diffusée
  sous ODbL ; le détail est écrit par `08_projet_qfield.py` dans `LISEZMOI_sources_et_licences.txt`, joint au projet.
- **Portail** : projet zippé (`docs/telechargements/qfield_inventaire_stationnement_velo.zip`, 71 Ko, archive
  reproductible), fiche du catalogue avec miniature, section « Inventaire du stationnement vélo » sur la page
  Méthode, README de `qfield/` restructuré pour les deux projets.
- **Guide utilisateur** : 4 pages au lieu de 2 (version 1.1). Page 3 : relevé de l'état des chaussées, étiqueté
  DONNÉES FICTIVES – démonstration dans le titre, le texte et le pied de page. Page 4 : inventaire du stationnement
  vélo. `12_procedures.py` attend désormais 4 pages (`PAGES_GUIDE`) et vérifie toujours qu'aucun contenu n'est coupé.
- **Source des consignes** : la documentation officielle de QField (docs.qfield.org, pages « Digitize and edit » et
  « Stockage », consultées le 07/12/2026). Ses libellés sont en anglais (*Open local file*, *Import from URL*,
  *Lock to position*, *Compress and send project folder*) ; le guide les cite tels quels et le signale.
  L'import par URL permet d'ouvrir le projet directement depuis le site, sans câble.
- **Images** : les aperçus (format téléphone) et les captures du formulaire sont rendus par QGIS, pas par QField ;
  les légendes du guide le disent.
- **Au passage** : la planche 3 des gabarits et sa légende montraient encore l'ancien tableau de bord ; la page
  « Couches web » affichait une empreinte périmée pour les tronçons candidats. Les deux sont à jour. Les autres
  images régénérées qui ne différaient que par du bruit de rendu (moins de 0,7 % des pixels) sont restées à leur
  version précédente.
- **Limites** : aucun des deux projets n'a été ouvert sur un téléphone. Les sources du stationnement se recoupent
  (Ville et OSM) sans dédoublonnage : l'agent fait un seul relevé, rattaché au plus proche. Le rapprochement entre
  relevés et sources au retour n'est pas encore scripté.
