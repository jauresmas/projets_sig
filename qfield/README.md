# QField : relevé terrain de l'état des chaussées

> **DONNÉES FICTIVES – démonstration.** Le formulaire est un vrai outil de terrain, mais aucune donnée ouverte ne décrit l'état des chaussées de Montreuil. Les 12 relevés pré-remplis sont donc fictifs. Ils reprennent l'état simulé en Phase 4 (`voirie.releve_etat_fictif`). Projet personnel – démonstration.

Le dossier `releve_voirie_DONNEES_FICTIVES/` est un projet QField prêt à copier sur un téléphone ou une tablette. C'est l'équivalent d'une carte ArcGIS Field Maps avec formulaire, ou d'un formulaire Survey123.

![Aperçu du projet QField](../docs/img/qfield_apercu_carte.png)

## Contenu

| Fichier | Contenu | Source et licence |
|---|---|---|
| `releve_voirie_DONNEES_FICTIVES.qgs` | Projet QGIS / QField : couches, styles, formulaire, accrochage, chemins relatifs | Projet personnel – démonstration |
| `releve_etat_chaussee_DONNEES_FICTIVES.gpkg` | Couche de saisie `releve_etat_chaussee_DONNEES_FICTIVES` (points, EPSG:2154) et domaine `dom_etat_chaussee` | **DONNÉES FICTIVES – démonstration** |
| `referentiel_voirie.gpkg` | `troncons_voie` (1 695 tronçons réels, en lecture seule) et `limite_commune` | Ville de Montreuil, d'après APUR (Licence Ouverte 2.0) ; IGN (Licence Ouverte 2.0) |
| `releve_voirie_DONNEES_FICTIVES_attachments.zip` | Base de styles du projet, écrite par QGIS 3.34 à côté d'un `.qgs` | – |
| `DCIM/` | Photos prises sur le terrain (vide au départ) | – |
| Fond Plan IGN v2 | Flux de tuiles de la Géoplateforme, en ligne | IGN, Licence Ouverte 2.0 |

- **Stockage** : Lambert-93 (EPSG:2154).
- **Affichage** : projet en EPSG:3857, pour que les tuiles du Plan IGN ne soient pas rééchantillonnées.

## Le formulaire

Deux onglets : **Relevé**, puis **Photo et commentaire**.

![Formulaire du relevé](../docs/img/qfield_formulaire.png)

*Capture du formulaire construit par QGIS. QField affiche la même structure avec ses propres composants.*

| Champ | Saisie | Automatisme ou contrôle |
|---|---|---|
| Mention | Lecture seule | Valeur par défaut « DONNÉES FICTIVES – démonstration ». Contrainte forte : la mention ne peut pas être modifiée. |
| Date et heure du relevé | Calendrier | Valeur par défaut `now()`. |
| Agent | Texte | Obligatoire. La dernière valeur saisie est mémorisée. |
| Voie, Tronçon (n° référentiel) | Lecture seule | Rattachement automatique au tronçon le plus proche dans un rayon de 30 m, recalculé si le point est déplacé : `overlay_nearest(..., max_distance:=30)`. |
| État de la chaussée | Liste de 1 à 5 | Obligatoire (contrainte forte). Même échelle que `voirie.dom_etat_chaussee`. |
| Dégradation principale | Liste | Aucune, Fissures, Faïençage, Nids-de-poule, Orniérage, Affaissement, Réparation provisoire, Autre. |
| Mise en sécurité urgente | Case à cocher | Non cochée par défaut. |
| Photo | Appareil photo / pièce jointe | Chemin relatif au projet. Nommage `DCIM/releve_AAAAMMJJ_hhmmss.jpg` (propriété QFieldSync). |
| Commentaire | Texte multiligne | – |
| Identifiant, indicateur fictif | Masqués | `uuid()` ; `donnee_fictive = true`, imposé par une contrainte forte. |

Points éloignés de la voirie : à plus de 30 m d'un tronçon, le rattachement reste vide. Une **contrainte souple** avertit alors l'agent de rapprocher le point de la chaussée, sans bloquer la saisie. L'accrochage (*snapping*) aux tronçons est activé, avec une tolérance de 12 pixels.

## Régénérer le projet

```powershell
.venv\Scripts\python.exe scripts\05_rendus\08_projet_qfield.py
```

Le script enchaîne trois étapes :
1. Il exporte les données de PostGIS : tronçons, limite communale, et 12 relevés fictifs tirés avec la graine 93048 dans le quartier Centre-ville, à raison de 2 ou 3 par classe d'état.
2. Il lance `qfield/creer_projet_qfield.py` avec le Python de QGIS, dans un profil temporaire.
3. Il note le résultat dans `qualite.journal_etl`.

Le projet est enregistré sans le nom du compte Windows (option QGIS d'anonymisation des projets).

**Contrôles automatiques** : 19 sur 19 conformes. Le constructeur relit le projet qu'il vient d'écrire et vérifie :
- les 4 couches valides et les chemins relatifs ;
- l'absence d'identifiant et de nom de compte dans le projet ;
- la mention FICTIF dans le titre, dans le nom de la couche et sur chaque relevé ;
- les widgets, les deux onglets et les champs en lecture seule ;
- le rattachement au bon tronçon sur un point de test ;
- `uuid` et horodatage ;
- le refus d'un relevé sans état, l'acceptation d'un relevé complet, et l'avertissement hors voirie ;
- l'accrochage et les propriétés QFieldSync.

## Utiliser le projet sur le terrain

1. Copier le dossier `releve_voirie_DONNEES_FICTIVES/` sur l'appareil. Dans QField, l'ouvrir par *Ouvrir un fichier local*. On peut aussi préparer le paquet avec l'extension QFieldSync de QGIS : la couche de relevé est déjà marquée « hors ligne », le référentiel « copie ».
2. Saisir les relevés. Le fond Plan IGN demande une connexion. Pour travailler hors ligne, QFieldSync peut produire un fond MBTiles de l'emprise.
3. Au retour, récupérer le GeoPackage de relevés. Le contrôler, puis l'intégrer à la base : la procédure est écrite en Phase 6.

## Équivalences ArcGIS

| QField / QGIS | ArcGIS |
|---|---|
| Projet `.qgs` + GeoPackage copiés sur l'appareil, ou QFieldSync / QFieldCloud | Carte Field Maps hors ligne (zone de carte) ou formulaire Survey123 |
| Formulaire glisser-déposer, onglets, widgets | Formulaire Field Maps (groupes) |
| Valeur par défaut `overlay_nearest(...)` | Expression Arcade calculée (`Nearest` / `Intersects` sur une couche de référence) |
| Contraintes fortes et souples | Champs obligatoires et contraintes Arcade |
| Pièce jointe photo dans `DCIM/` | Pièces jointes de la couche d'entités |

## Limites

- **Pas de test sur un appareil.** Le projet est vérifié dans QGIS 3.34 : couches, widgets, valeurs par défaut, contraintes. Il n'a pas été ouvert dans QField sur un téléphone.
- **Nommage des photos.** Il dépend de la propriété QFieldSync `attachment_naming`, à confirmer sur le terrain.
- **Saisie hors voirie.** Le rayon de rattachement de 30 m convient aux relevés de chaussée. Il ne convient pas aux trottoirs larges ni aux places : le rattachement reste vide et l'avertissement s'affiche.
