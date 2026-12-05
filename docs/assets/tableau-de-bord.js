/* Tableau de bord des quartiers de Montreuil : carte MapLibre et graphiques ECharts.
   Données : tableau-de-bord/donnees.json, produit par scripts/05_rendus/02_export_web.py.
   Disposition : les chiffres clés servent d'onglets. La carte, le classement des quartiers et le détail du territoire
   suivent l'indicateur choisi ; le tableau complet, la voirie (DONNÉES FICTIVES) et la méthode sont repliés en bas.
   Couleurs validées avec validate_palette.js (voir JOURNAL.md, Phase 5 et revue du tableau de bord).
   Version : le paramètre ?v= du lien vers ce script (tableau-de-bord/index.html) est repris pour donnees.json.
   À changer, avec celui de la feuille de style, à chaque mise à jour : les navigateurs gardent sinon l'ancienne
   version en cache.
   Projet personnel – démonstration. Code sous licence MIT. */
(function () {
  "use strict";
  const S = window.SIG;
  const VERSION = new URL(document.currentScript.src).searchParams.get("v") || "";
  const GLYPHES = "https://data.geopf.fr/annexes/ressources/vectorTiles/fonts/{fontstack}/{range}.pbf";
  const C = {
    surface: "#2B2B2B", encre: "#F0EFEC", encre2: "#C3C2B7", encre3: "#A3A19A", grille: "#3D3D3A", axe: "#55554F",
    series: ["#3987e5", "#d95926", "#199e70"], // usagers des accidents (catégories 1 à 3), palette validée sur #2B2B2B
    repere: "#F0EFEC",                         // repère « Montreuil » : trait d'encre, pas une couleur de série
    relief: "rgba(255,255,255,0.5)",           // liseré des barres foncées sur le panneau sombre
    ordinal: ["#9ec5f4", "#5598e7", "#256abf"], horsPriorite: "#4A4A46",
  };
  // Une rampe séquentielle par indicateur, du clair au foncé (4 classes). Validées sur le fond de carte #F2F2F2
  // (validate_palette.js --ordinal : clarté croissante, écarts visibles, classe claire distincte du fond).
  const RAMPES = {
    ev: ["#62bb78", "#319751", "#197037", "#024b1f"],
    chaleur: ["#f38c48", "#d26707", "#a24e04", "#713401"],
    sport: ["#b396e8", "#926bcf", "#7044ac", "#4d267d"],
    accidents: ["#f98e88", "#e15151", "#b3222b", "#7c0213"],
    velo: ["#6da7ec", "#2a78d6", "#1c5cab", "#0d366b"],
  };
  const POLICE = '"Nunito Sans", system-ui, sans-serif';
  const ANNEES = [2021, 2022, 2023, 2024, 2025];
  const USAGERS = ["Piéton", "Cycliste", "Piéton et cycliste"];
  const ICONE_REPERE = "path://M0,0H3V20H0Z";
  const CHAINON = "#1A1A1A"; // chaînons manquants : tirets noirs, comme sur la carte A4 des tronçons candidats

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
      else if (k === "style") for (const [p, x] of Object.entries(v)) { if (p.startsWith("--")) e.style.setProperty(p, x); else e.style[p] = x; }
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
  const pluriel = (n, mot) => mot + (n > 1 ? "s" : "");
  const tri = new Intl.Collator("fr", { sensitivity: "base", numeric: true });
  const cleTrait = (couleur) => `<span style="display:inline-block;width:12px;height:3px;border-radius:2px;background:${couleur};vertical-align:middle;margin-right:7px"></span>`;
  function ecart(v, ref) {
    const d = arrondi(v, 1) - arrondi(ref, 1);
    if (Math.abs(d) < 0.05) return "au niveau de Montreuil";
    return `${S.nombre(Math.abs(d), 1)} ${pluriel(Math.abs(d) >= 2 ? 2 : 1, "point")} de ${d > 0 ? "plus" : "moins"} que Montreuil (${pc(ref)})`;
  }
  const CHEVRON = '<svg class="chevron" width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M4.5 7 9 11.5 13.5 7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';

  /* ------------------------------------------------------------------ données */
  let D; // données préparées
  const etat = { id: 0, indicateur: "ev", tri: { cle: "nom", sens: 1 } };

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
      const km2 = surface.get(e.id) / 100;
      return [e.id, {
        nom: e.nom, pop: e.population,
        ev: e.espaces_verts.part_acces_300m, ev1ha: e.espaces_verts.part_acces_1ha_300m,
        chaleur: e.chaleur.part_moyen_fort, chaleurForte: 100 * (ch["3"] || 0) / somme(Object.values(ch)),
        sport: e.sport.part_6_17_acces_500m, equip: e.sport.nb_equipements_libres,
        acc: nb, graves: somme(acc, (a) => a.tues_hospitalises), densiteAcc: nb / km2,
        km: somme(e.velo.km_par_categorie, (c) => c.km), kmStruct: e.velo.km_structurant, densiteVelo: e.velo.km_structurant / km2,
        chainons: e.velo.chainons.nb, chainonsKm: e.velo.chainons.km,
      }];
    }));
    return { donnees, parId, montreuil: parId.get(0), quartiers, infos, surface, chiffres };
  }

  const INDICATEURS = [
    { id: "ev", court: "Espaces verts", titre: "Habitants à 300 m ou moins d'un espace vert public", unite: "%", cle: "ev" },
    { id: "chaleur", court: "Chaleur nocturne", titre: "Habitants en îlot de chaleur nocturne moyen ou fort", unite: "%", cle: "chaleur" },
    { id: "sport", court: "Sport 6-17 ans", titre: "6-17 ans à 500 m ou moins d'un équipement sportif en accès libre", unite: "%", cle: "sport" },
    { id: "accidents", court: "Accidents", titre: "Accidents avec piéton ou cycliste 2021-2025, par km²", unite: "par km²", cle: "densiteAcc" },
    { id: "velo", court: "Vélo", titre: "Réseau cyclable structurant, en km par km²", unite: "km par km²", cle: "densiteVelo", traits: true },
  ].map((i) => Object.assign(i, { rampe: RAMPES[i.id] }));
  const indicateur = () => INDICATEURS.find((i) => i.id === etat.indicateur);
  const fmtInd = (ind, v) => (ind.unite === "%" ? pc(v) : S.nombre(v, 1) + " " + ind.unite);
  const fmtCourt = (ind, v) => (ind.unite === "%" ? pc(v) : S.nombre(v, 1));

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
  const ombreAxe = { type: "shadow", shadowStyle: { color: "rgba(255,255,255,0.05)" } };

  /* ------------------------------------------------------------------ classement des 14 quartiers */
  let lignesClassement = [];
  function optionClassement(ind) {
    const cl = classes(ind);
    lignesClassement = D.quartiers.map((q) => ({ id: q.id, nom: q.nom, v: D.chiffres.get(q.id)[ind.cle], classe: cl.parId.get(q.id) }))
      .sort((a, b) => b.v - a.v || tri.compare(a.nom, b.nom));
    const ref = D.chiffres.get(0)[ind.cle];
    const choisi = lignesClassement.find((l) => l.id === etat.id);
    const couleur = (l) => (ind.traits ? RAMPES.velo[1] : ind.rampe[l.classe]);
    return Object.assign(base(), {
      grid: { left: 10, right: 6, top: 4, bottom: 4, containLabel: true },
      xAxis: { type: "value", min: 0, max: (x) => x.max * 1.02, show: false },
      yAxis: [
        axeCategories(lignesClassement.map((l) => l.nom), { triggerEvent: true, axisLine: { show: false },
          axisLabel: { color: C.encre2, fontSize: 12.5, width: 170, overflow: "truncate", ellipsis: "…",
            formatter: (v) => (choisi && v === choisi.nom ? `{c|${v}}` : v), rich: { c: { color: C.encre, fontWeight: 800, fontSize: 12.5 } } } }),
        colonneValeurs(lignesClassement.map((l) => fmtCourt(ind, l.v))),
      ],
      tooltip: Object.assign({}, INFOBULLE, { trigger: "axis", axisPointer: ombreAxe,
        formatter: (ps) => {
          const l = lignesClassement[ps[0].dataIndex];
          let h = `<div><strong>${S.echapper(l.nom)}</strong></div><div>${cleTrait(couleur(l))}<strong>${fmtInd(ind, l.v)}</strong></div>`;
          h += `<div style="color:${C.encre2}">${l.id === etat.id ? "Cliquer pour revenir à la commune" : "Cliquer pour afficher le quartier"}</div>`;
          return h;
        } }),
      series: [{
        type: "bar", name: ind.court, barWidth: 13,
        data: lignesClassement.map((l) => ({ value: arrondi(l.v, 2), itemStyle: { color: couleur(l), borderRadius: [0, 3, 3, 0],
          borderColor: l.id === etat.id ? "#FFFFFF" : C.relief, borderWidth: l.id === etat.id ? 2 : 1 } })),
        emphasis: { itemStyle: { opacity: 0.85 } },
        markLine: { silent: true, symbol: "none", data: [{ xAxis: ref }], label: { show: false },
          lineStyle: { color: C.repere, width: 2, type: "solid" }, animation: false },
      }],
    });
  }
  function tableauClassement(ind) {
    const lignes = lignesClassement.map((l, i) => [String(i + 1), l.nom, fmtInd(ind, l.v)].concat(ind.traits ? [] : [`${l.classe + 1} sur 4`]));
    return { legende: `${ind.titre} – classement des 14 quartiers (Montreuil : ${fmtInd(ind, D.chiffres.get(0)[ind.cle])})`,
      entetes: ["Rang", "Quartier", ind.unite === "%" ? "Valeur (%)" : `Valeur (${ind.unite})`].concat(ind.traits ? [] : ["Classe sur la carte"]), lignes };
  }

  /* ------------------------------------------------------------------ détail : répartitions (barres + repère communal) */
  function definitionsRepartition() {
    const cl = D.donnees.classes;
    const sansNumero = (c) => c.replace(/^\d\.\s*/, "");
    return {
      ev: { titre: "Distance à pied à l'espace vert public le plus proche",
        sousTitre: "part des habitants par classe de distance sur le réseau piéton", effectif: "habitants",
        categories: cl.espaces_verts.map((c) => ({ cle: c, libelle: sansNumero(c) })), valeurs: (e) => e.espaces_verts.classes },
      chaleur: { titre: "Effet d'îlot de chaleur la nuit",
        sousTitre: "part des habitants selon l'aléa nocturne de leur îlot", effectif: "habitants",
        categories: ["-1", "1", "2", "3", "nd"].map((c) => ({ cle: c, libelle: c === "-1" || c === "nd" ? cl.chaleur[c] : "Effet " + cl.chaleur[c].toLowerCase() })),
        valeurs: (e) => e.chaleur.classes },
      sport: { titre: "Distance à pied à l'équipement sportif en accès libre",
        sousTitre: "part des 6-17 ans par classe de distance sur le réseau piéton", effectif: "jeunes de 6 à 17 ans",
        categories: cl.sport.map((c) => ({ cle: c, libelle: sansNumero(c) })), valeurs: (e) => e.sport.classes },
    };
  }
  function parts(def, e) {
    const v = def.valeurs(e);
    const tot = somme(Object.values(v));
    return def.categories.map((c) => ({ part: tot ? (100 * (v[c.cle] || 0)) / tot : 0, effectif: v[c.cle] || 0 }));
  }
  function optionRepartition(def, e, couleur) {
    const pe = parts(def, e);
    const comparer = e.id !== 0;
    const pm = comparer ? parts(def, D.montreuil) : null;
    const series = [{ name: e.nom, type: "bar", data: pe.map((p) => arrondi(p.part, 1)), barWidth: 14,
      itemStyle: { color: couleur, borderRadius: [0, 4, 4, 0] }, emphasis: { itemStyle: { opacity: 0.85 } } }];
    if (comparer) {
      series.push({ name: "Montreuil", type: "scatter", data: pm.map((p) => arrondi(p.part, 1)), symbol: "rect", symbolSize: [3, 24], z: 5,
        itemStyle: { color: C.repere }, emphasis: { scale: false } });
    }
    return Object.assign(base(), {
      grid: { left: 2, right: 6, top: comparer ? 32 : 6, bottom: 2, containLabel: true }, // containLabel compte aussi la colonne des valeurs
      legend: comparer ? legende([{ name: e.nom, icon: "roundRect" }, { name: "Montreuil", icon: ICONE_REPERE }]) : { show: false },
      xAxis: axeValeur((v) => v + " %", { min: 0, max: 100, interval: 50 }),
      yAxis: [axeCategories(def.categories.map((c) => c.libelle)), colonneValeurs(pe.map((p) => pc(p.part)))],
      tooltip: Object.assign({}, INFOBULLE, { trigger: "axis", axisPointer: ombreAxe,
        formatter: (ps) => {
          const i = ps[0].dataIndex;
          let h = `<div style="color:${C.encre2}">${S.echapper(def.categories[i].libelle)}</div>`;
          h += `<div>${cleTrait(couleur)}<strong>${pc(pe[i].part)}</strong> ${S.echapper(e.nom)}</div>`;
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

  /* ------------------------------------------------------------------ détail : accidents par année (barres empilées) */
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
      tooltip: Object.assign({}, INFOBULLE, { trigger: "axis", axisPointer: ombreAxe,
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

  /* ------------------------------------------------------------------ détail : aménagements cyclables par type */
  // barres aux couleurs des traits de la carte (domaine des catégories Geovelo, comme la carte web vélo)
  const categoriesVelo = (e) => [...e.velo.km_par_categorie].sort((a, b) => b.km - a.km);
  function optionVelo(e) {
    const cats = categoriesVelo(e);
    return Object.assign(base(), {
      grid: { left: 2, right: 6, top: 6, bottom: 2, containLabel: true },
      xAxis: axeValeur((v) => v + " km"),
      yAxis: [axeCategories(cats.map((c) => c.categorie), { axisLabel: { color: C.encre2, fontSize: 12.5, width: 160, overflow: "break", lineHeight: 15 } }),
        colonneValeurs(cats.map((c) => S.nombre(c.km, 1) + " km"))],
      tooltip: Object.assign({}, INFOBULLE, { trigger: "item",
        formatter: (p) => `<div style="color:${C.encre2}">${S.echapper(p.name)}</div><div>${cleTrait(cats[p.dataIndex].couleur)}<strong>${S.nombre(p.value, 1)} km</strong> ${S.echapper(e.nom)}</div>` }),
      series: [{ type: "bar", name: e.nom, barWidth: 12, emphasis: { itemStyle: { opacity: 0.85 } },
        data: cats.map((c) => ({ value: c.km, itemStyle: { color: c.couleur, borderRadius: [0, 4, 4, 0] } })) }],
    });
  }
  const tableauVelo = (e) => ({ legende: `Aménagements cyclables par type – ${e.nom}`, entetes: ["Type d'aménagement", "Longueur (km)"],
    lignes: categoriesVelo(e).map((c) => [c.categorie, S.nombre(c.km, 2)]) });

  function configDetail(ind) {
    if (ind.id === "accidents") return { titre: "Accidents avec piéton ou cycliste, par année",
      sousTitre: "accidents corporels selon les usagers vulnérables impliqués", option: optionAccidents, tableau: tableauAccidents };
    if (ind.id === "velo") return { titre: "Aménagements cyclables par type",
      sousTitre: "longueur de voie équipée d'un côté ou des deux, en km, aux couleurs de la carte", option: optionVelo, tableau: tableauVelo };
    const def = definitionsRepartition()[ind.id];
    return { titre: def.titre, sousTitre: def.sousTitre, option: (e) => optionRepartition(def, e, ind.rampe[0]), tableau: (e) => tableauRepartition(def, e) };
  }

  /* ------------------------------------------------------------------ panneaux à graphique (graphique ou tableau) */
  function panneauGraphique(id, classe, hauteur, avant) {
    const g = { titre: el("h3", { id: "titre-" + id }), sousTitre: el("p", { class: "sous-titre" }),
      conteneur: el("div", { class: "graphique", style: { height: hauteur + "px" }, role: "img" }),
      vueTableau: el("div", { class: "vue-tableau", hidden: true }), instance: null, tableau: null };
    g.bouton = el("button", { type: "button", class: "bouton-vue", "aria-pressed": "false", texte: "Tableau",
      title: "Afficher les valeurs sous forme de tableau", onclick: () => {
        const actif = g.bouton.getAttribute("aria-pressed") !== "true";
        g.bouton.setAttribute("aria-pressed", String(actif));
        g.bouton.textContent = actif ? "Graphique" : "Tableau";
        g.conteneur.hidden = actif; g.vueTableau.hidden = !actif;
        if (actif) remplirTableau(g.vueTableau, g.tableau());
        else g.instance.resize();
      } });
    g.section = el("section", { class: "panneau " + classe, "aria-labelledby": "titre-" + id },
      el("header", null, el("div", null, g.titre, g.sousTitre), g.bouton), avant || null, g.conteneur, g.vueTableau);
    return g;
  }
  function majPanneau(g, titre, sousTitre, option, tableau) {
    g.titre.textContent = titre;
    g.sousTitre.textContent = sousTitre;
    g.conteneur.setAttribute("aria-label", `${titre} – ${sousTitre}. Valeurs détaillées avec le bouton Tableau.`);
    g.tableau = tableau;
    g.instance.setOption(option, { notMerge: true });
    if (!g.vueTableau.hidden) remplirTableau(g.vueTableau, tableau());
  }
  function remplirTableau(cible, t) {
    cible.replaceChildren(el("table", null, el("caption", { texte: t.legende }),
      el("thead", null, el("tr", null, t.entetes.map((x) => el("th", { scope: "col", texte: x })))),
      el("tbody", null, t.lignes.map((l) => el("tr", null, l.map((x, i) => el(i ? "td" : "th", i ? null : { scope: "row" }, x)))))));
  }

  /* ------------------------------------------------------------------ tuiles : chiffres clés et choix de l'indicateur */
  function contenuTuile(ind, e) {
    const k = D.chiffres.get(e.id), m = D.chiffres.get(0), q = e.id !== 0;
    switch (ind.id) {
      case "ev": return { valeur: S.nombre(k.ev, 1), unite: "%", definition: "des habitants à 300 m ou moins d'un espace vert public",
        detail: q ? ecart(k.ev, m.ev) : `<strong>${pc(k.ev1ha)}</strong> pour un espace vert de 1 ha ou plus` };
      case "chaleur": return { valeur: S.nombre(k.chaleur, 1), unite: "%", definition: "des habitants en îlot de chaleur nocturne moyen ou fort",
        detail: q ? ecart(k.chaleur, m.chaleur) : `dont <strong>${pc(k.chaleurForte)}</strong> en effet fort` };
      case "sport": return { valeur: S.nombre(k.sport, 1), unite: "%", definition: "des 6-17 ans à 500 m ou moins d'un équipement sportif en accès libre",
        detail: (q ? ecart(k.sport, m.sport) + " · " : "") + `<strong>${S.nombre(k.equip, 0)}</strong> ${pluriel(k.equip, "équipement")} en accès libre` };
      case "accidents": return { valeur: S.nombre(k.acc, 0), unite: null, definition: "accidents avec piéton ou cycliste, 2021-2025",
        detail: `<strong>${S.nombre(k.graves, 0)}</strong> ${pluriel(k.graves, "piéton")} ou ${pluriel(k.graves, "cycliste")} ${pluriel(k.graves, "tué")} ou ${pluriel(k.graves, "hospitalisé")}` +
          (q ? ` · <strong>${pc((100 * k.acc) / m.acc)}</strong> des accidents de la commune` : "") };
      default: return { valeur: S.nombre(k.kmStruct, 1), unite: "km", definition: "de réseau cyclable structurant (pistes, bandes, voies vertes…)",
        detail: `<strong>${S.nombre(k.chainons, 0)}</strong> ${pluriel(k.chainons, "chaînon")} ${pluriel(k.chainons, "manquant")}` +
          (q ? ` · ${S.nombre(k.densiteVelo, 1)} km par km² (Montreuil : ${S.nombre(m.densiteVelo, 1)})` : ` (${S.nombre(k.chainonsKm, 1)} km)`) };
    }
  }
  function pastillesTuile(ind) {
    if (ind.traits) return el("span", { class: "pastilles", "aria-hidden": "true", html: '<svg width="30" height="12" viewBox="0 0 30 12"><path d="M1 3.5H29" stroke="#C84F44" stroke-width="2.5" stroke-linecap="round"/><path d="M1 9H29" stroke="#F0EFEC" stroke-width="2" stroke-dasharray="4 3"/></svg>' });
    return el("span", { class: "pastilles", "aria-hidden": "true" }, ind.rampe.map((c) => el("i", { style: { background: c } })));
  }
  function construireTuiles(r) {
    r.tuiles = INDICATEURS.map((ind) => {
      const t = { ind, valeur: el("span", { class: "valeur" }), definition: el("span", { class: "definition" }), detail: el("span", { class: "detail" }) };
      t.bouton = el("button", { type: "button", class: "tuile", "data-id": ind.id, "aria-pressed": "false", style: { "--teinte": ind.traits ? "#C84F44" : ind.rampe[1] },
        onclick: () => choisirIndicateur(ind.id) },
        el("span", { class: "tuile-tete" }, el("span", { texte: ind.court }), pastillesTuile(ind)), t.valeur, t.definition, t.detail);
      return t;
    });
    return el("div", { class: "indicateurs", role: "group", "aria-label": "Chiffres clés ; un clic choisit l'indicateur de la carte et du classement" },
      r.tuiles.map((t) => t.bouton));
  }
  function rendreTuiles(r, e) {
    for (const t of r.tuiles) {
      const c = contenuTuile(t.ind, e);
      t.valeur.replaceChildren(c.valeur, c.unite ? el("small", { texte: " " + c.unite }) : "");
      t.definition.textContent = c.definition;
      t.detail.innerHTML = c.detail; // chaînes composées par le script (nombres formatés), pas de texte des données
    }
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
    refs.resume.textContent = `${e.id ? e.nom : "Montreuil"} : ${S.nombre(v.p1_km, 1)} km en priorité 1 sur ${S.nombre(v.lineaire_km, 1)} km évalués · état des chaussées simulé`;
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
    { cle: "kmStruct", titre: "dont réseau structurant (km)", dec: 1 },
    { cle: "chainons", titre: "Chaînons manquants", dec: 0 },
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
  let carte = null, carteChargee = false, geoQuartiers = null;
  function geojsonQuartiers(cl) {
    return { type: "FeatureCollection", features: geoQuartiers.features.map((f) => ({ type: "Feature", geometry: f.geometry,
      properties: { id: f.properties.id, nom: f.properties.nom, classe: cl.parId.get(f.properties.id), v: cl.valeur.get(f.properties.id) } })) };
  }
  const pointsEtiquettes = () => ({ type: "FeatureCollection", features: geoQuartiers.features.map((f) => ({ type: "Feature",
    geometry: { type: "Point", coordinates: S.pointEtiquette(f.geometry) }, properties: { id: f.properties.id, nom: f.properties.nom } })) });
  const COUCHES_VELO = ["v-amenagements", "v-chainons-halo", "v-chainons"];
  const APAISE = ["DOUBLE_SENS", "AUTRE"]; // hors réseau structurant : traits plus fins

  async function creerCarte(refs, communeGeo) {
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
    style.sources.quartiers = { type: "geojson", data: geojsonQuartiers(classes(indicateur())),
      attribution: "Quartiers : Ville de Montreuil ; indicateurs : calcul du projet (sources en bas de page)" };
    style.sources.commune = { type: "geojson", data: communeGeo, attribution: "Limite communale : IGN Admin Express" };
    style.sources.masque = { type: "geojson", data: "../couches/masque_montreuil.geojson" };
    style.sources.etiquettes = { type: "geojson", data: pointsEtiquettes() };
    style.sources.amenagements = { type: "geojson", data: "../couches/amenagements_cyclables.geojson",
      attribution: "Aménagements cyclables : Geovelo, © contributeurs OpenStreetMap (ODbL)" };
    style.sources.chainons = { type: "geojson", data: "../couches/chainons_manquants.geojson" };
    const aucun = ["==", ["get", "id"], -1];
    const cache = { visibility: "none" };
    const largeur = (fin, epais) => ["interpolate", ["linear"], ["zoom"], 12, ["match", ["get", "categorie"], APAISE, fin, epais],
      15, ["match", ["get", "categorie"], APAISE, fin * 2, epais * 2]];
    style.layers.push(
      { id: "q-aplat", type: "fill", source: "quartiers", paint: { "fill-color": "#CCCCCC", "fill-opacity": 0.85 } },
      { id: "q-contour", type: "line", source: "quartiers", paint: { "line-color": "#FFFFFF", "line-width": 1.2 } },
      { id: "v-amenagements", type: "line", source: "amenagements", layout: Object.assign({ "line-cap": "round", "line-join": "round" }, cache),
        paint: { "line-color": ["get", "couleur"], "line-width": largeur(0.9, 2) } },
      { id: "v-chainons-halo", type: "line", source: "chainons", filter: ["in", ["get", "id"], ["literal", D.montreuil.velo.chainons.ids]], layout: cache,
        paint: { "line-color": "#FFFFFF", "line-width": ["interpolate", ["linear"], ["zoom"], 12, 4.5, 15, 8] } },
      { id: "v-chainons", type: "line", source: "chainons", filter: ["in", ["get", "id"], ["literal", D.montreuil.velo.chainons.ids]], layout: cache,
        paint: { "line-color": CHAINON, "line-width": ["interpolate", ["linear"], ["zoom"], 12, 2.2, 15, 4], "line-dasharray": [1.4, 0.9] } },
      { id: "masque", type: "fill", source: "masque", paint: { "fill-color": "#FFFFFF", "fill-opacity": 0.5 } },
      { id: "commune", type: "line", source: "commune", paint: { "line-color": "#1A1A1A", "line-width": 1.6 } },
      { id: "q-survol", type: "line", source: "quartiers", filter: aucun, paint: { "line-color": "#1A1A1A", "line-width": 2 } },
      { id: "q-choix-halo", type: "line", source: "quartiers", filter: aucun, paint: { "line-color": "#FFFFFF", "line-width": 7 } },
      { id: "q-choix", type: "line", source: "quartiers", filter: aucun, paint: { "line-color": "#1A1A1A", "line-width": 3.5 } },
      { id: "q-noms", type: "symbol", source: "etiquettes",
        layout: { "text-field": ["get", "nom"], "text-font": S.POLICE_CARTE, "text-size": ["interpolate", ["linear"], ["zoom"], 12, 10.5, 15, 14],
          "text-max-width": 7, "text-padding": 1, "text-line-height": 1.1 },
        paint: { "text-color": "#1A1A1A", "text-halo-color": "#FFFFFF", "text-halo-width": 1.6 } },
    );
    const emprise = S.emprise(geoQuartiers);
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
      peindreCarte(indicateur());
      majCarteSelection();
    });
    carte.on("error", (ev) => console.warn("Carte :", ev && ev.error ? ev.error.message : ev));
    // la carte suit la largeur de sa colonne (changement d'indicateur, fenêtre redimensionnée)
    new ResizeObserver(() => carte.resize()).observe(refs.carte);
    let survol = null;
    const quitter = () => { survol = null; carte.getCanvas().style.cursor = ""; carte.setFilter("q-survol", aucun); refs.infobulle.hidden = true; };
    carte.on("mousemove", "q-aplat", (ev) => {
      const p = ev.features[0].properties;
      carte.getCanvas().style.cursor = "pointer";
      if (survol !== p.id) { survol = p.id; carte.setFilter("q-survol", ["==", ["get", "id"], p.id]); }
      const ind = indicateur();
      refs.infobulle.replaceChildren(el("strong", { texte: p.nom }), el("span", { texte: ind.titre + " : " }), fmtInd(ind, p.v),
        el("br"), el("span", { texte: p.id === etat.id ? "Cliquer pour revenir à la commune" : "Cliquer pour afficher le quartier" }));
      refs.infobulle.hidden = false;
      const l = refs.cadre.clientWidth, h = refs.cadre.clientHeight, b = refs.infobulle;
      b.style.left = Math.min(ev.point.x + 14, l - b.offsetWidth - 6) + "px";
      b.style.top = Math.min(ev.point.y + 14, h - b.offsetHeight - 6) + "px";
    });
    carte.on("mouseleave", "q-aplat", quitter);
    carte.on("click", "q-aplat", (ev) => { const id = ev.features[0].properties.id; choisir(id === etat.id ? 0 : id); });
  }
  // aplats colorés par classe pour les quatre indicateurs ; pour le vélo, quartiers vides et réseau en traits
  function peindreCarte(ind) {
    if (!carteChargee) return;
    carte.getSource("quartiers").setData(geojsonQuartiers(classes(ind)));
    const r = ind.rampe;
    // pour le vélo, l'aplat devient transparent sans changer de couleur (pas d'éclair bleu pendant la transition)
    if (!ind.traits) carte.setPaintProperty("q-aplat", "fill-color", ["match", ["get", "classe"], 0, r[0], 1, r[1], 2, r[2], 3, r[3], "#CCCCCC"]);
    carte.setPaintProperty("q-aplat", "fill-opacity", ind.traits ? 0 : 0.85);
    carte.setPaintProperty("q-contour", "line-color", ind.traits ? "#8C8B85" : "#FFFFFF");
    for (const id of COUCHES_VELO) carte.setLayoutProperty(id, "visibility", ind.traits ? "visible" : "none");
  }
  function majCarteSelection() {
    if (!carteChargee) return;
    const f = ["==", ["get", "id"], etat.id || -1];
    carte.setFilter("q-choix-halo", f);
    carte.setFilter("q-choix", f);
  }
  function rendreLegendeCarte(refs, ind) {
    const selection = el("li", { class: "selection" }, el("i"), "Quartier affiché");
    if (ind.traits) {
      refs.legende.replaceChildren(
        el("ul", null, D.montreuil.velo.km_par_categorie.map((c) => el("li", null, el("i", { class: "trait", style: { "--c": c.couleur } }), c.categorie)),
          el("li", null, el("i", { class: "trait chainon" }), "Chaînon manquant"), selection),
        el("p", { class: "note-legende", texte: "Aménagements : Geovelo d'après OpenStreetMap (ODbL), extraction du 03/11/2026 ; traits fins pour le double sens " +
          "non matérialisé et les autres aménagements, hors réseau structurant. Chaînons manquants : liaisons à créer entre deux réseaux structurants " +
          "disjoints (calcul du projet), qui touchent la commune. Hors de Montreuil, la carte est atténuée." }));
      return;
    }
    const cl = classes(ind);
    const plage = (p) => (p[0] === p[1] ? fmtCourt(ind, p[0]) : `${S.nombre(p[0], 1)} à ${fmtCourt(ind, p[1])}`);
    refs.legende.replaceChildren(
      el("ul", null, cl.plages.map((p, i) => (p ? el("li", null, el("i", { style: { background: ind.rampe[i] } }),
        `${plage(p)} (${cl.effectifs[i]})`) : null)), selection),
      el("p", { class: "note-legende", texte: (ind.unite === "%" ? "" : `Valeurs en ${ind.unite}. `) +
        "Classes par quartiles : 3 ou 4 quartiers chacune (effectif entre parenthèses). La carte montre le rang ; les valeurs sont dans le classement." +
        (ind.id === "accidents" ? " Les accidents sont rapportés à la surface du quartier : un nombre brut ne se représente pas en aplats." : "") }));
  }

  /* ------------------------------------------------------------------ sélection : territoire et indicateur */
  let R = null; // références de la page
  const entite = () => D.parId.get(etat.id);
  function rendreIndicateur() {
    const ind = indicateur(), e = entite();
    R.tuiles.forEach((t) => t.bouton.setAttribute("aria-pressed", String(t.ind.id === ind.id)));
    R.sousTitreCarte.textContent = ind.titre + (ind.traits ? " : réseau et chaînons manquants." : ". Plus la couleur est foncée, plus la valeur est élevée.");
    peindreCarte(ind);
    rendreLegendeCarte(R.carteRefs, ind);
    majPanneau(R.classement, "Classement des 14 quartiers",
      `${ind.titre}. Trait clair : Montreuil (${fmtInd(ind, D.chiffres.get(0)[ind.cle])}).`, optionClassement(ind), () => tableauClassement(ind));
    const d = configDetail(ind);
    majPanneau(R.detail, d.titre, `${e.id ? e.nom : "Montreuil"} · ${d.sousTitre}`, d.option(e), () => d.tableau(entite()));
  }
  function choisirIndicateur(id) {
    etat.indicateur = id;
    rendreIndicateur();
  }
  function choisir(id, depuisAdresse) {
    if (!D.parId.has(id)) id = 0;
    etat.id = id;
    const e = entite(), k = D.chiffres.get(id), m = D.chiffres.get(0);
    R.select.value = String(id);
    R.reinit.hidden = id === 0;
    const info = D.infos.get(id);
    R.titre.textContent = id === 0 ? "Montreuil" : e.nom;
    R.sousTitreTerritoire.textContent = id === 0
      ? `Ensemble de la commune · Seine-Saint-Denis (93048) · 14 quartiers · ${S.nombre(k.pop, 0)} habitants (2023)`
      : `Quartier · ${S.nombre(info.surface_ha, 0)} ha · ${info.antenne} · ${S.nombre(k.pop, 0)} habitants (2023), ${pc((100 * k.pop) / m.pop)} de la commune`;
    document.title = (id === 0 ? "" : e.nom + " – ") + "Tableau de bord des quartiers de Montreuil";
    rendreTuiles(R, e);
    rendreIndicateur();
    rendreVoirie(R.voirie, e);
    rendreTableau(R.tableau);
    majCarteSelection();
    if (!depuisAdresse) history.replaceState(null, "", id ? "#quartier=" + id : location.pathname + location.search);
  }

  /* ------------------------------------------------------------------ blocs repliables du bas de page */
  function repli(id, classe, titre, resume, corps, avantTitre) {
    return el("details", { class: "repli " + classe, id },
      el("summary", null, avantTitre || null, el("span", { class: "repli-titre" }, el("h3", { texte: titre }), resume), el("span", { html: CHEVRON })),
      el("div", { class: "repli-corps" }, corps));
  }

  /* ------------------------------------------------------------------ construction de la page */
  function construire(app, communeGeo) {
    const r = {};
    // territoire
    r.select = el("select", { id: "choix-territoire", onchange: (ev) => choisir(Number(ev.target.value)) },
      el("option", { value: "0", texte: "Montreuil – ensemble de la commune" }),
      el("optgroup", { label: "Quartiers" }, D.quartiers.map((q) => el("option", { value: String(q.id), texte: q.nom }))));
    r.reinit = el("button", { type: "button", class: "bouton-clair", texte: "Revenir à la commune", hidden: true, onclick: () => choisir(0) });
    r.titre = el("h2", { id: "titre-territoire" });
    r.sousTitreTerritoire = el("p");
    const territoire = el("div", { class: "territoire" },
      el("div", null, r.titre, r.sousTitreTerritoire),
      el("div", { class: "filtres", role: "group", "aria-label": "Choix du territoire" },
        el("label", { for: "choix-territoire", texte: "Territoire" }), r.select, r.reinit));
    const tuiles = construireTuiles(r);
    // carte
    r.sousTitreCarte = el("p", { class: "sous-titre" });
    r.carteRefs = { carte: el("div", { id: "carte", role: "region", "aria-label": "Carte des quartiers de Montreuil" }),
      chargement: el("div", { class: "chargement-carte", texte: "Chargement de la carte…" }),
      infobulle: el("div", { class: "infobulle-carte", hidden: true, "aria-hidden": "true" }),
      legende: el("div", { class: "legende-carte" }) };
    r.carteRefs.cadre = el("div", { class: "cadre-carte" }, r.carteRefs.chargement, r.carteRefs.carte, r.carteRefs.infobulle,
      el("div", { class: "nord", "aria-hidden": "true", html: '<svg width="26" height="34" viewBox="0 0 26 34"><path d="M13 3 L20 24 L13 19 L6 24 Z" fill="#1A1A1A" stroke="#FFFFFF" stroke-width="1.5" stroke-linejoin="round"/><text x="13" y="33" text-anchor="middle" font-size="10" font-weight="800" fill="#1A1A1A" stroke="#FFFFFF" stroke-width="2.5" paint-order="stroke" font-family="Nunito Sans, sans-serif">N</text></svg>' }));
    const pCarte = el("section", { class: "panneau p-carte", "aria-labelledby": "titre-carte" },
      el("header", null, el("div", null, el("h3", { id: "titre-carte", texte: "Carte des quartiers" }), r.sousTitreCarte)),
      r.carteRefs.cadre, r.carteRefs.legende);
    // classement et détail
    r.classement = panneauGraphique("classement", "p-classement", 322);
    r.detail = panneauGraphique("detail", "p-detail", 232);
    const colonne = el("div", { class: "colonne" }, r.classement.section, r.detail.section);
    // tableau des quartiers (replié)
    r.tableau = { thead: el("thead"), tbody: el("tbody"), tfoot: el("tfoot") };
    const pTableau = repli("tableau", "p-tableau", "Indicateurs des 14 quartiers",
      el("p", { texte: "Tous les indicateurs côte à côte : tri par colonne, choix du quartier, téléchargement (CSV)." }), [
        el("div", { class: "outils-tableau" },
          el("p", { class: "sous-titre", texte: "Cliquez sur un en-tête pour trier, sur un nom pour afficher le territoire." }),
          el("button", { type: "button", class: "bouton-vue", texte: "Télécharger (CSV)", onclick: telechargerCsv })),
        el("div", { class: "defilement" }, el("table", { class: "tableau-quartiers" },
          el("caption", { class: "visuellement-cache", texte: "Indicateurs des 14 quartiers de Montreuil et total communal" }),
          r.tableau.thead, r.tableau.tbody, r.tableau.tfoot)),
        el("p", { class: "note", texte: noteSommes() })]);
    // voirie FICTIVE (repliée ; la mention reste visible dans le titre replié)
    r.voirie = { segmente: el("div", { class: "segmente", role: "img" }), chiffres: el("dl", { class: "chiffres-fictifs" }),
      total: el("p", { class: "note" }), resume: el("p") };
    const pVoirie = repli("voirie", "p-voirie", "Priorités de travaux de voirie – " + S.FICTIF, r.voirie.resume, [
      el("p", { class: "bandeau-fictif", texte: S.FICTIF }),
      el("p", { class: "sous-titre", texte: "Linéaire de voies par niveau de priorité, en km. L'état des chaussées est simulé ; " +
        "seule la méthode de priorisation (besoin × enjeu) est démontrée." }),
      r.voirie.segmente, r.voirie.chiffres, r.voirie.total,
      el("p", { class: "note", html: 'Carte correspondante : <a href="../cartes-imprimees/voirie_priorites_DONNEES_FICTIVES.pdf">priorités de voirie, ' +
        "DONNÉES FICTIVES – démonstration (PDF)</a>. Géométries des voies : Ville de Montreuil d'après l'APUR (Licence Ouverte 2.0)." })],
      el("span", { class: "etiquette-fictif", texte: "Fictif" }));
    // méthode (repliée)
    const pMethode = construireMethode();
    const ouvrirMethode = () => { pMethode.open = true; };

    app.replaceChildren(
      el("header", { class: "entete" },
        el("div", null, el("h1", { texte: "Tableau de bord des quartiers" }), el("p", { texte: "Montreuil (93) · " + S.MENTION })),
        el("nav", { "aria-label": "Navigation" }, el("a", { href: "../", texte: "Portail" }),
          el("a", { href: "#methode", texte: "Méthode et sources", onclick: ouvrirMethode }))),
      el("main", { id: "contenu" },
        territoire, tuiles,
        el("div", { class: "grille" }, pCarte, colonne),
        el("div", { class: "replis" }, pTableau, pVoirie, pMethode)),
      el("footer", { class: "pied" },
        el("p", { class: "mention", texte: S.MENTION + " – ni la Ville de Montreuil ni Est Ensemble ne sont à l'origine de cette page." }),
        el("p", { texte: "Sources : INSEE (recensement 2023), IGN (BD TOPO, Admin Express, Plan IGN), L'Institut Paris Region (espaces verts, îlots de chaleur), " +
          "ministère chargé des Sports (Data ES), ONISR (BAAC 2021-2025), Geovelo et contributeurs OpenStreetMap, Ville de Montreuil (quartiers, voies)." }),
        el("p", { html: 'Licences : Licence Ouverte 2.0 (Etalab) et Open Database License (ODbL) selon les jeux, détaillées dans le ' +
          '<a href="../couches/catalogue.json">catalogue des couches</a>. Code sous licence MIT.' }),
        el("p", { texte: datesDonnees(D.donnees) })),
    );
    if (location.hash === "#methode") ouvrirMethode();
    // carte et graphiques une fois dans le document
    r.carteRefs.cadre.querySelector(".nord").style.cssText = "position:absolute;left:10px;top:10px;z-index:2;line-height:0";
    for (const g of [r.classement, r.detail]) {
      g.instance = echarts.init(g.conteneur, null, { renderer: "svg" });
      new ResizeObserver(() => g.instance.resize()).observe(g.conteneur);
    }
    // un clic sur une barre ou un nom du classement affiche le quartier
    r.classement.instance.on("click", (p) => {
      const l = p.componentType === "series" ? lignesClassement[p.dataIndex]
        : p.componentType === "yAxis" ? lignesClassement.find((x) => x.nom === p.value) : null;
      if (l) choisir(l.id === etat.id ? 0 : l.id);
    });
    R = r;
    creerCarte(r.carteRefs, communeGeo).catch((err) => {
      console.error(err);
      r.carteRefs.chargement.textContent = "La carte n'a pas pu être chargée : " + err.message;
    });
    return r;
  }

  function noteSommes() {
    const m = D.chiffres.get(0);
    const accQ = somme(D.quartiers, (e) => D.chiffres.get(e.id).acc);
    const kmQ = somme(D.quartiers, (e) => D.chiffres.get(e.id).km);
    const chQ = somme(D.quartiers, (e) => D.chiffres.get(e.id).chainons);
    const morceaux = [];
    if (accQ !== m.acc) morceaux.push(`${S.nombre(m.acc - accQ, 0)} accident${m.acc - accQ > 1 ? "s" : ""} localisé${m.acc - accQ > 1 ? "s" : ""} hors des limites des quartiers ` +
      `compte${m.acc - accQ > 1 ? "nt" : ""} dans le total communal (${S.nombre(m.acc, 0)}) mais dans aucun quartier (${S.nombre(accQ, 0)} au total)`);
    if (Math.abs(kmQ - m.km) >= 0.05) morceaux.push(`les limites des quartiers (Ville de Montreuil) et de la commune (IGN) ne coïncident pas exactement : ` +
      `les aménagements cyclables des quartiers totalisent ${S.nombre(kmQ, 1)} km contre ${S.nombre(m.km, 1)} km pour la commune`);
    if (chQ !== m.chainons) morceaux.push(`un chaînon manquant à cheval sur deux quartiers compte dans chacun (${S.nombre(chQ, 0)} au total des quartiers, ` +
      `${S.nombre(m.chainons, 0)} pour la commune)`);
    return "La somme des quartiers peut différer du total communal : " + morceaux.join(" ; ") + ". Les pourcentages communaux portent sur toute la commune.";
  }

  function construireMethode() {
    const items = [
      ["Population", "Recensement 2023 de l'INSEE à l'IRIS, réparti sur les 18 447 bâtiments d'habitation de la BD TOPO (IGN) au prorata de leur surface de plancher."],
      ["Accès aux espaces verts", "Distance la plus courte sur le réseau piéton OpenStreetMap entre chaque bâtiment d'habitation et un espace vert public en accès libre " +
        "(L'Institut Paris Region). Le seuil de 300 m reprend la distance de l'indicateur de l'OMS Europe (un espace vert de 0,5 à 1 ha à 300 m à vol d'oiseau), " +
        "mesurée ici à pied. Les entrées des parcs n'étant pas publiées, tout le contour compte comme accès."],
      ["Chaleur nocturne", "Aléa d'îlot de chaleur de nuit de L'Institut Paris Region (zones climatiques locales), attribué à chaque bâtiment d'habitation. " +
        "« Moyen ou fort » regroupe les classes 2 et 3."],
      ["Sport des 6-17 ans", "Distance à pied au plus proche équipement sportif de plein air en accès libre (Data ES, ministère chargé des Sports). Seuil de 500 m, " +
        "soit 7 à 10 minutes à pied pour un enfant. Gymnases et piscines sont exclus, leur accès étant encadré. Data ES est déclaratif."],
      ["Accidents", "Accidents corporels de 2021 à 2025 impliquant au moins un piéton ou un cycliste (BAAC, ONISR). Les victimes comptées sont les piétons et cyclistes " +
        "tués ou hospitalisés. Les BAAC sous-déclarent les chutes de cyclistes seuls et localisent les accidents avec une précision variable."],
      ["Vélo", "Base nationale des aménagements cyclables (Geovelo, d'après OpenStreetMap), découpée exactement aux limites de la commune et des quartiers. " +
        "Réseau structurant : pistes, bandes, couloirs bus-vélo, voies vertes, vélorues et aménagements mixtes, comme dans l'analyse de continuité ; " +
        "le double sens cyclable non matérialisé n'en fait pas partie. Chaînons manquants : liaisons de 300 m au plus à créer entre deux réseaux " +
        "structurants disjoints, comptés s'ils touchent le territoire."],
      ["Carte", "Quatre classes par quartiles des 14 quartiers, avec une rampe d'une seule teinte par indicateur, du clair au foncé : vert pour les espaces verts, " +
        "orange pour la chaleur, violet pour le sport, rouge pour les accidents. Vélo : traits aux couleurs des types d'aménagement et chaînons manquants en tirets. " +
        "Fond Plan IGN v2 en gris, sans ses écritures, pour laisser lire les aplats."],
      ["Voirie – " + S.FICTIF, "L'état des chaussées, les interventions et les coûts sont simulés (graine 93048) pour démontrer la priorisation besoin × enjeu ; " +
        "les géométries des voies et les critères d'enjeu sont réels. Ces chiffres ne décrivent pas la voirie de Montreuil."],
    ];
    return repli("methode", "p-methode", "Méthode et sources", el("p", { texte: "Définition de chaque indicateur, sources et limites." }), [
      el("dl", null, items.map(([t, d]) => el("div", null, el("dt", { texte: t }), el("dd", { texte: d })))),
      el("p", { class: "note", html: 'Chaîne de calcul : scripts SQL et Python du dépôt (<code>scripts/04_analyses</code>, <code>scripts/05_rendus</code>), ' +
        "vérifiée par un recalcul indépendant (42 contrôles). Couches téléchargeables : " +
        '<a href="../couches/">docs/couches</a>.' })]);
  }

  /* ------------------------------------------------------------------ démarrage */
  async function demarrer() {
    const app = document.getElementById("app");
    const [donnees, quartiersGeo, communeGeo] = await Promise.all([
      S.charger("donnees.json" + (VERSION ? "?v=" + VERSION : "")), S.charger("../couches/quartiers.geojson"), S.charger("../couches/commune_montreuil.geojson")]);
    geoQuartiers = quartiersGeo;
    D = preparer(donnees, quartiersGeo);
    construire(app, communeGeo);
    const lireAdresse = () => { const m = /quartier=(\d+)/.exec(location.hash); return m ? Number(m[1]) : 0; };
    choisir(lireAdresse(), true);
    window.addEventListener("hashchange", () => {
      if (location.hash === "#methode") { document.getElementById("methode").open = true; return; }
      if (!/^#?(quartier=\d+)?$/.test(location.hash)) return; // autre ancre interne : sélection inchangée
      const id = lireAdresse(); if (id !== etat.id) choisir(id, true);
    });
  }
  demarrer().catch((err) => {
    console.error(err);
    document.getElementById("app").textContent = "Le tableau de bord n'a pas pu être chargé : " + err.message;
  });
})();
