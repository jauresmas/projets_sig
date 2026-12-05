# Couches des pages web

Fichiers GeoJSON (RFC 7946, EPSG:4326) servis par les cartes web, le tableau de bord et le récit. Générés par `scripts/05_rendus/02_export_web.py` à partir de la base PostGIS du projet. Le détail (sources, millésimes, empreintes) est dans `catalogue.json`.

**Projet personnel – démonstration.** Les couches dont le nom contient `DONNEES_FICTIVES` sont simulées : **DONNÉES FICTIVES – démonstration**.

| Fichier | Contenu | Objets | Licence | Attribution |
|---|---|---:|---|---|
| `couches/commune_montreuil.geojson` | Limite communale de Montreuil | 1 | Licence Ouverte 2.0 (Etalab) | IGN |
| `couches/masque_montreuil.geojson` | Masque hors commune | 1 | Licence Ouverte 2.0 (Etalab) | IGN |
| `couches/quartiers.geojson` | Quartiers de Montreuil | 14 | Licence Ouverte 2.0 (Etalab) | Ville de Montreuil |
| `couches/gares.geojson` | Gares et stations de métro | 12 | Licence Ouverte 2.0 (Etalab) | Île-de-France Mobilités |
| `couches/amenagements_cyclables.geojson` | Aménagements cyclables | 1189 | Open Database License (ODbL) 1.0 | Geovelo, © les contributeurs d'OpenStreetMap |
| `couches/chainons_manquants.geojson` | Chaînons manquants du réseau cyclable | 64 | Open Database License (ODbL) 1.0 | Calcul du projet d'après Geovelo (© les contributeurs d'OpenStreetMap) et IGN BD TOPO |
| `couches/velo_troncons_candidats.geojson` | Tronçons cyclables candidats à aménager | 40 | Open Database License (ODbL) 1.0 | Calcul du projet d'après Geovelo (© les contributeurs d'OpenStreetMap), IGN BD TOPO, ONISR, INSEE, Éducation nationale, IDFM, ANCT et Région Île-de-France |
| `couches/zones_accumulation.geojson` | Zones d'accumulation d'accidents piéton ou vélo | 25 | Licence Ouverte 2.0 (Etalab) | ONISR (BAAC), calcul du projet |
| `couches/poles_desserte_cyclable.geojson` | Desserte cyclable des écoles, collèges, lycées et gares | 93 | Open Database License (ODbL) 1.0 | Éducation nationale, IDFM, Geovelo, Vélib', © les contributeurs d'OpenStreetMap |
| `couches/espaces_verts.geojson` | Espaces verts publics | 206 | Licence Ouverte 2.0 (Etalab) | L'Institut Paris Region |
| `couches/acces_espaces_verts_batiments.geojson` | Distance à pied du logement à l'espace vert public le plus proche | 7438 | Open Database License (ODbL) 1.0 | IGN, INSEE, L'Institut Paris Region, © les contributeurs d'OpenStreetMap ; calcul du projet |
| `couches/ilots_chaleur.geojson` | Îlots de chaleur urbains (aléa de jour et de nuit) | 1248 | Licence Ouverte 2.0 (Etalab) | L'Institut Paris Region |
| `couches/quartiers_espaces_verts_chaleur.geojson` | Quartiers : manque d'espaces verts et exposition à la chaleur | 14 | Open Database License (ODbL) 1.0 | L'Institut Paris Region, INSEE, © les contributeurs d'OpenStreetMap ; calcul du projet |
| `couches/equipements_sportifs_libres.geojson` | Équipements sportifs en accès libre | 43 | Licence Ouverte 2.0 (Etalab) | Ministère chargé des Sports |
| `couches/sport_iris.geojson` | Desserte sportive des 6-17 ans et pauvreté par IRIS | 41 | Open Database License (ODbL) 1.0 | Ministère des Sports, INSEE, ANCT, IGN, © les contributeurs d'OpenStreetMap ; calcul du projet |
| `couches/voirie_priorite_troncons_DONNEES_FICTIVES.geojson` | Priorités de travaux de voirie par tronçon – DONNÉES FICTIVES – démonstration | 1637 | Licence Ouverte 2.0 (Etalab) | Géométries : Ville de Montreuil d'après APUR ; attributs simulés par le projet |
| `opendata/accidents_pietons_cyclistes_montreuil_2021_2025.geojson` | Accidents corporels impliquant un piéton ou un cycliste, 2021-2025 | 296 | Licence Ouverte 2.0 (Etalab) | ONISR (BAAC), mise en forme du projet |

Les couches sous ODbL sont des bases de données dérivées d'OpenStreetMap : leur réutilisation impose la même licence et la mention « © les contributeurs d'OpenStreetMap ».
