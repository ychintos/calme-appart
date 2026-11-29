/* ==========================================================================
   CalmeAppart — Interactivite pure (Vanilla JS, zero dependance)
   ========================================================================== */
(function () {
  "use strict";

  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const basePath = (document.documentElement.dataset.basePath || "").replace(/\/$/, "");

  function relUrl(path) {
    const clean = path.replace(/^\/+/, "");
    return basePath ? `${basePath}/${clean}` : `/${clean}`;
  }

  function normalizeText(str) {
    return (str || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "");
  }

  /* 1. Mode sombre / clair */
  const themeBtn = document.getElementById("theme-toggle");
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    if (themeBtn) {
      themeBtn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
      themeBtn.setAttribute(
        "aria-label",
        theme === "dark" ? "Activer le mode clair" : "Activer le mode sombre"
      );
    }
  }
  if (themeBtn) {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    applyTheme(current);
    themeBtn.addEventListener("click", function () {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
      try { localStorage.setItem("calme-theme", next); } catch (e) {}
    });
  }

  /* 2. Menu mobile accessible (clavier + Echap) */
  const menuToggle = document.getElementById("menu-toggle");
  const mobileNav = document.getElementById("mobile-nav");
  if (menuToggle && mobileNav) {
    function closeMenu() {
      mobileNav.classList.remove("is-open");
      menuToggle.setAttribute("aria-expanded", "false");
    }
    menuToggle.addEventListener("click", function () {
      const isOpen = mobileNav.classList.toggle("is-open");
      menuToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
    });
    mobileNav.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", closeMenu);
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") closeMenu();
    });
  }

  /* 3. Header qui se reduit + Parallaxe leger + Barre de progression */
  const header = document.querySelector(".site-header");
  const heroImg = document.querySelector(".hero-bg-img");
  const progressBar = document.getElementById("reading-progress-bar");
  const articleEl = document.querySelector(".article-main");
  let ticking = false;

  function onScrollFrame() {
    const y = window.scrollY || window.pageYOffset;

    if (header) {
      header.classList.toggle("is-scrolled", y > 24);
    }

    if (heroImg && !prefersReducedMotion && y < window.innerHeight * 1.2) {
      const offset = Math.round(y * 0.16);
      heroImg.style.transform = `translate3d(0, ${offset}px, 0) scale(1.06)`;
    }

    if (progressBar && articleEl) {
      const rect = articleEl.getBoundingClientRect();
      const total = Math.max(1, articleEl.offsetHeight - window.innerHeight * 0.65);
      const passed = Math.min(total, Math.max(0, -rect.top + 80));
      progressBar.style.transform = `scaleX(${(passed / total).toFixed(4)})`;
    }
    ticking = false;
  }

  window.addEventListener("scroll", function () {
    if (!ticking) {
      window.requestAnimationFrame(onScrollFrame);
      ticking = true;
    }
  }, { passive: true });
  onScrollFrame();

  /* 4. Apparition fluide des elements au scroll */
  const revealItems = document.querySelectorAll(".reveal");
  if (revealItems.length > 0) {
    if (prefersReducedMotion || !("IntersectionObserver" in window)) {
      revealItems.forEach(function (el) { el.classList.add("is-visible"); });
    } else {
      const io = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            io.unobserve(entry.target);
          }
        });
      }, { threshold: 0.1, rootMargin: "0px 0px -30px 0px" });
      revealItems.forEach(function (el) { io.observe(el); });
    }
  }

  /* 5. Sommaire cliquable avec suivi actif dans les articles */
  const tocLinks = Array.from(document.querySelectorAll(".toc-sidebar .toc-list a"));
  if (tocLinks.length > 0 && "IntersectionObserver" in window) {
    const headings = tocLinks
      .map(function (a) { return document.getElementById(a.getAttribute("href").slice(1)); })
      .filter(Boolean);

    const tocObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          const id = entry.target.id;
          tocLinks.forEach(function (a) {
            a.classList.toggle("is-active", a.getAttribute("href") === "#" + id);
          });
        }
      });
    }, { rootMargin: "-90px 0px -68% 0px", threshold: 0 });

    headings.forEach(function (h) { tocObserver.observe(h); });
  }

  /* 6. Recherche en direct et filtres par categorie */
  const searchInput = document.getElementById("search-input");
  const searchClear = document.getElementById("search-clear");
  const filterButtons = Array.from(document.querySelectorAll(".filter-pill"));
  const articleCards = Array.from(document.querySelectorAll(".article-card"));
  const resultsCounter = document.getElementById("results-counter");
  const emptyState = document.getElementById("empty-state");
  const resetFiltersBtn = document.getElementById("reset-filters");

  if (articleCards.length > 0 && (searchInput || filterButtons.length > 0)) {
    let activeCategory = "all";

    function updateCatalog() {
      const rawQuery = searchInput ? searchInput.value.trim() : "";
      const tokens = normalizeText(rawQuery).split(/\s+/).filter(Boolean);
      if (searchClear) {
        searchClear.classList.toggle("is-visible", rawQuery.length > 0);
      }

      let visibleCount = 0;
      articleCards.forEach(function (card) {
        const cat = card.dataset.category || "";
        const haystack = card.dataset.search || normalizeText(card.textContent);
        const catOk = activeCategory === "all" || cat === activeCategory;
        const queryOk = tokens.every(function (t) { return haystack.includes(t); });
        const show = catOk && queryOk;
        card.hidden = !show;
        if (show) visibleCount++;
      });

      if (resultsCounter) {
        const plural = visibleCount > 1 ? "s" : "";
        resultsCounter.textContent = `${visibleCount} guide${plural} affiché${plural}`;
      }
      if (emptyState) {
        emptyState.hidden = visibleCount > 0;
      }
    }

    if (searchInput) {
      searchInput.addEventListener("input", updateCatalog);
    }
    if (searchClear && searchInput) {
      searchClear.addEventListener("click", function () {
        searchInput.value = "";
        searchInput.focus();
        updateCatalog();
      });
    }
    filterButtons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        activeCategory = btn.dataset.category || "all";
        filterButtons.forEach(function (b) {
          const isAct = b === btn;
          b.classList.toggle("is-active", isAct);
          b.setAttribute("aria-pressed", isAct ? "true" : "false");
        });
        updateCatalog();
      });
    });
    if (resetFiltersBtn) {
      resetFiltersBtn.addEventListener("click", function () {
        if (searchInput) searchInput.value = "";
        activeCategory = "all";
        filterButtons.forEach(function (b) {
          const isAll = b.dataset.category === "all";
          b.classList.toggle("is-active", isAll);
          b.setAttribute("aria-pressed", isAll ? "true" : "false");
        });
        updateCatalog();
      });
    }
    updateCatalog();
  }

  /* 7. Outil interactif : Diagnostic acoustique selon votre bruit */
  const diagRoot = document.getElementById("diagnostic-tool");
  const diagResult = document.getElementById("diagnostic-result");

  if (diagRoot && diagResult) {
    const state = {
      noise: "porte-entree",
      status: "locataire",
      budget: "moyen",
    };

    const scenarios = {
      "porte-entree": {
        type: "Bruit aérien — Isolation & étanchéité",
        title: "Traiter en priorité les fuites d’air de la porte palière",
        physics: "Le son circule exactement comme l’air : un simple jour de 3 mm sous une porte ruine l’isolation de tout le battant.",
        steps: {
          locataire: [
            "Poser un joint d’étanchéité en caoutchouc EPDM (profil P ou D) sur tout le pourtour du dormant (15 à 25 €).",
            "Installer une plinthe automatique ou un double boudin lourd en bas de porte sans raboter le battant.",
            "Ajouter, si le budget le permet, un rideau acoustique lourd (> 500 g/m²) sur tringle débordante devant l’entrée."
          ],
          proprietaire: [
            "Rendre le dormant parfaitement étanche avec des joints EPDM compressibles de qualité.",
            "Installer une plinthe acoustique encastrée en bas de porte et vérifier le jeu de la serrure.",
            "Envisager un capitonnage lourd ou le remplacement par un bloc-porte certifié acoustique (Rw ≥ 38 dB)."
          ]
        },
        warning: "À éviter : coller des dalles de mousse alvéolée sur la porte. Trop légères, elles n’arrêtent pas les voix du palier.",
        catSlug: "isolation-portes-fenetres",
        catName: "Voir les guides Portes & Fenêtres"
      },
      "bruit-rue": {
        type: "Bruit aérien extérieur — Isolation de façade",
        title: "Colmater les points faibles autour de la fenêtre",
        physics: "Sur une façade bruyante, le bruit passe d’abord par les joints fatigués, le caisson de volet roulant et les entrées d’air non acoustiques.",
        steps: {
          locataire: [
            "Remplacer ou poser un joint EPDM adapté au jeu réel de l’ouvrant (test de la feuille de papier).",
            "Remplacer la grille d’entrée d’air standard par un modèle acoustique certifié (sans jamais la boucher).",
            "Suspendre un rideau multicouche lourd débordant de 15 cm autour de la fenêtre pour atténuer les aigus."
          ],
          proprietaire: [
            "Isoler l’intérieur du caisson de volet roulant avec un complexe masse-ressort dédié.",
            "Installer des entrées d’air acoustiques 37–42 dB et des joints périphériques neufs.",
            "En rénovation lourde, privilégier un double vitrage asymétrique (ex. 10/16/4) plutôt qu’un vitrage symétrique."
          ]
        },
        warning: "Sécurité impérative : ne bouchez JAMAIS une entrée d’air ou une bouche VMC (risque de moisissures et de monoxyde de carbone).",
        catSlug: "isolation-portes-fenetres",
        catName: "Voir les guides Portes & Fenêtres"
      },
      "echo-bureau": {
        type: "Réverbération interne — Absorption acoustique",
        title: "Casser les réflexions parallèles dans la pièce",
        physics: "Ici, inutile de bloquer un bruit extérieur : il faut absorber l’énergie réfléchie par les murs nus, le bureau et le sol dur.",
        steps: {
          locataire: [
            "Placer un tapis dense sous le bureau et la chaise pour supprimer la réflexion sol-plafond.",
            "Fixer 4 à 6 panneaux absorbants d’au moins 4 cm d’épaisseur (feutre PET dense ou laine recouverte) face à vous et sur les côtés, avec fixations amovibles.",
            "Habiller la fenêtre de rideaux épais et meubler le mur arrière (étagère ouverte garnie de livres)."
          ],
          proprietaire: [
            "Traiter les premiers points de réflexion muraux avec des panneaux tasseaux bois sur feutre épais + laine minérale derrière.",
            "Ajouter un tapis épais ou un revêtement souple au sol.",
            "Traiter le plafond au-dessus du bureau avec un îlot absorbant suspendu si la hauteur le permet."
          ]
        },
        warning: "À éviter : les mousses très fines (< 2 cm) qui n’absorbent que l’extrême aigu et laissent la voix creuse en visioconférence.",
        catSlug: "acoustique-teletravail",
        catName: "Voir les guides Télétravail & Écho"
      },
      "mur-mitoyen": {
        type: "Bruit aérien de voisinage — Masse-ressort-masse",
        title: "Agir de façon réaliste sur une cloison mitoyenne fine",
        physics: "Bloquer des voix à travers un mur exige de la masse et une désolidarisation : aucun revêtement mince collé ne fait de miracle.",
        steps: {
          locataire: [
            "Réduire l’écho de votre propre pièce (tapis, rideaux, mobilier) pour limiter l’amplification perçue.",
            "Placer une armoire ou bibliothèque pleine le long du mur en laissant un léger espace, et vérifier l’étanchéité des prises électriques (joints ou boîtiers dédiés).",
            "Utiliser un masquage sonore doux (bruit rose ou brun) ou des bouchons filtrés pour les moments sensibles."
          ],
          proprietaire: [
            "Vérifier les ponts phoniques (boîtiers électriques dos à dos, fissures en plinthe).",
            "Monter une contre-cloison désolidarisée sur ossature métallique avec laine minérale (45–70 mm) et double peau de plaques acoustiques.",
            "Traiter la bande résiliente en périphérie (sol, plafond, murs latéraux) pour éviter les transmissions latérales."
          ]
        },
        warning: "À éviter : les « peintures anti-bruit » ou papiers peints acoustiques vendus pour isoler des voisins ; leur effet est physiquement négligeable.",
        catSlug: "solutions-locataires",
        catName: "Voir les guides Solutions locataires"
      },
      "pas-dessus": {
        type: "Bruit d’impact solidien — Transmission structurelle",
        title: "Comprendre les limites par en dessous et agir intelligemment",
        physics: "Un bruit de pas fait vibrer toute la dalle et les murs porteurs : c’est toujours à la source (chez le voisin du dessus) que le traitement est le plus efficace.",
        steps: {
          locataire: [
            "Engager un échange courtois avec le voisin : patins en feutre sous les chaises et tapis avec sous-couche acoustique résolvent une grande part de la gêne.",
            "Mesurer objectivement les pics avec un sonomètre si le dialogue s’enlise.",
            "Pour préserver votre sommeil immédiatement : bouchons d’oreilles à filtre ou masquage par bruit brun."
          ],
          proprietaire: [
            "Tenter d’abord une solution à la source en copropriété (sous-couche résiliente lors d’une rénovation de sol).",
            "Si des travaux chez vous sont envisagés : faux plafond suspendu sur suspentes antivibratiles + laine minérale (perte de 12 à 15 cm de hauteur).",
            "Vérifier si les murs latéraux rayonnent aussi le bruit d’impact avant d’engager un gros chantier."
          ]
        },
        warning: "Honnêteté physique : coller des panneaux en mousse au plafond ne réduit pratiquement pas les bruits de pas sourds.",
        catSlug: "murs-plafonds-sols",
        catName: "Voir les guides Murs, Plafonds & Sols"
      },
      "vibrations": {
        type: "Bruit solidien — Désolidarisation mécanique",
        title: "Couper la transmission des vibrations au sol",
        physics: "Un lave-linge, un réfrigérateur ou une chaise à roulettes transmet ses vibrations directement à la dalle comme une caisse de résonance.",
        steps: {
          locataire: [
            "Mettre l’appareil parfaitement de niveau à l’aide d’un niveau à bulle (un seul pied déréglé multiplie le bruit).",
            "Installer des patins antivibrations en caoutchouc haute densité (ou un tapis antivibratile épais) sous les pieds.",
            "Éloigner l’appareil de 2 à 3 cm des murs et meubles adjacents pour supprimer tout contact rigide."
          ],
          proprietaire: [
            "Vérifier le niveau et poser un support antivibratile en élastomère sous l’électroménager.",
            "Contrôler les colliers de fixation des canalisations (remplacer par des colliers isophoniques garnis de caoutchouc).",
            "En cas de parquet bruyant, poser un tapis avec sous-couche dense dans les zones de passage."
          ]
        },
        warning: "Point de vigilance : ne placez jamais un lave-linge sur une surface trop molle qui amplifierait son balancement à l’essorage.",
        catSlug: "murs-plafonds-sols",
        catName: "Voir les guides Murs, Plafonds & Sols"
      }
    };

    const budgetNotes = {
      petit: "Budget serré (< 80 €) : concentrez 100 % de la dépense sur l’étanchéité (joints EPDM, bas de porte, patins) ou des protections auditives filtrées.",
      moyen: "Budget maîtrisé (80 à 250 €) : combinez étanchéité + un élément lourd ou absorbant bien dimensionné (rideau > 500 g/m², tapis dense ou lot de panneaux 4–5 cm).",
      confort: "Budget confort (> 250 €) : traitez l’ensemble des points faibles de la pièce de façon cohérente, après une mesure rapide au sonomètre."
    };

    function renderDiagnostic() {
      const sc = scenarios[state.noise] || scenarios["porte-entree"];
      const stepList = sc.steps[state.status] || sc.steps.locataire;
      const stepsHtml = stepList.map(function (s) { return `<li>${s}</li>`; }).join("");

      diagResult.innerHTML = `
        <div>
          <span class="diag-tag">${sc.type}</span>
          <h3>${sc.title}</h3>
          <p class="diag-physics">${sc.physics}</p>
          <ol class="diag-steps">${stepsHtml}</ol>
          <p class="diag-physics"><strong>Conseil budget :</strong> ${budgetNotes[state.budget]}</p>
          <div class="diag-warning">${sc.warning}</div>
        </div>
        <div>
          <a class="btn-accent" href="${relUrl("categories/" + sc.catSlug + ".html")}">${sc.catName} &rarr;</a>
        </div>
      `;
    }

    diagRoot.querySelectorAll(".diag-chip").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const group = btn.dataset.group;
        const val = btn.dataset.value;
        if (!group || !val) return;
        state[group] = val;
        diagRoot.querySelectorAll(`.diag-chip[data-group="${group}"]`).forEach(function (b) {
          const active = b === btn;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-pressed", active ? "true" : "false");
        });
        renderDiagnostic();
      });
    });

    renderDiagnostic();
  }
})();