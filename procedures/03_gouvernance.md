# Fiche 03 – Gouvernance de la donnée

*Projet personnel – démonstration. Version 1.0 du 01/12/2026.*

| | |
|---|---|
| **Objet** | Dire qui décide, qui produit et qui publie chaque donnée de la base `sig_montreuil`, à quel rythme, et selon quelles règles |
| **Périmètre** | 51 sources du catalogue (`data/catalogue_sources.csv`), base PostGIS, rendus publiés dans `docs/` |
| **Statut** | Proposition de travail. Les rôles sont à ajuster à l'organisation réelle du service et du SIG mutualisé d'Est Ensemble |
| **Procédures liées** | [01 – Mise à jour d'une couche](01_mise_a_jour_couche.md), [02 – Contrôle qualité](02_controle_qualite.md) |

## 1. Cinq règles

1. **Une source de référence par objet.** Chaque table cite sa source (`source` → `ref.source`). Quand deux sources
   décrivent la même chose (aménagements cyclables Geovelo, Département et Ville), on choisit celle qui fait foi et
   on l'écrit, avec la raison, dans la note du rendu.
2. **Rien sans licence.** Une donnée n'entre dans la base qu'avec une licence ouverte connue (Licence Ouverte 2.0 ou
   ODbL 1.0) et sa mention : producteur, licence, date.
3. **Rien à la main.** Toute modification passe par un script versionné ou une procédure écrite. La base et les
   fichiers publiés sont régénérables depuis les sources.
4. **Le fictif se voit.** Une donnée simulée porte « DONNÉES FICTIVES – démonstration » dans son nom de fichier ou
   de table (`_fictif`), sa légende, sa page et sa slide. Elle n'entre ni dans le jeu open data ni dans les CSV.
5. **Pas de donnée personnelle publiée** (section 6).

## 2. Rôles

| Rôle | Qui (hypothèse) | Responsabilités |
|---|---|---|
| **Producteur** | Externe : IGN, INSEE, ONISR, IDFM, contributeurs OpenStreetMap… Interne : services de la Ville | Publie la donnée et sa licence ; corrige les erreurs qu'on lui signale |
| **Référent métier** | Un agent par thème : voirie, mobilités, espaces verts, équipements | Valide le sens des données et des indicateurs ; tranche sur un écart ou un échec MAJEUR |
| **Chargé·e de projets SIG** | Service Aménagement et Mobilités Durables | Veille, collecte, intégration, contrôles, analyses, rendus, publication ; tient le catalogue et le JOURNAL |
| **Administrateur SIG** | SIG mutualisé ou DSI | Serveur PostgreSQL / PostGIS, sauvegardes, comptes et droits, versions des logiciels |
| **Utilisateurs** | Agents, élus, public | Consultent les cartes et tableaux de bord ; signalent une erreur |
| **DPO et juridique** | Délégué à la protection des données | Avis sur toute donnée personnelle ou licence inhabituelle |

### Qui fait quoi (R réalise, A approuve, C consulté, I informé)

| Activité | Chargé·e SIG | Référent métier | Admin. SIG | Producteur | DPO |
|---|:---:|:---:|:---:|:---:|:---:|
| Choisir une nouvelle source | R | A | I | – | C |
| Collecter, intégrer, contrôler | R, A | I | – | – | – |
| Valider un écart « À EXPLIQUER » ou un échec MAJEUR | R | A | – | C | – |
| Corriger une erreur de la source | C | I | – | R, A | – |
| Modifier un domaine de valeurs (`dom_*`) | R | A | I | – | – |
| Publier un rendu ou un jeu open data | R | A | I | – | C |
| Créer un compte, attribuer un rôle | C | A | R | – | – |
| Retirer une donnée publiée | R | A | I | C | C |

## 3. Cycle de vie

```
veille → collecte → intégration → contrôle → analyse et publication → mise à jour → archivage ou retrait
```

| Étape | Ce qui se passe | Outil et trace |
|---|---|---|
| **Veille** | Comparer la version en ligne à la version collectée, sans télécharger | `veille.py` → `data/interim/veille_sources.csv` |
| **Collecte** | Télécharger, reprojeter en Lambert-93, découper à l'emprise (Montreuil + 500 m) | `collecter.py` → `data/raw/`, catalogue des sources |
| **Intégration** | Copie brute (`transit`), puis typage, domaines, rattachement aux quartiers | `etl.py`, `db/etl/*.sql` → `qualite.journal_etl` |
| **Contrôle** | 25 contrôles en base, 42 vérifications des analyses | procédure 02 → `qualite.resultat`, rapport |
| **Analyse et publication** | Chiffres clés, cartes, tableau de bord, jeu open data, métadonnées | `scripts/04_analyses`, `scripts/05_rendus` → `docs/` |
| **Mise à jour** | Nouvelle version d'une source, écarts expliqués avant publication | procédure 01 → `ecarts_mise_a_jour.csv`, JOURNAL |
| **Archivage** | La version précédente est photographiée avant chaque mise à jour ; l'historique des fichiers publiés est dans Git | `data/interim/avant_mise_a_jour/` (hors dépôt), étiquette Git par publication |
| **Retrait** | Source retirée par son producteur, licence devenue incompatible, donnée devenue fausse | Retrait du rendu, statut « retiré » au catalogue, entrée au JOURNAL |

## 4. Calendrier de rafraîchissement

Ces rythmes sont des **choix du projet**. Ils ne décrivent pas le calendrier des producteurs. La veille tourne tous les
mois ; elle avance une mise à jour si un changement utile apparaît. Pour les sources qui changent sans cesse, un rythme
fixe garde des chiffres publiés stables et comparables d'une version à l'autre.

| Famille | Sources | Rythme retenu | Point d'attention |
|---|---|---|---|
| Référentiels IGN, cadastre, adresses | Admin Express, IRIS, BD TOPO (bâti, routes, voies ferrées, végétation), cadastre, BAN | Semestriel | Les identifiants `cleabs` changent d'une édition à l'autre (contrôle COH_03) |
| Données ouvertes de la Ville | Quartiers, voies, passages piétons, places PMR, stationnement payant, arbres, arceaux, Vélobox, aires de jeux, centres de santé… | À chaque nouvelle version signalée | Plusieurs jeux n'ont pas changé depuis 2019-2021 : demander au service s'ils sont encore tenus à jour |
| OpenStreetMap et Geovelo | 6 extractions OSM, aménagements cyclables Geovelo | Trimestriel | Contenu modifié en continu : on publie à date fixe, pas à chaque extraction |
| Offre de mobilité | IDFM (arrêts, gares, tracés), Vélib', bornes de recharge, réseau VIF, aménagements du Département | Trimestriel | Certains portails changent leur date chaque jour sans changement de fond |
| Accidents | BAAC (ONISR) | Annuel | Nouvelle année ajoutée ; les années anciennes peuvent aussi être corrigées |
| Statistiques INSEE | Recensement par IRIS, Filosofi, BPE | Annuel | Vérifier la géographie de référence (découpage IRIS) |
| Environnement et risques | Institut Paris Region (îlots de chaleur, espaces verts, MOS), Géorisques | Annuel | Nouvelle édition à vérifier avant tout changement de méthode |
| Équipements | Data ES, annuaire de l'Éducation | Semestriel | Après la rentrée scolaire pour les établissements |

## 5. Conventions

Le détail est dans `db/README.md` ; l'essentiel :

| Sujet | Règle |
|---|---|
| **Systèmes de coordonnées** | Stockage et calculs en Lambert-93 (EPSG:2154) ; diffusion web en WGS 84 (EPSG:4326) et affichage en Web Mercator (EPSG:3857) |
| **Noms** | Minuscules, `snake_case`, en français, tables au singulier ; unités en suffixe (`longueur_m`) ; `dom_*` domaines, `ana_*` résultats d'analyse, `_fictif` données simulées, `v_*` vues de publication |
| **Domaines de valeurs** | Une colonne codée est une clé étrangère vers son domaine. Un domaine se modifie dans `db/domaines/*.csv` (relu, versionné), jamais directement en base |
| **Métadonnées** | Une ligne par source au catalogue (producteur, URL, licence, dates, millésime, nombre d'objets, remarques qualité) ; fiches ISO 19115 générées ; dictionnaire généré depuis la base |
| **Mention de source** | « Source : producteur, licence, date » sur chaque carte, page, export et slide |
| **Dates** | JJ/MM/AAAA dans les textes, AAAA-MM-JJ dans les fichiers et les noms de branche |
| **Rendus** | Mention « Projet personnel – démonstration » ; aucun logo officiel |
| **Versions** | Git : une branche par mise à jour (`maj/<source>-<date>`), messages `maj(<source>): …`, une étiquette par publication. Aucun mot de passe ni donnée lourde dans le dépôt |

## 6. Droits d'accès et données personnelles

| Rôle PostgreSQL | Droits | Pour qui |
|---|---|---|
| `sig_montreuil_lecture` | Lecture des schémas thématiques, `qualite` et `opendata` | Postes QGIS, outils de consultation |
| `sig_montreuil_edition` | Lecture, plus écriture sur `voirie`, `mobilite`, `espaces_verts`, `equipements`, sauf les domaines | Agents qui saisissent des données produites par la Ville |
| Propriétaire de la base | Tout, dont `transit`, `qualite` et les domaines | Chaîne ETL et administrateur SIG uniquement |

- Les deux rôles n'ont pas de connexion : chaque agent a un compte nominatif rattaché à l'un d'eux. Le mot de passe est
  dans le fichier `pgpass` de son poste, jamais dans un script ni dans le dépôt.
- **Limite actuelle** : dans la démonstration, toutes les tables sont rechargées par l'ETL, et une saisie directe serait
  écrasée au chargement suivant. Le rôle d'édition est prêt pour les données que la Ville produira elle-même (relevés
  QField synchronisés). Ses droits seront alors restreints à ces tables.
- Le web ne lit jamais la base : il ne reçoit que des fichiers exportés (GeoJSON, CSV) en EPSG:4326.
- **Données personnelles** : aucune n'est publiée. Les fichiers BAAC de l'ONISR contiennent le sexe et l'année de
  naissance des usagers. Ces colonnes restent en base et ne sortent dans aucun rendu, aucun CSV et aucun jeu open data.
  Le cadastre Etalab ne contient pas de propriétaires. Le formulaire QField a un champ photo : une photo de relevé ne
  doit montrer ni visage ni plaque d'immatriculation.

## 7. Suivi

| Indicateur | Source | Cible |
|---|---|---|
| Sources en retard sur le calendrier | `veille_sources.csv` comparé à la section 4 | 0 |
| Contrôles BLOQUANT en échec à la publication | `qualite.resultat` | 0 |
| Écarts « À EXPLIQUER » sans explication | `ecarts_mise_a_jour.csv` et JOURNAL | 0 |
| Échecs des tests du site | `11_tester_portail.py` | 0 |

Revue de la fiche une fois par an, ou à chaque changement d'organisation ou d'outil.
