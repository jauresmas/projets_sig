# Cas d'usage (Phase 4)

*Projet personnel – démonstration.*

Cinq analyses répondent à des questions concrètes d'un service Aménagement et mobilités durables. Elles sont toutes
scriptées, rejouées à chaque exécution de la chaîne et vérifiées par un recalcul indépendant.

```powershell
.venv\Scripts\python.exe scripts\02_etl\etl.py --etapes analyses,documentation   # dans la chaîne complète
.venv\Scripts\python.exe scripts\04_analyses\analyses.py                          # analyses seules
.venv\Scripts\python.exe scripts\04_analyses\analyses.py 05 09 10                 # quelques fichiers
```

Les fichiers `NN_*.sql` / `NN_*.py` sont exécutés dans l'ordre par `analyses.py` et tracés dans
`qualite.journal_etl` (étape `analyses`). Les scripts SQL suivent la convention de `db/etl` : une transaction par
fichier, en-tête `-- cibles :`, et un `RAISE NOTICE 'ATTENTION …'` qui fait passer l'étape en avertissement.
`04_velo.sql` supprime en cascade la vue de publication open data ; `07_opendata.sql` la recrée : lancer les deux.
`04_velo_candidats.sql` se relance seul (`analyses.py 04_velo_`) : il lit les tables de `04_velo.sql` sans les modifier.

| Fichier | Rôle | Tables ou fichiers produits |
|---|---|---|
| `01_population_batiment.sql` | Population des IRIS répartie sur les bâtiments d'habitation | `socio.ana_population_batiment` |
| `02_simulation_voirie_fictif.py` | **DONNÉES FICTIVES – démonstration** : état des chaussées et interventions | `voirie.releve_etat_fictif`, `voirie.intervention_fictif` |
| `03_voirie_priorisation.sql` | Cas 1 – patrimoine de voirie et priorisation des travaux | `voirie.ana_lineaire_voirie`, `voirie.ana_priorite_troncon_fictif`, `voirie.ana_priorite_quartier_fictif` |
| `04_velo.sql` | Cas 2 – continuité cyclable, desserte des pôles, accidents | `mobilite.ana_continuite_cyclable`, `ana_discontinuite_cyclable`, `ana_desserte_pole`, `ana_accident_mode_actif`, `ana_zone_accumulation`, `ana_accident_quartier` |
| `04_velo_candidats.sql` | Cas 2, suite – tronçons cyclables candidats à aménager, classés pour une aide à la décision | `mobilite.ana_velo_candidat` |
| `05_espaces_verts.sql` | Cas 3 – accès à pied aux espaces verts et îlots de chaleur | `espaces_verts.ana_acces_ev_batiment`, `ana_quartier_ev_chaleur` |
| `06_sport.sql` | Cas 4 – équipements sportifs en accès libre × pauvreté | `equipements.ana_acces_sport_batiment`, `ana_sport_iris`, `ana_sport_quartier` |
| `07_opendata.sql` | Cas 5 – vue de publication et catalogue | `opendata.v_accident_pieton_cycliste`, `opendata.jeu_publie` |
| `08_export_opendata.py` | Cas 5 – export du jeu ouvert | `docs/opendata/` |
| `09_chiffres_cles.py` | Chiffres clés pour les rendus | `docs/analyses/chiffres_cles.json` |
| `10_verification.py` | Recalcul indépendant (pandas, GeoPandas, NetworkX, SciPy) | `docs/analyses/verification.json` |

## Socle commun : population au bâtiment

La population 2023 de chaque IRIS (INSEE, recensement) est répartie sur ses bâtiments d'habitation BD TOPO au prorata
de la surface de plancher (emprise × niveaux ; niveaux = nombre d'étages, sinon hauteur / 3 m, sinon 1). Les 6-17 ans
et les 65 ans et plus sont répartis de la même façon. Résultat : 18 447 bâtiments, 111 934 habitants, aucun habitant
perdu (contrôle à 0,02 habitant près par IRIS). Limite : la composition réelle des immeubles n'est pas connue.

## Distances à pied sur le réseau

Les cas 3 et 4 mesurent des distances **sur le réseau piéton OpenStreetMap** (`mobilite.reseau_pieton_arc`, routable
avec pgRouting), et non à vol d'oiseau :

- chaque bâtiment est accroché perpendiculairement à l'arc le plus proche ;
- les destinations sont rattachées au réseau : pour un espace vert, toute portion d'arc à 15 m au plus de son contour
  (les entrées réelles ne sont pas publiées) ; pour un équipement, l'arc le plus proche ;
- un nœud virtuel relié aux extrémités des arcs d'accès permet un seul calcul `pgr_drivingDistance` pour toutes les
  destinations (équivalent d'une zone de desserte multi-installations de Network Analyst) ;
- distance = accroche + chemin le plus court, ou trajet direct quand le bâtiment est sur un arc d'accès.

Vérification : sur 400 bâtiments tirés au hasard, Dijkstra recalculé avec NetworkX donne les mêmes distances à 0,6 m
près (arrondi au mètre des tables). Limite : 377 bâtiments sont à plus de 50 m du réseau (cœurs d'îlots sans
cheminement cartographié dans OSM) ; leur accroche allonge un peu la distance.

## Cas 1 – Patrimoine de voirie : où prioriser les travaux ?

**Données réelles** : référentiel des tronçons de voie de la Ville (d'après APUR, Licence Ouverte), domanialité lue
dans la BD TOPO (tronçon à 5 m au plus). 152,2 km de voies, dont 24,4 km départementales.

**DONNÉES FICTIVES – démonstration** : l'état des chaussées et les interventions n'existent pas en open data. Ils sont
simulés (`02_simulation_voirie_fictif.py`, graine 93048) sur les 1 637 tronçons de voie structurante (VSS) et locale (VLQ) :

- état latent = effet quartier + effet tronçon + 0,3 pour les voies structurantes, découpé en 5 classes
  (15 / 30 / 30 / 18 / 7 %) ;
- 18 % de tronçons rénovés en 2021-2025 ;
- interventions en cours et programmées sur une partie des tronçons dégradés ;
- coûts unitaires fictifs.

Priorisation (méthode réelle, appliquée à l'état fictif) :

| Composante | Poids | Mesure |
|---|---:|---|
| Hiérarchie de la voie | 0,35 | VSS = 1, VLQ = 0,5 |
| École, collège ou lycée | 0,20 | à 100 m |
| Desserte en transports collectifs | 0,15 | arrêt à 30 m ou gare à 100 m |
| Aménagement cyclable structurant | 0,15 | à 10 m du milieu du tronçon |
| Accidents corporels | 0,15 | à 20 m, plafonné à 3 |

Score = 100 × (0,6 × (état − 1) / 4 + 0,4 × enjeu). Les classes, plus lisibles que le score, sont prises dans cet
ordre :

1. voies départementales : hors compétence communale ;
2. déjà programmées ou en chantier ;
3. **P1** : état dégradé (4 ou 5) et enjeu d'au moins 0,5 ;
4. **P2** : état dégradé, ou état moyen avec un enjeu d'au moins 0,5 ;
5. **P3** : état moyen ;
6. sans besoin.

Résultat fictif : 22 tronçons en P1 (3,2 km).

## Cas 2 – Vélo : continuité, desserte des pôles, accidents

- **Continuité** : aménagements structurants de la BNAC (pistes, bandes, couloirs bus-vélo, voies vertes, vélorues,
  voies mixtes). Ils sont regroupés en réseaux continus (`ST_ClusterDBSCAN`, 1 m) : 53,3 km répartis en 59 réseaux ; le
  plus grand rassemble 46 % du linéaire.
- **Chaînons manquants** : paires de réseaux distantes de 5 à 300 m. Le chaînon est tracé par le plus court chemin
  sur la voirie BD TOPO (`pgr_dijkstra`, hors autoroutes et bretelles) et classé selon sa longueur :
  - coupure en carrefour (moins de 30 m) ;
  - liaison à créer (30 à 300 m).

  Les chaînons sont classés par gain (km raccordés par mètre à créer) : 64 chaînons, 3,9 km au total.
  La longueur est celle de l'union des tracés : plusieurs chaînons suivent souvent les mêmes rues, et leur somme
  (5,5 km) comptait ces rues plusieurs fois.
- **Desserte des pôles** : gares (11 pôles) et établissements scolaires. Pour chacun, on mesure :
  - la distance au réseau structurant ;
  - le nombre de places de stationnement vélo (rayon de 150 m pour une gare, 100 m pour un établissement) ;
  - le nombre de stations Vélib' à 300 m.

  La desserte est jugée bonne, partielle ou insuffisante.
- **Accidents** : 296 accidents corporels 2021-2025 impliquant un piéton (191) ou un cycliste (111), BAAC. Les
  « zones d'accumulation » regroupent au moins 3 accidents à 50 m les uns des autres (25 zones). Ce ne sont **pas**
  des ZAAC réglementaires. Le taux par quartier est exprimé pour 10 000 habitants et par an.
- **Tronçons candidats à aménager** (`04_velo_candidats.sql`) : une aide à la décision construite avec les seules
  données déjà réunies. Deux familles, classées séparément :
  - chaînons manquants touchant Montreuil, réunis quand ils suivent les mêmes rues (`ST_ClusterDBSCAN`, 2 m) :
    26 candidats, 3,1 km sans double compte. Ils regroupent 53 des 64 chaînons du diagnostic ; les 11 autres sont
    entièrement hors de Montreuil, dans la bande de 500 m (730 m) ;
  - axes sans aménagement : voies principales BD TOPO de Montreuil (importance 1 à 3, au sol, publiques) sans
    aménagement structurant ni chaînon à 15 m ; morceaux d'une même voie réunis à 40 m, gardés à partir de 100 m :
    14 candidats, 7,2 km.

  Six critères, notés en rang centile dans chaque famille : continuité (km de réseau raccordé, 30), accidents
  impliquant un vélo à 20 m (25), habitants à 300 m (20), pôles mal desservis à 300 m (15), quartier prioritaire (5),
  réseau Vélo Île-de-France à 500 m (5). Trois autres jeux de poids testent la robustesse (poids égaux, sécurité
  d'abord, sans les accidents). Sur les dix candidats mis en avant (cinq par famille), cinq restent dans les 5
  premiers avec les quatre jeux (A1, A2, A3, C1, C4) et les dix restent dans les 10 premiers. Le seuil de 5 est
  voulu : un top 10 ne testerait presque rien pour une famille de 14 axes. La domanialité BD TOPO donne le gestionnaire probable : 11 axes et 8 chaînons sont surtout
  sur route départementale. Carte : `docs/cartes-imprimees/velo_troncons_candidats.pdf`.

  Comparaison manuelle avec le Plan vélo 2023-2026 de la Ville (publié en PDF seulement, voir `JOURNAL.md`,
  05/12/2026) : 7 des 10 premiers axes et 7 des 10 premiers chaînons sont sur des voies que le plan cite. Limites :
  emprise disponible, stationnement, lignes de bus, trafic et projets en cours ne sont pas connus ; le classement
  ordonne des candidats, il ne décide pas.

## Cas 3 – Espaces verts à moins de 300 m à pied et îlots de chaleur

- Espaces verts ouverts au public de L'Institut Paris Region (squares, jardins, parcs, espaces naturels et boisés,
  plaines de jeux, entrée gratuite) : 120 dans l'emprise, y compris dans les communes voisines.
- Seuil de 300 m : inspiré de l'indicateur de l'OMS Europe (2016), qui vise un espace vert d'au moins 0,5 à 1 ha à
  300 m à vol d'oiseau. La mesure retenue ici, sur le réseau et sans seuil de taille, est plus exigeante sur la
  distance et moins sur la taille ; la variante « 1 ha et plus » se rapproche de l'indicateur OMS.
- Chaleur : aléa nocturne de l'îlot morphologique contenant le bâtiment (étude ICU de L'Institut Paris Region).
- Résultat : 71,4 % des habitants ont un espace vert à 300 m à pied (20,5 % pour 1 ha et plus) ; 78,1 % vivent dans
  un îlot d'aléa nocturne moyen ou fort.
- Typologie des quartiers, en comparant chaque axe (part sans accès, part exposée) à la moyenne communale :
  - carence cumulée (Bobillot) ;
  - carence d'accès ;
  - exposition à la chaleur ;
  - situation plus favorable.

## Cas 4 – Équipements sportifs en accès libre et pauvreté

- 43 équipements Data ES en accès libre, de pratique libre et en extérieur : city-stades, terrains de basket et de
  foot, fitness, skatepark, parcours sportifs, murs.
- Seuil de 500 m : 7 à 10 minutes à pied pour un enfant (3 à 4 km/h). Le tampon de 500 m de l'emprise suffit pour ce seuil ; seule
  la classe « plus de 800 m » peut être surestimée en limite de commune.
- Pauvreté : part des ménages pauvres du carreau Filosofi 2019 contenant chaque bâtiment, pondérée par la population.
- Résultat : 51,5 % des 6-17 ans ont un équipement à 500 m à pied.
- Carte bivariée en terciles sur les 41 IRIS : effectifs égaux par classe, lecture « bas / moyen / haut ».
- Corrélation de Spearman pauvreté × desserte : ρ = 0,36 (p = 0,02, n = 41). Les IRIS les plus pauvres sont plutôt
  **mieux** desservis, ce qui est cohérent avec les plateaux sportifs de la politique de la ville.
- Limite : Data ES est déclaratif, un équipement non déclaré est absent de l'analyse.

## Cas 5 – Jeu de données ouvert

`docs/opendata/` publie les accidents impliquant un piéton ou un cycliste à Montreuil (2021-2025) :

- formats : GeoJSON RFC 7946 et CSV UTF-8 ;
- description : schéma Table Schema, Data Package (tailles et empreintes SHA-256), fiche ISO 19139 et README ;
- licence : Licence Ouverte 2.0, avec la mention d'attribution BAAC / ONISR.

L'attribut « vélo à proximité d'un aménagement », dérivé d'OpenStreetMap, est exclu : il aurait imposé l'ODbL à tout
le jeu. Les zones d'accumulation sont renumérotées de 1 (la plus chargée) à 25.

## Équivalences ArcGIS

| Ici | ArcGIS Pro |
|---|---|
| `pgr_drivingDistance` depuis un nœud virtuel | Network Analyst : zone de desserte ou installation la plus proche, multi-installations |
| `ST_ClusterDBSCAN` | Outil Classification fondée sur la densité (DBSCAN) |
| Jointures `ST_DWithin` | Jointure spatiale (« à une distance de ») |
| Répartition au prorata de la surface de plancher | Outil Polygone de répartition (Apportion Polygon), pondéré par la surface de plancher |
| Score pondéré sur rangs centiles (`percent_rank`), quatre jeux de poids | Outil Calculate Composite Index (boîte Statistiques spatiales, ArcGIS Pro 3.1 et plus), relancé pour chaque jeu de poids |
| Terciles bivariés | Symbologie Couleurs bivariées |
| Export GeoJSON / CSV + métadonnées | Entités vers JSON, Table vers Excel, éditeur de métadonnées ISO 19139 |
