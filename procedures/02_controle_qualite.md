# Procédure 02 – Contrôler la qualité des données

*Projet personnel – démonstration. Version 1.0 du 01/12/2026.*

| | |
|---|---|
| **Objet** | Vérifier la base `sig_montreuil` avant toute publication, décider quoi corriger, documenter le reste |
| **Qui** | Le ou la chargé·e de projets SIG lance et lit les contrôles ; le référent métier tranche sur un échec MAJEUR |
| **Quand** | À chaque intégration (étape `qualite` de la chaîne ETL), avant chaque publication, et une revue mensuelle des tendances |
| **Durée** | 10 secondes de calcul ; 15 à 30 minutes de lecture selon le nombre d'alertes |
| **Équivalent ArcGIS** | Data Reviewer (règles, sessions de contrôle, anomalies localisées) |

## 1. Le dispositif

Quatre niveaux de contrôle se suivent, de la donnée reçue jusqu'au rendu publié :

| Niveau | Ce qui est vérifié | Outil |
|---|---|---|
| Données reçues | Géométries invalides, vides, doublons, nombre d'objets, licence | `scripts/01_collecte/collecter.py` (colonne `remarques_qualite` du catalogue) |
| Base | 25 contrôles : géométrie, topologie, doublons, complétude, cohérence | `scripts/03_qualite/controle_qualite.py` |
| Analyses | 42 chiffres recalculés indépendamment, en Python, sans réutiliser le SQL | `scripts/04_analyses/10_verification.py` |
| Rendus | Chiffres du récit, dates citées, liens, pages en bureau et en mobile | `06_verifier_recit.py`, `11_tester_portail.py` |

La base elle-même empêche une partie des défauts : géométries typées en Lambert-93, valides et non vides (contraintes
CHECK), valeurs codées limitées à leur domaine (clés étrangères vers les tables `dom_*`).

### Les 25 contrôles de la base

| Famille | Contrôles (sévérité, seuil toléré) |
|---|---|
| **GEO** Géométrie | GEO_01 invalides dans les données reçues (mineur, 1 %) ; GEO_02 invalides dans la base métier (**bloquant**, 0 %) ; GEO_03 sans géométrie à la réception (mineur, 1 %) ; GEO_04 tronçons de moins de 1 m (info) |
| **TOP** Topologie | TOP_01 connexité du réseau routier (mineur, 2 %) ; TOP_02 connexité du réseau piéton (**majeur**, 1 %) ; TOP_03 impasses (info) ; TOP_04 extrémités non raccordées à moins de 1 m (mineur, 0,5 %) ; TOP_05 recouvrements entre quartiers (mineur, 0 %) ; TOP_06 écart quartiers / limite communale (info) |
| **DBL** Doublons | DBL_01 identifiants en double (**majeur**, 0,1 %) ; DBL_02 arbres superposés (info) ; DBL_03 doublons géométriques (mineur, 1 %) |
| **CPL** Complétude | CPL_01 tronçons sans nom (mineur, 5 %) ; CPL_02 accessibilité des passages piétons (mineur, 5 %) ; CPL_03 capacité du stationnement vélo (info) ; CPL_04 essence des arbres (mineur, 10 %) ; CPL_05 IRIS sans population (**majeur**, 0 %) |
| **COH** Cohérence | COH_01 adresses sans tronçon de la même voie (mineur, 2 %) ; COH_02 libellés BAN / BD TOPO divergents (mineur, 1 %) ; COH_03 stationnement payant sans tronçon BD TOPO (**majeur**, 2 %) ; COH_04 nom de voie du stationnement (mineur, 5 %) ; COH_05 commune déclarée des accidents (mineur, 2 %) ; COH_06 données Ville hors quartiers (mineur, 1 %) ; COH_07 valeurs hors domaine des passages piétons (mineur, 2 %) |

La définition de référence (requêtes SQL, descriptions) est dans `scripts/03_qualite/controles.py` ; le catalogue
est recopié dans la table `qualite.controle` à chaque exécution.

### Règle de statut

| Sévérité | Taux d'anomalies ≤ seuil | Taux > seuil |
|---|---|---|
| BLOQUANT | CONFORME si aucune anomalie | **ÉCHEC** dès la première anomalie |
| MAJEUR | CONFORME | **ÉCHEC** |
| MINEUR | CONFORME | ALERTE |
| INFO | INFO (indicateur de suivi, sans jugement) | INFO |

## 2. Lancer les contrôles

```powershell
# tous les contrôles, avec un commentaire enregistré dans qualite.execution
.venv\Scripts\python.exe scripts\03_qualite\controle_qualite.py --commentaire "mise à jour Geovelo du 01/12/2026"

# quelques contrôles seulement, après une correction ciblée
.venv\Scripts\python.exe scripts\03_qualite\controle_qualite.py --codes TOP_02,COH_03

# régénérer le rapport de la dernière exécution, sans recalcul
.venv\Scripts\python.exe scripts\03_qualite\controle_qualite.py --rapport-seul
```

Dans la chaîne complète, l'étape `qualite` de `scripts/02_etl/etl.py` fait la même chose.

## 3. Lire les résultats

1. **Rapport** `docs/qualite/rapport_qualite.html` : synthèse par statut, tableau des 25 contrôles par famille,
   carte des anomalies et extrait du journal ETL. Il est publié sur le portail.
2. **Liste des anomalies** `docs/qualite/anomalies.csv` : une ligne par objet en défaut, avec ses coordonnées
   Lambert-93 et WGS 84.
3. **Dans QGIS**, ajouter la couche PostGIS `qualite.anomalie` (points) avec le filtre de la dernière exécution, puis
   la symboliser par catégories sur `code_controle` :

```sql
"id_execution" = (SELECT max(id_execution) FROM qualite.resultat)
```

4. **Tendance** : comparer les deux dernières exécutions pour voir ce qui s'améliore ou se dégrade.

```sql
SELECT r.code_controle, p.taux_pct AS taux_precedent, r.taux_pct AS taux_actuel, p.statut AS avant, r.statut AS apres
FROM qualite.resultat r
JOIN qualite.resultat p ON p.code_controle = r.code_controle
 AND p.id_execution = (SELECT max(id) FROM qualite.execution WHERE id < (SELECT max(id) FROM qualite.execution))
WHERE r.id_execution = (SELECT max(id) FROM qualite.execution)
  AND (r.statut <> p.statut OR abs(r.taux_pct - p.taux_pct) > 0.5)
ORDER BY r.code_controle;
```

## 4. Traiter selon le statut

| Statut | Décision | Qui |
|---|---|---|
| ÉCHEC d'un contrôle BLOQUANT | **Pas de publication.** Corriger la cause (règle ETL, source), relancer la chaîne, recontrôler | Chargé·e de projets SIG |
| ÉCHEC d'un contrôle MAJEUR | Corriger, ou documenter la limite dans le JOURNAL et dans la note des rendus concernés. Publication possible seulement avec l'accord écrit du référent métier | Référent métier |
| ALERTE (contrôle MINEUR) | Noter dans le JOURNAL ; signaler au producteur si le défaut vient de la source ; suivre la tendance | Chargé·e de projets SIG |
| INFO | Suivre l'indicateur d'une exécution à l'autre | – |

**Où corriger** : une correction durable se fait à la source ou dans une règle versionnée, jamais dans les fichiers
publiés, ni à la main dans la base (la correction serait perdue au prochain chargement).

| Origine du défaut | Correction |
|---|---|
| Erreur du producteur (Montreuil Data, IGN, Data ES…) | Signalement au producteur, avec la liste des objets tirée de `anomalies.csv` ; en attendant, règle de contournement dans `db/etl/` |
| Donnée issue d'OpenStreetMap | Correction dans OpenStreetMap si elle est vérifiée sur le terrain ou sur photographie aérienne ; reprise à la collecte suivante |
| Règle d'intégration à revoir | Modification du SQL de `db/etl/` ou d'un domaine `db/domaines/*.csv`, relue puis versionnée |
| Seuil inadapté | Nouveau seuil dans `scripts/03_qualite/controles.py`, avec la justification dans le JOURNAL |

### Exemple réel : COH_03 en échec

Au 01/12/2026, 46 emplacements de stationnement payant sur 877 (5,25 %, seuil 2 %) référencent un tronçon BD TOPO
qui n'existe plus. L'analyse (JOURNAL, Phase 3) montre que les identifiants `cleabs` du jeu de la Ville (2021) ont
changé dans les éditions suivantes de la BD TOPO : ce n'est pas une erreur de chargement. **Décision** :
- défaut documenté ;
- aucun indicateur publié ne repose sur cette jointure ;
- correction prévue par rapprochement géométrique, plutôt que par identifiant.

## 5. Ajouter ou modifier un contrôle

1. Déclarer le contrôle dans `scripts/03_qualite/controles.py` :
   - un code dans sa famille (`COH_08`…), un libellé, une sévérité et un seuil justifiés ;
   - une requête qui compte les objets contrôlés ;
   - une requête qui renvoie les objets en anomalie, avec un point de localisation.
2. L'exécuter seul (`--codes COH_08`), ouvrir ses anomalies dans QGIS et vérifier quelques cas à la main.
3. Relancer tous les contrôles, puis consigner dans le JOURNAL la raison du contrôle et son premier résultat.

## 6. Avant chaque publication : liste de vérification

- [ ] Aucun contrôle BLOQUANT en échec.
- [ ] Chaque échec MAJEUR corrigé, ou documenté avec l'accord du référent métier.
- [ ] `10_verification.py` : toutes les vérifications indépendantes réussies.
- [ ] `ecarts_mise_a_jour.py` : aucun écart « À EXPLIQUER » sans explication.
- [ ] `06_verifier_recit.py` : chiffres du récit conformes.
- [ ] `11_tester_portail.py` : code de sortie 0.
- [ ] Données simulées marquées **DONNÉES FICTIVES – démonstration** dans le nom de fichier, la légende et la page.
