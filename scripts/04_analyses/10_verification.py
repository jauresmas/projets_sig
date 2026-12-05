"""Vérification indépendante des analyses de la Phase 4 : les chiffres sont recalculés en Python, sans réutiliser le SQL.

Principe : on relit les données d'entrée dans la base, on refait chaque calcul clé avec d'autres outils
(pandas, GeoPandas / Shapely, NetworkX, SciPy) et on compare aux tables ana_*, au fichier chiffres_cles.json et aux
fichiers open data. Toute différence au-delà de la tolérance fait échouer l'étape (statut ERREUR dans le journal).
Résultat détaillé : docs/analyses/verification.json.

Contrôles :
  population      somme des bâtiments = population INSEE des IRIS de Montreuil (et par IRIS)
  voirie          linéaire recalculé sur les géométries ; enjeu, score et classe de priorité recalculés ligne à ligne ;
                  nombre d'accidents à 20 m recompté par jointure spatiale ; mention fictive sur toutes les lignes
  vélo            réseaux continus recomptés par union de tampons de 0,5 m (équivalent DBSCAN 1 m) ; écart des chaînons
                  manquants recalculé entre les deux réseaux ; longueur des chaînons sans double compte (union des
                  tracés) ; accidents recomptés depuis mobilite.accident
  vélo, candidats accidents à 20 m, habitants à 300 m et contact QPV recomptés par jointure spatiale ; longueur des
                  chaînons regroupés recalculée par union ; notes centiles, score, quatre rangs et stabilité recalculés
  réseau piéton   distances à pied recalculées avec NetworkX (Dijkstra) sur un échantillon de 400 bâtiments, pour les
                  espaces verts (cas 3) et les équipements sportifs (cas 4)
  indicateurs     parts d'habitants desservis et corrélation de Spearman recalculées et comparées à chiffres_cles.json
  open data       GeoJSON (RFC 7946), CSV validé contre schema.json, tailles et empreintes du datapackage, fiche ISO
  fictif          toute table *_fictif porte la mention sur chaque ligne ; chiffres clés fictifs étiquetés
Projet personnel – démonstration.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
from lxml import etree
from scipy.stats import spearmanr
from shapely.geometry import Point
from shapely.ops import nearest_points

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "scripts" / "02_etl"))
import metadonnees  # noqa: E402

SORTIE = RACINE / "docs" / "analyses" / "verification.json"
OPENDATA = RACINE / "docs" / "opendata"
MENTION = "DONNÉES FICTIVES – démonstration"
GRAINE = 93048
EV_CATEGORIES = ("11", "12", "14", "21", "22", "44")
SPORT_TYPES = ("1701", "2901", "2905", "2802", "2128", "804", "2603", "1301", "1101")


class Verif:
    def __init__(self):
        self.resultats = []

    def __call__(self, cas, nom, attendu, obtenu, tolerance=0.0, detail=""):
        if isinstance(attendu, (int, float)) and isinstance(obtenu, (int, float)):
            ok = abs(float(attendu) - float(obtenu)) <= tolerance
        else:
            ok = attendu == obtenu
        self.resultats.append({"cas": cas, "controle": nom, "attendu": attendu, "obtenu": obtenu,
                               "tolerance": tolerance, "ok": bool(ok), "detail": detail})
        print(f"      {'OK ' if ok else 'ÉCHEC'} {cas} – {nom} : attendu {attendu}, obtenu {obtenu}" + (f" ({detail})" if detail else ""))


def df(cx, requete, *params) -> pd.DataFrame:
    cur = cx.execute(requete, params)
    return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])


def gdf(cx, requete, *params) -> gpd.GeoDataFrame:
    d = df(cx, requete, *params)
    geom = gpd.GeoSeries.from_wkb(d.pop("geom").map(bytes), crs=2154)
    return gpd.GeoDataFrame(d, geometry=geom, crs=2154)


# ----------------------------------------------------------------------------- réseau piéton (NetworkX)
class ReseauPieton:
    def __init__(self, cx):
        self.arcs = gdf(cx, "SELECT id, noeud_debut, noeud_fin, longueur_m::float AS l, ST_AsBinary(geom) AS geom "
                            "FROM mobilite.reseau_pieton_arc").set_index("id", drop=False)
        g = nx.Graph()
        for a in self.arcs.itertuples():
            u, v = int(a.noeud_debut), int(a.noeud_fin)
            if not g.has_edge(u, v) or g[u][v]["w"] > a.l:
                g.add_edge(u, v, w=a.l)
        self.g = g

    def accroche(self, points: gpd.GeoSeries) -> pd.DataFrame:
        """Arc le plus proche de chaque point, position relative sur l'arc et distance perpendiculaire."""
        idx_pt, idx_arc = self.arcs.sindex.nearest(points, return_all=False)
        lignes = []
        for i, j in zip(idx_pt, idx_arc):
            a = self.arcs.iloc[j]
            p = points.iloc[i]
            lignes.append({"i": i, "arc": int(a.id), "u": int(a.noeud_debut), "v": int(a.noeud_fin), "l": a.l,
                           "f": a.geometry.project(p, normalized=True), "d": a.geometry.distance(p)})
        return pd.DataFrame(lignes).set_index("i").sort_index()

    def distances(self, acces: pd.DataFrame, coupure: float) -> dict:
        """Dijkstra depuis un nœud virtuel relié aux extrémités des arcs d'accès (colonnes arc, u, v, l, ecart, f_min, f_max)."""
        g = self.g.copy()
        for r in acces.itertuples():
            for n, w in ((r.u, r.ecart + r.f_min * r.l), (r.v, r.ecart + (1 - r.f_max) * r.l)):
                if not g.has_edge("S", n) or g["S"][n]["w"] > w:
                    g.add_edge("S", n, w=w)
        return nx.single_source_dijkstra_path_length(g, "S", cutoff=coupure, weight="w")

    @staticmethod
    def distance_batiment(b, dist: dict, acces_par_arc: dict) -> float | None:
        cand = []
        if b.u in dist:
            cand.append(dist[b.u] + b.f * b.l)
        if b.v in dist:
            cand.append(dist[b.v] + (1 - b.f) * b.l)
        for c in acces_par_arc.get(b.arc, []):
            cand.append(c.ecart + max(0.0, c.f_min - b.f, b.f - c.f_max) * b.l)
        return b.d + min(cand) if cand else None


def comparer_distances(verif, cas, reseau, batiments, colonne, acces, coupure):
    dist = reseau.distances(acces, coupure)
    par_arc = {}
    for r in acces.itertuples():
        par_arc.setdefault(r.arc, []).append(r)
    acc = reseau.accroche(batiments.geometry)
    ecarts, nuls = [], 0
    for i, b in acc.iterrows():
        d = reseau.distance_batiment(b, dist, par_arc)
        ref = batiments.iloc[i][colonne]
        if d is None or d > coupure:
            nuls += int(pd.isna(ref))
            ecarts.append(0.0 if pd.isna(ref) else np.inf)
        else:
            ecarts.append(abs(d - float(ref)) if not pd.isna(ref) else np.inf)
    ecarts = np.array(ecarts)
    part = round(100 * float(np.mean(ecarts <= 1.0)), 1)
    verif(cas, f"distances à pied recalculées (NetworkX) sur {len(batiments)} bâtiments, part à 1 m près", 100.0, part, 1.0,
          f"écart médian {np.median(ecarts[np.isfinite(ecarts)]):.2f} m, max {np.max(ecarts[np.isfinite(ecarts)]):.2f} m, "
          f"{int(np.sum(~np.isfinite(ecarts)))} désaccord(s) sur l'atteignabilité")


# ----------------------------------------------------------------------------- contrôles
def verifier_population(cx, verif, chiffres):
    pop_iris = df(cx, "SELECT p.code_iris, p.population::float AS pop FROM socio.population_iris p "
                      "JOIN ref.iris i USING (code_iris) WHERE i.code_insee = '93048'")
    bat = df(cx, "SELECT code_iris, population::float AS pop FROM socio.ana_population_batiment")
    verif("population", "population totale répartie = population INSEE des 41 IRIS", round(pop_iris["pop"].sum()),
          round(bat["pop"].sum()), 1)
    m = pop_iris.merge(bat.groupby("code_iris", as_index=False)["pop"].sum(), on="code_iris", how="left", suffixes=("", "_bat")).fillna(0)
    verif("population", "écart maximal par IRIS (habitants, arrondi de stockage au centième)", 0.0,
          round(float((m["pop"] - m["pop_bat"]).abs().max()), 3), 0.5)
    verif("population", "chiffre clé population_estimee", round(bat["pop"].sum()), chiffres["general"]["population_estimee"]["valeur"], 1)


def verifier_voirie(cx, verif, chiffres):
    tv = gdf(cx, "SELECT n_sq_tv, ST_AsBinary(geom) AS geom FROM voirie.troncon_voie")
    lin = df(cx, "SELECT sum(longueur_km)::float AS km FROM voirie.ana_lineaire_voirie")["km"][0]
    verif("voirie", "linéaire total recalculé sur les géométries (km)", round(tv.length.sum() / 1000, 2), round(lin, 2), 0.1)
    verif("voirie", "chiffre clé lineaire_total_km", round(lin, 1), chiffres["voirie"]["lineaire_total_km"]["valeur"], 0.05)

    p = gdf(cx, """SELECT n_sq_tv, hierarchie_voie, domanialite, etat_chaussee_fictif::int AS etat, nb_ecoles_100m, desserte_tc,
                   amenagement_cyclable, nb_accidents_20m, enjeu::float, score, priorite, statut_intervention, donnee_fictive, mention,
                   longueur_m::float, ST_AsBinary(geom) AS geom FROM voirie.ana_priorite_troncon_fictif""")
    enjeu = (0.35 * np.where(p.hierarchie_voie == "VSS", 1, 0.5) + 0.20 * (p.nb_ecoles_100m > 0) + 0.15 * p.desserte_tc
             + 0.15 * p.amenagement_cyclable + 0.15 * np.minimum(p.nb_accidents_20m / 3.0, 1)).round(3)
    verif("voirie (fictif)", "enjeu recalculé, lignes différentes", 0, int((enjeu - p.enjeu).abs().gt(0.0005).sum()))
    score = np.floor(100 * (0.6 * (p.etat - 1) / 4 + 0.4 * p.enjeu) + 0.5).astype(int)
    verif("voirie (fictif)", "score recalculé, lignes différentes", 0, int((score != p.score).sum()))
    prio = np.select(
        [p.domanialite.isin(["Départementale", "Autoroute"]), p.statut_intervention.notna(),
         (p.etat >= 4) & (p.enjeu >= 0.5), (p.etat >= 4) | ((p.etat == 3) & (p.enjeu >= 0.5)), p.etat == 3],
        ["Gestion départementale ou nationale", "Déjà programmé ou en chantier", "P1 – urgente", "P2 – à programmer",
         "P3 – à surveiller"], "Sans besoin")
    verif("voirie (fictif)", "classe de priorité recalculée, lignes différentes", 0, int((prio != p.priorite).sum()))
    acc = gdf(cx, "SELECT num_acc, ST_AsBinary(geom) AS geom FROM mobilite.accident")
    j = gpd.sjoin(p[["n_sq_tv", "geometry"]], acc, predicate="dwithin", distance=20)
    n20 = j.groupby("n_sq_tv").size().reindex(p.n_sq_tv, fill_value=0).to_numpy()
    verif("voirie (fictif)", "accidents à 20 m recomptés (jointure spatiale), lignes différentes", 0, int((n20 != p.nb_accidents_20m.to_numpy()).sum()))
    verif("voirie (fictif)", "lignes sans la mention DONNÉES FICTIVES", 0, int(((p.mention != MENTION) | ~p.donnee_fictive).sum()))
    p1 = p[p.priorite == "P1 – urgente"]
    verif("voirie (fictif)", "chiffre clé p1_km", round(p1.longueur_m.sum() / 1000, 1), chiffres["voirie"]["p1_km"]["valeur"], 0.05)


def verifier_velo(cx, verif, chiffres):
    c = gdf(cx, "SELECT composante, longueur_m::float, longueur_composante_km::float AS km_comp, ST_AsBinary(geom) AS geom "
                "FROM mobilite.ana_continuite_cyclable")
    union = gpd.GeoSeries(c.buffer(0.5).union_all(), crs=2154).explode(index_parts=False).reset_index(drop=True)
    verif("vélo", "réseaux continus recomptés (union de tampons de 0,5 m)", int(c.composante.nunique()), len(union))
    j = gpd.sjoin(c, gpd.GeoDataFrame(geometry=union, crs=2154), predicate="within")
    km_max = j.groupby("index_right")["geometry"].apply(lambda g: g.length.sum()).max() / 1000
    verif("vélo", "longueur du plus grand réseau recalculée (km)", round(km_max, 2), round(c.km_comp.max(), 2), 0.02)
    verif("vélo", "chiffre clé km_structurant", round(c.length.sum() / 1000, 1), chiffres["velo"]["km_structurant"]["valeur"], 0.05)
    ch = df(cx, "SELECT comp_a, comp_b, ecart_m::float FROM mobilite.ana_discontinuite_cyclable")
    geo = {k: g.union_all() for k, g in c.groupby("composante").geometry}
    ecarts = np.array([geo[r.comp_a].distance(geo[r.comp_b]) - r.ecart_m for r in ch.itertuples()])
    verif("vélo", "écart des chaînons manquants recalculé, écart maximal (m)", 0.0, round(float(np.abs(ecarts).max()), 2), 0.5)
    tr = gdf(cx, "SELECT ST_AsBinary(geom) AS geom FROM mobilite.ana_discontinuite_cyclable")
    verif("vélo", "chiffre clé chainons_longueur_m (union des tracés, sans double compte)", round(tr.union_all().length),
          chiffres["velo"]["chainons_longueur_m"]["valeur"], 1)

    commune = gdf(cx, "SELECT ST_AsBinary(geom) AS geom FROM ref.commune WHERE code_insee = '93048'")
    a = gdf(cx, "SELECT num_acc, pieton_implique, velo_implique, ST_AsBinary(geom) AS geom FROM mobilite.accident")
    a = a[a.within(commune.geometry.iloc[0])]
    a = a[a.pieton_implique | a.velo_implique]
    ana = df(cx, "SELECT count(*) AS n, count(*) FILTER (WHERE mode_actif <> 'Cycliste') AS p, "
                 "count(*) FILTER (WHERE mode_actif <> 'Piéton') AS v FROM mobilite.ana_accident_mode_actif").iloc[0]
    verif("vélo", "accidents piéton ou vélo recomptés dans la commune", len(a), int(ana.n))
    verif("vélo", "dont avec piéton", int(a.pieton_implique.sum()), int(ana.p))
    verif("vélo", "dont avec vélo", int(a.velo_implique.sum()), int(ana.v))
    verif("vélo", "chiffre clé accidents_mode_actif", len(a), chiffres["velo"]["accidents_mode_actif"]["valeur"])


def verifier_velo_candidats(cx, verif, chiffres):
    c = gdf(cx, """SELECT id, famille, rang, longueur_m::float, nb_chainons, reseau_km::float, accidents_velo, habitants_300m,
                   poles_300m, qpv, proche_vif, score, rang_poids_egaux, rang_securite, rang_sans_accidents, stable, id_source,
                   ST_AsBinary(geom) AS geom FROM mobilite.ana_velo_candidat""")
    # critères recomptés par jointure spatiale, depuis les tables d'entrée
    commune = gdf(cx, "SELECT ST_AsBinary(geom) AS geom FROM ref.commune WHERE code_insee = '93048'").geometry.iloc[0]
    a = gdf(cx, "SELECT num_acc, ST_AsBinary(geom) AS geom FROM mobilite.accident WHERE velo_implique")
    a = a[a.within(commune)]
    n20 = gpd.sjoin(c[["id", "geometry"]], a, predicate="dwithin", distance=20).groupby("id").size()
    verif("vélo (candidats)", "accidents vélo à 20 m recomptés, lignes différentes", 0,
          int((n20.reindex(c.id, fill_value=0).to_numpy() != c.accidents_velo.to_numpy()).sum()))
    b = gdf(cx, "SELECT population::float AS pop, ST_AsBinary(geom) AS geom FROM socio.ana_population_batiment")
    h = gpd.sjoin(c[["id", "geometry"]], b, predicate="dwithin", distance=300).groupby("id")["pop"].sum()
    verif("vélo (candidats)", "habitants à 300 m recomptés, écart maximal (habitants)", 0.0,
          round(float((h.reindex(c.id, fill_value=0).round().to_numpy() - c.habitants_300m.to_numpy()).__abs__().max()), 1), 1.0)
    q = gdf(cx, "SELECT code_qp, ST_AsBinary(geom) AS geom FROM ref.qpv")
    en_qpv = c.id.isin(gpd.sjoin(c[["id", "geometry"]], q, predicate="intersects").id)
    verif("vélo (candidats)", "contact avec un QPV recalculé, lignes différentes", 0, int((en_qpv != c.qpv).sum()))
    ch = c[c.famille == "Chaînon manquant"]
    d = gdf(cx, "SELECT id, ST_AsBinary(geom) AS geom FROM mobilite.ana_discontinuite_cyclable")
    union = {r.id: d[d.id.isin([int(x) for x in r.id_source.split(":")[1].split(",")])].union_all().length for r in ch.itertuples()}
    verif("vélo (candidats)", "longueur des chaînons regroupés (union sans double compte), écart maximal (m)", 0.0,
          round(max(abs(union[r.id] - r.longueur_m) for r in ch.itertuples()), 1), 0.5)
    # notes et rangs recalculés ligne à ligne
    def centile(s):
        return (s.rank(method="min") - 1) / (len(s) - 1)
    g = c.groupby("famille")
    n = {k: g[col].transform(centile) for k, col in
         [("c", "reseau_km"), ("s", "accidents_velo"), ("h", "habitants_300m"), ("p", "poles_300m")]}
    bonus = 5 * c.qpv.astype(int) + 5 * c.proche_vif.astype(int)
    jeux = {"rang": (30, 25, 20, 15), "rang_securite": (20, 40, 20, 10), "rang_sans_accidents": (40, 0, 30, 20)}
    notes = {k: w[0] * n["c"] + w[1] * n["s"] + w[2] * n["h"] + w[3] * n["p"] + bonus for k, w in jeux.items()}
    notes["rang_poids_egaux"] = 100 * (n["c"] + n["s"] + n["h"] + n["p"] + c.qpv.astype(int) + c.proche_vif.astype(int)) / 6
    verif("vélo (candidats)", "score recalculé, lignes différentes", 0, int((np.floor(notes["rang"] + 0.5).astype(int) != c.score).sum()))
    for col, note in notes.items():
        t = c.assign(_n=note).sort_values(["famille", "_n", "longueur_m", "id_source"], ascending=[True, False, True, True])
        rang = t.groupby("famille").cumcount() + 1
        verif("vélo (candidats)", f"{col} recalculé, lignes différentes", 0, int((rang.sort_index() != c[col]).sum()))
    stable = c[["rang", "rang_poids_egaux", "rang_securite", "rang_sans_accidents"]].max(axis=1) <= 10
    verif("vélo (candidats)", "indicateur stable recalculé, lignes différentes", 0, int((stable != c.stable).sum()))
    verif("vélo (candidats)", "chiffre clé candidats_chainons", len(ch), chiffres["velo"]["candidats_chainons"]["valeur"])
    verif("vélo (candidats)", "chiffre clé candidats_axes", int((c.famille == "Axe sans aménagement").sum()),
          chiffres["velo"]["candidats_axes"]["valeur"])


def verifier_espaces_verts(cx, verif, chiffres, reseau):
    ev = gdf(cx, f"""SELECT v.id_bev, v.surface_ha::float, ST_AsBinary(v.geom) AS geom FROM espaces_verts.espace_vert v
                     JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(e.geom, v.geom)
                     WHERE v.statut_ouverture = '1' AND v.categorie IN {EV_CATEGORIES} AND NOT coalesce(v.entree_payante, false)""")
    lignes = []
    for e in ev.itertuples():
        zone = e.geometry.buffer(15)
        cand = reseau.arcs.iloc[reseau.arcs.sindex.query(zone, predicate="intersects")]
        for a in cand.itertuples():
            inter = a.geometry.intersection(zone)
            fr = [a.geometry.project(Point(xy), normalized=True) for part in getattr(inter, "geoms", [inter]) for xy in part.coords]
            if fr:
                lignes.append({"arc": a.id, "u": a.noeud_debut, "v": a.noeud_fin, "l": a.l, "ecart": 0.0, "f_min": min(fr), "f_max": max(fr)})
        if cand.empty:  # repli : arc le plus proche, écart ajouté
            a = reseau.arcs.iloc[reseau.arcs.sindex.nearest(e.geometry, return_all=False)[1][0]]
            f = a.geometry.project(nearest_points(a.geometry, e.geometry)[0], normalized=True)
            lignes.append({"arc": a.id, "u": a.noeud_debut, "v": a.noeud_fin, "l": a.l, "ecart": a.geometry.distance(e.geometry),
                           "f_min": f, "f_max": f})
    acces = pd.DataFrame(lignes)
    b = gdf(cx, "SELECT cleabs, dist_ev_m, population::float, acces_300m, ST_AsBinary(geom) AS geom FROM espaces_verts.ana_acces_ev_batiment")
    echantillon = b.sample(400, random_state=GRAINE).reset_index(drop=True)
    comparer_distances(verif, "espaces verts", reseau, echantillon, "dist_ev_m", acces, 1200)
    part = round(100 * b.loc[b.acces_300m, "population"].sum() / b.population.sum(), 1)
    verif("espaces verts", "chiffre clé part_acces_300m", part, chiffres["espaces_verts"]["part_acces_300m"]["valeur"], 0.05)


def verifier_sport(cx, verif, chiffres, reseau):
    eq = gdf(cx, f"""SELECT s.equip_numero, ST_AsBinary(s.geom) AS geom FROM equipements.equipement_sportif s
                     JOIN ref.emprise e ON e.code = 'montreuil_500m' AND ST_Intersects(e.geom, s.geom)
                     WHERE s.acces_libre AND s.type_equipement IN {SPORT_TYPES}""")
    verif("sport", "équipements retenus", len(eq), chiffres["sport"]["equipements_acces_libre"]["valeur"])
    acc = reseau.accroche(eq.geometry)
    acces = pd.DataFrame({"arc": acc.arc, "u": acc.u, "v": acc.v, "l": acc.l, "ecart": acc.d, "f_min": acc.f, "f_max": acc.f})
    b = gdf(cx, "SELECT cleabs, code_iris, dist_sport_m, pop_6_17::float, acces_500m, taux_pauvrete_carreau::float, "
                "ST_AsBinary(geom) AS geom FROM equipements.ana_acces_sport_batiment")
    echantillon = b.sample(400, random_state=GRAINE).reset_index(drop=True)
    comparer_distances(verif, "sport", reseau, echantillon, "dist_sport_m", acces, 2000)
    part = round(100 * b.loc[b.acces_500m, "pop_6_17"].sum() / b.pop_6_17.sum(), 1)
    verif("sport", "chiffre clé part_6_17_acces_500m", part, chiffres["sport"]["part_6_17_acces_500m"]["valeur"], 0.05)

    b["jeunes_acces"] = np.where(b.acces_500m, b.pop_6_17, 0)
    b["pond"] = b.taux_pauvrete_carreau.notna() * 1.0
    pop = df(cx, "SELECT cleabs, population::float FROM socio.ana_population_batiment")
    b = b.merge(pop, on="cleabs")
    g = b.groupby("code_iris").apply(lambda x: pd.Series({
        "acces": 100 * x.jeunes_acces.sum() / x.pop_6_17.sum(),
        "pauvrete": (x.population * x.taux_pauvrete_carreau).sum() / x.loc[x.taux_pauvrete_carreau.notna(), "population"].sum()}),
        include_groups=False)
    iris = df(cx, "SELECT code_iris, part_6_17_acces_500m::float AS a, taux_pauvrete::float AS p FROM equipements.ana_sport_iris").set_index("code_iris")
    g = g.join(iris)
    verif("sport", "part des 6-17 ans desservis par IRIS, écart maximal (points)", 0.0, round(float((g.acces - g.a).abs().max()), 3), 0.051)
    verif("sport", "taux de pauvreté par IRIS, écart maximal (points)", 0.0, round(float((g.pauvrete - g.p).abs().max()), 3), 0.051)
    rangs = lambda s: s.rank(method="average")  # noqa: E731
    rho_numpy = float(np.corrcoef(rangs(g.pauvrete), rangs(g.acces))[0, 1])
    rho, pval = spearmanr(g.pauvrete, g.acces)
    verif("sport", "ρ de Spearman pauvreté × desserte (rangs NumPy vs SciPy)", round(rho_numpy, 3), round(float(rho), 3), 0.001)
    verif("sport", "chiffre clé spearman_pauvrete_acces", round(rho_numpy, 3), chiffres["sport"]["spearman_pauvrete_acces"]["valeur"]["rho"], 0.002,
          f"p = {pval:.4f}, n = {len(g)}")


def valider_csv(chemin: Path, schema: dict) -> list[str]:
    erreurs, vus = [], set()
    with chemin.open(encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f)
        if lecteur.fieldnames != [c["name"] for c in schema["fields"]]:
            return [f"en-tête différent du schéma : {lecteur.fieldnames}"]
        for n, ligne in enumerate(lecteur, start=2):
            for c in schema["fields"]:
                v, k = ligne[c["name"]], c.get("constraints", {})
                if v in schema["missingValues"]:
                    if k.get("required"):
                        erreurs.append(f"ligne {n} : {c['name']} obligatoire")
                    continue
                try:
                    val = {"integer": int, "number": float, "date": lambda s: datetime.strptime(s, c.get("format", "%Y-%m-%d")),
                           "string": str}[c["type"]](v)
                except ValueError:
                    erreurs.append(f"ligne {n} : {c['name']} n'est pas de type {c['type']} ({v})")
                    continue
                if "enum" in k and v not in k["enum"]:
                    erreurs.append(f"ligne {n} : {c['name']} hors liste ({v})")
                if "pattern" in k and not re.fullmatch(k["pattern"], v):
                    erreurs.append(f"ligne {n} : {c['name']} ne respecte pas le motif ({v})")
                if "minimum" in k and val < k["minimum"] or "maximum" in k and val > k["maximum"]:
                    erreurs.append(f"ligne {n} : {c['name']} hors bornes ({v})")
            cle = ligne[schema["primaryKey"]]
            if cle in vus:
                erreurs.append(f"ligne {n} : clé {cle} en double")
            vus.add(cle)
    return erreurs


def verifier_opendata(cx, verif):
    paquet = json.loads((OPENDATA / "datapackage.json").read_text(encoding="utf-8"))
    for r in paquet["resources"]:
        f = OPENDATA / r["path"]
        verif("open data", f"{r['path']} : taille et empreinte SHA-256 du datapackage",
              (r["bytes"], r["hash"]), (f.stat().st_size, "sha256:" + hashlib.sha256(f.read_bytes()).hexdigest()))
    n_vue = df(cx, "SELECT count(*) AS n FROM opendata.v_accident_pieton_cycliste")["n"][0]
    fichier_geojson = next(OPENDATA / r["path"] for r in paquet["resources"] if r["format"] == "geojson")
    gj = json.loads(fichier_geojson.read_text(encoding="utf-8"))
    verif("open data", "GeoJSON : FeatureCollection sans membre crs (RFC 7946)", (True, False), (gj["type"] == "FeatureCollection", "crs" in gj))
    verif("open data", "GeoJSON : nombre d'entités = vue de publication", int(n_vue), len(gj["features"]))
    verif("open data", "GeoJSON : identifiants uniques", len(gj["features"]), len({f["id"] for f in gj["features"]}))
    pts = gpd.GeoSeries([Point(f["geometry"]["coordinates"]) for f in gj["features"]], crs=4326).to_crs(2154)
    commune = gdf(cx, "SELECT ST_AsBinary(geom) AS geom FROM ref.commune WHERE code_insee = '93048'").geometry.iloc[0]
    verif("open data", "GeoJSON : points dans la commune (WGS84 → Lambert-93, 1 m de tolérance)", len(pts), int(pts.within(commune.buffer(1)).sum()))
    decimales = max(len(str(c).split(".")[1]) if "." in str(c) else 0 for f in gj["features"] for c in f["geometry"]["coordinates"])
    verif("open data", "GeoJSON : 6 décimales au plus", True, decimales <= 6, detail=f"{decimales} décimales")
    schema = json.loads((OPENDATA / "schema.json").read_text(encoding="utf-8"))
    fichier_csv = next(OPENDATA / r["path"] for r in paquet["resources"] if r["format"] == "csv")
    erreurs = valider_csv(fichier_csv, schema)
    verif("open data", "CSV conforme à schema.json (erreurs)", 0, len(erreurs), detail="; ".join(erreurs[:3]))
    with fichier_csv.open(encoding="utf-8") as f:
        n_csv = sum(1 for _ in f) - 1
    verif("open data", "CSV : nombre de lignes = vue de publication", int(n_vue), n_csv)
    verif("open data", "aucun attribut sous ODbL publié", False, "cycliste_sur_amenagement" in fichier_csv.read_text(encoding="utf-8").splitlines()[0])
    fiche = etree.parse(str(OPENDATA / "accidents_pietons_cyclistes_montreuil.xml"))
    verif("open data", "fiche ISO 19139 : éléments obligatoires INSPIRE manquants", [], metadonnees.verifier_fiche(fiche))
    licences = fiche.getroot().xpath("//gmd:resourceConstraints/*[gmd:useConstraints]/gmd:otherConstraints/gmx:Anchor/@xlink:href",
                                     namespaces=metadonnees.NS)
    verif("open data", "fiche ISO 19139 : licence déclarée", ["https://www.etalab.gouv.fr/licence-ouverte-open-licence/"], list(licences))


def verifier_fictif(cx, verif, chiffres):
    tables = df(cx, """SELECT c.table_schema || '.' || c.table_name AS t FROM information_schema.columns c
                       JOIN information_schema.tables t USING (table_schema, table_name)
                       WHERE c.table_name LIKE '%%fictif%%' AND c.column_name = 'mention' AND t.table_type = 'BASE TABLE'""")["t"]
    sans = 0
    for t in tables:
        sans += df(cx, f"SELECT count(*) AS n FROM {t} WHERE mention IS DISTINCT FROM %s OR NOT donnee_fictive", MENTION)["n"][0]
    verif("fictif", f"lignes sans mention dans les {len(tables)} tables *_fictif", 0, int(sans))
    mal = [f"{s}.{k}" for s, bloc in chiffres.items() if isinstance(bloc, dict) for k, v in bloc.items()
           if isinstance(v, dict) and "valeur" in v and (("FICTIVES" in v.get("source", "")) != bool(v.get("fictif")))]
    verif("fictif", "chiffres clés : étiquette fictive cohérente avec la source", [], mal)


def executer(cx) -> str:
    chiffres = json.loads((RACINE / "docs" / "analyses" / "chiffres_cles.json").read_text(encoding="utf-8"))
    verif = Verif()
    verifier_population(cx, verif, chiffres)
    verifier_voirie(cx, verif, chiffres)
    verifier_velo(cx, verif, chiffres)
    verifier_velo_candidats(cx, verif, chiffres)
    reseau = ReseauPieton(cx)
    verifier_espaces_verts(cx, verif, chiffres, reseau)
    verifier_sport(cx, verif, chiffres, reseau)
    verifier_opendata(cx, verif)
    verifier_fictif(cx, verif, chiffres)
    ok = sum(r["ok"] for r in verif.resultats)
    SORTIE.write_text(json.dumps({"titre": "Vérification indépendante des analyses (Phase 4)",
                                  "mention": "Projet personnel – démonstration", "date": datetime.now().isoformat(timespec="seconds"),
                                  "reussis": ok, "total": len(verif.resultats), "controles": verif.resultats},
                                 ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    echecs = [f"{r['cas']} – {r['controle']}" for r in verif.resultats if not r["ok"]]
    if echecs:
        raise RuntimeError(f"{len(echecs)} vérification(s) en échec : {' | '.join(echecs)}")
    return f"{ok}/{len(verif.resultats)} vérifications indépendantes réussies (docs/analyses/verification.json)"
