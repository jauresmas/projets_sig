# Plan de la présentation – portfolio SIG Montreuil

*Projet personnel – démonstration. Généré par `presentation/construire_presentation.py` ; chiffres lus dans `docs/analyses/chiffres_cles.json` (données du 01/12/2026).*

18 diapositives, environ 10 min 00 s de parole, au format 16:9. Chaque diapositive porte des boutons cliquables qui ouvrent le site en ligne (<https://jauresmas.github.io/sig-portfolio-M/>) : la démonstration se fait en direct, sans quitter le diaporama.

Fil : les six missions de l'offre → constats → pour chaque mission, une diapositive « traitements » (chaque étape avec son outil libre, son équivalent ArcGIS et son script) puis une diapositive « résultat » → équivalences ArcGIS → trois premiers mois.

Visuels : uniquement nos rendus publiés dans `docs/` ; aucune capture des sites de la Ville ou d'Est Ensemble (elles restent dans `references/`, hors dépôt). Les données simulées portent la mention « DONNÉES FICTIVES – démonstration » sur les diapositives 8 et 9.

## 1. Un SIG au service de l'espace public

- **Message clé** : Une démonstration complète sur Montreuil, avec des données ouvertes, pensée pour le poste
- **Durée** : environ 25 s
- **Visuel** : `docs/cartes-imprimees/velo_amenagements_chainons.png`
- **Liens cliquables** : [Ouvrir le portfolio en ligne](https://jauresmas.github.io/sig-portfolio-M/) ; [Code et procédures sur GitHub](https://github.com/jauresmas/sig-portfolio-M)
- **Notes de l'orateur** : Bonjour. En dix minutes, je vous présente un portfolio construit pour ce poste : un SIG complet sur Montreuil, monté uniquement avec des données ouvertes. Pour chaque mission de l'offre, je vous montre d'abord comment on y arrive, puis le résultat. Tout est en ligne et je peux l'ouvrir en direct. C'est un projet personnel : ni la Ville ni Est Ensemble ne l'ont produit ou validé.

## 2. Six missions de l'offre, chacune en deux temps

- **Message clé** : D'abord les traitements, étape par étape, avec l'outil et le script et traitement dans QGIS ; ensuite le résultat
- **Durée** : environ 30 s
- **Liens cliquables** : Mission 1 – Acquérir et structurer les données (→ diapositive 4) ; Mission 2 – Garantir la qualité, documenter (→ diapositive 6) ; Mission 3 – Suivre le patrimoine de voirie (→ diapositive 8) ; Mission 4 – Outiller la décision (→ diapositive 10) ; Mission 5 – Cartes, web maps, tableaux de bord (→ diapositive 13) ; Mission 6 – Gouverner et accompagner (→ diapositive 15)
- **Notes de l'orateur** : J'ai construit le portfolio à partir de votre offre, qui décrit six missions. Pour chacune, je vous montre d'abord les traitements : chaque étape, l'outil utilisé, son équivalent ArcGIS et le script, à un clic. Le résultat vient ensuite, comme une preuve. Je veux vous montrer que je sais faire, pas seulement ce que j'ai fait. Chaque carte mène à sa mission.

## 3. Ce que j'ai observé avant de commencer

- **Message clé** : J'ai étudié les rendus publics de la Ville et d'Est Ensemble pour reprendre leurs codes
- **Durée** : environ 45 s
- **Liens cliquables** : [SIG territorial d'Est Ensemble](https://sigterritorial.est-ensemble.fr/)
- **Notes de l'orateur** : Avant de produire quoi que ce soit, j'ai étudié les rendus publics du SIG territorial et de Montreuil Data : 707 éléments publics recensés. Quatre constats ont orienté mes choix : la carte cyclable du service est faite sous QGIS, un inventaire du patrimoine de voirie se construit en 2026, Est Ensemble calcule déjà l'offre d'espaces verts par habitant, et certaines fenêtres d'information gagneraient à afficher des libellés clairs. J'ai repris les codes de cinq gabarits, avec un accent de couleur voisin et sans aucun logo. Les captures de ces sites restent dans mes notes : je ne les diffuse pas.

## 4. De la source brute à une base structurée

- **Message clé** : Cinq traitements scriptés, rejoués à chaque mise à jour : aucune manipulation à la main
- **Durée** : environ 40 s
- **Visuel** : `docs/img/captures/concepteur-preparation.png`
- **Liens cliquables** : [Étape 1 – Collecter par script](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/01_collecte/commun.py) ; [Étape 2 – Contrôler à la réception](https://github.com/jauresmas/sig-portfolio-M/blob/main/data/catalogue_sources.csv) ; [Étape 3 – Reprojeter, limiter à l'emprise](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/01_collecte/collecter.py) ; [Étape 4 – Charger et réparer](https://github.com/jauresmas/sig-portfolio-M/blob/main/db/etl/00_preparation.sql) ; [Étape 5 – Structurer](https://github.com/jauresmas/sig-portfolio-M/tree/main/db/ddl) ; [Collecte sur GitHub](https://github.com/jauresmas/sig-portfolio-M/tree/main/scripts/01_collecte) ; [Modèles QGIS](https://jauresmas.github.io/sig-portfolio-M/methode/#modeles-qgis)
- **Notes de l'orateur** : Première mission, acquérir et structurer. Un script de collecte lit les 51 jeux sur les services des producteurs. À la réception, je vérifie la licence et je compte les géométries invalides, vides ou en double. Je reprojette en Lambert-93 et je garde ce qui touche Montreuil et sa bande de 500 mètres. Le chargement passe par une zone de transit, puis la structuration : schémas, domaines de valeurs, contraintes. Pour une couche isolée, le même traitement existe en modèle graphique QGIS, l'équivalent de ModelBuilder. Chaque rangée ouvre son script.

## 5. La base sig_M : 51 jeux ouverts, tous sourcés

- **Message clé** : Une base PostGIS en Lambert-93, organisée par thème ; chaque jeu garde producteur, licence et date
- **Durée** : environ 25 s
- **Visuel** : `docs/img/mcd_sig_M.png`
- **Liens cliquables** : [Couches et sources](https://jauresmas.github.io/sig-portfolio-M/couches/) ; [Dictionnaire](https://jauresmas.github.io/sig-portfolio-M/donnees/dictionnaire.html) ; [Licences des données](https://github.com/jauresmas/sig-portfolio-M/blob/main/LICENCES-DONNEES.md)
- **Notes de l'orateur** : Le résultat, c'est la base sig_M : 51 jeux ouverts, d'une vingtaine de producteurs, l'IGN, l'INSEE, l'ONISR, Île-de-France Mobilités, la Ville, OpenStreetMap. Elle suit la logique d'une géodatabase d'entreprise : des schémas par thème et 72 domaines de valeurs qui refusent une saisie hors liste. Le modèle conceptuel est généré depuis la base elle-même.

## 6. Contrôler à chaque étape, documenter sans effort

- **Message clé** : La base refuse une partie des erreurs, les contrôles trouvent le reste, un second script vérifie les chiffres
- **Durée** : environ 40 s
- **Liens cliquables** : [Étape 1 – Refuser à la saisie](https://github.com/jauresmas/sig-portfolio-M/tree/main/db/ddl) ; [Étape 2 – 25 contrôles à chaque chargement](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/03_qualite/controles.py) ; [Étape 3 – Localiser les anomalies](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/03_qualite/rapport.py) ; [Étape 4 – Recalculer les chiffres](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/04_analyses/10_verification.py) ; [Étape 5 – Générer la documentation](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/02_etl/metadonnees.py) ; [Rapport qualité](https://jauresmas.github.io/sig-portfolio-M/qualite/rapport_qualite.html) ; [Procédure de contrôle](https://jauresmas.github.io/sig-portfolio-M/procedures/02_controle_qualite.html)
- **Notes de l'orateur** : Deuxième mission, la qualité. Le premier contrôle, c'est la base elle-même : une géométrie invalide ou une valeur hors liste est refusée. Ensuite, 25 contrôles tournent à chaque chargement, chacun avec un seuil et une sévérité, et chaque anomalie est localisée. Les chiffres publiés sont recalculés par un second script, écrit sans reprendre le SQL. Enfin, le dictionnaire et les fiches de métadonnées sont générés depuis la base. Le seul échec est expliqué : des identifiants de l'IGN qui changent d'une édition à l'autre.

## 7. Rapport qualité, dictionnaire, métadonnées

- **Message clé** : Régénérés à chaque chargement : la documentation n'est jamais en retard sur la base
- **Durée** : environ 25 s
- **Visuel** : `docs/img/captures/rapport-qualite.jpg` ; `docs/img/captures/dictionnaire.jpg` ; `docs/img/captures/metadonnees.jpg`
- **Liens cliquables** : [Ouvrir le rapport](https://jauresmas.github.io/sig-portfolio-M/qualite/rapport_qualite.html) ; [Ouvrir le dictionnaire](https://jauresmas.github.io/sig-portfolio-M/donnees/dictionnaire.html) ; [Ouvrir le catalogue](https://jauresmas.github.io/sig-portfolio-M/metadonnees/)
- **Notes de l'orateur** : Le résultat : un rapport qualité, avec le statut de chaque contrôle et la liste des anomalies ; un dictionnaire de toutes les tables et colonnes ; un catalogue de 34 fiches de métadonnées au format ISO, lisibles dans GeoNetwork ou dans QGIS. Tous les trois sont régénérés à chaque chargement.

## 8. Classer les tronçons à traiter

- **Message clé** : La méthode est réelle ; l'état des chaussées, absent des données ouvertes, est simulé et signalé
- **Durée** : environ 40 s
- **Visuel** : graphique natif : poids des enjeux (scripts/04_analyses/03_voirie_priorisation.sql)
- **Liens cliquables** : [Étape 1 – Assembler le patrimoine](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/04_analyses/03_voirie_priorisation.sql) ; [Étape 2 – Simuler l'état (fictif)](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/04_analyses/02_simulation_voirie_fictif.py) ; [Étape 3 – Mesurer les enjeux](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/04_analyses/03_voirie_priorisation.sql) ; [Étape 4 – Classer : état × enjeu](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/04_analyses/03_voirie_priorisation.sql) ; [Étape 5 – Ordonner et synthétiser](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/04_analyses/03_voirie_priorisation.sql) ; [Script de priorisation](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/04_analyses/03_voirie_priorisation.sql)
- **Notes de l'orateur** : Troisième mission, le suivi du patrimoine de voirie. J'assemble d'abord les tronçons de la Ville. Aucune donnée ouverte ne décrit l'état des chaussées : je l'ai donc simulé, avec une graine fixe, et c'est étiqueté partout. Ensuite, les enjeux sont réels : hiérarchie de la voie, écoles, transports, vélo, accidents, avec les poids que vous voyez à droite. Le classement croise l'état et l'enjeu, et un score ordonne les travaux. Avec un vrai relevé, seule l'étape 2 change. Très bon, bon, moyen, dégradé, très dégradé.

## 9. Où intervenir en priorité ?

- **Message clé** : Une carte des priorités par tronçon, une programmation, et un relevé terrain pour mettre l'état à jour
- **Durée** : environ 25 s
- **Visuel** : `docs/cartes-imprimees/voirie_priorites_DONNEES_FICTIVES.png`
- **Liens cliquables** : [Carte A4 (PDF)](https://jauresmas.github.io/sig-portfolio-M/cartes-imprimees/voirie_priorites_DONNEES_FICTIVES.pdf) ; [Relevé terrain QField](https://jauresmas.github.io/sig-portfolio-M/methode/)
- **Notes de l'orateur** : Le résultat : une carte des priorités. 22 tronçons ressortent en priorité 1, avec une programmation 2027, simulée elle aussi. Pour alimenter un vrai inventaire, j'ai préparé un relevé terrain QField, l'équivalent de Field Maps : formulaire, listes de valeurs et 19 contrôles. C'est la brique qui remplacerait la simulation.

## 10. Mesurer l'accès réel, à pied et à vélo

- **Message clé** : Des distances le long des rues, pas à vol d'oiseau, croisées avec la population et les revenus
- **Durée** : environ 40 s
- **Visuel** : `docs/img/captures/concepteur-desserte.png`
- **Liens cliquables** : [Étape 1 – Placer la population](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/04_analyses/01_population_batiment.sql) ; [Étape 2 – Construire le réseau](https://github.com/jauresmas/sig-portfolio-M/blob/main/db/etl/04_mobilite.sql) ; [Étape 3 – Calculer les distances à pied](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/04_analyses/05_espaces_verts.sql) ; [Étape 4 – Repérer les manques](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/04_analyses/04_velo.sql) ; [Étape 5 – Croiser et vérifier](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/04_analyses/10_verification.py) ; [Modèles QGIS](https://jauresmas.github.io/sig-portfolio-M/methode/#modeles-qgis) ; [Analyses sur GitHub](https://github.com/jauresmas/sig-portfolio-M/tree/main/scripts/04_analyses)
- **Notes de l'orateur** : Quatrième mission, l'aide à la décision. Je place d'abord la population dans les bâtiments d'habitation. Je construis ensuite le réseau piéton, puis je calcule les distances le long des rues avec pgRouting, l'équivalent de Network Analyst. Sur le graphe routier de la BD TOPO, je trace les chaînons cyclables manquants, et un regroupement repère les zones d'accidents. Enfin, je croise avec les revenus et je recalcule les distances avec un autre outil. Le calcul du sport existe aussi en modèle graphique QGIS : 99,96 % d'accord avec pgRouting.

## 11. Trois diagnostics pour décider

- **Message clé** : Continuité cyclable, accès aux espaces verts, sport en accès libre : chaque carte s'ouvre en grand
- **Durée** : environ 45 s
- **Visuel** : `docs/cartes-imprimees/velo_amenagements_chainons.png` ; `docs/cartes-imprimees/espaces_verts_acces_a_pied.png` ; `docs/cartes-imprimees/sport_desserte_pauvrete.png`
- **Liens cliquables** : [Carte web vélo](https://jauresmas.github.io/sig-portfolio-M/cartes/velo/) ; [Carte web fraîcheur](https://jauresmas.github.io/sig-portfolio-M/cartes/fraicheur/) ; [Tableau de bord](https://jauresmas.github.io/sig-portfolio-M/tableau-de-bord/) ; [Carte A4 – Vélo : où le réseau est coupé](https://jauresmas.github.io/sig-portfolio-M/cartes-imprimees/velo_amenagements_chainons.pdf) ; [Carte A4 – Espaces verts à 300 m à pied](https://jauresmas.github.io/sig-portfolio-M/cartes-imprimees/espaces_verts_acces_a_pied.pdf) ; [Carte A4 – Sport en accès libre à 500 m](https://jauresmas.github.io/sig-portfolio-M/cartes-imprimees/sport_desserte_pauvrete.pdf)
- **Notes de l'orateur** : Trois résultats. À vélo, autour de Montreuil, le réseau est morcelé : 64 chaînons manquants, et le plus grand réseau continu ne porte que 46 % du linéaire. 71 % des habitants ont un espace vert public à 300 mètres à pied, mais seulement 20,5 % pour un espace d'au moins un hectare, proche du repère de l'OMS Europe. La moitié des 6-17 ans a un équipement sportif libre à 500 mètres, avec de forts écarts entre quartiers ; les IRIS les plus pauvres sont plutôt mieux desservis : corrélation de rang de 0,36 sur 41 IRIS. Clic sur « Carte web vélo » pour la démonstration.

## 12. Quels tronçons cyclables aménager ensuite ?

- **Message clé** : Deux listes classées sur six critères explicites : une aide à la décision, à valider sur le terrain
- **Durée** : environ 35 s
- **Visuel** : `docs/cartes-imprimees/velo_troncons_candidats.png`
- **Liens cliquables** : [Carte A4 (PDF)](https://jauresmas.github.io/sig-portfolio-M/cartes-imprimees/velo_troncons_candidats.pdf) ; [Carte web](https://jauresmas.github.io/sig-portfolio-M/cartes/velo/) ; [Script du classement](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/04_analyses/04_velo_candidats.sql)
- **Notes de l'orateur** : Pour proposer aux élus, je classe séparément deux familles : 14 axes sans aménagement, et 26 tronçons qui regroupent par rue les chaînons manquants de Montreuil. Six critères, d'abord la continuité et les accidents. Avec trois autres jeux de poids, 5 des 10 tronçons mis en avant restent dans les cinq premiers. Sept des dix premiers axes sont déjà au Plan vélo de la Ville ; 11 axes sont départementaux, la décision se partage donc avec le Département. C'est une aide à la décision, à valider sur le terrain ; chaque tronçon a sa fiche sur la carte web.

## 13. De la base aux cartes et au tableau de bord

- **Message clé** : Tout est régénéré par script : une mise à jour des données refait toutes les cartes
- **Durée** : environ 40 s
- **Liens cliquables** : [Étape 1 – Préparer les couches](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/05_rendus/01_couches_carto.sql) ; [Étape 2 – Mettre en page dans QGIS](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/05_rendus/03_cartes_qgis.py) ; [Étape 3 – Finir le graphisme](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/05_rendus/04_finition.py) ; [Étape 4 – Publier pour le web](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/05_rendus/02_export_web.py) ; [Étape 5 – Tester avant de publier](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/05_rendus/11_tester_portail.py) ; [Rendus sur GitHub](https://github.com/jauresmas/sig-portfolio-M/tree/main/scripts/05_rendus) ; [Atlas des quartiers (PDF)](https://jauresmas.github.io/sig-portfolio-M/cartes-imprimees/atlas_quartiers_velo_accidents.pdf)
- **Notes de l'orateur** : Cinquième mission, les rendus. Les couches d'habillage sont calculées dans un ordre fixé, pour que les cartes soient identiques à chaque relance. QGIS fait la mise en page : deux modèles A4, cinq cartes et un atlas des quatorze quartiers. La finition se fait dans Inkscape, par script : c'est mon équivalent d'Illustrator. Pour le web, j'exporte en WGS84 avec la source et la licence. Avant de publier, un script teste les liens, les chiffres du récit et l'affichage sur mobile.

## 14. Un tableau de bord, une carte web, un récit

- **Message clé** : Pour les agents, les élus et le public, sur les fonds de l'IGN, sans licence logicielle
- **Durée** : environ 30 s
- **Visuel** : `docs/img/captures/tableau-de-bord.jpg` ; `docs/img/captures/carte-velo.jpg` ; `docs/img/captures/recit-chapitre.jpg`
- **Liens cliquables** : [Ouvrir le tableau de bord](https://jauresmas.github.io/sig-portfolio-M/tableau-de-bord/) ; [Ouvrir la carte web](https://jauresmas.github.io/sig-portfolio-M/cartes/velo/) ; [Ouvrir le récit](https://jauresmas.github.io/sig-portfolio-M/recit/)
- **Notes de l'orateur** : Les résultats en ligne. Un tableau de bord par quartier, l'équivalent d'ArcGIS Dashboards : on choisit un quartier, tout se met à jour, et le tableau s'exporte. Une carte web avec les tronçons candidats, la recherche d'adresse et l'export d'image. Et un récit en neuf étapes, l'équivalent d'une StoryMap, dont les chiffres sont vérifiés automatiquement. Je peux en ouvrir un en direct.

## 15. Une mise à jour que d'autres peuvent rejouer

- **Message clé** : Une procédure écrite pas à pas et chronométrée ; des règles disent qui fait quoi, et à quel rythme
- **Durée** : environ 35 s
- **Liens cliquables** : [Procédure de mise à jour](https://jauresmas.github.io/sig-portfolio-M/procedures/01_mise_a_jour_couche.html) ; [Étape 1 – Repérer la nouvelle version](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/01_collecte/veille.py) ; [Étape 2 – Collecter et intégrer](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/02_etl/etl.py) ; [Étape 3 – Contrôler et comparer](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/03_qualite/ecarts_mise_a_jour.py) ; [Étape 4 – Régénérer les rendus](https://github.com/jauresmas/sig-portfolio-M/tree/main/scripts/05_rendus) ; [Étape 5 – Vérifier et publier](https://github.com/jauresmas/sig-portfolio-M/blob/main/scripts/05_rendus/11_tester_portail.py) ; [Fiche de gouvernance](https://jauresmas.github.io/sig-portfolio-M/procedures/03_gouvernance.html) ; [Jeu open data](https://jauresmas.github.io/sig-portfolio-M/opendata/) ; [Guide (PDF)](https://jauresmas.github.io/sig-portfolio-M/guide/guide_utilisateur.pdf)
- **Notes de l'orateur** : Dernière mission : gouverner et accompagner. La mise à jour d'une couche est écrite pas à pas, en neuf étapes que je regroupe ici en cinq. Je l'ai rejouée le 1er décembre : vous voyez les durées mesurées. Une fiche de gouvernance dit qui produit, qui valide et à quel rythme chaque source est rafraîchie. Le jeu open data ne contient aucune donnée personnelle. Et pour les collègues, un guide de deux pages.

## 16. ArcGIS et open source : la même démarche

- **Message clé** : La Ville travaille sous ArcGIS : chaque brique du portfolio a son équivalent direct
- **Durée** : environ 25 s
- **Visuel** : tableau natif (procedures/04_equivalences_arcgis.md)
- **Liens cliquables** : [Tableau complet des équivalences](https://jauresmas.github.io/sig-portfolio-M/procedures/04_equivalences_arcgis.html)
- **Notes de l'orateur** : La Ville travaille sous ArcGIS. Vous l'avez vu à chaque étape : chaque brique de ce portfolio a son équivalent direct. Ce tableau les rassemble. La démarche est la même et se transpose dans ArcGIS Pro, Online et Dashboards ; la fiche complète liste aussi les écarts à connaître.

## 17. Mes trois premiers mois : une proposition

- **Message clé** : Écouter d'abord, puis structurer, et livrer des outils utiles au service
- **Durée** : environ 40 s
- **Notes de l'orateur** : Pour mes trois premiers mois, je propose d'abord d'écouter : rencontrer mon binôme, le service, la DSI et le SIG d'Est Ensemble, et inventorier l'existant. Ensuite structurer : le modèle de l'inventaire de voirie, des contrôles qualité automatiques, une procédure de mise à jour pour chaque couche. Enfin livrer : un premier tableau de bord de suivi, un modèle de mise en page commun, et une première formation. C'est une proposition, à ajuster à vos priorités.

## 18. Merci

- **Message clé** : Tout reste en ligne : site, code, procédures et journal de bord
- **Durée** : environ 15 s
- **Liens cliquables** : [Portfolio en ligne](https://jauresmas.github.io/sig-portfolio-M/) ; [Carte web vélo](https://jauresmas.github.io/sig-portfolio-M/cartes/velo/) ; [Tableau de bord](https://jauresmas.github.io/sig-portfolio-M/tableau-de-bord/) ; [Récit](https://jauresmas.github.io/sig-portfolio-M/recit/) ; [Guide utilisateur (PDF)](https://jauresmas.github.io/sig-portfolio-M/guide/guide_utilisateur.pdf) ; [Dépôt GitHub : code, procédures, journal](https://github.com/jauresmas/sig-portfolio-M)
- **Notes de l'orateur** : Merci. Tout reste en ligne après l'entretien : le site, le code, les procédures et le journal de bord qui retrace chaque décision. Je suis prêt pour vos questions, et je peux ouvrir n'importe quelle page en direct.
