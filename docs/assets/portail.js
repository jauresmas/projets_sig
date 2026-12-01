/* Catalogue du portail : recherche, filtres Thématique / Type, tri, pagination, ancres du menu.
   Sans JavaScript, toutes les fiches restent affichées. Projet personnel – démonstration. Code sous licence MIT. */
(function () {
  "use strict";
  const PAR_PAGE = 6;
  const ANCRES = { // ancre du menu → filtre « Type »
    "#cartes": "cartes", "#cartes-imprimees": "carte-imprimee", "#cartes-web": "carte-web",
    "#tableaux-de-bord": "tableau-de-bord", "#recits": "recit", "#donnees": "donnees", "#outils": "outil",
  };
  const liste = document.getElementById("fiches");
  if (!liste) return;
  const fiches = Array.from(liste.children);
  const champ = document.getElementById("recherche");
  const theme = document.getElementById("filtre-theme");
  const type = document.getElementById("filtre-type");
  const tri = document.getElementById("tri");
  const compte = document.getElementById("compte");
  const vide = document.getElementById("aucun-resultat");
  const pagination = document.getElementById("pagination");
  let page = 1;

  const normaliser = (s) => s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  fiches.forEach((f, i) => {
    f.dataset.ordre = i;
    f.dataset.texte = normaliser(f.textContent.replace(/\s+/g, " "));
    f.dataset.titre = normaliser(f.querySelector("h3").textContent.trim());
  });

  function retenue(f) {
    const q = normaliser(champ.value.trim());
    if (q && !q.split(/\s+/).every((mot) => f.dataset.texte.includes(mot))) return false;
    if (theme.value && f.dataset.theme !== theme.value) return false;
    if (type.value === "cartes") return f.dataset.type.startsWith("carte-");
    return !type.value || f.dataset.type === type.value;
  }

  function trier(a, b) {
    if (tri.value === "titre") return a.dataset.titre.localeCompare(b.dataset.titre, "fr");
    return b.dataset.date.localeCompare(a.dataset.date) || a.dataset.ordre - b.dataset.ordre;
  }

  function afficher() {
    const retenues = fiches.filter(retenue).sort(trier);
    const pages = Math.max(1, Math.ceil(retenues.length / PAR_PAGE));
    page = Math.min(page, pages);
    fiches.forEach((f) => { f.hidden = true; });
    retenues.forEach((f, i) => {
      liste.appendChild(f); // ordre d'affichage = ordre de tri
      f.hidden = Math.floor(i / PAR_PAGE) + 1 !== page;
    });
    const n = retenues.length;
    compte.textContent = n === 0 ? "Aucun rendu" : n + (n > 1 ? " rendus" : " rendu") +
      (pages > 1 ? " – page " + page + " sur " + pages : "");
    vide.hidden = n !== 0;
    pagination.replaceChildren();
    if (pages > 1) {
      const bouton = (libelle, cible, actif, desactive, aria) => {
        const li = document.createElement("li");
        const b = document.createElement("button");
        b.type = "button";
        b.textContent = libelle;
        if (aria) b.setAttribute("aria-label", aria);
        if (actif) b.setAttribute("aria-current", "page");
        b.disabled = desactive;
        b.addEventListener("click", () => { page = cible; afficher(); document.getElementById("catalogue").scrollIntoView(); });
        li.appendChild(b);
        pagination.appendChild(li);
      };
      bouton("‹", page - 1, false, page === 1, "Page précédente");
      for (let p = 1; p <= pages; p++) bouton(String(p), p, p === page, false, "Page " + p);
      bouton("›", page + 1, false, page === pages, "Page suivante");
    }
  }

  function depuisAncre() {
    const valeur = ANCRES[location.hash];
    if (valeur === undefined) return;
    type.value = valeur;
    theme.value = "";
    champ.value = "";
    page = 1;
    afficher();
    document.getElementById("catalogue").scrollIntoView();
  }

  const relancer = () => { page = 1; afficher(); };
  champ.addEventListener("input", relancer);
  [theme, type, tri].forEach((s) => s.addEventListener("change", relancer));
  document.querySelectorAll("#reinitialiser, [data-reinitialiser]").forEach((b) => b.addEventListener("click", () => {
    champ.value = ""; theme.value = ""; type.value = ""; relancer();
    if (location.hash) history.replaceState(null, "", location.pathname);
  }));
  window.addEventListener("hashchange", depuisAncre);
  afficher();
  depuisAncre();
})();
