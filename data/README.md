# Données

*Projet personnel – démonstration.*

| Fichier ou dossier | Versionné | Contenu |
|---|---|---|
| `catalogue_sources.csv` | oui | Une ligne par jeu collecté : producteur, page de référence, licence, date de téléchargement, millésime, format, nombre d'objets, remarques qualité, statut de la collecte |
| `sources_non_retenues.csv` | oui | Jeux étudiés puis écartés, avec la raison (licence absente, accès restreint, série arrêtée…) et l'alternative retenue |
| `nomenclatures.csv` | oui | Nomenclatures téléchargées (INSEE BPE) avec leur empreinte SHA-256 |
| `raw/` | non | Fichiers bruts téléchargés (environ 4 Go), régénérés par `scripts/01_collecte/collecter.py` |
| `interim/` | non | Couches normalisées en Lambert-93 (`collecte/*.gpkg`), résultats de la veille et des écarts, photo avant mise à jour |

Les fichiers CSV sont en UTF-8 avec BOM, séparateur point-virgule, pour une ouverture directe dans un tableur.
