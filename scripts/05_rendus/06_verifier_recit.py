"""Vérifie que chaque chiffre cité dans le récit (docs/recit/index.html) correspond aux données publiées.

Les valeurs attendues sont recalculées depuis docs/analyses/chiffres_cles.json, docs/tableau-de-bord/donnees.json et les couches
GeoJSON de docs/couches ; le script échoue (code 1) si l'une d'elles manque dans le texte. À relancer après toute mise à jour
des données (voir scripts/05_rendus/README.md).

Projet personnel – démonstration.
"""
from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import geopandas as gpd

RACINE = Path(__file__).resolve().parents[2]
DOCS = RACINE / "docs"


class Texte(HTMLParser):
    """Texte visible de la page (sans scripts ni styles)."""

    def __init__(self):
        super().__init__()
        self.morceaux: list[str] = []
        self._ignorer = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._ignorer += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._ignorer -= 1

    def handle_data(self, data):
        if not self._ignorer:
            self.morceaux.append(data)


def fr(v: float, dec: int = 0) -> str:
    """Nombre au format français, espace simple comme séparateur de milliers (le texte est normalisé de même)."""
    s = f"{v:,.{dec}f}".replace(",", " ").replace(".", ",")
    return s


def charger(chemin: Path):
    return json.loads(chemin.read_text(encoding="utf-8"))


def main() -> int:
    parseur = Texte()
    parseur.feed((DOCS / "recit" / "index.html").read_text(encoding="utf-8"))
    texte = re.sub(r"\s+", " ", " ".join(parseur.morceaux).replace(" ", " ").replace(" ", " "))

    cc = charger(DOCS / "analyses" / "chiffres_cles.json")
    tdb = charger(DOCS / "tableau-de-bord" / "donnees.json")
    q = {e["nom"]: e for e in tdb["entites"]}
    v = lambda section, cle: cc[section][cle]["valeur"]  # noqa: E731
    commune = gpd.read_file(DOCS / "couches" / "commune_montreuil.geojson").to_crs(2154)
    equipements = charger(DOCS / "couches" / "equipements_sportifs_libres.geojson")["features"]
    chainons = charger(DOCS / "couches" / "chainons_manquants.geojson")["features"]
    voirie = charger(DOCS / "couches" / "voirie_priorite_troncons_DONNEES_FICTIVES.geojson")["features"]
    tete = sorted(chainons, key=lambda f: -(f["properties"]["gain_par_metre"] or 0))
    sport = cc["sport"]
    spearman = sport["spearman_pauvrete_acces"]["valeur"]
    typo = cc["espaces_verts"]["typologie_quartiers"]["valeur"]

    attendus = [
        ("population", f"{fr(v('general', 'population_estimee'))} habitants"),
        ("surface de la commune (ha)", f"{fr(commune.area.sum() / 1e4)} hectares"),
        ("bâtiments d'habitation", f"{fr(v('general', 'batiments_habitation'))} bâtiments"),
        ("accès espaces verts 300 m", f"{fr(v('espaces_verts', 'part_acces_300m'), 1)} %"),
        ("accès espace vert 1 ha", f"{fr(v('espaces_verts', 'part_acces_1ha_300m'), 1)} % des habitants"),
        ("Villiers-Barbusse, quartier le moins bien servi", "Villiers-Barbusse, le quartier le moins bien servi"
         if min(tdb["entites"][1:], key=lambda e: e["espaces_verts"]["part_acces_300m"])["nom"] == "Villiers - Barbusse" else "§ÉCHEC§"),
        ("Villiers-Barbusse : part", f"{fr(q['Villiers - Barbusse']['espaces_verts']['part_acces_300m'], 1)} %"),
        ("chaleur nocturne", f"{fr(v('espaces_verts', 'part_chaleur_nuit'), 1)} %"),
        ("cumul des deux handicaps", f"{fr(v('espaces_verts', 'population_cumul'))} habitants cumulent"),
        ("Bobillot seul en carence cumulée", "Bobillot" if typo.get("Carence cumulée") == ["Bobillot"] else "§ÉCHEC§"),
        ("équipements en accès libre", f"{fr(len(equipements))} équipements"),
        ("équipements = chiffre clé", f"{fr(v('sport', 'equipements_acces_libre'))} équipements"),
        ("6-17 ans à 500 m", f"{fr(v('sport', 'part_6_17_acces_500m'), 1)} %"),
        ("quartier le mieux desservi", f"{fr(q[sport['quartier_desserte_max']['valeur']]['sport']['part_6_17_acces_500m'], 1)} % à Ramenas"),
        ("quartier le moins desservi", f"{fr(q[sport['quartier_desserte_min']['valeur']]['sport']['part_6_17_acces_500m'], 1)} % à Montreau"),
        ("nombre d'IRIS", f"{spearman['n']} IRIS"),
        ("rho de Spearman", f"ρ = +{fr(spearman['rho'], 2)}"),
        ("p-valeur", f"p = {fr(spearman['p'], 2)}"),
        ("km structurants", f"{fr(v('velo', 'km_structurant'), 1)} km"),
        ("réseaux disjoints", f"{fr(v('velo', 'nb_reseaux'))} réseaux"),
        ("plus grand réseau", f"{fr(v('velo', 'part_plus_grand_reseau'), 1)} %"),
        ("chaînons manquants", f"{fr(v('velo', 'chainons_manquants'))} chaînons"),
        ("longueur des chaînons", f"{fr(v('velo', 'chainons_longueur_m') / 1000, 1)} km au total"),
        ("coupures en carrefour", f"{fr(v('velo', 'coupures_carrefour'))} d'entre eux"),
        ("chaînon en tête : voie", tete[0]["properties"]["voie"].lower().replace("rue", "rue", 1)),
        ("chaînon en tête : longueur", f"coupure de {fr(tete[0]['properties']['longueur_chainon_m'])} m"),
        ("chaînon en tête : réseau raccordé", f"relierait {fr(tete[0]['properties']['km_raccordes'], 1)} km"),
        ("chaînon en tête : gain", f"soit {fr(tete[0]['properties']['gain_par_metre'])} m raccordés"),
        ("chaînon en tête : quartier", tete[0]["properties"]["quartier"].replace(" - ", " – ")),
        ("accidents", f"{fr(v('velo', 'accidents_mode_actif'))} accidents"),
        ("accidents avec piéton", f"{fr(v('velo', 'accidents_pieton'))} avec au moins un piéton"),
        ("accidents avec cycliste", f"{fr(v('velo', 'accidents_velo'))} avec au moins un cycliste"),
        ("tués ou hospitalisés", f"{fr(v('velo', 'tues_hospitalises'))} piétons et cyclistes tués ou hospitalisés"),
        ("zones d'accumulation", f"{fr(v('velo', 'zones_accumulation'))} zones"),
        ("zone la plus chargée", f"rue de Paris, en compte {re.search(r'(\d+) accidents', cc['velo']['zone_max']['libelle']).group(1)}"),
        ("tronçons de voie (géométries réelles)", f"{fr(len(voirie))} tronçons"),
        ("tronçons P1 (fictif)", f"{fr(v('voirie', 'p1_troncons'))} tronçons en priorité 1"),
        ("linéaire P1 (fictif)", f"soit {fr(v('voirie', 'p1_km'), 1)} km"),
        ("mention des données fictives", "DONNÉES FICTIVES – démonstration"),
        ("mention du projet", "Projet personnel – démonstration"),
    ]
    # Types d'équipements cités : ils doivent exister dans la couche
    types = {f["properties"]["type"] for f in equipements}
    for libelle, motif in [("city-stades", "City-stades"), ("basket", "basket"), ("football", "football"), ("fitness", "fitness"), ("skatepark", "Skatepark")]:
        attendus.append((f"type d'équipement « {libelle} » présent dans la couche", libelle if any(motif.lower() in t.lower() for t in types) else "§ÉCHEC§"))

    echecs = 0
    for nom, motif in attendus:
        ok = motif.lower() in texte.lower()
        echecs += not ok
        print(f"[{'OK ' if ok else 'ÉCHEC'}] {nom} : « {motif} »")
    print(f"\n{len(attendus) - echecs}/{len(attendus)} chiffres du récit conformes aux données.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
