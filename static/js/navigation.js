// ==========================================================================
// BIOLAB NEBULA 7.0 — NAVIGATION INTELLIGENTE À 6 ESPACES REPLIABLES
// Mode accordéon anti-écrasement + défilement fluide automatique
// ==========================================================================

const NEBULA_SPACES = [
  {
    id: "pilotage",
    num: "01",
    title: "Pilotage",
    subtitle: "Tableau de bord général",
    icon: "❖",
    items: [
      { page: "dashboard", label: "Tableau de bord NEBULA", roles: ["DIRECTEUR", "CENSEUR", "INTENDANT", "PROFESSEUR"], keywords: "pilotage accueil synthèse statistiques indicateurs" },
    ],
  },
  {
    id: "scolarite",
    num: "02",
    title: "Scolarité",
    subtitle: "Élèves · Classes · Enseignants · EDT",
    icon: "🎓",
    items: [
      { page: "eleves", labelRole: (r) => (r === "INTENDANT" ? "Élèves (À jour / Non à jour)" : "Dossiers Élèves & Inscriptions"), roles: ["DIRECTEUR", "CENSEUR", "INTENDANT"], badgeKey: "eleves", keywords: "élèves inscriptions matricules dates naissance scolarité" },
      { page: "classes", label: "Classes, Séries & Coefficients", roles: ["DIRECTEUR", "CENSEUR"], keywords: "classes séries 6e 5e 4e 3e 2nde 1ère terminale coefficients matières" },
      { page: "enseignants", label: "Enseignants, Codes & EDT", roles: ["DIRECTEUR", "CENSEUR"], keywords: "professeurs enseignants affectations codes emplois du temps horaires" },
      { page: "listes", label: "Listes & Fiches Alphabétiques", roles: ["DIRECTEUR", "CENSEUR"], keywords: "listes alphabétiques fiches classe appel notes" },
    ],
  },
  {
    id: "pedagogie",
    num: "03",
    title: "Pédagogie",
    subtitle: "Notes · Bulletins · Vie scolaire · Profs",
    icon: "📘",
    items: [
      { page: "espace_prof", label: "Mes Salles & Saisie Notes", roles: ["PROFESSEUR"], subtab: "saisie", badgeKey: "notes_attente", keywords: "mes salles saisie notes devoirs compo professeur" },
      { page: "espace_prof", label: "Mon Emploi du Temps", roles: ["PROFESSEUR"], subtab: "edt", keywords: "emploi du temps horaire créneaux professeur" },
      { page: "notes", label: "Notes, Moyennes & Bulletins", roles: ["DIRECTEUR", "CENSEUR"], badgeKey: "notes_attente", keywords: "notes moyennes bulletins trimestriels annuels classement" },
      { page: "viescolaire", label: "Vie Scolaire, Assiduité & Conduite", roles: ["DIRECTEUR", "CENSEUR"], keywords: "absences retards conduite discipline conseil classe" },
    ],
  },
  {
    id: "finances",
    num: "04",
    title: "Finances",
    subtitle: "Caisse · Paiements · Dépenses",
    icon: "💳",
    items: [
      { page: "caisse", label: "Caisse, Reçus & Trésorerie", roles: ["DIRECTEUR", "INTENDANT"], badgeKey: "impayes", keywords: "caisse paiements reçus impayés dépenses vacataires trésorerie fcfa" },
    ],
  },
  {
    id: "documents",
    num: "05",
    title: "Documents",
    subtitle: "États DPEPS · Certificats · Impression",
    icon: "🗂️",
    items: [
      { page: "documents", label: "États DPEPS, Certificats & Cartes", roles: ["DIRECTEUR", "CENSEUR"], keywords: "documents états statistiques dpeps certificats cartes scolaires impression" },
    ],
  },
  {
    id: "systeme",
    num: "06",
    title: "Système",
    subtitle: "Synchronisation · Utilisateurs · Sauvegardes",
    icon: "⚙️",
    items: [
      { page: "sync", label: "Synchro Domicile ↔ Collège", roles: ["DIRECTEUR", "CENSEUR", "INTENDANT"], badgeKey: "sync", keywords: "synchronisation clé usb wi-fi biolab fusion pack école domicile" },
      { page: "espace_prof", label: "Actualiser vers le Collège (.biolab)", roles: ["PROFESSEUR"], subtab: "sync", keywords: "synchronisation exporter notes usb whatsapp wi-fi" },
      { page: "parametres", label: "Administration, Comptes & Sauvegardes", roles: ["DIRECTEUR"], keywords: "paramètres timbre comptes mots de passe sauvegarde clôture année" },
    ],
  },
];

window.NEBULA_NAV_STATE = {
  expandedSpaces: new Set(),
  lastSyncedPage: "",
  badges: {},
  recentPages: [],
  searchQuery: "",
};

const NEBULA_PAGE_SHORT_LABELS = {
  dashboard: "Pilotage",
  espace_prof: "Espace Prof",
  eleves: "Élèves",
  classes: "Classes",
  enseignants: "Professeurs",
  listes: "Listes Alphab.",
  notes: "Bulletins",
  viescolaire: "Vie Scolaire",
  caisse: "Caisse",
  documents: "Documents",
  sync: "Synchronisation",
  parametres: "Administration",
};

const NEBULA_MOBILE_QUERY = "(max-width: 960px)";

function isNebulaMobileLayout() {
  return window.matchMedia(NEBULA_MOBILE_QUERY).matches;
}

function closeMobileTopActions() {
  const actions = document.getElementById("topbar-actions");
  const toggle = document.getElementById("top-actions-toggle");
  actions?.classList.remove("mobile-actions-open");
  toggle?.setAttribute("aria-expanded", "false");
}

function toggleMobileTopActions() {
  const actions = document.getElementById("topbar-actions");
  const toggle = document.getElementById("top-actions-toggle");
  if (!actions || !toggle) return;
  const open = actions.classList.toggle("mobile-actions-open");
  toggle.setAttribute("aria-expanded", String(open));
}

function syncMobileNavigationState() {
  const sidebar = document.getElementById("app-sidebar");
  const menuButton = document.getElementById("mobile-menu-btn");
  if (!sidebar) return;
  const mobile = isNebulaMobileLayout();
  if (!mobile) {
    document.body.classList.remove("mobile-nav-open");
    document.body.classList.toggle("sidebar-collapsed", localStorage.getItem("nebula_sidebar_collapsed") === "1");
    sidebar.inert = false;
    closeMobileTopActions();
  } else {
    document.body.classList.remove("sidebar-collapsed");
    sidebar.inert = !document.body.classList.contains("mobile-nav-open");
  }
  menuButton?.setAttribute("aria-expanded", String(mobile && document.body.classList.contains("mobile-nav-open")));
  if (typeof centerActiveNotesTab === "function") requestAnimationFrame(centerActiveNotesTab);
  if (typeof centerActiveCaisseTab === "function") requestAnimationFrame(centerActiveCaisseTab);
  if (typeof centerActiveVsTab === "function") requestAnimationFrame(centerActiveVsTab);
  if (typeof centerActiveTeachersTab === "function") requestAnimationFrame(centerActiveTeachersTab);
  if (typeof centerActiveClassesTab === "function") requestAnimationFrame(centerActiveClassesTab);
  if (typeof centerActiveDocumentsTab === "function") requestAnimationFrame(centerActiveDocumentsTab);
  if (typeof centerActiveSettingsTab === "function") requestAnimationFrame(centerActiveSettingsTab);
  if (typeof centerActiveEspaceProfTab === "function") requestAnimationFrame(centerActiveEspaceProfTab);
}

function setMobileNavigation(open) {
  const mobile = isNebulaMobileLayout();
  const shouldOpen = mobile && Boolean(open);
  document.body.classList.toggle("mobile-nav-open", shouldOpen);
  const sidebar = document.getElementById("app-sidebar");
  if (sidebar) sidebar.inert = mobile && !shouldOpen;
  document.getElementById("mobile-menu-btn")?.setAttribute("aria-expanded", String(shouldOpen));
  if (shouldOpen) closeMobileTopActions();
}

function toggleMobileNavigation() {
  setMobileNavigation(!document.body.classList.contains("mobile-nav-open"));
}

function closeMobileNavigation() {
  setMobileNavigation(false);
}

function initNebulaSidebarState() {
  document.body.classList.toggle(
    "sidebar-collapsed",
    !isNebulaMobileLayout() && localStorage.getItem("nebula_sidebar_collapsed") === "1"
  );
  syncMobileNavigationState();
  window.addEventListener("resize", syncMobileNavigationState);
  document.addEventListener("keydown", (ev) => {
    if (ev.key !== "Escape") return;
    closeMobileNavigation();
    closeMobileTopActions();
  });
}

function toggleSidebarCollapse() {
  if (isNebulaMobileLayout()) {
    closeMobileNavigation();
    return;
  }
  const collapsed = document.body.classList.toggle("sidebar-collapsed");
  localStorage.setItem("nebula_sidebar_collapsed", collapsed ? "1" : "0");
}

function toggleNebulaSpace(spaceId) {
  if (document.body.classList.contains("sidebar-collapsed")) {
    document.body.classList.remove("sidebar-collapsed");
    localStorage.setItem("nebula_sidebar_collapsed", "0");
  }
  const wasOpen = NEBULA_NAV_STATE.expandedSpaces.has(spaceId);
  // Mode accordéon propre : un seul sous-menu déplié à la fois pour que tous ses éléments soient 100 % visibles sans être cachés !
  NEBULA_NAV_STATE.expandedSpaces.clear();
  if (!wasOpen) {
    NEBULA_NAV_STATE.expandedSpaces.add(spaceId);
  }
  renderNebulaSidebarMenu();

  if (!wasOpen) {
    requestAnimationFrame(() => {
      const grp = document.querySelector(`.nebula-space-group[data-space="${spaceId}"]`);
      if (grp && typeof grp.scrollIntoView === "function") {
        grp.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    });
  }
}

function filterNebulaMenu(q) {
  NEBULA_NAV_STATE.searchQuery = String(q || "").trim().toLowerCase();
  renderNebulaSidebarMenu();
}

function pushRecentNebulaPage(page) {
  if (!page) return;
  const arr = NEBULA_NAV_STATE.recentPages.filter((p) => p !== page);
  arr.unshift(page);
  NEBULA_NAV_STATE.recentPages = arr.slice(0, 4);
  renderNebulaRecentChips();
}

function renderNebulaRecentChips() {
  const box = document.getElementById("nebula-recent-chips");
  if (!box) return;
  const role = STATE.user?.role || "DIRECTEUR";
  const allowed = getPermittedPagesForRole(role);
  const valid = NEBULA_NAV_STATE.recentPages.filter((p) => allowed.includes(p));
  if (!valid.length) {
    box.innerHTML = `<span style="font-size:11px;color:var(--nebula-text-dim);">Navigation directe</span>`;
    return;
  }
  box.innerHTML = valid
    .map((p) => `<button type="button" class="nebula-recent-chip" onclick="navigateTo('${p}')">${esc(NEBULA_PAGE_SHORT_LABELS[p] || p)}</button>`)
    .join("");
}

function getPermittedPagesForRole(role) {
  const map = {
    DIRECTEUR: ["dashboard", "eleves", "classes", "enseignants", "listes", "notes", "viescolaire", "caisse", "documents", "sync", "parametres"],
    CENSEUR: ["dashboard", "eleves", "classes", "enseignants", "listes", "notes", "viescolaire", "documents", "sync"],
    INTENDANT: ["dashboard", "caisse", "eleves", "sync"],
    PROFESSEUR: ["dashboard", "espace_prof"],
  };
  return map[role] || ["dashboard"];
}

function openNebulaNavItem(page, subtab = "") {
  if (document.body.classList.contains("sidebar-collapsed") && subtab) {
    document.body.classList.remove("sidebar-collapsed");
    localStorage.setItem("nebula_sidebar_collapsed", "0");
  }
  if (page === "espace_prof" && subtab) {
    STATE.espaceProfSubtab = subtab;
  }
  navigateTo(page);
}

function renderNebulaSidebarMenu() {
  const container = document.getElementById("nebula-spaces-container");
  if (!container) return;
  const role = STATE.user?.role || "DIRECTEUR";
  const q = NEBULA_NAV_STATE.searchQuery;
  const badges = NEBULA_NAV_STATE.badges || {};

  // Lorsque la page active change, ouvrir en mode accordéon uniquement le groupe multi-rubriques de cette page
  if (NEBULA_NAV_STATE.lastSyncedPage !== STATE.page) {
    NEBULA_NAV_STATE.lastSyncedPage = STATE.page;
    NEBULA_NAV_STATE.expandedSpaces.clear();
    for (const sp of NEBULA_SPACES) {
      const vis = sp.items.filter((it) => it.roles.includes(role));
      if (vis.length > 1 && vis.some((it) => it.page === STATE.page)) {
        NEBULA_NAV_STATE.expandedSpaces.add(sp.id);
      }
    }
  }

  let html = "";
  for (const sp of NEBULA_SPACES) {
    const visibleItems = sp.items.filter((it) => {
      if (!it.roles.includes(role)) return false;
      if (!q) return true;
      const lbl = (it.labelRole ? it.labelRole(role) : it.label).toLowerCase();
      return lbl.includes(q) || sp.title.toLowerCase().includes(q) || (it.keywords || "").includes(q);
    });
    if (!visibleItems.length) continue;

    const hasActive = visibleItems.some((it) => {
      if (it.page !== STATE.page) return false;
      if (it.page === "espace_prof" && it.subtab) return STATE.espaceProfSubtab === it.subtab;
      return true;
    });

    // Un espace à 1 seule rubrique (ex: Pilotage, Finances, Documents) s'ouvre directement au clic sans sous-liste redondante !
    const isSingleDirect = visibleItems.length === 1 && !q;
    const isExpanded = !isSingleDirect && (q ? true : NEBULA_NAV_STATE.expandedSpaces.has(sp.id));

    let groupBadge = 0;
    for (const it of visibleItems) {
      if (it.badgeKey && badges[it.badgeKey] > 0 && it.badgeKey !== "eleves") {
        groupBadge += Number(badges[it.badgeKey] || 0);
      }
    }

    const headerAction = isSingleDirect
      ? `openNebulaNavItem('${visibleItems[0].page}', '${visibleItems[0].subtab || ""}')`
      : `toggleNebulaSpace('${sp.id}')`;

    html += `
      <div class="nebula-space-group ${hasActive ? "has-active" : ""} ${isExpanded ? "expanded" : ""}" data-space="${sp.id}">
        <button type="button" class="nebula-space-header" onclick="${headerAction}" title="${esc(sp.num + " · " + sp.title)}">
          <div class="nebula-space-left">
            <div class="nebula-space-icon">${sp.icon}</div>
            <div class="nebula-space-text">
              <div class="nebula-space-title">${esc(sp.title)}</div>
              <div class="nebula-space-desc">${esc(sp.subtitle)}</div>
            </div>
          </div>
          <div class="nebula-space-right">
            ${hasActive ? `<span class="nebula-active-tag">Actif</span>` : groupBadge > 0 ? `<span class="nebula-task-badge">${groupBadge}</span>` : ""}
            ${!isSingleDirect ? `<span class="nebula-chevron">▾</span>` : ""}
          </div>
        </button>
        ${!isSingleDirect ? `
          <div class="nebula-space-items">
            ${visibleItems.map((it) => {
              const lbl = it.labelRole ? it.labelRole(role) : it.label;
              const itemActive = it.page === STATE.page && (!it.subtab || STATE.espaceProfSubtab === it.subtab);
              const bVal = it.badgeKey ? Number(badges[it.badgeKey] || 0) : 0;
              return `
                <button type="button" class="nebula-nav-link nav-item ${itemActive ? "active" : ""}" data-page="${it.page}" onclick="openNebulaNavItem('${it.page}', '${it.subtab || ""}')">
                  <span>${esc(lbl)}</span>
                  ${bVal > 0 ? `<span class="badge ${it.badgeKey === "eleves" ? "badge-sky" : "badge-amber"}" style="font-size:10px;padding:1px 6px;">${bVal}</span>` : ""}
                </button>
              `;
            }).join("")}
          </div>
        ` : ""}
      </div>
    `;
  }

  container.innerHTML = html || `<div style="padding:14px;font-size:12px;color:var(--nebula-text-dim);text-align:center;">Aucune rubrique trouvée.</div>`;
  renderNebulaRecentChips();
}

async function refreshNebulaBadges() {
  if (!STATE.user) return;
  try {
    const res = await api("/api/nebula/badges");
    if (res && res.badges) {
      NEBULA_NAV_STATE.badges = res.badges;
      renderNebulaSidebarMenu();
    }
  } catch (_) {
    // Non bloquant
  }
}
