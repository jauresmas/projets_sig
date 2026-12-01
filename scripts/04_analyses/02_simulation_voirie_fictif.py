"""DONNÉES FICTIVES – démonstration. Simule l'état des chaussées et les interventions de voirie (cas d'usage 1).

Aucune donnée ouverte ne décrit l'état des chaussées de Montreuil ni les travaux de voirie : ce script crée un jeu
plausible pour illustrer la méthode de priorisation. Tout ce qu'il produit est étiqueté « DONNÉES FICTIVES –
démonstration » (suffixe _fictif des tables, colonnes donnee_fictive et mention imposées par contrainte).

Règles de simulation (graine fixe 93048 : le résultat est identique à chaque exécution) :
  - périmètre : tronçons de voie de la Ville hors autoroutes et voies souterraines (VSS et VLQ au sol ou en ouvrage) ;
  - état latent = effet quartier (σ 0,5) + effet tronçon (σ 1) + 0,3 pour les voies structurantes (trafic plus lourd) ;
  - 18 % des tronçons ont eu une réfection ou un entretien « réalisés » en 2021-2025 : leur état latent est abaissé ;
  - l'état latent est découpé en 5 classes (dom_etat_chaussee) selon la répartition cible
    15 % très bon, 30 % bon, 30 % moyen, 18 % dégradé, 7 % très dégradé ; relevés datés de la campagne mars-juin 2025 ;
  - interventions : réalisées (2021-2025), en cours (2026) et programmées (2027) sur une partie des tronçons dégradés ;
  - coût = surface de chaussée × coût unitaire fictif (largeur BD TOPO du tronçon le plus proche, sinon 9 m / 6 m).
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np

GRAINE = 93048
REPARTITION = [0.15, 0.30, 0.30, 0.18, 0.07]  # classes 1 à 5
COUT_M2 = {"ENTRETIEN": 8, "REFECTION": 35, "RECONSTRUCTION": 110, "MARQUAGE": 3}  # €/m², fictifs
MENTION = "DONNÉES FICTIVES – démonstration"


def _jour(rng, debut: date, fin: date) -> date:
    return debut + timedelta(days=int(rng.integers(0, (fin - debut).days + 1)))


def executer(cx) -> str:
    rng = np.random.default_rng(GRAINE)
    troncons = cx.execute("""
        SELECT t.n_sq_tv, t.hierarchie_voie, coalesce(t.id_quartier, 0), t.longueur_m,
               coalesce((SELECT r.largeur_chaussee_m FROM voirie.troncon_route r
                         WHERE ST_DWithin(r.geom, ST_LineInterpolatePoint(t.geom, 0.5), 10) AND r.largeur_chaussee_m > 0
                         ORDER BY r.geom <-> ST_LineInterpolatePoint(t.geom, 0.5) LIMIT 1),
                        CASE t.hierarchie_voie WHEN 'VSS' THEN 9 ELSE 6 END)::float AS largeur
        FROM voirie.troncon_voie t
        WHERE t.hierarchie_voie IN ('VSS', 'VLQ') AND t.niveau IN ('SOL', 'PONT1')
        ORDER BY t.n_sq_tv""").fetchall()
    n = len(troncons)
    ids = np.array([t[0] for t in troncons])
    quartiers = np.array([t[2] for t in troncons])
    vss = np.array([t[1] == "VSS" for t in troncons])
    surface = np.array([float(t[3]) * t[4] for t in troncons])

    effet_q = {q: rng.normal(0, 0.5) for q in sorted(set(quartiers))}
    latent = np.array([effet_q[q] for q in quartiers]) + rng.normal(0, 1, n) + 0.3 * vss
    realise = rng.random(n) < 0.18
    latent[realise] -= 1.5
    seuils = np.quantile(latent, np.cumsum(REPARTITION)[:-1])
    etat = np.digitize(latent, seuils) + 1  # 1..5

    cx.execute("TRUNCATE voirie.intervention_fictif, voirie.releve_etat_fictif RESTART IDENTITY")
    observations = {1: None, 2: None, 3: "Fissures ponctuelles", 4: "Faïençage et nids-de-poule localisés",
                    5: "Ornières et nids-de-poule, reprise structurelle à étudier"}
    with cx.cursor() as cur:
        cur.executemany(
            "INSERT INTO voirie.releve_etat_fictif (n_sq_tv, date_releve, etat_chaussee, observation) VALUES (%s, %s, %s, %s)",
            [(int(ids[i]), _jour(rng, date(2025, 3, 3), date(2025, 6, 27)), str(etat[i]), observations[etat[i]]) for i in range(n)])

        interventions = []
        for i in np.flatnonzero(realise):  # réalisées 2021-2025
            typ = "REFECTION" if rng.random() < 0.7 else "ENTRETIEN"
            d = _jour(rng, date(2021, 3, 1), date(2025, 1, 31))
            interventions.append((int(ids[i]), typ, "REALISEE", d, d + timedelta(days=int(rng.integers(3, 25))),
                                  round(surface[i] * COUT_M2[typ], 2)))
            if rng.random() < 0.5:
                interventions.append((int(ids[i]), "MARQUAGE", "REALISEE", d + timedelta(days=30), d + timedelta(days=32),
                                      round(surface[i] * COUT_M2["MARQUAGE"], 2)))
        degrades = np.flatnonzero(etat >= 4)
        for i in degrades:
            tirage = rng.random()
            if tirage < 0.08:  # chantier en cours en 2026
                d = _jour(rng, date(2026, 9, 1), date(2026, 11, 20))
                interventions.append((int(ids[i]), "REFECTION", "EN_COURS", d, None, round(surface[i] * COUT_M2["REFECTION"], 2)))
            elif tirage < 0.30:  # programmé en 2027
                typ = "RECONSTRUCTION" if etat[i] == 5 else "REFECTION"
                d = _jour(rng, date(2027, 3, 1), date(2027, 10, 29))
                interventions.append((int(ids[i]), typ, "PROGRAMMEE", d, None, round(surface[i] * COUT_M2[typ], 2)))
        cur.executemany(
            "INSERT INTO voirie.intervention_fictif (n_sq_tv, type_intervention, statut, date_debut, date_fin, cout_estime_eur) "
            "VALUES (%s, %s, %s, %s, %s, %s)", interventions)
    nb_mention = cx.execute("SELECT count(*) FROM voirie.releve_etat_fictif WHERE mention = %s AND donnee_fictive", (MENTION,)).fetchone()[0]
    return (f"{MENTION} : {n} relevés d'état simulés (graine {GRAINE}), {len(interventions)} interventions simulées ; "
            f"{nb_mention} relevés portent la mention")
