# Collecte des données ouvertes (Phase 2)

Tout se relance par script : il n'y a aucune manipulation manuelle.

```powershell
.venv\Scripts\python.exe scripts\01_collecte\00_emprise.py
.venv\Scripts\python.exe scripts\01_collecte\collecter.py
```

| Fichier | Rôle |
|---|---|
| `00_emprise.py` | Construit les emprises à partir d'ADMIN EXPRESS COG : Montreuil + 500 m (emprise de collecte) et Est Ensemble + 500 m (contexte). Liste les codes INSEE concernés. |
| `sources.py` | **Déclaration unique** des jeux : producteur, page de référence, licence vérifiée, méthode d'accès, zone. Elle liste aussi les sources écartées, avec la raison. |
| `commun.py` | Session HTTP avec relances, téléchargement en cache, lecteurs génériques (WFS de la Géoplateforme, Opendatasoft, ArcGIS REST), sélection spatiale, écriture GeoPackage, contrôles de qualité. |
| `lecteurs.py` | Lecteurs des jeux diffusés en fichiers : cadastre, BAN, Geovelo, BAAC, IRVE, BPE, recensement, Filosofi, Géorisques. |
| `collecter.py` | Exécute la collecte et met à jour `data/catalogue_sources.csv` et `data/sources_non_retenues.csv`. |
| `veille.py` | Veille des sources (Phase 6) : compare, sans rien télécharger, la date de chaque jeu en ligne à celle du catalogue. États : NOUVELLE VERSION, À JOUR, FLUX CONTINU (WFS, ArcGIS REST, OpenStreetMap), À VÉRIFIER. Résultat dans `data/interim/veille_sources.csv` et dans le journal. Option `--seulement`. Utilisé par `procedures/01_mise_a_jour_couche.md`. |

Options de `collecter.py` :
- `--seulement osm_ ban_` : ne collecte que les identifiants qui commencent par ces préfixes ;
- `--forcer` : retélécharge les fichiers bruts au lieu de réutiliser `data/raw/`.

Règles appliquées :
- **Stockage en Lambert-93** (EPSG:2154).
- **Sélection** : on garde les objets qui intersectent la zone, sans les découper.
- **Fichiers bruts** : conservés dans `data/raw/<id>/` ; **couches normalisées** dans `data/interim/collecte/<id>.gpkg`. Les deux dossiers sont exclus du dépôt : on les régénère par script.
- **Catalogue** : nombre d'objets, géométries invalides, vides et doublons recalculés à chaque collecte, puis reportés dans `remarques_qualite`.
- **Échec d'une source** : la collecte continue. Le statut « ÉCHEC » est écrit dans le catalogue, et la trace dans `data/raw/<id>/erreur.txt`.
- **OpenStreetMap** : interrogé par osmnx via Overpass, avec bascule sur deux instances miroirs si le serveur principal est saturé. Les réponses sont mises en cache dans `.cache/osmnx/`.
