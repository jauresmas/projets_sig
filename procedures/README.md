# Procédures et accompagnement

*Projet personnel – démonstration. Version 1.0 du 01/12/2026.*

Ces documents permettent à un collègue de reprendre le travail sans moi : mettre à jour une donnée, la contrôler,
savoir qui décide, et passer d'ArcGIS aux outils libres. Le guide utilisateur s'adresse aux agents qui consultent les
cartes sans être géomaticiens.

| Document | Pour qui | Contenu |
|---|---|---|
| [Procédure 01 – Mettre à jour une couche](01_mise_a_jour_couche.md) | Chargé·e de projets SIG | Les 9 étapes, de la veille à la publication, avec les commandes, les points de contrôle et le retour arrière. Exemple suivi : les aménagements cyclables Geovelo |
| [Procédure 02 – Contrôler la qualité](02_controle_qualite.md) | Chargé·e de projets SIG, référent métier | Les 25 contrôles de la base, la règle de statut, la lecture des résultats, la décision selon le statut, la liste de vérification avant publication |
| [Fiche 03 – Gouvernance de la donnée](03_gouvernance.md) | Service, administrateur SIG | Rôles et qui fait quoi, cycle de vie, calendrier de rafraîchissement, conventions, droits d'accès, données personnelles |
| [Fiche 04 – Équivalences ArcGIS ↔ open source](04_equivalences_arcgis.md) | Service, SIG mutualisé | Équivalent de chaque outil ArcGIS, où il est utilisé dans le dépôt, écarts et passerelles |
| Guide utilisateur : `docs/guide/` et sa version PDF `docs/guide/guide_utilisateur.pdf` | Agents non géomaticiens | Quatre pages : la carte « Le vélo à Montreuil », le tableau de bord des quartiers, puis deux relevés de terrain avec QField (état des chaussées, DONNÉES FICTIVES – démonstration ; inventaire du stationnement vélo) |

## Outils cités par les procédures

| Script | Rôle |
|---|---|
| `scripts/01_collecte/veille.py` | Signale les sources dont une nouvelle version est en ligne, sans rien télécharger |
| `scripts/03_qualite/ecarts_mise_a_jour.py` | Photographie l'état publié avant une mise à jour, mesure les écarts après, restaure si besoin |
| `scripts/03_qualite/controle_qualite.py` | Lance les 25 contrôles et produit le rapport `docs/qualite/rapport_qualite.html` |
| `scripts/05_rendus/11_tester_portail.py` | Teste le site : liens, pages en bureau et en mobile, catalogue, dates citées |
| `scripts/05_rendus/12_procedures.py` | Produit les pages web de ces documents, les captures annotées et le PDF du guide |

## Comment ces pages sont produites

Le Markdown de `procedures/` est la source. Les pages web (`docs/procedures/`) et le guide PDF sont régénérés par
`scripts/05_rendus/12_procedures.py`. On ne modifie jamais les pages HTML à la main.
