/* Tableau de bord des quartiers de Montreuil : carte MapLibre et graphiques ECharts.
   Données : tableau-de-bord/donnees.json, produit par scripts/05_rendus/02_export_web.py.
   Couleurs validées avec validate_palette.js (voir JOURNAL.md, Phase 5).
   Projet personnel – démonstration. Code sous licence MIT. */
(function () {
  "use strict";
  const S = window.SIG;
  const GLYPHES = "https://data.geopf.fr/annexes/ressources/vectorTiles/fonts/{fontstack}/{range}.pbf";
  const C = {
    surface: "#2B2B2B", encre: "#F0EFEC", encre2: "#C3C2B7", encre3: "#A3A19A", grille: "#3D3D3A", axe: "#55554F",
    series: ["#3987e5", "#d95926", "#199e70"], // catégories 1 à 3, palette validée sur le fond #2B2B2B
    survol: "#5598e7", repere: "#F0EFEC",     // repère « Montreuil » : trait d'encre, pas une couleur de série
    ordinal: ["#9ec5f4", "#5598e7", "#256abf"], horsPriorite: "#4A4A46",
    carte: ["#6da7ec", "#2a78d6", "#1c5cab", "#0d366b"], // rampe ordinale validée sur fond clair (#F2F2F2)
  };
  const POLICE = '"Nunito Sans", system-ui, sans-serif';
  const ANNEES = [2021, 2022, 2023, 2024, 2025];
  const USAGERS = ["Piéton", "Cycliste", "Piéton et cycliste"];
  const ICONE_REPERE = "path://M0,0H3V20H0Z";

  /* ------------------------------------------------------------------ utilitaires */
  // dates du pied de page, lues dans donnees.json (produit à chaque mise à jour par 02_export_web.py)
  function datesDonnees(d) {
    const fr = (iso) => iso.split("-").reverse().join("/");
    const dl = d.dates.telechargement_min === d.dates.telechargement_max ? "le " + fr(d.dates.telechargement_min)
      : "entre le " + fr(d.dates.telechargement_min) + " et le " + fr(d.dates.telechargement_max);
    return "Données téléchargées " + dl + ", indicateurs calculés le " + fr(d.dates.calcul) + ". " + d.date_donnees + ".";
  }
  function el(tag, attrs, ...enfants) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === false || v === null || v === undefined) continue;
      if (k === "class") e.className = v;
      else if (k === "texte") e.textContent = v;
      else if (k === "html") e.innerHTML = v; // chaînes du script uniquement, jamais des données
      else if (k === "style") Object.assign(e.style, v);
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : v);
    }
    for (const x of enfants.flat()) {
      if (x === null || x === undefined || x === false) continue;
      e.append(x instanceof Node ? x : document.createTextNode(String(x)));
    }
    return e;
  }
  const pc = (v, d) => S.pourcent(v, d === undefined ? 1 : d);
  const arrondi = (v, d) => Math.round(v * 10 ** d) / 10 ** d;
  const somme = (t, f) => t.reduce((s, x) => s + (f ? f(x) : x), 0);
  const tri = new Intl.Collator("fr", { sensitivity: "base", numeric: true });
  const cleTrait = (couleur) => `<span style="display:inline-block;width:12px;height:3px;border-radius:2px;background:${couleur};vertical-align:middle;margin-right:7px"></span>`;
  function ecart(v, ref) {
    const d = arrondi(v, 1) - arrondi(ref, 1);
    if (Math.abs(d) < 0.05) return "au niveau de Montreuil";
    return `${S.nombre(Math.abs(d), 1)} point${Math.abs(d) >= 2 ? "s" : ""} de ${d > 0 ? "plus" : "moins"} que Montreuil (${pc(ref)})`;
  }

  /* ------------------------------------------------------------------ données */
  let D; // données préparées
  const etat = { id: 0, indicateur: "ev", tri: { cle: "nom", sens: 1 }, tableaux: new Set() };

  function preparer(donnees, quartiersGeo) {
    const entites = donnees.entites;
    const parId = new Map(entites.map((e) => [e.id, e]));
    const infos = new Map(quartiersGeo.features.map((f) => [f.properties.id, f.properties]));
    const quartiers = entites.filter((e) => e.id !== 0).sort((a, b) => tri.compare(a.nom, b.nom));
    const surface = new Map(quartiers.map((q) => [q.id, infos.get(q.id).surface_ha]));
    surface.set(0, somme(quartiers, (q) => surface.get(q.id)));
    const chiffres = new Map(entites.map((e) => {
      const acc = e.velo.accidents;
      const ch = e.chaleur.classes;
      const nb = somme(acc, (a) => a.nb);
      return [e.id, {
        nom: e.nom, pop: e.population,
        ev: e.espaces_verts.part_acces_300m, ev1ha: e.espaces_verts.part_acces_1ha_300m,
        chaleur: e.chaleur.part_moyen_fort, chaleurForte: 100 * (ch["3"] || 0) / somme(Object.values(ch)),
        sport: e.sport.part_6_17_acces_500m, equip: e.sport.nb_equipements_libres,
        acc: nb, graves: somme(acc, (a) => a.tues_hospitalises),
        km: somme(e.velo.km_par_categorie, (c) => c.km),
        densiteAcc: nb / (surface.get(e.id) / 100),
      }];
    }));
    return { donnees, parId, montreuil: parId.get(0), quartiers, infos, surface, chiffres };
  }

  const INDICATEURS = [
    { id: "ev", court: "Espaces verts", titre: "Habitants à 300 m ou moins d'un espace vert public", unite: "%", cle: "ev" },
    { id: "chaleur", court: "Chaleur nocturne", titre: "Habitants en îlot de chaleur nocturne moyen ou fort", unite: "%", cle: "chaleur" },
    { id: "sport", court: "Sport 6-17 ans", titre: "6-17 ans à 500 m ou moins d'un équipement sportif en accès libre", unite: "%", cle: "sport" },
    { id: "accidents", court: "Accidents", titre: "Accidents avec piéton ou cycliste 2021-2025, par km²", unite: "par km²", cle: "densiteAcc" },
  ];
  const fmtInd = (ind, v) => (ind.unite === "%" ? pc(v) : S.nombre(v, 1) + " " + ind.unite);

  /* Classes par quartiles des 14 quartiers (3 ou 4 quartiers par classe) ; plages = valeurs réelles min-max de chaque classe */
  function classes(ind) {
    const vals = D.quartiers.map((e) => ({ id: e.id, v: D.chiffres.get(e.id)[ind.cle] }));
    const t = vals.map((x) => x.v).sort((a, b) => a - b);
    const quantile = (p) => { const h = (t.length - 1) * p, b = Math.floor(h); return t[b] + (h - b) * ((t[b + 1] ?? t[b]) - t[b]); };
    const bornes = [0.25, 0.5, 0.75].map(quantile);
    const classe = (v) => bornes.filter((b) => v > b + 1e-9).length;
    const membres = [[], [], [], []];
    vals.forEach((x) => membres[classe(x.v)].push(x.v));
    return {
      parId: new Map(vals.map((x) => [x.id, classe(x.v)])),
      valeur: new Map(vals.map((x) => [x.id, x.v])),
      plages: membres.map((m) => (m.length ? [Math.min(...m), Math.max(...m)] : null)),
      effectifs: membres.map((m) => m.length),
    };
  }

  /* ------------------------------------------------------------------ réglages communs ECharts */
  const INFOBULLE = {
    backgroundColor: "#1A1A1A", borderColor: "rgba(255,255,255,0.16)", borderWidth: 1, padding: [8, 11], confine: true,
    textStyle: { color: C.encre, fontFamily: POLICE, fontSize: 12.5 }, extraCssText: "box-shadow:none;border-radius:6px;line-height:1.5;",
  };
  const base = () => ({ animationDuration: 300, animationDurationUpdate: 300, textStyle: { fontFamily: POLICE, color: C.encre2 } });
  const legende = (items) => ({ show: true, top: 0, left: 0, itemWidth: 14, itemHeight: 12, itemGap: 18, selectedMode: false, data: items,
    textStyle: { color: C.encre2, fontSize: 12.5, fontFamily: POLICE } });
  const axeValeur = (format, extra) => Object.assign({ type: "value", axisLine: { show: false }, axisTick: { show: false },
    axisLabel: { color: C.encre3, fontSize: 11.5, formatter: format }, splitLine: { lineStyle: { color: C.grille, width: 1 } } }, extra || {});
  const axeCategories = (libelles, extra) => Object.assign({ type: "category", inverse: true, data: libelles, axisTick: { show: false },
    axisLine: { lineStyle: { color: C.axe } }, axisLabel: { color: C.encre2, fontSize: 12.5, width: 124, overflow: "break", lineHeight: 15 } }, extra || {});
  const colonneValeurs = (textes) => ({ type: "category", inverse: true, position: "right", data: textes, axisLine: { show: false }, axisTick: { show: false },
    axisLabel: { color: C.encre, fontSize: 12.5, fontWeight: 700 } });

  /* ------------------------------------------------------------------ graphiques de répartition (barres + repère communal) */
  function definitionsRepartition() {
    const cl = D.donnees.classes;
    const sansNumero = (c) => c.replace(/^\d\.\s*/, "");
    return [
      { id: "ev", classe: "p-ev", titre: "Distance à pied à l'espace vert public le plus proche",
        sousTitre: "Part des habitants par classe de distance sur le réseau piéton", effectif: "habitants",
        categories: cl.espaces_verts.map((c) => ({ cle: c, libelle: sansNumero(c) })), valeurs: (e) => e.espaces_verts.classes },
      { id: "chaleur", classe: "p-chaleur", titre: "Effet d'îlot de chaleur la nuit",
        sousTitre: "Part des habitants selon l'aléa nocturne de leur îlot", effectif: "habitants",
        categories: ["-1", "1", "2", "3", "nd"].map((c) => ({ cle: c, libelle: c === "-1" || c === "nd" ? cl.chaleur[c] : "Effet " + cl.chaleur[c].toLowerCase() })),
        valeurs: (e) => e.chaleur.classes },
      { id: "sport", classe: "p-sport", titre: "Distance à pied à l'équipement sportif en accès libre",
        sousTitre: "Part des 6-17 ans par classe de distance sur le réseau piéton", effectif: "jeunes de 6 à 17 ans",
        categories: cl.sport.map((c) => ({ cle: c, libelle: sansNumero(c) })), valeurs: (e) => e.sport.classes },
    ];
  }
  function parts(def, e) {
    const v = def.valeurs(e);
    const tot = somme(Object.values(v));
    return def.categories.map((c) => ({ part: tot ? (100 * (v[c.cle] || 0)) / tot : 0, effectif: v[c.cle] || 0 }));
  }
  function optionRepartition(def, e) {
    const pe = parts(def, e);
    const comparer = e.id !== 0;
    const pm = comparer ? parts(def, D.montreuil) : null;
    const series = [{ name: e.nom, type: "bar", data: pe.map((p) => arrondi(p.part, 1)), barWidth: 14,
      itemStyle: { color: C.series[0], borderRadius: [0, 4, 4, 0] }, emphasis: { itemStyle: { color: C.survol } } }];
    if (comparer) {
      series.push({ name: "Montreuil", type: "scatter", data: pm.map((p) => arrondi(p.part, 1)), symbol: "rect", symbolSize: [3, 24], z: 5,
        itemStyle: { color: C.repere }, emphasis: { scale: false } });
    }
    return Object.assign(base(), {
      grid: { left: 2, right: 6, top: comparer ? 32 : 6, bottom: 2, containLabel: true }, // containLabel compte aussi la colonne des valeurs
      legend: comparer ? legende([{ name: e.nom, icon: "roundRect" }, { name: "Montreuil", icon: ICONE_REPERE }]) : { show: false },
      xAxis: axeValeur((v) => v + " %", { min: 0, max: 100, interval: 50 }),
      yAxis: [axeCategories(def.categories.map((c) => c.libelle)), colonneValeurs(pe.map((p) => pc(p.part)))],
      tooltip: Object.assign({}, INFOBULLE, { trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: "rgba(255,255,255,0.05)" } },
        formatter: (ps) => {
          const i = ps[0].dataIndex;
          let h = `<div style="color:${C.encre2}">${S.echapper(def.categories[i].libelle)}</div>`;
          h += `<div>${cleTrait(C.series[0])}<strong>${pc(pe[i].part)}</strong> ${S.echapper(e.nom)}</div>`;
          h += `<div style="color:${C.encre2};padding-left:19px">soit ${S.nombre(pe[i].effectif, 0)} ${def.effectif}</div>`;
          if (comparer) h += `<div>${cleTrait(C.repere)}<strong>${pc(pm[i].part)}</strong> Montreuil</div>`;
          return h;
        } }),
      series,
    });
  }
  function tableauRepartition(def, e) {
    const pe = parts(def, e), comparer = e.id !== 0, pm = comparer ? parts(def, D.montreuil) : null;
    const entetes = ["Classe", `${e.nom} (%)`, `${e.nom} (${def.effectif})`].concat(comparer ? ["Montreuil (%)"] : []);
    const lignes = def.categories.map((c, i) => [c.libelle, pc(pe[i].part), S.nombre(pe[i].effectif, 0)].concat(comparer ? [pc(pm[i].part)] : []));
    return { legende: def.titre + " – " + def.sousTitre, entetes, lignes };
  }

  /* ------------------------------------------------------------------ accidents par année (barres empilées) */
  function serieAccidents(e) {
    const val = (a, u) => (e.velo.accidents.find((x) => x.annee === a && x.usagers === u) || { nb: 0 }).nb;
    const graves = ANNEES.map((a) => somme(e.velo.accidents.filter((x) => x.annee === a), (x) => x.tues_hospitalises));
    const valeurs = USAGERS.map((u) => ANNEES.map((a) => val(a, u)));
    const totaux = ANNEES.map((_, j) => somme(valeurs, (s) => s[j]));
    return { valeurs, totaux, graves };
  }
  function optionAccidents(e) {
    const { valeurs, totaux, graves } = serieAccidents(e);
    const dernier = ANNEES.map((_, j) => { let k = -1; valeurs.forEach((s, i) => { if (s[j] > 0) k = i; }); return k; });
    const series = USAGERS.map((u, i) => ({
      name: u, type: "bar", stack: "accidents", barWidth: 22,
      itemStyle: { color: C.series[i], borderColor: C.surface, borderWidth: 1 },
      emphasis: { itemStyle: { opacity: 0.85 } },
      data: valeurs[i].map((v, j) => (dernier[j] === i
        ? { value: v, itemStyle: { borderRadius: [4, 4, 0, 0] },
          label: { show: true, position: "top", color: C.encre, fontWeight: 700, fontSize: 12.5, formatter: () => S.nombre(totaux[j], 0) } }
        : v)),
    }));
    return Object.assign(base(), {
      grid: { left: 2, right: 6, top: 40, bottom: 2, containLabel: true },
      legend: legende(USAGERS.map((u) => ({ name: u, icon: "roundRect" }))),
      xAxis: { type: "category", data: ANNEES.map(String), axisTick: { show: false }, axisLine: { lineStyle: { color: C.axe } },
        axisLabel: { color: C.encre2, fontSize: 12.5 } },
      yAxis: axeValeur((v) => S.nombre(v, 0), { minInterval: 1 }),
      tooltip: Object.assign({}, INFOBULLE, { trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: "rgba(255,255,255,0.05)" } },
        formatter: (ps) => {
          const j = ps[0].dataIndex;
          let h = `<div style="color:${C.encre2}">Année ${ANNEES[j]}</div>`;
          USAGERS.forEach((u, i) => { h += `<div>${cleTrait(C.series[i])}<strong>${S.nombre(valeurs[i][j], 0)}</strong> ${u}</div>`; });
          h += `<div style="margin-top:3px"><strong>${S.nombre(totaux[j], 0)}</strong> accidents au total</div>`;
          h += `<div style="color:${C.encre2}">${S.nombre(graves[j], 0)} piéton(s) ou cycliste(s) tué(s) ou hospitalisé(s)</div>`;
          return h;
        } }),
      series,
    });
  }
  function tableauAccidents(e) {
    const { valeurs, totaux, graves } = serieAccidents(e);
    return { legende: `Accidents avec piéton ou cycliste par année – ${e.nom}`,
      entetes: ["Année", ...USAGERS, "Total", "Piétons ou cyclistes tués ou hospitalisés"],
      lignes: ANNEES.map((a, j) => [String(a), ...valeurs.map((s) => S.nombre(s[j], 0)), S.nombre(totaux[j], 0), S.nombre(graves[j], 0)]) };
  }

  /* ------------------------------------------------------------------ aménagements cyclables par type */
  const categoriesVelo = (e) => [...e.velo.km_par_categorie].sort((a, b) => b.km - a.km);
  function optionVelo(e) {
    const cats = categoriesVelo(e);
    return Object.assign(base(), {
      grid: { left: 2, right: 6, top: 6, bottom: 2, containLabel: true },
      xAxis: axeValeur((v) => v + " km"),
      yAxis: [axeCategories(cats.map((c) => c.categorie), { axisLabel: { color: C.encre2, fontSize: 12.5, width: 160, overflow: "break", lineHeight: 15 } }),
        colonneValeurs(cats.map((c) => S.nombre(c.km, 1) + " km"))],
      tooltip: Object.assign({}, INFOBULLE, { trigger: "item",
        formatter: (p) => `<div style="color:${C.encre2}">${S.echapper(p.name)}</div><div>${cleTrait(C.series[0])}<strong>${S.nombre(p.value, 1)} km</strong> ${S.echapper(e.nom)}</div>` }),
      series: [{ type: "bar", name: e.nom, data: cats.map((c) => c.km), barWidth: 14,
        itemStyle: { color: C.series[0], borderRadius: [0, 4, 4, 0] }, emphasis: { itemStyle: { color: C.survol } } }],
    });
  }
  const tableauVelo = (e) => ({ legende: `Aménagements cyclables par type – ${e.nom}`, entetes: ["Type d'aménagement", "Longueur (km)"],
    lignes: categoriesVelo(e).map((c) => [c.categorie, S.nombre(c.km, 2)]) });

  /* ------------------------------------------------------------------ panneaux */
  const graphiques = []; // { def, instance, conteneur, vueTableau, bouton, option(e), tableau(e) }

  function panneauGraphique(cfg) {
    const conteneur = el("div", { class: "graphique", style: { height: cfg.hauteur + "px" }, role: "img", "aria-label": cfg.titre });
    const vueTableau = el("div", { class: "vue-tableau", hidden: true });
    const bouton = el("button", { type: "button", class: "bouton-vue", "aria-pressed": "false", texte: "Tableau",
      title: "Afficher les valeurs sous forme de tableau" });
    const g = { cfg, conteneur, vueTableau, bouton, instance: null };
    bouton.addEventListener("click", () => {
      const actif = bouton.getAttribute("aria-pressed") !== "true";
      bouton.setAttribute("aria-pressed", String(actif));
      bouton.textContent = actif ? "Graphique" : "Tableau";
      conteneur.hidden = actif; vueTableau.hidden = !actif;
      if (actif) remplirTableau(vueTableau, cfg.tableau(entite()));
      else g.instance.resize();
    });
    graphiques.push(g);
    return el("section", { class: "panneau " + cfg.classe, "aria-labelledby": "titre-" + cfg.id },
      el("header", null, el("div", null, el("h3", { id: "titre-" + cfg.id, texte: cfg.titre }), el("p", { class: "sous-titre", texte: cfg.sousTitre })), bouton),
      conteneur, vueTableau, cfg.note ? el("p", { class: "note", texte: cfg.note }) : null);
  }
  function remplirTableau(cible, t) {
    cible.replaceChildren(el("table", null, el("caption", { texte: t.legende }),
      el("thead", null, el("tr", null, t.entetes.map((x) => el("th", { scope: "col", texte: x })))),
      el("tbody", null, t.lignes.map((l) => el("tr", null, l.map((x, i) => el(i ? "td" : "th", i ? null : { scope: "row" }, x)))))));
  }

  /* ------------------------------------------------------------------ chiffres clés */
  function rendreChiffresCles(cible, e) {
    const k = D.chiffres.get(e.id), m = D.chiffres.get(0), q = e.id !== 0;
    const tuile = (titre, valeur, unite, detail) => el("article", { class: "kpi" }, el("h3", { texte: titre }),
      el("p", { class: "valeur" }, valeur, unite ? el("small", { texte: " " + unite }) : null), el("p", { class: "detail", html: detail }));
    cible.replaceChildren(
      tuile("Habitants (recensement 2023)", S.nombre(k.pop, 0), null,
        q ? `<strong>${pc((100 * k.pop) / m.pop)}</strong> de la population communale` : "répartis en <strong>14</strong> quartiers"),
      tuile("Habitants à 300 m ou moins d'un espace vert public", S.nombre(k.ev, 1), "%",
        q ? ecart(k.ev, m.ev) : `<strong>${pc(k.ev1ha)}</strong> pour un espace vert de 1 ha ou plus`),
      tuile("Habitants en îlot de chaleur nocturne moyen ou fort", S.nombre(k.chaleur, 1), "%",
        q ? ecart(k.chaleur, m.chaleur) : `dont <strong>${pc(k.chaleurForte)}</strong> en effet fort`),
      tuile("6-17 ans à 500 m ou moins d'un équipement sportif en accès libre", S.nombre(k.sport, 1), "%",
        (q ? ecart(k.sport, m.sport) + " · " : "") + `<strong>${S.nombre(k.equip, 0)}</strong> équipement${k.equip > 1 ? "s" : ""} en accès libre` + (q ? " dans le quartier" : " dans la commune")),
      tuile("Accidents avec piéton ou cycliste (2021-2025)", S.nombre(k.acc, 0), null,
        `<strong>${S.nombre(k.graves, 0)}</strong> piéton${k.graves > 1 ? "s" : ""} ou cycliste${k.graves > 1 ? "s" : ""} tué${k.graves > 1 ? "s" : ""} ou hospitalisé${k.graves > 1 ? "s" : ""}` +
        (q ? ` · <strong>${pc((100 * k.acc) / m.acc)}</strong> des accidents de la commune` : "")),
    );
  }

  /* ------------------------------------------------------------------ voirie : DONNÉES FICTIVES */
  function rendreVoirie(refs, e) {
    const v = e.voirie_fictif;
    const autres = Math.max(0, arrondi(v.lineaire_km - v.p1_km - v.p2_km - v.p3_km, 1));
    const parts = [["P1 – urgente", v.p1_km, C.ordinal[0]], ["P2 – à programmer", v.p2_km, C.ordinal[1]],
      ["P3 – à surveiller", v.p3_km, C.ordinal[2]], ["Autres tronçons", autres, C.horsPriorite]];
    refs.segmente.setAttribute("aria-label", `${S.FICTIF}. ` + parts.map(([l, km]) => `${l} : ${S.nombre(km, 1)} km`).join(" ; ") +
      ` ; sur ${S.nombre(v.lineaire_km, 1)} km de voies évaluées.`);
    refs.segmente.replaceChildren(...parts.filter(([, km]) => km > 0).map(([l, km, c]) =>
      el("span", { style: { flex: `${km} 1 0`, background: c }, title: `${l} : ${S.nombre(km, 1)} km (${S.FICTIF})` })));
    refs.chiffres.replaceChildren(...parts.map(([l, km, c]) => el("div", null,
      el("dt", null, el("i", { style: { background: c } }), l),
      el("dd", null, S.nombre(km, 1), el("small", { texte: " km" })))));
    refs.total.textContent = `Sur ${S.nombre(v.lineaire_km, 1)} km de voies évaluées dans ${e.id ? "le quartier" : "la commune"}. ` +
      "Autres tronçons : sans besoin, travaux déjà programmés ou voies gérées par le Département.";
  }

  /* ------------------------------------------------------------------ tableau des quartiers */
  const COLONNES = [
    { cle: "nom", titre: "Territoire", texte: true },
    { cle: "pop", titre: "Habitants (2023)", dec: 0 },
    { cle: "ev", titre: "Espace vert à 300 m ou moins (% des habitants)", dec: 1, pc: true },
    { cle: "ev1ha", titre: "Espace vert de 1 ha ou plus à 300 m (%)", dec: 1, pc: true },
    { cle: "chaleur", titre: "Chaleur nocturne moyenne ou forte (%)", dec: 1, pc: true },
    { cle: "sport", titre: "6-17 ans à 500 m d'un équipement libre (%)", dec: 1, pc: true },
    { cle: "equip", titre: "Équipements sportifs libres", dec: 0 },
    { cle: "acc", titre: "Accidents piéton ou vélo 2021-2025", dec: 0 },
    { cle: "graves", titre: "Piétons ou cyclistes tués ou hospitalisés", dec: 0 },
    { cle: "km", titre: "Aménagements cyclables (km)", dec: 1 },
  ];
  const celluleTexte = (col, k) => (col.texte ? k.nom : col.pc ? pc(k[col.cle], col.dec) : S.nombre(k[col.cle], col.dec));

  function rendreTableau(refs) {
    const { cle, sens } = etat.tri;
    const col = COLONNES.find((c) => c.cle === cle);
    const lignes = D.quartiers.map((e) => ({ id: e.id, k: D.chiffres.get(e.id) }))
      .sort((a, b) => sens * (col.texte ? tri.compare(a.k.nom, b.k.nom) : a.k[cle] - b.k[cle]));
    refs.thead.replaceChildren(el("tr", null, COLONNES.map((c) => {
      const triee = c.cle === cle;
      return el("th", { scope: "col", "aria-sort": triee ? (sens > 0 ? "ascending" : "descending") : null },
        el("button", { type: "button", texte: c.titre, onclick: () => {
          etat.tri = { cle: c.cle, sens: triee ? -sens : c.texte ? 1 : -1 };
          rendreTableau(refs);
        } }));
    })));
    const ligne = (id, k) => el("tr", { class: id === etat.id ? "choisi" : null, "data-id": id }, COLONNES.map((c, i) => el("td", null,
      i === 0 ? el("button", { type: "button", texte: id === 0 ? "Montreuil (commune)" : k.nom, "aria-pressed": String(id === etat.id),
        onclick: () => choisir(id === etat.id ? 0 : id) }) : celluleTexte(c, k))));
    refs.tbody.replaceChildren(...lignes.map((x) => ligne(x.id, x.k)));
    refs.tfoot.replaceChildren(ligne(0, D.chiffres.get(0)));
  }
  function telechargerCsv() {
    const champ = (x) => (/[;"\n]/.test(x) ? '"' + x.replace(/"/g, '""') + '"' : x);
    const lignes = [COLONNES.map((c) => c.titre)];
    for (const e of [D.montreuil, ...D.quartiers]) {
      const k = D.chiffres.get(e.id);
      lignes.push(COLONNES.map((c) => (c.texte ? (e.id ? k.nom : "Montreuil (commune)") : String(arrondi(k[c.cle], c.dec)).replace(".", ","))));
    }
    const csv = "﻿" + lignes.map((l) => l.map(champ).join(";")).join("\r\n") + "\r\n";
    const a = el("a", { href: URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" })),
      download: "montreuil_indicateurs_quartiers_demonstration.csv" });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }

  /* ------------------------------------------------------------------ carte des quartiers */
  let carte = null, carteChargee = false;
  function geojsonQuartiers(quartiersGeo, cl) {
    return { type: "FeatureCollection", features: quartiersGeo.features.map((f) => ({ type: "Feature", geometry: f.geometry,
      properties: { id: f.properties.id, nom: f.properties.nom, classe: cl.parId.get(f.properties.id), v: cl.valeur.get(f.properties.id) } })) };
  }
  const pointEtiquette = S.pointEtiquette;
  const pointsEtiquettes = (quartiersGeo) => ({ type: "FeatureCollection", features: quartiersGeo.features.map((f) => ({ type: "Feature",
    geometry: { type: "Point", coordinates: pointEtiquette(f.geometry) }, properties: { id: f.properties.id, nom: f.properties.nom } })) });
  async function creerCarte(refs, quartiersGeo, communeGeo) {
    let style;
    try {
      style = await S.charger(S.styleIGN("gris"));
      for (const s of Object.values(style.sources)) if (s.type === "vector") s.attribution = S.ATTRIBUTION_IGN;
      style.layers = style.layers.filter((l) => l.type !== "symbol"); // seules les étiquettes des quartiers restent
    } catch (err) {
      console.warn("Fond Plan IGN indisponible", err);
      style = { version: 8, sources: {}, layers: [{ id: "fond", type: "background", paint: { "background-color": "#EFEFEF" } }] };
    }
    style.glyphs = GLYPHES;
    const ind = INDICATEURS.find((i) => i.id === etat.indicateur);
    style.sources.quartiers = { type: "geojson", data: geojsonQuartiers(quartiersGeo, classes(ind)),
      attribution: "Quartiers : Ville de Montreuil ; indicateurs : calcul du projet (sources en bas de page)" };
    style.sources.commune = { type: "geojson", data: communeGeo, attribution: "Limite communale : IGN Admin Express" };
    style.sources.etiquettes = { type: "geojson", data: pointsEtiquettes(quartiersGeo) };
    const aucun = ["==", ["get", "id"], -1];
    style.layers.push(
      { id: "q-aplat", type: "fill", source: "quartiers",
        paint: { "fill-color": ["match", ["get", "classe"], 0, C.carte[0], 1, C.carte[1], 2, C.carte[2], 3, C.carte[3], "#CCCCCC"], "fill-opacity": 0.85 } },
      { id: "q-contour", type: "line", source: "quartiers", paint: { "line-color": "#FFFFFF", "line-width": 1.2 } },
      { id: "commune", type: "line", source: "commune", paint: { "line-color": "#1A1A1A", "line-width": 1.6 } },
      { id: "q-survol", type: "line", source: "quartiers", filter: aucun, paint: { "line-color": "#1A1A1A", "line-width": 2 } },
      { id: "q-choix-halo", type: "line", source: "quartiers", filter: aucun, paint: { "line-color": "#FFFFFF", "line-width": 7 } },
      { id: "q-choix", type: "line", source: "quartiers", filter: aucun, paint: { "line-color": "#1A1A1A", "line-width": 3.5 } },
      { id: "q-noms", type: "symbol", source: "etiquettes",
        layout: { "text-field": ["get", "nom"], "text-font": S.POLICE_CARTE, "text-size": ["interpolate", ["linear"], ["zoom"], 12, 10.5, 15, 14],
          "text-max-width": 7, "text-padding": 1, "text-line-height": 1.1 },
        paint: { "text-color": "#1A1A1A", "text-halo-color": "#FFFFFF", "text-halo-width": 1.6 } },
    );
    const emprise = S.emprise(quartiersGeo);
    const marge = 0.04;
    carte = new maplibregl.Map({
      container: refs.carte, style, bounds: emprise, fitBoundsOptions: { padding: 18 },
      maxBounds: [[emprise[0][0] - marge, emprise[0][1] - marge], [emprise[1][0] + marge, emprise[1][1] + marge]],
      minZoom: 11, maxZoom: 16.5, attributionControl: false, dragRotate: false, pitchWithRotate: false,
      cooperativeGestures: true, locale: S.LOCALE_MAPLIBRE,
    });
    carte.touchZoomRotate.disableRotation();
    carte.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    carte.addControl(new maplibregl.ScaleControl({ maxWidth: 110, unit: "metric" }), "bottom-left");
    carte.addControl(new maplibregl.AttributionControl({ compact: true, customAttribution: S.MENTION }), "bottom-right");
    window.carte = carte; // pour les tests automatisés
    carte.on("load", () => {
      carteChargee = true;
      refs.chargement.remove();
      const attrib = refs.carte.querySelector(".maplibregl-ctrl-attrib");
      if (attrib) { attrib.classList.remove("maplibregl-compact-show"); attrib.removeAttribute("open"); }
      majCarteSelection();
    });
    carte.on("error", (ev) => console.warn("Carte :", ev && ev.error ? ev.error.message : ev));
    let survol = null;
    const quitter = () => { survol = null; carte.getCanvas().style.cursor = ""; carte.setFilter("q-survol", aucun); refs.infobulle.hidden = true; };
    carte.on("mousemove", "q-aplat", (ev) => {
      const p = ev.features[0].properties;
      carte.getCanvas().style.cursor = "pointer";
      if (survol !== p.id) { survol = p.id; carte.setFilter("q-survol", ["==", ["get", "id"], p.id]); }
      const ind2 = INDICATEURS.find((i) => i.id === etat.indicateur);
      refs.infobulle.replaceChildren(el("strong", { texte: p.nom }), el("span", { texte: ind2.titre + " : " }), fmtInd(ind2, p.v),
        el("br"), el("span", { texte: p.id === etat.id ? "Cliquer pour revenir à la commune" : "Cliquer pour afficher le quartier" }));
      refs.infobulle.hidden = false;
      const l = refs.cadre.clientWidth, h = refs.cadre.clientHeight, b = refs.infobulle;
      b.style.left = Math.min(ev.point.x + 14, l - b.offsetWidth - 6) + "px";
      b.style.top = Math.min(ev.point.y + 14, h - b.offsetHeight - 6) + "px";
    });
    carte.on("mouseleave", "q-aplat", quitter);
    carte.on("click", "q-aplat", (ev) => { const id = ev.features[0].properties.id; choisir(id === etat.id ? 0 : id); });
  }
  function majCarteSelection() {
    if (!carteChargee) return;
    const f = ["==", ["get", "id"], etat.id || -1];
    carte.setFilter("q-choix-halo", f);
    carte.setFilter("q-choix", f);
  }
  function rendreLegendeCarte(refs, quartiersGeo) {
    const ind = INDICATEURS.find((i) => i.id === etat.indicateur);
    const cl = classes(ind);
    if (carteChargee) carte.getSource("quartiers").setData(geojsonQuartiers(quartiersGeo, cl));
    refs.boutonsIndicateur.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.id === ind.id)));
    const plage = (p) => (p[0] === p[1] ? fmtInd(ind, p[0]) : ind.unite === "%" ? `${S.nombre(p[0], 1)} à ${pc(p[1])}` : `${S.nombre(p[0], 1)} à ${fmtInd(ind, p[1])}`);
    refs.legende.replaceChildren(
      el("div", null, el("h4", { texte: ind.titre }),
        el("ul", null, cl.plages.map((p, i) => (p ? el("li", null, el("i", { style: { background: C.carte[i] } }),
          `${plage(p)} (${cl.effectifs[i]} quartier${cl.effectifs[i] > 1 ? "s" : ""})`) : null)).reverse(),
          el("li", { class: "selection" }, el("i"), "Quartier affiché"))),
      el("div", null, el("h4", { texte: "Montreuil : " + fmtInd(ind, D.chiffres.get(0)[ind.cle]) }),
        el("p", { class: "methode-classes", texte: "Classes par quartiles : chaque classe regroupe 3 ou 4 des 14 quartiers. La carte montre le rang " +
          "relatif des quartiers ; les valeurs exactes sont dans le tableau en bas de page." +
          (ind.id === "accidents" ? " Les accidents sont rapportés à la surface du quartier : un nombre brut ne se représente pas en aplats." : "") })),
    );
  }

  /* ------------------------------------------------------------------ sélection d'un territoire */
  let refsGlobales = null;
  const entite = () => D.parId.get(etat.id);
  function choisir(id, depuisAdresse) {
    if (!D.parId.has(id)) id = 0;
    etat.id = id;
    const e = entite(), r = refsGlobales;
    r.select.value = String(id);
    r.reinit.hidden = id === 0;
    const info = D.infos.get(id);
    r.titre.textContent = id === 0 ? "Montreuil" : e.nom;
    r.sousTitreTerritoire.textContent = id === 0
      ? "Ensemble de la commune · Seine-Saint-Denis (93048) · 14 quartiers"
      : `Quartier · ${S.nombre(info.surface_ha, 0)} ha · ${info.antenne}`;
    document.title = (id === 0 ? "" : e.nom + " – ") + "Tableau de bord des quartiers de Montreuil";
    rendreChiffresCles(r.kpis, e);
    for (const g of graphiques) {
      g.conteneur.setAttribute("aria-label", g.cfg.titre + " – " + e.nom + ". Valeurs détaillées avec le bouton Tableau.");
      g.instance.setOption(g.cfg.option(e), { notMerge: true });
      if (!g.vueTableau.hidden) remplirTableau(g.vueTableau, g.cfg.tableau(e));
    }
    rendreVoirie(r.voirie, e);
    rendreTableau(r.tableau);
    majCarteSelection();
    if (!depuisAdresse) history.replaceState(null, "", id ? "#quartier=" + id : location.pathname + location.search);
  }

  /* ------------------------------------------------------------------ construction de la page */
  function construire(app, quartiersGeo, communeGeo) {
    const r = {};
    // filtres
    r.select = el("select", { id: "choix-territoire", onchange: (ev) => choisir(Number(ev.target.value)) },
      el("option", { value: "0", texte: "Montreuil – ensemble de la commune" }),
      el("optgroup", { label: "Quartiers" }, D.quartiers.map((q) => el("option", { value: String(q.id), texte: q.nom }))));
    r.reinit = el("button", { type: "button", class: "bouton-clair", texte: "Revenir à la commune", hidden: true, onclick: () => choisir(0) });
    const filtres = el("div", { class: "filtres", role: "group", "aria-label": "Choix du territoire" },
      el("label", { for: "choix-territoire", texte: "Territoire" }), r.select, r.reinit,
      el("p", { class: "aide", texte: "ou cliquez sur un quartier de la carte, ou sur un nom dans le tableau." }));
    // territoire et chiffres clés
    r.titre = el("h2", { id: "titre-territoire" });
    r.sousTitreTerritoire = el("p");
    r.kpis = el("section", { class: "kpis", "aria-label": "Chiffres clés" });
    // carte
    r.boutonsIndicateur = INDICATEURS.map((i) => el("button", { type: "button", "data-id": i.id, "aria-pressed": "false", texte: i.court, title: i.titre,
      onclick: () => { etat.indicateur = i.id; rendreLegendeCarte(r.carteRefs, quartiersGeo); } }));
    r.carteRefs = { carte: el("div", { id: "carte", role: "region", "aria-label": "Carte des quartiers de Montreuil" }),
      chargement: el("div", { class: "chargement-carte", texte: "Chargement de la carte…" }),
      infobulle: el("div", { class: "infobulle-carte", hidden: true, "aria-hidden": "true" }),
      legende: el("div", { class: "legende-carte" }), boutonsIndicateur: r.boutonsIndicateur };
    r.carteRefs.cadre = el("div", { class: "cadre-carte" }, r.carteRefs.chargement, r.carteRefs.carte, r.carteRefs.infobulle,
      el("div", { class: "nord", "aria-hidden": "true", html: '<svg width="26" height="34" viewBox="0 0 26 34"><path d="M13 3 L20 24 L13 19 L6 24 Z" fill="#1A1A1A" stroke="#FFFFFF" stroke-width="1.5" stroke-linejoin="round"/><text x="13" y="33" text-anchor="middle" font-size="10" font-weight="800" fill="#1A1A1A" stroke="#FFFFFF" stroke-width="2.5" paint-order="stroke" font-family="Nunito Sans, sans-serif">N</text></svg>' }));
    const pCarte = el("section", { class: "panneau p-carte", "aria-labelledby": "titre-carte" },
      el("header", null, el("div", null, el("h3", { id: "titre-carte", texte: "Carte des quartiers" }),
        el("p", { class: "sous-titre", texte: "Choisissez l'indicateur représenté ; cliquez sur un quartier pour l'afficher." }))),
      el("div", { class: "choix-indicateur", role: "group", "aria-label": "Indicateur représenté sur la carte" }, r.boutonsIndicateur),
      r.carteRefs.cadre, r.carteRefs.legende);
    // graphiques
    const defs = definitionsRepartition();
    const panneaux = defs.map((def) => panneauGraphique({ id: def.id, classe: def.classe, titre: def.titre, sousTitre: def.sousTitre, hauteur: 240,
      option: (e) => optionRepartition(def, e), tableau: (e) => tableauRepartition(def, e) }));
    panneaux.push(panneauGraphique({ id: "accidents", classe: "p-accidents", titre: "Accidents avec piéton ou cycliste, par année",
      sousTitre: "Accidents corporels selon les usagers vulnérables impliqués", hauteur: 240,
      option: optionAccidents, tableau: tableauAccidents }));
    const velo = panneauGraphique({ id: "velo", classe: "p-velo", titre: "Aménagements cyclables par type",
      sousTitre: "Longueur de voie équipée d'un côté ou des deux, en km", hauteur: 280,
      note: "Source : Geovelo d'après OpenStreetMap (ODbL), extraction du 03/11/2026. Le double sens cyclable non matérialisé " +
        "(rue à sens unique ouverte aux vélos dans les deux sens, sans marquage) n'est pas un aménagement structurant.",
      option: optionVelo, tableau: tableauVelo });
    // voirie FICTIVE
    r.voirie = { segmente: el("div", { class: "segmente", role: "img" }), chiffres: el("dl", { class: "chiffres-fictifs" }), total: el("p", { class: "note" }) };
    const pVoirie = el("section", { class: "panneau p-voirie", "aria-labelledby": "titre-voirie" },
      el("p", { class: "bandeau-fictif", texte: S.FICTIF }),
      el("header", null, el("div", null, el("h3", { id: "titre-voirie", texte: "Priorités de travaux de voirie – " + S.FICTIF }),
        el("p", { class: "sous-titre", texte: "Linéaire de voies par niveau de priorité, en km. L'état des chaussées est simulé ; " +
          "seule la méthode de priorisation (besoin × enjeu) est démontrée." }))),
      r.voirie.segmente, r.voirie.chiffres, r.voirie.total,
      el("p", { class: "note", html: 'Carte correspondante : <a href="../cartes-imprimees/voirie_priorites_DONNEES_FICTIVES.pdf">priorités de voirie, ' +
        "DONNÉES FICTIVES – démonstration (PDF)</a>. Géométries des voies : Ville de Montreuil d'après l'APUR (Licence Ouverte 2.0)." }));
    // tableau des quartiers
    r.tableau = { thead: el("thead"), tbody: el("tbody"), tfoot: el("tfoot") };
    const pTableau = el("section", { class: "panneau p-tableau", "aria-labelledby": "titre-tableau" },
      el("header", null, el("div", null, el("h3", { id: "titre-tableau", texte: "Indicateurs par quartier" }),
        el("p", { class: "sous-titre", texte: "Cliquez sur un en-tête pour trier, sur un nom pour afficher le territoire." })),
        el("div", { class: "outils-tableau" }, el("button", { type: "button", class: "bouton-vue", texte: "Télécharger (CSV)", onclick: telechargerCsv }))),
      el("div", { class: "defilement" }, el("table", { class: "tableau-quartiers" },
        el("caption", { class: "visuellement-cache", texte: "Indicateurs des 14 quartiers de Montreuil et total communal" }),
        r.tableau.thead, r.tableau.tbody, r.tableau.tfoot)),
      el("p", { class: "note", texte: noteSommes() }));
    // méthode
    const pMethode = construireMethode();

    app.replaceChildren(
      el("header", { class: "entete" },
        el("div", null, el("h1", { texte: "Tableau de bord des quartiers" }), el("p", { texte: "Montreuil (93) · " + S.MENTION })),
        el("nav", { "aria-label": "Navigation" }, el("a", { href: "../", texte: "Portail" }), el("a", { href: "#methode", texte: "Méthode et sources" }))),
      filtres,
      el("main", { id: "contenu" },
        el("div", { class: "territoire" }, r.titre, r.sousTitreTerritoire),
        r.kpis,
        el("div", { class: "grille" }, pCarte, ...panneaux, velo, pVoirie, pTableau, pMethode)),
      el("footer", { class: "pied" },
        el("p", { class: "mention", texte: S.MENTION + " – ni la Ville de Montreuil ni Est Ensemble ne sont à l'origine de cette page." }),
        el("p", { texte: "Sources : INSEE (recensement 2023), IGN (BD TOPO, Admin Express, Plan IGN), L'Institut Paris Region (espaces verts, îlots de chaleur), " +
          "ministère chargé des Sports (Data ES), ONISR (BAAC 2021-2025), Geovelo et contributeurs OpenStreetMap, Ville de Montreuil (quartiers, voies)." }),
        el("p", { html: 'Licences : Licence Ouverte 2.0 (Etalab) et Open Database License (ODbL) selon les jeux, détaillées dans le ' +
          '<a href="../couches/catalogue.json">catalogue des couches</a>. Code sous licence MIT.' }),
        el("p", { texte: datesDonnees(D.donnees) })),
    );
    // carte et graphiques une fois dans le document
    r.carteRefs.cadre.querySelector(".nord").style.cssText = "position:absolute;left:10px;top:10px;z-index:2;line-height:0";
    for (const g of graphiques) {
      g.instance = echarts.init(g.conteneur, null, { renderer: "svg" });
      new ResizeObserver(() => g.instance.resize()).observe(g.conteneur);
    }
    refsGlobales = r;
    rendreLegendeCarte(r.carteRefs, quartiersGeo);
    creerCarte(r.carteRefs, quartiersGeo, communeGeo).catch((err) => {
      console.error(err);
      r.carteRefs.chargement.textContent = "La carte n'a pas pu être chargée : " + err.message;
    });
    return r;
  }

  function noteSommes() {
    const m = D.chiffres.get(0);
    const accQ = somme(D.quartiers, (e) => D.chiffres.get(e.id).acc);
    const kmQ = somme(D.quartiers, (e) => D.chiffres.get(e.id).km);
    const morceaux = [];
    if (accQ !== m.acc) morceaux.push(`${S.nombre(m.acc - accQ, 0)} accident${m.acc - accQ > 1 ? "s" : ""} localisé${m.acc - accQ > 1 ? "s" : ""} hors des limites des quartiers ` +
      `compte${m.acc - accQ > 1 ? "nt" : ""} dans le total communal (${S.nombre(m.acc, 0)}) mais dans aucun quartier (${S.nombre(accQ, 0)} au total)`);
    if (Math.abs(kmQ - m.km) >= 0.05) morceaux.push(`les limites des quartiers (Ville de Montreuil) et de la commune (IGN) ne coïncident pas exactement : ` +
      `les aménagements cyclables des quartiers totalisent ${S.nombre(kmQ, 1)} km contre ${S.nombre(m.km, 1)} km pour la commune`);
    return "La somme des quartiers peut différer du total communal : " + morceaux.join(" ; ") + ". Les pourcentages communaux portent sur toute la commune.";
  }

  function construireMethode() {
    const items = [
      ["Population", "Recensement 2023 de l'INSEE à l'IRIS, réparti sur les 18 447 bâtiments d'habitation de la BD TOPO (IGN) au prorata de leur surface de plancher."],
      ["Accès aux espaces verts", "Distance la plus courte sur le réseau piéton OpenStreetMap entre chaque bâtiment d'habitation et un espace vert public en accès libre " +
        "(L'Institut Paris Region). Le seuil de 300 m reprend l'indicateur d'accès de l'OMS Europe. Les entrées des parcs n'étant pas publiées, tout le contour compte comme accès."],
      ["Chaleur nocturne", "Aléa d'îlot de chaleur de nuit de L'Institut Paris Region (zones climatiques locales), attribué à chaque bâtiment d'habitation. " +
        "« Moyen ou fort » regroupe les classes 2 et 3."],
      ["Sport des 6-17 ans", "Distance à pied au plus proche équipement sportif de plein air en accès libre (Data ES, ministère chargé des Sports). Seuil de 500 m, " +
        "soit 7 à 10 minutes à pied pour un enfant. Gymnases et piscines sont exclus, leur accès étant encadré. Data ES est déclaratif."],
      ["Accidents", "Accidents corporels de 2021 à 2025 impliquant au moins un piéton ou un cycliste (BAAC, ONISR). Les victimes comptées sont les piétons et cyclistes " +
        "tués ou hospitalisés. Les BAAC sous-déclarent les chutes de cyclistes seuls et localisent les accidents avec une précision variable."],
      ["Aménagements cyclables", "Base nationale des aménagements cyclables (Geovelo, d'après OpenStreetMap), découpée exactement aux limites de la commune et des quartiers."],
      ["Carte", "Quatre classes par quartiles des 14 quartiers, rampe d'un seul bleu du clair au foncé. Fond Plan IGN v2 en gris, sans ses écritures, pour laisser lire les aplats."],
      ["Voirie – " + S.FICTIF, "L'état des chaussées, les interventions et les coûts sont simulés (graine 93048) pour démontrer la priorisation besoin × enjeu ; " +
        "les géométries des voies et les critères d'enjeu sont réels. Ces chiffres ne décrivent pas la voirie de Montreuil."],
    ];
    return el("section", { class: "panneau p-methode", id: "methode", "aria-labelledby": "titre-methode" },
      el("h3", { id: "titre-methode", texte: "Méthode et sources" }),
      el("dl", null, items.map(([t, d]) => el("div", null, el("dt", { texte: t }), el("dd", { texte: d })))),
      el("p", { class: "note", html: 'Chaîne de calcul : scripts SQL et Python du dépôt (<code>scripts/04_analyses</code>, <code>scripts/05_rendus</code>), ' +
        "vérifiée par un recalcul indépendant (42 contrôles). Couches téléchargeables : " +
        '<a href="../couches/">docs/couches</a>.' }));
  }

  /* ------------------------------------------------------------------ démarrage */
  async function demarrer() {
    const app = document.getElementById("app");
    const [donnees, quartiersGeo, communeGeo] = await Promise.all([
      S.charger("donnees.json"), S.charger("../couches/quartiers.geojson"), S.charger("../couches/commune_montreuil.geojson")]);
    D = preparer(donnees, quartiersGeo);
    construire(app, quartiersGeo, communeGeo);
    const lireAdresse = () => { const m = /quartier=(\d+)/.exec(location.hash); return m ? Number(m[1]) : 0; };
    choisir(lireAdresse(), true);
    window.addEventListener("hashchange", () => {
      if (!/^#?(quartier=\d+)?$/.test(location.hash)) return; // ancre interne (#methode) : sélection inchangée
      const id = lireAdresse(); if (id !== etat.id) choisir(id, true);
    });
  }
  demarrer().catch((err) => {
    console.error(err);
    document.getElementById("app").textContent = "Le tableau de bord n'a pas pu être chargé : " + err.message;
  });
})();
