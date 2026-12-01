/* Récit cartographique « Montreuil à hauteur de piéton » : une carte MapLibre fixe, pilotée par le défilement des chapitres.
   Le texte est dans recit/index.html ; ce script ne règle que la carte (couches, vues, légendes).
   Fichiers, titres et attributions des couches : docs/couches/catalogue.json. Projet personnel – démonstration. Code sous licence MIT. */
(function () {
  "use strict";
  const S = window.SIG;
  const RACINE = "../";
  const GLYPHES = "https://data.geopf.fr/annexes/ressources/vectorTiles/fonts/{fontstack}/{range}.pbf";
  const REDUIT = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ETROIT = () => window.matchMedia("(max-width: 860px)").matches;

  /* Classes et couleurs : les mêmes que les cartes imprimées et les cartes interactives */
  const ACCES = [[1, "#43A888", "150 m ou moins"], [2, "#90BD6D", "150 à 300 m"], [3, "#F7C54F", "300 à 600 m"], [4, "#F2732E", "plus de 600 m"]];
  const CHALEUR = [["-1", "#74ADD1", "Effet rafraîchissant"], ["1", "#FEE090", "Effet faible"], ["2", "#FDAE61", "Effet moyen"], ["3", "#D73027", "Effet fort"]];
  const SPORT = [[0, "#6da7ec", "moins de 25 %"], [25, "#2a78d6", "25 à 50 %"], [50, "#1c5cab", "50 à 75 %"], [75, "#0d366b", "75 % ou plus"]];
  const VOIRIE = [["P1 – urgente", "#A50F15", 3.6], ["P2 – à programmer", "#EF3B2C", 2.6], ["P3 – à surveiller", "#FC9272", 2],
    ["Déjà programmé ou en chantier", "#2C7FB8", 2], ["Gestion départementale ou nationale", "#9E9E9E", 1.4], ["Sans besoin", "#D4D4D4", 1]];
  const COUPURE = "Coupure en carrefour (moins de 30 m)";
  const largeur = (bas, haut) => ["interpolate", ["linear"], ["zoom"], 12, bas, 16, haut];

  /* Couches : calques MapLibre (« sous » = sous les routes et écritures du fond), légende */
  const COUCHES = {
    quartiers: {
      calques: [
        { type: "fill", sous: true, paint: { "fill-color": "#F5CA7A", "fill-opacity": 0.3 } },
        { type: "line", paint: { "line-color": "#000000", "line-width": 0.9 } },
        { type: "symbol", source: "etiquettes", layout: { "text-field": ["get", "nom"], "text-font": S.POLICE_CARTE, "text-size": largeur(10.5, 14),
          "text-max-width": 7, "text-line-height": 1.1 }, paint: { "text-color": "#1A1A1A", "text-halo-color": "#FFFFFF", "text-halo-width": 1.6 } }],
    },
    acces_espaces_verts_batiments: {
      calques: [{ type: "fill", sous: true, paint: { "fill-color": ["match", ["get", "classe"], ...ACCES.flatMap(([v, c]) => [v, c]), "#CCCCCC"] } }],
    },
    espaces_verts: {
      calques: [{ type: "fill", sous: true, filter: ["==", ["get", "retenu"], true], paint: { "fill-color": "#89CD41", "fill-opacity": 0.75 } },
        { type: "line", filter: ["==", ["get", "retenu"], true], paint: { "line-color": "#3D7A1F", "line-width": 0.8 } }],
    },
    ilots_chaleur: {
      calques: [{ type: "fill", sous: true, paint: { "fill-color": ["match", ["get", "alea_nuit"], ...CHALEUR.flatMap(([v, c]) => [v, c]), "#DDDDDD"], "fill-opacity": 0.65 } }],
    },
    quartiers_espaces_verts_chaleur: {
      calques: [{ type: "line", paint: { "line-color": "#3A3A3A", "line-width": 0.7 } },
        { type: "line", filter: ["==", ["get", "typologie"], "Carence cumulée"], paint: { "line-color": "#B3123C", "line-width": 3.5 } }],
    },
    sport_iris: {
      calques: [{ type: "fill", sous: true, paint: { "fill-color": ["step", ["get", "part_6_17_acces_500m"], SPORT[0][1], 25, SPORT[1][1], 50, SPORT[2][1], 75, SPORT[3][1]],
        "fill-opacity": 0.72 } },
        { type: "line", paint: { "line-color": "#FFFFFF", "line-width": 0.8 } }],
    },
    equipements_sportifs_libres: {
      calques: [{ type: "circle", paint: { "circle-radius": largeur(4, 7), "circle-color": "#F2732E", "circle-stroke-color": "#FFFFFF", "circle-stroke-width": 1.6 } }],
    },
    amenagements_cyclables: {
      calques: [{ type: "line", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": ["get", "couleur"],
        "line-width": ["interpolate", ["linear"], ["zoom"], 12, ["match", ["get", "categorie"], ["DOUBLE_SENS", "AUTRE"], 0.8, 2], 16, ["match", ["get", "categorie"], ["DOUBLE_SENS", "AUTRE"], 2.2, 5.5]] } }],
    },
    chainons_manquants: {
      points: true,
      calques: [{ type: "line", filter: ["!=", ["get", "type_chainon"], COUPURE], paint: { "line-color": "#1F2937", "line-width": 3.2, "line-dasharray": [1.2, 0.9] } },
        { type: "circle", source: "points", filter: ["==", ["get", "type_chainon"], COUPURE],
          paint: { "circle-radius": largeur(5, 10), "circle-color": "rgba(255,255,255,0.01)", "circle-stroke-color": "#1F2937", "circle-stroke-width": 2.4 } }],
    },
    zones_accumulation: {
      calques: [{ type: "fill", sous: true, paint: { "fill-color": "#B2182B", "fill-opacity": 0.12 } },
        { type: "line", paint: { "line-color": "#7F1D1D", "line-width": 1.5, "line-dasharray": [3, 2] } }],
    },
    accidents_pietons_cyclistes: {
      calques: [{ type: "circle", paint: { "circle-radius": largeur(2.6, 6.5), "circle-color": ["match", ["get", "code_gravite"], "LEGER", "#FFFFFF", "#1A1A1A"],
        "circle-stroke-color": ["match", ["get", "code_gravite"], "LEGER", "#1A1A1A", "#FFFFFF"], "circle-stroke-width": 1.2 } }],
    },
    voirie_priorite_troncons_DONNEES_FICTIVES: {
      calques: [{ type: "line", layout: { "line-cap": "round" }, paint: {
        "line-color": ["match", ["get", "priorite"], ...VOIRIE.flatMap(([v, c]) => [v, c]), "#CCCCCC"],
        "line-width": ["match", ["get", "priorite"], ...VOIRIE.flatMap(([v, , l]) => [v, l]), 1] } }],
    },
  };
  /* ordre d'empilement des calques de surface puis des calques au-dessus du fond */
  const ORDRE = ["ilots_chaleur", "sport_iris", "quartiers", "acces_espaces_verts_batiments", "espaces_verts", "zones_accumulation",
    "quartiers_espaces_verts_chaleur", "amenagements_cyclables", "voirie_priorite_troncons_DONNEES_FICTIVES", "chainons_manquants",
    "equipements_sportifs_libres", "accidents_pietons_cyclistes"];

  /* Légendes (formes : surface, ligne, cercle, anneau) */
  const L = {
    quartier: { forme: "surface", couleur: "#F5CA7A", opacite: 0.3, contour: "#000000", libelle: "Quartier" },
    acces: ACCES.map(([, c, l]) => ({ forme: "surface", couleur: c, libelle: l })),
    ev: { forme: "surface", couleur: "#89CD41", opacite: 0.75, contour: "#3D7A1F", libelle: "Espace vert public en accès libre" },
  };
  const CHAPITRES = {
    intro: { couches: ["quartiers"], vue: "commune", titre: "Les 14 quartiers de Montreuil", legende: { titre: "Montreuil", items: [L.quartier] } },
    respirer: { couches: ["acces_espaces_verts_batiments", "espaces_verts"], vue: "commune", titre: "Distance à pied à l'espace vert public le plus proche",
      legende: { titre: "Logements, distance à pied à l'espace vert public le plus proche", items: [...L.acces, L.ev] } },
    villiers: { couches: ["acces_espaces_verts_batiments", "espaces_verts", "quartiers_espaces_verts_chaleur"], vue: { quartier: 14 },
      titre: "Villiers-Barbusse : distance à pied à l'espace vert le plus proche",
      legende: { titre: "Logements, distance à pied à l'espace vert public le plus proche", items: [...L.acces, L.ev,
        { forme: "surface", contour: "#B3123C", epaisseur: 3, libelle: "Quartier Villiers-Barbusse" }] } },
    chaleur: { couches: ["ilots_chaleur", "quartiers_espaces_verts_chaleur"], vue: "commune", titre: "Effet d'îlot de chaleur la nuit",
      legende: { titre: "Effet d'îlot de chaleur la nuit", items: [...CHALEUR.map(([, c, l]) => ({ forme: "surface", couleur: c, opacite: 0.65, libelle: l })),
        { forme: "surface", contour: "#B3123C", epaisseur: 3, libelle: "Quartier cumulant manque d'espaces verts et chaleur" }] } },
    sport: { couches: ["sport_iris", "equipements_sportifs_libres"], vue: "commune", titre: "6-17 ans à 500 m à pied d'un équipement sportif en accès libre",
      legende: { titre: "Part des 6-17 ans à 500 m ou moins, par IRIS", items: [...SPORT.map(([, c, l]) => ({ forme: "surface", couleur: c, opacite: 0.72, libelle: l })),
        { forme: "cercle", couleur: "#F2732E", contour: "#FFFFFF", libelle: "Équipement sportif de plein air en accès libre" }],
      note: "Classes à seuils fixes (quarts de la population des 6-17 ans)." } },
    velo: { couches: ["amenagements_cyclables", "chainons_manquants"], vue: "commune", titre: "Aménagements cyclables et chaînons manquants",
      legende: { titre: "Réseau cyclable", items: [
        { forme: "ligne", couleur: "#C84F44", epaisseur: 4, libelle: "Piste cyclable" }, { forme: "ligne", couleur: "#F3867C", epaisseur: 4, libelle: "Bande cyclable" },
        { forme: "ligne", couleur: "#E1B1AA", epaisseur: 4, libelle: "Voie bus-vélo" }, { forme: "ligne", couleur: "#5E9E3A", epaisseur: 4, libelle: "Voie verte" },
        { forme: "ligne", couleur: "#E9A23B", epaisseur: 2, libelle: "Double sens cyclable et autres" },
        { forme: "ligne", couleur: "#1F2937", epaisseur: 3, tirets: "4 3", libelle: "Chaînon manquant : liaison à créer" },
        { forme: "anneau", couleur: "#1F2937", libelle: "Chaînon manquant : coupure en carrefour" }] } },
    parmentier: { couches: ["amenagements_cyclables", "chainons_manquants"], vue: { couche: "chainons_manquants", max: "gain_par_metre", zoom: 16.6 }, cible: true,
      titre: "Le chaînon au meilleur gain : rue Parmentier",
      legende: { titre: "Réseau cyclable", items: [
        { forme: "ligne", couleur: "#C84F44", epaisseur: 4, libelle: "Piste cyclable" }, { forme: "ligne", couleur: "#F3867C", epaisseur: 4, libelle: "Bande cyclable" },
        { forme: "ligne", couleur: "#E9A23B", epaisseur: 2, libelle: "Double sens cyclable et autres" },
        { forme: "anneau", couleur: "#1F2937", libelle: "Coupure en carrefour" }, { forme: "anneau", couleur: "#B3123C", libelle: "Chaînon au meilleur gain" }] } },
    accidents: { couches: ["zones_accumulation", "accidents_pietons_cyclistes"], vue: "commune", titre: "Accidents avec piéton ou cycliste, 2021-2025",
      legende: { titre: "Accidents corporels 2021-2025", items: [
        { forme: "cercle", couleur: "#FFFFFF", contour: "#1A1A1A", libelle: "Blessés légers" },
        { forme: "cercle", couleur: "#1A1A1A", contour: "#FFFFFF", libelle: "Tué ou blessé hospitalisé" },
        { forme: "surface", couleur: "#B2182B", opacite: 0.12, contour: "#7F1D1D", tirets: "4 3", libelle: "3 accidents ou plus à moins de 50 m" }] } },
    voirie: { couches: ["voirie_priorite_troncons_DONNEES_FICTIVES"], vue: "commune", titre: "Priorités de travaux de voirie – " + S.FICTIF, fictif: true,
      legende: { titre: "Priorité de travaux (simulée)", items: VOIRIE.map(([v, c, l]) => ({ forme: "ligne", couleur: c, epaisseur: Math.max(2, l),
        tirets: v.startsWith("Gestion") ? "5 3" : null, libelle: v })) } },
  };

  /* ------------------------------------------------------------------ utilitaires */
  function el(tag, attrs, ...enfants) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === false || v === null || v === undefined) continue;
      if (k === "class") e.className = v;
      else if (k === "texte") e.textContent = v;
      else if (k === "html") e.innerHTML = v; // chaînes du script uniquement
      else e.setAttribute(k, v === true ? "" : v);
    }
    for (const x of enfants.flat()) if (x !== null && x !== undefined && x !== false) e.append(x instanceof Node ? x : document.createTextNode(String(x)));
    return e;
  }
  function pictogramme(it) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("width", "24"); svg.setAttribute("height", "16"); svg.setAttribute("aria-hidden", "true");
    const f = (tag, a) => { const n = document.createElementNS(ns, tag); for (const [k, v] of Object.entries(a)) if (v !== null && v !== undefined) n.setAttribute(k, v); svg.append(n); };
    if (it.forme === "surface") f("rect", { x: 1.5, y: 1.5, width: 21, height: 13, rx: 1.5, fill: it.couleur || "none", "fill-opacity": it.opacite ?? 1,
      stroke: it.contour || "rgba(0,0,0,0.25)", "stroke-width": it.epaisseur || 1, "stroke-dasharray": it.tirets || null });
    else if (it.forme === "ligne") f("line", { x1: 2, y1: 8, x2: 22, y2: 8, stroke: it.couleur, "stroke-width": it.epaisseur || 3, "stroke-dasharray": it.tirets || null, "stroke-linecap": it.tirets ? "butt" : "round" });
    else if (it.forme === "cercle") f("circle", { cx: 12, cy: 8, r: 5, fill: it.couleur, stroke: it.contour, "stroke-width": 1.5 });
    else if (it.forme === "anneau") f("circle", { cx: 12, cy: 8, r: 5.5, fill: "none", stroke: it.couleur, "stroke-width": 2.4 });
    return svg;
  }
  /* point situé à mi-longueur d'une ligne (approximation plane, suffisante à cette échelle) */
  function milieu(g) {
    const c = g.type === "MultiLineString" ? g.coordinates.flat() : g.coordinates;
    const k = Math.cos((c[0][1] * Math.PI) / 180);
    const seg = c.slice(1).map((p, i) => Math.hypot((p[0] - c[i][0]) * k, p[1] - c[i][1]));
    let reste = seg.reduce((a, b) => a + b, 0) / 2;
    for (let i = 0; i < seg.length; i++) {
      if (reste <= seg[i] || i === seg.length - 1) { const t = seg[i] ? Math.min(1, reste / seg[i]) : 0; return [c[i][0] + t * (c[i + 1][0] - c[i][0]), c[i][1] + t * (c[i + 1][1] - c[i][1])]; }
      reste -= seg[i];
    }
    return c[0];
  }

  /* ------------------------------------------------------------------ carte */
  let carte, fiches, quartiersGeo, empriseCommune, actif = null, demande = null;
  const donnees = new Map();
  const VIDE = { type: "FeatureCollection", features: [] };

  async function chargerCouche(id) {
    if (donnees.has(id)) return donnees.get(id);
    const promesse = S.charger(RACINE + fiches[id].fichier).then((g) => {
      carte.getSource("src-" + id).setData(g);
      if (COUCHES[id].points) {
        carte.getSource("pts-" + id).setData({ type: "FeatureCollection",
          features: g.features.map((f) => ({ type: "Feature", properties: f.properties, geometry: { type: "Point", coordinates: milieu(f.geometry) } })) });
      }
      return g;
    });
    donnees.set(id, promesse);
    return promesse;
  }

  async function styleCarte() {
    let style;
    try {
      style = await S.charger(S.styleIGN("attenue"));
      for (const s of Object.values(style.sources)) if (s.type === "vector") s.attribution = S.ATTRIBUTION_IGN;
    } catch (err) {
      console.warn("Fond Plan IGN indisponible", err);
      style = { version: 8, sources: {}, layers: [{ id: "fond", type: "background", paint: { "background-color": "#EFEFEF" } }] };
    }
    style.glyphs = style.glyphs || GLYPHES;
    let insertion = style.layers.findIndex((l) => l["source-layer"] === "routier_surf");
    if (insertion < 0) insertion = style.layers.findIndex((l) => l.type === "symbol");
    if (insertion < 0) insertion = style.layers.length;
    const sous = [], dessus = [];
    for (const id of ORDRE) {
      const fiche = fiches[id];
      style.sources["src-" + id] = { type: "geojson", data: VIDE, attribution: `${fiche.attribution} (${fiche.licence})` };
      if (COUCHES[id].points) style.sources["pts-" + id] = { type: "geojson", data: VIDE };
      COUCHES[id].calques.forEach((c, i) => {
        const source = c.source === "points" ? "pts-" + id : c.source === "etiquettes" ? "etiquettes" : "src-" + id;
        const spec = { id: `${id}-${i}`, type: c.type, source, layout: Object.assign({ visibility: "none" }, c.layout || {}), paint: c.paint };
        if (c.filter) spec.filter = c.filter;
        (c.sous ? sous : dessus).push(spec);
      });
    }
    // socle : masque hors commune, limite communale, cible du chapitre « parmentier »
    style.sources.masque = { type: "geojson", data: RACINE + fiches.masque_montreuil.fichier };
    style.sources.commune = { type: "geojson", data: RACINE + fiches.commune_montreuil.fichier, attribution: `${fiches.commune_montreuil.attribution} (${fiches.commune_montreuil.licence})` };
    style.sources.etiquettes = { type: "geojson", data: { type: "FeatureCollection", features: quartiersGeo.features.map((f) => ({ type: "Feature",
      properties: { nom: f.properties.nom }, geometry: { type: "Point", coordinates: S.pointEtiquette(f.geometry) } })) } };
    style.sources.cible = { type: "geojson", data: VIDE };
    style.sources["quartier-cible"] = { type: "geojson", data: VIDE };
    sous.push({ id: "masque", type: "fill", source: "masque", paint: { "fill-color": "#FFFFFF", "fill-opacity": 0.5 } });
    dessus.push({ id: "commune", type: "line", source: "commune", paint: { "line-color": "#1A1A1A", "line-width": 2 } },
      { id: "quartier-cible-halo", type: "line", source: "quartier-cible", paint: { "line-color": "#FFFFFF", "line-width": 7 } },
      { id: "quartier-cible", type: "line", source: "quartier-cible", paint: { "line-color": "#B3123C", "line-width": 3.5 } },
      { id: "cible", type: "circle", source: "cible", paint: { "circle-radius": 22, "circle-color": "rgba(179,18,60,0.08)", "circle-stroke-color": "#B3123C", "circle-stroke-width": 3 } });
    style.layers.splice(insertion, 0, ...sous);
    style.layers.push(...dessus);
    return style;
  }

  function vueCommune(options) {
    const p = ETROIT() ? { top: 20, bottom: 20, left: 12, right: 12 } : { top: 56, bottom: 28, left: 28, right: 28 };
    return carte.cameraForBounds(empriseCommune, Object.assign({ padding: p }, options || {}));
  }
  async function camera(ch) {
    let cam;
    if (ch.vue === "commune") cam = vueCommune();
    else if (ch.vue.quartier) {
      const f = quartiersGeo.features.find((x) => x.properties.id === ch.vue.quartier);
      cam = carte.cameraForBounds(S.emprise({ features: [f] }), { padding: ETROIT() ? 20 : 70 });
      carte.getSource("quartier-cible").setData(f);
    } else if (ch.vue.couche) {
      const g = await chargerCouche(ch.vue.couche);
      const f = g.features.reduce((a, b) => ((b.properties[ch.vue.max] || 0) > (a.properties[ch.vue.max] || 0) ? b : a));
      const centre = milieu(f.geometry);
      cam = { center: centre, zoom: ch.vue.zoom };
      if (ch.cible) carte.getSource("cible").setData({ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: centre } });
    }
    if (!ch.cible) carte.getSource("cible").setData(VIDE);
    if (!(ch.vue && ch.vue.quartier)) carte.getSource("quartier-cible").setData(VIDE);
    if (!cam) return;
    const opt = { center: cam.center, zoom: cam.zoom, bearing: 0, pitch: 0 };
    if (REDUIT) carte.jumpTo(opt); else carte.flyTo(Object.assign(opt, { duration: 1800, essential: true }));
  }

  function legende(ch) {
    const boite = document.getElementById("legende");
    const ouverte = boite.classList.contains("ouverte");
    const bouton = el("button", { type: "button", class: "bouton-legende", "aria-expanded": String(ouverte), texte: "Légende" });
    bouton.addEventListener("click", () => { const o = boite.classList.toggle("ouverte"); bouton.setAttribute("aria-expanded", String(o)); });
    boite.replaceChildren(...[bouton, el("h3", { texte: ch.legende.titre }),
      el("ul", null, ch.legende.items.map((it) => el("li", null, pictogramme(it), it.libelle))),
      ch.legende.note ? el("p", { class: "note", texte: ch.legende.note }) : null,
      ch.fictif ? el("p", { class: "fictif", texte: S.FICTIF }) : null].filter(Boolean));
    boite.hidden = false;
    document.getElementById("titre-carte").textContent = ch.titre;
  }

  async function activer(id) {
    if (!CHAPITRES[id] || id === actif) return;
    actif = id;
    document.querySelectorAll(".chapitre").forEach((s) => s.classList.toggle("actif", s.dataset.chapitre === id));
    if (!carte || !carte.isStyleLoaded()) { demande = id; return; }
    const ch = CHAPITRES[id];
    for (const cid of ORDRE) {
      const vis = ch.couches.includes(cid) ? "visible" : "none";
      COUCHES[cid].calques.forEach((_, i) => carte.setLayoutProperty(`${cid}-${i}`, "visibility", vis));
    }
    legende(ch);
    ch.couches.forEach(chargerCouche);
    await camera(ch);
    // préchargement du chapitre suivant
    const ids = Object.keys(CHAPITRES), suivant = CHAPITRES[ids[ids.indexOf(id) + 1]];
    if (suivant) suivant.couches.forEach(chargerCouche);
  }

  async function demarrer() {
    const [catalogue, q] = await Promise.all([S.charger(RACINE + "couches/catalogue.json"), S.charger(RACINE + "couches/quartiers.geojson")]);
    fiches = Object.fromEntries(catalogue.couches.map((c) => [c.id, c]));
    quartiersGeo = q;
    const commune = await S.charger(RACINE + fiches.commune_montreuil.fichier);
    empriseCommune = S.emprise(commune);
    const style = await styleCarte();
    carte = new maplibregl.Map({ container: "carte", style, bounds: empriseCommune, fitBoundsOptions: { padding: 40 }, interactive: false,
      attributionControl: false, locale: S.LOCALE_MAPLIBRE, fadeDuration: 0 });
    carte.addControl(new maplibregl.ScaleControl({ maxWidth: 110, unit: "metric" }), "bottom-left");
    carte.addControl(new maplibregl.AttributionControl({ compact: true, customAttribution: S.MENTION }), "bottom-right");
    window.carte = carte; // pour les tests automatisés
    carte.on("load", () => {
      document.getElementById("chargement-carte").remove();
      const a = document.querySelector(".maplibregl-ctrl-attrib");
      if (a) { a.classList.remove("maplibregl-compact-show"); a.removeAttribute("open"); }
      const id = demande || "intro";
      actif = null;
      activer(id);
    });
    carte.on("error", (ev) => console.warn("Carte :", ev && ev.error ? ev.error.message : ev));
    window.addEventListener("resize", () => { const ch = CHAPITRES[actif]; if (ch && ch.vue === "commune") carte.jumpTo(vueCommune()); });
  }

  /* ------------------------------------------------------------------ défilement */
  function observer() {
    let obs = null;
    const brancher = () => {
      if (obs) obs.disconnect();
      obs = new IntersectionObserver((entrees) => {
        for (const e of entrees) if (e.isIntersecting) activer(e.target.dataset.chapitre);
      }, { rootMargin: ETROIT() ? "-58% 0px -22% 0px" : "-45% 0px -45% 0px" });
      document.querySelectorAll(".chapitre").forEach((s) => obs.observe(s));
    };
    brancher();
    window.matchMedia("(max-width: 860px)").addEventListener("change", brancher);
    const barre = document.getElementById("progression");
    const maj = () => { const h = document.documentElement.scrollHeight - window.innerHeight; barre.style.width = (h > 0 ? (100 * window.scrollY) / h : 0) + "%"; };
    window.addEventListener("scroll", maj, { passive: true });
    maj();
  }

  observer();
  demarrer().catch((err) => {
    console.error(err);
    const c = document.getElementById("chargement-carte");
    if (c) c.textContent = "La carte n'a pas pu être chargée : " + err.message;
  });
})();
