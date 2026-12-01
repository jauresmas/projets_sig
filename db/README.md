# Base PostGIS `sig_montreuil` (Phases 3 et 4)

Base de démonstration PostgreSQL 15 / PostGIS 3.5 / pgRouting 3.6, stockée en **Lambert-93 (EPSG:2154)**.
Elle couvre Montreuil (93048) dans un tampon de 500 m, avec Est Ensemble comme contexte élargi.

*Projet personnel – démonstration.*

## Recréer la base

```powershell
.venv\Scripts\python.exe scripts\02_etl\etl.py --reinitialiser
```

Cette commande recrée la base en 4 minutes environ, sans aucune manipulation manuelle. Elle enchaîne la structure, les domaines, le transit, la transformation, les contrôles qualité, les analyses (cas d'usage, `scripts/04_analyses`) et la documentation.

`--reinitialiser` supprime puis recrée les 9 schémas du projet, et n'agit que dans `sig_montreuil`.

Aucun mot de passe n'est stocké dans le dépôt : libpq lit le fichier `pgpass` de l'utilisateur (voir `.env.exemple`).

## Organisation des fichiers

| Dossier | Contenu |
|---|---|
| `ddl/` | Modèle physique, exécuté dans l'ordre `00` → `08` : extensions, schémas, rôles, fonctions communes, puis un fichier par schéma (tables, domaines, contraintes, index, commentaires) |
| `domaines/` | Domaines de valeurs figés, un CSV par table `<schema>.dom_<nom>.csv` (`code;libelle;description;ordre;couleur`) |
| `etl/` | Transformation versionnée transit → schémas thématiques. Un fichier par schéma, exécuté en une transaction ; l'en-tête `-- cibles :` liste les tables comptées dans le journal |

## Schémas

| Schéma | Rôle | Tables métier | Domaines |
|---|---|---:|---:|
| `transit` | Copie brute des couches collectées, rechargée à chaque exécution, jamais utilisée par les rendus | – | – |
| `ref` | Sources et licences, communes, quartiers, IRIS, QPV, adresses BAN, bâti | 10 | 6 |
| `voirie` | Tronçons BD TOPO et référentiel Ville, trottoirs, passages piétons, stationnement, mobilier, suivi d'état (fictif) | 10 | 17 |
| `mobilite` | Aménagements cyclables, stationnement vélo, transports collectifs, accidents, recharge, réseau piéton routable | 13 | 24 |
| `espaces_verts` | Espaces verts, arbres, aires de jeux, îlots de chaleur | 4 | 10 |
| `equipements` | Équipements sportifs, BPE, établissements scolaires, centres de santé | 4 | 12 |
| `socio` | Recensement par IRIS, Filosofi au carreau de 200 m | 2 | – |
| `qualite` | Catalogue des contrôles, exécutions, résultats, anomalies, journal ETL | 5 | 3 |
| `opendata` | Catalogue des jeux publiés et vues de diffusion en EPSG:4326 (Phase 4) | 1 | – |

## Conventions de nommage

- **Casse** : minuscules, `snake_case`, sans accents, en français. Les tables sont au singulier (`troncon_voie`, `arbre`).
- **Exception documentée** : les variables INSEE de `socio` gardent leur nom d'origine (`ind_snv`, `p23_pop`), pour rester traçables.
- **Unités** : suffixées dans le nom de colonne (`longueur_m`, `largeur_m`, `pente_pct`, `puissance_kw`, `cout_estime_eur`).
- **Colonnes communes** :
  - `geom` : géométrie typée et en EPSG:2154 ;
  - `source` : clé étrangère vers `ref.source` ;
  - `date_import` : date de chargement ;
  - `id_quartier` et `code_insee` : rattachement aux référentiels.
- **Données simulées** : suffixe `_fictif` dans le nom de table, plus une colonne `donnee_fictive` et une colonne `mention` remplies obligatoirement.
- **Résultats d'analyse** : préfixe `ana_` (`mobilite.ana_continuite_cyclable`). Ces tables sont supprimées et recalculées à chaque exécution de `scripts/04_analyses` ; elles sont décrites dans le dictionnaire mais restent hors du MCD et des MPD. Un résultat qui dépend de données simulées cumule les deux marques (`voirie.ana_priorite_troncon_fictif`).
- **Vues de publication** : préfixe `v_` dans le schéma `opendata`, en EPSG:4326 (`opendata.v_accident_pieton_cycliste`).
- **Objets de base** :

| Objet | Modèle | Exemple |
|---|---|---|
| Table de domaine | `dom_<nom>` | `voirie.dom_hierarchie_voie` |
| Clé primaire | nom par défaut PostgreSQL `<table>_pkey` | `troncon_voie_pkey` |
| Clé étrangère | `<table>_<colonne>_fk` | `troncon_voie_classe_voie_fk` |
| Contrainte CHECK métier ou géométrique | `<table>_<règle>_ck` | `troncon_route_geom_valide_ck` |
| Contrainte d'unicité | `<table>_<colonnes>_uk` | `dom_lcz_libelle_uk` |
| Index spatial GiST | `<table>_geom_gix` | `arbre_geom_gix` |
| Index B-tree | `<table>_<colonne>_idx` | `accident_usager_num_acc_idx` |

## Domaines de valeurs (équivalent des domaines de géodatabase Esri)

**Création** : chaque domaine est une table `dom_*` créée par la procédure `ref.creer_domaine`, avec la même structure partout :

| Colonne | Rôle |
|---|---|
| `code` | Valeur stockée, officielle quand elle existe |
| `libelle` | Unique |
| `description` | Définition de la valeur |
| `ordre` | Ordre dans les légendes et les listes |
| `couleur` | Symbologie de référence `#RRGGBB` |
| `actif` | Valeur conservée pour l'historique mais plus saisie |

**Contrôle de la saisie** : une colonne codée est une clé étrangère vers son domaine. La base refuse donc toute valeur hors liste, comme un domaine de valeurs codées Esri. Les plages de valeurs (domaines « range » d'Esri) sont des contraintes CHECK, par exemple `nb_voies BETWEEN 0 AND 12`.

**Origine des domaines** :
- **Domaines figés** : versionnés dans `domaines/*.csv` ;
- **Domaines dérivés** des nomenclatures du producteur : chargés par l'ETL (Data ES, annuaire de l'Éducation, IPR, BPE).

Le contenu des 72 domaines (725 valeurs) est publié dans `docs/donnees/domaines.csv` et dans le dictionnaire.

## Clés, index et contraintes de géométrie

- **Clé primaire** : chaque table métier en a une. On garde l'identifiant du producteur quand il est stable (`cleabs` BD TOPO, `id_ban`, `num_acc` BAAC, `uai`) ; sinon, un identifiant `integer GENERATED ALWAYS AS IDENTITY`.
- **Géométrie** : chaque colonne `geom` est typée, par exemple `geometry(LineString, 2154)`, ce qui verrouille le type et le SRID. Elle porte aussi `NOT NULL` et des CHECK `ST_IsValid(geom)` et `NOT ST_IsEmpty(geom)`, avec une longueur ou une surface strictement positive.
- **Index** : 36 index spatiaux GiST, et des index B-tree sur les clés étrangères utilisées dans les jointures.
- **Réseaux routables pour pgRouting** :
  - BD TOPO : `voirie.troncon_route` et `voirie.troncon_route_noeud` ;
  - réseau piéton : `mobilite.reseau_pieton_arc` et `mobilite.reseau_pieton_noeud`.
  
  Dans les deux cas, `noeud_debut` et `noeud_fin` sont des clés étrangères vers la table des nœuds.

## Rôles et droits

Deux rôles de groupe sans connexion, donc sans mot de passe :
- `sig_montreuil_lecture` : `SELECT` sur les schémas thématiques, `qualite` et `opendata` ;
- `sig_montreuil_edition` : écriture sur les données métier, hors `transit` et `qualite`, que seul l'ETL alimente.

Les comptes nominatifs éventuels héritent de l'un de ces groupes.

## Documentation générée (à ne pas modifier à la main)

Le contenu est lu dans le catalogue de la base (commentaires, contraintes, index) ; il ne peut donc pas diverger du modèle physique.

| Fichier | Générateur |
|---|---|
| `docs/donnees/dictionnaire.html`, `dictionnaire_colonnes.csv`, `domaines.csv` | `scripts/02_etl/dictionnaire.py` |
| `docs/metadonnees/*.xml` (34 fiches ISO 19115 / 19139, profil INSPIRE) et `index.html` | `scripts/02_etl/metadonnees.py` |
| `docs/img/mcd_sig_montreuil.svg` / `.png`, `docs/img/mpd_<schema>.svg` / `.png` | `scripts/02_etl/schemas_modele.py` |
| `docs/qualite/rapport_qualite.html`, `anomalies.csv` | `scripts/03_qualite/controle_qualite.py` |
| `docs/opendata/*` (GeoJSON, CSV, Table Schema, Data Package, fiche ISO, README) | `scripts/04_analyses/08_export_opendata.py` |
| `docs/analyses/chiffres_cles.json`, `verification.json` | `scripts/04_analyses/09_chiffres_cles.py`, `10_verification.py` |
