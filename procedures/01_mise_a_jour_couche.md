# Procédure 01 – Mettre à jour une couche, de la source à la publication

*Projet personnel – démonstration. Version 1.0 du 01/12/2026.*

| | |
|---|---|
| **Objet** | Remplacer une couche par la nouvelle version publiée par son producteur, jusqu'aux rendus en ligne |
| **Qui** | Le ou la chargé·e de projets SIG exécute ; le référent métier valide les écarts (voir la fiche de gouvernance) |
| **Quand** | Selon le calendrier de rafraîchissement de la fiche de gouvernance, ou quand la veille signale une nouvelle version utile |
| **Durée** | Environ 20 minutes de traitements, plus le temps d'expliquer les écarts |
| **Prérequis** | Environnement `.venv`, base `sig_montreuil` accessible (mot de passe lu dans `pgpass`, jamais dans le dépôt), QGIS 3.34 LTR, Inkscape 1.4, Google Chrome |
| **Exemple suivi** | Aménagements cyclables Geovelo : la veille du 01/12/2026 signale l'extraction `france-20261201` (collectée : `france-20261103`) |

Toutes les commandes se lancent depuis la racine du projet, dans PowerShell. Chaque script écrit une trace dans la
table `qualite.journal_etl` : aucune étape ne se fait à la main sans être décrite ici.

## Vue d'ensemble

| Étape | Action | Outil | Point de contrôle |
|---|---|---|---|
| 1 | Détecter et qualifier la nouvelle version | `scripts/01_collecte/veille.py` | Licence et structure inchangées |
| 2 | Photographier l'état de référence | `scripts/03_qualite/ecarts_mise_a_jour.py --photo` | Photo enregistrée |
| 3 | Collecter la nouvelle version | `scripts/01_collecte/collecter.py` | Statut « ok » au catalogue |
| 4 | Intégrer dans la base | `scripts/02_etl/etl.py` | Journal sans ERREUR |
| 5 | Contrôler la qualité | procédure 02 | Aucun contrôle BLOQUANT en échec |
| 6 | Recalculer et mesurer les écarts | `etl.py`, `ecarts_mise_a_jour.py` | Chaque écart « À EXPLIQUER » est expliqué |
| 7 | Régénérer les rendus | `scripts/05_rendus/02` à `10` | Cartes et pages relues |
| 8 | Vérifier le site | `scripts/05_rendus/11_tester_portail.py` | 0 échec |
| 9 | Publier et tracer | Git, GitHub Pages, `JOURNAL.md` | Page en ligne à jour |

## 1. Détecter et qualifier la nouvelle version

```powershell
.venv\Scripts\python.exe scripts\01_collecte\veille.py
```

La veille compare, sans rien télécharger, la date de chaque jeu en ligne à celle du catalogue
(`data/catalogue_sources.csv`). Elle classe chaque source : « NOUVELLE VERSION », « À JOUR », « FLUX CONTINU »
(WFS, ArcGIS REST, OpenStreetMap : pas de date de version) ou « À VÉRIFIER » (source injoignable).

Avant de lancer une mise à jour, ouvrir la page du producteur et vérifier trois points :

1. **La licence n'a pas changé.** Si elle a changé, arrêter : la décision revient au référent données (fiche de gouvernance).
2. **La structure n'a pas changé** (noms de colonnes, nomenclature). Si elle a changé, la transformation (`db/etl/*.sql`)
   ou le lecteur (`scripts/01_collecte/lecteurs.py`) doit être adapté et relu avant l'étape 4.
3. **La mise à jour est utile.** Plusieurs portails changent la date de modification chaque jour (stations Vélib',
   arrêts IDFM, annuaire de l'Éducation) sans changement de fond. On suit alors le calendrier de la fiche de gouvernance.

## 2. Photographier l'état de référence

```powershell
.venv\Scripts\python.exe scripts\03_qualite\ecarts_mise_a_jour.py --photo geovelo_amenagements_cyclables
```

Copie dans `data/interim/avant_mise_a_jour/` les chiffres clés publiés, le catalogue des sources et la couche
collectée actuelle. Cette photo sert à mesurer les écarts (étape 6) et au retour arrière.

Dans le dépôt Git, travailler sur une branche dédiée : `git switch -c maj/geovelo-2026-12-01`.

## 3. Collecter la nouvelle version

```powershell
.venv\Scripts\python.exe scripts\01_collecte\collecter.py --seulement geovelo_
```

- Le lecteur choisit la ressource la plus récente du jeu, la télécharge dans `data/raw/<id>/` et écrit la couche
  normalisée, en Lambert-93 et limitée à l'emprise, dans `data/interim/collecte/<id>.gpkg`.
- **Contrôle** : dans `data/catalogue_sources.csv`, la ligne de la source doit avoir le statut « ok », le nouveau
  millésime, et un nombre d'objets plausible. La colonne `remarques_qualite` donne les géométries invalides, vides et
  en double.
- En cas d'échec, le statut commence par « ÉCHEC » et la trace complète est dans `data/raw/<id>/erreur.txt`. On garde
  alors la version précédente : rien n'a changé dans la base.

## 4. Intégrer dans la base

```powershell
.venv\Scripts\python.exe scripts\02_etl\etl.py --etapes transit,transformation
```

- `transit` recopie la couche brute ; `transformation` exécute `db/etl/*.sql` : typage, domaines de valeurs, géométries
  validées, rattachement aux quartiers.
- **Contrôle** : aucune ligne en ERREUR dans le journal. Une ligne en AVERTISSEMENT (doublons écartés, objets sans
  géométrie) se lit dans la colonne `message` :

```sql
SELECT etape, objet, nb_lignes, statut, message
FROM qualite.journal_etl
WHERE lancement = (SELECT max(lancement) FROM qualite.journal_etl WHERE etape = 'transformation')
  AND statut <> 'OK';
```

- Une valeur hors domaine fait échouer la transformation : la base refuse toute valeur qui n'est pas dans la table
  `dom_*` correspondante. On complète alors le domaine (`db/domaines/*.csv`) ou la correspondance dans `db/etl/`,
  jamais la donnée à la main.

## 5. Contrôler la qualité

```powershell
.venv\Scripts\python.exe scripts\02_etl\etl.py --etapes qualite
```

Lire le rapport `docs/qualite/rapport_qualite.html` selon la procédure 02. **Condition pour continuer** : aucun
contrôle BLOQUANT en échec, et chaque contrôle MAJEUR en échec corrigé ou documenté dans le JOURNAL.

## 6. Recalculer les analyses et mesurer les écarts

```powershell
.venv\Scripts\python.exe scripts\02_etl\etl.py --etapes analyses,documentation
.venv\Scripts\python.exe scripts\03_qualite\ecarts_mise_a_jour.py
```

- `analyses` recalcule les cas d'usage, les chiffres clés et le jeu open data, puis lance la vérification
  indépendante (`scripts/04_analyses/10_verification.py`, 42 contrôles recalculés en Python).
- `documentation` régénère le dictionnaire de données et les fiches de métadonnées : dates et effectifs suivent.
- `ecarts_mise_a_jour.py` compare les effectifs des tables (deux derniers passages du journal) et chaque chiffre clé
  à la photo. Tout écart de plus de 5 % est marqué « À EXPLIQUER ».
- **Contrôle** : chaque écart « À EXPLIQUER » a une explication écrite dans le JOURNAL (nouveaux aménagements réels,
  correction du producteur, changement de méthode…). Un écart inexpliqué bloque la publication.

## 7. Régénérer les rendus

On relance toute la suite, pour qu'aucun rendu ne reste sur l'ancienne version :

```powershell
.venv\Scripts\python.exe scripts\05_rendus\02_export_web.py
& "C:\Program Files\QGIS 3.34.12\bin\python-qgis-ltr.bat" scripts\05_rendus\03_cartes_qgis.py
.venv\Scripts\python.exe scripts\05_rendus\04_finition.py
.venv\Scripts\python.exe scripts\05_rendus\06_verifier_recit.py
.venv\Scripts\python.exe scripts\05_rendus\07_modele_desserte.py
.venv\Scripts\python.exe scripts\05_rendus\08_projet_qfield.py
.venv\Scripts\python.exe scripts\05_rendus\09_pages_portail.py
.venv\Scripts\python.exe scripts\05_rendus\12_procedures.py
.venv\Scripts\python.exe scripts\05_rendus\10_captures_portail.py
```

Le texte de certaines pages est écrit à la main : si un chiffre ou une date a changé, il faut le corriger.

| Fichier | À mettre à jour | Contrôle automatique |
|---|---|---|
| `docs/recit/index.html` | chiffres cités, dates de téléchargement et de calcul | `06_verifier_recit.py` (chiffres), `11_tester_portail.py` (date) |
| `docs/cartes/velo/index.html` | date d'extraction Geovelo (`dateDonnees`) | `11_tester_portail.py` |
| `docs/cartes/fraicheur/index.html` | date de téléchargement des données de L'Institut Paris Region | `11_tester_portail.py` |
| `docs/methode/index.html` | chiffres du modèle de desserte | `docs/analyses/contre_validation_desserte.json` |
| `docs/index.html` | date « Mise à jour » et `data-date` de la fiche concernée | relecture |

Le tableau de bord, les couches web, les cartes imprimées et les pages Données lisent leurs chiffres et leurs dates
dans les fichiers produits : ils n'ont pas de texte à reprendre.

**Relecture à l'écran** (sur `cartes/exports/apercu/` et `docs/cartes-imprimees/`) : légende complète, aucune étiquette
coupée, titre, sources, date, licence, nord et échelle présents ; mention **DONNÉES FICTIVES – démonstration** sur
la carte de voirie.

## 8. Vérifier le site

```powershell
.venv\Scripts\python.exe scripts\05_rendus\11_tester_portail.py
```

Le script vérifie les liens, ouvre chaque page en bureau et en mobile, teste le catalogue du portail et la
cohérence des dates citées avec le catalogue. **Condition pour publier** : code de sortie 0 (aucun échec).

## 9. Publier et tracer

```powershell
git add data/catalogue_sources.csv docs cartes qfield
git commit -m "maj(geovelo): extraction du 01/12/2026"
git push
```

- Fusionner la branche `maj/…` dans `main` après relecture du diff (`git diff main --stat`). GitHub Pages republie
  `docs/` en quelques minutes ; ouvrir la page en ligne et vérifier la date affichée.
- Ajouter au `JOURNAL.md` une entrée datée : source, ancien et nouveau millésime, écarts « À EXPLIQUER » et leur
  explication, contrôles qualité en échec et leur traitement.

## Retour arrière

**Avant publication**, si un contrôle bloque ou si un écart reste inexpliqué :

```powershell
.venv\Scripts\python.exe scripts\03_qualite\ecarts_mise_a_jour.py --restaurer
.venv\Scripts\python.exe scripts\02_etl\etl.py --etapes transit,transformation,qualite,analyses,documentation
```

Puis relancer l'étape 7, ou abandonner la branche Git : `git switch main` et `git branch -D maj/…`.

**Après publication**, annuler le commit de mise à jour (`git revert <commit>`) : Pages republie la version
précédente. La base se remet au même état par la restauration ci-dessus.

## Répétition du 01/12/2026

La procédure a été rejouée de bout en bout sur les données déjà collectées. Deux étapes n'ont pas été rejouées :
- l'étape 3 : la veille signale bien la nouvelle extraction Geovelo, mais elle n'a pas été appliquée, car elle
  modifierait des chiffres déjà publiés et attend une décision ;
- l'étape 9 : le dépôt n'existe pas encore.

Résultat attendu et obtenu : aucun écart, contrôles inchangés, site sans échec.

| Étape | Résultat | Durée |
|---|---|---|
| 1. Veille | 51 sources : 8 nouvelles versions, 18 à jour, 25 flux continus | 5 s |
| 2. Photo | Chiffres clés, catalogue et couche Geovelo copiés | < 1 s |
| 4. Intégration | 0 erreur ; 4 avertissements déjà connus (doublons écartés, tronçons sans nom, objets sans géométrie) | 77 s |
| 5. Qualité | Même résultat qu'à l'exécution précédente : COH_03 en échec, documenté | 8 s |
| 6. Analyses et écarts | 42 vérifications indépendantes réussies ; 152 effectifs et chiffres clés identiques à la photo | 40 s |
| 7. Rendus | Tous les scripts sans erreur ; 45 chiffres du récit retrouvés ; modèle QGIS et projet QField contrôlés (19 contrôles sur 19) | 7 à 8 min, dont modèle QGIS 110 s, cartes 59 s, finition 46 s |
| 8. Site | 605 liens, 18 pages en bureau et en mobile, 42 vérifications du catalogue, 3 dates : 0 échec | 87 s |
