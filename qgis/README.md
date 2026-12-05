# QGIS : modèles graphiques (équivalents ModelBuilder)

Deux modèles du modeleur graphique de QGIS 3.34 LTR, construits par script et versionnés :

| Modèle | Rôle | Équivalent ArcGIS Pro |
|---|---|---|
| `modeles/preparation_couche.model3` | Préparer une couche collectée avant intégration | ModelBuilder (Project, Repair Geometry, Select By Location…) |
| `modeles/zone_desserte_a_pied.model3` | Zone desservie à pied sur le réseau et bâtiments desservis | ModelBuilder + Network Analyst (Service Area) |

## 1. Préparation d'une couche

`modeles/preparation_couche.model3` est un modèle du modeleur graphique de QGIS 3.34 LTR, intitulé « Préparation d'une couche pour sig_M ». Il joue le même rôle qu'un modèle ModelBuilder appelé depuis ArcPy.

![Modèle « Préparation d'une couche » ouvert dans le Concepteur de modèles de QGIS](../docs/img/captures/concepteur-preparation.png)

*Le modèle ouvert dans le Concepteur de modèles de QGIS 3.34. Schéma seul, en vectoriel : [SVG](../docs/img/modele_preparation_couche.svg).*

| # | Étape (algorithme QGIS) | Équivalent ArcGIS Pro |
|---|---|---|
| 1 | Reprojeter en EPSG:2154 (`native:reprojectlayer`) | Project |
| 2 | Réparer les géométries (`native:fixgeometries`) | Repair Geometry |
| 3 | Extraire par localisation : intersecte l'emprise Montreuil + 500 m (`native:extractbylocation`) | Select Layer By Location + Copy Features |
| 4 | Supprimer les géométries en double (`native:deleteduplicategeometries`) | Delete Identical |
| 5 | Ajouter le champ `source` (`native:fieldcalculator`) | Calculate Field |
| 6 | Ajouter le champ `date_import`, horodatage `now()` (`native:fieldcalculator`) | Calculate Field |

**Paramètres** :
- `couche_source` : couche vecteur ;
- `emprise` : couche polygone ;
- `identifiant_source` : texte, identifiant dans `ref.source`.

**Sortie** : `couche_de_sortie`.

### Régénérer le modèle et son image

Le fichier `.model3` n'est pas édité à la main : il est construit par script, ce qui le rend reproductible et lisible dans Git.

```powershell
& "C:\Program Files\QGIS 3.34.12\bin\python-qgis-ltr.bat" qgis\modeles\creer_modele_preparation.py
```

Le script écrit le `.model3`, valide chaque algorithme enfant et exporte le schéma du modèle dans `docs/img/modele_preparation_couche.svg` et `.png`.

Il tourne dans un **profil QGIS temporaire** : le profil de l'utilisateur, ses connexions et ses modèles ne sont ni lus ni modifiés.

Les captures du Concepteur de modèles (`docs/img/captures/concepteur-*.png`) se refont ensuite, pour les deux modèles :

```powershell
& "C:\Program Files\QGIS 3.34.12\bin\python-qgis-ltr.bat" qgis\modeles\capturer_concepteur.py
```

Le script ouvre la vraie fenêtre du Concepteur, en français, sans l'afficher à l'écran, puis la capture. Il tourne lui aussi dans un profil temporaire et ne touche pas à une session QGIS ouverte.

### Exécuter le modèle depuis la chaîne Python

```powershell
.venv\Scripts\python.exe scripts\02_etl\executer_modele_qgis.py osm_mobilier osm_stationnement_velo
.venv\Scripts\python.exe scripts\02_etl\executer_modele_qgis.py osm_mobilier --sortie postgis
```

- **Lancement** : `qgis_process` reçoit les paramètres en JSON sur l'entrée standard.
- **Sortie** : `data/interim/modele/<id>.gpkg`, ou la table `transit.<id>__modele` avec `--sortie postgis`.
- **Connexion PostGIS** : une URI sans mot de passe, lu par libpq dans `pgpass`. Aucune connexion n'est ajoutée au profil QGIS.
- **Journal** : chaque exécution est inscrite dans `qualite.journal_etl` (étape `modele_qgis`).

**Résultats de test (30/11/2026)** :

| Couche | Objets en entrée | Objets en sortie |
|---|---:|---:|
| `osm_mobilier` | 1 214 | 1 210 |
| `osm_stationnement_velo` | 642 | 630 |
| `montreuil_arbres_voirie` | 505 | 163 |

> **Limite connue** : la suppression générique des doublons géométriques ne convient pas aux arbres de voirie de la Ville. Plusieurs arbres réels y partagent un même point (localisation à l'adresse) : 505 objets n'en donneraient plus que 163.
>
> La chaîne SQL conserve donc ces arbres et les signale par le contrôle DBL_02. Le modèle est réservé aux couches où un doublon géométrique est une erreur (mobilier, stationnement).

## 2. Zone de desserte à pied (analyse de réseau)

`modeles/zone_desserte_a_pied.model3` calcule la zone desservie à pied depuis des points de destination en suivant le réseau piéton (et non à vol d'oiseau), puis sélectionne les bâtiments desservis. C'est la version « bureau » du calcul pgRouting de la Phase 4 : un agent peut la relancer dans QGIS sur d'autres destinations (écoles, entrées de parcs, arrêts de bus) sans écrire de SQL.

![Modèle « Zone de desserte à pied » ouvert dans le Concepteur de modèles de QGIS](../docs/img/captures/concepteur-desserte.png)

*Le modèle ouvert dans le Concepteur de modèles de QGIS 3.34. Schéma seul, en vectoriel : [SVG](../docs/img/modele_zone_desserte.svg).*

| # | Étape (algorithme QGIS) | Équivalent ArcGIS Pro |
|---|---|---|
| 1 | Zone de desserte depuis une couche de points (`native:serviceareafromlayer`), plus court chemin, réseau non orienté, tolérance 0,5 m | Network Analyst : Service Area |
| 2 | Tampon fusionné autour des portions de rues atteintes (`native:buffer`, *dissolve*) | Buffer (Dissolve All) |
| 3 | Point à l'intérieur de chaque bâtiment (`native:pointonsurface`) | Feature To Point (Inside) |
| 4 | Extraire par localisation : intersecte la zone (`native:extractbylocation`) | Select Layer By Location |

**Paramètres** :
- `reseau` : lignes du réseau piéton (ici `mobilite.reseau_pieton_arc`, OpenStreetMap, ODbL) ;
- `destinations` : points de destination ;
- `batiments` : bâtiments ou logements, points ou polygones ;
- `distance` : distance à pied maximale, 500 m par défaut ;
- `tampon` : largeur de la bande d'accès autour des rues atteintes, 30 m par défaut.

**Sorties** : `zone_desservie` (polygone) et `batiments_desservis` (points).

### Régénérer, exécuter et contre-valider

```powershell
& "C:\Program Files\QGIS 3.34.12\bin\python-qgis-ltr.bat" qgis\modeles\creer_modele_desserte.py
.venv\Scripts\python.exe scripts\05_rendus\07_modele_desserte.py
```

Le second script exporte les entrées de PostGIS vers `data/interim/modele_desserte/entrees.gpkg`, lance le modèle par `qgis_process` (profil temporaire) et écrit `docs/analyses/contre_validation_desserte.json`.

> Les algorithmes d'analyse de réseau de QGIS exigent un projet ouvert. En ligne de commande, le script fournit un projet vide en Lambert-93 (`projet_calcul.qgs`, régénéré à chaque exécution). Sans lui, `qgis_process` s'arrête.

**Contre-validation (cas sport, 43 équipements en accès libre, 18 447 bâtiments, 500 m, bande de 30 m)** :

| Contrôle | Question | Résultat |
|---|---|---|
| 1. Modèle QGIS / Phase 4 (pgRouting) | Le modèle retrouve-t-il le résultat publié ? | Accord sur 85,6 % des bâtiments ; 55,2 % des 6-17 ans desservis (QGIS) contre 51,5 % (Phase 4) |
| 2. Même règle dans PostGIS / pgRouting | À règle identique, les deux outils concordent-ils ? | Accord sur 99,96 % des bâtiments ; 8 résidus, tous entre 29,83 et 29,99 m de la rue |

Lecture :
- **Contrôle 1.** Les écarts viennent des règles, pas des outils. La Phase 4 compte le trajet complet : de la porte à la rue, puis de la rue à l'équipement. Le modèle QGIS ne compte que le réseau et retient tout bâtiment proche d'une rue atteinte.
  - 1 809 bâtiments ne sont desservis que selon QGIS. Leur distance complète médiane est de 533 m : ils sont juste au-delà du seuil une fois les accroches comptées.
  - 851 bâtiments ne sont desservis que selon la Phase 4. Tous sont à plus de 30 m de la rue la plus proche : cœurs d'îlot, résidences en retrait.
- **Contrôle 2.** Les 8 résidus sont des effets de bord géométriques. Le tampon QGIS est un polygone inscrit dans le cercle (8 segments par quart de cercle), et le graphe a une tolérance topologique de 0,5 m.

**Conclusion** : le modèle est juste, et la Phase 4 reste la référence pour les chiffres publiés, car elle compte le trajet réel. Le modèle sert à explorer de nouvelles destinations. Ses chiffres sont un peu plus optimistes (+3,7 points ici), à signaler dans toute note.
