# Contrôle qualité (Phases 3 et 6)

*Projet personnel – démonstration.*

Mode d'emploi complet : `procedures/02_controle_qualite.md`.

| Fichier | Rôle |
|---|---|
| `controles.py` | Catalogue des 25 contrôles (familles GEO, TOP, DBL, CPL, COH) : sévérité, seuil, requête de comptage, requête des anomalies localisées |
| `controle_qualite.py` | Exécute les contrôles, enregistre l'exécution dans le schéma `qualite`, puis produit le rapport. Options `--commentaire`, `--codes`, `--rapport-seul` |
| `rapport.py`, `gabarits/` | Rapport HTML `docs/qualite/rapport_qualite.html` et liste `docs/qualite/anomalies.csv` |
| `ecarts_mise_a_jour.py` | Phase 6, mise à jour d'une couche : `--photo` copie l'état publié (chiffres clés, catalogue, couches collectées) ; sans option, compare effectifs et chiffres clés à la photo et marque « À EXPLIQUER » tout écart de plus de 5 % (`--seuil`) ; `--restaurer` revient à la photo. Résultat dans `data/interim/ecarts_mise_a_jour.csv` |

Dans la chaîne complète, l'étape `qualite` de `scripts/02_etl/etl.py` lance `controle_qualite.py`.
