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
- Reste à activer Pages (Settings → Pages → Deploy from a branch → `main` → `/docs`), puis à tester le site en ligne.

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
