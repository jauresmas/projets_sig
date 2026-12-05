"""Rassemble les chiffres clés des cas d'usage dans docs/analyses/chiffres_cles.json (lu par les rendus de la Phase 5).

Chaque chiffre est lu dans les tables ana_* (aucun calcul nouveau, sauf la corrélation de Spearman du cas 4) et porte :
sa valeur, son unité, sa source, et l'indicateur « fictif » quand il dépend de données simulées. Le fichier est
recalculé à chaque exécution ; 10_verification.py recompute indépendamment les principaux chiffres et compare.
Projet personnel – démonstration.
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from scipy.stats import spearmanr

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "docs" / "analyses" / "chiffres_cles.json"
MENTION_FICTIF = "DONNÉES FICTIVES – démonstration"


def _v(x):
    if isinstance(x, Decimal):
        return int(x) if x == x.to_integral_value() else float(x)
    if isinstance(x, date):
        return x.isoformat()
    return x


def _un(cx, requete, *params):
    return [_v(v) for v in cx.execute(requete, params).fetchone()]


def _lignes(cx, requete, *params):
    cur = cx.execute(requete, params)
    noms = [d.name for d in cur.description]
    return [{n: _v(v) for n, v in zip(noms, r)} for r in cur.fetchall()]


def chiffre(valeur, unite, libelle, source, fictif=False):
    d = {"valeur": valeur, "unite": unite, "libelle": libelle, "source": source}
    if fictif:
        d["fictif"] = True
        d["mention"] = MENTION_FICTIF
    return d


def executer(cx) -> str:
    pop, nb_bat = _un(cx, "SELECT round(sum(population)), count(*) FROM socio.ana_population_batiment")
    general = {
        "population_estimee": chiffre(pop, "habitants", "Population de Montreuil répartie sur les bâtiments d'habitation",
                                      "INSEE RP 2023 (IRIS), IGN BD TOPO"),
        "batiments_habitation": chiffre(nb_bat, "bâtiments", "Bâtiments d'habitation retenus", "IGN BD TOPO"),
    }

    # cas 1 – voirie
    lin_total, lin_dep = _un(cx, "SELECT round(sum(longueur_km), 1), round(sum(longueur_km) FILTER (WHERE domanialite = 'Départementale'), 1) "
                                 "FROM voirie.ana_lineaire_voirie")
    prio = {r["priorite"]: r for r in _lignes(cx, "SELECT priorite, count(*) AS troncons, round(sum(longueur_m) / 1000, 1) AS km "
                                                  "FROM voirie.ana_priorite_troncon_fictif GROUP BY 1")}
    q1 = _lignes(cx, "SELECT quartier, p1_km, p1_pct_lineaire_communal FROM voirie.ana_priorite_quartier_fictif "
                     "ORDER BY p1_pct_lineaire_communal DESC LIMIT 1")[0]
    t1 = _lignes(cx, "SELECT nom_voie, score FROM voirie.ana_priorite_troncon_fictif WHERE priorite = 'P1 – urgente' "
                     "ORDER BY score DESC, longueur_m DESC LIMIT 1")[0]
    cout = _un(cx, "SELECT round(sum(cout_estime_eur) / 1e6, 2) FROM voirie.intervention_fictif WHERE statut = 'PROGRAMMEE'")[0]
    src_v = "Ville de Montreuil (tronçons de voie), IGN BD TOPO"
    src_f = MENTION_FICTIF + " – état et interventions simulés (scripts/04_analyses/02_simulation_voirie_fictif.py)"
    voirie = {
        "lineaire_total_km": chiffre(lin_total, "km", "Linéaire de voirie référencé", src_v),
        "lineaire_departemental_km": chiffre(lin_dep, "km", "Dont voirie départementale", src_v),
        **{f"{cle}_km": chiffre(prio[p]["km"], "km", f"Linéaire classé « {p} »", src_f, True)
           for cle, p in [("p1", "P1 – urgente"), ("p2", "P2 – à programmer"), ("p3", "P3 – à surveiller")]},
        "p1_troncons": chiffre(prio["P1 – urgente"]["troncons"], "tronçons", "Tronçons en priorité P1", src_f, True),
        "quartier_p1_max": chiffre(q1["quartier"], None, f"Quartier où la part de linéaire en P1 est la plus forte ({q1['p1_pct_lineaire_communal']} %)", src_f, True),
        "troncon_p1_max": chiffre(t1["nom_voie"], None, f"Tronçon au score le plus élevé ({t1['score']}/100)", src_f, True),
        "cout_programme_2027_meur": chiffre(cout, "M€", "Coût des travaux programmés en 2027", src_f, True),
    }

    # cas 2 – vélo
    km, nb_res, km_max = _un(cx, "SELECT round(sum(longueur_m) / 1000, 1), count(DISTINCT composante), "
                                 "max(longueur_composante_km) FROM mobilite.ana_continuite_cyclable")
    nb_ch, m_ch, nb_coupures = _un(cx, "SELECT count(*), round(ST_Length(ST_Union(geom)))::int, count(*) FILTER (WHERE type_chainon LIKE 'Coupure%%') "
                                       "FROM mobilite.ana_discontinuite_cyclable")
    desserte = {f"{r['type_pole']}|{r['desserte']}": r["n"] for r in _lignes(
        cx, "SELECT type_pole, desserte, count(*) AS n FROM mobilite.ana_desserte_pole GROUP BY 1, 2")}
    acc = _lignes(cx, """SELECT count(*) AS total, count(*) FILTER (WHERE mode_actif <> 'Cycliste') AS pieton,
        count(*) FILTER (WHERE mode_actif <> 'Piéton') AS velo, sum(nb_pietons_tues_hospitalises + nb_cyclistes_tues_hospitalises) AS tues_hosp,
        count(*) FILTER (WHERE mode_actif <> 'Piéton' AND cycliste_sur_amenagement) AS velo_amenagement
        FROM mobilite.ana_accident_mode_actif""")[0]
    za = _lignes(cx, "SELECT count(*) OVER () AS n, voie, nb_accidents FROM mobilite.ana_zone_accumulation ORDER BY nb_accidents DESC LIMIT 1")[0]
    qa = _lignes(cx, "SELECT quartier, accidents_par_10000_hab_an FROM mobilite.ana_accident_quartier ORDER BY 2 DESC LIMIT 1")[0]
    src_b = "Geovelo / BNAC (ODbL), © contributeurs OpenStreetMap"
    src_a = "BAAC 2021-2025 (ONISR, Licence Ouverte 2.0)"
    velo = {
        "km_structurant": chiffre(km, "km", "Aménagements cyclables structurants (pistes, bandes, voies vertes, couloirs bus-vélo, vélorues)", src_b),
        "nb_reseaux": chiffre(nb_res, "réseaux", "Réseaux cyclables disjoints touchant Montreuil", src_b),
        "part_plus_grand_reseau": chiffre(round(100 * km_max / km, 1), "%", "Part du linéaire dans le plus grand réseau continu", src_b),
        "chainons_manquants": chiffre(nb_ch, "chaînons", "Discontinuités de 5 à 300 m entre deux réseaux", src_b + ", IGN BD TOPO"),
        "chainons_longueur_m": chiffre(m_ch, "m", "Longueur des chaînons à créer, sans double compte (plusieurs chaînons "
                                     "suivent les mêmes rues)", src_b + ", IGN BD TOPO"),
        "coupures_carrefour": chiffre(nb_coupures, "chaînons", "Dont coupures en carrefour (moins de 30 m)", src_b),
        "desserte_poles": chiffre(desserte, None, "Pôles par niveau de desserte cyclable (type|niveau : nombre)",
                                  src_b + ", IDFM, Éducation nationale, Ville de Montreuil"),
        "accidents_mode_actif": chiffre(acc["total"], "accidents", "Accidents corporels impliquant un piéton ou un cycliste (2021-2025)", src_a),
        "accidents_pieton": chiffre(acc["pieton"], "accidents", "Dont avec au moins un piéton", src_a),
        "accidents_velo": chiffre(acc["velo"], "accidents", "Dont avec au moins un cycliste", src_a),
        "tues_hospitalises": chiffre(acc["tues_hosp"], "personnes", "Piétons et cyclistes tués ou hospitalisés", src_a),
        "accidents_velo_sur_amenagement": chiffre(acc["velo_amenagement"], "accidents", "Accidents de vélo à moins de 15 m d'un aménagement structurant", src_a + ", " + src_b),
        "zones_accumulation": chiffre(za["n"], "zones", "Zones d'au moins 3 accidents à moins de 50 m (non réglementaires)", src_a),
        "zone_max": chiffre(za["voie"], None, f"Zone la plus accidentogène ({za['nb_accidents']} accidents)", src_a),
        "quartier_taux_max": chiffre(qa["quartier"], None, f"Quartier au taux le plus élevé ({qa['accidents_par_10000_hab_an']} accidents pour 10 000 habitants par an)", src_a + ", INSEE"),
    }
    # cas 2, suite – tronçons candidats (04_velo_candidats.sql)
    src_c = src_b + ", IGN BD TOPO, " + src_a + ", INSEE, Éducation nationale, ANCT, IDFM / Région"
    fam = {r["famille"]: r for r in _lignes(cx, """SELECT famille, count(*) AS n, round(sum(longueur_m)) AS m,
        count(*) FILTER (WHERE stable) AS stables, count(*) FILTER (WHERE gestionnaire LIKE 'Département%%') AS rd
        FROM mobilite.ana_velo_candidat GROUP BY 1""")}
    top = {}
    for r in _lignes(cx, """SELECT c.famille, c.id, c.voie, q.nom AS quartier, c.longueur_m, c.nb_chainons, c.gestionnaire,
            c.accidents_velo, c.score, c.stable FROM mobilite.ana_velo_candidat c LEFT JOIN ref.quartier q ON q.id = c.id_quartier
            WHERE c.rang <= 5 ORDER BY c.id"""):
        top.setdefault(r.pop("famille"), []).append(r)
    for cle, f in [("chainons", "Chaînon manquant"), ("axes", "Axe sans aménagement")]:
        velo[f"candidats_{cle}"] = chiffre(fam[f]["n"], "candidats", f"Tronçons candidats : {f.lower()}", src_c)
        velo[f"candidats_{cle}_m"] = chiffre(fam[f]["m"], "m", f"Longueur à aménager : {f.lower()} (sans double compte)", src_c)
        velo[f"candidats_{cle}_stables"] = chiffre(fam[f]["stables"], "candidats",
                                                   f"{f} : candidats dans les 10 premiers avec les quatre jeux de poids", src_c)
        velo[f"candidats_{cle}_departement"] = chiffre(fam[f]["rd"], "candidats", f"{f} : candidats sur route départementale", src_c)
    velo["candidats_top5"] = chiffre(top, None, "Cinq premiers candidats de chaque famille (poids de référence)", src_c)

    # cas 3 – espaces verts et chaleur
    p300, p1ha, p_chaleur = _un(cx, """SELECT round(100 * sum(population) FILTER (WHERE acces_300m) / sum(population), 1),
        round(100 * sum(population) FILTER (WHERE acces_1ha_300m) / sum(population), 1),
        round(100 * sum(population) FILTER (WHERE alea_nuit IN ('2', '3')) / sum(population), 1) FROM espaces_verts.ana_acces_ev_batiment""")
    typo = {r["typologie"]: r["quartiers"] for r in _lignes(
        cx, "SELECT typologie, array_agg(quartier ORDER BY quartier) AS quartiers FROM espaces_verts.ana_quartier_ev_chaleur GROUP BY 1")}
    cumul = _un(cx, "SELECT sum(population_cumul) FROM espaces_verts.ana_quartier_ev_chaleur")[0]
    src_e = "L'Institut Paris Region (espaces verts 2024, îlots de chaleur), OSM (ODbL), INSEE, IGN"
    ev = {
        "part_acces_300m": chiffre(p300, "%", "Habitants à 300 m à pied ou moins d'un espace vert ouvert au public", src_e),
        "part_acces_1ha_300m": chiffre(p1ha, "%", "Habitants à 300 m à pied ou moins d'un espace vert ouvert de 1 ha ou plus", src_e),
        "part_chaleur_nuit": chiffre(p_chaleur, "%", "Habitants dans un îlot d'aléa de chaleur nocturne moyen ou fort", src_e),
        "population_cumul": chiffre(cumul, "habitants", "Habitants cumulant absence d'espace vert à 300 m et aléa nocturne moyen ou fort", src_e),
        "typologie_quartiers": chiffre(typo, None, "Quartiers par typologie (référence : moyenne communale)", src_e),
    }

    # cas 4 – sport
    nb_eq = _un(cx, "SELECT count(*) FROM equipements.equipement_sportif s JOIN ref.emprise e ON e.code = 'montreuil_500m' "
                    "AND ST_Intersects(e.geom, s.geom) WHERE s.acces_libre AND s.type_equipement IN "
                    "('1701', '2901', '2905', '2802', '2128', '804', '2603', '1301', '1101')")[0]
    p_sport = _un(cx, "SELECT round(100 * sum(pop_6_17) FILTER (WHERE acces_500m) / sum(pop_6_17), 1) FROM equipements.ana_acces_sport_batiment")[0]
    iris = _lignes(cx, "SELECT part_6_17_acces_500m AS a, taux_pauvrete AS p, part_pop_qpv AS q FROM equipements.ana_sport_iris")
    rho, pval = spearmanr([r["p"] for r in iris], [r["a"] for r in iris])
    rho_q, pval_q = spearmanr([r["q"] for r in iris], [r["a"] for r in iris])
    qs = _lignes(cx, "SELECT quartier, part_6_17_acces_500m FROM equipements.ana_sport_quartier ORDER BY 2")
    src_s = "Data ES (ministère des Sports, Licence Ouverte 2.0), INSEE Filosofi 2019 et RP 2023, ANCT QPV 2024, OSM (ODbL)"
    sport = {
        "equipements_acces_libre": chiffre(nb_eq, "équipements", "Équipements de proximité en accès libre (Montreuil et 500 m autour)", src_s),
        "part_6_17_acces_500m": chiffre(p_sport, "%", "6-17 ans à 500 m à pied ou moins d'un équipement en accès libre", src_s),
        "spearman_pauvrete_acces": chiffre({"rho": round(float(rho), 3), "p": round(float(pval), 4), "n": len(iris)}, None,
                                           "Corrélation de rang entre taux de pauvreté et desserte des 6-17 ans (IRIS)", src_s),
        "spearman_qpv_acces": chiffre({"rho": round(float(rho_q), 3), "p": round(float(pval_q), 4), "n": len(iris)}, None,
                                      "Corrélation de rang entre part de population en QPV et desserte des 6-17 ans (IRIS)", src_s),
        "quartier_desserte_min": chiffre(qs[0]["quartier"], None, f"Quartier le moins desservi ({qs[0]['part_6_17_acces_500m']} % des 6-17 ans)", src_s),
        "quartier_desserte_max": chiffre(qs[-1]["quartier"], None, f"Quartier le mieux desservi ({qs[-1]['part_6_17_acces_500m']} % des 6-17 ans)", src_s),
    }

    # cas 5 – open data
    od = _lignes(cx, "SELECT j.id, j.titre, j.code_licence, j.formats, (SELECT count(*) FROM opendata.v_accident_pieton_cycliste) AS n "
                     "FROM opendata.jeu_publie j")
    opendata = {"jeux_publies": chiffre(od, None, "Jeux publiés dans docs/opendata", "opendata.jeu_publie")}

    lancement = cx.execute("SELECT max(debut)::date FROM qualite.journal_etl WHERE etape = 'transformation'").fetchone()[0]
    sortie = {
        "titre": "Chiffres clés des cas d'usage – portfolio SIG Montreuil",
        "mention": "Projet personnel – démonstration",
        "date_donnees": (lancement or date.today()).isoformat(),
        "genere_le": date.today().isoformat(),
        "emprise": "Montreuil (INSEE 93048), tampon de 500 m pour les équipements et réseaux",
        "avertissement_fictif": f"Les chiffres marqués « fictif » dépendent de {MENTION_FICTIF.lower()} et ne décrivent pas la réalité.",
        "general": general, "voirie": voirie, "velo": velo, "espaces_verts": ev, "sport": sport, "opendata": opendata,
    }
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(sortie, ensure_ascii=False, indent=2), encoding="utf-8")
    n = sum(len(v) for k, v in sortie.items() if isinstance(v, dict))
    return f"{n} chiffres clés écrits dans docs/analyses/chiffres_cles.json (ρ pauvreté × desserte sport = {rho:.2f}, p = {pval:.3f})"
