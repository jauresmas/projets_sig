/* Utilitaires communs aux pages web du portfolio (cartes, tableau de bord, récit).
   Projet personnel – démonstration. Code sous licence MIT. */
(function () {
  "use strict";
  const fmt = {};
  const SIG = {
    MENTION: "Projet personnel – démonstration",
    FICTIF: "DONNÉES FICTIVES – démonstration",
    /* Fonds Plan IGN v2 (tuiles vectorielles de la Géoplateforme, IGN, Licence Ouverte 2.0) */
    styleIGN(nom) {
      return "https://data.geopf.fr/annexes/ressources/vectorTiles/styles/PLAN.IGN/" + (nom || "standard") + ".json";
    },
    ATTRIBUTION_IGN: '<a href="https://geoservices.ign.fr/" target="_blank" rel="noopener">Plan IGN v2 © IGN</a> (Licence Ouverte 2.0)',
    ATTRIBUTION_OSM: '<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© contributeurs OpenStreetMap</a> (ODbL)',
    POLICE_CARTE: ["Source Sans Pro Bold"],
    POLICE_CARTE_NORMALE: ["Source Sans Pro Regular"],

    nombre(v, dec) {
      if (v === null || v === undefined || Number.isNaN(Number(v))) return "–";
      const d = dec || 0;
      if (!fmt[d]) fmt[d] = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });
      return fmt[d].format(v);
    },
    pourcent(v, dec) { return SIG.nombre(v, dec === undefined ? 1 : dec) + " %"; },
    date(iso) {
      if (!iso) return "–";
      const d = new Date(String(iso).length === 10 ? iso + "T12:00:00" : iso);
      return d.toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
    },
    echapper(s) {
      return String(s === null || s === undefined ? "" : s)
        .replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    },
    async charger(url) {
      const r = await fetch(url);
      if (!r.ok) throw new Error("Chargement impossible : " + url + " (" + r.status + ")");
      return r.json();
    },
    /* Emprise [[ouest, sud], [est, nord]] d'un GeoJSON */
    emprise(geojson) {
      let o = 180, s = 90, e = -180, n = -90;
      const parcourir = (c) => {
        if (typeof c[0] === "number") { o = Math.min(o, c[0]); e = Math.max(e, c[0]); s = Math.min(s, c[1]); n = Math.max(n, c[1]); }
        else c.forEach(parcourir);
      };
      geojson.features.forEach((f) => f.geometry && parcourir(f.geometry.coordinates));
      return [[o, s], [e, n]];
    },
    /* Point d'étiquette au cœur de chaque polygone : point de grille le plus éloigné des limites (approximation du pôle
       d'inaccessibilité). MapLibre étiquette les polygones GeoJSON tuile par tuile et en perd en vue d'ensemble. */
    pointEtiquette(geom) {
      const polys = geom.type === "Polygon" ? [geom.coordinates] : geom.coordinates;
      const dedans = (x, y, poly) => {
        let d = false;
        for (const anneau of poly) {
          for (let i = 0, j = anneau.length - 1; i < anneau.length; j = i++) {
            const [xi, yi] = anneau[i], [xj, yj] = anneau[j];
            if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) d = !d;
          }
        }
        return d;
      };
      const distanceBord = (x, y, poly, k) => {
        let min = Infinity;
        for (const anneau of poly) {
          for (let i = 0; i < anneau.length - 1; i++) {
            const ax = anneau[i][0] * k, ay = anneau[i][1], bx = anneau[i + 1][0] * k, by = anneau[i + 1][1], px = x * k;
            const dx = bx - ax, dy = by - ay, l2 = dx * dx + dy * dy;
            const t = l2 ? Math.max(0, Math.min(1, ((px - ax) * dx + (y - ay) * dy) / l2)) : 0;
            min = Math.min(min, Math.hypot(px - (ax + t * dx), y - (ay + t * dy)));
          }
        }
        return min;
      };
      let meilleur = null;
      for (const poly of polys) {
        let o = 180, s = 90, e = -180, n = -90;
        for (const [x, y] of poly[0]) { o = Math.min(o, x); e = Math.max(e, x); s = Math.min(s, y); n = Math.max(n, y); }
        const k = Math.cos((((s + n) / 2) * Math.PI) / 180);
        const pas = 40;
        for (let i = 1; i < pas; i++) {
          for (let j = 1; j < pas; j++) {
            const x = o + ((e - o) * i) / pas, y = s + ((n - s) * j) / pas;
            if (!dedans(x, y, poly)) continue;
            const d = distanceBord(x, y, poly, k);
            if (!meilleur || d > meilleur.d) meilleur = { d, x, y };
          }
        }
      }
      return meilleur ? [meilleur.x, meilleur.y] : polys[0][0][0];
    },
    /* Libellés français des contrôles MapLibre */
    LOCALE_MAPLIBRE: {
      "AttributionControl.ToggleAttribution": "Afficher ou masquer les sources",
      "AttributionControl.MapFeedback": "Signaler une erreur de carte",
      "FullscreenControl.Enter": "Plein écran",
      "FullscreenControl.Exit": "Quitter le plein écran",
      "GeolocateControl.FindMyLocation": "Me localiser",
      "GeolocateControl.LocationNotAvailable": "Position indisponible",
      "LogoControl.Title": "MapLibre",
      "NavigationControl.ResetBearing": "Nord en haut",
      "NavigationControl.ZoomIn": "Zoom avant",
      "NavigationControl.ZoomOut": "Zoom arrière",
      "ScaleControl.Feet": "ft", "ScaleControl.Meters": "m", "ScaleControl.Kilometers": "km",
      "ScrollZoomBlocker.CtrlMessage": "Ctrl + molette pour zoomer",
      "ScrollZoomBlocker.CmdMessage": "⌘ + molette pour zoomer",
      "TouchPanBlocker.Message": "Deux doigts pour déplacer la carte",
    },
    stockage: {
      lire(cle) { try { return window.localStorage.getItem(cle); } catch (e) { return null; } },
      ecrire(cle, v) { try { window.localStorage.setItem(cle, v); } catch (e) { /* stockage indisponible */ } },
    },
  };
  window.SIG = SIG;
})();
