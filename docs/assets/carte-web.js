/* Application cartographique web générique (MapLibre GL 5).
   Organisation du gabarit observé : bandeau de couleur, recherche d'adresse, quatre outils repliables (Légende,
   Couches, Mesure, Export), fenêtre d'accueil, carte de situation, échelle, nord et attributions.
   Chaque page (docs/cartes/<application>/index.html) appelle CarteWeb.demarrer(configuration).
   Titres, licences et attributions des couches viennent de docs/couches/catalogue.json.
   Projet personnel – démonstration. Code sous licence MIT. */
(function () {
  "use strict";
  const SIG = window.SIG;
  const RACINE = "../../";
  const NS = "http://www.w3.org/2000/svg";
  const GLYPHES = "https://data.geopf.fr/annexes/ressources/vectorTiles/fonts/{fontstack}/{range}.pbf";
  const WMTS = "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&TILEMATRIXSET=PM" +
    "&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&STYLE=normal";
  const FONDS = [
    { id: "attenue", libelle: "Plan IGN atténué" },
    { id: "gris", libelle: "Plan IGN gris" },
    { id: "standard", libelle: "Plan IGN standard" },
    { id: "ortho", libelle: "Photographies aériennes IGN" },
  ];
  const ICONES = {
    legende: '<path fill="currentColor" d="M3 5h4v4H3zM9 6h12v2H9zM3 11h4v4H3zM9 12h12v2H9zM3 17h4v4H3zM9 18h12v2H9z"/>',
    couches: '<path fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" d="M12 3 2 8l10 5 10-5zM2 12.5l10 5 10-5M2 17l10 5 10-5"/>',
    mesure: '<path fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" d="M3 17 17 3l4 4L7 21zM7.5 12.5l2 2M10.5 9.5l2 2M13.5 6.5l2 2"/>',
    export: '<path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 3v12m-5-5 5 5 5-5M4 20h16"/>',
    fermer: '<path stroke="currentColor" stroke-width="2.2" stroke-linecap="round" d="M6 6l12 12M18 6 6 18"/>',
    loupe: '<circle cx="10" cy="10" r="6" fill="none" stroke="#606060" stroke-width="2"/><path d="m15 15 5 5" stroke="#606060" stroke-width="2" stroke-linecap="round"/>',
    accueil: '<path fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" d="M4 11 12 4l8 7v9h-5v-6H9v6H4z"/>',
    replier: '<path fill="none" stroke="#333" stroke-width="2" stroke-linecap="round" d="m8 8 8 8M16 9v7H9"/>',
    deplier: '<path fill="none" stroke="#333" stroke-width="2" stroke-linecap="round" d="m16 16-8-8M8 15V8h7"/>',
  };

  /* ------------------------------------------------------------------ utilitaires DOM */
  function el(tag, attrs, ...enfants) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === false || v === null || v === undefined) continue;
      if (k === "class") e.className = v;
      else if (k === "html") e.innerHTML = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : v);
    }
    for (const c of enfants.flat()) {
      if (c === null || c === undefined || c === false) continue;
      e.append(c.nodeType ? c : document.createTextNode(String(c)));
    }
    return e;
  }
  function icone(nom, taille) {
    const s = taille || 22;
    const span = el("span", { "aria-hidden": "true" });
    span.innerHTML = `<svg width="${s}" height="${s}" viewBox="0 0 24 24" focusable="false">${ICONES[nom]}</svg>`;
    return span.firstChild;
  }
  function licenceCourte(c) { return c.code_licence === "ODBL" ? "ODbL 1.0" : "Licence Ouverte 2.0"; }
  function taille(octets) { return octets < 1e6 ? SIG.nombre(Math.max(1, octets / 1000), 0) + " Ko" : SIG.nombre(octets / 1e6, 1) + " Mo"; }
  function datesFr(t) { return String(t).replace(/(\d{4})-(\d{2})-(\d{2})/g, "$3/$2/$1"); }

  /* ------------------------------------------------------------------ pictogrammes de légende (SVG et canevas) */
  function picto(e) {
    const s = document.createElementNS(NS, "svg");
    s.setAttribute("width", "30"); s.setAttribute("height", "18"); s.setAttribute("aria-hidden", "true");
    const f = (tag, a) => { const n = document.createElementNS(NS, tag); for (const k in a) n.setAttribute(k, a[k]); s.append(n); };
    if (e.forme === "ligne") {
      f("line", { x1: 2, y1: 9, x2: 28, y2: 9, stroke: e.couleur, "stroke-width": e.epaisseur || 3,
        "stroke-dasharray": e.tirets ? e.tirets.map((v) => v * (e.epaisseur || 3)).join(" ") : "none" });
    } else if (e.forme === "cercle" || e.forme === "anneau") {
      f("circle", { cx: 15, cy: 9, r: e.rayon || 5, fill: e.forme === "anneau" ? "none" : e.couleur,
        stroke: e.contour || e.couleur, "stroke-width": e.forme === "anneau" ? 2 : 1.2 });
    } else {
      f("rect", { x: 2, y: 2, width: 26, height: 14, fill: e.couleur || "none", "fill-opacity": e.opacite === undefined ? 1 : e.opacite,
        stroke: e.contour || "none", "stroke-width": e.contourEpaisseur || 1,
        "stroke-dasharray": e.contourTirets ? e.contourTirets.join(" ") : "none" });
    }
    return s;
  }
  function pictoCanevas(ctx, e, x, y, k) {
    ctx.save();
    if (e.forme === "ligne") {
      ctx.strokeStyle = e.couleur; ctx.lineWidth = (e.epaisseur || 3) * k;
      ctx.setLineDash(e.tirets ? e.tirets.map((v) => v * (e.epaisseur || 3) * k) : []);
      ctx.beginPath(); ctx.moveTo(x + 2 * k, y + 9 * k); ctx.lineTo(x + 28 * k, y + 9 * k); ctx.stroke();
    } else if (e.forme === "cercle" || e.forme === "anneau") {
      ctx.beginPath(); ctx.arc(x + 15 * k, y + 9 * k, (e.rayon || 5) * k, 0, 2 * Math.PI);
      if (e.forme === "cercle") { ctx.fillStyle = e.couleur; ctx.fill(); }
      ctx.strokeStyle = e.contour || e.couleur; ctx.lineWidth = (e.forme === "anneau" ? 2 : 1.2) * k; ctx.stroke();
    } else {
      if (e.couleur) { ctx.globalAlpha = e.opacite === undefined ? 1 : e.opacite; ctx.fillStyle = e.couleur; ctx.fillRect(x + 2 * k, y + 2 * k, 26 * k, 14 * k); }
      ctx.globalAlpha = 1;
      if (e.contour) {
        ctx.strokeStyle = e.contour; ctx.lineWidth = (e.contourEpaisseur || 1) * k;
        ctx.setLineDash(e.contourTirets ? e.contourTirets.map((v) => v * k) : []);
        ctx.strokeRect(x + 2 * k, y + 2 * k, 26 * k, 14 * k);
      }
    }
    ctx.restore();
  }

  /* ------------------------------------------------------------------ géodésie (sphère de rayon moyen) */
  const R = 6371008.8;
  const rad = (d) => (d * Math.PI) / 180;
  function distance(a, b) {
    const dp = rad(b[1] - a[1]), dl = rad(b[0] - a[0]);
    const h = Math.sin(dp / 2) ** 2 + Math.cos(rad(a[1])) * Math.cos(rad(b[1])) * Math.sin(dl / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(h));
  }
  function longueur(points) { let s = 0; for (let i = 1; i < points.length; i++) s += distance(points[i - 1], points[i]); return s; }
  function aire(points) { // anneau non fermé, formule de l'excès sphérique (comme turf.area)
    let t = 0;
    for (let i = 0; i < points.length; i++) {
      const p1 = points[i], p2 = points[(i + 1) % points.length];
      t += rad(p2[0] - p1[0]) * (2 + Math.sin(rad(p1[1])) + Math.sin(rad(p2[1])));
    }
    return Math.abs((t * R * R) / 2);
  }
  function texteLongueur(m) { return m < 1000 ? SIG.nombre(m, 0) + " m" : SIG.nombre(m / 1000, 2) + " km"; }
  function texteAire(m2) {
    if (m2 < 10000) return SIG.nombre(m2, 0) + " m²";
    if (m2 < 1e6) return SIG.nombre(m2 / 10000, 2) + " ha";
    return SIG.nombre(m2 / 1e6, 2) + " km²";
  }
  function milieu(coords) { // point au milieu (en longueur) d'une ligne
    const total = longueur(coords); let fait = 0;
    for (let i = 1; i < coords.length; i++) {
      const d = distance(coords[i - 1], coords[i]);
      if (fait + d >= total / 2 && d > 0) {
        const t = (total / 2 - fait) / d;
        return [coords[i - 1][0] + t * (coords[i][0] - coords[i - 1][0]), coords[i - 1][1] + t * (coords[i][1] - coords[i - 1][1])];
      }
      fait += d;
    }
    return coords[0];
  }

  /* ================================================================== application */
  async function demarrer(cfg) {
    document.documentElement.style.setProperty("--theme", cfg.theme);
    const catalogue = await SIG.charger(RACINE + "couches/catalogue.json");
    const fiche = Object.fromEntries(catalogue.couches.map((c) => [c.id, c]));
    const commune = await SIG.charger(RACINE + "couches/commune_montreuil.geojson");
    const emprise = SIG.emprise(commune);
    const etat = { fond: SIG.stockage.lire(`fond-${cfg.id}`) || cfg.fond || "attenue", panneau: null, mesure: null, points: [], survol: null };
    if (!FONDS.some((f) => f.id === etat.fond)) etat.fond = cfg.fond || "attenue";

    /* ---------- couches : sources et calques ---------- */
    const couches = cfg.couches.map((c) => {
      const f = fiche[c.id];
      if (!f) throw new Error("Couche absente du catalogue : " + c.id);
      return Object.assign({ visible: true, legende: [], fiche: f, titre: c.titre || f.titre, charge: !c.differe || c.visible }, c);
    });
    const socle = [
      { id: "masque_montreuil", calques: [{ type: "fill", sous: "symboles", paint: { "fill-color": "#FFFFFF", "fill-opacity": 0.45 } }] },
      { id: "commune_montreuil", calques: [{ type: "line", paint: { "line-color": "#1A1A1A", "line-width": 2 } }] },
    ].map((c) => Object.assign({ visible: true, socle: true, fiche: fiche[c.id], charge: true, legende: [] }, c));
    const toutes = couches.concat(socle); // le voile hors commune couvre les aplats thématiques
    const sources = {};
    const calques = [];
    for (const c of toutes) {
      const f = c.fiche;
      sources["src-" + c.id] = {
        type: "geojson", data: c.charge ? RACINE + f.fichier : { type: "FeatureCollection", features: [] },
        attribution: `${f.attribution} (${licenceCourte(f)})`,
      };
      if (c.points) { // milieux des lignes, pour un symbole ponctuel (anneau des coupures…)
        const g = await SIG.charger(RACINE + f.fichier);
        sources["pts-" + c.id] = {
          type: "geojson",
          data: { type: "FeatureCollection", features: g.features.map((x) => ({ type: "Feature", properties: x.properties,
            geometry: { type: "Point", coordinates: milieu(x.geometry.type === "LineString" ? x.geometry.coordinates : x.geometry.coordinates[0]) } })) },
        };
      }
      c.ids = [];
      c.calques.forEach((d, i) => {
        const id = `${c.id}-${i}`;
        c.ids.push(id);
        const spec = { id, type: d.type, source: (d.source === "points" ? "pts-" : "src-") + c.id, paint: d.paint || {},
          layout: Object.assign({}, d.layout || {}, { visibility: c.visible ? "visible" : "none" }) };
        if (d.filter) spec.filter = d.filter;
        if (d.minzoom) spec.minzoom = d.minzoom;
        calques.push({ spec, sous: d.sous === "symboles", couche: c, interactif: d.interactif !== false && d.type !== "symbol" && !c.socle });
      });
    }
    const MESURE_VIDE = { type: "FeatureCollection", features: [] };
    const calquesMesure = [
      { id: "mesure-surface", type: "fill", source: "mesure", filter: ["==", ["geometry-type"], "Polygon"], paint: { "fill-color": "#1A1A1A", "fill-opacity": 0.12 } },
      { id: "mesure-ligne", type: "line", source: "mesure", filter: ["!=", ["geometry-type"], "Point"], paint: { "line-color": "#1A1A1A", "line-width": 2.5, "line-dasharray": [2, 1.5] } },
      { id: "mesure-points", type: "circle", source: "mesure", filter: ["==", ["geometry-type"], "Point"], paint: { "circle-radius": 4, "circle-color": "#FFFFFF", "circle-stroke-color": "#1A1A1A", "circle-stroke-width": 2 } },
    ];

    async function styleFond(id) {
      let style;
      if (id === "ortho") {
        style = { version: 8, glyphs: GLYPHES, sources: { ortho: { type: "raster", tileSize: 256, maxzoom: 19,
          tiles: [WMTS + "&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&FORMAT=image/jpeg"],
          attribution: '<a href="https://geoservices.ign.fr/" target="_blank" rel="noopener">Photographies aériennes © IGN</a> (Licence Ouverte 2.0)' } },
          layers: [{ id: "ortho", type: "raster", source: "ortho" }] };
      } else {
        style = await SIG.charger(SIG.styleIGN(id));
        for (const s of Object.values(style.sources)) if (s.type === "vector") s.attribution = SIG.ATTRIBUTION_IGN;
      }
      // Aplats thématiques au-dessus du bâti IGN et sous les routes et les écritures : insertion avant le premier
      // calque routier de surface (« routier_surf »), à défaut avant la première écriture.
      let premier = style.layers.findIndex((l) => l["source-layer"] === "routier_surf");
      if (premier < 0) premier = style.layers.findIndex((l) => l.type === "symbol");
      const vis = (c) => (c.visible ? "visible" : "none");
      for (const [k, v] of Object.entries(sources)) style.sources[k] = v;
      style.sources.mesure = { type: "geojson", data: etatMesureGeojson() };
      const sous = [], dessus = [];
      for (const k of calques) {
        k.spec.layout.visibility = vis(k.couche);
        (k.sous ? sous : dessus).push(k.spec);
      }
      style.layers.splice(premier < 0 ? style.layers.length : premier, 0, ...sous);
      style.layers.push(...dessus, ...calquesMesure);
      return style;
    }

    /* ---------- squelette de page ---------- */
    const app = document.getElementById("app");
    const bandeau = el("header", { class: "bandeau" },
      el("h1", {}, cfg.titre),
      el("span", { class: "sous-titre" }, cfg.sousTitre),
      el("span", { class: "mention" }, SIG.MENTION),
      el("button", { class: "lien", type: "button", onclick: () => ouvrirAccueil() }, "À propos"),
      el("a", { href: RACINE + "index.html" }, "Portail"));
    const conteneur = el("main", { id: "carte", "aria-label": "Carte interactive" });
    const chargement = el("div", { class: "chargement", role: "status" }, "Chargement de la carte…");
    app.append(bandeau, conteneur, chargement);

    let style, fondIndisponible = false;
    try { style = await styleFond(etat.fond); }
    catch (err) {
      console.error(err);
      fondIndisponible = true;
      chargement.textContent = "Fond de plan IGN indisponible : la carte s'affiche sans fond.";
      style = { version: 8, glyphs: GLYPHES, sources: {}, layers: [{ id: "fond", type: "background", paint: { "background-color": "#F4F4F4" } }] };
      for (const [k, v] of Object.entries(sources)) style.sources[k] = v;
      style.sources.mesure = { type: "geojson", data: MESURE_VIDE };
      style.layers.push(...calques.map((k) => k.spec), ...calquesMesure);
    }
    const marge = 0.06;
    const map = new maplibregl.Map({
      container: conteneur, style, locale: SIG.LOCALE_MAPLIBRE, attributionControl: false, hash: true,
      bounds: emprise, fitBoundsOptions: { padding: 30 }, minZoom: 11, maxZoom: 19,
      maxBounds: [[emprise[0][0] - marge * 2, emprise[0][1] - marge], [emprise[1][0] + marge * 2, emprise[1][1] + marge]],
    });
    window.carte = map; // accès en console pour la vérification
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: false }), "top-left");
    map.addControl(new ControleAccueil(emprise), "top-left");
    map.addControl(new maplibregl.ScaleControl({ maxWidth: 120, unit: "metric" }), "bottom-left");
    map.addControl(new maplibregl.AttributionControl({ compact: true, customAttribution: SIG.MENTION }), "bottom-right");
    map.on("load", () => {
      if (!fondIndisponible) chargement.hidden = true;
      // Attributions repliées au départ (bouton « i ») : la liste complète des sources est longue
      const attrib = conteneur.querySelector(".maplibregl-ctrl-attrib");
      if (attrib) { attrib.classList.remove("maplibregl-compact-show"); attrib.removeAttribute("open"); }
    });
    map.on("error", (e) => console.warn("MapLibre :", e && e.error ? e.error.message : e));

    /* ---------- recherche d'adresse (géocodage de la Géoplateforme, IGN) ---------- */
    const champ = el("input", { type: "search", id: "recherche", role: "combobox", "aria-autocomplete": "list", "aria-expanded": "false",
      "aria-controls": "resultats", placeholder: "Rechercher une adresse à Montreuil", autocomplete: "off" });
    const liste = el("ul", { id: "resultats", role: "listbox", hidden: true, "aria-label": "Adresses trouvées" });
    const recherche = el("div", { class: "recherche", role: "search" },
      el("label", { for: "recherche", class: "visuellement-cache" }, "Rechercher une adresse à Montreuil"), champ, icone("loupe", 16), liste);
    app.append(recherche);
    let minuterie = null, resultats = [], choisi = -1, marqueur = null, requete = 0;
    function fermerListe() { liste.hidden = true; champ.setAttribute("aria-expanded", "false"); champ.removeAttribute("aria-activedescendant"); choisi = -1; }
    function afficherListe() {
      liste.replaceChildren(...(resultats.length ? resultats.map((r, i) => el("li", { id: "res-" + i, role: "option", "aria-selected": i === choisi ? "true" : "false",
        onmousedown: (ev) => { ev.preventDefault(); aller(i); } }, r.properties.label)) : [el("li", { class: "vide" }, "Aucune adresse trouvée à Montreuil")]));
      liste.hidden = false; champ.setAttribute("aria-expanded", "true");
      if (choisi >= 0) champ.setAttribute("aria-activedescendant", "res-" + choisi);
    }
    function aller(i) {
      const r = resultats[i]; if (!r) return;
      champ.value = r.properties.label; fermerListe();
      const p = r.geometry.coordinates;
      map.flyTo({ center: p, zoom: r.properties.type === "street" ? 16 : 17.5 });
      if (marqueur) marqueur.remove();
      marqueur = new maplibregl.Marker({ color: "#1A1A1A" }).setLngLat(p)
        .setPopup(new maplibregl.Popup({ offset: 25 }).setHTML(`<div class="info"><h3>${SIG.echapper(r.properties.label)}</h3>` +
          `<div class="source">Géocodage : Géoplateforme (IGN), Base Adresse Nationale</div></div>`)).addTo(map);
    }
    champ.addEventListener("input", () => {
      clearTimeout(minuterie);
      const q = champ.value.trim();
      if (q.length < 3) { fermerListe(); return; }
      minuterie = setTimeout(async () => {
        const n = ++requete;
        try {
          const r = await SIG.charger("https://data.geopf.fr/geocodage/search?index=address&limit=6&autocomplete=1&citycode=93048&q=" + encodeURIComponent(q));
          if (n !== requete) return;
          resultats = r.features || []; choisi = -1; afficherListe();
        } catch (err) { resultats = []; liste.replaceChildren(el("li", { class: "vide" }, "Service de recherche indisponible")); liste.hidden = false; }
      }, 250);
    });
    champ.addEventListener("keydown", (ev) => {
      if (liste.hidden && ev.key !== "Escape") return;
      if (ev.key === "ArrowDown") { choisi = Math.min(resultats.length - 1, choisi + 1); afficherListe(); ev.preventDefault(); }
      else if (ev.key === "ArrowUp") { choisi = Math.max(0, choisi - 1); afficherListe(); ev.preventDefault(); }
      else if (ev.key === "Enter") { aller(choisi >= 0 ? choisi : 0); ev.preventDefault(); }
      else if (ev.key === "Escape") { fermerListe(); }
    });
    champ.addEventListener("blur", () => setTimeout(fermerListe, 150));

    /* ---------- outils et panneaux ---------- */
    const outils = el("div", { class: "outils", role: "toolbar", "aria-label": "Outils de la carte" });
    const panneaux = {};
    const boutons = {};
    function panneau(id, titre, contenu) {
      const titreId = "titre-" + id;
      const p = el("section", { class: "panneau", id: "panneau-" + id, hidden: true, "aria-labelledby": titreId },
        el("header", {}, el("h2", { id: titreId }, titre),
          el("button", { type: "button", "aria-label": "Fermer " + titre.toLowerCase(), onclick: () => basculer(id, false) }, icone("fermer", 18))),
        el("div", { class: "contenu" }, contenu));
      panneaux[id] = p;
      const b = el("button", { type: "button", title: titre, "aria-label": titre, "aria-pressed": "false", "aria-controls": p.id,
        onclick: () => basculer(id) }, icone(id));
      boutons[id] = b;
      outils.append(b); app.append(p);
      return p;
    }
    function basculer(id, ouvrir) {
      const ouvert = ouvrir === undefined ? etat.panneau !== id : ouvrir;
      if (etat.panneau === "mesure" && id !== "mesure") arreterMesure();
      for (const k in panneaux) { panneaux[k].hidden = true; boutons[k].setAttribute("aria-pressed", "false"); }
      etat.panneau = ouvert ? id : null;
      if (ouvert) {
        panneaux[id].hidden = false; boutons[id].setAttribute("aria-pressed", "true");
        if (id === "legende") majLegende();
      } else if (id === "mesure") { arreterMesure(); }
      if (!ouvert && document.activeElement && panneaux[id].contains(document.activeElement)) boutons[id].focus();
    }
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && etat.panneau && !etat.mesure && !document.querySelector("dialog[open]")) { const id = etat.panneau; basculer(id, false); boutons[id].focus(); }
    });

    // Légende
    const zoneLegende = el("div");
    panneau("legende", "Légende", zoneLegende);
    function majLegende() {
      const blocs = couches.filter((c) => c.visible && c.legende.length).map((c) => el("div", { class: "legende-couche" },
        el("h3", {}, c.titre, c.fiche.fictif ? el("span", { class: "fictif" }, " – " + SIG.FICTIF) : null),
        c.legende.map((e) => el("div", { class: "legende-entree" }, picto(e), el("span", {}, e.libelle)))));
      zoneLegende.replaceChildren(...(blocs.length ? blocs : [el("p", { class: "note" }, "Aucune couche affichée.")]),
        el("div", { class: "legende-couche" }, el("h3", {}, "Limite communale"),
          el("div", { class: "legende-entree" }, picto({ forme: "ligne", couleur: "#1A1A1A", epaisseur: 2 }), el("span", {}, "Montreuil (INSEE 93048)"))),
        el("p", { class: "note" }, `Fond : ${FONDS.find((f) => f.id === etat.fond).libelle}, © IGN, Licence Ouverte 2.0. ${cfg.dateDonnees}`));
    }

    // Couches et fond de plan
    const zoneCouches = el("div");
    panneau("couches", "Couches", zoneCouches);
    function construireCouches() {
      const lignes = couches.map((c) => {
        const id = "case-" + c.id;
        const f = c.fiche;
        const millesimes = datesFr([...new Set(f.sources.map((s) => s.millesime).filter(Boolean))].join(" ; "));
        return el("div", { class: "couche" },
          el("label", { for: id }, el("input", { type: "checkbox", id, checked: c.visible, onchange: (ev) => afficher(c, ev.target.checked) }),
            el("span", {}, c.titre, f.fictif ? el("span", { class: "fictif" }, " – " + SIG.FICTIF) : null)),
          el("div", { class: "meta" }, `${f.attribution}${millesimes ? " – " + millesimes : ""}. `,
            el("a", { href: f.url_licence, target: "_blank", rel: "noopener" }, licenceCourte(f)), " · ",
            el("a", { href: RACINE + f.fichier, download: "" }, `GeoJSON (${taille(f.octets)})`)));
      });
      const fonds = el("fieldset", { class: "fonds", style: "border:0;padding:0;margin:0" }, el("legend", { class: "visuellement-cache" }, "Fond de plan"),
        FONDS.map((f) => el("label", {}, el("input", { type: "radio", name: "fond", value: f.id, checked: f.id === etat.fond,
          onchange: () => changerFond(f.id) }), f.libelle)));
      zoneCouches.replaceChildren(el("h3", {}, "Couches thématiques"), ...lignes, el("h3", {}, "Fond de plan"), fonds,
        el("p", { class: "note" }, "Données téléchargeables au format GeoJSON (WGS 84), avec leur licence. Catalogue complet : ",
          el("a", { href: RACINE + "couches/catalogue.json" }, "catalogue.json"), "."));
    }
    construireCouches();
    async function afficher(c, visible) {
      c.visible = visible;
      if (visible && !c.charge) {
        c.charge = true;
        sources["src-" + c.id].data = RACINE + c.fiche.fichier;
        chargement.textContent = "Chargement de « " + c.titre + " »…"; chargement.hidden = false;
        map.getSource("src-" + c.id).setData(RACINE + c.fiche.fichier);
        map.once("idle", () => { chargement.hidden = true; });
      }
      for (const id of c.ids) if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
      if (etat.panneau === "legende") majLegende();
    }
    async function changerFond(id) {
      try {
        const nouveau = await styleFond(id);
        etat.fond = id; SIG.stockage.ecrire(`fond-${cfg.id}`, id);
        map.setStyle(nouveau, { diff: false });
        if (etat.panneau === "legende") majLegende();
      } catch (err) { console.error(err); alert("Ce fond de plan est momentanément indisponible."); }
    }

    // Mesure
    const resultat = el("p", { class: "resultat", "aria-live": "polite" }, "–");
    const detail = el("p", { class: "note" }, "Choisissez un type de mesure.");
    const btDist = el("button", { type: "button", class: "btn", "aria-pressed": "false", onclick: () => demarrerMesure("distance") }, "Distance");
    const btSurf = el("button", { type: "button", class: "btn", "aria-pressed": "false", onclick: () => demarrerMesure("surface") }, "Surface");
    const btEff = el("button", { type: "button", class: "btn", onclick: () => { arreterMesure(); resultat.textContent = "–"; detail.textContent = "Choisissez un type de mesure."; } }, "Effacer");
    panneau("mesure", "Mesure", [el("div", { class: "boutons" }, btDist, btSurf, btEff), resultat, detail,
      el("p", { class: "note" }, "Cliquez sur la carte pour poser les sommets, double-cliquez pour terminer (Échap pour annuler). " +
        "Calcul géodésique sur la sphère terrestre : écart inférieur à 0,5 % avec une mesure en Lambert-93 à l'échelle de la commune.")]);
    function etatMesureGeojson(curseur) {
      const pts = etat.points.slice();
      if (curseur && etat.mesure) pts.push(curseur);
      const f = pts.map((p) => ({ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: p } }));
      if (pts.length >= 2) {
        if (etat.mesure === "surface" && pts.length >= 3) f.push({ type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [[...pts, pts[0]]] } });
        else f.push({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: pts } });
      }
      return { type: "FeatureCollection", features: f };
    }
    function majMesure(curseur) {
      const src = map.getSource("mesure"); if (src) src.setData(etatMesureGeojson(curseur));
      const pts = curseur && etat.mesure ? [...etat.points, curseur] : etat.points;
      if (etat.mesure === "distance" || (etat.mesure === null && etat.dernier === "distance")) {
        resultat.textContent = pts.length >= 2 ? texteLongueur(longueur(pts)) : "–";
        detail.textContent = pts.length >= 2 ? `${pts.length - 1} segment${pts.length > 2 ? "s" : ""}` : "Cliquez le premier point.";
      } else if (etat.mesure === "surface" || etat.dernier === "surface") {
        resultat.textContent = pts.length >= 3 ? texteAire(aire(pts)) : "–";
        detail.textContent = pts.length >= 3 ? "Périmètre : " + texteLongueur(longueur([...pts, pts[0]])) : "Posez au moins trois sommets.";
      }
    }
    function demarrerMesure(mode) {
      etat.mesure = mode; etat.dernier = mode; etat.points = [];
      btDist.setAttribute("aria-pressed", String(mode === "distance")); btSurf.setAttribute("aria-pressed", String(mode === "surface"));
      map.doubleClickZoom.disable(); map.getCanvas().style.cursor = "crosshair";
      majMesure();
    }
    function finirMesure() {
      etat.mesure = null; map.getCanvas().style.cursor = ""; setTimeout(() => map.doubleClickZoom.enable(), 300);
      btDist.setAttribute("aria-pressed", "false"); btSurf.setAttribute("aria-pressed", "false");
      majMesure();
    }
    function arreterMesure() { etat.points = []; finirMesure(); const s = map.getSource("mesure"); if (s) s.setData(MESURE_VIDE); }
    map.on("click", (e) => {
      if (etat.mesure) { etat.points.push([e.lngLat.lng, e.lngLat.lat]); majMesure(); return; }
      infobulle(e);
    });
    map.on("dblclick", (e) => { if (etat.mesure) { e.preventDefault(); etat.points.pop(); finirMesure(); } });
    map.on("mousemove", (e) => {
      if (etat.mesure) { if (etat.points.length) majMesure([e.lngLat.lng, e.lngLat.lat]); return; }
      const ids = calques.filter((k) => k.interactif && k.couche.visible && map.getLayer(k.spec.id)).map((k) => k.spec.id);
      const f = ids.length ? map.queryRenderedFeatures(e.point, { layers: ids }) : [];
      map.getCanvas().style.cursor = f.length ? "pointer" : "";
    });
    document.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && etat.mesure) { arreterMesure(); } });

    // Fenêtres d'information
    function infobulle(e) {
      const ids = calques.filter((k) => k.interactif && k.couche.visible && map.getLayer(k.spec.id)).map((k) => k.spec.id);
      if (!ids.length) return;
      // l'objet le plus petit l'emporte (point, puis ligne, puis surface), à rang égal celui du dessus : un accident
      // reste cliquable sous le contour d'un tronçon
      const rang = (x) => ({ Point: 0, MultiPoint: 0, LineString: 1, MultiLineString: 1 })[x.geometry.type] ?? 2;
      const f = map.queryRenderedFeatures(e.point, { layers: ids }).reduce((m, x) => (!m || rang(x) < rang(m) ? x : m), null);
      if (!f) return;
      const c = calques.find((k) => k.spec.id === f.layer.id).couche;
      if (!c.info) return;
      const p = f.properties;
      const lignes = c.info.champs(p).filter((l) => l[1] !== null && l[1] !== undefined && l[1] !== "")
        .map(([k, v]) => `<tr><th scope="row">${SIG.echapper(k)}</th><td>${SIG.echapper(v)}</td></tr>`).join("");
      const fictif = c.fiche.fictif ? `<div class="source fictif">${SIG.FICTIF}</div>` : "";
      new maplibregl.Popup({ maxWidth: "300px" }).setLngLat(e.lngLat)
        .setHTML(`<div class="info"><h3>${SIG.echapper(c.info.titre(p))}</h3><table>${lignes}</table>${fictif}` +
          `<div class="source">${SIG.echapper(c.titre)} – ${SIG.echapper(c.fiche.attribution)} (${licenceCourte(c.fiche)})</div></div>`)
        .addTo(map);
    }

    // Export d'image
    const champTitre = el("input", { type: "text", id: "titre-export", value: cfg.titre + " – " + cfg.sousTitre });
    const caseLegende = el("input", { type: "checkbox", id: "legende-export", checked: true });
    const btExport = el("button", { type: "button", class: "btn principal", onclick: () => exporter() }, "Télécharger l'image (PNG)");
    const etatExport = el("p", { class: "note", "aria-live": "polite" });
    panneau("export", "Export", [
      el("label", { class: "champ", for: "titre-export" }, el("span", {}, "Titre de l'image"), champTitre),
      el("label", { class: "case", for: "legende-export" }, caseLegende, "Inclure la légende"),
      el("div", { class: "boutons" }, btExport), etatExport,
      el("p", { class: "note" }, "L'image reprend la vue affichée, avec titre, légende, nord, échelle, sources, licences, date d'export et mention « " + SIG.MENTION + " ».")]);

    async function exporter() {
      btExport.disabled = true; etatExport.textContent = "Préparation de l'image…";
      try {
        await document.fonts.load('800 22px "Nunito Sans"'); await document.fonts.load('400 13px "Nunito Sans"');
        const image = await new Promise((ok) => { map.once("render", () => ok(map.getCanvas().toDataURL("image/png"))); map.triggerRepaint(); });
        const img = new Image(); img.src = image; await img.decode();
        const k = img.width / map.getContainer().clientWidth; // densité de pixels
        const L = img.width, haut = 56 * k, police = (t, g) => `${g || 400} ${t * k}px "Nunito Sans", sans-serif`;
        const visibles = couches.filter((c) => c.visible);
        const sourcesTxt = [...new Set(visibles.map((c) => `${c.titre} : ${c.fiche.attribution}`))].join(" ; ");
        const licences = [...new Set(visibles.map((c) => licenceCourte(c.fiche)))].join(", ");
        const fictif = visibles.some((c) => c.fiche.fictif);
        const aujourdHui = new Date().toLocaleDateString("fr-FR");
        const pied = [`Sources : ${sourcesTxt} ; limite communale : IGN ADMIN EXPRESS ; fond : ${FONDS.find((f) => f.id === etat.fond).libelle} © IGN.`,
          `Licences : ${licences} ; fond IGN : Licence Ouverte 2.0. ${cfg.dateDonnees}`,
          `Export du ${aujourdHui} – ${location.origin}${location.pathname} – ${SIG.MENTION}${fictif ? " – " + SIG.FICTIF : ""}.`];
        const cv = document.createElement("canvas"); const ctx = cv.getContext("2d");
        ctx.font = police(11);
        const lignesPied = [];
        for (const t of pied) { // retour à la ligne à la largeur de l'image
          let ligne = "";
          for (const mot of t.split(" ")) {
            const essai = ligne ? ligne + " " + mot : mot;
            if (ctx.measureText(essai).width > L - 24 * k && ligne) { lignesPied.push(ligne); ligne = mot; } else ligne = essai;
          }
          lignesPied.push(ligne);
        }
        const bas = (lignesPied.length * 15 + 14) * k;
        cv.width = L; cv.height = haut + img.height + bas;
        ctx.fillStyle = "#FFFFFF"; ctx.fillRect(0, 0, cv.width, cv.height);
        ctx.fillStyle = cfg.theme; ctx.fillRect(0, 0, L, haut);
        ctx.fillStyle = "#1A1A1A"; ctx.textBaseline = "alphabetic";
        ctx.font = police(20, 800); ctx.fillText(champTitre.value || cfg.titre, 14 * k, 27 * k, L - 28 * k);
        ctx.font = police(12, 700); ctx.fillText(`Montreuil (93) – ${SIG.MENTION}${fictif ? " – " + SIG.FICTIF : ""}`, 14 * k, 46 * k, L - 28 * k);
        ctx.drawImage(img, 0, haut);
        // nord
        const nx = L - 30 * k, ny = haut + 34 * k;
        ctx.save(); ctx.translate(nx, ny); ctx.rotate((-map.getBearing() * Math.PI) / 180);
        ctx.fillStyle = "rgba(255,255,255,.85)"; ctx.beginPath(); ctx.arc(0, 0, 18 * k, 0, 2 * Math.PI); ctx.fill();
        ctx.fillStyle = "#1A1A1A"; ctx.beginPath(); ctx.moveTo(0, -12 * k); ctx.lineTo(7 * k, 9 * k); ctx.lineTo(0, 4 * k); ctx.lineTo(-7 * k, 9 * k); ctx.closePath(); ctx.fill();
        ctx.restore(); ctx.fillStyle = "#1A1A1A"; ctx.font = police(11, 800); ctx.textAlign = "center"; ctx.fillText("N", nx, ny - 20 * k + 0); ctx.textAlign = "left";
        // échelle (pixels CSS de 512 tuiles, latitude du centre)
        const lat = map.getCenter().lat;
        const mpp = (40075016.686 * Math.cos(rad(lat))) / (512 * 2 ** map.getZoom());
        const ronds = [10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000];
        const lg = ronds.filter((m) => m / mpp <= 140).pop() || 10;
        const px = (lg / mpp) * k, ex = 14 * k, ey = haut + img.height - 16 * k;
        ctx.fillStyle = "rgba(255,255,255,.85)"; ctx.fillRect(ex - 6 * k, ey - 22 * k, px + 60 * k, 30 * k);
        ctx.fillStyle = "#1A1A1A"; ctx.fillRect(ex, ey - 4 * k, px / 2, 5 * k);
        ctx.strokeStyle = "#1A1A1A"; ctx.lineWidth = 1 * k; ctx.strokeRect(ex, ey - 4 * k, px, 5 * k);
        ctx.font = police(11, 700); ctx.fillText("0", ex - 3 * k, ey - 8 * k); ctx.fillText(texteLongueur(lg), ex + px - 8 * k, ey - 8 * k);
        // légende
        if (caseLegende.checked) {
          const blocs = visibles.filter((c) => c.legende.length);
          const lignes = [];
          for (const c of blocs) { lignes.push({ titre: c.titre + (c.fiche.fictif ? " – " + SIG.FICTIF : "") }); for (const e of c.legende) lignes.push({ e }); }
          const pas = 19 * k, hMax = img.height - 70 * k;
          const parCol = Math.max(1, Math.floor((hMax - 16 * k) / pas));
          const nCol = Math.ceil(lignes.length / parCol);
          ctx.font = police(12, 700);
          const larg = Math.max(...lignes.map((l) => ctx.measureText(l.titre || l.e.libelle).width)) + 50 * k;
          const lx = 14 * k, hL = Math.min(lignes.length, parCol) * pas + 16 * k, ly = haut + img.height - 46 * k - hL;
          ctx.fillStyle = "rgba(255,255,255,.93)"; ctx.fillRect(lx, ly, larg * nCol + 8 * k, hL);
          ctx.strokeStyle = "#CECECE"; ctx.strokeRect(lx, ly, larg * nCol + 8 * k, hL);
          lignes.forEach((l, i) => {
            const col = Math.floor(i / parCol), x = lx + 8 * k + col * larg, y = ly + 8 * k + (i % parCol) * pas;
            ctx.fillStyle = "#1A1A1A";
            if (l.titre) { ctx.font = police(12, 800); ctx.fillText(l.titre, x, y + 14 * k); }
            else { pictoCanevas(ctx, l.e, x, y, k); ctx.font = police(12, 400); ctx.fillText(l.e.libelle, x + 36 * k, y + 14 * k); }
          });
        }
        // pied
        ctx.fillStyle = "#333333"; ctx.font = police(11);
        lignesPied.forEach((t, i) => ctx.fillText(t, 12 * k, haut + img.height + (17 + i * 15) * k));
        const blob = await new Promise((ok) => cv.toBlob(ok, "image/png"));
        const a = el("a", { href: URL.createObjectURL(blob), download: `montreuil_${cfg.id}_${new Date().toISOString().slice(0, 10)}.png` });
        document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
        etatExport.textContent = "Image téléchargée.";
      } catch (err) {
        console.error(err); etatExport.textContent = "L'export a échoué (fond de plan indisponible ?).";
      } finally { btExport.disabled = false; }
    }
    app.append(outils);

    /* ---------- carte de situation ---------- */
    const boite = el("div", { class: "situation", role: "img", "aria-label": "Carte de situation : position de la vue dans le territoire" });
    const fondSituation = el("div");
    const btRepli = el("button", { type: "button", "aria-label": "Replier la carte de situation", title: "Replier",
      onclick: () => { const r = boite.classList.toggle("repliee"); btRepli.replaceChildren(icone(r ? "deplier" : "replier", 16));
        btRepli.setAttribute("aria-label", r ? "Afficher la carte de situation" : "Replier la carte de situation"); if (!r) situation.resize(); } }, icone("replier", 16));
    boite.append(fondSituation, btRepli); app.append(boite);
    const situation = new maplibregl.Map({
      container: fondSituation, interactive: false, attributionControl: false, center: map.getCenter(), zoom: 10,
      style: { version: 8, sources: {
        plan: { type: "raster", tiles: [WMTS + "&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&FORMAT=image/png"], tileSize: 256 },
        commune: { type: "geojson", data: commune },
        vue: { type: "geojson", data: { type: "FeatureCollection", features: [] } } },
      layers: [{ id: "plan", type: "raster", source: "plan", paint: { "raster-saturation": -0.6, "raster-opacity": 0.8 } },
        { id: "commune", type: "line", source: "commune", paint: { "line-color": "#1A1A1A", "line-width": 1.2 } },
        { id: "vue-f", type: "fill", source: "vue", paint: { "fill-color": "#B3123C", "fill-opacity": 0.15 } },
        { id: "vue", type: "line", source: "vue", paint: { "line-color": "#B3123C", "line-width": 2 } }] },
    });
    function majSituation() {
      const b = map.getBounds();
      const s = situation.getSource("vue");
      if (s) s.setData({ type: "Polygon", coordinates: [[[b.getWest(), b.getSouth()], [b.getEast(), b.getSouth()], [b.getEast(), b.getNorth()], [b.getWest(), b.getNorth()], [b.getWest(), b.getSouth()]]] });
      situation.jumpTo({ center: map.getCenter(), zoom: Math.max(9.5, Math.min(13, map.getZoom() - 3.2)) });
    }
    situation.on("load", majSituation);
    map.on("moveend", majSituation);

    /* ---------- fenêtre d'accueil ---------- */
    const neplus = el("input", { type: "checkbox", id: "ne-plus" });
    const dlg = el("dialog", { class: "accueil", "aria-labelledby": "titre-accueil" },
      el("header", {}, el("h2", { id: "titre-accueil" }, cfg.titre), el("p", {}, SIG.MENTION)),
      el("div", { class: "contenu", html: cfg.accueil }),
      el("div", { class: "contenu" }, el("h3", {}, "Données"),
        el("ul", {}, couches.map((c) => el("li", {}, `${c.titre} : ${c.fiche.attribution}, ${licenceCourte(c.fiche)}`,
          c.fiche.fictif ? el("strong", { class: "fictif" }, " – " + SIG.FICTIF) : null))),
        el("p", { class: "note" }, cfg.dateDonnees + " Fond de plan : Plan IGN v2 (Géoplateforme, IGN). La recherche d'adresse interroge le service de géocodage de la Géoplateforme.")),
      el("footer", {}, el("label", { class: "case", for: "ne-plus" }, neplus, "Ne plus afficher au démarrage"),
        el("button", { type: "button", class: "btn principal", autofocus: true, onclick: () => dlg.close() }, "Accéder à la carte")));
    dlg.addEventListener("close", () => SIG.stockage.ecrire(`accueil-${cfg.id}`, neplus.checked ? "non" : "oui"));
    app.append(dlg);
    function ouvrirAccueil() { neplus.checked = SIG.stockage.lire(`accueil-${cfg.id}`) === "non"; dlg.showModal(); }
    if (SIG.stockage.lire(`accueil-${cfg.id}`) !== "non" && !/[?&]sans-accueil/.test(location.search)) ouvrirAccueil();
    return map;
  }

  /* Bouton « vue d'ensemble » ajouté au groupe de zoom */
  class ControleAccueil {
    constructor(emprise) { this.emprise = emprise; }
    onAdd(map) {
      this.div = el("div", { class: "maplibregl-ctrl maplibregl-ctrl-group" },
        el("button", { type: "button", title: "Vue d'ensemble de Montreuil", "aria-label": "Vue d'ensemble de Montreuil",
          onclick: () => map.fitBounds(this.emprise, { padding: 30 }) }, icone("accueil", 18)));
      this.div.querySelector("button").style.display = "grid"; this.div.querySelector("button").style.placeItems = "center";
      return this.div;
    }
    onRemove() { this.div.remove(); }
  }

  window.CarteWeb = { demarrer };
})();
