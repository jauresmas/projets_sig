# Chaîne ETL, contrôle qualité, analyses et documentation (Phases 3 et 4)

Cette chaîne joue le rôle d'un enchaînement ModelBuilder, mais en script versionné : une seule commande reconstruit la base `sig_montreuil` à partir des couches collectées en Phase 2.

```powershell
# chaîne complète, base recréée de zéro (environ 3 minutes)
.venv\Scripts\python.exe scripts\02_etl\etl.py --reinitialiser

# seulement certaines étapes
.venv\Scripts\python.exe scripts\02_etl\etl.py --etapes transformation,qualite
.venv\Scripts\python.exe scripts\02_etl\etl.py --etapes documentation
```

| Étape | Ce qu'elle fait |
|---|---|
| `base` | Crée la base si besoin et exécute `db/ddl/*.sql` (schémas, domaines, tables, contraintes, index, droits) |
| `domaines` | Charge les domaines figés (`db/domaines/*.csv`), les nomenclatures INSEE de la BPE, le catalogue des sources et l'inventaire des nomenclatures |
| `transit` | Copie brute de chaque GeoPackage collecté (et des CSV BAAC) dans le schéma `transit` : géométries 2D, noms de colonnes assainis, chargement par `COPY` et index GiST |
| `transformation` | Exécute `db/etl/*.sql` : typage, codification sur les domaines, géométries validées, clés, rattachement aux référentiels, construction des nœuds de réseau |
| `qualite` | Exécute les 25 contrôles de `scripts/03_qualite`, puis produit `docs/qualite/rapport_qualite.html` et `anomalies.csv` |
| `analyses` | Exécute les cas d'usage de `scripts/04_analyses` (tables `ana_*`, jeu ouvert `docs/opendata`, chiffres clés), puis leur vérification indépendante ; voir `scripts/04_analyses/README.md` |
| `documentation` | Régénère le dictionnaire de données, les 34 fiches de métadonnées ISO 19139 / INSPIRE et les schémas MCD et MPD (SVG, plus PNG si Inkscape est présent) |

**Traçabilité** : chaque opération est inscrite dans `qualite.journal_etl` avec ses dates de début et de fin, son nombre de lignes, un statut OK / AVERTISSEMENT / ERREUR et les messages SQL. Un message `RAISE NOTICE` qui commence par « ATTENTION » fait passer l'opération en AVERTISSEMENT : cela couvre les doublons écartés, les enregistrements sans géométrie, etc.

## Fichiers

| Fichier | Rôle |
|---|---|
| `connexion.py` | Paramètres de connexion lus dans les variables `PG*` ou dans `.env`, qui ne doit contenir aucun mot de passe ; le mot de passe est lu par libpq dans `pgpass` |
| `etl.py` | Orchestrateur des 7 étapes et journal |
| `dictionnaire.py` | `docs/donnees/dictionnaire.html`, `dictionnaire_colonnes.csv`, `domaines.csv` |
| `metadonnees.py` | `docs/metadonnees/<jeu>.xml` et `index.html`. Les éléments obligatoires INSPIRE sont vérifiés à chaque génération |
| `schemas_modele.py` | `docs/img/mcd_sig_montreuil.*` (Merise) et `docs/img/mpd_<schema>.*`. Mise en page en Python pur, sans Graphviz ; PNG produit par Inkscape |
| `executer_modele_qgis.py` | Exécute le modèle graphique QGIS `qgis/modeles/preparation_couche.model3` par `qgis_process` (voir `qgis/README.md`) |

## Équivalences ArcGIS

| Besoin | ArcGIS | Ici |
|---|---|---|
| Enchaîner les traitements | ModelBuilder, script ArcPy | `etl.py` + SQL versionné ; modèle graphique QGIS pour la préparation d'une couche |
| Domaines de valeurs codées | Domaines de géodatabase | Tables `dom_*` + clés étrangères |
| Domaines de plage | Domaines « range » | Contraintes `CHECK` |
| Règles de topologie | Topologie de géodatabase | Contraintes géométriques + contrôles TOP (pgRouting, PostGIS) |
| Data Reviewer | Data Reviewer | `scripts/03_qualite` (catalogue de contrôles, anomalies localisées, rapport HTML) |
| Métadonnées | Éditeur de métadonnées ArcGIS (style INSPIRE) | Fiches ISO 19139 générées depuis la base |
