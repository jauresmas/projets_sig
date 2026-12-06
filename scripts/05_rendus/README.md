# Rendus (Phases 5 et 6)

*Projet personnel – démonstration.*

Les rendus reprennent l'organisation et le style des gabarits observés (carte A4 du service, cartes d'Est Ensemble,
application web, tableau de bord, récit, portail), **sans logo ni charte officielle** et avec des données ouvertes
uniquement. Chaque rendu porte un titre, les sources et licences, une date, la mention « Projet personnel –
démonstration », un nord et une échelle pour les cartes. Tout est produit par script : aucune retouche à la main.

## Ordre d'exécution

```powershell
.venv\Scripts\python.exe scripts\05_rendus\vendor.py                       # bibliothèques web et polices (une fois)
.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'scripts/02_etl'); from connexion import connecter; cx = connecter(); cx.execute(open('scripts/05_rendus/01_couches_carto.sql', encoding='utf-8').read()); cx.commit()"
.venv\Scripts\python.exe scripts\05_rendus\02_export_web.py                # couches web et données du tableau de bord
& "C:\Program Files\QGIS 3.34.12\bin\python-qgis-ltr.bat" scripts\05_rendus\03_cartes_qgis.py   # cartes et atlas (~1 min)
# export de quelques cartes seulement : $env:CARTES_A_EXPORTER = "velo_troncons_candidats" (« atlas » pour l'atlas)
# avant la commande QGIS, puis 04_finition.py velo_troncons_candidats ; le projet QGIS est toujours réécrit en entier
.venv\Scripts\python.exe scripts\05_rendus\04_finition.py                  # finition Inkscape, PDF et PNG (~45 s)
.venv\Scripts\python.exe scripts\05_rendus\06_verifier_recit.py            # chiffres du récit = données publiées
.venv\Scripts\python.exe scripts\05_rendus\07_modele_desserte.py           # modèle QGIS « zone de desserte » + contre-validation (~2 min)
.venv\Scripts\python.exe scripts\05_rendus\08_projet_qfield.py             # projets QField : chaussées (DONNÉES FICTIVES), stationnement vélo
.venv\Scripts\python.exe scripts\05_rendus\09_pages_portail.py             # pages Couches et Open data, téléchargements
.venv\Scripts\python.exe scripts\05_rendus\12_procedures.py                # pages des procédures, captures annotées, guide PDF (~20 s)
.venv\Scripts\python.exe scripts\05_rendus\10_captures_portail.py          # captures, vignettes, planches (~3 min)
.venv\Scripts\python.exe scripts\05_rendus\11_tester_portail.py            # tests du site publié (~1 min)
```

Les pages web écrites à la main (`docs/index.html`, `docs/methode/`, `docs/gabarits/`, `docs/recit/`, cartes web et
tableau de bord, feuilles `docs/assets/`) lisent les données produites par ces scripts. Seuls les chiffres cités
dans le texte du récit et de la page Méthode y sont écrits ; ils sont contrôlés par `06_verifier_recit.py` et par
`docs/analyses/contre_validation_desserte.json`.

Prérequis : base `sig_M` à jour (Phases 2 à 4), QGIS 3.34 LTR, Inkscape 1.4 (`inkscape` dans le PATH ou
installé dans `C:\Program Files\Inkscape`). La connexion PostgreSQL passe par `.env` (hôte, port, base, utilisateur)
et le fichier pgpass de l'utilisateur : **aucun mot de passe n'est écrit dans les scripts ni dans le projet QGIS**.
Le script QGIS tourne dans un profil temporaire : il n'ajoute ni connexion ni réglage au profil QGIS de l'utilisateur.

| Fichier | Rôle | Produits |
|---|---|---|
| `vendor.py` | Copie locale de MapLibre GL, ECharts et des polices (versions figées, empreintes dans `MANIFEST.json`) | `docs/vendor/` |
| `01_couches_carto.sql` | Couches d'habillage dérivées : chaussées, bords de chaussée, noms de voies fusionnés, bâtiments d'équipement, masques, couverture de l'atlas | schéma `carto` |
| `02_export_web.py` | Couches GeoJSON (RFC 7946, WGS84) avec titre, sources et licence ; catalogue ; données du tableau de bord | `docs/couches/`, `docs/tableau-de-bord/donnees.json` |
| `03_cartes_qgis.py` | Styles, deux modèles de mise en page, cinq cartes, atlas des 14 quartiers, projet QGIS (vue de départ : Montreuil et sa bande de 500 m) | `cartes/`, `docs/cartes-imprimees/atlas_quartiers_velo_accidents.pdf` |
| `nettoyer_projet_qgis.py` | À lancer après tout enregistrement de `cartes/montreuil_cartes.qgz` depuis QGIS Desktop : retire le nom du compte Windows et la date d'enregistrement, remplace les chemins absolus par des chemins relatifs ; s'arrête si un chemin local reste | `cartes/montreuil_cartes.qgz` (en place) |
| `04_finition.py` | Reprise des SVG (équivalent scripté de la reprise sous Illustrator) : découpe au cadre, pastilles numérotées, encadré de lecture, métadonnées ; export PDF et PNG | `docs/cartes-imprimees/*.pdf`, `*.png` |
| `06_verifier_recit.py` | Recalcule chaque chiffre cité dans le récit depuis les données publiées ; échoue si l'un manque | contrôle (code de sortie) |
| `07_modele_desserte.py` | Exécute le modèle graphique QGIS « Zone de desserte à pied » (`qgis_process`) et le compare aux résultats pgRouting de la Phase 4 | `docs/analyses/contre_validation_desserte.json`, journal |
| `08_projet_qfield.py` | Deux projets QField. Relevé de l'état de la chaussée : référentiel, couche de relevés **DONNÉES FICTIVES**, formulaire, 19 contrôles automatiques. Inventaire du stationnement vélo : référence réelle (Ville, OSM, Vélib'), couche d'inventaire vide, formulaire, 23 contrôles automatiques | `qfield/`, `docs/img/qfield_*.png` |
| `09_pages_portail.py` | Pages « Couches web » et « Open data » ; deux projets QField zippés et modèles `.model3` à télécharger ; `.nojekyll` | `docs/couches/index.html`, `docs/opendata/index.html`, `docs/telechargements/` |
| `10_captures_portail.py` | Captures des pages web (Chrome piloté par Playwright), vignettes du catalogue, planches « gabarit d'origine \| notre version » ; `--pages a,b` ne refait que les captures de ces pages | `docs/img/captures/`, `docs/img/miniatures/`, `docs/img/planches/` (versions internes dans `references/`, non publiées) |
| `11_tester_portail.py` | Tests du site : liens et ancres, erreurs JavaScript, ressources en erreur, mention, langue, débordement en mobile, catalogue du portail, dates écrites dans les pages comparées au catalogue des sources, casse exacte des chemins (GitHub Pages distingue majuscules et minuscules) | contrôle (code de sortie), journal |
| `12_procedures.py` | Phase 6 : conversion de `procedures/*.md` en pages du portail ; captures annotées de la carte vélo et du tableau de bord (pastilles placées sur les éléments réels de la page) ; PDF du guide utilisateur, qui doit faire exactement 4 pages sans contenu coupé | `docs/procedures/`, `docs/img/guide/`, `docs/guide/guide_utilisateur.pdf` |

## Cartes imprimées

| Carte | Modèle | Échelle | Données |
|---|---|---|---|
| Aménagements cyclables et chaînons manquants | Ville A4 paysage | 1/20 000 | réelles |
| Tronçons cyclables candidats à aménager (aide à la décision) | Ville A4 paysage | 1/20 000 | réelles ; classement du projet |
| Priorités de travaux de voirie | Ville A4 paysage | 1/20 000 | **DONNÉES FICTIVES – démonstration** (état et interventions simulés) |
| Accès à pied aux espaces verts publics | Est Ensemble A4 paysage | 1/23 000 | réelles |
| Équipements sportifs : desserte des 6-17 ans et pauvreté | Est Ensemble A4 paysage | 1/23 000 | réelles |
| Atlas des quartiers – vélo et accidents (14 pages) | Ville, page atlas | automatique (marge 8 %) | réelles |

Modèles réutilisables : `cartes/modeles/A4_paysage_ville.qpt` et `A4_paysage_est_ensemble.qpt` (Projet > Nouvelle
mise en page à partir d'un modèle). Styles : `cartes/styles/*.qml`. Projet : `cartes/montreuil_cartes.qgz`
(chemins relatifs, 6 mises en page).

### Discrétisations

- **Accès aux espaces verts : 150 / 300 / 600 m à pied.** 300 m est le seuil de l'indicateur d'accès aux espaces
  verts de l'OMS Europe (*Urban green spaces and health*, 2016) ; 150 et 600 m (moitié et double) encadrent ce seuil.
  Palette séquentielle vert → orange lisible en niveaux de gris.
- **Carte bivariée sport × pauvreté : terciles** sur les 41 IRIS (un tiers des IRIS par classe sur chaque axe).
  Des classes d'effectifs égaux évitent les seuils arbitraires et remplissent les 9 cases ; palette bivariée 3 × 3
  classique (rose = pauvreté, bleu = moins bonne desserte, foncé = les deux).
- **Priorités de voirie (fictives) : règles du cas d'usage 1.** P1 : état ≥ 4 et enjeu ≥ 0,5 ; P2 : état ≥ 4, ou
  état 3 et enjeu ≥ 0,5 ; P3 : état 3. Classes de décision, pas de discrétisation statistique.
- **Aménagements cyclables : nomenclature et couleurs de la carte du service** (piste, bande, voie bus-vélo),
  complétée pour les catégories Geovelo qu'elle n'a pas (double sens, voie verte, vélorue, mixte, autre). Seules
  les catégories présentes à Montreuil figurent en légende.
- **Accidents : gravité la plus forte parmi les piétons et cyclistes** de l'accident (tué ou hospitalisé / blessé
  léger) ; zones d'accumulation = DBSCAN 50 m, 3 accidents au moins (seuils du projet, non réglementaires).
- **Tronçons candidats : rang dans la famille, pas de discrétisation.** Les cinq premiers de chaque famille sont
  épaissis et numérotés (A1 à A5 pour les axes, C1 à C5 pour les chaînons) ; les autres restent visibles en trait
  fin. Le réseau structurant existant est en vert pâle pour situer les raccordements.

### Points techniques

- **Noms des communes voisines** : placés pour chaque mise en page au pôle d'inaccessibilité de la partie de la
  commune visible et libre d'habillage (légende, cartouche, sources, encadrés), à 150 m au moins de Montreuil. Un nom
  qui ne tient pas est omis. Un rendu d'essai à basse résolution précède le calcul : la légende ne prend sa taille
  définitive qu'au premier rendu. Points enregistrés dans `cartes/donnees/etiquettes_communes_voisines.gpkg`.
- **Découpe au cadre** : le générateur SVG de Qt, utilisé par QGIS, n'écrit aucune découpe. `04_finition.py` ajoute
  un `clipPath` au cadre de la carte sur les calques « carte: … » ; la trame de points des parcs est dessinée sans
  découpe (un point n'est tracé que s'il tient entièrement dans le parc).
- **Légendes** : pas de filtre « éléments visibles seulement » (il bloque l'export avec des couches PostGIS) ; les
  catégories sont limitées dès le style aux valeurs présentes.
- **Métadonnées** : titre, auteur (« Projet personnel – démonstration ») et licences dans les SVG et PDF ; l'atlas,
  exporté sans dictionnaire d'information par QGIS, est complété par GDAL (mise à jour incrémentale du PDF).

## Rendus web (MapLibre GL, ECharts)

| Page | Gabarit suivi | Contenu |
|---|---|---|
| `docs/cartes/velo/` | application cartographique de la Ville (fenêtre d'accueil, outils à droite) | aménagements cyclables, chaînons manquants, tronçons candidats à aménager, desserte des gares et des établissements scolaires, accidents et zones d'accumulation ; recherche d'adresse (Géoplateforme), mesure, export |
| `docs/cartes/fraicheur/` | idem | îlots de chaleur, espaces verts et accès à pied |
| `docs/tableau-de-bord/` | tableau de bord sombre de l'intercommunalité | commune et 14 quartiers : chiffres clés qui choisissent l'indicateur, carte (une teinte par indicateur ; réseau cyclable et chaînons manquants pour le vélo), classement des quartiers, détail du territoire ; tableau, voirie fictive et méthode repliés en bas ; export CSV |
| `docs/recit/` | récit cartographique en défilement | « Montreuil à hauteur de piéton » : cartes synchronisées au texte |
| `docs/index.html` et pages Données | portail d'applications de l'intercommunalité | catalogue filtrable de 16 rendus, pages Méthode, Gabarits, Couches, Open data |

- **Couleurs** : catégories et rampes validées par calcul (contraste, écart perceptuel, simulation des daltonismes)
  sur le fond réel de chaque rendu, pas à l'œil.
- **Choroplèthes du tableau de bord : quartiles des 14 quartiers** (3 ou 4 quartiers par classe). Avec 14 unités,
  des seuils ronds laisseraient des classes vides. La légende affiche les plages réelles et précise que la carte
  montre un rang relatif ; les valeurs exactes sont dans le classement, à côté de la carte, et dans le tableau.
  Chaque indicateur a sa rampe d'une seule teinte (vert, orange, violet, rouge), validée sur le fond de carte.
- **Étiquettes des quartiers** : placées au point le plus éloigné des bords (pôle d'inaccessibilité, calculé dans
  `docs/assets/commun.js`), pas au centroïde, qui peut tomber hors d'un quartier en croissant.
- **Export CSV du tableau de bord** : indicateurs réels uniquement. La voirie (**DONNÉES FICTIVES**) reste affichée
  et étiquetée, mais n'est pas exportée : un fichier réutilisé ne mélange jamais réel et simulé.
- **Fiche au clic** : l'objet le plus petit l'emporte (point, puis ligne, puis surface), à rang égal celui du
  dessus (`docs/assets/carte-web.js`). Un accident reste ainsi cliquable sous le contour d'un tronçon candidat.
- Fond : Plan IGN v2 (Géoplateforme, Licence Ouverte 2.0). Bibliothèques et polices servies depuis `docs/vendor/`.

## Modèle graphique QGIS et projets QField

- **Modèle « Zone de desserte à pied »** (`qgis/modeles/`, détails dans `qgis/README.md`) : zone de service sur le
  réseau piéton, tampon, bâtiments desservis. Contre-validation avec pgRouting : 99,96 % d'accord à règle égale.
  La règle du modèle (bâtiment à 30 m ou moins d'une voie atteinte) donne 3,7 points de plus que celle de la
  Phase 4 (distance réseau depuis chaque bâtiment).
- **Projet QField** (`qfield/`, détails dans `qfield/README.md`) : relevé de l'état de la chaussée,
  **DONNÉES FICTIVES – démonstration** (12 relevés simulés). Formulaire à onglets, listes de valeurs, tronçon le plus
  proche renseigné automatiquement, photo, contraintes. Projet en EPSG:3857 pour l'affichage du fond, données
  stockées en Lambert-93. Non testé sur un terminal : contrôlé par 19 vérifications automatiques.
- **Projet QField stationnement vélo** (`qfield/inventaire_stationnement_velo/`, mêmes principes) : les 725
  emplacements connus des sources réelles (arceaux et Vélobox de la Ville, OpenStreetMap, Vélib') en référence, une
  couche d'inventaire vide, rattachement automatique à l'emplacement le plus proche (15 m). Contrôlé par 23
  vérifications automatiques ; non testé sur un terminal.
- Les projets QGIS sont enregistrés **anonymisés** (aucun nom de compte) et en chemins relatifs, depuis un profil
  QGIS temporaire.

## Vérifications faites

- Chaque aperçu (`cartes/exports/apercu/`) et chaque PNG final relu à l'écran : rien sous la légende ni le cartouche,
  aucune étiquette coupée, mentions et sources présentes.
- PDF : A4 paysage (842 × 595 pt), texte vectoriel, rendu indépendant du PDF par Inkscape (poppler) identique au PNG.
- Atlas : 14 pages ; chiffres des encadrés recalculés (295 des 296 accidents rattachés à un quartier, 40 avec tué ou
  blessé hospitalisé).
- Récit : `06_verifier_recit.py` retrouve chaque chiffre cité dans les données publiées.
- Site : `11_tester_portail.py` vérifie 605 liens internes, 18 pages en bureau (1600 × 1000) et en mobile
  (375 × 812), fait 42 vérifications du catalogue et contrôle 3 dates citées, sans échec (01/12/2026). Pages,
  vignettes, planches, pages des procédures et guide PDF ont aussi été relus à l'écran.

## Fichiers versionnés ou non

Versionnés : scripts, `cartes/modeles/`, `cartes/styles/`, `cartes/donnees/`, `cartes/montreuil_cartes.qgz`,
`qgis/modeles/`, `qfield/`, `docs/` (pages publiées, cartes PDF et PNG, couches web, captures et planches publiques).
Non versionnés (reconstruits) : `cartes/exports/` (SVG intermédiaires, aperçus, pages de l'atlas en PNG),
`data/interim/` (entrées du modèle). Jamais publiés : `references/` (captures des gabarits d'origine, planches
internes).
