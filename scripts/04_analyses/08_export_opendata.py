"""Cas d'usage 5 – exporte le jeu ouvert « accidents impliquant un piéton ou un cycliste à Montreuil » dans docs/opendata/.

Fichiers produits (tous régénérés à chaque exécution, à partir de la vue opendata.v_accident_pieton_cycliste et de la
ligne correspondante d'opendata.jeu_publie) :
  - <nom>.geojson       GeoJSON RFC 7946 (WGS84, longitude/latitude, 6 décimales, pas de membre « crs ») ;
  - <nom>.csv           CSV UTF-8, séparateur virgule, point décimal, colonnes longitude/latitude ;
  - schema.json         schéma Table Schema (Frictionless) du CSV : types, contraintes, valeurs permises ;
  - datapackage.json    Data Package : licence, sources, ressources avec taille et empreinte SHA-256 ;
  - <id>.xml            fiche de métadonnées ISO 19115/19139 (profil INSPIRE, même générateur que docs/metadonnees) ;
  - README.md           description, licence, mention d'attribution, dictionnaire des champs, méthode et limites.
Projet personnel – démonstration.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "scripts" / "02_etl"))
import metadonnees  # noqa: E402

ID_JEU = "accidents_pietons_cyclistes_montreuil"
NOM_FICHIER = "accidents_pietons_cyclistes_montreuil_2021_2025"
SORTIE = RACINE / "docs" / "opendata"
VUE = "opendata.v_accident_pieton_cycliste"
LICENCE = {"name": "etalab-2.0", "title": "Licence Ouverte / Open Licence version 2.0",
           "path": "https://www.etalab.gouv.fr/licence-ouverte-open-licence/"}
SOURCES = ["baac_accidents", "montreuil_quartiers"]
# page de présentation du jeu source (ref.source.url liste les fichiers téléchargés) ; voir scripts/01_collecte/sources.py
PAGES = {"baac_accidents": "https://www.data.gouv.fr/datasets/"
                           "bases-de-donnees-annuelles-des-accidents-corporels-de-la-circulation-routiere-annees-de-2005-a-2025"}

# type Table Schema, titre et contraintes de chaque colonne de la vue (hors géométrie) ; les valeurs permises des codes
# sont lues dans les domaines de la base
CHAMPS = {
    "id_accident": ("string", "Identifiant de l'accident", {"required": True, "unique": True, "pattern": r"^\d{12}$"}),
    "date_accident": ("date", "Date", {"required": True}),
    "annee": ("integer", "Année", {"required": True, "minimum": 2021, "maximum": 2025}),
    "heure": ("string", "Heure", {"required": True, "pattern": r"^([01]\d|2[0-3]):[0-5]\d$"}),
    "usagers_vulnerables": ("string", "Usagers vulnérables impliqués", {"required": True, "enum": ["Piéton", "Cycliste", "Piéton et cycliste"]}),
    "code_gravite": ("string", "Code de gravité", {"required": True, "enum_domaine": "mobilite.dom_gravite_accident"}),
    "gravite": ("string", "Gravité", {"required": True}),
    "nb_pietons": ("integer", "Piétons impliqués", {"required": True, "minimum": 0}),
    "nb_pietons_tues_hospitalises": ("integer", "Piétons tués ou hospitalisés", {"required": True, "minimum": 0}),
    "nb_cyclistes": ("integer", "Cyclistes impliqués", {"required": True, "minimum": 0}),
    "nb_cyclistes_tues_hospitalises": ("integer", "Cyclistes tués ou hospitalisés", {"required": True, "minimum": 0}),
    "code_luminosite": ("string", "Code d'éclairage", {"required": True, "enum_domaine": "mobilite.dom_luminosite"}),
    "luminosite": ("string", "Éclairage", {"required": True}),
    "code_intersection": ("string", "Code d'intersection", {"required": True, "enum_domaine": "mobilite.dom_intersection"}),
    "intersection": ("string", "Intersection", {"required": True}),
    "quartier": ("string", "Quartier", {}),
    "zone_accumulation": ("integer", "Zone d'accumulation", {"minimum": 1}),
    "longitude": ("number", "Longitude", {"required": True, "minimum": -180, "maximum": 180}),
    "latitude": ("number", "Latitude", {"required": True, "minimum": -90, "maximum": 90}),
}


def _json(v):
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() and v.as_tuple().exponent >= 0 else float(v)
    if isinstance(v, date):
        return v.isoformat()
    return v


def _accord(n: int, adjectif: str) -> str:
    return f"{n} {adjectif}{'s' if n > 1 else ''}"


def _empreinte(chemin: Path) -> str:
    return "sha256:" + hashlib.sha256(chemin.read_bytes()).hexdigest()


def executer(cx) -> str:
    SORTIE.mkdir(parents=True, exist_ok=True)
    jeu = cx.execute("SELECT titre, description, code_licence, attribution, frequence_maj, date_publication, mots_cles "
                     "FROM opendata.jeu_publie WHERE id = %s", (ID_JEU,)).fetchone()
    if jeu is None:
        raise RuntimeError(f"{ID_JEU} absent d'opendata.jeu_publie : exécuter 07_opendata.sql d'abord")
    titre, description, code_licence, attribution, frequence, date_pub, mots_cles = jeu
    if code_licence != "LO2":
        raise RuntimeError(f"licence inattendue pour {ID_JEU} : {code_licence}")
    colonnes = list(CHAMPS)
    commentaires = dict(cx.execute(
        "SELECT a.attname, col_description(a.attrelid, a.attnum) FROM pg_attribute a "
        "WHERE a.attrelid = %s::regclass AND a.attnum > 0 AND NOT a.attisdropped", (VUE,)).fetchall())
    manquantes = [c for c in colonnes if c not in commentaires]
    if manquantes:
        raise RuntimeError(f"colonnes absentes de {VUE} : {manquantes}")
    lignes = cx.execute(f"SELECT {', '.join(colonnes)}, ST_AsGeoJSON(geom, 6) FROM {VUE} "
                        "ORDER BY date_accident, heure, id_accident").fetchall()

    # GeoJSON RFC 7946
    entites = [{"type": "Feature", "id": r[0], "geometry": json.loads(r[-1]),
                "properties": {c: _json(v) for c, v in zip(colonnes, r[:-1]) if c not in ("longitude", "latitude")}}
               for r in lignes]
    geojson = SORTIE / f"{NOM_FICHIER}.geojson"
    geojson.write_text(json.dumps({"type": "FeatureCollection", "name": NOM_FICHIER, "features": entites},
                                  ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # CSV
    fichier_csv = SORTIE / f"{NOM_FICHIER}.csv"
    with fichier_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(colonnes)
        for r in lignes:
            w.writerow(["" if v is None else _json(v) for v in r[:-1]])

    # Table Schema
    champs = []
    for c, (type_c, titre_c, contraintes) in CHAMPS.items():
        cons = {k: v for k, v in contraintes.items() if k != "enum_domaine"}
        if "enum_domaine" in contraintes:
            schema_d, table_d = contraintes["enum_domaine"].split(".")
            cons["enum"] = [r[0] for r in cx.execute(f"SELECT code FROM {schema_d}.{table_d} ORDER BY ordre NULLS LAST, code")]
        d = {"name": c, "title": titre_c, "description": commentaires[c], "type": type_c}
        if type_c == "date":
            d["format"] = "%Y-%m-%d"
        if cons:
            d["constraints"] = cons
        champs.append(d)
    schema = {"$schema": "https://specs.frictionlessdata.io/schemas/table-schema.json",
              "fields": champs, "primaryKey": "id_accident", "missingValues": [""]}
    (SORTIE / "schema.json").write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")

    # Data Package
    sources = {r[0]: r[1:] for r in cx.execute(
        "SELECT id, nom, producteur, licence, code_licence, url, millesime FROM ref.source WHERE id = ANY(%s)", (SOURCES,))}
    if set(sources) != set(SOURCES) or any(s[3] != "LO2" for s in sources.values()):
        raise RuntimeError("sources du jeu ouvert absentes de ref.source ou sous une autre licence que LO2")
    paquet = {
        "name": ID_JEU.replace("_", "-"), "title": titre, "description": description,
        "keywords": mots_cles, "licenses": [LICENCE], "version": date_pub.isoformat(), "created": date_pub.isoformat(),
        "sources": [{"title": f"{s[0]} ({s[1]}, {s[5]})", "path": PAGES.get(k, metadonnees.premiere_url(s[4]))} for k, s in sources.items()],
        "contributors": [{"title": metadonnees.CONTACT["organisation"], "email": metadonnees.CONTACT["courriel"], "role": "wrangler"}],
        "resources": [
            {"name": "accidents-csv", "path": fichier_csv.name, "format": "csv", "mediatype": "text/csv", "encoding": "utf-8",
             "dialect": {"delimiter": ",", "header": True}, "schema": "schema.json",
             "bytes": fichier_csv.stat().st_size, "hash": _empreinte(fichier_csv)},
            {"name": "accidents-geojson", "path": geojson.name, "format": "geojson", "mediatype": "application/geo+json",
             "encoding": "utf-8", "bytes": geojson.stat().st_size, "hash": _empreinte(geojson)},
        ],
    }
    (SORTIE / "datapackage.json").write_text(json.dumps(paquet, ensure_ascii=False, indent=2), encoding="utf-8")

    # fiche ISO 19139
    commentaire_vue = cx.execute("SELECT obj_description(%s::regclass, 'pg_class')", (VUE,)).fetchone()[0]
    bbox = cx.execute(f"SELECT ST_XMin(e), ST_XMax(e), ST_YMin(e), ST_YMax(e) FROM (SELECT ST_Extent(geom)::geometry e FROM {VUE}) s").fetchone()
    resume = description.replace(" Projet personnel – démonstration : ce n'est", " Ce n'est")  # la mention est ajoutée par la fiche
    info = {"tables": [{"nom": VUE, "commentaire": resume, "nb": len(lignes), "geom": "POINT"}],
            "sources": {k: dict(zip(["nom", "producteur", "licence", "code_licence", "url", "millesime"], v[:4] + (PAGES.get(k, v[4]), v[5])))
                        for k, v in sources.items()},
            "bbox": bbox, "objets": [("point", len(lignes))], "fichiers_etl": set(), "anomalies": 0, "controles": set()}
    genealogie = (
        "Sources : " + " ; ".join(f"{s[0]} ({s[1]}, {s[5]}, {s[2]})" for s in sources.values()) + ". "
        "Sélection des accidents des BAAC 2021-2025 localisés dans la commune de Montreuil et impliquant au moins un piéton ou "
        "un cycliste ; victimes comptées à partir des usagers ; zones d'accumulation par regroupement spatial (DBSCAN, 50 m, "
        "3 accidents) ; rattachement au quartier (scripts/04_analyses/04_velo.sql). Publication en WGS84 et libellés des codes "
        "BAAC (07_opendata.sql, 08_export_opendata.py). Un attribut dérivé d'OpenStreetMap (ODbL) a été exclu pour que le "
        "jeu reste entièrement sous Licence Ouverte 2.0. Localisations déclarées par les forces de l'ordre, précision variable.")
    arbre = metadonnees.construire_fiche(
        ID_JEU, titre, "tn", "transportation", info, date_pub.isoformat(), None,
        crs=("http://www.opengis.net/def/crs/EPSG/0/4326", "EPSG:4326 – WGS 84"),
        formats=[("GeoJSON", "RFC 7946"), ("CSV", "RFC 4180, UTF-8")], genealogie=genealogie, mots_cles=mots_cles)
    manquants = metadonnees.verifier_fiche(arbre)
    if manquants:
        raise RuntimeError(f"fiche {ID_JEU} : éléments INSPIRE manquants : {', '.join(manquants)}")
    arbre.write(str(SORTIE / f"{ID_JEU}.xml"), encoding="utf-8", xml_declaration=True, pretty_print=True)

    # README
    stats = cx.execute(f"""SELECT count(*), count(*) FILTER (WHERE usagers_vulnerables <> 'Cycliste'),
        count(*) FILTER (WHERE usagers_vulnerables <> 'Piéton'), count(*) FILTER (WHERE code_gravite = 'MORTEL'),
        count(*) FILTER (WHERE code_gravite = 'GRAVE'), min(date_accident), max(date_accident) FROM {VUE}""").fetchone()
    dico = "\n".join(f"| `{c['name']}` | {c['type']} | {c['description']} |" for c in champs)
    (SORTIE / "README.md").write_text(f"""# {titre}

> Projet personnel – démonstration. Ce jeu n'est pas publié par la Ville de Montreuil ni par Est Ensemble.

{description}

| | |
|---|---|
| Objets | {stats[0]} accidents ({stats[1]} avec au moins un piéton, {stats[2]} avec au moins un cycliste), dont {_accord(stats[3], 'mortel')} et {_accord(stats[4], 'grave')} |
| Période | du {stats[5]:%d/%m/%Y} au {stats[6]:%d/%m/%Y} |
| Emprise | commune de Montreuil (INSEE 93048) |
| Système de coordonnées | WGS 84 (EPSG:4326), longitude/latitude en degrés décimaux |
| Mise à jour | {frequence} |
| Date de production | {date_pub:%d/%m/%Y} |
| Licence | [{LICENCE['title']}]({LICENCE['path']}) |

## Mention d'attribution

Toute réutilisation doit mentionner : « {attribution} », avec la date de production.

## Fichiers

| Fichier | Contenu |
|---|---|
| [`{geojson.name}`]({geojson.name}) | GeoJSON (RFC 7946), une entité ponctuelle par accident |
| [`{fichier_csv.name}`]({fichier_csv.name}) | CSV UTF-8, séparateur virgule, colonnes `longitude` et `latitude` |
| [`schema.json`](schema.json) | schéma [Table Schema](https://specs.frictionlessdata.io/table-schema/) du CSV (types, contraintes, valeurs permises) |
| [`datapackage.json`](datapackage.json) | [Data Package](https://specs.frictionlessdata.io/data-package/) : licence, sources, tailles et empreintes SHA-256 |
| [`{ID_JEU}.xml`]({ID_JEU}.xml) | fiche de métadonnées ISO 19115/19139 (profil INSPIRE) |

## Champs

| Champ | Type | Description |
|---|---|---|
{dico}

## Méthode

1. Accidents corporels des bases annuelles BAAC 2021 à 2025 (ONISR), localisés dans la commune de Montreuil.
2. Conservation des accidents impliquant au moins un piéton (catégorie d'usager 3) ou un cycliste (conducteur ou passager
   d'une bicyclette ou d'un vélo à assistance électrique). Les victimes sont comptées à partir de la table des usagers :
   tué (gravité 2) ou blessé hospitalisé (gravité 3).
3. Gravité de l'accident : MORTEL s'il y a au moins un tué, GRAVE s'il y a au moins un blessé hospitalisé, sinon LEGER.
4. Zone d'accumulation : au moins 3 accidents du jeu à moins de 50 m les uns des autres (DBSCAN). Ce n'est pas une zone
   d'accumulation d'accidents corporels (ZAAC) au sens réglementaire.
5. Reprojection en WGS 84, libellés des codes BAAC, export par `scripts/04_analyses/08_export_opendata.py`.

## Limites

- Les BAAC ne recensent que les accidents corporels ayant fait l'objet d'un procès-verbal des forces de l'ordre : les
  accidents sans blessé et une partie des accidents de vélo seuls ne sont pas comptés.
- Les coordonnées sont celles saisies par les forces de l'ordre : leur précision varie de quelques mètres à plusieurs
  dizaines de mètres.
- Depuis 2018, l'ONISR ne qualifie plus les blessés hospitalisés de « blessés graves » au sens de la norme européenne ;
  le libellé « grave » de ce jeu signifie seulement « au moins un blessé hospitalisé ».
- L'attribut « accident à proximité d'un aménagement cyclable », calculé dans l'analyse à partir de données
  OpenStreetMap (ODbL), n'est pas publié : il aurait imposé la licence ODbL à l'ensemble du jeu.
""", encoding="utf-8")
    return (f"{len(lignes)} accidents exportés dans docs/opendata/ (GeoJSON, CSV, Table Schema, Data Package, ISO 19139, "
            f"README), licence {LICENCE['title']}")
